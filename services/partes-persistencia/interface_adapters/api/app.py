# interface_adapters/api/app.py
"""Wiring del servicio 3 (partes-persister).

Construye:
  - SessionFactory + SqlAlchemyParteRepository (auto-crea DB y tablas).
  - SigridApiClient (lookups de empleados/obras/tipos de hora) si hay
    credenciales SIGRID_API_*; en su defecto, el casado se omite.
  - SigridMatcherProvider (cachea los maestros + matchers con TTL).
  - PersistPartePipeline con todos los colaboradores.

Endpoint:
  POST /v1/partes/persist  (multipart: file + extraction_json + context_json)
"""
from __future__ import annotations

import json
import logging
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

import yaml
from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from application.pipelines.persist_parte_pipeline import (
    PersistPartePipeline,
    PersistParteRequest,
)
from application.services.empresa_membrete import parsear_alias
from application.services.entrada_agrupada import ResolutorEntradas
from application.services.parte_normalizer import ParteNormalizer
from application.services.partida_conciliador import PartidaConciliador
from application.services.jornada_resolver import parsear_mapa_semanal
from application.services.recurso_conciliador import RecursoConciliador
from application.services.refresco_festivos import RefrescoFestivos
from application.services.sigrid_matcher_provider import SigridMatcherProvider
from config.settings import Settings
from domain.ports.calendario_laboral_port import CalendarioLaboralPort
from infrastructure.calendario.json_calendario_laboral import (
    JsonCalendarioLaboral,
)
from infrastructure.calendario.tabla_calendario_laboral import (
    TablaCalendarioLaboral,
)
from infrastructure.database.recalculo_seguimiento import (
    SqlAlchemyRecalculoSeguimiento,
)
from infrastructure.database.session_factory import SessionFactory
from infrastructure.database.sqlalchemy_festivos_repository import (
    SqlAlchemyFestivosRepository,
)
from infrastructure.database.sqlalchemy_jornada_repository import (
    SqlAlchemyJornadaRepository,
)
from infrastructure.database.sqlalchemy_parte_repository import (
    SqlAlchemyParteRepository,
)
from infrastructure.sesame.festivos_sesame_hr import FestivosSesameHr
from infrastructure.sesame.sesame_hr_client import SesameHrClient
from infrastructure.sigrid.sigrid_api_client import SigridApiClient

logger = logging.getLogger(__name__)


def construir_calendario(
    settings: Settings, repositorio: Any = None
) -> CalendarioLaboralPort:
    """El calendario laboral que usara el computo de extras (F-003, F-032).

    Con Sesame HR configurado (SESAME_BASE_URL y SESAME_TOKEN), los
    festivos de cada trabajador GUARDADOS en `festivos_trabajador`
    (`repositorio`), con el JSON local de respaldo para quien no tiene
    fila (DA19 = B). Las pasadas no llaman nunca a Sesame (R14): la tabla
    la llena el refresco de la ingesta. Sin Sesame, el JSON de siempre y
    ni se lee la tabla (R12).

    Esta funcion vive fuera de `build_app` porque `build_app` monta la
    SessionFactory contra PostgreSQL y no se puede levantar en la suite;
    el cableado del calendario si tiene que estar cubierto.
    """
    respaldo = JsonCalendarioLaboral(path=settings.calendario_laboral_path)
    if not settings.sesame_enabled:
        logger.info(
            "[sesame][wiring] DESACTIVADO (faltan SESAME_BASE_URL/"
            "SESAME_TOKEN); los "
            "festivos salen del JSON local %s.",
            settings.calendario_laboral_path,
        )
        return respaldo
    if repositorio is None:
        raise ValueError(
            "con Sesame el calendario necesita el repositorio de "
            "festivos_trabajador")
    logger.info(
        "[sesame][wiring] CABLEADO base_url=%s token_len=%s "
        "festivos_minimos=%s festivos=tabla (respaldo: %s)",
        settings.sesame_base_url, len(settings.sesame_token or ""),
        settings.sesame_festivos_minimos, settings.calendario_laboral_path,
    )
    return TablaCalendarioLaboral(repositorio=repositorio, respaldo=respaldo)


def construir_refresco_festivos(
    settings: Settings, repositorio: Any, calendario: CalendarioLaboralPort
) -> RefrescoFestivos | None:
    """El refresco de festivos de la ingesta (F-032, R4); None sin Sesame.

    Es el UNICO que habla con Sesame HR (F-077): su `cliente` es el
    adaptador `FestivosSesameHr`, que resuelve el DNI con el indice de
    empleados y pide sus festivos. Tras guardar una fila vacia la cache
    del calendario (`olvidar`, R15), para que la pasada de esa misma
    ingesta ya la use.
    """
    if not settings.sesame_enabled:
        return None
    cliente = SesameHrClient(
        base_url=settings.sesame_base_url,   # type: ignore[arg-type]
        token=settings.sesame_token,         # type: ignore[arg-type]
        timeout_s=settings.sesame_timeout_s,
    )
    return RefrescoFestivos(
        cliente=FestivosSesameHr(cliente=cliente),
        repositorio=repositorio,
        minimo=settings.sesame_festivos_minimos,
        ahora_utc=lambda: datetime.now(timezone.utc),
        al_guardar=getattr(calendario, "olvidar", lambda: None),
    )


def construir_mapa_semanal(settings: Settings) -> dict[float, float]:
    """Mapa candef -> jornada semanal, validado AL ARRANCAR (F-015, R10).

    Se parsea aqui, en el cableado, y no dentro de `config/settings.py`:
    asi la validacion revienta el arranque (fail-fast) en vez de fallar en
    caliente en mitad de una pasada, y `config/` no acaba importando de
    `application/`.

    Un mapa mal escrito cambiaria el reparto ordinaria/extra de todos los
    partes sin que nadie lo note, asi que es preferible que el servicio no
    levante.
    """
    mapa = parsear_mapa_semanal(settings.jornada_semanal_por_candef)
    logger.info(
        "[jornada][wiring] mapa candef -> jornada semanal: %s",
        ", ".join(f"{c:g}:{s:g}" for c, s in sorted(mapa.items())),
    )
    return mapa


def construir_alias_empresas(settings: Settings) -> dict[int, list[str]]:
    """Tabla versionada de alias del membrete (F-023, DA3), al ARRANCAR.

    Un fichero ausente o mal escrito revienta el arranque: un membrete que
    nadie sabe traducir en silencio mandaria los partes de las obras
    gemelas a la empresa equivocada o a revision sin que nadie supiera por
    que. PyYAML llega con `uvicorn[standard]`.
    """
    ruta = Path(settings.empresas_membrete_path)
    alias = parsear_alias(yaml.safe_load(ruta.read_text(encoding="utf-8")))
    logger.info(
        "[empresa-membrete][wiring] alias de %s empresa(s) desde %s: %s",
        len(alias), ruta, ", ".join(str(n) for n in sorted(alias)),
    )
    return alias


def construir_casado_sigrid(
    settings: Settings,
    *,
    repository: Any,
    jornadas: Any,
    mapa_semanal: dict[float, float],
    calendario: CalendarioLaboralPort | None = None,
) -> tuple[
    SigridApiClient | None,
    SigridMatcherProvider | None,
    PartidaConciliador | None,
    RecursoConciliador | None,
]:
    """Cliente de Sigrid, matchers y conciliadores; None sin credenciales.

    Separada de `build_app` (que monta PostgreSQL) para poder probar el
    cableado de F-023: sin `SIGRID_EMPRESA`, con la tabla de alias del
    membrete y con el conciliador usando el MISMO indice de personas que
    la ingesta (`indice_provider`). F-032: `calendario` es el que cablea
    `build_app` (el mismo cuya cache invalida el refresco); sin el, el de
    `construir_calendario(settings)`.
    """
    if not settings.sigrid_credentials_present:
        logger.warning(
            "[svc3][wiring] Sigrid NO cableado (faltan SIGRID_API_*). "
            "El parte se persistira SIN casar empleado/obra/codigo de hora."
        )
        return None, None, None, None
    sigrid_client = SigridApiClient(
        base_url=settings.sigrid_api_base_url,        # type: ignore[arg-type]
        function_key=settings.sigrid_api_function_key,  # type: ignore[arg-type]
        database=settings.sigrid_api_database,        # type: ignore[arg-type]
        timeout_s=settings.sigrid_api_timeout_s,
        max_rows=settings.sigrid_api_max_rows,
    )
    matcher_provider = SigridMatcherProvider(
        lookup=sigrid_client,
        empleado_min_score=settings.empleado_min_score,
        obra_min_score=settings.obra_min_score,
        default_hora_normal_cod=settings.default_hora_normal_cod,
        default_hora_extra_cod=settings.default_hora_extra_cod,
        alias_empresas=construir_alias_empresas(settings),
    )
    # Conciliacion de partidas: usa el mismo cliente Sigrid (lee obrparpar
    # por obra) y el repositorio (lee registros / escribe el casado).
    partida_conciliador = PartidaConciliador(
        repository=repository,
        lookup=sigrid_client,
        # F-072 (R20): las lineas sin marca de una obra agrupada, a `sin`.
        ajustes=settings.obras_agrupadas,
    )
    # Conciliacion de recurso/parte de trabajo (mismo cliente Sigrid:
    # lee reshor + hmo por obra; las fichas y recursos, del indice del
    # proveedor; el repositorio lee/escribe el casado).
    recurso_conciliador = RecursoConciliador(
        repository=repository,
        lookup=sigrid_client,
        calendario=(calendario if calendario is not None
                    else construir_calendario(settings)),
        jornada_ordinaria_horas=settings.jornada_ordinaria_horas,
        candef_minimo=settings.candef_minimo_valido,
        mapa_semanal=mapa_semanal,
        jornadas=jornadas,
        jornada_cache_ttl_s=settings.jornada_cache_ttl_s,
        indice_provider=matcher_provider.indice,
        # F-046 (DA2): el reajuste en Sigrid, apagado por defecto.
        reajuste=settings.reparto_reajuste,
        # F-089 (R13): juntar lo guardado, encendido por defecto.
        juntar_guardadas=settings.juntar_guardadas,
    )
    logger.info(
        "[svc3][wiring] Sigrid CABLEADO base_url=%s db=%s (todas las "
        "empresas)",
        settings.sigrid_api_base_url,
        settings.sigrid_api_database,
    )
    return (sigrid_client, matcher_provider, partida_conciliador,
            recurso_conciliador)


def construir_entradas(settings: Settings,
                       sigrid_client: Any) -> ResolutorEntradas | None:
    """F-072: el resolutor de entradas de obras agrupadas, con el MISMO
    cliente de Sigrid del casado. None sin Sigrid o con postventa y VAR
    apagados (R3: el casado de obra es el de siempre)."""
    ajustes = settings.obras_agrupadas
    if sigrid_client is None or not ajustes.activo:
        logger.info("[svc3][wiring] obras agrupadas APAGADAS")
        return None
    logger.info(
        "[svc3][wiring] obras agrupadas ENCENDIDAS postventa=%s var=%s "
        "desde=%s", ajustes.postventa_cod, ajustes.var_cod, ajustes.var_desde)
    return ResolutorEntradas(lookup=sigrid_client, ajustes=ajustes)


def build_app(settings: Settings) -> FastAPI:
    # ----------------------------------------------------------- #
    # Jornada del dia (F-015). Lo PRIMERO: si el mapa esta mal, mejor
    # no levantar el servicio que repartir mal las horas.
    # ----------------------------------------------------------- #
    mapa_semanal = construir_mapa_semanal(settings)

    # ----------------------------------------------------------- #
    # Persistencia.
    # ----------------------------------------------------------- #
    session_factory = SessionFactory(
        database_url=settings.database_url,
        admin_database_url=settings.admin_database_url,
        target_database_name=settings.pg_db,
    )
    repository = SqlAlchemyParteRepository(session_factory)
    # F-046 (R18): espera maxima por el candado de la pasada.
    repository.candado_espera_s = settings.candado_espera_s
    repository.initialize()

    # ----------------------------------------------------------- #
    # Festivos (F-032): con Sesame, la tabla `festivos_trabajador` como
    # calendario y el refresco en la ingesta; sin el, el JSON.
    # ----------------------------------------------------------- #
    festivos_repo = SqlAlchemyFestivosRepository(session_factory)
    calendario = construir_calendario(settings, festivos_repo)
    refresco_festivos = construir_refresco_festivos(
        settings, festivos_repo, calendario)

    # ----------------------------------------------------------- #
    # Sigrid (casado). Solo si hay credenciales.
    # ----------------------------------------------------------- #
    (sigrid_client, matcher_provider, partida_conciliador,
     recurso_conciliador) = (
        construir_casado_sigrid(
            settings, repository=repository,
            jornadas=SqlAlchemyJornadaRepository(session_factory),
            mapa_semanal=mapa_semanal,
            calendario=calendario,
        )
    )

    # SharePoint (best-effort). Solo si hay GRAPH_KEY + config del modo.
    sharepoint_uploader = None
    if settings.sharepoint_enabled:
        from infrastructure.storage.sharepoint_parte_storage import (
            SharePointParteStorage,
        )
        sharepoint_uploader = SharePointParteStorage(
            graph_key=settings.graph_key,            # type: ignore[arg-type]
            timeout_s=settings.graph_timeout_s,
            mode=settings.sharepoint_mode,
            drive_id=settings.sharepoint_drive_id,
            folder_url=settings.sharepoint_folder_url,
            hostname=settings.sharepoint_hostname,
            site_path=settings.sharepoint_site_path,
            drive_name=settings.sharepoint_drive_name,
            folder_root=settings.sharepoint_folder_root,
            create_link=settings.sharepoint_create_link,
            link_type=settings.sharepoint_link_type,
            link_scope=settings.sharepoint_link_scope,
        )
        logger.info(
            "[svc3][wiring] SharePoint CABLEADO mode=%s root=%s",
            settings.sharepoint_mode, settings.sharepoint_folder_root,
        )
    else:
        logger.info(
            "[svc3][wiring] SharePoint NO cableado (falta GRAPH_KEY o config). "
            "El parte se guarda sin archivar el PDF."
        )

    # F-043 (R33) / F-047 (R10): UN adaptador de seguimiento, el mismo para
    # el pipeline (marca el parte nuevo) y para el worker (app.state).
    recalculo_seguimiento = SqlAlchemyRecalculoSeguimiento(session_factory)
    pipeline = PersistPartePipeline(
        repository=repository,
        normalizer=ParteNormalizer(
            jornada_ordinaria_horas=settings.jornada_ordinaria_horas,
            # F-051 (R14): interruptor de la tabla dispersa.
            revisar_tabla_dispersa=settings.revisar_tabla_dispersa,
        ),
        matcher_provider=matcher_provider,
        sharepoint_uploader=sharepoint_uploader,
        partida_conciliador=partida_conciliador,
        recurso_conciliador=recurso_conciliador,
        recalculo_seguimiento=recalculo_seguimiento,
        refresco_festivos=refresco_festivos,
        entradas=construir_entradas(settings, sigrid_client),
    )

    # ----------------------------------------------------------- #
    # FastAPI.
    # ----------------------------------------------------------- #
    app = FastAPI(
        title="Partes Persistence API",
        version=settings.service_version,
    )
    # Expuesto para que el worker (main_worker.py) reutilice el mismo wiring.
    app.state.pipeline = pipeline
    # F-042 (R18): el worker lo usa para los mensajes de recalculo de sv4;
    # None sin Sigrid cableado.
    app.state.recurso_conciliador = recurso_conciliador
    # F-043 (R33): el worker marca con el el recalculo «terminado».
    app.state.recalculo_seguimiento = recalculo_seguimiento

    @app.get("/health")
    def health() -> Dict[str, Any]:
        return {
            "ok": True,
            "service": "partes-persister",
            "version": settings.service_version,
            "database": settings.pg_db,
            "sigrid_wired": settings.sigrid_credentials_present,
        }

    @app.post("/admin/reconciliar-recursos")
    def reconciliar_recursos() -> Dict[str, Any]:
        """Re-dispara la conciliacion de recurso/parte sobre TODOS los
        partes activos: revierte los extra-auto previos y recalcula el
        reparto ordinarias/extra aplicando fin de semana y festivos. Util
        para aplicar cambios de calendario sin reprocesar el lote."""
        if recurso_conciliador is None:
            return {
                "ok": False,
                "error": "Sigrid no cableado (faltan SIGRID_API_*).",
            }
        try:
            res = recurso_conciliador.conciliar_todos()
            return {"ok": True, **res}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

    @app.get("/diag/sharepoint")
    def diag_sharepoint() -> Dict[str, Any]:
        """Diagnostico del archivado en SharePoint: si esta activado, si el
        uploader esta cableado, y una prueba EN VIVO contra Graph que
        devuelve el error concreto (auth / drive inexistente / sin permiso).
        """
        info: Dict[str, Any] = {
            "enabled": settings.sharepoint_enabled,
            "uploader_wired": sharepoint_uploader is not None,
            "mode": settings.sharepoint_mode,
            "folder_root": settings.sharepoint_folder_root,
            "has_graph_key": bool((settings.graph_key or "").strip()),
            "has_drive_id": bool((settings.sharepoint_drive_id or "").strip()),
            "has_folder_url": bool((settings.sharepoint_folder_url or "").strip()),
            "has_site_path": bool(
                (settings.sharepoint_hostname or "").strip()
                and (settings.sharepoint_site_path or "").strip()
            ),
        }
        if sharepoint_uploader is None:
            info["probe"] = {
                "ok": False,
                "reason": "uploader NO cableado: sharepoint_enabled es False "
                          "(falta GRAPH_KEY o la config del modo).",
            }
            return info
        try:
            info["probe"] = {"ok": True, **sharepoint_uploader.probe()}
        except Exception as exc:  # noqa: BLE001
            info["probe"] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        return info

    @app.get("/diag/partidas/{obra_ide}")
    def diag_partidas(obra_ide: int) -> Dict[str, Any]:
        """Diagnostico del casado de partidas de una obra: lee ``obrparpar``
        en vivo, construye el arbol y muestra el conteo de hojas por capitulo
        (CD/CI/CP/OTRO) y las partidas hoja de CI/CD, para ver por que casa o
        no (p.ej. si CI sale 0, el problema es la clasificacion/los datos)."""
        if sigrid_client is None:
            return {"ok": False, "error": "Sigrid no cableado (faltan SIGRID_API_*)."}
        from application.services.partida_catalog import (
            build_arbol_partidas,
            partidas_hoja,
        )
        try:
            filas = sigrid_client.fetch_partidas_obra(obra_ide)
        except Exception as exc:  # noqa: BLE001
            return {
                "ok": False, "obra_ide": obra_ide,
                "error": f"fetch_partidas_obra fallo: {exc!r}",
            }
        nodos = build_arbol_partidas(filas)
        por_cat: Dict[str, int] = {}
        for n in nodos.values():
            if n.es_hoja and n.activa:
                por_cat[n.categoria] = por_cat.get(n.categoria, 0) + 1

        def _muestra(lst):
            return [
                {"cod": n.cod, "res": n.res, "ruta": n.ruta_capitulos}
                for n in lst[:40]
            ]

        return {
            "ok": True,
            "obra_ide": obra_ide,
            "obrparpar_filas": len(filas),
            "nodos": len(nodos),
            "hojas_activas_por_categoria": por_cat,
            "ci_hojas": _muestra(partidas_hoja(nodos, categoria="CI")),
            "cd_hojas_muestra": _muestra(partidas_hoja(nodos, categoria="CD")),
            # primeras filas crudas para inspeccionar codigos/descripciones
            "raw_muestra": [
                {"ide": f.ide, "padide": f.padide, "cod": f.cod, "res": f.res}
                for f in filas[:25]
            ],
        }

    @app.post("/v1/partes/persist")
    async def persist(
        file: UploadFile = File(...),
        extraction_json: str = Form(...),
        context_json: str = Form("{}"),
    ) -> Dict[str, Any]:
        file_bytes = await file.read()
        if not file_bytes:
            raise HTTPException(status_code=400, detail="Archivo vacio.")

        try:
            extraction_envelope = json.loads(extraction_json)
        except Exception as exc:
            raise HTTPException(
                status_code=400, detail=f"extraction_json invalido: {exc}"
            ) from exc
        try:
            context = json.loads(context_json or "{}")
        except Exception as exc:
            raise HTTPException(
                status_code=400, detail=f"context_json invalido: {exc}"
            ) from exc

        try:
            result = pipeline.run(
                PersistParteRequest(
                    filename=file.filename or "document.bin",
                    mime_type=file.content_type or "application/octet-stream",
                    file_bytes=file_bytes,
                    extraction_envelope=extraction_envelope,
                    context=context if isinstance(context, dict) else {},
                )
            )
            return asdict(result)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            logger.exception(
                "[svc3] persist FALLO filename=%s; devolviendo 500.",
                file.filename,
            )
            raise HTTPException(
                status_code=500, detail=f"Error persistiendo parte: {exc}"
            ) from exc

    return app

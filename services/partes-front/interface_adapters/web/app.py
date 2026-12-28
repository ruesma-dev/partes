# interface_adapters/web/app.py
"""Portal de revision de partes de trabajo (sv4).

Paginas:
  GET /                       -> redirige a /trabajadores
  GET /trabajadores           -> una linea por TRABAJADOR (agregado)
  GET /trabajadores/{key}     -> detalle: una linea por REGISTRO horario
  GET /partes                 -> una linea por PARTE DIARIO
  GET /partes/{document_id}   -> detalle del parte (empleados + firma + aprobar)

APIs / acciones:
  GET   /api/sigrid/tipos-hora            -> opciones del desplegable auxhor
  PATCH /api/registros/{id}/hora          -> fija el codigo de hora (auxhor)
  PATCH /api/registros/{id}               -> edita tipo_hora / horas
  POST  /documents/{id}/approve|unapprove|delete  (form -> redirect 'back')
"""
from __future__ import annotations

import html
import json
import logging
import os
import time
import uuid
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlencode

import httpx
import yaml
from fastapi import Body, FastAPI, Form, HTTPException, Query, Request
from fastapi.responses import (
    HTMLResponse,
    JSONResponse,
    RedirectResponse,
    Response,
)
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field, field_validator

from application.services.comprobacion_sigrid import (
    ComprobacionSigrid,
    RegistroComprobaciones,
)
from application.services.congelacion import CongeladoError
from application.services.sincronizar_ambito import (
    SincronizadorAmbito,
    motivo_no_sincronizable,
)
from application.services.parte_vacio import DuplicadoActivoError
from application.services.papelera_filtros import (
    MAX_IDS_VACIAR,
    FiltroNoValido,
    FiltroPapelera,
    a_dict as filtro_a_dict,
    describir as describir_filtro,
    leer_filtro,
)
from application.services.partes_con_problemas import (
    TEXTOS as TEXTOS_PROBLEMAS,
    ChoqueRecuperarError,
    NoRecuperableError,
)
from application.services.seguimiento_recalculo import MOTIVO_NUEVO
from application.services.edicion_celda import (
    MOTIVO_CELDA_CAMBIADA,
    Cambio,
    CeldaInvalida,
)
from application.services.tipo_hora_matcher import TipoHoraMatcher
from application.services.reparto_aviso import (
    DECISION_APLICAR,
    DECISIONES,
    ESTADO_APLICANDO,
    ESTADO_PENDIENTE,
    RepartoCambiadoError,
    RepartoEnCursoError,
    bloque_repartos,
    payload_reajuste,
)
from application.services.incidencias_horas import (
    Incompatibilidad,
    TablaIncidencias,
    parsear_tabla,
    resumen_por_dia,
)
from application.services.tipo_hora_catalog import TipoHoraCatalog
from application.services.clase_hora import (
    es_hora_extra,
    tipo_hora_de_codigo,
)
from application.services.conversion_clase import (
    Incoherencia,
    error_de_codigo,
    incoherencia,
)
from application.services.calendar_builder import (
    MODE_NOMINA,
    build_calendar,
    build_period_options,
    normalize_mode,
    parse_period_key,
    DayObra,
)
from application.services.calendario_provider import CalendarioProvider
from application.services.holiday_provider import HolidayProvider
from application.services.jornada_admin import (
    ABREVIATURA_DIA,
    DIAS as DIAS_JORNADA,
    JornadaInvalida,
    a_hasta_exclusivo,
    buscar_solape,
    describir_conflicto,
    entrada_desde_fila,
    normalizar_entrada,
    ultimo_dia_incluido_de_fila,
    validar_entrada,
    validar_vigencia,
)
from application.services.jornada_provider import JornadaEmpleadoProvider
from application.services.text_match import normalize_dni
from application.services.jornada_resolver import (
    candef_valido,
    detalle_jornada_dia,
    jornada_dia,
    jornada_efectiva,
    parsear_mapa_semanal,
)
from config.settings import Settings
from infrastructure.database.parte_repository import (
    ACCIONES_DESHACER_EDICION,
    ParteReviewRepository,
    extras_por_jornada,
)
from infrastructure.database.session_factory import SessionFactory
from infrastructure.persistencia.recalculo_publisher import (
    ESTADO_FALLO,
    ESTADO_PEDIDO,
    MOTIVO_ALTA_MANUAL,
    MOTIVO_ANULA_REPARTO,
    MOTIVO_CAMBIO_CODIGO_HORA,
    MOTIVO_CAMBIO_FECHA,
    MOTIVO_CAMBIO_OBRA,
    MOTIVO_CAMBIO_PARTIDA,
    MOTIVO_CASADO_CONCILIACION,
    MOTIVO_CODIGO_INCIDENCIA,
    MOTIVO_DESHACER_CELDA,
    MOTIVO_DESHACER_CODIGO_INCIDENCIA,
    MOTIVO_DESHACER_EDICION,
    MOTIVO_DESHACER_FECHA,
    MOTIVO_DESHACER_JUNTA,
    MOTIVO_DESHACER_RECUPERAR,
    MOTIVO_DESHACER_TRABAJADOR,
    MOTIVO_EDICION_CELDA,
    MOTIVO_EDICION_LINEA,
    MOTIVO_NUEVA_EXTRA,
    MOTIVO_REAJUSTE,
    MOTIVO_REASIGNACION,
    MOTIVO_RECUPERAR_PARTE,
    MOTIVO_RESTAURAR_PAPELERA,
    MOTIVO_SINCRONIZAR,
    RecalculoPublisher,
    pedir_recalculo,
    peor_estado,
)
from infrastructure.transfer.resultado_sigrid import aplicar_resultado
from infrastructure.transfer.transfer_client import TransferClient
from infrastructure.transfer.transfer_queue_publisher import (
    TransferQueuePublisher,
)
from infrastructure.sigrid.sigrid_lookup_client import SigridLookupClient
from infrastructure.graph.token_provider import GraphTokenProvider
from interface_adapters.web.identidad import (
    CABECERA_ID,
    CABECERA_NOMBRE,
    CABECERA_TOKEN,
    actor_desde_cabeceras,
    clave_filtros,
    senal_de_despliegue,
)
from application.services.obra_catalog import ObraCatalog
from application.services.catalogo_entradas import CatalogoEntradas
from application.services.empleado_catalog import EmpleadoCatalog
from application.services.empresas import (
    NOMBRES_EMPRESA,
    nombre_empresa_o_vacio,
)
from application.services.recurso_catalog import (
    RecursoCatalog,
    asignacion_de,
)
from application.services import empleado_reconciler as recon
from application.services import franquicia as fq
from application.services.reparto_obras import (
    SEPARADOR_CLAVE,
    UMBRAL_PLEGADO,
    GrupoObra,
    agregar_ejecucion,
    agregar_preflight,
    listado_grupo,
    repartir_claves,
    totales,
)

logger = logging.getLogger(__name__)


@dataclass
class Preparado:
    """F-022: una aprobacion lista para sv5, ya repartida por obra.

    `claves` son las de pisar de cada grupo, sin su prefijo (R19); `datos`
    es lo que devolvio el repositorio (para `excluidas` y su detalle).
    """

    grupos: list[GrupoObra]
    claves: dict[str, list[str]]
    datos: dict
    # F-088 (R15): las claves de anadir de cada grupo, sin su prefijo.
    anadir: dict[str, list[str]] = field(default_factory=dict)

#: F-032 (R22, R25). Aviso del preflight de una obra con alguna linea sin
#: calendario de Sesame (trabajador sin fila en `festivos_trabajador`, o la
#: tabla sin leer): sus festivos salen del calendario local. Desde DA17 = B
#: es solo un aviso; el bloqueo de F-003 y su override se retiraron.
AVISO_SESAME = (
    "Sin calendario de Sesame para algun trabajador de esta obra: sus "
    "festivos salen del calendario local"
)

#: F-022 (DA11): ids por aprobacion con `ambito`. Una obra x mes ronda las
#: mil lineas; el tope evita que una peticion desbocada lea media base.
MAX_IDS_APROBACION = 5000

# Leyenda de incidencias (para mostrar el nombre largo del codigo).
_INCIDENCIAS = {
    "V": "Vacaciones",
    "B": "Baja enf. comun",
    "AT": "Accidente trabajo",
    "FJ": "Falta justificada",
    "F": "Falta no justif.",
    "H": "Huelga",
    "M": "Maternidad/Pat.",
}


def _fmt_horas(value: Any) -> str:
    if value is None or value == "":
        return "—"
    try:
        n = float(value)
    except (TypeError, ValueError):
        return "—"
    if n == int(n):
        return f"{int(n)} h"
    return f"{n:.2f}".replace(".", ",") + " h"


def _fmt_fecha(value: Any) -> str:
    """ISO 'YYYY-MM-DD' -> 'DD/MM/YYYY'."""
    if not value:
        return "—"
    s = str(value)
    parts = s.split("-")
    if len(parts) == 3:
        return f"{parts[2]}/{parts[1]}/{parts[0]}"
    return s


def _incidencia_label(codigo: Any) -> str:
    if not codigo:
        return ""
    return _INCIDENCIAS.get(str(codigo).upper(), str(codigo))


def _preview_error_html(*, title: str, message: str, external_url: str | None) -> str:
    safe_title = html.escape(title)
    safe_message = html.escape(message)
    link = ""
    if external_url:
        safe_url = html.escape(external_url)
        link = (
            f'<p><a href="{safe_url}" target="_blank" rel="noopener">'
            "Abrir el parte en SharePoint ↗</a></p>"
        )
    return f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><title>Vista previa no disponible</title>
<style>
 body{{font-family:Arial,Helvetica,sans-serif;background:#f4f5f6;color:#1d2024;
  margin:0;padding:24px;display:flex;align-items:center;justify-content:center;height:100vh;box-sizing:border-box}}
 .card{{max-width:560px;background:#fff;border:1px solid #dfe2e4;border-radius:12px;
  padding:24px;box-shadow:0 8px 24px rgba(29,32,36,.07)}}
 h1{{margin-top:0;font-size:18px}} p{{line-height:1.5;color:#4a4f55}}
 a{{color:#9f2842;text-decoration:none;font-weight:600}}
</style></head>
<body><div class="card"><h1>{safe_title}</h1><p>{safe_message}</p>{link}</div></body></html>"""


def _guess_pdf_media_type(name: str | None) -> str:
    n = (name or "").lower()
    if n.endswith(".pdf"):
        return "application/pdf"
    if n.endswith(".png"):
        return "image/png"
    if n.endswith(".jpg") or n.endswith(".jpeg"):
        return "image/jpeg"
    return "application/pdf"


class HoraPayload(BaseModel):
    hora_ide: int


class PartidaPayload(BaseModel):
    partida_ide: int | None = None
    partida_cod: str | None = None
    partida_res: str | None = None
    partida_capitulo: str | None = None


#: Tope de ids por peticion de comprobacion y de estado (F-024, R17/R28).
MAX_IDS_COMPROBAR = 5000

#: F-043 (R17): documentos por consulta de `GET /api/recalculo`.
MAX_IDS_RECALCULO = 50

#: F-086 (R6): lineas por llamada a `POST /api/registros/corregir-clase`.
LIMITE_CORREGIR_CLASE = 500

#: Origenes admitidos en el log de la comprobacion (R21). Cualquier otro
#: valor del navegador se registra como `boton`: el log no repite texto
#: libre que llegue de fuera.
ORIGENES_COMPROBACION = ("vista-obra", "vista-trabajador", "boton")


class ComprobarSigridPayload(BaseModel):
    registro_ids: list[int] = Field(min_length=1,
                                    max_length=MAX_IDS_COMPROBAR)
    forzar: bool = False
    origen: str | None = None


class SincronizarPayload(BaseModel):
    """F-052 (R7): `{vista, obra_key | worker_key, period, mode}`; lo
    valida `SincronizadorAmbito` (R15)."""
    ambito: dict[str, Any]


class ItemSincronizarPayload(BaseModel):
    """F-052 (R18): un item que el usuario vio, con su firma."""
    registro_id: int = Field(gt=0)
    firma: str = Field(min_length=1, max_length=64)


class AplicarSincronizarPayload(BaseModel):
    """F-052 (R18): `{accion, ambito, items}`; el tope de items
    (`SINCRONIZAR_MAX_ITEMS_ACCION`) y la accion los valida
    `SincronizadorAmbito.validar_peticion`."""
    accion: str
    ambito: dict[str, Any]
    items: list[ItemSincronizarPayload] = Field(min_length=1)


class ItemPartePapelera(BaseModel):
    """F-091 (R16): un parte que la papelera pinto, con su firma."""
    id: str = Field(min_length=1, max_length=36)
    borrado: str = Field(min_length=1, max_length=64)


class ItemLineaPapelera(BaseModel):
    """F-091 (R16): una linea suelta que la papelera pinto, con su firma."""
    id: int = Field(gt=0)
    borrado: str = Field(min_length=1, max_length=64)


class VaciarPapeleraPayload(BaseModel):
    """F-091 (R16, R19): lo que se ve y los filtros con que se vio. El
    tope sumando los dos tipos lo valida la ruta, tras quitar repetidos."""
    partes: list[ItemPartePapelera] = Field(default_factory=list,
                                            max_length=MAX_IDS_VACIAR)
    lineas: list[ItemLineaPapelera] = Field(default_factory=list,
                                            max_length=MAX_IDS_VACIAR)
    filtros: dict[str, str | None] = Field(default_factory=dict)


class EstadoAprobacionPayload(BaseModel):
    registro_ids: list[int] = Field(min_length=1,
                                    max_length=MAX_IDS_COMPROBAR)


class FechaPayload(BaseModel):
    fecha: str  # ISO 'YYYY-MM-DD' (input date) o 'DD/MM/YYYY'


class RecuperarPayload(BaseModel):
    """F-084 (R17): fecha opcional; vacia o ausente = sin cambio."""

    fecha: str | None = None


class ObraPayload(BaseModel):
    codigo: str
    ide: int | None = None
    nombre: str | None = None
    # F-072 (R27): con la partida, la obra elegida es una ENTRADA de la obra
    # agrupada `ide`.
    partida_ide: int | None = None

    @field_validator("codigo", mode="before")
    @classmethod
    def _codigo_str(cls, v: object) -> str:
        return str(v or "").strip()


def _parse_fecha_to_iso_int(value: str) -> tuple[str, int] | None:
    """Acepta 'YYYY-MM-DD' (input date) o 'DD/MM/YYYY' -> (iso, YYYYMMDD)."""
    s = (value or "").strip()
    if not s:
        return None
    y = m = d = None
    if "-" in s and len(s.split("-")[0]) == 4:
        parts = s.split("-")
        if len(parts) == 3:
            y, m, d = parts
    elif "/" in s:
        parts = s.split("/")
        if len(parts) == 3:
            d, m, y = parts
    if y is None or m is None or d is None:
        return None
    try:
        yi, mi, di = int(y), int(m), int(d)
        from datetime import date
        date(yi, mi, di)  # valida
    except (TypeError, ValueError):
        return None
    return f"{yi:04d}-{mi:02d}-{di:02d}", yi * 10000 + mi * 100 + di


class CeldaLinea(BaseModel):
    """F-049 (R7): una línea no congelada de la celda, como se abrió
    (`antes`) y como queda (`horas`; None vale `antes`)."""

    id: int
    antes: float
    horas: float | None = None


class CeldaPayload(BaseModel):
    """F-049 (R7, R11): el guardado de una celda de la matriz de obra.
    Pydantic da el 422 si falta una clave o la fecha no es ISO."""

    obra_key: str = Field(min_length=1)
    worker_key: str = Field(min_length=1)
    fecha: date
    lineas: list[CeldaLinea]
    nueva_ordinaria: float | None = None
    nueva_extra: float | None = None


class RegistroEditPayload(BaseModel):
    tipo_hora: str | None = None
    horas: float | None = None

    @field_validator("horas", mode="before")
    @classmethod
    def _num_or_none(cls, v: object) -> float | None:
        if v is None:
            return None
        if isinstance(v, (int, float)):
            return float(v)
        s = str(v).strip()
        if not s or s == "\u2014":
            return None
        if "," in s:
            s = s.replace(".", "").replace(",", ".")
        try:
            return float(s)
        except ValueError:
            return None

    @field_validator("tipo_hora", mode="before")
    @classmethod
    def _str_or_none(cls, v: object) -> str | None:
        if v is None:
            return None
        s = str(v).strip()
        return s or None


def _borradas_sigrid(registros) -> int:
    """F-024 (R24): lineas de la vista que ya no estan en Sigrid."""
    return sum(1 for r in registros
               if (r.sigrid_estado or "").strip().lower() == "borrado_sigrid")


def _as_int(value: Any) -> int | None:
    """Coacciona a int tolerando str/float; None si no es convertible."""
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


#: Raiz del servicio: contra ella se resuelven las rutas relativas de los
#: ficheros de datos versionados (`config/*.yaml`).
RAIZ_SERVICIO = Path(__file__).resolve().parents[2]


def construir_tabla_incidencias(settings: Settings) -> TablaIncidencias:
    """F-025 (R1, R2): la tabla versionada de clases de incidencia.

    Se lee AL ARRANCAR y un fallo lo tumba (como la tabla del membrete de
    sv3): una incidencia mal clasificada en silencio dejaria pasar a Sigrid
    horas en un dia de baja, o bloquearia dias correctos sin que nadie
    supiera por que. PyYAML llega con `uvicorn[standard]`.
    """
    ruta = Path(settings.incidencias_path)
    if not ruta.is_absolute():
        ruta = RAIZ_SERVICIO / ruta
    try:
        texto = ruta.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(
            f"incidencias: no se puede leer {ruta}: {exc}") from exc
    try:
        datos = yaml.safe_load(texto)
    except yaml.YAMLError as exc:
        raise ValueError(
            f"incidencias: no se puede parsear {ruta}: {exc}") from exc
    tabla = parsear_tabla(datos)
    logger.info(
        "[incidencias][wiring] clases desde %s: %s", ruta,
        ", ".join(f"{c.letra}={c.sigrid}:{c.clase}"
                  for c in tabla.por_letra.values()),
    )
    return tabla


def build_app(
    settings: Settings,
    *,
    repository: ParteReviewRepository | None = None,
    transfer_client: TransferClient | None = None,
    publisher: TransferQueuePublisher | None = None,
    cola_cliente=None,
    calendario_provider: CalendarioProvider | None = None,
    jornada_provider: JornadaEmpleadoProvider | None = None,
    recalculo_publisher: RecalculoPublisher | None = None,
) -> FastAPI:
    """Portal de revision.

    Los colaboradores se pueden inyectar (repositorio, cliente HTTP de
    sv5, publisher de `q-transfer`, cliente de cola para la gestion de
    poison, proveedor de calendario, proveedor de excepciones de
    jornada y publisher del recalculo de extras de F-042). Sin inyeccion se construyen desde `settings`, que es lo que
    hace `main.py`; con ella, la suite levanta la app sin PostgreSQL, sin
    red y sin Storage.
    """
    # Jornada del DIA (F-015). Lo PRIMERO: un mapa mal escrito cambiaria
    # los avisos de jornada incompleta de todo el portal en silencio, asi
    # que es preferible que la app no levante (fail-fast, R10). Se parsea
    # aqui y no en `config/settings.py` para no invertir las capas.
    mapa_semanal = parsear_mapa_semanal(settings.jornada_semanal_por_candef)
    logger.info(
        "[jornada][wiring] mapa candef -> jornada semanal: %s",
        ", ".join(f"{c:g}:{v:g}" for c, v in sorted(mapa_semanal.items())),
    )
    # F-025: clases de incidencia, tambien fail-fast (R2).
    tabla_incidencias = construir_tabla_incidencias(settings)

    if repository is None:
        session_factory = SessionFactory(
            database_url=settings.database_url,
            admin_database_url=settings.admin_database_url,
            target_database_name=settings.pg_db,
            auto_create_database=settings.auto_create_database,
        )
        repository = ParteReviewRepository(session_factory)
        tables_ready = repository.initialize()
    else:
        tables_ready = True

    sigrid_client: SigridLookupClient | None = None
    if settings.sigrid_lookup_enabled:
        sigrid_client = SigridLookupClient(
            base_url=settings.sigrid_api_base_url,          # type: ignore[arg-type]
            function_key=settings.sigrid_api_function_key,  # type: ignore[arg-type]
            database=settings.sigrid_api_database,          # type: ignore[arg-type]
            timeout_s=settings.sigrid_api_timeout_s,
            max_rows=settings.sigrid_api_max_rows,
        )
        logger.info(
            "[sigrid-lookup][wiring] CABLEADO base_url=%s database=%s",
            settings.sigrid_api_base_url, settings.sigrid_api_database,
        )
    else:
        logger.info(
            "[sigrid-lookup][wiring] DESACTIVADO (faltan SIGRID_API_*); "
            "el desplegable de codigo de hora quedara vacio."
        )
    catalog = TipoHoraCatalog(client=sigrid_client)
    obra_catalog = ObraCatalog(client=sigrid_client)
    # F-072 (R25): las entradas de las obras agrupadas (vacio si apagado).
    catalogo_entradas = CatalogoEntradas(
        obra_catalog=obra_catalog, sigrid_client=sigrid_client,
        ajustes=settings.obras_agrupadas)
    empleado_catalog = EmpleadoCatalog(client=sigrid_client)
    # F-035: recursos activos de clase persona para los selectores.
    recurso_catalog = RecursoCatalog(client=sigrid_client)

    # Token provider de Graph para el visor de PDF (descarga desde SharePoint).
    graph_token_provider: GraphTokenProvider | None = None
    if settings.preview_enabled:
        graph_token_provider = GraphTokenProvider(
            settings.graph_key, settings.graph_timeout_s  # type: ignore[arg-type]
        )
        logger.info("[preview][wiring] Visor de PDF CABLEADO (Graph).")
    else:
        logger.info(
            "[preview][wiring] Visor de PDF DESACTIVADO (falta GRAPH_KEY)."
        )

    # Festivos. El respaldo (libreria `holidays` + extras) sigue siendo
    # el de siempre; con FESTIVOS_SESAME_ENABLED, el proveedor lo antepone
    # con los festivos de cada trabajador GUARDADOS en `festivos_trabajador`
    # (F-032: los escribe sv3 al ingerir; F-077: sv4 no llama a Sesame
    # para nada) y deja el respaldo para quien no tiene fila, con aviso y
    # sin bloqueo (DA17 = B).
    holiday_provider = HolidayProvider(
        enabled=settings.holidays_enabled,
        subdiv=settings.holidays_subdiv,
        extra_iso=settings.holidays_extra_list,
    )
    if calendario_provider is None:
        if settings.sesame_enabled:
            logger.info("[sesame][wiring] CABLEADO festivos=tabla "
                        "(sv4 no llama a Sesame)")
        else:
            logger.info(
                "[sesame][wiring] DESACTIVADO (FESTIVOS_SESAME_ENABLED=false);"
                " los festivos salen del respaldo local."
            )
        calendario_provider = CalendarioProvider(
            activo=settings.sesame_enabled,
            respaldo_holiday_name=holiday_provider.name,
            leer_festivos=repository.list_festivos_trabajador,
        )

    # Excepciones de jornada (`empleado_jornada`). La tabla nace vacia:
    # mientras no tenga filas, el proveedor devuelve None y la jornada de
    # cada dia sale del mapa. Si la lectura falla, las vistas se sirven
    # igual con la jornada derivada (R17).
    if jornada_provider is None:
        jornada_provider = JornadaEmpleadoProvider(
            repository.list_jornadas_empleado,
            ttl_seconds=settings.jornada_cache_ttl_s,
        )

    # Cliente del servicio de REGISTRO en Sigrid (partes-transfer, sv5).
    # Sigue siendo el canal SINCRONO: preflight y pisado de conflictos.
    if transfer_client is None and settings.transfer_enabled:
        transfer_client = TransferClient(
            base_url=settings.transfer_base_url,
            timeout_s=settings.transfer_timeout_s,
        )
        logger.info("[transfer][wiring] CABLEADO base_url=%s",
                    settings.transfer_base_url)
    elif transfer_client is None:
        logger.info("[transfer][wiring] DESHABILITADO (falta TRANSFER_BASE_URL)")

    # F-024: comprobacion de lineas `registrado` contra Sigrid (via sv5).
    # UNA por proceso: su registro de comprobaciones recientes (R19) es lo
    # que evita que cada recarga de una vista vuelva a preguntar a sv5.
    comprobacion_sigrid: ComprobacionSigrid | None = None
    if transfer_client is not None:
        comprobacion_sigrid = ComprobacionSigrid(
            repository=repository, transfer_client=transfer_client,
            lote=settings.comprobacion_sigrid_lote,
            timeout_s=settings.comprobacion_sigrid_timeout_s,
            recientes=RegistroComprobaciones(
                ttl_s=settings.comprobacion_sigrid_ttl_s),
        )

    # F-052: sincronizar con Sigrid (via sv5, solo lectura). UNO por
    # proceso: su candado por ambito es el de R29. En modo seco (DA18, por
    # defecto) no escribe nada en la base `partes`.
    sincronizador: SincronizadorAmbito | None = None
    if transfer_client is not None:
        sincronizador = SincronizadorAmbito(
            repository=repository, transfer_client=transfer_client,
            comprobacion=comprobacion_sigrid,
            timeout_s=settings.sincronizar_timeout_s,
            seco=settings.sincronizar_seco,
            lote_comprobar=settings.comprobacion_sigrid_lote,
            timeout_comprobar_s=settings.comprobacion_sigrid_timeout_s,
            max_items_accion=settings.sincronizar_max_items_accion)
        logger.info("[sincronizar][wiring] CABLEADO seco=%s timeout_s=%s",
                    settings.sincronizar_seco, settings.sincronizar_timeout_s)

    # F-042: peticion de recalculo de extras a sv3 por `q-persistencia`,
    # con el MISMO cliente de cola de la gestion de poison (R10). Sin cola
    # (local sin Azurite) no hay publicador y la fecha se guarda igual (R4).
    if recalculo_publisher is None and cola_cliente is not None:
        recalculo_publisher = RecalculoPublisher(
            cola=cola_cliente, cola_persistencia=settings.cola_persistencia)

    def _pedir_recalculo_seguido(document_id: str, motivo: str,
                                 solicitado_por: str | None) -> str:
        """F-043 (R12-R15): `pedir_recalculo` de F-042 con seguimiento.

        Con publicador, ANTES de publicar se confirma en el documento un
        `recalculo_pedido_id` nuevo: sv3 lo lee antes de su pasada y lo
        marca «terminado» al acabar; mientras tanto el parte esta en
        espera. Si publicar falla, la marca se quita (si sigue siendo
        esta). Marcar o anular que fallan solo dejan un WARNING: la
        respuesta es la de F-042 (R14, R16).
        """
        marcado: str | None = None
        if recalculo_publisher is not None:
            peticion_id = str(uuid.uuid4())
            try:
                if repository.marcar_recalculo_pedido(
                        document_id, peticion_id=peticion_id):
                    marcado = peticion_id
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "[recalculo] no se pudo marcar el pedido de recalculo "
                    "document_id=%s (%s); el parte no quedara en espera.",
                    document_id, type(exc).__name__)
        estado = pedir_recalculo(
            recalculo_publisher, document_id=document_id, motivo=motivo,
            solicitado_por=solicitado_por)
        if estado == ESTADO_FALLO and marcado is not None:
            try:
                repository.anular_recalculo_pedido(document_id,
                                                   peticion_id=marcado)
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "[recalculo] no se pudo anular la marca del recalculo "
                    "document_id=%s (%s); el parte esperara hasta vencer.",
                    document_id, type(exc).__name__)
        return estado

    def _pedir_recalculo_suelto(document_id: str, motivo: str,
                                solicitado_por: str | None) -> str:
        """F-089 (R16, DA3): `pedir_recalculo` SIN seguimiento: no marca el
        pedido, asi que el parte no queda «recalculando» y la siguiente
        edicion no da 409. sv3 junta solo en este parte (R11)."""
        return pedir_recalculo(
            recalculo_publisher, document_id=document_id, motivo=motivo,
            solicitado_por=solicitado_por)

    def _pedir_recalculo_compartido(
            ids: list[str], motivo: str,
            solicitado_por: str | None) -> tuple[str, str | None]:
        """F-049 (R23, R39, DA13-C): UN recálculo para varios partes.

        Con la forma de `_pedir_recalculo_seguido`: con publicador, un
        pedido nuevo (uuid4) se confirma en TODOS los documentos en una
        sentencia antes de publicar UN mensaje con `document_id` = el
        primero (los tocados van delante); sv3 hace una pasada completa y
        marca terminado todo documento con ese pedido (R41). Si publicar
        falla, se quita donde siga siendo ese. Marcar o anular que fallan
        solo dejan un WARNING. Devuelve `(estado, pedido)`; el pedido es
        None si no se marcó ningún documento.
        """
        unicos = list(dict.fromkeys(i for i in ids if i))
        marcado: str | None = None
        if recalculo_publisher is not None:
            peticion_id = str(uuid.uuid4())
            try:
                if repository.marcar_recalculo_pedido_compartido(
                        unicos, peticion_id=peticion_id):
                    marcado = peticion_id
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "[recalculo] no se pudo marcar el pedido compartido en "
                    "%s documento(s) (%s); no quedaran en espera.",
                    len(unicos), type(exc).__name__)
        estado = pedir_recalculo(
            recalculo_publisher, document_id=unicos[0], motivo=motivo,
            solicitado_por=solicitado_por)
        if estado == ESTADO_FALLO and marcado is not None:
            try:
                repository.anular_recalculo_pedido_compartido(
                    unicos, peticion_id=marcado)
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "[recalculo] no se pudo anular el pedido compartido "
                    "%s (%s); los partes esperaran hasta vencer.",
                    marcado, type(exc).__name__)
        return estado, marcado

    def _recalculo_anulacion(plan: dict | None,
                             solicitado_por: str | None) -> str | None:
        """F-096 (R10, D6 a): el recalculo tras anular un reparto. Con
        seguimiento (compartido) para los partes no tocados que quedan en
        el grupo; si no hay, sin seguimiento con el parte tocado que aun
        tiene lineas suyas; si no queda ninguno, ninguno (None)."""
        plan = plan or {}
        if plan.get("seguidos"):
            estado, _pedido = _pedir_recalculo_compartido(
                list(plan["seguidos"]), MOTIVO_ANULA_REPARTO, solicitado_por)
            return estado
        if plan.get("suelto"):
            return _pedir_recalculo_suelto(
                plan["suelto"], MOTIVO_ANULA_REPARTO, solicitado_por)
        return None

    def _con_anulacion(datos: dict, anulacion,
                       solicitado_por: str | None) -> dict:
        """F-096 (R11): `repartos_anulados` (lista vacia si ninguno) y, si
        se pidio, `recalculo` en la respuesta JSON de la accion."""
        datos["repartos_anulados"] = list(anulacion.reparto_ids)
        if anulacion.reparto_ids:
            estado = _recalculo_anulacion(anulacion.recalcular(),
                                          solicitado_por)
            if estado is not None:
                datos["recalculo"] = estado
        return datos

    def _avisos_clase(registros) -> dict[int, Incoherencia]:
        """F-086 (R3): `incoherencia` de cada linea de la vista que no casa
        con su codigo, por id. Solo lee: el `GET` no corrige nada (R11);
        lo convertible lo manda la pagina por POST (R10)."""
        avisos: dict[int, Incoherencia] = {}
        for r in registros:
            inc = incoherencia(
                es_incidencia=bool(r.es_incidencia),
                incidencia_codigo=r.incidencia_codigo,
                tipo_hora=r.tipo_hora, hora_codigo=r.hora_codigo,
                tabla=tabla_incidencias)
            if inc is not None:
                avisos[r.id] = inc
        return avisos

    def _recalculo_de_trabajador(documentos: list[str], motivo: str,
                                 actor: str | None, *, etiqueta: str,
                                 updated: int, congeladas: int) -> dict:
        """F-068 (R1-R8): `{recalculo, partes_recalculo}` tras casar,
        reasignar o deshacer un trabajador.

        Sin partes (nada escrito) no marca ni publica: `recalculo` None y
        0 partes (R2). Con partes, UN recalculo con pedido compartido
        (D1-a, D2-a) y un INFO sin nombres, DNI ni nombre leido (R8). No
        lanza: `_pedir_recalculo_compartido` ya no lanza (R5-R7).
        `partes_recalculo` cuenta los partes en espera: 0 si no hubo pedido
        (`sin_cola`, o `fallo`, que lo anula), como dice R3.
        """
        if not documentos:
            return {"recalculo": None, "partes_recalculo": 0}
        estado, pedido = _pedir_recalculo_compartido(
            documentos, motivo, actor)
        logger.info("[%s] casado updated=%s congeladas=%s documentos=%s "
                    "pedido=%s recalculo=%s", etiqueta, updated, congeladas,
                    documentos, pedido, estado)
        return {"recalculo": estado,
                "partes_recalculo": (len(documentos)
                                     if estado == ESTADO_PEDIDO else 0)}

    # Resolver de trabajadores SIN codigo de hora extra (fuente: reshor de
    # Sigrid, ANCLADO POR DNI), con cache en proceso de 10 min. Ante fallo
    # de Sigrid se asume que TODOS tienen (no se excluye a nadie: fail-open).
    # known[dni_normalizado] = True si TIENE extra, False si NO.
    _extra_cache: dict[str, Any] = {"ts": 0.0, "map": {}}

    def _norm_dni(dni: str | None) -> str:
        import re
        return re.sub(r"[^0-9A-Za-z]", "", dni or "").upper()

    def recursos_sin_extra_resolver(trabajadores: list[dict]) -> set[str]:
        """Recibe [{'dni':..., 'recurso_ide':...}, ...] y devuelve el
        conjunto de DNIs (normalizados) que NO tienen codigo de hora
        extra en Sigrid. La exclusion se ancla al DNI, no al recurso_ide
        (que puede estar mal persistido)."""
        if not settings.sigrid_lookup_enabled or not sigrid_client:
            return set()
        now = time.time()
        if now - _extra_cache["ts"] > 600:
            _extra_cache["map"] = {}
            _extra_cache["ts"] = now
        known: dict[str, bool] = _extra_cache["map"]

        pedidos = {_norm_dni(t.get("dni")) for t in trabajadores}
        pedidos.discard("")
        faltan = {d for d in pedidos if d not in known}
        if faltan:
            try:
                sin = sigrid_client.fetch_dnis_sin_extra(faltan)
            except Exception:  # noqa: BLE001
                logger.warning(
                    "[recursos-extra] fallo consultando reshor por DNI; no "
                    "se excluye a nadie de los totales", exc_info=True,
                )
                sin = set()  # fail-open: todos cuentan
                for d in faltan:
                    known[d] = True
            else:
                for d in faltan:
                    known[d] = d not in sin  # True = tiene extra
        resultado = {d for d in pedidos if not known.get(d, True)}
        logger.info(
            "[recursos-extra] dnis=%s sin_codigo_extra=%s",
            sorted(pedidos), sorted(resultado),
        )
        return resultado

    app = FastAPI(title=settings.app_title, version=settings.service_version)
    app.state.settings = settings
    app.state.repository = repository
    app.state.catalog = catalog
    app.state.obra_catalog = obra_catalog
    app.state.empleado_catalog = empleado_catalog
    app.state.recurso_catalog = recurso_catalog
    app.state.graph_token_provider = graph_token_provider
    app.state.calendario_provider = calendario_provider
    app.state.jornada_provider = jornada_provider
    app.state.mapa_semanal = mapa_semanal
    app.state.tabla_incidencias = tabla_incidencias
    app.state.tables_ready = tables_ready
    # F-017 R5c, senal B: ¿este proceso ha visto ya alguna cabecera de Easy
    # Auth? Es la red de seguridad de la senal A (las `CONTAINER_APP_*`).
    # Es por PROCESO, no compartida entre replicas: como mucho, una segunda
    # replica tarda una peticion autenticada en aprender lo mismo.
    app.state.easy_auth_visto = False
    # F-017 R9: la nota de arranque se emite UNA vez, en la primera
    # peticion (aqui todavia no se sabe si traera cabecera o no).
    app.state.identidad_anunciada = False

    templates = Jinja2Templates(
        directory=str(Path(__file__).resolve().parents[2] / "templates")
    )
    templates.env.filters["horas"] = _fmt_horas
    templates.env.filters["fecha"] = _fmt_fecha
    templates.env.filters["incidencia"] = _incidencia_label
    templates.env.globals["asset_version"] = str(int(time.time()))
    # Enlace «Jornadas» de la barra (R15). Como global, para no tener que
    # anadirlo al contexto de las diez vistas que ya existen.
    templates.env.globals["jornadas_admin_enabled"] = bool(
        settings.jornadas_admin_enabled)
    # F-035: opciones de los selectores de empresa (Conciliar, Nuevo parte
    # y el modal «+ Añadir linea» de base.html).
    templates.env.globals["EMPRESAS"] = sorted(NOMBRES_EMPRESA.items())
    app.mount(
        "/static",
        StaticFiles(
            directory=str(Path(__file__).resolve().parents[2] / "static")
        ),
        name="static",
    )

    # --- F-016: quien firma y quien puede entrar ---------------------- #

    def _resolver_identidad(request: Request) -> tuple[str, str]:
        """Resuelve `(actor, origen)` y mantiene viva la senal B (R5c).

        Vive junto a `_actor` y NO lo sustituye: `_actor` es la firma que
        consumen los once puntos de escritura y la que vigila el guardian
        de F-016. Aqui esta todo lo que la funcion pura de `identidad.py`
        no puede hacer: leer el entorno del proceso, recordar si ya se ha
        visto una cabecera y escribir en el log.
        """
        senal = senal_de_despliegue(
            os.environ, cabecera_vista=app.state.easy_auth_visto)
        actor, origen = actor_desde_cabeceras(
            request.headers, fallback=settings.default_reviewer,
            desplegado=senal is not None)

        if origen.startswith("cabecera"):
            app.state.easy_auth_visto = True                  # senal B
        elif origen == "sin-identidad-desplegado":
            # R5b: NO es «una sesion sin identificar», es la autenticacion
            # caida. Un WARNING por peticion, porque cada una es un
            # incidente y tiene que verse en Log Analytics en vez de
            # colarse en una columna en silencio.
            logger.warning(
                "[identidad] peticion SIN identidad de Easy Auth estando "
                "desplegado (senal=%s, ruta=%s): se sella '%s'. Revisa la "
                "autenticacion del portal.",
                senal, request.url.path, actor)

        # R9: una sola nota por arranque, con la senal que se encontro.
        # Ni el token ni los claims ni el propio actor salen en el log:
        # aqui interesa el DIAGNOSTICO, no quien es la persona.
        if not app.state.identidad_anunciada:
            app.state.identidad_anunciada = True
            logger.info(
                "[identidad] primera peticion atendida: entorno=%s "
                "senal=%s cabecera_easy_auth=%s",
                "desplegado" if senal else "local", senal,
                "si" if origen.startswith("cabecera") else "no")
        return actor, origen

    def _actor(request: Request) -> str | None:
        """Quien firma el cambio. PUNTO UNICO de identidad del portal (R10).

        F-016 dejo escrito que aqui solo cambiaria el INTERIOR cuando
        llegase F-017: asi ha sido. La firma es la misma y los cinco
        endpoints de jornadas no se han tocado.

        Devuelve el principal de Easy Auth (`X-MS-CLIENT-PRINCIPAL-NAME`,
        o el claim preferido del token si aquella no llega), normalizado y
        truncado a 120. Sin cabecera: `local:<DEFAULT_REVIEWER>` en un
        puesto de desarrollo, `sin-identidad` estando desplegado. **Nunca
        devuelve vacio** (R7): desde F-017, un NULL en una columna de
        autor significa «fila anterior al corte» — en las columnas que el
        portal escribe; `undo_log.actor` no participa del criterio porque
        casi nadie la escribe: solo `parte_recuperar` (F-084); el resto es
        trabajo de F-018.

        Se mantiene el tipo `str | None` aunque hoy nunca devuelva `None`:
        es el que aceptan las siete columnas y los repositorios.
        """
        actor, _origen = _resolver_identidad(request)
        return actor

    # F-064 (R1-R3): la clave de filtros que `base.html` pinta en
    # `<body data-filtros-usuario>`. Delega en el resolutor: no lee
    # cabeceras por su cuenta, y el actor en claro no llega al HTML.
    templates.env.globals["clave_filtros_de"] = (
        lambda request: clave_filtros(*_resolver_identidad(request)))

    def _exigir_admin_jornadas() -> None:
        """Puerta UNICA de la pantalla de jornadas (R15).

        Hoy: el interruptor `JORNADAS_ADMIN_ENABLED`. Cuando exista F-008
        (roles), la comprobacion de rol se escribe AQUI y en ningun otro
        sitio. Por eso es una funcion y no un middleware por prefijo: un
        middleware habria que desmontarlo (DA9).

        404 y no 403 a proposito: con la pantalla apagada no existe.
        """
        if not settings.jornadas_admin_enabled:
            raise HTTPException(status_code=404, detail="Pagina no encontrada.")

    # --- F-004: congelacion -> 409 (no es un 500) --------------------- #
    @app.exception_handler(CongeladoError)
    def _congelado_handler(
        _request: Request, exc: CongeladoError
    ) -> JSONResponse:
        """Una edicion sobre algo congelado no es un fallo del sistema:
        es una regla de negocio diciendo que no. El front pinta `error`
        tal cual, asi que el motivo tiene que ser legible por un humano.
        """
        logger.info("[congelado] mutacion rechazada: %s", exc.motivo)
        return JSONResponse(
            {"ok": False, "congelado": True, "error": exc.motivo},
            status_code=409,
        )

    # ----------------------------------------------------------------- #
    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "ok": True,
            "service": "partes-portal",
            "version": settings.service_version,
            "tables_ready": app.state.tables_ready,
            "database": settings.pg_db,
            "sigrid_lookup_enabled": settings.sigrid_lookup_enabled,
        }

    @app.get("/whoami")
    def whoami(request: Request) -> dict[str, Any]:
        """F-017 R21: quien cree el portal que eres, y por que.

        Existe para que la verificacion M1 se pueda hacer **sin escribir
        una fila**: sin ella habria que aprobar un parte de verdad y mirar
        la base, y si sale mal el dato ya esta escrito.

        Devuelve la identidad de quien pregunta y NADA mas: ni el token,
        ni los claims, ni los valores de las cabeceras, ni un dato de otro
        usuario. De las cabeceras solo salen los NOMBRES de las que
        vienen, que es lo que hace falta para diagnosticar.

        `entorno` y `senal_despliegue` son los campos que delatan el unico
        fallo de esta feature que ensucia datos —creerse local estando
        desplegado (design.md §4.1)—, y por eso van aqui.
        """
        senal = senal_de_despliegue(
            os.environ, cabecera_vista=app.state.easy_auth_visto)
        actor, origen = _resolver_identidad(request)
        return {
            "actor": actor,
            "origen": origen,                  # la RAMA por la que salio
            "entorno": "desplegado" if senal else "local",
            "senal_despliegue": senal,         # POR QUE se cree desplegado
            "cabeceras_easy_auth": [           # NOMBRES, nunca valores
                c for c in (CABECERA_NOMBRE, CABECERA_TOKEN, CABECERA_ID)
                if c.lower() in request.headers
            ],
        }

    @app.get("/", include_in_schema=False)
    def root() -> RedirectResponse:
        return RedirectResponse(url="/trabajadores", status_code=302)

    # ---------------- Trabajadores ----------------------------------- #
    @app.get("/trabajadores", response_class=HTMLResponse)
    def trabajadores_list(
        request: Request,
        search: str | None = Query(default=None),
        message: str | None = Query(default=None),
    ) -> HTMLResponse:
        workers = repository.list_workers(search=search)
        context = {
            "request": request,
            "title": settings.app_title,
            "workers": workers,
            "search": search or "",
            "total_normales": round(sum(w.horas_normales for w in workers), 2),
            "total_extra": round(sum(w.horas_extra for w in workers), 2),
            "total_incidencias": sum(w.num_incidencias for w in workers),
            "sin_casar": sum(1 for w in workers if not w.matched),
            "sigrid_enabled": settings.sigrid_lookup_enabled,
            "message": message,
        }
        return templates.TemplateResponse(
            request=request, name="trabajadores_list.html", context=context
        )

    @app.get("/trabajadores/{worker_key}", response_class=HTMLResponse)
    def trabajador_detail(
        request: Request,
        worker_key: str,
        period: str | None = Query(default=None),
        modo: str | None = Query(default=None),
        message: str | None = Query(default=None),
    ) -> Response:
        mode = normalize_mode(modo)
        detail = repository.get_worker(worker_key,
                                       incidencias=tabla_incidencias)
        if detail is None:
            # F-050 (R14, R15): un enlace `nom-`/`emp-` de antes de la clave
            # por recurso redirige a la de hoy si es unica; si no, 404.
            destino = repository.clave_actual_de_clave_antigua(worker_key)
            if destino is not None:
                query = request.url.query
                return RedirectResponse(
                    url=f"/trabajadores/{destino}"
                    + (f"?{query}" if query else ""),
                    status_code=307)
            raise HTTPException(status_code=404, detail="Trabajador no encontrado")

        # Agregado por dia y OBRA (para la tarjeta del calendario: el codigo
        # de obra encima de las horas; si hay 2 obras, 2 columnas).
        per_day: dict[str, dict] = {}
        for r in detail.registros:
            if not r.fecha:
                continue
            slot = per_day.setdefault(
                r.fecha,
                {"normal": 0.0, "extra": 0.0, "incidencias": 0, "_obras": {}},
            )
            okey = r.obra_codigo or r.obra_nombre or "—"
            oslot = slot["_obras"].setdefault(
                okey,
                {"codigo": r.obra_codigo, "nombre": r.obra_nombre,
                 "normal": 0.0, "extra": 0.0, "inc": 0},
            )
            if r.es_incidencia:
                slot["incidencias"] += 1
                oslot["inc"] += 1
            elif (r.tipo_hora or "") == "extra" or r.hora_ext == 1:
                slot["extra"] += r.horas or 0.0
                oslot["extra"] += r.horas or 0.0
            else:
                slot["normal"] += r.horas or 0.0
                oslot["normal"] += r.horas or 0.0

        for slot in per_day.values():
            obras = [
                DayObra(
                    obra_codigo=o["codigo"], obra_nombre=o["nombre"],
                    normal_h=round(o["normal"], 2), extra_h=round(o["extra"], 2),
                    incidencias=o["inc"],
                )
                for o in slot.pop("_obras").values()
            ]
            obras.sort(key=lambda x: (x.obra_codigo or "~"))
            slot["obras"] = obras

        period_options = build_period_options(
            [r.fecha for r in detail.registros], mode
        )
        selected = parse_period_key(period)
        if selected is None and period_options:
            selected = parse_period_key(period_options[0].key)

        # Festivos DE ESTE TRABAJADOR (R2/R3): antes de F-003 el
        # calendario era global y a quien no fuera de Madrid le salian
        # avisos de jornada incompleta en dias que para el eran fiesta.
        calendar = None
        anos_consultados: set[int] = set()
        if selected is not None:
            y, m = selected
            calendar = build_calendar(
                year=y,
                month=m,
                per_day=per_day,
                holiday_name=calendario_provider.holiday_name_para(detail.dni),
                mode=mode,
            )
            anos_consultados = {
                int(_d.date_iso[:4])
                for _w in calendar.weeks for _d in _w
                if _d.in_period and _d.date_iso
            }

        # Cantidad por defecto (CanDefecto) del recurso, para diagnostico.
        # Se distingue 0 de None (un 0 significa que Sigrid no tiene la
        # jornada informada; el calculo de sv3 usa 8 en ese caso).
        candef_recurso = sorted({
            float(r.hora_candef)
            for r in detail.registros
            if r.hora_candef is not None
        })
        # Presentacion del CanDefecto: si Sigrid no lo informa o es <= el
        # minimo, se muestra la jornada por defecto (no la de Sigrid) y se
        # marca como valor "asignado".
        _cd_real = min(candef_recurso) if candef_recurso else None
        _cd_efectivo = jornada_efectiva(
            _cd_real,
            minimo=settings.candef_minimo_valido,
            por_defecto=settings.jornada_por_defecto,
        )
        candef_kpi = {
            "valor": _cd_efectivo,
            # "asignado" = el valor mostrado NO viene de Sigrid, se le ha
            # asignado la jornada por defecto porque el candef no era valido.
            "asignado": not candef_valido(
                _cd_real, minimo=settings.candef_minimo_valido
            ),
            "sigrid": _cd_real,
        }

        # Dias LABORABLES con jornada ordinaria incompleta: horas
        # ordinarias del dia por debajo de LA JORNADA DE ESE DIA (F-015),
        # que es el candef efectivo salvo el ultimo dia laborable de la
        # semana, que recibe el resto de la jornada semanal. Se excluyen
        # findes/festivos y los dias sin horas ordinarias (0).
        def _es_laborable_trabajador(d: date) -> bool:
            return calendario_provider.dia(d, detail.dni).laborable

        def _jornada_de(d: date) -> float:
            return jornada_dia(
                d, candef=_cd_real,
                minimo=settings.candef_minimo_valido,
                por_defecto=settings.jornada_por_defecto,
                mapa=mapa_semanal, es_laborable=_es_laborable_trabajador,
                excepcion=jornada_provider.excepcion_para(detail.dni, d),
            )

        dias_incompletos: set[str] = set()
        if calendar is not None:
            for _week in calendar.weeks:
                for _day in _week:
                    if not (_day.in_period and not _day.is_weekend
                            and not _day.is_holiday and _day.date_iso):
                        continue
                    if 0.0 < (_day.normal_h or 0.0) < (
                        _jornada_de(date.fromisoformat(_day.date_iso)) - 1e-9
                    ):
                        dias_incompletos.add(_day.date_iso)

        # F-025 (R16): el peor nivel de cada dia (incidencia de dia
        # completo con horas, o parcial con extra), para el calendario.
        dias_incompatibles = resumen_por_dia(
            (r.fecha, Incompatibilidad(r.incompat_nivel, r.incompat_motivo))
            for r in detail.registros if r.fecha and r.incompat_nivel)

        # KPI de jornada (R25): con que numeros se esta calculando. Sin
        # esto, F-015 seria magia: el portal dejaria de avisar de unos dias
        # y empezaria a avisar de otros sin que se pudiera ver por que. La
        # excepcion se resuelve con el PRIMER dia del periodo mostrado.
        _dia_kpi = next(
            (date.fromisoformat(_d.date_iso)
             for _w in (calendar.weeks if calendar else [])
             for _d in _w if _d.in_period and _d.date_iso),
            None,
        )
        _excepcion_kpi = (
            jornada_provider.excepcion_para(detail.dni, _dia_kpi)
            if _dia_kpi is not None else None
        )
        _detalle_kpi = detalle_jornada_dia(
            _dia_kpi or date.today(), candef=_cd_real,
            minimo=settings.candef_minimo_valido,
            por_defecto=settings.jornada_por_defecto,
            mapa=mapa_semanal, es_laborable=_es_laborable_trabajador,
            excepcion=_excepcion_kpi,
        )
        _patron_kpi = (
            _excepcion_kpi.patron
            if _excepcion_kpi is not None and _excepcion_kpi.valida()
            else None
        )
        jornada_kpi = {
            "candef": _cd_efectivo,
            "semanal": _detalle_kpi.semanal,
            "origen": _detalle_kpi.origen,
            # Horas del ultimo dia laborable de la semana. Con patron no
            # hay "resto" que ensenar: manda el patron entero.
            "ultimo_laborable": (
                None if _patron_kpi is not None
                else max(0.0, _detalle_kpi.semanal - 4.0 * _cd_efectivo)
            ),
            "patron": _patron_kpi,
        }

        # R22: si alguna resolucion de calendario de esta vista salio de
        # la cache caducada o del respaldo, se avisa EN LA PANTALLA. La
        # vista se sirve igual (nivel 1 de D2), pero el usuario tiene que
        # saber que los festivos pueden no estar al dia.
        sesame_degradado = not calendario_provider.fiable_para(
            (detail.dni, ano) for ano in anos_consultados
        )

        # F-077 (R22): fuera la jornada del contrato de Sesame (badge y
        # aviso de divergencia de F-003 R13/R14): Sesame HR no tiene
        # contratos y sv4 ya no llama a Sesame. Los KPI salen del candef.

        recalculando = repository.documentos_en_espera(
            r.document_id for r in detail.registros)
        context = {
            "request": request,
            "title": settings.app_title,
            "detail": detail,
            "calendar": calendar,
            "candef_recurso": candef_recurso,
            "candef_kpi": candef_kpi,
            "jornada_kpi": jornada_kpi,
            "dias_incompletos": dias_incompletos,
            "dias_incompatibles": dias_incompatibles,
            "sesame_degradado": sesame_degradado,
            "extras": extras_por_jornada(detail.registros),
            "borradas_sigrid": _borradas_sigrid(detail.registros),
            "period_options": period_options,
            "selected_period": calendar.period_key if calendar else None,
            "period_mode": mode,
            "sigrid_enabled": settings.sigrid_lookup_enabled,
            "preview_enabled": settings.preview_enabled,
            "transfer_enabled": transfer_client is not None,
            # F-052 (R15, R30): boton «Sincronizar con Sigrid».
            "sincronizar_enabled": sincronizador is not None,
            "sincronizar_motivo": motivo_no_sincronizable(
                "trabajador", worker_key),
            "back": f"/trabajadores/{worker_key}",
            "worker_key": worker_key,
            "message": message,
            # F-043 (R37): documentos de la vista en espera de sv3, y
            # F-047 (R13): de ellos, los partes nuevos.
            "recalculando": recalculando,
            "nuevos": _partes_nuevos(recalculando),
            # F-086 (R3): lineas cuyo tipo no casa con su codigo.
            "avisos_clase": _avisos_clase(detail.registros),
        }
        # F-046 (R37): lineas (y dias) con reparto pendiente de decidir.
        context["con_reparto"] = repository.registros_con_reparto(
            r.id for r in detail.registros)
        context["dias_reparto"] = {
            r.fecha for r in detail.registros
            if r.id in context["con_reparto"] and r.fecha}
        # F-056 (R20): el ajuste de franquicia del periodo (modo nomina).
        context["franquicia"] = _vista_franquicia(
            detail.registros, context["selected_period"], mode)
        return templates.TemplateResponse(
            request=request, name="trabajador_detail.html", context=context
        )

    # ---------------- Partes diarios --------------------------------- #
    # ----------------------------- OBRAS ----------------------------- #
    @app.get("/obras", response_class=HTMLResponse)
    def obras_list(
        request: Request,
        search: str | None = Query(default=None),
        message: str | None = Query(default=None),
    ) -> HTMLResponse:
        obras = repository.list_obras(
            search=search, sin_extra_resolver=recursos_sin_extra_resolver
        )
        context = {
            "request": request,
            "title": settings.app_title,
            "obras": obras,
            "search": search or "",
            "total_normales": round(sum(o.horas_normales for o in obras), 2),
            "total_extra": round(sum(o.horas_extra for o in obras), 2),
            "total_incidencias": sum(o.num_incidencias for o in obras),
            "num_obras": len(obras),
            "message": message,
        }
        return templates.TemplateResponse(
            request=request, name="obras_list.html", context=context
        )

    @app.get("/obras/{obra_key}", response_class=HTMLResponse)
    def obra_detail(
        request: Request,
        obra_key: str,
        period: str | None = Query(default=None),
        modo: str | None = Query(default=None),
        message: str | None = Query(default=None),
    ) -> HTMLResponse:
        mode = normalize_mode(modo)
        # F-032 (R26): cada CELDA se tiñe con el calendario del DNI de su
        # fila (una consulta por fila; sin DNI, el respaldo). La cabecera
        # ya no marca festivos (R27).
        detail = repository.get_obra(
            obra_key, period_key=period, mode=mode,
            holiday_name_de=calendario_provider.holiday_name_para,
            sin_extra_resolver=recursos_sin_extra_resolver,
            incidencias=tabla_incidencias,
        )
        if detail is None:
            raise HTTPException(status_code=404, detail="Obra no encontrada")

        # Trabajadores SIN codigo de hora extra: sus horas tampoco cuentan
        # en el KPI 'Extra por jornada'.
        _excl_rec = {
            r.recurso_ide for r in detail.rows
            if not r.tiene_extra and r.recurso_ide
        }
        _regs_kpi = [
            v for v in detail.registros
            if not (v.recurso_ide and v.recurso_ide in _excl_rec)
        ]

        # Avisos de jornada incompleta por (trabajador, dia): horas
        # ordinarias EN ESTA OBRA por debajo del CanDefecto efectivo del
        # recurso (u 8 si era <= minimo). Se excluyen findes/festivos.
        _cd_min = settings.candef_minimo_valido
        _cd_jor = settings.jornada_por_defecto
        _candef_real: dict[str, float] = {}
        for _r in detail.registros:
            if _r.hora_candef is None:
                continue
            _nom = _r.trabajador_nombre or ""
            _v = float(_r.hora_candef)
            if _nom not in _candef_real or _v < _candef_real[_nom]:
                _candef_real[_nom] = _v
        incompletos: set[str] = set()
        _consultas: set[tuple[str | None, int]] = set()
        for _row in detail.rows:
            _real = _candef_real.get(_row.nombre or "")
            # Festivo SEGUN EL CALENDARIO DE ESTA FILA (R2): el mismo que
            # tiñe sus celdas (F-032, R26); la cabecera ya no marca
            # festivos (R27) y el aviso no hereda los de otra provincia.
            _es_festivo = calendario_provider.holiday_name_para(_row.dni)

            def _es_laborable_fila(d: date, _dni=_row.dni) -> bool:
                return calendario_provider.dia(d, _dni).laborable

            for _c in _row.cells:
                if not _c.date_iso:
                    continue
                _fecha = date.fromisoformat(_c.date_iso)
                _consultas.add((_row.dni, _fecha.year))
                if _c.is_weekend or _es_festivo(_fecha):
                    continue
                # JORNADA DEL DIA de ESTA fila (F-015): el candef efectivo
                # salvo su ultimo dia laborable, que recibe el resto de la
                # jornada semanal.
                _eff = jornada_dia(
                    _fecha, candef=_real, minimo=_cd_min,
                    por_defecto=_cd_jor, mapa=mapa_semanal,
                    es_laborable=_es_laborable_fila,
                    excepcion=jornada_provider.excepcion_para(
                        _row.dni, _fecha),
                )
                if 0.0 < (_c.normal or 0.0) < _eff - 1e-9:
                    incompletos.add((_row.nombre or "") + "|"
                                    + (_c.date_iso or ""))
        # F-032 (R28): el aviso se evalua sobre (DNI de cada fila x ano),
        # sin `(None, ano)` por una cabecera que ya no marca festivos.
        sesame_degradado = not calendario_provider.fiable_para(_consultas)

        # F-035 (R20): el combo de trabajador ofrece solo recursos de la
        # empresa de la ficha de obra; sin ella (o sin Sigrid), todos.
        empresa_obra: int | None = None
        try:
            _obra = obra_catalog.get_by_ide(detail.obra_ide)
            empresa_obra = _obra.empresa if _obra is not None else None
        except Exception as exc:  # noqa: BLE001
            logger.warning("[obra-detail] empresa de la obra: %r", exc)

        recalculando = repository.documentos_en_espera(
            r.document_id for r in detail.registros)
        context = {
            "request": request,
            "title": settings.app_title,
            "detail": detail,
            "period_options": detail.period_options,
            "selected_period": detail.period_key,
            "extras": extras_por_jornada(_regs_kpi),
            "borradas_sigrid": _borradas_sigrid(detail.registros),
            "transfer_enabled": transfer_client is not None,
            # F-052 (R15, R30): boton «Sincronizar con Sigrid».
            "sincronizar_enabled": sincronizador is not None,
            "sincronizar_motivo": motivo_no_sincronizable(
                "obra", detail.obra_key),
            "candef_minimo": settings.candef_minimo_valido,
            "jornada_defecto": settings.jornada_por_defecto,
            "incompletos": incompletos,
            "sesame_degradado": sesame_degradado,
            "period_mode": mode,
            "sigrid_enabled": settings.sigrid_lookup_enabled,
            "preview_enabled": settings.preview_enabled,
            "back": f"/obras/{obra_key}",
            "obra_key": obra_key,
            "empresa_obra": empresa_obra,
            "message": message,
            # F-043 (R37): documentos de la vista en espera de sv3, y
            # F-047 (R13): de ellos, los partes nuevos.
            "recalculando": recalculando,
            "nuevos": _partes_nuevos(recalculando),
            # F-046 (R37): lineas con reparto pendiente de decidir.
            "con_reparto": repository.registros_con_reparto(
                r.id for r in detail.registros),
            # F-086 (R3): lineas cuyo tipo no casa con su codigo.
            "avisos_clase": _avisos_clase(detail.registros),
        }
        return templates.TemplateResponse(
            request=request, name="obra_detail.html", context=context
        )

    # -------------------- CONCILIACION de trabajadores ---------------- #
    def _candidato_con_empresa(item: dict[str, Any]) -> dict[str, Any]:
        """F-035 (R10): empresa del recurso candidato y su nombre corto."""
        rec = recurso_catalog.get_by_ide(item["ide"])
        empresa = rec.empresa if rec is not None else None
        item["empresa"] = empresa
        item["empresa_nombre"] = nombre_empresa_o_vacio(empresa)  # F-039
        return item

    def _trabajador_pedido(
        data: dict,
    ) -> tuple[dict[str, Any] | None, JSONResponse | None]:
        """F-035 (R11, R15): el trabajador elegido en el cuerpo.

        Con `recurso_ide` se resuelve en el catalogo de recursos y se
        usa su `Asignacion` (R12/R13); sin el, el camino de empleados de
        siempre por `ide`. Devuelve `(datos, None)`, `(None, error)` o
        `(None, None)` si no viene ninguno. Los datos llevan
        `ide/codigo/nombre/dni/reside`."""
        if data.get("recurso_ide") not in (None, ""):
            rec = recurso_catalog.get_by_ide(_as_int(data.get("recurso_ide")))
            if rec is None:
                return None, JSONResponse(
                    {"ok": False, "error": "Recurso no encontrado entre los "
                     f"activos (recurso_ide={data.get('recurso_ide')!r}). "
                     "¿Sigrid configurado en sv4?"},
                    status_code=404,
                )
            a = asignacion_de(rec)
            return {"ide": a.empleado_ide, "codigo": a.codigo,
                    "nombre": a.nombre, "dni": a.dni,
                    "reside": a.reside}, None
        ide = _as_int(data.get("ide"))
        if ide is None:
            return None, None
        emp = empleado_catalog.get_by_ide(ide)
        if emp is None:
            return None, JSONResponse(
                {"ok": False, "error": "Empleado no encontrado en el maestro "
                 f"(ide={ide}). ¿Sigrid configurado en sv4?"},
                status_code=404,
            )
        return {"ide": emp.ide, "codigo": emp.codigo, "nombre": emp.nombre,
                "dni": emp.dni, "reside": None}, None

    @app.get("/conciliacion", response_class=HTMLResponse)
    def conciliacion(request: Request) -> HTMLResponse:
        pendientes = repository.list_unmatched_workers()
        # F-035 (R7): candidatos entre los RECURSOS activos (tambien quien
        # no tiene ficha de empleado), de la empresa por defecto de la
        # tarjeta (R8): la de sus partes si es una sola; si no, todas.
        recursos = recurso_catalog.list() if recurso_catalog.enabled else []

        filas: list[dict] = []
        n_auto = n_rev = n_sin = n_cat = 0
        for p in pendientes:
            empresas_p = p.get("empresas") or []
            empresa_defecto = (
                empresas_p[0] if len(empresas_p) == 1 else None)
            candidatos_de = (
                recursos if empresa_defecto is None
                else [r for r in recursos if r.empresa == empresa_defecto])
            bucket, cands = recon.classify(
                p["nombre_leido"], candidatos_de, top_n=5)
            if bucket == "auto":
                n_auto += 1
            elif bucket == "revisar":
                n_rev += 1
            elif bucket == "categoria":
                n_cat += 1
            else:
                n_sin += 1
            filas.append({
                "nombre_leido": p["nombre_leido"],
                "num_registros": p["num_registros"],
                "obras": p["obras"],
                "categorias": p["categorias"],
                "partes": p.get("partes", []),
                "bucket": bucket,
                "empresa_defecto": empresa_defecto,
                "candidates": [
                    _candidato_con_empresa(
                        {"ide": c.ide, "codigo": c.codigo,
                         "nombre": c.nombre, "dni": c.dni,
                         "score": round(c.score * 100)})
                    for c in cands
                ],
            })

        context = {
            "request": request,
            "title": settings.app_title,
            "sigrid_enabled": settings.sigrid_lookup_enabled,
            "preview_enabled": settings.preview_enabled,
            "empleados_total": len(recursos),   # F-035: cuenta recursos
            "filas": filas,
            "n_total": len(filas),
            "n_auto": n_auto,
            "n_revisar": n_rev,
            "n_sin": n_sin,
            "n_categoria": n_cat,
        }
        return templates.TemplateResponse(
            request=request, name="conciliacion.html", context=context
        )

    @app.post("/api/conciliacion/confirmar")
    async def conciliacion_confirmar(request: Request) -> JSONResponse:
        try:
            data = await request.json()
        except Exception:  # noqa: BLE001
            data = None
        if not isinstance(data, dict):
            return JSONResponse(
                {"ok": False, "error": "Body no es JSON válido."},
                status_code=400,
            )
        nombre_leido = data.get("nombre_leido")
        emp: dict[str, Any] | None = None
        if nombre_leido:
            emp, error = _trabajador_pedido(data)
            if error is not None:
                return error
        if not nombre_leido or emp is None:
            return JSONResponse(
                {"ok": False, "error": "Faltan datos: "
                 f"nombre_leido={nombre_leido!r}, ide={data.get('ide')!r}, "
                 f"recurso_ide={data.get('recurso_ide')!r}."},
                status_code=400,
            )
        docs: list[str] = []   # F-068: los partes que el casado escribe
        try:
            updated, congeladas = repository.backfill_empleado(
                nombre_leido=nombre_leido, ide=emp["ide"],
                codigo=emp["codigo"], nombre=emp["nombre"], dni=emp["dni"],
                reside=emp["reside"], documentos=docs,
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("[conciliacion] backfill fallo")
            return JSONResponse(
                {"ok": False, "error": f"Error guardando casado: "
                 f"{type(exc).__name__}: {exc}"},
                status_code=500,
            )
        # El alias es una optimizacion (auto-casado futuro): best-effort.
        # F-040 (R17): de la ficha o del recurso elegido (`reside`), con o
        # sin ficha y con o sin DNI.
        alias_ok = True
        if emp["ide"] is not None or emp["reside"] is not None:
            try:
                repository.upsert_empleado_alias(
                    nombre_leido=nombre_leido, ide=emp["ide"],
                    codigo=emp["codigo"], nombre=emp["nombre"],
                    dni=emp["dni"], created_by="conciliacion",
                    recurso_ide=emp["reside"],
                )
            except Exception as exc:  # noqa: BLE001
                alias_ok = False
                logger.warning("[conciliacion] alias no guardado: %r", exc)
        res = {
            "ok": True, "updated": updated, "alias_ok": alias_ok,
            # F-004 R8: las lineas congeladas se omiten; decirlo evita
            # que el usuario crea que su casado se aplico entero.
            "congeladas": congeladas,
            "empleado": {"ide": emp["ide"], "codigo": emp["codigo"],
                         "nombre": emp["nombre"]},
        }
        # F-068 (R1): DESPUES de los commits del casado y del alias, para
        # que la pasada de sv3 los lea.
        res.update(_recalculo_de_trabajador(
            docs, MOTIVO_CASADO_CONCILIACION, _actor(request),
            etiqueta="conciliacion", updated=updated, congeladas=congeladas))
        return JSONResponse(res)

    @app.get("/api/conciliacion/buscar")
    def conciliacion_buscar(
        q: str = Query(default=""),
        nombre_leido: str | None = Query(default=None),
        empresa: int | None = Query(default=None),
    ) -> JSONResponse:
        # F-035 (R9): entre los recursos activos de `empresa` (o todos).
        empleados = (recurso_catalog.list(empresa)
                     if recurso_catalog.enabled else [])
        query = (q or nombre_leido or "").strip()
        if not query:
            return JSONResponse({"ok": True, "items": []})
        from application.services import text_match as _tm
        scored = []
        qn = _tm.normalize(query)
        for e in empleados:
            s = _tm.name_similarity(query, e.nombre)
            # tambien por subcadena de codigo o nombre (busqueda manual libre)
            sub = qn and (qn in _tm.normalize(e.nombre) or qn in _tm.normalize(e.codigo))
            if s >= 0.30 or sub:
                scored.append((max(s, 0.31 if sub else 0.0), e))
        scored.sort(key=lambda t: t[0], reverse=True)
        items = [
            {"ide": e.ide, "codigo": e.codigo, "nombre": e.nombre,
             "dni": e.dni, "score": round(sc * 100), "empresa": e.empresa,
             "empresa_nombre": nombre_empresa_o_vacio(e.empresa)}  # F-039
            for sc, e in scored[:15]
        ]
        return JSONResponse({"ok": True, "items": items})

    @app.post("/api/empleado/reasignar")
    async def empleado_reasignar(request: Request) -> JSONResponse:
        try:
            data = await request.json()
        except Exception:  # noqa: BLE001
            data = None
        if not isinstance(data, dict):
            return JSONResponse(
                {"ok": False, "error": "Body no es JSON válido."},
                status_code=400,
            )
        emp, error = _trabajador_pedido(data)
        if error is not None:
            return error
        if emp is None:
            return JSONResponse(
                {"ok": False, "error": f"Falta o es inválido 'ide' "
                 f"({data.get('ide')!r})."},
                status_code=400,
            )
        # F-035 (R21): los mismos datos para las cuatro formas de reasignar.
        quien = dict(emp)
        registro_id = _as_int(data.get("registro_id"))
        registro_ids_in = data.get("registro_ids")
        worker_key = data.get("worker_key")
        nombre_leido_in = data.get("nombre_leido")
        updated = 0
        congeladas = 0
        leidos: list[str] = []
        docs: list[str] = []   # F-068 (R17): los partes que se escriben
        try:
            if isinstance(registro_ids_in, list) and registro_ids_in:
                ids = [_as_int(x) for x in registro_ids_in]
                ids = [x for x in ids if x is not None]
                updated, congeladas = (
                    repository.reassign_empleado_by_registro_ids(
                        registro_ids=ids, documentos=docs, **quien,
                    )
                )
                # Acotado a lineas concretas: no se crea alias de mapeo.
                leidos = []
            elif registro_id is not None:
                leido = repository.get_registro_leido(registro_id)
                if not leido:
                    return JSONResponse(
                        {"ok": False, "error": "Registro sin nombre leido"},
                        status_code=400,
                    )
                updated, congeladas = repository.reassign_empleado_by_leido(
                    nombre_leido=leido, documentos=docs, **quien,
                )
                leidos = [leido]
            elif worker_key:
                updated, leidos, congeladas = (
                    repository.reassign_empleado_by_worker_key(
                        worker_key=worker_key, documentos=docs, **quien,
                    )
                )
            elif nombre_leido_in:
                updated, congeladas = repository.reassign_empleado_by_leido(
                    nombre_leido=nombre_leido_in, documentos=docs, **quien,
                )
                leidos = [nombre_leido_in]
            else:
                return JSONResponse(
                    {"ok": False,
                     "error": "Falta registro_id / worker_key / nombre_leido"},
                    status_code=400,
                )
        except Exception as exc:  # noqa: BLE001
            logger.exception("[reasignar] fallo guardando reasignacion")
            return JSONResponse(
                {"ok": False, "error": f"Error guardando reasignacion: "
                 f"{type(exc).__name__}: {exc}"},
                status_code=500,
            )

        # Alias (auto-casado futuro): best-effort, no debe tumbar la reasignacion.
        # F-040 (R17): de la ficha o del recurso elegido, con o sin ficha.
        alias_ok = True
        con_alias = emp["ide"] is not None or emp["reside"] is not None
        for leido in (leidos if con_alias else []):
            try:
                repository.upsert_empleado_alias(
                    nombre_leido=leido, ide=emp["ide"], codigo=emp["codigo"],
                    nombre=emp["nombre"], dni=emp["dni"],
                    created_by="reasignacion", recurso_ide=emp["reside"],
                )
            except Exception as exc:  # noqa: BLE001
                alias_ok = False
                logger.warning("[reasignar] alias no guardado: %r", exc)
        res = {
            "ok": True, "updated": updated, "alias_ok": alias_ok,
            "congeladas": congeladas,   # F-004 R8
            "empleado": {"ide": emp["ide"], "codigo": emp["codigo"],
                         "nombre": emp["nombre"]},
        }
        # F-068 (R17, D3-b): como Conciliar, tras la reasignacion y los
        # alias.
        res.update(_recalculo_de_trabajador(
            docs, MOTIVO_REASIGNACION, _actor(request),
            etiqueta="reasignar", updated=updated, congeladas=congeladas))
        return JSONResponse(res)

    # ----------------------------- DESHACER --------------------------- #
    @app.get("/api/undo/list", include_in_schema=False)
    def undo_list() -> JSONResponse:
        try:
            items = repository.list_undo(limit=15)
        except Exception as exc:  # noqa: BLE001
            logger.warning("[undo] list fallo: %r", exc)
            return JSONResponse({"ok": False, "items": [], "count": 0})
        return JSONResponse({"ok": True, "items": items, "count": len(items)})

    @app.post("/api/undo", include_in_schema=False)
    def undo_apply(request: Request) -> JSONResponse:
        actor = _actor(request)
        try:
            res = repository.undo_last(actor=actor)
        except RepartoEnCursoError:
            # F-096 (R6): el 409 de siempre (manejador de CongeladoError);
            # no se deshizo nada.
            raise
        except Exception as exc:  # noqa: BLE001
            logger.exception("[undo] fallo al deshacer")
            return JSONResponse(
                {"ok": False, "error": f"{type(exc).__name__}: {exc}"},
                status_code=500,
            )
        # F-089 (R23): los partes de las juntas separadas van en el
        # recalculo que ya pide la accion (sin repetir).
        separados = list(res.get("documentos_separados") or [])

        def _con_separados(ids) -> list[str]:
            return list(dict.fromkeys(list(ids or []) + separados))

        motivos_deshacer = {"parte_fecha": MOTIVO_DESHACER_FECHA,
                            "parte_recuperar": MOTIVO_DESHACER_RECUPERAR}
        if res.get("ok") and res.get("action") in motivos_deshacer:
            # F-042 (DA1, R7): deshacer un cambio de fecha es la misma
            # accion en sentido contrario; sin recalculo, la fecha vieja
            # quedaria con el reparto nuevo hasta la siguiente ingesta.
            # F-084 (R23): igual al deshacer «Recuperar parte».
            motivo = motivos_deshacer[res["action"]]
            estados = [
                _pedir_recalculo_seguido(doc_id, motivo, actor)
                for doc_id in _con_separados(res.get("document_ids"))
            ]
            if estados:
                res["recalculo"] = peor_estado(estados)
        if res.get("ok") and res.get("action") == "celda_edit":
            # F-049 (R27): UN recálculo con pedido compartido de los partes
            # de la celda y de las otras obras de ese día. F-057 (R13):
            # también los demás partes de la celda en este momento.
            ids = _con_separados(
                list(res.get("document_ids") or [])
                + list(res.get("de_la_celda") or [])
                + [a["document_id"] for a in res.get("afectadas") or []])
            if ids:
                res["recalculo"], _pedido = _pedir_recalculo_compartido(
                    ids, MOTIVO_DESHACER_CELDA, actor)
        if (res.get("ok") and res.get("action") == "empleado"
                and res.get("document_ids")):
            # F-068 (R19, D4-b): deshacer casar o reasignar cambia la
            # jornada de esas lineas como el casado; UN recalculo
            # compartido de los partes de las lineas restauradas.
            res["recalculo"], _pedido = _pedir_recalculo_compartido(
                _con_separados(res["document_ids"]),
                MOTIVO_DESHACER_TRABAJADOR, actor)
        if (res.get("ok") and res.get("action") == "registro_clase"
                and res.get("document_ids")):
            # F-085 (R11): deshacer un cambio de clase cambia el reparto
            # del dia como el cambio; UN recalculo compartido de los partes
            # de los dias de las lineas restauradas.
            res["recalculo"], _pedido = _pedir_recalculo_compartido(
                _con_separados(res["document_ids"]),
                MOTIVO_DESHACER_CODIGO_INCIDENCIA, actor)
        if (res.get("ok") and res.get("action") in ACCIONES_DESHACER_EDICION
                and _con_separados(res.get("document_ids"))):
            # F-089 (R24): deshacer una edicion que restaura lineas cambia
            # lo que sv3 junta y reparte; UN recalculo compartido.
            res["recalculo"], _pedido = _pedir_recalculo_compartido(
                _con_separados(res.get("document_ids")),
                MOTIVO_DESHACER_EDICION, actor)
        elif (res.get("ok") and separados and "recalculo" not in res):
            # F-089 (R23): la accion no pedia recalculo; los separados si.
            res["recalculo"], _pedido = _pedir_recalculo_compartido(
                separados, MOTIVO_DESHACER_JUNTA, actor)
        return JSONResponse(res, status_code=200 if res.get("ok") else 400)

    @app.get("/partes", response_class=HTMLResponse)
    def partes_list(
        request: Request,
        search: str | None = Query(default=None),
        pendientes: str = Query(default="0"),
        message: str | None = Query(default=None),
    ) -> HTMLResponse:
        only_pending = pendientes in {"1", "true", "on"}
        partes = repository.list_partes(
            search=search, only_pending=only_pending
        )
        # F-047 (R14): los partes en espera de toda la base, en UNA consulta.
        espera = repository.motivos_espera(None)
        context = {
            "request": request,
            "title": settings.app_title,
            "partes": partes,
            "search": search or "",
            "only_pending": only_pending,
            "total_pendientes": sum(1 for p in partes if not p.approved),
            "total_sin_firmar": sum(1 for p in partes if not p.firmado),
            "message": message,
            "recalculando": set(espera),
            "nuevos": {d for d, m in espera.items() if m == MOTIVO_NUEVO},
        }
        return templates.TemplateResponse(
            request=request, name="partes_list.html", context=context
        )

    @app.get("/partes/{document_id}", response_class=HTMLResponse)
    def parte_detail(
        request: Request,
        document_id: str,
        message: str | None = Query(default=None),
    ) -> HTMLResponse:
        detail = repository.get_parte(document_id)
        if detail is None:
            raise HTTPException(status_code=404, detail="Parte no encontrado")
        recalculando = repository.documentos_en_espera([detail.document_id])
        context = {
            "request": request,
            "title": settings.app_title,
            "parte": detail,
            "sigrid_enabled": settings.sigrid_lookup_enabled,
            "preview_enabled": settings.preview_enabled and bool(detail.sharepoint_url),
            "preview_url": f"/partes/{document_id}/preview",
            "back": f"/partes/{document_id}",
            "message": message,
            # F-043 (R37): el parte, si esta en espera de sv3; F-047 (R13),
            # si ademas es nuevo.
            "recalculando": recalculando,
            "nuevos": _partes_nuevos(recalculando),
            # F-086 (R3): lineas cuyo tipo no casa con su codigo.
            "avisos_clase": _avisos_clase(
                r for emp in detail.empleados for r in emp.registros),
        }
        return templates.TemplateResponse(
            request=request, name="parte_detail.html", context=context
        )

    # ---------------- Lookup Sigrid (auxhor) ------------------------- #
    @app.get("/api/sigrid/tipos-hora", include_in_schema=False)
    def sigrid_tipos_hora() -> JSONResponse:
        if not catalog.enabled:
            return JSONResponse(
                {"ok": False, "error": "Sigrid no configurado en el sv4.",
                 "items": []}
            )
        try:
            items = catalog.list()
        except Exception as exc:  # noqa: BLE001
            logger.warning("[sigrid-lookup] tipos_hora fallo: %r", exc)
            return JSONResponse(
                {"ok": False, "error": f"Error consultando Sigrid: {exc}",
                 "items": []}
            )
        return JSONResponse(
            {
                "ok": True,
                "items": [
                    {
                        "ide": t.ide,
                        "codigo": t.codigo,
                        "descripcion": t.descripcion,
                        "ext": t.ext,
                        # F-066 (R9): la clase por la regla del codigo; el
                        # JS agrupa por ella (`ext` queda informativo).
                        "extra": es_hora_extra(t.codigo) is True,
                    }
                    for t in items
                ],
            }
        )

    # ---------------- Calendario laboral (para el JS) ---------------- #
    #: Tope del rango de `/api/calendario`. Dos meses cubren de sobra el
    #: periodo de nomina mas largo; sin tope, un cliente pidiendo diez
    #: anos pondria al proveedor a resolver una consulta por ano.
    MAX_DIAS_CALENDARIO = 62

    @app.get("/api/calendario", include_in_schema=False)
    def api_calendario(
        desde: str = Query(...),
        hasta: str = Query(...),
        dni: str | None = Query(default=None),
    ) -> JSONResponse:
        """Dias del rango con festivo / finde / laborable (R16).

        Lo consume «+ Nuevo» para marcar en su rejilla los dias que son
        festivo o domingo antes de crear las lineas. Con `dni` se resuelve
        con el calendario de ese trabajador; sin el, con el calendario por
        defecto. `fiable` en la raiz avisa de que alguna resolucion salio
        del respaldo y el calendario puede no estar al dia.
        """
        try:
            d1 = date.fromisoformat(str(desde)[:10])
            d2 = date.fromisoformat(str(hasta)[:10])
        except (TypeError, ValueError):
            return JSONResponse(
                {"ok": False, "error": "desde/hasta deben ser YYYY-MM-DD"},
                status_code=422)
        if d2 < d1:
            return JSONResponse(
                {"ok": False, "error": "hasta no puede ser anterior a desde"},
                status_code=422)
        dias_pedidos = (d2 - d1).days + 1
        if dias_pedidos > MAX_DIAS_CALENDARIO:
            return JSONResponse(
                {"ok": False,
                 "error": f"rango maximo: {MAX_DIAS_CALENDARIO} dias "
                          f"(pedidos {dias_pedidos})"},
                status_code=422)

        datos: list[dict[str, Any]] = []
        anos: set[int] = set()
        d = d1
        while d <= d2:
            dia = calendario_provider.dia(d, dni)
            datos.append({
                "fecha": dia.fecha,
                "laborable": dia.laborable,
                "fin_de_semana": dia.fin_de_semana,
                "festivo": dia.festivo,
                "festivo_nombre": dia.festivo_nombre,
            })
            anos.add(d.year)
            d += timedelta(days=1)
        fiable = calendario_provider.fiable_para((dni, ano) for ano in anos)
        return JSONResponse({"ok": True, "fiable": fiable, "data": datos})

    # ---------------- Lookup Sigrid (obras) -------------------------- #
    @app.get("/api/sigrid/obras", include_in_schema=False)
    def sigrid_obras() -> JSONResponse:
        if not obra_catalog.enabled:
            return JSONResponse(
                {"ok": False, "error": "Sigrid no configurado en el sv4.",
                 "items": []}
            )
        try:
            items = obra_catalog.list()
        except Exception as exc:  # noqa: BLE001
            logger.warning("[sigrid-lookup] obras fallo: %r", exc)
            return JSONResponse(
                {"ok": False, "error": f"Error consultando Sigrid: {exc}",
                 "items": []}
            )
        ajustes = settings.obras_agrupadas
        # F-072 (R26, DA7): las agrupadas no se ofrecen como obra normal;
        # sus entradas, si.
        normales = [o for o in items if not ajustes.tipo_de(o.codigo)]
        entradas = [
            {"ide": e.obra_ide, "codigo": e.codigo, "nombre": e.nombre,
             "empresa": e.empresa,
             "empresa_nombre": nombre_empresa_o_vacio(e.empresa),
             "agrupada": e.tipo, "partida_ide": e.partida_ide}
            for e in catalogo_entradas.entradas()]
        return JSONResponse(
            {
                "ok": True,
                "items": [
                    {"ide": o.ide, "codigo": o.codigo, "nombre": o.nombre,
                     "empresa": o.empresa,     # F-023 (R40)
                     "empresa_nombre": nombre_empresa_o_vacio(o.empresa)}
                    for o in normales
                ] + entradas,
            }
        )

    def _jornada_sugerida(cd: float | None) -> float:
        # CanDefecto no valido (vacio o <= minimo) -> jornada por defecto
        # (mismo umbral que sv3 al reclasificar extras). La comparten
        # `/api/sigrid/empleados` y `/api/sigrid/recursos` (F-035).
        return jornada_efectiva(
            cd,
            minimo=settings.candef_minimo_valido,
            por_defecto=settings.jornada_por_defecto,
        )

    @app.get("/api/sigrid/empleados", include_in_schema=False)
    def sigrid_empleados(
        fecha: str | None = Query(default=None),
    ) -> JSONResponse:
        """Empleados de Sigrid para «+ Nuevo».

        `jornada_sugerida` es el candef efectivo y NO cambia: hay JS que ya
        la consume. Con `fecha` (ISO) se anade ademas `jornada_dia`, que es
        la jornada de ESE dia para ese trabajador (F-015, R26): el viernes
        de un recurso de regimen 42 son 6 h, no 9.
        """
        dia: date | None = None
        if fecha:
            try:
                dia = date.fromisoformat(str(fecha)[:10])
            except (TypeError, ValueError):
                return JSONResponse(
                    {"ok": False, "error": "fecha debe ser YYYY-MM-DD",
                     "items": []},
                    status_code=422)
        if not empleado_catalog.enabled:
            return JSONResponse(
                {"ok": False, "error": "Sigrid no configurado en el sv4.",
                 "items": []}
            )
        try:
            items = empleado_catalog.list()
        except Exception as exc:  # noqa: BLE001
            logger.warning("[sigrid-lookup] empleados fallo: %r", exc)
            return JSONResponse(
                {"ok": False, "error": f"Error consultando Sigrid: {exc}",
                 "items": []}
            )
        _sugerida = _jornada_sugerida

        def _del_dia(empleado) -> float:
            def _es_laborable(d: date) -> bool:
                return calendario_provider.dia(d, empleado.dni).laborable

            return jornada_dia(
                dia, candef=empleado.candef,          # type: ignore[arg-type]
                minimo=settings.candef_minimo_valido,
                por_defecto=settings.jornada_por_defecto,
                mapa=mapa_semanal, es_laborable=_es_laborable,
                excepcion=jornada_provider.excepcion_para(empleado.dni, dia),
            )

        salida: list[dict[str, Any]] = []
        for e in items:
            fila: dict[str, Any] = {
                "ide": e.ide, "codigo": e.codigo, "nombre": e.nombre,
                "dni": e.dni, "reside": e.reside, "categoria": e.categoria,
                "candef": e.candef,
                "jornada_sugerida": _sugerida(e.candef),
                "empresa": e.empresa,          # F-023 (R40)
                "empresa_nombre": nombre_empresa_o_vacio(e.empresa),  # F-039
            }
            if dia is not None:
                fila["jornada_dia"] = _del_dia(e)
            salida.append(fila)
        return JSONResponse({"ok": True, "items": salida})

    @app.get("/api/sigrid/recursos", include_in_schema=False)
    def sigrid_recursos(
        empresa: int | None = Query(default=None),
    ) -> JSONResponse:
        """F-035 (R5): recursos ACTIVOS de clase persona para los selectores
        de trabajador, de `empresa` (o todos). `guardar` son los
        `empleado_*` que el portal escribe al elegirlo (R12/R13)."""
        if not recurso_catalog.enabled:
            return JSONResponse(
                {"ok": False, "error": "Sigrid no configurado en el sv4.",
                 "items": []}
            )
        try:
            items = recurso_catalog.list(empresa)
        except Exception as exc:  # noqa: BLE001
            logger.warning("[sigrid-lookup] recursos fallo: %r", exc)
            return JSONResponse(
                {"ok": False, "error": f"Error consultando Sigrid: {exc}",
                 "items": []}
            )
        if not recurso_catalog.cargado:
            # El catalogo traga el fallo (R6) pero nunca cargo: una lista
            # vacia aqui pareceria buena. Revision 1 de F-035.
            return JSONResponse(
                {"ok": False, "items": [],
                 "error": "Sigrid no respondio al cargar los recursos."}
            )
        salida = [
            {"ide": r.ide, "codigo": r.codigo, "nombre": r.nombre,
             "dni": r.dni, "empresa": r.empresa,
             "empresa_nombre": nombre_empresa_o_vacio(r.empresa),  # F-039
             "categoria": r.categoria, "candef": r.candef,
             "jornada_sugerida": _jornada_sugerida(r.candef),
             "guardar": asignacion_de(r).como_guardar()}
            for r in items
        ]
        return JSONResponse({"ok": True, "items": salida})

    @app.get("/api/sigrid/partidas", include_in_schema=False)
    def sigrid_partidas(obra_ide: int = Query(...)) -> JSONResponse:
        """Partidas HOJA (sin hijos) del presupuesto de la obra, para imputar.
        Devuelve CD/CI/CP/OTRO sin restriccion (solo se exige que sean hoja)."""
        if sigrid_client is None:
            return JSONResponse(
                {"ok": False, "error": "Sigrid no configurado en el sv4.",
                 "items": []}
            )
        from application.services.partida_catalog import (
            build_arbol_partidas,
            partidas_hoja,
        )
        try:
            filas = sigrid_client.fetch_partidas_obra(obra_ide)
        except Exception as exc:  # noqa: BLE001
            logger.warning("[sigrid-lookup] partidas fallo: %r", exc)
            return JSONResponse(
                {"ok": False, "error": f"Error consultando Sigrid: {exc}",
                 "items": []}
            )
        nodos = build_arbol_partidas(filas)
        items = [
            {"ide": n.ide, "cod": n.cod, "res": n.res, "capitulo": n.categoria}
            for n in partidas_hoja(nodos)
        ]
        return JSONResponse({"ok": True, "items": items})

    # ---------------- Visor del PDF del parte ------------------------ #
    @app.get("/partes/{document_id}/preview", response_class=Response)
    def parte_preview(document_id: str) -> Response:
        ref = repository.get_sharepoint_ref(document_id)
        if ref is None:
            raise HTTPException(status_code=404, detail="Parte no encontrado")

        external = ref.get("url")
        if not settings.preview_enabled:
            return HTMLResponse(_preview_error_html(
                title="Visor no configurado",
                message="Falta GRAPH_KEY en el .env del portal (sv4).",
                external_url=external,
            ))
        item_id = (ref.get("item_id") or "").strip()
        drive_id = (ref.get("drive_id") or "").strip() or (
            settings.sharepoint_drive_id or ""
        ).strip()
        if not item_id or not drive_id:
            return HTMLResponse(_preview_error_html(
                title="Parte sin archivo en SharePoint",
                message=(
                    "Este parte no tiene referencia de SharePoint guardada "
                    "(se proceso sin archivar o antes de activar SharePoint). "
                    "Reprocesa el parte para poder visualizarlo."
                ),
                external_url=external,
            ))

        token_provider: GraphTokenProvider | None = app.state.graph_token_provider
        if token_provider is None:
            return HTMLResponse(_preview_error_html(
                title="Graph no disponible",
                message="No se pudo inicializar el acceso a Microsoft Graph.",
                external_url=external,
            ))

        content_url = (
            f"https://graph.microsoft.com/v1.0/drives/{drive_id}"
            f"/items/{item_id}/content"
        )
        try:
            headers = {"Authorization": f"Bearer {token_provider.get_token()}"}
            timeout = httpx.Timeout(
                settings.graph_timeout_s, connect=min(20, settings.graph_timeout_s)
            )
            with httpx.Client(timeout=timeout, follow_redirects=True) as client:
                resp = client.get(content_url, headers=headers)
            if resp.status_code >= 300:
                logger.warning(
                    "[preview] Graph content %s para item=%s: %s",
                    resp.status_code, item_id, resp.text[:300],
                )
                return HTMLResponse(_preview_error_html(
                    title="No se pudo descargar el archivo",
                    message=f"Graph devolvio {resp.status_code} al descargar el PDF.",
                    external_url=external,
                ))
            media = _guess_pdf_media_type(ref.get("filename"))
            fname = ref.get("filename") or "parte.pdf"
            return Response(
                content=resp.content,
                media_type=media,
                headers={
                    "Content-Disposition": f'inline; filename="{fname}"',
                    "Cache-Control": "no-store",
                },
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("[preview] error document_id=%s", document_id)
            return HTMLResponse(_preview_error_html(
                title="Error obteniendo la vista previa",
                message=str(exc),
                external_url=external,
            ))

    # ------- F-043: alcance del parte y estado del recalculo ---------- #
    @app.get("/api/partes/{document_id}/alcance", include_in_schema=False)
    def get_parte_alcance(document_id: str) -> dict[str, Any]:
        """Trabajadores y lineas activas del parte, para el texto de la
        confirmacion del cambio de fecha (R2-R4). Solo lectura."""
        alcance = repository.alcance_parte(document_id)
        if alcance is None:
            raise HTTPException(status_code=404, detail="Parte no encontrado")
        return {"ok": True, **alcance}

    @app.get("/api/recalculo", include_in_schema=False)
    def get_recalculo(ids: str = Query(default="")) -> JSONResponse:
        """Estado del recalculo de 1 a 50 documentos (R17); lo sondea el
        portal mientras un parte esta en espera. Solo lectura."""
        pedidos = list(dict.fromkeys(
            i.strip() for i in ids.split(",") if i.strip()))
        if not 1 <= len(pedidos) <= MAX_IDS_RECALCULO:
            return JSONResponse(
                {"ok": False, "error": "Pide entre 1 y 50 documentos."},
                status_code=422)
        return JSONResponse({"ok": True,
                             "estados": repository.estados_recalculo(pedidos)})

    # ---------------- Edicion de cabecera del parte ------------------ #
    @app.patch("/api/partes/{document_id}/fecha")
    def patch_parte_fecha(
        document_id: str,
        request: Request,
        payload: FechaPayload = Body(...),
    ) -> dict[str, Any]:
        parsed = _parse_fecha_to_iso_int(payload.fecha)
        if parsed is None:
            raise HTTPException(status_code=400, detail="Fecha invalida.")
        fecha_iso, fecha_int = parsed
        ok = repository.update_parte_fecha(
            document_id=document_id, fecha_iso=fecha_iso, fecha_int=fecha_int
        )
        if not ok:
            raise HTTPException(status_code=404, detail="Parte no encontrado")
        # F-042: la fecha YA esta confirmada (R2); el reparto ordinaria/
        # extra lo recalcula sv3. Se pide aunque la fecha no cambie (DA5:
        # volver a guardarla es el reintento manual) y un fallo de la
        # cola no deshace la fecha (R3).
        recalculo = _pedir_recalculo_seguido(
            document_id, MOTIVO_CAMBIO_FECHA, _actor(request))
        return {"ok": True, "fecha": fecha_iso, "fecha_int": fecha_int,
                "recalculo": recalculo}

    # ----------------------------------------------------------- #
    # F-084: partes con problemas (pestaña y contador) y recuperar
    # un parte sustituido por el reemplazo de sv3.
    # ----------------------------------------------------------- #
    @app.get("/problemas", response_class=HTMLResponse,
             include_in_schema=False)
    def problemas(request: Request,
                  message: str | None = Query(default=None)) -> HTMLResponse:
        filas = repository.list_partes_con_problemas()
        grupos: list[dict] = []
        for fila in filas:   # ya vienen por motivo y fecha (R11)
            if not grupos or grupos[-1]["motivo"] != fila["motivo"]:
                grupos.append({"motivo": fila["motivo"],
                               "texto": fila["texto_motivo"],
                               "cuenta": fila["cuenta"], "filas": []})
            grupos[-1]["filas"].append(fila)
        context = {
            "request": request,
            "title": settings.app_title,
            "preview_enabled": settings.preview_enabled,
            "grupos": grupos,
            "textos": TEXTOS_PROBLEMAS,
            "total": sum(1 for f in filas if f["cuenta"]),
            "n_filas": len(filas),
            "message": message,
        }
        return templates.TemplateResponse(
            request=request, name="problemas.html", context=context
        )

    @app.get("/api/problemas/resumen", include_in_schema=False)
    def problemas_resumen() -> JSONResponse:
        """R25: el contador de la navegacion. Un fallo no rompe la pagina:
        200 con `ok: false` y el JS no pinta nada."""
        try:
            res = repository.resumen_problemas()
        except Exception as exc:  # noqa: BLE001
            logger.warning("[problemas] no se pudo calcular el resumen (%s)",
                           type(exc).__name__)
            return JSONResponse({"ok": False, "total": 0})
        return JSONResponse({"ok": True, "total": res["total"],
                             "por_motivo": res["por_motivo"]})

    @app.post("/api/partes/{document_id}/recuperar", include_in_schema=False)
    def recuperar_parte(
        document_id: str,
        request: Request,
        payload: RecuperarPayload | None = Body(default=None),
    ) -> JSONResponse:
        """R17-R22: devuelve activo un sustituido, con fecha opcional."""
        fecha_iso = fecha_int = None
        texto = ((payload.fecha if payload else None) or "").strip()
        if texto:
            parsed = _parse_fecha_to_iso_int(texto)
            if parsed is None:
                return JSONResponse({"ok": False, "error": "Fecha invalida."},
                                    status_code=400)
            fecha_iso, fecha_int = parsed
        actor = _actor(request)
        try:
            res = repository.recuperar_parte(
                document_id=document_id, fecha_iso=fecha_iso,
                fecha_int=fecha_int, actor=actor)
        except ChoqueRecuperarError as exc:   # R19
            return JSONResponse({"ok": False, "error": exc.motivo,
                                 "partes": exc.partes}, status_code=409)
        except (NoRecuperableError, DuplicadoActivoError) as exc:   # R20, R22
            return JSONResponse({"ok": False, "error": exc.motivo},
                                status_code=409)
        # CongeladoError y RecalculandoError (R21): el 409 de F-004.
        if res is None:
            return JSONResponse({"ok": False, "error": "Parte no encontrado"},
                                status_code=404)
        # R18: la recuperacion ya esta confirmada; un fallo de la cola no
        # la deshace.
        recalculo = _pedir_recalculo_seguido(
            document_id, MOTIVO_RECUPERAR_PARTE, actor)
        return JSONResponse({"ok": True, "document_id": res["document_id"],
                             "fecha": res["fecha"], "recalculo": recalculo})

    def _norm_grupos(cod: str | None) -> str:
        """Normaliza un codigo de partida por grupos numericos: '3.9' y
        '03.09' son la misma partida. Los grupos no numericos se comparan
        en mayusculas tal cual (CI.1.10 == ci.1.10)."""
        partes = [p.strip() for p in (cod or "").strip().upper().split(".")]
        out = []
        for p in partes:
            out.append(str(int(p)) if p.isdigit() else p)
        return ".".join(x for x in out if x)

    def _casar_partida_por_codigo(objetivo: str | None,
                                  hojas: list[dict]) -> dict | None:
        """Match del codigo contra las partidas-hoja de la obra nueva:
        (1) igualdad normalizada; (2) prefijo normalizado UNICO. Ambiguo o
        inexistente -> None (queda en blanco con aviso en el front)."""
        objetivo_n = _norm_grupos(objetivo)
        if not objetivo_n:
            return None
        exactas = [h for h in hojas if _norm_grupos(h.get("cod")) == objetivo_n]
        if len(exactas) == 1:
            return exactas[0]
        if len(exactas) > 1:
            return None
        prefijo = [h for h in hojas
                   if _norm_grupos(h.get("cod")).startswith(objetivo_n + ".")]
        if len(prefijo) == 1:
            return prefijo[0]
        return None

    @app.patch("/api/partes/{document_id}/obra")
    def patch_parte_obra(
        document_id: str,
        request: Request,
        payload: ObraPayload = Body(...),
    ) -> dict[str, Any]:
        if not payload.codigo:
            raise HTTPException(status_code=400, detail="Falta el codigo de obra.")
        # Resuelve ide/nombre desde el catalogo (fuente de verdad); si no esta
        # cableado o no se encuentra, usa lo que envie el front. F-023: por
        # el IDE que eligio el usuario: un codigo puede ser de dos obras
        # (gemelas de dos empresas) y por codigo solo se resuelve si es unico.
        ide = payload.ide
        nombre = payload.nombre
        codigo = payload.codigo
        codigo_real = payload.codigo
        if obra_catalog.enabled:
            opt = obra_catalog.get_by_ide(
                payload.ide) or obra_catalog.get_by_codigo(
                    payload.codigo)
            if opt is not None:
                ide = opt.ide
                nombre = opt.nombre
                codigo_real = opt.codigo
        # F-072 (R27, R28): una obra agrupada solo con una entrada valida.
        entrada = None
        if payload.partida_ide is not None:
            entrada = catalogo_entradas.entrada(payload.ide,
                                                payload.partida_ide)
            if entrada is None:
                raise HTTPException(
                    status_code=422,
                    detail="Esa entrada de obra agrupada no esta en el "
                           "catalogo: elige otra obra.")
            ide, codigo, nombre = (entrada.obra_ide, entrada.obra_codigo,
                                   entrada.obra_nombre)
        elif settings.obras_agrupadas.tipo_de(codigo_real):
            raise HTTPException(
                status_code=422,
                detail="Es una obra agrupada (postventa o VAR): elige una de "
                       "sus entradas.")
        objetivos = repository.update_parte_obra(
            document_id=document_id,
            obra_ide=ide,
            obra_codigo=codigo,
            obra_nombre=nombre,
            **({"entrada": entrada} if entrada is not None else {}),
        )
        if objetivos is None:
            raise HTTPException(status_code=404, detail="Parte no encontrado")

        # Re-casar las partidas contra el presupuesto de la obra NUEVA:
        # los paride del presupuesto viejo no valen aunque el codigo sea
        # el mismo texto. Match por codigo normalizado + prefijo unico.
        recasadas, sin_match = 0, 0
        if objetivos and ide and settings.sigrid_lookup_enabled and sigrid_client:
            try:
                from application.services.partida_catalog import (
                    build_arbol_partidas, partidas_hoja,
                )
                filas = sigrid_client.fetch_partidas_obra(int(ide))
                hojas = [
                    {"ide": n.ide, "cod": n.cod, "res": n.res,
                     "capitulo": n.categoria}
                    for n in partidas_hoja(build_arbol_partidas(filas))
                ]
                for obj in objetivos:
                    match = _casar_partida_por_codigo(
                        obj.get("objetivo_cod"), hojas
                    )
                    if match:
                        repository.aplicar_partida_recasada(
                            registro_id=obj["registro_id"], partida=match,
                            metodo=obj.get("metodo_previo") or "parte",
                            score=obj.get("score_previo"),
                        )
                        recasadas += 1
                    else:
                        sin_match += 1
                logger.info(
                    "[obra-cambiada] parte=%s partidas re-casadas=%s "
                    "sin_match=%s (obra %s)",
                    document_id, recasadas, sin_match, payload.codigo,
                )
            except Exception:  # noqa: BLE001
                sin_match = len(objetivos)
                logger.warning(
                    "[obra-cambiada] fallo re-casando partidas; quedan en "
                    "blanco para imputar a mano", exc_info=True,
                )
        elif objetivos:
            sin_match = len(objetivos)

        # F-089 (R17): con seguimiento, tras re-casar las partidas. El
        # repositorio devuelve False (no None) si el parte no existe: ahi
        # no se pide nada.
        recalculo = None
        if objetivos is not False:
            recalculo = _pedir_recalculo_seguido(
                document_id, MOTIVO_CAMBIO_OBRA, _actor(request))
        return {
            "ok": True,
            "obra_ide": ide,
            "obra_codigo": codigo,
            "obra_nombre": nombre,
            "partidas_recasadas": recasadas,
            "partidas_sin_match": sin_match,
            "recalculo": recalculo,
        }

    # ---------------- Edicion de registros --------------------------- #
    @app.post("/api/registros/{registro_id}/extra", include_in_schema=False)
    async def registro_crear_extra(registro_id: int, request: Request) -> JSONResponse:
        """Crea la linea EXTRA de un (trabajador, dia) desde la matriz,
        clonando el contexto del registro ORDINARIO ``registro_id``. El
        codigo de hora extra se resuelve best-effort contra reshor."""
        body = await request.json()
        try:
            horas = float(body.get("horas"))
        except (TypeError, ValueError):
            return JSONResponse({"ok": False, "error": "horas invalidas"},
                                status_code=422)
        reside = repository.get_registro_recurso(registro_id)
        hora_info = None
        if reside and settings.sigrid_lookup_enabled and sigrid_client:
            try:
                hora_info = sigrid_client.fetch_hora_extra_recurso(reside)
            except Exception:  # noqa: BLE001
                logger.warning(
                    "[crear-extra] fallo resolviendo hora extra del "
                    "recurso=%s; la linea queda sin codigo",
                    reside, exc_info=True,
                )
        nuevo_id = repository.crear_extra_desde(
            registro_id=registro_id, horas=horas, hora=hora_info,
        )
        if nuevo_id is None:
            return JSONResponse({"ok": False, "error": "registro no valido"},
                                status_code=404)
        # F-089 (R17): con seguimiento, el parte de la linea base.
        documento = repository.get_registro_documento(registro_id)
        recalculo = (_pedir_recalculo_seguido(
            documento, MOTIVO_NUEVA_EXTRA, _actor(request))
            if documento else None)
        return JSONResponse({"ok": True, "id": nuevo_id,
                             "recalculo": recalculo})

    # ------------- F-049: editor de celda de la matriz de obra -------- #
    def _hora_ordinaria_celda(categoria: str | None) -> dict | None:
        """R21: el código de la ordinaria nueva por categoría, con el mismo
        matcher que «+ Nuevo». None si Sigrid no está, falla o no casa."""
        if sigrid_client is None:
            return None
        try:
            match = TipoHoraMatcher(sigrid_client.fetch_tipos_hora()).match(
                categoria, extra=False)
        except Exception as exc:  # noqa: BLE001
            logger.warning("[celda] fallo consultando los tipos de hora "
                           "(%s)", type(exc).__name__)
            return None
        if match is None:
            return None
        return {"hora_ide": match.ide, "hora_codigo": match.codigo,
                "hora_descripcion": match.descripcion,
                "hora_ext": match.ext, "hora_precio_coste": match.pre,
                "hora_precio_nomina": match.prenom,
                "hora_match_method": match.method}

    def _hora_extra_celda(reside: int | None) -> dict | None:
        """R21: la primera hora `HE%` del recurso (la de `/extra`). None si
        Sigrid no está, falla o el recurso no la tiene."""
        if sigrid_client is None or not reside:
            return None
        try:
            hora = sigrid_client.fetch_hora_extra_recurso(reside)
        except Exception as exc:  # noqa: BLE001
            logger.warning("[celda] fallo consultando la hora extra del "
                           "recurso (%s)", type(exc).__name__)
            return None
        if not hora:
            return None
        return {"hora_ide": hora.get("ide"), "hora_codigo": hora.get("cod"),
                "hora_descripcion": hora.get("res"), "hora_ext": 1,
                "hora_precio_coste": hora.get("pre"),
                "hora_precio_nomina": None, "hora_match_method": "manual"}

    @app.post("/api/matriz/celda", include_in_schema=False)
    def matriz_celda_guardar(
        request: Request, payload: CeldaPayload = Body(...),
    ) -> JSONResponse:
        """F-049 (R7, R11-R24, R33-R35, R38, R39): guarda la celda entera
        en una transacción y pide UN recálculo con pedido compartido de los
        partes tocados, de los demás partes de la celda (F-057) y de los de
        otras obras del mismo día."""
        fecha_iso = payload.fecha.isoformat()
        ctx = repository.contexto_celda(obra_key=payload.obra_key,
                                        worker_key=payload.worker_key,
                                        fecha_iso=fecha_iso)
        if ctx is None:
            return JSONResponse({"ok": False, "error": MOTIVO_CELDA_CAMBIADA},
                                status_code=409)
        hora_ordinaria = hora_extra = None
        if ctx["plantilla_id"] is not None:
            if payload.nueva_ordinaria:
                hora_ordinaria = _hora_ordinaria_celda(ctx["categoria"])
                if hora_ordinaria is None:
                    logger.warning("[celda] la ordinaria nueva se crea sin "
                                   "código de hora (obra=%s fecha=%s)",
                                   payload.obra_key, fecha_iso)
            if payload.nueva_extra:
                hora_extra = _hora_extra_celda(ctx["reside"])
                if hora_extra is None:
                    logger.warning("[celda] la extra nueva se crea sin "
                                   "código de hora (obra=%s fecha=%s)",
                                   payload.obra_key, fecha_iso)
        actor = _actor(request)
        try:
            res = repository.guardar_celda(
                obra_key=payload.obra_key, worker_key=payload.worker_key,
                fecha_iso=fecha_iso,
                cambios=[Cambio(l.id, l.antes, l.horas)
                         for l in payload.lineas],
                nueva_ordinaria=payload.nueva_ordinaria,
                nueva_extra=payload.nueva_extra,
                hora_ordinaria=hora_ordinaria, hora_extra=hora_extra,
                plantilla_esperada=ctx["plantilla_id"], by=actor)
        except CeldaInvalida as exc:
            return JSONResponse({"ok": False, "error": str(exc)},
                                status_code=exc.status)
        recalculo = None
        if res["editadas"] or res["creadas"]:
            afectados = [a["document_id"] for a in res["afectadas"]]
            recalculo, pedido = _pedir_recalculo_compartido(
                res["documentos"] + res["de_la_celda"] + afectados,
                MOTIVO_EDICION_CELDA, actor)
            logger.info(
                "[celda] guardada obra=%s fecha=%s editadas=%s "
                "materializadas=%s creadas=%s documentos=%s de_la_celda=%s "
                "afectados=%s pedido=%s recalculo=%s", payload.obra_key,
                fecha_iso, res["editadas"], res["materializadas"],
                res["creadas"], res["documentos"], res["de_la_celda"],
                afectados, pedido, recalculo)
        return JSONResponse({"ok": True, "editadas": res["editadas"],
                             "creadas": res["creadas"],
                             "recalculo": recalculo,
                             "afectadas": res["afectadas"]})

    @app.get("/api/matriz/celda/otras", include_in_schema=False)
    def matriz_celda_otras(
        obra_key: str = Query(min_length=1),
        worker_key: str = Query(min_length=1),
        fecha: date = Query(),
    ) -> JSONResponse:
        """F-049 (R36, R38): otras obras del mismo (recurso, día), solo
        lectura; el popup las avisa al abrirse."""
        return JSONResponse({"ok": True, "afectadas": repository.otras_de_celda(
            obra_key=obra_key, worker_key=worker_key,
            fecha_iso=fecha.isoformat())})

    # ------------------------------------------------------------------ #
    # APROBAR -> registrar en Sigrid (delegado en partes-transfer, sv5)
    # ------------------------------------------------------------------ #

    def _preparar_registro(
            body: dict, repartos_decididos: frozenset[int] = frozenset(),
    ) -> Preparado | JSONResponse:
        """Las lineas a registrar, repartidas por obra (F-022 §D).

        F-024 (R22, R23): las lineas `registrado` no viajan nunca y las
        `borrado_sigrid` solo con `incluir_borradas`; `excluidas` NO va en
        el payload de sv5, va en la respuesta al navegador.

        F-022: con `ambito`, los ids tienen que ser de la vista (R10-R12);
        sin el, como hasta ahora (ids sueltos u `obra_key`). Mas de
        `APROBACION_MAX_OBRAS` obras se rechaza con el desglose (R15).
        """
        try:
            ids = list(dict.fromkeys(
                int(i) for i in (body.get("registro_ids") or []) if i))
        except (TypeError, ValueError):
            return JSONResponse(
                {"ok": False, "error": "registro_ids no validos"},
                status_code=422)
        if body.get("ambito") is not None:
            rechazo = _validar_ambito(body["ambito"], ids)
            if rechazo is not None:
                return rechazo
        elif not ids:
            obra_key = (body.get("obra_key") or "").strip()
            if not obra_key:
                return JSONResponse(
                    {"ok": False, "error": "faltan registro_ids u obra_key"},
                    status_code=422)
            ids = repository.registro_ids_de_obra(
                obra_key, period_key=body.get("period"),
                mode=(body.get("mode") or "nomina"))
        # F-025 (R9, R12): con la tabla de clases, los dias con una
        # incidencia de dia completo y horas se quedan fuera, sin override.
        datos = repository.lineas_para_registro(
            ids, incluir_borradas=bool(body.get("incluir_borradas")),
            incidencias=tabla_incidencias,
            repartos_decididos=repartos_decididos,   # F-046 (R32)
            mover_ciz=settings.mover_ciz,            # F-060 (R26 bis)
            mover_inicio=settings.mover_inicio)      # F-085 (R29)
        excluidas = datos["excluidas"]
        if not datos["lineas"]:
            return JSONResponse(
                {"ok": False, "error": _motivo_sin_lineas(excluidas),
                 "excluidas": excluidas},
                status_code=422)
        grupos = [GrupoObra(**g) for g in datos["grupos"]]
        maximo = settings.aprobacion_max_obras
        if len(grupos) > maximo:
            return JSONResponse(
                {"ok": False,
                 "error": f"la aprobacion abarca {len(grupos)} obras y el "
                          f"maximo es {maximo}: filtra la tabla o "
                          "selecciona menos obras",
                 "obras": [{"clave": g.clave,
                            "codigo": g.obra.get("codigo"),
                            "nombre": g.obra.get("nombre"),
                            "lineas": len(g.lineas)} for g in grupos],
                 "excluidas": excluidas},
                status_code=422)
        claves = repartir_claves(
            [str(k) for k in (body.get("pisar_claves") or [])],
            [g.clave for g in grupos])
        if claves is None:
            return JSONResponse(
                {"ok": False,
                 "error": "con varias obras, cada clave que pisar tiene que "
                          f"llevar su obra (<obra>{SEPARADOR_CLAVE}<clave>)"},
                status_code=422)
        # F-088 (R15, R16): las de anadir se reparten igual; una clave que
        # se pide pisar y anadir a la vez no llega a sv5.
        anadir = repartir_claves(
            [str(k) for k in (body.get("anadir_claves") or [])],
            [g.clave for g in grupos])
        if anadir is None:
            return JSONResponse(
                {"ok": False,
                 "error": "con varias obras, cada clave que añadir tiene que "
                          f"llevar su obra (<obra>{SEPARADOR_CLAVE}<clave>)"},
                status_code=422)
        if any(set(claves[g]) & set(anadir[g]) for g in claves):
            return JSONResponse(
                {"ok": False,
                 "error": "una clave no puede pisarse y añadirse a la vez"},
                status_code=422)
        return Preparado(grupos=grupos, claves=claves, datos=datos,
                         anadir=anadir)

    def _payload_grupo(grupo: GrupoObra, claves: list[str],
                       actor: str | None, anadir=()) -> dict:
        """El payload de sv5 de una obra: la forma de siempre (R33).

        `actor` viene por parametro y no se resuelve aqui: la identidad se
        lee en UN solo sitio (F-017 R10). F-088 (R15): `anadir_claves` solo
        viaja si hay alguna, para que el payload sin «anadir» siga siendo
        el de siempre.
        """
        payload = {"obra": grupo.obra, "lineas": grupo.lineas,
                   "pisar_claves": claves, "usuario": actor}
        if anadir:
            payload["anadir_claves"] = list(anadir)
        return payload

    def _rechazo_ambito(error: str, **extra) -> JSONResponse:
        return JSONResponse(dict({"ok": False, "error": error}, **extra),
                            status_code=422)

    def _validar_ambito(ambito, ids: list[int]) -> JSONResponse | None:
        """F-022 (R10-R12, DA7): los ids pedidos tienen que ser de la vista
        de la que salen. Uno ajeno (otra obra, otro periodo, otra persona,
        la papelera o inexistente) rechaza la peticion ENTERA, sin llamar a
        sv5 ni marcar nada: es la senal de una pagina desfasada."""
        if not isinstance(ambito, dict):
            return _rechazo_ambito("ambito no valido")
        vista = ambito.get("vista")
        if vista not in ("obra", "trabajador"):
            return _rechazo_ambito(
                f"ambito no valido: vista desconocida ({vista!r})")
        campo = "obra_key" if vista == "obra" else "worker_key"
        clave = str(ambito.get(campo) or "").strip()
        if not clave:
            return _rechazo_ambito(f"ambito no valido: falta {campo}")
        if not ids:
            return _rechazo_ambito("no hay lineas seleccionadas que aprobar")
        if len(ids) > MAX_IDS_APROBACION:
            return _rechazo_ambito(
                f"demasiadas lineas en una aprobacion ({len(ids)}); el "
                f"maximo es {MAX_IDS_APROBACION}")
        if vista == "obra":
            permitidos = repository.registro_ids_de_obra(
                clave, period_key=ambito.get("period") or None,
                mode=ambito.get("mode") or "nomina")
        else:
            permitidos = repository.registro_ids_de_trabajador(clave)
        ajenos = set(ids) - set(permitidos)
        fuera = len(ajenos)
        if fuera:
            logger.warning("[aprobar] %s id(s) fuera del ambito %s=%s",
                           fuera, campo, clave)
            # F-069 (R20, R21, DA1): si alguno ya no existe, lo mas probable
            # es que sv3 este recalculando las extras: se dice y se pide
            # recargar. Una sola consulta y solo cuando ya hay ids fuera.
            inexistentes = len(
                ajenos - repository.registro_ids_existentes(sorted(ajenos)))
            if inexistentes:
                return _rechazo_ambito(
                    f"{fuera} línea(s) no son de esta vista: {inexistentes} "
                    "ya no existen porque se están recalculando las extras. "
                    "Recarga en unos segundos y vuelve a seleccionar",
                    fuera_de_ambito=fuera, inexistentes=inexistentes)
            return _rechazo_ambito(
                f"{fuera} linea(s) no son de esta vista (otra obra, otro "
                "periodo, otra persona o en la papelera): recarga la pagina "
                "y vuelve a seleccionar", fuera_de_ambito=fuera)
        return None

    def _partes_nuevos(recalculando: set[str]) -> set[str]:
        """F-047 (R13): de los documentos en espera, los partes nuevos. Sin
        espera, ni una consulta mas."""
        if not recalculando:
            return set()
        return {d for d, m in repository.motivos_espera(recalculando).items()
                if m == MOTIVO_NUEVO}

    def _motivo_sin_lineas(excluidas: dict) -> str:
        """R23: por que no queda nada que registrar."""
        partes = []
        if excluidas.get("registrado"):
            partes.append(f"{excluidas['registrado']} ya registrada(s) en "
                          "Sigrid (no se reenvian)")
        if excluidas.get("borrado_sigrid"):
            partes.append(f"{excluidas['borrado_sigrid']} borrada(s) en "
                          "Sigrid (para reenviarlas, marca «Incluir las "
                          "borradas en Sigrid» o usa «Reaprobar»)")
        if excluidas.get("dedicacion"):
            # F-019 (R17).
            partes.append(f"{excluidas['dedicacion']} enviada(s) a "
                          "dedicación (para reenviarlas, «Retirar de "
                          "dedicación»)")
        if excluidas.get("incompatible"):
            # F-025 (R10).
            partes.append(f"{excluidas['incompatible']} con una incidencia "
                          "de día completo y horas el mismo día (corrige el "
                          "día en el portal)")
        if excluidas.get("recalculando"):
            # F-047 (R17).
            partes.append(f"{excluidas['recalculando']} en espera de "
                          "reparto (pulsa Actualizar cuando termine)")
        if not partes:
            return "no hay lineas activas que registrar"
        return "no hay lineas que registrar: " + " y ".join(partes)

    def _fecha_de_linea(linea: dict) -> date | None:
        """La fecha de una linea del payload, que viaja como YYYYMMDD."""
        fi = _as_int(linea.get("fecha_int"))
        if not fi:
            return None
        try:
            return date(fi // 10000, (fi // 100) % 100, fi % 100)
        except ValueError:
            return None

    def _avisos_calendario(lineas: list[dict]) -> list[dict]:
        """R18: lineas con horas (> 0) en dia festivo o domingo.

        Informativo: no altera QUE se registra. Sirve para que quien
        aprueba un mes entero vea, antes de darle al boton, que hay horas
        en dias no laborables — correcto a veces, error de fecha otras.
        """
        avisos: list[dict] = []
        nombres: dict[str, Callable[[date], str | None]] = {}
        for linea in lineas:
            if abs(float(linea.get("horas") or 0.0)) <= 1e-9:
                continue
            d = _fecha_de_linea(linea)
            if d is None:
                continue
            dni = linea.get("dni")
            resolutor = nombres.get(str(dni))
            if resolutor is None:
                resolutor = calendario_provider.holiday_name_para(dni)
                nombres[str(dni)] = resolutor
            nombre = resolutor(d)
            if nombre:
                tipo, motivo = "festivo", f"dia festivo ({nombre})"
            elif d.weekday() == 6:
                tipo, motivo = "domingo", "domingo"
            else:
                continue
            avisos.append({
                "registro_id": linea.get("registro_id"),
                "fecha": d.isoformat(),
                "nombre": linea.get("nombre"),
                "horas": linea.get("horas"),
                "tipo": tipo,
                "motivo": f"horas registradas en {motivo}",
            })
        return avisos

    def _calendario_fiable(lineas: list[dict]) -> bool:
        """True si el calendario de TODAS las lineas del lote es de fiar.

        F-032 (R22): False si algun trabajador no tiene fila en
        `festivos_trabajador` (o no se pudo leer); solo enciende el
        `aviso_sesame` del preflight, ya no bloquea nada (DA17 = B).
        `fiable_para` devuelve True siempre que Sesame no este
        configurado, asi que con la feature apagada no hay aviso (R27).
        """
        consultas: set[tuple[str | None, int]] = set()
        for linea in lineas:
            d = _fecha_de_linea(linea)
            if d is not None:
                consultas.add((linea.get("dni"), d.year))
        return calendario_provider.fiable_para(consultas)

    # ------------------------------------------------------------------ #
    # F-046: reajuste del reparto al aprobar (aviso y decision humana).
    # ------------------------------------------------------------------ #
    def _ids_pedidos(body: dict) -> list[int]:
        """Los `registro_ids` de la peticion (vacio si no son validos: la
        validacion de verdad la hace `_preparar_registro`)."""
        try:
            return list(dict.fromkeys(
                int(i) for i in (body.get("registro_ids") or []) if i))
        except (TypeError, ValueError):
            return []

    def _veredictos_reparto(filas: list[dict]) -> dict[int, dict]:
        """R30: sv5 `comprobar` de cada reparto con lineas en Sigrid (las
        solo aprobadas no van a sv5, DA11). Solo lectura; un fallo deja el
        reparto sin poder aplicarse, con su motivo."""
        out: dict[int, dict] = {}
        for f in filas:
            if f["estado"] not in (ESTADO_PENDIENTE, ESTADO_APLICANDO):
                continue
            payload = payload_reajuste(f, f.get("reservas"))
            if not payload["lineas"]:
                continue
            if transfer_client is None:
                out[f["id"]] = {"error": "registro en Sigrid no configurado "
                                         "(TRANSFER_BASE_URL)", "lineas": {}}
                continue
            try:
                r = transfer_client.reajuste_comprobar(
                    payload, timeout_s=settings.comprobacion_sigrid_timeout_s)
            except Exception as exc:  # noqa: BLE001
                logger.warning("[reparto] comprobar el reparto %s fallo",
                               f["id"], exc_info=True)
                r = {"ok": False, "error": str(exc)}
            veredictos = r.get("veredictos")
            if veredictos is None:
                out[f["id"]] = {"error": r.get("error") or "sin respuesta",
                                "lineas": {}}
            else:
                out[f["id"]] = {"error": None, "lineas": {
                    int(v["registro_id"]): v for v in veredictos}}
        return out

    def _con_repartos(respuesta: JSONResponse,
                      bloque: list[dict] | None) -> JSONResponse:
        """El rechazo de siempre, con el aviso de repartos si lo hay."""
        if not bloque:
            return respuesta
        cuerpo = json.loads(respuesta.body)
        cuerpo["repartos"] = bloque
        return JSONResponse(cuerpo, status_code=respuesta.status_code)

    def _decisiones(body: dict) -> list[tuple[int, str]] | JSONResponse:
        """R32: `repartos: [{id, decision}]` validado (422 si no)."""
        crudo = body.get("repartos") or []
        if not isinstance(crudo, list):
            return _rechazo_ambito("repartos no validos")
        out: list[tuple[int, str]] = []
        for d in crudo:
            try:
                rid = int(d["id"])
            except (KeyError, TypeError, ValueError):
                return _rechazo_ambito("repartos no validos: falta el id")
            decision = d.get("decision")
            if decision not in DECISIONES:
                return _rechazo_ambito(
                    f"decision de reparto no valida ({decision!r})")
            out.append((rid, decision))
        return out

    def _procesar_repartos(body: dict,
                           actor: str | None) -> list[dict] | JSONResponse:
        """R33, R35: aplica las decisiones de reparto de la peticion.

        Primero se valida TODO (formato, ambito de los ids y que cada
        reparto sea de un dia de la seleccion); despues, una a una. Un
        reparto que cambio (`RepartoCambiadoError`) es 409 con su motivo.
        El actor llega por parametro (F-017)."""
        decisiones = _decisiones(body)
        if isinstance(decisiones, JSONResponse) or not decisiones:
            return decisiones
        ids = _ids_pedidos(body)
        if body.get("ambito") is not None:
            rechazo = _validar_ambito(body["ambito"], ids)
            if rechazo is not None:
                return rechazo
        vivos = {f["id"] for f in repository.repartos_de_registros(ids)}
        ajenos = [rid for rid, _d in decisiones if rid not in vivos]
        if ajenos:
            return JSONResponse(
                {"ok": False, "error": (
                    f"el reparto {ajenos[0]} no es de un dia de estas lineas "
                    "o ya no esta pendiente: recarga la pagina")},
                status_code=409)
        resultados = []
        for rid, decision in decisiones:
            if decision == DECISION_APLICAR:
                resultados.append(_aplicar_reparto(rid, actor))
            else:
                resultados.append(_mantener_reparto(rid, actor))
        return resultados

    def _aplicar_reparto(reparto_id: int, actor: str | None) -> dict:
        """R33-R34: CAS a `aplicando` (con sus comprobaciones y la reserva
        de ids), sv5 `ejecutar` con lo que esta en Sigrid y cierre:
        `aplicado` (+ recalculo seguido de sus partes), `pendiente` si sv5
        lo rechazo (nada escrito) o `aplicando` si no hubo respuesta."""
        fila = repository.iniciar_aplicacion(reparto_id, actor=actor)
        payload = payload_reajuste(fila, fila["reservas"])
        r: dict | None = None
        if not payload["lineas"]:
            ok, error = True, None          # DA11: solo aprobadas, sin sv5
        elif transfer_client is None:
            ok, error = False, ("registro en Sigrid no configurado "
                                "(TRANSFER_BASE_URL)")
        else:
            try:
                r = dict(transfer_client.reajuste_ejecutar(
                    dict(payload, usuario=actor)))
            except Exception as exc:  # noqa: BLE001
                logger.warning("[reparto] reajuste %s fallo", reparto_id,
                               exc_info=True)
                r = {"ok": False, "sin_respuesta": True, "error": str(exc)}
            ok = True if r.get("ok") else (
                None if r.get("sin_respuesta") else False)
            error = None if ok else _motivo_reajuste(r)
        estado = repository.cerrar_aplicacion(reparto_id, ok=ok, sv5=r,
                                              error=error, actor=actor)
        if estado == "aplicado":
            for doc in fila["document_ids"]:
                _pedir_recalculo_seguido(doc, MOTIVO_REAJUSTE, actor)
        return {"id": reparto_id, "decision": DECISION_APLICAR,
                "estado": estado, "ok": estado == "aplicado",
                "error": error}

    def _motivo_reajuste(r: dict) -> str:
        """El primer motivo de una linea no editable, o el error de sv5."""
        for v in r.get("veredictos") or []:
            if not v.get("editable") and v.get("motivo"):
                return f"{r.get('error') or 'sv5 rechazo el reajuste'}: " \
                       f"{v['motivo']}"
        return r.get("error") or "sv5 rechazo el reajuste"

    def _mantener_reparto(reparto_id: int, actor: str | None) -> dict:
        """R35: `rechazado` (CAS) y recalculo seguido de los partes de sus
        lineas no congeladas; esas lineas no se registran en este clic."""
        fila = repository.rechazar_reparto(reparto_id, actor=actor)
        for doc in fila["documentos_libres"]:
            _pedir_recalculo_seguido(doc, MOTIVO_REAJUSTE, actor)
        return {"id": reparto_id, "decision": "mantener",
                "estado": fila["estado"], "ok": True, "error": None}

    def _aplicados(repartos: list[dict]) -> frozenset[int]:
        return frozenset(r["id"] for r in repartos
                         if r["decision"] == DECISION_APLICAR
                         and r["estado"] == "aplicado")

    def _con_decisiones(respuesta: dict, repartos: list[dict]) -> dict:
        if repartos:
            respuesta["repartos"] = repartos
        return respuesta

    def _sin_lineas_tras_repartos(rechazo: JSONResponse,
                                  repartos: list[dict]) -> JSONResponse:
        """Si se decidio algun reparto y ya no queda nada que registrar, la
        peticion SI hizo algo: 200 con lo decidido y el aviso."""
        if not repartos:
            return rechazo
        cuerpo = json.loads(rechazo.body)
        return JSONResponse({"ok": True, "repartos": repartos, "grupos": [],
                             "excluidas": cuerpo.get("excluidas") or {},
                             "aviso": cuerpo.get("error")})

    # ------------------------------------------------------------------ #
    # F-056: franquicia de extras (aviso del preflight y decision humana).
    # X la lee sv5 del campo extendido; aqui solo se decide y propone.
    # ------------------------------------------------------------------ #
    def _franquicias_sv5(recursos: list[int]
                         ) -> tuple[dict[int, dict] | None, str | None]:
        """R43, R44: la franquicia de los recursos de la seleccion (UNA
        llamada a sv5, en lotes de 500 si hiciera falta). `({}, None)` con
        la franquicia `apagada`; `(None, motivo)` si sv5 no la sabe."""
        out: dict[int, dict] = {}
        for i in range(0, len(recursos), 500):
            try:
                r = transfer_client.franquicia_recursos(
                    recursos[i:i + 500],
                    timeout_s=settings.comprobacion_sigrid_timeout_s)
            except Exception as exc:  # noqa: BLE001
                logger.warning("[franquicia] /recursos fallo", exc_info=True)
                return None, str(exc)
            estado = r.get("estado")
            if estado == "apagada":
                return {}, None
            if estado != "ok":
                return None, (r.get("motivo") or r.get("error")
                              or f"respuesta no esperada ({estado})")
            out.update({int(k): v for k, v in
                        (r.get("recursos") or {}).items()})
        return out, None

    def _dia_ajuste(periodo: fq.Periodo,
                    lineas_p: list[dict]) -> fq.DiaAjuste:
        """R5, R6: el dia de ajuste con el calendario y la jornada del
        trabajador (dni y candef de sus lineas del periodo). F-032 (R23):
        con el calendario resuelto, sea o no fiable."""
        dni = next((x["dni"] for x in lineas_p if x.get("dni")), None)
        candef = next((x["candef"] for x in lineas_p
                       if x.get("candef") is not None), None)

        def _jornada(d: date) -> float:
            return jornada_dia(
                d, candef=candef, minimo=settings.candef_minimo_valido,
                por_defecto=settings.jornada_por_defecto, mapa=mapa_semanal,
                es_laborable=lambda x: calendario_provider.dia(x, dni)
                .laborable,
                excepcion=jornada_provider.excepcion_para(dni, d))
        return fq.DiaAjuste(fq.dia_de_ajuste(periodo, _jornada))

    def _propuesta(rec: int, periodo: fq.Periodo, lineas_p: list[dict],
                   dia: fq.DiaAjuste) -> dict | None:
        """R7: dia, obra y partida del ajuste (None si no hay). La obra
        sale SOLO de las lineas del recurso del ajuste (DA32); el dia, de
        las de la persona (`_dia_ajuste`, DA6)."""
        if dia.fecha is None:
            return None
        dia_int = fq.fecha_a_int(dia.fecha)
        propias = fq.lineas_del_recurso(lineas_p, rec)
        obra = fq.elegir_obra(
            [x for x in propias if x["fecha_int"] == dia_int], propias)
        if obra is None:
            return None
        return dict(obra, recurso_ide=rec, periodo=periodo.clave,
                    fecha_int=dia_int)

    class _LineasPeriodo:
        """Las lineas del trabajador por (recurso, periodo), leidas una
        sola vez por peticion."""

        def __init__(self) -> None:
            self._cache: dict[tuple[int, str], list[dict]] = {}

        def __call__(self, rec: int, periodo: fq.Periodo) -> list[dict]:
            clave = (rec, periodo.clave)
            if clave not in self._cache:
                self._cache[clave] = repository.lineas_trabajador_periodo(
                    rec, periodo.inicio_int, periodo.fin_int)
            return self._cache[clave]

    def _veredicto_franquicia(c: dict, evaluados: list[dict],
                              lineas_de: _LineasPeriodo,
                              actor: str | None) -> dict:
        """R9-R12, R14: la propuesta y lo que dice sv5 `comprobar` de UN
        candidato. Solo lectura; un fallo de sv5 se queda en su motivo."""
        rec, periodo, fila = c["recurso_ide"], c["periodo"], c.get("fila")
        pendientes = fq.extras_pendientes(evaluados, rec, periodo)
        v: dict[str, Any] = {"pendientes": pendientes, "sv5": None,
                             "motivo": None, "propuesta": None}
        if c["tipo"] in (fq.TIPO_RECHAZADO, fq.INVALIDA) or c.get("motivo"):
            return v
        lineas_p = lineas_de(rec, periodo)
        if fq.varios_recursos(lineas_p):
            return dict(v, motivo=fq.MOTIVO_VARIOS_RECURSOS)
        if fila is not None:
            # F-072 (enmienda b): la marca de entrada de la linea base.
            datos = fq.con_metodo_base(fila, lineas_p)
        else:
            datos = _propuesta(rec, periodo, lineas_p,
                               fq.DiaAjuste(c.get("dia")))
            if datos is None:
                return dict(v, motivo=fq.MOTIVO_SIN_OBRA)
        v["propuesta"] = datos
        try:
            v["sv5"] = dict(transfer_client.franquicia_comprobar(
                fq.payload_franquicia(datos, extras_pendientes=pendientes,
                                      usuario=actor),
                timeout_s=settings.comprobacion_sigrid_timeout_s))
        except Exception as exc:  # noqa: BLE001
            logger.warning("[franquicia] comprobar %s fallo", c["clave"],
                           exc_info=True)
            v["sv5"] = {"ok": False, "error": str(exc)}
        return v

    def _bloque_franquicias(grupos: list, evaluados: list[dict],
                            actor: str | None) -> dict | None:
        """R9-R14, R43, R44: el bloque `franquicias` del preflight (None si
        no hay nada que decir). Consultivo: no escribe, y un fallo propio
        sale como aviso sin tumbar el preflight."""
        try:
            lineas = [x for g in grupos for x in g.lineas]
            recursos = sorted({int(x.get("recurso_ide") or 0)
                               for x in lineas} - {0})
            if not recursos:
                return None
            franquicias, aviso = _franquicias_sv5(recursos)
            claves = set()
            for x in lineas:
                d = fq.fecha_de_int(x.get("fecha_int"))
                if d is not None and int(x.get("recurso_ide") or 0) > 0:
                    claves.add((int(x["recurso_ide"]), fq.periodo_de(d).clave))
            filas = repository.ajustes_de(claves)
            lineas_de = _LineasPeriodo()

            def _dia_de(clave: tuple[int, str]) -> fq.DiaAjuste:
                periodo = fq.periodo_de_clave(clave[1])
                return _dia_ajuste(periodo, lineas_de(clave[0], periodo))
            cands = fq.candidatos(lineas, filas, franquicias, _dia_de)
            veredictos = {c["clave"]: _veredicto_franquicia(
                c, evaluados, lineas_de, actor) for c in cands}
            bloque = fq.bloque_franquicias(cands, veredictos, aviso)
        except Exception as exc:  # noqa: BLE001
            logger.warning("[franquicia] el aviso del preflight fallo",
                           exc_info=True)
            bloque = fq.bloque_franquicias([], {}, str(exc))
        return bloque if (bloque["items"] or bloque["aviso"]) else None

    def _planes_franquicia(body: dict) -> list[tuple] | JSONResponse:
        """R15, R12, R6: valida `franquicias` (formato, ambito y que cada
        clave sea de la seleccion: 422) y calcula la propuesta de cada
        decision ANTES de tocar nada. `ajustar`/`recalcular` con extras de
        varios recursos, o `ajustar` sin dia ni obra, es 409. Sin sv5."""
        crudo = body.get("franquicias")
        if crudo is None or crudo == []:
            return []
        ids = _ids_pedidos(body)
        if body.get("ambito") is not None:
            rechazo = _validar_ambito(body["ambito"], ids)
            if rechazo is not None:
                return rechazo
        validas = set()
        for rec, fecha_int in repository.recurso_fechas_de(ids):
            d = fq.fecha_de_int(fecha_int)
            if d is not None and rec:
                validas.add(fq.clave_de(int(rec), fq.periodo_de(d).clave))
        try:
            decisiones = fq.validar_decisiones(crudo, validas)
        except fq.DecisionInvalida as exc:
            return _rechazo_ambito(str(exc))
        lineas_de = _LineasPeriodo()
        filas = repository.ajustes_de([(r, p) for r, p, _d in decisiones])
        return [(rec, per, decision,
                 _plan_franquicia(rec, per, decision, lineas_de, filas))
                for rec, per, decision in decisiones]

    def _plan_franquicia(rec: int, per: str, decision: str,
                         lineas_de: _LineasPeriodo,
                         filas: dict) -> dict | None:
        """R6-R8, R12: la propuesta (dia, obra, partida) de UNA decision,
        antes de guardar nada; la usan el modal (R15) y la vista (R45).
        `ajustar`/`recalcular` con extras de varios recursos, o `ajustar`
        sin dia ni obra y sin fila que ya los tenga, es 409."""
        if decision == fq.MANTENER:
            return None
        periodo = fq.periodo_de_clave(per)
        lineas_p = lineas_de(rec, periodo)
        if decision != fq.NO_AJUSTAR and fq.varios_recursos(lineas_p):
            raise fq.AjusteCambiadoError(fq.MOTIVO_VARIOS_RECURSOS)
        dia = _dia_ajuste(periodo, lineas_p)
        datos = _propuesta(rec, periodo, lineas_p, dia)
        fila = filas.get((rec, per)) or {}
        if (decision == fq.AJUSTAR and datos is None
                and not fila.get("fecha_int")):
            raise fq.AjusteCambiadoError(
                f"no se puede ajustar la franquicia de {per}: "
                f"{dia.motivo or fq.MOTIVO_SIN_OBRA}")
        return datos

    def _guardar_franquicias(planes: list[tuple],
                             actor: str | None) -> list[dict]:
        """R15, R16: guarda cada decision (CAS en el repositorio; 409 si
        el estado cambio). `mantener` sin fila no lista nada."""
        out = []
        for rec, per, decision, datos in planes:
            fila = repository.decidir_ajuste(rec, per, decision, datos,
                                             actor=actor)
            if fila is not None:
                out.append({"id": fila["id"], "estado": fila["estado"],
                            "recurso_ide": rec, "periodo": per})
        return out

    def _con_franquicias(respuesta, franquicias: list[dict]):
        """La respuesta (dict o JSONResponse) con lo decidido (R16)."""
        if not franquicias:
            return respuesta
        if isinstance(respuesta, dict):
            return dict(respuesta, franquicias=franquicias)
        cuerpo = json.loads(respuesta.body)
        cuerpo["franquicias"] = franquicias
        return JSONResponse(cuerpo, status_code=respuesta.status_code)

    def _sin_lineas_tras_decisiones(rechazo: JSONResponse,
                                    repartos: list[dict],
                                    franquicias: list[dict]) -> JSONResponse:
        """F-046 y F-056: si se decidio algo y ya no queda nada que
        registrar, la peticion SI hizo algo: 200 con lo decidido."""
        if not franquicias:
            return _sin_lineas_tras_repartos(rechazo, repartos)
        cuerpo = json.loads(rechazo.body)
        respuesta = {"ok": True, "grupos": [], "franquicias": franquicias,
                     "excluidas": cuerpo.get("excluidas") or {},
                     "aviso": cuerpo.get("error")}
        if repartos:
            respuesta["repartos"] = repartos
        return JSONResponse(respuesta)

    def _vista_franquicia(registros, period_key: str | None,
                          mode: str) -> dict | None:
        """R20, R43, R44: el ajuste de franquicia del periodo en la vista de
        trabajador, con la X actual de sv5 (UNA llamada). Solo en modo
        nomina; un fallo propio sale como aviso, sin tumbar la pagina."""
        periodo = fq.periodo_de_clave(period_key)
        recursos = sorted({int(r.recurso_ide) for r in registros
                           if r.recurso_ide})
        if mode != MODE_NOMINA or periodo is None or not recursos:
            return None
        try:
            franquicias, aviso = ((None, None) if transfer_client is None
                                  else _franquicias_sv5(recursos))
            filas = repository.ajustes_de(
                [(r, periodo.clave) for r in recursos])
            return fq.vista_franquicia(periodo, recursos, filas,
                                       franquicias, aviso)
        except Exception as exc:  # noqa: BLE001
            logger.warning("[franquicia] el ajuste de la vista fallo",
                           exc_info=True)
            return fq.vista_franquicia(periodo, [], {}, None, str(exc))

    @app.post("/api/franquicia/decidir", include_in_schema=False)
    async def franquicia_decidir(request: Request) -> JSONResponse:
        """R45, R21 (DA28): «Ajustar» o «Recalcular» desde la vista de
        trabajador. Mismas comprobaciones que la decision del modal: formato
        y decision (solo `ajustar`/`recalcular`), lineas activas de ese
        recurso en el periodo (422 si no), propuesta (`_plan_franquicia`,
        409 si no cabe) y el CAS de `decidir_ajuste` (409 si cambio). Sin
        sv5: la vista aplica despues con el `id` devuelto (R46)."""
        if transfer_client is None:
            return JSONResponse(
                {"ok": False, "error": "registro en Sigrid no configurado "
                                       "(TRANSFER_BASE_URL)"},
                status_code=503)
        actor = _actor(request)
        try:
            crudo = await request.json()
        except ValueError:
            crudo = None
        try:
            rec, per, decision = fq.decision_vista(crudo)
        except fq.DecisionInvalida as exc:
            return _rechazo_ambito(str(exc))
        lineas_de = _LineasPeriodo()
        if not any(int(x.get("recurso_ide") or 0) == rec
                   for x in lineas_de(rec, fq.periodo_de_clave(per))):
            return _rechazo_ambito(
                f"el recurso {rec} no tiene lineas en el periodo {per}: "
                "recarga la pagina")
        datos = _plan_franquicia(rec, per, decision, lineas_de,
                                 repository.ajustes_de([(rec, per)]))
        ajuste = repository.decidir_ajuste(rec, per, decision, datos,
                                           actor=actor)
        return JSONResponse({"ok": True, "ajuste": ajuste})

    @app.post("/api/franquicia/{ajuste_id}/aplicar", include_in_schema=False)
    def franquicia_aplicar(ajuste_id: int, request: Request) -> JSONResponse:
        """R17-R19, R21: sv5 `ejecutar` del ajuste y cierre de la fila:
        `aplicado` con E, A, la X que uso sv5, la linea y el parte, o
        `error` con el motivo. Solo desde `decidido` o `error` (409 si no);
        con lineas del trabajador aun en cola, 409 sin llamar a sv5 (R18).
        Seguro de repetir: sv5 es idempotente por la synckey (R19)."""
        if transfer_client is None:
            return JSONResponse(
                {"ok": False, "error": "registro en Sigrid no configurado "
                                       "(TRANSFER_BASE_URL)"},
                status_code=503)
        actor = _actor(request)
        fila = repository.ajuste(ajuste_id)
        if fila is None:
            return JSONResponse(
                {"ok": False, "error": "ajuste de franquicia no encontrado"},
                status_code=404)
        if fila["estado"] not in (fq.DECIDIDO, fq.ERROR):
            raise fq.AjusteCambiadoError(
                f"el ajuste de franquicia {ajuste_id} esta {fila['estado']}: "
                "solo se aplica uno decidido o con error; recarga la pagina")
        periodo = fq.periodo_de_clave(fila["periodo"])
        if repository.encolados_de(fila["recurso_ide"], periodo.inicio_int,
                                   periodo.fin_int):
            raise fq.AjusteCambiadoError(
                "quedan lineas del trabajador en cola hacia Sigrid: espera a "
                "que termine el registro y vuelve a aplicar")
        datos = fila
        if settings.obras_agrupadas.tipo_de(fila.get("obra_codigo")):
            # F-072 (enmienda b): en una obra agrupada sv5 exige la marca de
            # entrada de la linea base; la fila no la guarda (DA5).
            datos = fq.con_metodo_base(
                fila, repository.lineas_trabajador_periodo(
                    fila["recurso_ide"], periodo.inicio_int, periodo.fin_int))
        try:
            r = dict(transfer_client.franquicia_ejecutar(
                fq.payload_franquicia(datos, usuario=actor)))
        except Exception as exc:  # noqa: BLE001
            logger.warning("[franquicia] aplicar %s fallo", ajuste_id,
                           exc_info=True)
            r = {"ok": False, "sin_respuesta": True, "error": str(exc)}
        ok = bool(r.get("ok"))
        error = None if ok else (r.get("motivo") or r.get("error")
                                 or "sv5 rechazo el ajuste")
        ajuste = repository.cerrar_ajuste(
            ajuste_id, ok=ok, sv5=None if r.get("sin_respuesta") else r,
            error=error, actor=actor)
        return JSONResponse({
            "ok": ok and ajuste["estado"] == fq.APLICADO, "error": error,
            "accion": r.get("accion"), "ajuste": ajuste})

    @app.post("/api/aprobar/preflight", include_in_schema=False)
    async def aprobar_preflight(request: Request) -> JSONResponse:
        if transfer_client is None:
            return JSONResponse(
                {"ok": False, "error": "registro en Sigrid no configurado "
                                       "(TRANSFER_BASE_URL)"},
                status_code=503)
        actor = _actor(request)
        body = await request.json()
        # F-046 (R30): el preflight evalua las lineas de un dia con reparto
        # pendiente COMO SI se aplicara (es consultivo) y trae el aviso.
        filas = repository.repartos_de_registros(_ids_pedidos(body))
        preparado = _preparar_registro(body, frozenset(
            f["id"] for f in filas if f["estado"] == ESTADO_PENDIENTE))
        bloque = (bloque_repartos(filas, _veredictos_reparto(filas))
                  if filas else None)
        if isinstance(preparado, JSONResponse):
            return _con_repartos(preparado, bloque)
        evaluados = [
            _evaluar_grupo(g, preparado.claves[g.clave], actor)
            for g in preparado.grupos]
        datos = preparado.datos
        respuesta = dict(
            agregar_preflight(evaluados), grupos=evaluados,
            excluidas=datos["excluidas"],
            excluidas_detalle=datos["excluidas_detalle"],
            umbral_plegado=UMBRAL_PLEGADO)
        if bloque:
            respuesta["repartos"] = bloque
        # F-056 (R9-R14, R43, R44): el aviso de franquicia, consultivo.
        franquicias = _bloque_franquicias(preparado.grupos, evaluados, actor)
        if franquicias is not None:
            respuesta["franquicias"] = franquicias
        return JSONResponse(respuesta)

    def _evaluar_grupo(grupo: GrupoObra, claves: list[str],
                       actor: str | None) -> dict:
        """F-022 (R17, R18, R23-R25): el preflight de UNA obra.

        Un fallo de sv5 en esta obra no tumba las demas: el grupo sale con
        `ok` falso y su motivo. Avisos de calendario y de Sesame son los de
        SUS lineas (R31).
        """
        try:
            pf = dict(transfer_client.preflight(
                _payload_grupo(grupo, claves, actor)))
        except Exception as exc:
            logger.warning("[transfer] preflight de la obra %s fallo",
                           grupo.clave, exc_info=True)
            pf = {"ok": False, "error": f"no se pudo evaluar la obra: {exc}"}
        evaluado = dict(pf, clave=grupo.clave, obra=grupo.obra,
                        registro_ids=grupo.registro_ids,
                        avisos_calendario=_avisos_calendario(grupo.lineas),
                        avisos_incidencia=grupo.avisos_incidencia,  # F-025
                        avisos_racha=grupo.avisos_racha)  # F-060 (R10)
        # F-032 (R22): sin calendario de Sesame para alguna linea, un
        # aviso; el registro sigue (DA17 = B).
        if not _calendario_fiable(grupo.lineas):
            evaluado["aviso_sesame"] = AVISO_SESAME
        evaluado["listado"] = listado_grupo(grupo, pf)
        evaluado["totales"] = totales(evaluado["listado"])
        return evaluado

    def _trazar(resultado: dict, ids: list[int], *,
                actor: str | None) -> None:
        """Traza el veredicto en `parte_registros`, sin tumbar la respuesta.

        Que falle la traza no invalida lo que sv5 ya escribio en Sigrid;
        y si el registro fue por cola, el mensaje de `q-transfer-result`
        vuelve a intentarlo.
        """
        try:
            aplicar_resultado(repository, resultado, registro_ids=ids,
                              usuario=actor,
                              incidencias=tabla_incidencias)  # F-019
        except Exception:
            logger.warning("[transfer] no se pudo guardar la traza del "
                           "registro", exc_info=True)

    @app.post("/api/aprobar/ejecutar", include_in_schema=False)
    async def aprobar_ejecutar(request: Request) -> JSONResponse:
        if transfer_client is None:
            return JSONResponse(
                {"ok": False, "error": "registro en Sigrid no configurado "
                                       "(TRANSFER_BASE_URL)"},
                status_code=503)
        body = await request.json()
        actor = _actor(request)
        # F-056 (R15): las decisiones de franquicia se validan ANTES de
        # nada (422/409 sin tocar Sigrid ni `partes`).
        planes = _planes_franquicia(body)
        if isinstance(planes, JSONResponse):
            return planes
        # F-046 (R32, R33, R35): las decisiones de reparto ANTES de las
        # lineas: «Aplicar» edita Sigrid y deja viajar las del dia.
        repartos = _procesar_repartos(body, actor)
        if isinstance(repartos, JSONResponse):
            return repartos
        # F-056 (R15, R16): la decision de franquicia, antes de las lineas.
        franquicias = _guardar_franquicias(planes, actor)
        preparado = _preparar_registro(body, _aplicados(repartos))
        if isinstance(preparado, JSONResponse):
            return _sin_lineas_tras_decisiones(preparado, repartos,
                                               franquicias)
        # F-022 (R18, R22): por obra y una tras otra; una obra que falla no
        # para a las demas (DA16). F-032 (R21): ningun calendario bloquea
        # el registro; el override de F-003 se retiro y se ignora.
        ejecutados = []
        for grupo in preparado.grupos:
            resultado = _ejecutar_grupo(
                grupo, preparado.claves[grupo.clave], actor,
                anadir=preparado.anadir.get(grupo.clave, ()))   # F-088
            _trazar(resultado, grupo.registro_ids, actor=actor)
            ejecutados.append(dict(resultado, clave=grupo.clave,
                                   obra=grupo.obra,
                                   registro_ids=grupo.registro_ids))
        return JSONResponse(_con_franquicias(_con_decisiones(
            dict(agregar_ejecucion(ejecutados), grupos=ejecutados,
                 excluidas=preparado.datos["excluidas"]), repartos),
            franquicias))

    def _ejecutar_grupo(grupo: GrupoObra, claves: list[str],
                        actor: str | None, anadir=()) -> dict:
        """El registro sincrono de UNA obra. Una excepcion se queda en su
        obra (`ok` falso, sus lineas a `error`): las demas siguen."""
        try:
            return dict(transfer_client.ejecutar(
                _payload_grupo(grupo, claves, actor, anadir)))
        except Exception as exc:
            logger.warning("[transfer] registro de la obra %s fallo",
                           grupo.clave, exc_info=True)
            return {"ok": False,
                    "error": f"no se pudo registrar la obra: {exc}"}

    @app.post("/api/aprobar/encolar", include_in_schema=False)
    async def aprobar_encolar(request: Request) -> JSONResponse:
        """R1: aprobacion ASINCRONA por `q-transfer`.

        Con colas configuradas responde en cuanto la peticion esta
        encolada, sin esperar a que Sigrid termine: un lote de obra x mes
        tardaba minutos y rozaba los cortes del balanceador.

        Sin colas (R3) degrada al registro HTTP sincrono de siempre, que
        es lo que permite trabajar en local sin Azurite y desplegar el
        codigo antes que la infraestructura.
        """
        body = await request.json()
        # R5/R10: pisar pone a 0 lineas de Sigrid (F-053: alli no se
        # borra). Es una decision humana del modal y no puede viajar por
        # una cola con reentregas.
        if body.get("pisar_claves"):
            return JSONResponse(
                {"ok": False, "error": "pisar conflictos no viaja por la "
                                       "cola: usa /api/aprobar/ejecutar"},
                status_code=422)
        # F-088 (R17): anadir tampoco: escribe una segunda linea junto a la
        # que choca y es una decision humana del modal.
        if body.get("anadir_claves"):
            return JSONResponse(
                {"ok": False, "error": "añadir no viaja por la cola: usa "
                                       "/api/aprobar/ejecutar"},
                status_code=422)
        if publisher is None and transfer_client is None:
            return JSONResponse(
                {"ok": False, "error": "registro en Sigrid no configurado "
                                       "(TRANSFER_BASE_URL)"},
                status_code=503)
        actor = _actor(request)
        # F-056 (R15): las decisiones de franquicia se validan primero.
        planes = _planes_franquicia(body)
        if isinstance(planes, JSONResponse):
            return planes
        # F-046: decisiones de reparto ANTES de publicar (HTTP sincrono a
        # sv5: destructivo, nunca por cola).
        repartos = _procesar_repartos(body, actor)
        if isinstance(repartos, JSONResponse):
            return repartos
        # F-056 (R15, R16): la decision de franquicia, antes de las lineas.
        franquicias = _guardar_franquicias(planes, actor)
        preparado = _preparar_registro(body, _aplicados(repartos))
        if isinstance(preparado, JSONResponse):
            return _sin_lineas_tras_decisiones(preparado, repartos,
                                               franquicias)
        excluidas = preparado.datos["excluidas"]
        # F-022 (R20, R21): una peticion por obra. Una obra que no se pudo
        # publicar no para a las demas. F-032 (R21): sin bloqueo de Sesame.
        grupos = []
        for grupo in preparado.grupos:
            if publisher is None:
                resultado = _ejecutar_grupo(grupo, [], actor)     # F-002 R3
                _trazar(resultado, grupo.registro_ids, actor=actor)
                grupos.append(dict(resultado, clave=grupo.clave,
                                   obra=grupo.obra,
                                   registro_ids=grupo.registro_ids))
            else:
                grupos.append(_publicar_grupo(grupo, actor))
        if publisher is None:
            return JSONResponse(_con_franquicias(_con_decisiones(
                dict(agregar_ejecucion(grupos), modo="sincrono",
                     excluidas=excluidas, grupos=grupos), repartos),
                franquicias))
        encolados = [g for g in grupos if g["estado"] == "encolado"]
        if not encolados:
            return JSONResponse(
                {"ok": False,
                 "error": "no se pudo encolar ninguna obra: "
                          + "; ".join(f"{g['obra'].get('codigo') or g['clave']}"
                                      f": {g['error']}" for g in grupos),
                 "excluidas": excluidas, "grupos": grupos,
                 **({"franquicias": franquicias} if franquicias else {})},
                status_code=502)
        ids = [i for g in encolados for i in g["registro_ids"]]
        # F-024 (R27): los ids encolados, para que el modal sondee su
        # estado (R29) en vez de recargar antes de que llegue el resultado.
        return JSONResponse(_con_franquicias(_con_decisiones({
            "ok": True, "modo": "asincrono",
            "peticion_id": encolados[0]["peticion_id"],
            "peticiones": [g["peticion_id"] for g in encolados],
            "encoladas": len(ids), "registro_ids": ids,
            "excluidas": excluidas, "grupos": grupos}, repartos),
            franquicias))

    def _publicar_grupo(grupo: GrupoObra, actor: str | None) -> dict:
        """F-022 (R20, R21): encola UNA obra y marca sus lineas.

        Primero se publica y luego se marca: al reves, un fallo al publicar
        dejaria lineas en 'encolado' sin nada que las recoja.
        """
        base = {"clave": grupo.clave, "obra": grupo.obra,
                "registro_ids": grupo.registro_ids}
        try:
            peticion_id = publisher.publicar(
                _payload_grupo(grupo, [], actor), usuario=actor)
        except Exception as exc:
            logger.warning("[transfer-cola] no se pudo encolar la obra %s; "
                           "sus lineas no cambian", grupo.clave,
                           exc_info=True)
            return dict(base, ok=False, estado="error_cola", peticion_id=None,
                        error=f"no se pudo encolar: {exc}")
        try:
            repository.marcar_registros_encolado(grupo.registro_ids,
                                                 usuario=actor)  # F-002 R2
        except Exception:
            logger.warning("[transfer-cola] peticion %s encolada pero no se "
                           "pudo marcar 'encolado'; el resultado las marcara",
                           peticion_id, exc_info=True)
        return dict(base, ok=True, estado="encolado", peticion_id=peticion_id,
                    error=None)

    @app.post("/api/dedicacion/retirar", include_in_schema=False)
    async def dedicacion_retirar(request: Request) -> JSONResponse:
        """F-019 (R21-R24): «Retirar de dedicacion» de las lineas elegidas.

        El ambito se valida como en la aprobacion (F-022): un id que no es
        de la vista rechaza la peticion entera sin tocar nada. Las que no
        estan en `dedicacion` se cuentan en `no_aplica`. Firma `_actor`."""
        body = await request.json()
        try:
            ids = list(dict.fromkeys(
                int(i) for i in (body.get("registro_ids") or []) if i))
        except (TypeError, ValueError):
            return _rechazo_ambito("registro_ids no validos")
        rechazo = _validar_ambito(body.get("ambito"), ids)
        if rechazo is not None:
            return rechazo
        resultado = repository.retirar_de_dedicacion(ids, _actor(request))
        return JSONResponse(dict(resultado, ok=True))

    @app.post("/api/sigrid/comprobar", include_in_schema=False)
    def sigrid_comprobar(p: ComprobarSigridPayload) -> JSONResponse:
        """F-024 (R17-R21): siguen en Sigrid estas lineas `registrado`?

        Lo llama el navegador al cargar la vista de obra o de persona (sin
        `forzar`) y el boton «Comprobar en Sigrid» (con `forzar`). El GET
        de las vistas NO llama a sv5 (R18). `def`: corre en un hilo del
        pool y no bloquea el bucle mientras sv5 lee Sigrid.
        """
        if comprobacion_sigrid is None:
            return JSONResponse(
                {"ok": False, "error": "registro en Sigrid no configurado "
                                       "(TRANSFER_BASE_URL)"},
                status_code=503)
        origen = p.origen if p.origen in ORIGENES_COMPROBACION else "boton"
        res = comprobacion_sigrid.comprobar_ids(
            p.registro_ids, origen=origen, forzar=p.forzar)
        return JSONResponse(res, status_code=200 if res["ok"] else 502)

    @app.post("/api/sincronizar", include_in_schema=False)
    def sincronizar(p: SincronizarPayload) -> JSONResponse:
        """F-052 (R7, R13, R15, R29, R30): compara las lineas del ambito con
        Sigrid. Lo llama SOLO el boton «Sincronizar con Sigrid» (R27).
        `def`: corre en un hilo del pool mientras sv5 lee Sigrid. 422 si el
        ambito no lee Sigrid, 409 si ya se sincroniza o no cuadra, 502 si
        sv5 falla (sin items), 503 sin sv5."""
        if sincronizador is None:
            return JSONResponse(
                {"ok": False, "error": "registro en Sigrid no configurado "
                                       "(TRANSFER_BASE_URL)"},
                status_code=503)
        res = sincronizador.sincronizar(p.ambito)
        return JSONResponse(res.cuerpo, status_code=res.status)

    @app.post("/api/sincronizar/aplicar", include_in_schema=False)
    def sincronizar_aplicar(request: Request,
                            p: AplicarSincronizarPayload) -> JSONResponse:
        """F-052 (R16-R25): aplica una accion a items de una sincronizacion.

        Antes de releer nada: la peticion (accion, tope) y, salvo
        `restaurar`, el ambito como F-022 (`_validar_ambito`: un id ajeno
        rechaza todo, 422). `restaurar` va sobre lineas de la papelera, que
        la vista no tiene: su ambito lo prueba la relectura, donde el id
        tiene que salir como item. Luego `SincronizadorAmbito.aplicar`
        relee y aplica solo lo que no cambio. El actor es `_actor` (F-017)
        y el recalculo, el compartido de F-049 con motivo `sincronizar`.
        No escribe en Sigrid (R26)."""
        if sincronizador is None:
            return JSONResponse(
                {"ok": False, "error": "registro en Sigrid no configurado "
                                       "(TRANSFER_BASE_URL)"},
                status_code=503)
        items = [i.model_dump() for i in p.items]
        motivo = sincronizador.validar_peticion(p.accion, items)
        if motivo is not None:
            return _rechazo_ambito(motivo)
        if p.accion != "restaurar":
            rechazo = _validar_ambito(p.ambito,
                                      [i["registro_id"] for i in items])
            if rechazo is not None:
                return rechazo
        res = sincronizador.aplicar(
            p.accion, p.ambito, items, actor=_actor(request),
            recalcular=lambda ids, actor: _pedir_recalculo_compartido(
                ids, MOTIVO_SINCRONIZAR, actor))
        return JSONResponse(res.cuerpo, status_code=res.status)

    @app.post("/api/aprobar/estado", include_in_schema=False)
    def aprobar_estado(p: EstadoAprobacionPayload) -> JSONResponse:
        """F-024 (R28): en que `sigrid_estado` estan esas lineas. Solo
        lectura; lo sondea el modal tras encolar (R29) y la vista con
        lineas `encolado` (R30)."""
        return JSONResponse({"ok": True,
                             **repository.recuento_estados(p.registro_ids)})

    # ------------------------------------------------------------------ #
    # COLAS 'poison': visibilidad y reencolado manual desde el portal.
    # Sin esto, un mensaje que agota sus reintentos solo se ve entrando en
    # Azure, y sus lineas se quedan en 'encolado' sin que nadie sepa por que.
    # ------------------------------------------------------------------ #

    #: Allowlist CERRADA. El nombre de cola no puede venir del cliente:
    #: solo se admite elegir cual de estas dos, y el sufijo lo pone el
    #: servidor.
    COLAS_REENCOLABLES = (settings.cola_transfer, settings.cola_transfer_result)

    @app.get("/api/admin/poison", include_in_schema=False)
    async def poison_estado() -> JSONResponse:
        if cola_cliente is None:
            return JSONResponse({"habilitado": False})       # R26
        colas = []
        for principal in COLAS_REENCOLABLES:
            poison = f"{principal}-poison"
            try:
                cuantos = cola_cliente.contar_aproximado(poison)
            except Exception:
                # El aviso es accesorio: que Storage no conteste no puede
                # tumbar la pagina que lo muestra.
                logger.warning("[poison] no se pudo contar %s", poison,
                               exc_info=True)
                cuantos = None
            colas.append({"cola": poison, "principal": principal,
                          "mensajes_aprox": cuantos})
        return JSONResponse({"habilitado": True, "colas": colas})

    @app.post("/api/admin/poison/reencolar", include_in_schema=False)
    async def poison_reencolar(request: Request) -> JSONResponse:
        """R24: devuelve a la cola principal hasta 32 mensajes muertos.

        Repetirlo es seguro: sv5 detecta por synckey lo ya escrito (R8) y
        el marcado de sv4 es idempotente (R13).
        """
        if cola_cliente is None:
            return JSONResponse(
                {"ok": False, "error": "colas no configuradas"},
                status_code=409)                              # R26
        body = await request.json()
        cola = (body.get("cola") or "").strip()
        if cola not in COLAS_REENCOLABLES:
            return JSONResponse(
                {"ok": False, "error": f"cola no admitida: {cola!r}"},
                status_code=422)
        poison = f"{cola}-poison"
        movidos = cola_cliente.mover(poison, cola, maximo=32)
        try:
            restantes = cola_cliente.contar_aproximado(poison)
        except Exception:
            restantes = None
        logger.warning("[poison] reencolados %s mensaje(s) de %s a %s por "
                       "peticion del portal", len(movidos), poison, cola)
        return JSONResponse({"ok": True, "movidos": len(movidos),
                             "restantes_aprox": restantes})

    # ----------------------------------------------------------------- #
    # F-016 · administracion de `empleado_jornada`.
    #
    # Esta pantalla edita el COMPUTO DE NOMINAS: una fila mal guardada
    # cambia que horas cuenta sv3 como extra y acaba en Sigrid. De ahi
    # las tres reglas que se repiten en los cinco endpoints:
    #   1. se valida ANTES de escribir, y un rechazo deja la BBDD intacta;
    #   2. un solape se RECHAZA (409) nombrando la fila en conflicto, y
    #      nunca se ajusta la fila ajena (DA3);
    #   3. no hay DELETE: la papelera es logica (R6).
    # ----------------------------------------------------------------- #

    def _numero_texto(valor: Any) -> str:
        """Un float como lo escribiria un humano: `48`, no `48.0`."""
        return "" if valor is None else f"{float(valor):g}"

    def _fila_para_pantalla(fila: dict) -> dict:
        """La fila del repositorio, en el idioma de la pantalla (R7).

        `hasta` NO viaja a la plantilla: lo que se pinta es el ultimo dia
        incluido. La palabra «exclusivo» no aparece en la interfaz.
        """
        horas = [fila.get(dia) for dia in DIAS_JORNADA]
        vista = dict(fila)
        vista["hasta_inclusivo"] = ultimo_dia_incluido_de_fila(fila.get("hasta"))
        vista["patron"] = ([_numero_texto(h) for h in horas]
                           if all(h is not None for h in horas) else None)
        vista["semanal_texto"] = _numero_texto(fila.get("jornada_semanal"))
        return vista

    @app.get("/admin/jornadas", response_class=HTMLResponse)
    def admin_jornadas(
        request: Request,
        editar: int | None = Query(default=None),
    ) -> HTMLResponse:
        """R2 · el listado entero mas el formulario de alta o edicion.

        `?editar=<id>` devuelve el formulario RELLENO desde el servidor
        (patron PRG): cero JS de precarga. Si el id no existe, se cae al
        modo alta en vez de dar un 404: la pagina sigue siendo util.
        """
        _exigir_admin_jornadas()
        filas = [_fila_para_pantalla(f)
                 for f in repository.list_jornadas_admin()]
        edicion = next((f for f in filas if f["id"] == editar), None)
        patron = (edicion or {}).get("patron")
        context = {
            "request": request,
            "title": settings.app_title,
            "filas": filas,
            "edicion": edicion,
            "dias": [
                {"columna": columna,
                 "etiqueta": ABREVIATURA_DIA[columna],
                 "valor": patron[i] if patron else ""}
                for i, columna in enumerate(DIAS_JORNADA)
            ],
            "hoy": date.today().isoformat(),
            "sigrid_enabled": settings.sigrid_lookup_enabled,
            # R14: los minutos salen de la configuracion, no cableados. Se
            # redondea hacia ARRIBA para no prometer menos espera de la real.
            "cache_minutos": max(
                1, -(-int(settings.jornada_cache_ttl_s) // 60)),
            "aviso": request.query_params.get("aviso"),
        }
        return templates.TemplateResponse(
            request=request, name="admin_jornadas.html", context=context)

    async def _cuerpo(request: Request) -> dict[str, Any]:
        """El JSON del formulario, o un diccionario vacio.

        Un cuerpo ilegible no es un 500: cae en las validaciones de campo
        y sale como 422 con el motivo puesto."""
        try:
            datos = await request.json()
        except Exception:                                       # noqa: BLE001
            return {}
        return datos if isinstance(datos, dict) else {}

    def _rechazo(exc: JornadaInvalida) -> JSONResponse:
        """422: lo que el humano escribio no se puede guardar (DA10)."""
        logger.info("[jornada-admin] rechazada: %s (campo=%s)",
                    exc.motivo, exc.campo)
        return JSONResponse(
            {"ok": False, "error": exc.motivo, "campo": exc.campo},
            status_code=422)

    def _conflicto(fila: dict) -> JSONResponse:
        """409: choca con el estado. El humano decide cual cierra."""
        detalle = describir_conflicto(fila)
        fin = detalle["hasta_inclusivo"] or "sin fin"
        logger.info("[jornada-admin] solape con la fila id=%s", detalle["id"])
        return JSONResponse(
            {"ok": False,
             "error": (f"Ese periodo pisa la vigencia de la fila #"
                       f"{detalle['id']} ({detalle['desde']} … {fin}). "
                       "Cierrala primero o cambia las fechas."),
             "conflicto": detalle},
            status_code=409)

    def _no_encontrada() -> JSONResponse:
        return JSONResponse(
            {"ok": False, "error": "Esa excepcion de jornada ya no existe."},
            status_code=404)

    def _invalidar_jornadas() -> None:
        """Tira la cache del proveedor DE ESTE PROCESO (R14).

        No avisa ni a sv3 ni a otras replicas de sv4: eso exigiria un
        acoplamiento entre servicios que `docs/ARCHITECTURE.md` no
        contempla, para ahorrar como mucho `JORNADA_CACHE_TTL_S` en una
        tabla que se toca dos veces al ano. Por eso la pagina lleva el
        aviso permanente en vez de prometer un efecto inmediato.
        """
        proveedor = getattr(app.state, "jornada_provider", None)
        invalidar = getattr(proveedor, "invalidar", None)
        if callable(invalidar):
            invalidar()

    def _aviso_dni_desconocido(dni_norm: str) -> str | None:
        """R19: si el DNI no consta en Sigrid se AVISA, no se bloquea.

        Con el catalogo apagado no se llama al cliente de Sigrid ni una
        vez: la pantalla no depende de que Sigrid este cableado (R17).
        """
        catalogo = getattr(app.state, "empleado_catalog", None)
        if catalogo is None or not catalogo.enabled:
            return None
        try:
            conocidos = {normalize_dni(e.dni) for e in catalogo.list()}
        except Exception:                                       # noqa: BLE001
            logger.warning("[jornada-admin] no se pudo comprobar el DNI "
                           "contra Sigrid", exc_info=True)
            return None
        if dni_norm in conocidos:
            return None
        return ("Ese DNI no consta en el catalogo de empleados de Sigrid. "
                "La excepcion se ha guardado igualmente: comprueba que es "
                "el trabajador que querias.")

    def _por_id(filas: list[dict], jornada_id: int) -> dict | None:
        return next((f for f in filas if f["id"] == jornada_id), None)

    def _a_persistir(entrada) -> dict:
        """De `EntradaJornada` a lo que entiende el repositorio."""
        return {
            "dni_norm": entrada.dni_norm,
            "jornada_semanal": entrada.jornada_semanal,
            "patron": entrada.patron,
            "desde": entrada.desde,
            "hasta": entrada.hasta,
            "nota": entrada.nota,
        }

    @app.post("/api/admin/jornadas", include_in_schema=False)
    async def jornada_crear(request: Request) -> JSONResponse:
        """R3 · alta de una excepcion de jornada."""
        _exigir_admin_jornadas()
        try:
            entrada = normalizar_entrada(await _cuerpo(request))
            validar_entrada(entrada)
        except JornadaInvalida as exc:
            return _rechazo(exc)
        choque = buscar_solape(entrada, repository.list_jornadas_admin())
        if choque is not None:
            return _conflicto(choque)
        nuevo_id = repository.crear_jornada(
            entrada=_a_persistir(entrada), actor=_actor(request))
        _invalidar_jornadas()
        cuerpo: dict[str, Any] = {"ok": True, "id": nuevo_id}
        aviso = _aviso_dni_desconocido(entrada.dni_norm)
        if aviso:
            cuerpo["aviso"] = aviso
        return JSONResponse(cuerpo)

    @app.patch("/api/admin/jornadas/{jornada_id}", include_in_schema=False)
    async def jornada_editar(jornada_id: int,
                             request: Request) -> JSONResponse:
        """R4 · edicion. El `dni_norm` del cuerpo se IGNORA."""
        _exigir_admin_jornadas()
        filas = repository.list_jornadas_admin()
        actual = _por_id(filas, jornada_id)
        if actual is None:
            return _no_encontrada()
        try:
            entrada = normalizar_entrada(await _cuerpo(request),
                                         dni_fijo=actual["dni_norm"])
            validar_entrada(entrada)
        except JornadaInvalida as exc:
            return _rechazo(exc)
        choque = buscar_solape(entrada, filas, excluir_id=jornada_id)
        if choque is not None:
            return _conflicto(choque)
        if not repository.actualizar_jornada(
            jornada_id=jornada_id, entrada=_a_persistir(entrada),
            actor=_actor(request),
        ):
            return _no_encontrada()
        _invalidar_jornadas()
        return JSONResponse({"ok": True, "id": jornada_id})

    @app.post("/api/admin/jornadas/{jornada_id}/cerrar",
              include_in_schema=False)
    async def jornada_cerrar(jornada_id: int,
                             request: Request) -> JSONResponse:
        """R5 · cierre de vigencia por el ULTIMO DIA INCLUIDO.

        Cerrar solo acorta la vigencia, asi que no puede crear un solape
        nuevo: no hace falta revalidarlo.
        """
        _exigir_admin_jornadas()
        actual = _por_id(repository.list_jornadas_admin(), jornada_id)
        if actual is None:
            return _no_encontrada()
        try:
            hasta = a_hasta_exclusivo((await _cuerpo(request)).get(
                "hasta_inclusivo"))
            validar_vigencia(actual["desde"], hasta)
        except JornadaInvalida as exc:
            return _rechazo(exc)
        if not repository.cerrar_jornada(jornada_id=jornada_id, hasta=hasta,
                                         actor=_actor(request)):
            return _no_encontrada()
        _invalidar_jornadas()
        return JSONResponse({"ok": True, "id": jornada_id})

    @app.post("/api/admin/jornadas/{jornada_id}/desactivar",
              include_in_schema=False)
    def jornada_desactivar(jornada_id: int, request: Request) -> JSONResponse:
        """R6 · a la papelera logica. La fila se queda en la tabla."""
        _exigir_admin_jornadas()
        if not repository.set_jornada_activa(
            jornada_id=jornada_id, activa=False, actor=_actor(request),
        ):
            return _no_encontrada()
        _invalidar_jornadas()
        return JSONResponse({"ok": True, "id": jornada_id})

    @app.post("/api/admin/jornadas/{jornada_id}/reactivar",
              include_in_schema=False)
    def jornada_reactivar(jornada_id: int, request: Request) -> JSONResponse:
        """R6 · sacarla de la papelera, REVALIDANDO el solape.

        Mientras estaba inactiva su vigencia no reservaba nada, asi que
        otra fila pudo ocuparla. Si choca, se rechaza y la fila SE QUEDA
        INACTIVA: no se toca ni ella ni la otra.
        """
        _exigir_admin_jornadas()
        filas = repository.list_jornadas_admin()
        actual = _por_id(filas, jornada_id)
        if actual is None:
            return _no_encontrada()
        choque = buscar_solape(entrada_desde_fila(actual), filas,
                               excluir_id=jornada_id)
        if choque is not None:
            return _conflicto(choque)
        if not repository.set_jornada_activa(
            jornada_id=jornada_id, activa=True, actor=_actor(request),
        ):
            return _no_encontrada()
        _invalidar_jornadas()
        return JSONResponse({"ok": True, "id": jornada_id})

    @app.patch("/api/registros/{registro_id}/hora")
    def set_registro_hora(
        registro_id: int,
        request: Request,
        payload: HoraPayload = Body(...),
    ) -> dict[str, Any]:
        """F-066 y F-085: guarda el codigo de hora y la clase que le da a
        la linea. Un CI* con letra la convierte en incidencia y un codigo
        de horas devuelve una incidencia a horas; `CIZ` y un CI* sin letra,
        400 sin tocar nada (R5, R6). Con cambio de clase, UN recalculo
        compartido de los partes de ese (recurso, dia) (R11)."""
        if not catalog.enabled:
            raise HTTPException(
                status_code=503,
                detail="Sigrid no configurado: no se puede resolver el "
                       "codigo de hora.",
            )
        option = catalog.get_by_ide(payload.hora_ide)
        if option is None:
            raise HTTPException(
                status_code=400,
                detail="El tipo de hora seleccionado no existe en Sigrid.",
            )
        error = error_de_codigo(option.codigo, tabla_incidencias)
        if error is not None:
            raise HTTPException(status_code=400, detail=error)   # R5, R6
        res = repository.set_registro_hora(
            registro_id=registro_id,
            hora_ide=option.ide,
            hora_codigo=option.codigo,
            hora_descripcion=option.descripcion,
            hora_ext=option.ext,
            hora_precio_coste=option.pre,
            hora_precio_nomina=option.prenom,
            incidencias=tabla_incidencias,
        )
        if not res:
            raise HTTPException(status_code=404, detail="Registro no encontrado")
        recalculo = None
        if res.clase_cambiada:
            pares = ([(res.recurso_ide, res.fecha_int)]
                     if res.recurso_ide and res.fecha_int else [])
            docs = repository.documentos_de_los_dias(pares) or [
                res.document_id]
            recalculo, _pedido = _pedir_recalculo_compartido(
                docs, MOTIVO_CODIGO_INCIDENCIA, _actor(request))
            logger.info("[hora] cambio de clase registro_id=%s tipo=%s "
                        "documentos=%s recalculo=%s", registro_id,
                        res.tipo_hora, docs, recalculo)
        elif res.document_id:
            # F-089 (R16): sin cambio de clase, recalculo suelto del parte.
            recalculo = _pedir_recalculo_suelto(
                res.document_id, MOTIVO_CAMBIO_CODIGO_HORA, _actor(request))
        return {
            "ok": True,
            "registro_id": registro_id,
            "hora_ide": option.ide,
            "hora_codigo": option.codigo,
            "hora_descripcion": option.descripcion,
            "hora_ext": option.ext,
            # F-066 (R17): por la regla del codigo, no por `auxhor.ext`.
            # F-085 (R9): una incidencia da su letra.
            "tipo_hora": (res.tipo_hora if res.es_incidencia
                          else tipo_hora_de_codigo(option.codigo)
                          or "normal"),
            "es_incidencia": res.es_incidencia,
            "incidencia_codigo": res.incidencia_codigo,
            "clase_cambiada": res.clase_cambiada,
            "recalculo": recalculo,
        }

    @app.post("/api/registros/corregir-clase", include_in_schema=False)
    def corregir_clase(request: Request,
                       payload: Any = Body(default=None)) -> JSONResponse:
        """F-086 (R5-R9): la pagina lo manda al cargar una vista con lineas
        que se corrigen solas por su codigo (D1-a). Convierte en UNA
        transaccion las que siguen siendo convertibles (el servidor vuelve
        a decidir, no se fia de la marca) y pide UN recalculo compartido de
        sus (recurso, dia). Sin `ambito`: convertir solo arregla. 400 si el
        cuerpo no es una lista de enteros no vacia, 422 por encima de
        `LIMITE_CORREGIR_CLASE`; en ninguno se toca nada."""
        ids = (payload.get("registro_ids")
               if isinstance(payload, dict) else None)
        if (not isinstance(ids, list) or not ids
                or any(type(i) is not int for i in ids)):
            return JSONResponse(
                {"ok": False, "error": "registro_ids tiene que ser una "
                                       "lista de enteros no vacia"},
                status_code=400)
        if len(ids) > LIMITE_CORREGIR_CLASE:
            return JSONResponse(
                {"ok": False, "error": f"Como mucho {LIMITE_CORREGIR_CLASE} "
                                       "lineas por llamada"},
                status_code=422)
        res = repository.corregir_clase(ids, incidencias=tabla_incidencias)
        recalculo = None
        if res.convertidas:
            # Los tocados delante (el mensaje va con el primero, F-049) y
            # luego los demas partes de esos (recurso, dia) (R9).
            docs = list(dict.fromkeys(
                res.documentos + repository.documentos_de_los_dias(res.pares)))
            recalculo, _pedido = _pedir_recalculo_compartido(
                docs, MOTIVO_CODIGO_INCIDENCIA, _actor(request))
            logger.info("[clase] correccion automatica ids=%s documentos=%s "
                        "recalculo=%s", res.convertidas, docs, recalculo)
        return JSONResponse({
            "ok": True, "convertidas": res.convertidas,
            "saltadas": {str(k): v for k, v in res.saltadas.items()},
            "recalculo": recalculo,
        })

    @app.patch("/api/registros/{registro_id}/partida")
    def api_set_registro_partida(
        registro_id: int,
        request: Request,
        payload: PartidaPayload = Body(...),
    ) -> dict[str, Any]:
        """Reimputa manualmente la partida de un registro. El front envia los
        4 campos (ide/cod/res/capitulo) de la partida-hoja elegida en el combo
        cargado con /api/sigrid/partidas (partidas del presupuesto de la obra).
        """
        ok = repository.set_registro_partida(
            registro_id=registro_id,
            partida_ide=payload.partida_ide,
            partida_cod=payload.partida_cod,
            partida_res=payload.partida_res,
            partida_capitulo=payload.partida_capitulo,
        )
        if not ok:
            raise HTTPException(status_code=404, detail="Registro no encontrado")
        return {
            "ok": True,
            "registro_id": registro_id,
            # F-089 (R16): recalculo suelto del parte de la linea.
            "recalculo": _recalculo_suelto_de_linea(
                registro_id, MOTIVO_CAMBIO_PARTIDA, request),
            "partida_ide": payload.partida_ide,
            "partida_cod": payload.partida_cod,
            "partida_res": payload.partida_res,
            "partida_capitulo": payload.partida_capitulo,
        }

    def _recalculo_suelto_de_linea(registro_id: int, motivo: str,
                                   request: Request) -> str | None:
        """F-089 (R16): recalculo suelto del parte de la linea; None si ya
        no se encuentra."""
        documento = repository.get_registro_documento(registro_id)
        if not documento:
            return None
        return _pedir_recalculo_suelto(documento, motivo, _actor(request))

    @app.patch("/api/registros/{registro_id}")
    def update_registro(
        registro_id: int,
        request: Request,
        payload: RegistroEditPayload = Body(...),
    ) -> dict[str, Any]:
        ok = repository.update_registro(
            registro_id=registro_id,
            tipo_hora=payload.tipo_hora,
            horas=payload.horas,
        )
        if not ok:
            raise HTTPException(status_code=404, detail="Registro no encontrado")
        return {"ok": True, "registro_id": registro_id,
                "recalculo": _recalculo_suelto_de_linea(
                    registro_id, MOTIVO_EDICION_LINEA, request)}

    # ---------------- Estado del parte (documento) ------------------- #
    @app.post("/documents/{document_id}/approve", include_in_schema=False)
    def approve_document(
        request: Request,
        document_id: str,
        back: str = Form(default="/partes"),
    ) -> RedirectResponse:
        # `request: Request` va el PRIMERO y los `Form` se quedan como
        # estaban: FastAPI inyecta `Request` por anotacion de tipo y no lo
        # trata como parametro de query, path ni body, asi que el contrato
        # HTTP y el JS no cambian.
        try:
            repository.approve_document(
                document_id=document_id,
                approved_by=_actor(request),
            )
        except CongeladoError as exc:   # F-046 (R36) y F-047 (R16)
            return _redirect(back, exc.motivo)
        return _redirect(back, "Parte aprobado")

    @app.post("/documents/{document_id}/unapprove", include_in_schema=False)
    def unapprove_document(
        document_id: str,
        back: str = Form(default="/partes"),
    ) -> RedirectResponse:
        # F-004 R10: flujo de FORMULARIO, no JSON; el motivo viaja en el
        # mensaje de la redireccion (el manejador global de 409 solo vale
        # para las APIs que consume el JS).
        try:
            repository.unapprove_document(document_id=document_id)
        except CongeladoError as exc:
            return _redirect(back, exc.motivo)
        return _redirect(back, "Parte marcado como pendiente")

    @app.post("/documents/{document_id}/delete", include_in_schema=False)
    def delete_document(
        request: Request,
        document_id: str,
        back: str = Form(default="/partes"),
    ) -> RedirectResponse:
        actor = _actor(request)
        try:
            _ok, anulacion = repository.delete_document_con_anulacion(
                document_id=document_id,
                deleted_by=actor,
            )
        except CongeladoError as exc:   # F-004 R7; F-096 R6 (en curso)
            return _redirect(back, exc.motivo)
        mensaje = "Parte movido a la papelera"
        if anulacion.reparto_ids:
            # F-096 (R10, R11): anulado en la misma transaccion; el
            # recalculo deja que sv3 proponga otro si procede.
            _recalculo_anulacion(anulacion.recalcular(), actor)
            mensaje += "; reajuste de reparto anulado"
        # Si borramos desde el detalle del propio parte, volver al listado.
        target = "/partes" if back.startswith(f"/partes/{document_id}") else back
        return _redirect(target, mensaje)

    # ----------------------------------------------------------- #
    # BORRADO: linea / obra / persona  (soft -> papelera -> hard).
    # ----------------------------------------------------------- #
    def _duplicado_activo(exc: DuplicadoActivoError) -> JSONResponse:
        """F-061 (R7): 409 legible en vez del 500 del indice unico."""
        return JSONResponse(status_code=409,
                            content={"ok": False, "error": exc.motivo})

    @app.post("/api/registro/{registro_id}/delete", include_in_schema=False)
    def api_registro_delete(request: Request,
                            registro_id: int) -> JSONResponse:
        # F-061 (R1): `parte_retirado` y `document_id` le dicen al portal
        # que el parte se quedo sin lineas (el detalle daria 404).
        # F-096 (R6, R10, R11): un reajuste en curso es un 409 (manejador
        # de CongeladoError); si anulo, el recalculo y `recalculo`.
        actor = _actor(request)
        res = repository.borrar_linea(registro_id=registro_id, by=actor)
        plan = res.pop("recalcular", None)
        if res.get("ok"):
            res.setdefault("repartos_anulados", [])
        if res.get("repartos_anulados"):
            estado = _recalculo_anulacion(plan, actor)
            if estado is not None:
                res["recalculo"] = estado
        return JSONResponse(res)

    @app.post("/api/registro/{registro_id}/restore", include_in_schema=False)
    def api_registro_restore(registro_id: int,
                             request: Request) -> JSONResponse:
        try:
            ok = repository.restore_registro(registro_id=registro_id)
        except DuplicadoActivoError as exc:   # F-061 R7
            return _duplicado_activo(exc)
        # F-089 (R17): con seguimiento, el parte de la linea restaurada.
        documento = (repository.get_registro_documento(registro_id)
                     if ok else None)
        recalculo = (_pedir_recalculo_seguido(
            documento, MOTIVO_RESTAURAR_PAPELERA, _actor(request))
            if documento else None)
        return JSONResponse({"ok": ok, "recalculo": recalculo})

    @app.post("/api/registro/{registro_id}/hard-delete", include_in_schema=False)
    def api_registro_hard(registro_id: int,
                          request: Request) -> JSONResponse:
        # F-096 (R2, R3, R11): si la linea seguia activa, anula su reparto.
        actor = _actor(request)
        ok, anulacion = repository.hard_delete_registro_con_anulacion(
            registro_id=registro_id, actor=actor)
        return JSONResponse(_con_anulacion({"ok": ok}, anulacion, actor))

    @app.post("/api/obra/{obra_key}/delete", include_in_schema=False)
    def api_obra_delete(request: Request, obra_key: str) -> JSONResponse:
        actor = _actor(request)
        n, congelados, anulacion = repository.soft_delete_obra_con_anulacion(
            obra_key=obra_key, by=actor
        )
        # F-004 R13: `congelados` lo pinta la UI; sin ese numero el
        # usuario creeria que se borro la obra entera.
        return JSONResponse(_con_anulacion(
            {"ok": n > 0, "partes": n, "congelados": congelados},
            anulacion, actor))

    @app.post("/api/trabajador/{worker_key}/delete", include_in_schema=False)
    def api_trabajador_delete(request: Request,
                              worker_key: str) -> JSONResponse:
        actor = _actor(request)
        n, congelados, anulacion = (
            repository.soft_delete_worker_con_anulacion(
                worker_key=worker_key, by=actor))
        return JSONResponse(_con_anulacion(
            {"ok": n > 0, "lineas": n, "congelados": congelados},
            anulacion, actor))

    @app.post("/api/documento/{document_id}/restore", include_in_schema=False)
    def api_documento_restore(document_id: str,
                              request: Request) -> JSONResponse:
        try:
            ok = repository.restore_document(document_id=document_id)
        except DuplicadoActivoError as exc:   # F-061 R7
            return _duplicado_activo(exc)
        # F-089 (R17): con seguimiento, el parte restaurado.
        recalculo = (_pedir_recalculo_seguido(
            document_id, MOTIVO_RESTAURAR_PAPELERA, _actor(request))
            if ok else None)
        return JSONResponse({"ok": ok, "recalculo": recalculo})

    @app.post("/api/documento/{document_id}/hard-delete", include_in_schema=False)
    def api_documento_hard(document_id: str,
                           request: Request) -> JSONResponse:
        # F-096 (R2, R3, R11): si el parte seguia activo, anula su reparto.
        actor = _actor(request)
        ok, anulacion = repository.hard_delete_document_con_anulacion(
            document_id=document_id, actor=actor)
        return JSONResponse(_con_anulacion({"ok": ok}, anulacion, actor))

    def _sin_repetidos(items) -> list[tuple]:
        """F-091 (R19): `(id, firma)` sin ids repetidos; gana el primero."""
        vistos: dict = {}
        for item in items:
            vistos.setdefault(item.id, (item.id, item.borrado))
        return list(vistos.values())

    @app.post("/api/papelera/vaciar", include_in_schema=False)
    def api_papelera_vaciar(payload: VaciarPapeleraPayload) -> JSONResponse:
        """F-091: borra lo que la pagina pinto, y solo eso (R19, R29).

        Sin cuerpo, FastAPI responde 422; sin elementos, por encima del
        tope o con filtros no validos, 422 sin llamar al repositorio.
        """
        partes = _sin_repetidos(payload.partes)
        lineas = _sin_repetidos(payload.lineas)
        total = len(partes) + len(lineas)
        if total == 0:
            return _rechazo_ambito("No hay nada que vaciar")
        if total > MAX_IDS_VACIAR:
            return _rechazo_ambito(
                f"Demasiados elementos ({total}); el máximo es "
                f"{MAX_IDS_VACIAR}: filtra para vaciar por partes")
        try:
            filtro = leer_filtro(payload.filtros)
        except FiltroNoValido as exc:
            return _rechazo_ambito(exc.motivo)
        res = repository.vaciar_papelera(partes=partes, lineas=lineas,
                                         filtro=filtro)
        return JSONResponse({"ok": True, **res})

    @app.get("/papelera", response_class=HTMLResponse)
    def papelera(
        request: Request, message: str | None = Query(default=None)
    ) -> HTMLResponse:
        # F-091 (R1, R9): los filtros viajan en la URL; uno no valido
        # pinta el error, ninguna fila y ningun boton «Vaciar».
        error_filtro = None
        try:
            filtro = leer_filtro(request.query_params)
        except FiltroNoValido as exc:
            filtro, error_filtro = FiltroPapelera(), exc.motivo
        pap = repository.list_papelera(filtro)
        documentos = [] if error_filtro else pap["documentos"]
        registros = [] if error_filtro else pap["registros"]
        context = {
            "request": request,
            "title": settings.app_title,
            "documentos": documentos,
            "registros": registros,
            "message": message,
            "error_filtro": error_filtro,
            "filtro": filtro_a_dict(filtro),
            "hay_filtro": filtro.activo or error_filtro is not None,
            "solo_lineas": filtro.solo_lineas,
            "opciones": pap["opciones"],
            "filtros_texto": describir_filtro(filtro, pap["opciones"]),
            "total_documentos": pap["total_documentos"],
            "total_registros": pap["total_registros"],
            "visibles": len(documentos) + len(registros),
            "max_ids": MAX_IDS_VACIAR,
        }
        return templates.TemplateResponse(
            request=request, name="papelera.html", context=context
        )

    # ----------------------------------------------------------- #
    # CREAR parte manualmente (un dia o un periodo, con calendario).
    # ----------------------------------------------------------- #
    @app.get("/nuevo", response_class=HTMLResponse)
    def nuevo_parte(request: Request) -> HTMLResponse:
        context = {
            "request": request,
            "title": settings.app_title,
            "sigrid_enabled": getattr(obra_catalog, "enabled", False),
            "hoy": date.today().isoformat(),
        }
        return templates.TemplateResponse(
            request=request, name="nuevo_parte.html", context=context
        )

    # Incidencias estandar del parte (J.310) -> codigo CI* de Sigrid.
    _INCIDENCIAS_CI = {
        "V": "CIV",    # Vacaciones
        "B": "CIE",    # Baja enfermedad comun (Enfermedad/Acc. no laboral)
        "AT": "CIA",   # Accidente / Enf. profesional
        "FJ": "CIP",   # Falta justificada / Permiso
        "F": "CIF",    # Falta injustificada
        "H": "CIH",    # Huelga
        "M": "CIM",    # Maternidad / Paternidad
    }

    @app.post("/api/partes/nuevo", include_in_schema=False)
    async def api_partes_nuevo(request: Request) -> JSONResponse:
        try:
            data = await request.json()
        except Exception:  # noqa: BLE001
            data = None
        if not isinstance(data, dict):
            return JSONResponse(
                {"ok": False, "error": "Body no es JSON válido."}, status_code=400
            )
        dias = data.get("dias") or []
        if not isinstance(dias, list) or not dias:
            return JSONResponse(
                {"ok": False, "error": "Selecciona al menos un día."},
                status_code=400,
            )
        nombre = (data.get("empleado_nombre") or "").strip()
        if not nombre:
            return JSONResponse(
                {"ok": False, "error": "Falta el trabajador."}, status_code=400
            )
        if data.get("obra_ide") is None and not (data.get("obra_codigo") or "").strip():
            return JSONResponse(
                {"ok": False, "error": "Falta la obra."}, status_code=400
            )

        # Incidencia y horas son EXCLUYENTES.
        incidencia = (data.get("incidencia_codigo") or "").strip().upper() or None
        if incidencia and incidencia not in _INCIDENCIAS_CI:
            return JSONResponse(
                {"ok": False,
                 "error": f"Incidencia desconocida: {incidencia}"},
                status_code=400,
            )

        def _f(v: Any) -> float:
            try:
                return float(v)
            except (TypeError, ValueError):
                return 0.0

        _ord = _f(data.get("horas_ordinaria"))
        _ext = _f(data.get("horas_extra"))
        if incidencia and (abs(_ord) > 1e-9 or abs(_ext) > 1e-9):
            return JSONResponse(
                {"ok": False, "error": "Una incidencia no lleva horas: pon "
                                       "las horas a 0 o quita la incidencia."},
                status_code=400,
            )
        if not incidencia and abs(_ord) < 1e-9 and abs(_ext) < 1e-9:
            return JSONResponse(
                {"ok": False,
                 "error": "Pon horas (ordinarias o extra) o elige una "
                          "incidencia."},
                status_code=400,
            )

        # Casar el CODIGO DE HORA por categoria+tipo (igual que sv3 en la
        # ingesta), para que las lineas manuales no salgan "sin asignar".
        hora_normal = None
        hora_extra = None
        hora_incidencia = None
        categoria_txt = (data.get("categoria") or "").strip()
        if categoria_txt and sigrid_client is not None:
            try:
                from application.services.tipo_hora_matcher import (
                    HoraMatch, TipoHoraMatcher,
                )
                tipos_catalogo = sigrid_client.fetch_tipos_hora()
                matcher = TipoHoraMatcher(tipos_catalogo)
                hora_normal = matcher.match(categoria_txt, extra=False)
                hora_extra = matcher.match(categoria_txt, extra=True)
                if incidencia:
                    ci_cod = _INCIDENCIAS_CI[incidencia]
                    th = next(
                        (x for x in tipos_catalogo
                         if (x.codigo or "").strip().upper() == ci_cod),
                        None,
                    )
                    if th is not None:
                        hora_incidencia = HoraMatch(
                            ide=th.ide, codigo=th.codigo,
                            descripcion=th.descripcion, ext=th.ext,
                            pre=th.pre, prenom=th.prenom, method="manual",
                        )
            except Exception as exc:  # noqa: BLE001
                logger.warning("[partes-nuevo] match codigo hora fallo: %r", exc)

        # Casar la PARTIDA en el momento de crear (mismo motor que sv3):
        # primero por NOMBRE del trabajador en la descripcion, luego por
        # CATEGORIA, y SOLO en el capitulo CI. Antes esto quedaba pendiente
        # de la siguiente conciliacion de sv3 (al persistir un parte por
        # email), de ahi que registros iguales salieran unos casados y otros
        # en blanco. Si el usuario eligio partida a mano, se respeta.
        partida_ide = _as_int(data.get("partida_ide"))
        partida_cod = data.get("partida_cod") or None
        partida_res_txt = data.get("partida_res") or None
        partida_capitulo = data.get("partida_capitulo") or None
        partida_metodo = "manual" if partida_ide else None
        partida_score = 1.0 if partida_ide else None
        obra_ide_int = _as_int(data.get("obra_ide"))
        # F-072 (R28, R30): en una obra agrupada, solo con una entrada.
        entrada = None
        obra_sel = obra_catalog.get_by_ide(obra_ide_int) if (
            obra_ide_int and obra_catalog.enabled) else None
        if settings.obras_agrupadas.tipo_de(
                obra_sel.codigo if obra_sel else data.get("obra_codigo")):
            entrada = catalogo_entradas.entrada(obra_ide_int, partida_ide)
            if entrada is None:
                return JSONResponse(
                    {"ok": False,
                     "error": "Es una obra agrupada (postventa o VAR): elige "
                              "una de sus entradas."}, status_code=422)
        if partida_ide is None and sigrid_client is not None and obra_ide_int:
            try:
                from application.services.partida_catalog import (
                    build_arbol_partidas,
                    partidas_hoja,
                )
                from application.services.partida_matcher import match_partida
                filas = sigrid_client.fetch_partidas_obra(obra_ide_int)
                nodos = build_arbol_partidas(filas)
                candidatas = partidas_hoja(nodos, categoria="CI")
                m = match_partida(categoria_txt or None, nombre, candidatas)
                if m is not None:
                    partida_ide = m.partida.ide
                    partida_cod = m.partida.cod
                    partida_res_txt = m.partida.res
                    partida_capitulo = m.partida.categoria
                    partida_metodo = m.metodo
                    partida_score = m.score
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "[partes-nuevo] casado de partida fallo: %r", exc
                )

        obra_txt = ((entrada.obra_codigo, entrada.obra_nombre) if entrada
                    else (data.get("obra_codigo") or None,
                          data.get("obra_nombre") or None))
        res = repository.crear_parte_manual(
            obra_ide=_as_int(data.get("obra_ide")),
            obra_codigo=obra_txt[0],
            obra_nombre=obra_txt[1],
            empleado_ide=_as_int(data.get("empleado_ide")),
            empleado_codigo=(data.get("empleado_codigo") or None),
            empleado_nombre=nombre,
            empleado_dni=(data.get("empleado_dni") or None),
            empleado_reside=_as_int(data.get("empleado_reside")),
            categoria=(data.get("categoria") or None),
            dias=[str(d) for d in dias],
            horas_ordinaria=_ord,
            horas_extra=_ext,
            incidencia_codigo=incidencia,
            hora_incidencia=hora_incidencia,
            partida_ide=partida_ide,
            partida_cod=partida_cod,
            partida_res=partida_res_txt,
            partida_capitulo=partida_capitulo,
            partida_match_method=partida_metodo,
            partida_match_score=partida_score,
            hora_normal=hora_normal,
            hora_extra=hora_extra,
            by=_actor(request),
            **({"entrada": entrada} if entrada is not None else {}),
        )
        ok = not res.get("error") and (res.get("lineas") or 0) > 0
        # F-089 (R17): UN recalculo compartido de los partes tocados.
        recalculo = None
        documentos = res.get("document_ids") or []
        if ok and documentos:
            recalculo, _pedido = _pedir_recalculo_compartido(
                documentos, MOTIVO_ALTA_MANUAL, _actor(request))
        return JSONResponse(
            {"ok": ok, **res, "recalculo": recalculo},
            status_code=200 if ok else 400
        )

    return app


def _redirect(path: str, message: str) -> RedirectResponse:
    sep = "&" if "?" in path else "?"
    qs = urlencode({"message": message})
    return RedirectResponse(url=f"{path}{sep}{qs}", status_code=303)

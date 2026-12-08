# application/pipelines/persist_parte_pipeline.py
"""Pipeline de persistencia de un parte de trabajo DIARIO (sv3).

Pasos:
  1. Lee el envelope ``{meta, data, debug}`` de sv2.
  2. Dedup por sha256 del documento (soft-delete consciente).
  3. Normaliza ``data`` -> ParteDocumento (expande empleados en registros).
  4. Casa contra Sigrid (si esta cableado), en el orden de F-023:
       - fecha de referencia (la del parte o, sin ella, hoy: R16),
       - empresa del membrete (R7-R8) y discriminantes por los recursos
         de alta de los trabajadores con DNI leido (R11),
       - obra a nivel de parte (R9-R14) y empresa del parte (R15),
       - por registro: trabajador (DNI -> alias -> nombre) +
         codigo de hora ``auxhor`` (normal/extra por ext, o incidencia).
         F-036: el trabajador se casa contra los RECURSOS persona
         (`res.cla = 1`) de alta de la empresa del parte
         (`casado_recurso.casar_trabajador`); se guardan los datos de la
         ficha enlazada o, sin ella, los del recurso (`recurso_dni` /
         `recurso_nombre`, sin `empleado_ide`), y siempre `reside` =
         el recurso elegido, que el conciliador confirma despues.
     F-072: con las obras agrupadas encendidas, la forma del «Nº OBRA»
     (marca de postventa o VAR) decide la ENTRADA en vez del casado
     normal (`ResolutorEntradas`); sin entrada, el parte va sin obra.
  5. Calcula ``review_required`` (un casado por recurso no lo sube; sin
     obra casada o sin fecha => revision, F-054, con un WARNING).
  5 bis. F-032: con el refresco de festivos cableado, pide a Sesame HR los
     festivos de cada DNI del parte (anos de su semana ISO) y los guarda
     en `festivos_trabajador`; un (DNI, ano) sin festivos ni fila sube el
     parte a revision (R8). El duplicado no llega aqui (R10).
  6. Persiste documento + registros y concilia (partidas y recurso).
  7. F-047: marca el parte nuevo como repartido. Con el conciliador de
     recurso y el seguimiento cableados, el documento nace «en espera»
     (pedido = su id, mismo commit) y, si la conciliacion de recurso no
     lanzo, se marca terminado; si lanzo, no se marca y sv4 lo da por
     vencido a los 10 min.
"""
from __future__ import annotations

import json
import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any, Optional

from application.services import text_match as tm
from application.services.casado_recurso import casar_trabajador
from application.services.obras_agrupadas import Forma, clave, leer_forma
from application.services.juntar_lineas import juntar
from application.services.parte_normalizer import ParteNormalizer
from application.services.partida_conciliador import _norm_cod
from application.services.refresco_festivos import anos_de_semana
from application.services.sigrid_matcher_provider import (
    Matchers,
    SigridMatcherProvider,
)
from domain.models.parte_records import (
    EmpleadoMatch,
    EntradaPartida,
    ObraMatch,
    ParteDocumento,
    PersistParteResult,
    RegistroNormalizado,
)
from domain.models.sigrid_models import RecursoRow
from domain.ports.parte_repository import ParteRepository

logger = logging.getLogger(__name__)

#: F-030: metodos de un trabajador casado contra un recurso SIN ficha de
#: empleado: `empleado_ide` NULL y, aun asi, casado (R12-R13). Desde F-036
#: los da `casar_trabajador` (R14).
METODOS_RECURSO: frozenset[str] = frozenset({"recurso_dni", "recurso_nombre"})


#: De donde sale la empresa del parte cuando la da la obra y no hubo
#: membrete (R15). Lo que no esta aqui (codigo, codigo_padded) es `obra`.
_ORIGEN_POR_METODO: dict[str, str] = {
    "codigo_trabajadores": "trabajadores",
    "codigo_nombre": "nombre",
    "nombre": "nombre",
}


#: F-054 (R3): motivos de cabecera que mandan el parte a revision.
MOTIVO_SIN_OBRA = "sin_obra"
MOTIVO_SIN_FECHA = "sin_fecha"


def motivos_cabecera(parte: ParteDocumento) -> tuple[str, ...]:
    """F-054 (R1-R3): `sin_obra` si no hay obra casada (`obra.ide` None, sea
    cual sea el metodo) y `sin_fecha` si `fecha_int` es None o <= 0, en ese
    orden y sin repetir. Vacia si la cabecera esta completa."""
    motivos: list[str] = []
    if parte.obra.ide is None:
        motivos.append(MOTIVO_SIN_OBRA)
    if parte.fecha_int is None or parte.fecha_int <= 0:
        motivos.append(MOTIVO_SIN_FECHA)
    return tuple(motivos)


def empresa_del_parte(
    obra: ObraMatch, empresa_membrete: int | None
) -> tuple[int | None, str | None]:
    """R15: la empresa de la obra casada; sin obra, la del membrete; si no,
    ninguna. Devuelve `(empresa, origen)`."""
    if obra.ide is not None:
        if obra.empresa is None:
            return None, None
        if empresa_membrete is not None:
            return obra.empresa, "membrete"
        return obra.empresa, _ORIGEN_POR_METODO.get(obra.method, "obra")
    if empresa_membrete is not None:
        return empresa_membrete, "membrete"
    return None, None


@dataclass(frozen=True)
class PersistParteRequest:
    filename: str
    mime_type: str
    file_bytes: bytes
    extraction_envelope: dict[str, Any]
    context: dict[str, Any]


class PersistPartePipeline:
    def __init__(
        self,
        *,
        repository: ParteRepository,
        normalizer: ParteNormalizer,
        matcher_provider: Optional[SigridMatcherProvider],
        sharepoint_uploader: Any = None,
        partida_conciliador: Any = None,
        recurso_conciliador: Any = None,
        recalculo_seguimiento: Any = None,
        hoy: Callable[[], date] = date.today,
        refresco_festivos: Any = None,
        entradas: Any = None,
    ) -> None:
        # F-023 (R16): de donde sale «hoy» cuando el parte no trae fecha.
        self._hoy = hoy
        self._repository = repository
        self._normalizer = normalizer
        self._matcher_provider = matcher_provider
        # Uploader best-effort (duck-typing: .upload_parte_pdf). Si es None o
        # falla, el parte se guarda igual sin URL de SharePoint.
        self._sharepoint = sharepoint_uploader
        # Conciliadores best-effort (tras guardar, recasan TODOS los partes):
        # partidas (presupuesto) y recurso/parte de trabajo. Si None, se omiten.
        self._partida_conciliador = partida_conciliador
        self._recurso_conciliador = recurso_conciliador
        # F-047: adaptador de F-043 (duck-typing: `.marcar_terminado(
        # document_id, peticion_id) -> bool`). Si None, sin pedido ni marca.
        self._recalculo_seguimiento = recalculo_seguimiento
        # F-032 (R4): `RefrescoFestivos` (duck-typing: `.refrescar(dnis,
        # anos)`). None mientras Sesame no este cableado (R12).
        self._refresco_festivos = refresco_festivos
        # F-072: `ResolutorEntradas` (con sus `ajustes`). None, o con las
        # obras agrupadas apagadas, el casado de obra es el de siempre (R3).
        self._entradas = entradas

    def run(self, request: PersistParteRequest) -> PersistParteResult:
        envelope = request.extraction_envelope or {}
        meta = envelope.get("meta") or {}
        data = envelope.get("data") or {}
        if not isinstance(meta, dict):
            meta = {}
        if not isinstance(data, dict):
            data = {}

        context = request.context if isinstance(request.context, dict) else {}
        document_ctx = context.get("document") or {}
        sha256 = str(
            document_ctx.get("sha256") or meta.get("source_sha256") or ""
        ).strip()

        # ---- Dedup ---- #
        if sha256:
            existing = self._repository.get_by_sha256(sha256)
            if existing is not None:
                logger.info(
                    "[persist-parte] sha256=%s ya existe (document_id=%s). "
                    "Se omite reinsercion.",
                    sha256, existing.document_id,
                )
                return PersistParteResult(
                    ok=True,
                    document_id=existing.document_id,
                    already_existed=True,
                    fecha=None,
                    obra_codigo=None,
                    empleados_distintos=0,
                    registros_persistidos=existing.registros,
                    registros_con_hora=0,
                    firmado=False,
                )

        # ---- Normalizacion + expansion ---- #
        email_ctx = context.get("email") or {}
        email_text = " ".join(
            str(email_ctx.get(k) or "")
            for k in ("subject", "bodyPreview", "body")
        ).strip() or None
        parte = self._normalizer.normalize(data, email_text=email_text)

        # ---- Casado Sigrid ---- #
        if self._matcher_provider is not None:
            self._match(parte)
            self._juntar_lineas_safely(parte)
        else:
            logger.info(
                "[persist-parte] Sigrid NO cableado: se persiste sin casar."
            )

        review_required = self._compute_review_required(parte)

        # ---- F-032: festivos de Sesame de los trabajadores del parte ---- #
        document_id = str(uuid.uuid4())
        if self._refrescar_festivos_safely(parte, document_id):
            review_required = True

        # ---- Archivado en SharePoint (best-effort) ---- #
        self._archive_to_sharepoint(parte, request, sha256)

        # ---- Persistencia ---- #
        # F-047 (R1, R2): el parte nuevo espera su reparto solo si alguien
        # lo va a marcar terminado (conciliador de recurso + seguimiento).
        seguido = (self._recurso_conciliador is not None
                   and self._recalculo_seguimiento is not None)
        self._repository.save_parte(
            document_id=document_id,
            parte=parte,
            meta=meta,
            context=context,
            raw_extraction_json=json.dumps(envelope, ensure_ascii=False),
            raw_context_json=json.dumps(context, ensure_ascii=False),
            review_required=review_required,
            recalculo_pedido_id=document_id if seguido else None,
        )
        motivos = motivos_cabecera(parte)
        if motivos:
            # F-054 (R7): sin nombres ni DNIs; solo lo que explica el motivo.
            logger.warning(
                "[persist-parte] cabecera incompleta, el parte va a revision: "
                "document_id=%s motivos=%s obra_match_method=%s obra_leida=%r",
                document_id, ",".join(motivos), parte.obra.method,
                parte.obra_numero_leido,
            )

        # ---- Conciliacion automatica (todos los partes): partida + recurso ----
        self._conciliar_partidas_safely()
        repartido = self._conciliar_recursos_safely()
        # F-047 (R4, R5): solo si la de recurso acabo bien; la de partidas
        # no cuenta (lo que se espera es el reparto de horas, DA2).
        if seguido and repartido:
            self._marcar_parte_nuevo(document_id)

        empleados = {
            r.empleado.ide or r.trabajador_nombre_leido
            for r in parte.registros
        }
        registros_con_hora = sum(
            1 for r in parte.registros if r.hora.ide is not None
        )
        return PersistParteResult(
            ok=True,
            document_id=document_id,
            already_existed=False,
            fecha=parte.fecha_iso,
            obra_codigo=parte.obra.codigo or parte.obra_numero_leido,
            empleados_distintos=len(empleados),
            registros_persistidos=len(parte.registros),
            registros_con_hora=registros_con_hora,
            firmado=parte.firmado,
        )

    # ----------------------------------------------------------------- #
    def _refrescar_festivos_safely(self, parte: ParteDocumento,
                                   document_id: str) -> bool:
        """F-032 (R4, R8, R9): refresca los festivos de los DNIs del parte.

        True si el parte debe ir a revision: algun (DNI, ano) se quedo sin
        festivos de Sesame y sin fila (`sin_dato`), o el refresco lanzo. Un
        404 (`sin_calendario`) no marca nada (R5). Nunca lanza: el parte se
        guarda siempre. El WARNING da el recuento, nunca DNIs (R3).
        """
        if self._refresco_festivos is None:
            return False
        dnis = {tm.normalize_dni(r.empleado.dni) for r in parte.registros}
        dnis.discard("")
        if not dnis:
            return False
        try:
            try:
                anos = anos_de_semana(parte.fecha_iso or self._hoy())
            except (TypeError, ValueError):
                anos = anos_de_semana(self._hoy())
            sin_dato = self._refresco_festivos.refrescar(
                sorted(dnis), anos).sin_dato
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "[festivos] parte %s a revision: el refresco de festivos "
                "fallo (%s)", document_id, type(exc).__name__,
            )
            return True
        if sin_dato > 0:
            logger.warning(
                "[festivos] parte %s a revision: %s clave(s) sin festivos de "
                "Sesame", document_id, sin_dato,
            )
            return True
        return False

    # ----------------------------------------------------------------- #
    def _juntar_lineas_safely(self, parte: ParteDocumento) -> None:
        """F-080: junta las lineas del mismo recurso, tipo, codigo de hora
        y MISMA partida, anticipando la partida con `casar` del conciliador
        (casada: su `ide`; `sin`: la partida leida normalizada; con entrada
        F-072: la de la entrada). Sin obra casada o sin conciliador, nada.
        Best-effort: si algo falla, las lineas se quedan como venian."""
        casar = getattr(self._partida_conciliador, "casar", None)
        if casar is None or not parte.obra.ide:
            return
        try:
            if parte.entrada is not None:
                partida_de = {r.line_index: ("entrada", parte.entrada.ide)
                              for r in parte.registros}
            else:
                partida_de = {}
                for u in casar([{
                    "registro_id": r.line_index, "obra_ide": parte.obra.ide,
                    "obra_codigo": parte.obra.codigo,
                    "categoria": r.categoria,
                    "nombre": r.empleado.nombre or r.trabajador_nombre_leido,
                    "partida_match_method": None, "partida_leida": r.partida,
                } for r in parte.registros]):
                    leida = next(r.partida for r in parte.registros
                                 if r.line_index == u["registro_id"])
                    partida_de[u["registro_id"]] = (
                        ("ide", u["partida_ide"]) if u["partida_ide"]
                        else ("sin", _norm_cod(leida)))
            antes = len(parte.registros)
            parte.registros = juntar(parte.registros, partida_de)
            if len(parte.registros) < antes:
                logger.info("[persist-parte] F-080: %s lineas juntadas en %s",
                            antes, len(parte.registros))
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "[persist-parte] juntar lineas fallo (no se junta): %r", exc)

    # ----------------------------------------------------------------- #
    def _conciliar_partidas_safely(self) -> bool:
        """Lanza la conciliacion de partidas sobre TODOS los partes activos.
        Best-effort: nunca rompe la persistencia del parte. True si se lanzo
        y no fallo."""
        if self._partida_conciliador is None:
            return False
        try:
            res = self._partida_conciliador.conciliar_todos()
            logger.info("[persist-parte] conciliacion de partidas: %s", res)
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "[persist-parte] conciliacion de partidas fallo "
                "(no bloquea el guardado): %r", exc
            )
            return False
        return True

    # ----------------------------------------------------------------- #
    def _conciliar_recursos_safely(self) -> bool:
        """Lanza la conciliacion de recurso/parte sobre TODOS los partes
        activos. Best-effort: nunca rompe la persistencia. True si se lanzo
        y no fallo (F-047: el reparto de horas ya esta hecho); False sin
        conciliador o si lanzo, tambien la `TimeoutError` del candado de
        F-046."""
        if self._recurso_conciliador is None:
            return False
        try:
            res = self._recurso_conciliador.conciliar_todos()
            logger.info("[persist-parte] conciliacion de recurso: %s", res)
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "[persist-parte] conciliacion de recurso fallo "
                "(no bloquea el guardado): %r", exc
            )
            return False
        return True

    # ----------------------------------------------------------------- #
    def _marcar_parte_nuevo(self, document_id: str) -> None:
        """F-047 (R4, R6): da por repartido el parte nuevo (pedido = su id)
        con el UPDATE condicional de F-043, que no toca un pedido posterior
        de sv4 (R7). Best-effort: un fallo deja el parte en espera hasta que
        vence (10 min) y nunca rompe la persistencia."""
        try:
            marcado = self._recalculo_seguimiento.marcar_terminado(
                document_id, document_id)
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "[persist-parte] no se pudo marcar el parte nuevo "
                "document_id=%s (%s): sv4 lo dara por vencido.",
                document_id, type(exc).__name__,
            )
            return
        logger.info(
            "[persist-parte] parte nuevo repartido document_id=%s marcado=%s",
            document_id, marcado,
        )

    # ----------------------------------------------------------------- #
    def _archive_to_sharepoint(
        self,
        parte: ParteDocumento,
        request: PersistParteRequest,
        sha256: str,
    ) -> None:
        if self._sharepoint is None or not request.file_bytes:
            return
        try:
            stored = self._sharepoint.upload_parte_pdf(
                filename=request.filename,
                file_bytes=request.file_bytes,
                source_sha256=sha256 or "",
            )
            parte.sharepoint_url = stored.share_url or stored.web_url
            parte.sharepoint_item_id = stored.item_id
            parte.sharepoint_drive_id = stored.drive_id
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "[persist-parte] SharePoint fallo (se guarda sin URL): %r", exc
            )

    # ----------------------------------------------------------------- #
    def _match(self, parte: ParteDocumento) -> None:
        assert self._matcher_provider is not None
        matchers = self._matcher_provider.get()
        indice = matchers.indice

        # R16: fecha de referencia del parte.
        fecha = parte.fecha_int or int(self._hoy().strftime("%Y%m%d"))
        # R7-R8: empresa del membrete (None si no se reconoce; se loguea).
        empresa_m, _ = matchers.empresas.resolver(parte.empresa_membrete)
        # R11: por cada trabajador con DNI leido, las empresas donde tiene
        # recursos de alta a la fecha.
        dnis = sorted({
            tm.normalize_dni(r.trabajador_dni_leido) for r in parte.registros
        } - {""})
        discriminantes = [indice.empresas_con_recurso(d, fecha) for d in dnis]

        # Obra (nivel parte) y empresa del parte. F-072: con forma de obra
        # agrupada, la entrada; si el casado normal da una obra agrupada,
        # tambien (R18): una obra agrupada solo llega con su entrada.
        forma = self._forma(parte.obra_numero_leido, matchers)
        if forma is None:
            parte.obra = matchers.obra.match(
                codigo=parte.obra_numero_leido,
                nombre=parte.obra_nombre_leido,
                empresa_membrete=empresa_m,
                discriminantes=discriminantes,
            )
            tipo = (self._entradas.ajustes.tipo_de(parte.obra.codigo)
                    if self._entradas is not None and parte.obra.ide else None)
            if tipo is not None:
                forma = Forma(tipo=tipo, resto="")
        if forma is not None:
            self._casar_entrada(parte, forma, matchers, empresa_m,
                                discriminantes)
        parte.empresa, parte.empresa_origen = empresa_del_parte(
            parte.obra, empresa_m
        )

        # Cache de casado de empleado por nombre (evita rematchear el mismo
        # trabajador en sus varias filas normal/extra/incidencia).
        emp_cache: dict[str, Any] = {}
        # F-036: candidatos por nombre, como mucho una vez por parte.
        memo_nombre: list[list[RecursoRow]] = []

        def candidatos_nombre() -> list[RecursoRow]:
            if not memo_nombre:
                memo_nombre.append(
                    indice.candidatos_nombre(parte.empresa, fecha))
            return memo_nombre[0]
        # Descripcion del codigo ordinario resuelto por empleado, para derivar
        # el codigo extra de la misma categoria si la extra (creada por la
        # resta >8h) no trae codigo propuesto.
        ord_desc_by_emp: dict[str, str | None] = {}

        for reg in parte.registros:
            nombre = reg.trabajador_nombre_leido or ""
            dni_leido = (reg.trabajador_dni_leido or "").strip()
            key = dni_leido.upper() + "|" + nombre.strip().lower()
            if key in emp_cache:
                reg.empleado = emp_cache[key]
            else:
                match = self._casar_trabajador(
                    reg, matchers, parte.empresa, fecha, candidatos_nombre
                )
                emp_cache[key] = match
                reg.empleado = match

            if reg.es_incidencia:
                reg.hora = matchers.tipo_hora.resolve(
                    tipo_hora=reg.tipo_hora,
                    codigo_hora_leido=reg.codigo_hora_propuesto,
                    incidencia_codigo=reg.incidencia.codigo,
                )
            elif reg.tipo_hora == "extra":
                reg.hora = matchers.tipo_hora.resolve(
                    tipo_hora="extra",
                    codigo_hora_leido=reg.codigo_hora_propuesto,
                    categoria=reg.categoria,
                    categoria_ref_desc=ord_desc_by_emp.get(key),
                )
            else:
                reg.hora = matchers.tipo_hora.resolve(
                    tipo_hora=reg.tipo_hora,
                    codigo_hora_leido=reg.codigo_hora_propuesto,
                    categoria=reg.categoria,
                )
                if reg.hora.descripcion:
                    ord_desc_by_emp[key] = reg.hora.descripcion

    # ----------------------------------------------------------------- #
    def _forma(self, leido: str | None, matchers: Matchers) -> Forma | None:
        """F-072 (R42, R43): la forma de obra agrupada de `obra_numero_leido`
        (solo de ahi), o None. Lo que es exactamente una marca es forma base
        aunque exista una obra con ese codigo (la antigua `POSTV`); si no, y
        la clave de lo leido es el codigo de una obra real no agrupada, gana
        esa obra por el casado normal con un WARNING `marca_colisiona`."""
        if self._entradas is None or not self._entradas.ajustes.activo:
            return None
        ajustes = self._entradas.ajustes
        forma = leer_forma(leido, ajustes.marcas)
        if forma is None or not forma.resto:
            return forma
        reales = [o for o in matchers.obra.obras_de_clave(clave(leido))
                  if ajustes.tipo_de(o.codigo) is None]
        if reales:
            logger.warning(
                "[persist-parte] marca_colisiona: lo leido es el codigo de "
                "una obra real y gana el casado normal (leido=%r tipo=%s "
                "obras=%s)", leido, forma.tipo, sorted(o.ide for o in reales))
            return None
        return forma

    def _casar_entrada(self, parte: ParteDocumento, forma: Forma,
                       matchers: Matchers, empresa_m: int | None,
                       discriminantes: list) -> None:
        """F-072 (R14-R17): la obra del parte y su entrada. Un fallo de
        lectura del presupuesto sube (R19): el parte no se guarda."""
        res = self._entradas.resolver(forma, parte, matchers, empresa_m,
                                      discriminantes)
        parte.obra = res.obra
        parte.entrada = None
        if res.partida is not None:
            parte.entrada = EntradaPartida(
                ide=res.partida.ide, cod=res.partida.cod, res=res.partida.res,
                capitulo=res.partida.categoria, tipo=res.tipo)
        logger.info(
            "[persist-parte] obra agrupada tipo=%s leido=%r obra=%s "
            "metodo=%s partida=%s", forma.tipo, parte.obra_numero_leido,
            parte.obra.ide, parte.obra.method,
            None if parte.entrada is None else parte.entrada.cod)

    # ----------------------------------------------------------------- #
    def _casar_trabajador(
        self,
        reg: RegistroNormalizado,
        matchers: Matchers,
        empresa: int | None,
        fecha: int,
        candidatos_nombre: Callable[[], list[RecursoRow]],
    ) -> EmpleadoMatch:
        """F-036: DNI leido -> alias aprendido -> similitud de nombre contra
        los recursos persona de alta a la fecha de la empresa del parte
        (`casar_trabajador`). Un DNI ambiguo, de baja o de otra empresa
        CIERRA la linea sin casar: nunca se sigue al alias ni al nombre. El
        alias se consulta en la base solo si el DNI no decide (R6)."""
        return casar_trabajador(
            dni_leido=reg.trabajador_dni_leido,
            nombre_leido=reg.trabajador_nombre_leido,
            alias=lambda: self._repository.find_empleado_alias(
                reg.trabajador_nombre_leido
            ),
            indice=matchers.indice,
            matcher=matchers.empleado,
            empresa=empresa,
            fecha=fecha,
            candidatos=candidatos_nombre,
        )

    # ----------------------------------------------------------------- #
    @staticmethod
    def _compute_review_required(parte: ParteDocumento) -> bool:
        # Revision si: sin registros, o el parte no esta firmado, o algun
        # registro no caso el empleado, o un registro de HORAS (no
        # incidencia) no tiene codigo de hora resuelto.
        if not parte.registros:
            return True
        if not parte.firmado:
            return True
        # F-054 (R1-R3): sin obra casada (cualquier metodo, tambien los sin
        # casar de F-023) o sin fecha.
        if motivos_cabecera(parte):
            return True
        # F-051 (R15): la lectura de sv2 es dudosa (autocomprobacion de fila
        # incoherente o tabla dispersa); el motivo ya lo avisa el normalizer.
        if parte.lectura_dudosa:
            return True
        for reg in parte.registros:
            # F-030 (R13): casado por recurso cuenta como casado.
            if (
                reg.empleado.ide is None
                and reg.empleado.method not in METODOS_RECURSO
            ):
                return True
            if not reg.es_incidencia and reg.hora.ide is None:
                return True
        return False

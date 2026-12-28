# infrastructure/database/parte_repository.py
"""Repositorio del portal (sv4) sobre la BBDD 'partes'.

Lee y escribe las mismas tablas que crea sv3 (parte_documents = parte
diario; parte_registros = empleado x tipo de hora). create_all
idempotente defensivo por si el portal arranca antes que sv3.

Expone:
  - list_workers(...)      -> una fila agregada por TRABAJADOR (desde
                              parte_registros, sumando horas de todos los
                              partes diarios).
  - get_worker(key)        -> registros del trabajador agrupados por parte
                              (dia), con la firma/obra del parte.
  - list_partes(...)       -> una fila por PARTE DIARIO (para revision/firma).
  - get_parte(document_id) -> cabecera + empleados del parte diario.
  - update_registro / set_registro_hora
  - approve_document / unapprove_document / delete_document
"""
from __future__ import annotations

import logging
import json
import unicodedata
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable, Optional

from sqlalchemy import func, or_, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload, selectinload

from infrastructure.database.orm_models import (
    REPARTO_APLICADO,
    REPARTO_APLICANDO,
    REPARTO_OBSOLETO,
    REPARTO_PENDIENTE,
    REPARTO_RECHAZADO,
    Base,
    DedicacionBandejaOrm,
    EmpleadoAliasOrm,
    EmpleadoJornadaOrm,
    FestivoTrabajadorOrm,
    FranquiciaAjusteOrm,
    ParteDocumentOrm,
    ParteRegistroOrm,
    RepartoPendienteOrm,
    UndoLogOrm,
    ddl_complementario,
)
from infrastructure.database.session_factory import SessionFactory
from application.services import text_match as tm
from application.services.clase_hora import es_codigo_fin
from application.services.conversion_clase import ClaseNueva
from application.services.conversion_clase import decidir as decidir_clase
from application.services.conversion_clase import incoherencia
from application.services.jornada_admin import columnas_patron
from application.services.obras_agrupadas import (
    MARCAS_ENTRADA,
    codigo_entrada,
)
from application.services.empresas import empresas_de_fila, texto_empresas
from application.services.congelacion import (
    ESTADO_BORRADO_SIGRID,
    ESTADO_DEDICACION,
    ESTADO_REGISTRADO,
    MOTIVO_UNAPPROVE_ENCOLADO,
    CongeladoError,
    exigir_documento_editable,
    exigir_linea_editable,
    hay_linea_encolada,
    motivo_borrado_definitivo,
    motivo_congelacion_documento,
    motivo_congelacion_linea,
    vive_fuera,
)
from application.services.parte_vacio import (
    DuplicadoActivoError,
    empleados_leidos,
    es_retirado,
    marca_retirado,
    motivo_exclusion_limpieza,
)
from application.services import partes_con_problemas as pcp
from application.services.papelera_filtros import (
    SIN_OBRA,
    FiltroPapelera,
    cumple_linea,
    cumple_parte,
)
from application.services.papelera_filtros import a_dict as a_dict_filtro
from application.services.papelera_filtros import opciones as opciones_papelera
from application.services.congelacion import MOTIVO_DOC_APROBADO
from application.services import franquicia as fq
from application.services.reparto_aviso import (
    DECISION_APLICAR,
    DECISION_MANTENER,
    ESTADO_APLICANDO,
    ESTADOS_ANULABLES,
    ESTADOS_BLOQUEAN,
    RepartoCambiadoError,
    RepartoEnCursoError,
    RepartoPendienteError,
    diferencia_foto,
    excluidas_por_reparto,
    repartos_afectados,
)
from application.services.edicion_celda import (
    EXTRA,
    MOTIVO_CELDA_CAMBIADA,
    ORDINARIA,
    Cambio,
    CeldaInvalida,
    LineaCelda,
    partes_restantes,
    planificar_celda,
    plantilla,
)
from application.services.seguimiento_recalculo import (
    ESTADO_NO_EXISTE,
    ESTADO_PENDIENTE,
    MOTIVO_NUEVO,
    MOTIVO_RECALCULANDO,
    RecalculandoError,
    estado_seguimiento,
    motivo_espera,
)
from application.services.incidencias_horas import (
    NIVEL_AVISO,
    NIVEL_BLOQUEO,
    Incompatibilidad,
    LineaDia,
    TablaIncidencias,
    detectar,
)
from application.services.racha_incidencia import (
    FIN,
    INICIO,
    LineaHist,
    LineaRol,
    aviso_desordenada,
    clave_incidencia,
    colapsar,
    decidir,
    hasta_delante,
    inicios_con_ciz,
    motivo_desordenada,
    motivo_fin_movido,
    motivo_inicio_movido,
    racha_delante,
    ventana,
)
from application.services.calendar_builder import (
    build_period_options,
    is_future_fecha,
    parse_period_key,
    period_bounds,
)
from application.services.sincronizacion import (
    DESCARTE_CAMBIO,
    DESCARTE_NO_EXISTE,
    LineaPortal,
)

logger = logging.getLogger(__name__)

# --- Estados de `parte_registros.sigrid_estado` (F-002) --------------- #
# Son valores nuevos de una columna String(16) que ya existia: NO hay
# cambio de schema y `orm_models.py` (duplicado en sv3 y sv4) no se toca.
#   registrado / omitido -> veredicto FINAL de Sigrid
#   encolado             -> peticion en vuelo por q-transfer
#   conflicto            -> sv5 encontro lineas que habria que pisar
#   error                -> sv5 no pudo completar la peticion
#   borrado_sigrid       -> F-024: estaba registrada y ya no esta en Sigrid
#   dedicacion           -> F-019: de un mensual, publicada en la bandeja
#                           de dedicacion (veredicto final, congela)
ESTADO_ENCOLADO = "encolado"
#: F-046 (R32): clave de `excluidas` de las lineas de un dia con reparto
#: pendiente de decidir (solo existe si es > 0, como `incompatible`).
EXCLUIDA_REPARTO = "reparto_pendiente"
ESTADO_CONFLICTO = "conflicto"
ESTADO_ERROR = "error"

#: Estados que NO son un veredicto final y, por tanto, se pueden pisar
#: cuando llega el resultado (ver `marcar_registros_sigrid`). F-024 (R15):
#: `borrado_sigrid` tampoco lo es; si sv5 la vuelve a ver por su synckey
#: (`ya_registradas`), la linea vuelve a `registrado`.
ESTADOS_EN_VUELO = (None, "", ESTADO_ENCOLADO, ESTADO_CONFLICTO,
                    ESTADO_ERROR, ESTADO_BORRADO_SIGRID)


def _datos_bandeja(reg: "ParteRegistroOrm", *, recurso_ide: int | None,
                   codigo_mes: str, prueba: bool,
                   clase: str | None) -> dict[str, Any]:
    """F-019 (R10): las columnas de DATOS de la fila de la bandeja de una
    linea (R12: si todas coinciden, la fila no se toca). Nunca nombre ni
    DNI. El recurso es el del resultado de sv5 (pudo resolverlo por DNI)
    y, si no viene, el de la linea."""
    fecha_int = int(reg.fecha_int or 0)
    if reg.es_incidencia:
        tipo = "incidencia"
    elif (reg.tipo_hora or "").strip().lower() == "extra":
        tipo = "extra"
    else:
        tipo = "normal"
    doc = reg.document
    return {
        "recurso_ide": int(recurso_ide or reg.recurso_ide or 0),
        "codigo_mes": codigo_mes, "fecha_int": fecha_int,
        "anio": fecha_int // 10000, "mes": fecha_int // 100 % 100,
        "obra_ide": reg.obra_ide, "obra_codigo": reg.obra_codigo,
        "obra_empresa": doc.empresa if doc is not None else None,
        "partida_ide": reg.partida_ide, "partida_cod": reg.partida_cod,
        "tipo": tipo, "horas": reg.horas,
        "incidencia_codigo": reg.incidencia_codigo if reg.es_incidencia
        else None,
        "incidencia_clase": clase, "prueba": bool(prueba),
    }


#: Ids por consulta `IN` en las lecturas por lote de F-024 (R17, R28).
LOTE_IDS_CONSULTA = 1000

#: F-049 (R33, DA11): guardar una celda de la matriz cuyo día (recurso,
#: fecha) tiene un reparto de F-046 en `aplicando`.
MOTIVO_REPARTO_APLICANDO = ("Este día tiene un reajuste en Sigrid en curso: "
                            "espera a que termine.")

#: F-052 (R22): la traza que deja en `sigrid_motivo` una accion de
#: sincronizar (`cambio` = «campo antes→después»), recortada a 255.
MOTIVO_SINCRONIZAR_CAMBIO = (
    "Sincronizado con Sigrid: {cambio} · {actor} · {fecha}")

#: F-052 (R21, DA15): `traer_de_sigrid` sobre un dia con un reparto de
#: F-046 que bloquea (`ESTADOS_BLOQUEAN`).
MOTIVO_REPARTO_SINCRONIZAR = (
    "el día tiene un reparto de la jornada pendiente de decidir: "
    "decídelo antes de traer las horas de Sigrid")

#: F-052 (R18-R21): por que una accion de sincronizar descarta una linea.
DESCARTE_PAPELERA = "la línea está en la papelera o su parte ya no está activo"
DESCARTE_NO_MARCABLE = "una línea en «{estado}» no se marca como registrada"
DESCARTE_NO_REGISTRADA = ("solo se traen horas a una línea registrado "
                          "(está en «{estado}»)")

#: F-052 (R19): estados desde los que `marcar_registrada` aplica: los de
#: `en_sigrid_sin_registrar` (design §3), normalizados.
ESTADOS_MARCAR_REGISTRADA = ("", "omitido", "error", "conflicto",
                             "borrado_sigrid")


def _motivo_sincronizar(cambio: str, actor: str | None,
                        ahora_iso: str) -> str:
    """R22: «Sincronizado con Sigrid: <cambio> · <actor> · <fecha>»."""
    return MOTIVO_SINCRONIZAR_CAMBIO.format(
        cambio=cambio, actor=actor or "-",
        fecha=ahora_iso[:10])[:255]


def _mismas_horas(a: float | None, b: float | None) -> bool:
    """R20 (CAS): las horas de la base son las que se vieron."""
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) < 1e-9

#: F-019 (R17): por que una linea en dedicacion no viaja a sv5.
MOTIVO_EXCLUIDA_DEDICACION = (
    "enviada a dedicación: para reenviarla, «Retirar de dedicación»")

#: F-025 (R9): estado de `excluidas` de una linea cuyo dia-trabajador tiene
#: una incidencia de dia completo y horas. No es un `sigrid_estado`: nunca
#: se escribe en la fila, solo se cuenta en la respuesta de la aprobacion.
EXCLUIDA_INCOMPATIBLE = "incompatible"

#: F-047 (R17, DA3-B): clave de `excluidas` de las lineas de un parte
#: NUEVO en espera: sv3 no reparte lo aprobado, asi que aprobarlo en la
#: espera dejaria sus horas sin repartir para siempre. Solo existe si es
#: > 0, como `incompatible`.
EXCLUIDA_RECALCULANDO = "recalculando"
MOTIVO_EXCLUIDA_RECALCULANDO = (
    "parte en espera: se están repartiendo sus horas; pulsa Actualizar "
    "cuando termine")


def _estado_norm(estado: str | None) -> str:
    """`sigrid_estado` normalizado (misma regla que la congelacion)."""
    return (estado or "").strip().lower()


def _motivo_borrada(reg: "ParteRegistroOrm", veredicto: dict,
                    ahora_iso: str) -> str:
    """R10: parte, linea y fecha UTC de la comprobacion, en <= 255."""
    parte = (reg.sigrid_parte_cod or veredicto.get("parte_cod")
             or reg.sigrid_hmoide or "?")
    linea = reg.sigrid_hmores_ide or "?"
    cuando = f"comprobado {ahora_iso[:16].replace('T', ' ')} UTC"
    if veredicto.get("parte_existe") is False:
        texto = (f"Borrada en Sigrid: el parte {parte} ya no existe "
                 f"(linea {linea}; {cuando})")
    else:
        texto = (f"Borrada en Sigrid: la linea {linea} del parte {parte} "
                 f"ya no existe ({cuando})")
    return texto[:255]


def _date_from_iso(ts: str | None) -> date | None:
    """Fecha (date) a partir de un ISO timestamp/fecha 'YYYY-MM-DD...'."""
    if not ts:
        return None
    try:
        s = str(ts)
        return date(int(s[0:4]), int(s[5:7]), int(s[8:10]))
    except (ValueError, IndexError, TypeError):
        return None


def _doc_es_futuro(doc: "ParteDocumentOrm | None") -> bool:
    """True si la fecha del parte (dia de trabajo) es posterior al mes en curso
    de SU FECHA DE REGISTRO (created_at_utc, cuando se ingirio el parte). Si no
    hay fecha de registro, cae a la fecha actual."""
    if doc is None:
        return False
    ref = _date_from_iso(getattr(doc, "created_at_utc", None))
    return is_future_fecha(getattr(doc, "fecha", None), today=ref)


# ------------------------------------------------------------------ #
# DTOs de presentacion (los consume Jinja).
# ------------------------------------------------------------------ #
@dataclass
class WorkerRow:
    worker_key: str
    nombre: str
    codigo: Optional[str]
    dni: Optional[str]
    categoria: Optional[str]
    empleado_ide: Optional[int]
    matched: bool
    num_partes: int
    num_registros: int
    horas_normales: float
    horas_extra: float
    num_incidencias: int
    #: F-050 (R23): empresas de la persona (regla de F-033) y su texto.
    empresas: list[int] = field(default_factory=list)
    empresa_texto: str = "—"


@dataclass
class RegistroView:
    id: int
    document_id: str
    fecha: Optional[str]
    obra_codigo: Optional[str]
    obra_nombre: Optional[str]
    categoria: Optional[str]
    tipo_hora: Optional[str]
    es_incidencia: bool
    incidencia_codigo: Optional[str]
    incidencia_texto: Optional[str]
    horas: Optional[float]
    hora_ide: Optional[int]
    hora_codigo: Optional[str]
    hora_descripcion: Optional[str]
    hora_ext: Optional[int]
    hora_match_method: Optional[str]
    hora_candef: Optional[float]
    recurso_precio_hora: Optional[float]
    confianza_pct: Optional[float]
    # Datos del parte al que pertenece (para mostrar contexto/firma).
    parte_firmado: bool
    parte_firmante_rol: Optional[str]
    parte_aprobado: bool
    # Nombre del trabajador (para la vista por obra; opcional).
    trabajador_nombre: Optional[str] = None
    # True si el parte tiene PDF accesible en SharePoint (drive+item).
    tiene_pdf: bool = False
    # True si la fecha del parte es posterior al mes en curso de su registro.
    es_futuro: bool = False
    # --- Registro en Sigrid (aprobacion) --- #
    sigrid_estado: Optional[str] = None        # registrado | omitido | None
    sigrid_parte_cod: Optional[str] = None
    sigrid_motivo: Optional[str] = None

    # --- Casado de PARTIDA (presupuesto) por sv3 --- #
    # Codigo de partida LEIDO del parte (J.310 rev. 1); None en rev. 0.
    partida_leida: Optional[str] = None
    partida_cod: Optional[str] = None
    partida_res: Optional[str] = None
    partida_capitulo: Optional[str] = None         # CD/CI/CP
    partida_match_method: Optional[str] = None      # auto_nombre|auto_categoria|manual|sin
    # Obra (desnormalizada) del registro: necesaria para editar la partida en
    # las vistas donde las filas pueden ser de obras distintas (por trabajador).
    obra_ide: Optional[int] = None
    # --- Casado de RECURSO / parte de trabajo por sv3 --- #
    recurso_ide: Optional[int] = None
    recurso_cif: Optional[str] = None
    hmo_ide: Optional[int] = None
    parte_estado: Optional[str] = None              # ok|sin_recurso|sin_parte
    # --- Congelacion (F-004 R14) --- #
    # Decidido en el SERVIDOR con la misma funcion que las guardas; la
    # vista solo pinta. Si el JS lo recalculase, un dia diria que se
    # puede editar algo que el servidor rechaza con un 409.
    congelado: bool = False
    congelado_motivo: str | None = None
    # --- Incidencia y horas el mismo dia (F-025 R17) --- #
    # `bloqueo` o `aviso` del dia-trabajador de la linea (cruzando obras),
    # o None; el motivo va en el `title` de la insignia.
    incompat_nivel: str | None = None
    incompat_motivo: str | None = None
    # --- Traza de la ingesta (F-048 R22) --- #
    # Horas de la linea que la IA leyo como extra y sv3 sumo a la
    # ordinaria; solo se ensenan, el portal nunca las cambia (R23).
    horas_extra_leidas: Optional[float] = None


@dataclass
class WorkerDetail:
    worker_key: str
    nombre: str
    codigo: Optional[str]
    dni: Optional[str]
    empleado_ide: Optional[int]
    matched: bool
    horas_normales: float
    horas_extra: float
    num_incidencias: int
    registros: list[RegistroView] = field(default_factory=list)
    #: F-050 (R24): empresas de la persona (regla de F-033) y su texto.
    empresas: list[int] = field(default_factory=list)
    empresa_texto: str = "—"


@dataclass
class ParteRow:
    document_id: str
    fecha: Optional[str]
    obra_codigo: Optional[str]
    obra_nombre: Optional[str]
    encargado_nombre: Optional[str]
    num_empleados: int
    num_registros: int
    horas_normales: float
    horas_extra: float
    firmado: bool
    firmante_rol: Optional[str]
    review_required: Optional[bool]
    approved: bool
    es_futuro: bool = False
    #: F-061 (R13): parte activo sin ninguna linea viva («Sin lineas»).
    sin_lineas: bool = False


@dataclass
class ParteEmpleadoView:
    nombre_leido: Optional[str]
    categoria: Optional[str]
    empleado_ide: Optional[int]
    empleado_nombre: Optional[str]
    matched: bool
    registros: list[RegistroView] = field(default_factory=list)


@dataclass
class ParteDetail:
    document_id: str
    fecha: Optional[str]
    fecha_int: Optional[int]
    obra_ide: Optional[int]
    obra_codigo: Optional[str]
    obra_nombre: Optional[str]
    obra_numero_leido: Optional[str]
    encargado_nombre: Optional[str]
    jefe_obra_nombre: Optional[str]
    firmado: bool
    firma_encargado: bool
    firma_jefe_obra: bool
    firma_administracion: bool
    firmante_rol: Optional[str]
    firmante_nombre: Optional[str]
    review_required: Optional[bool]
    approved: bool
    approved_by: Optional[str]
    source_filename: Optional[str]
    sharepoint_url: Optional[str]
    es_futuro: bool = False
    #: Motivo por el que el DOCUMENTO esta congelado (R2/R17), o None.
    congelado_doc: str | None = None
    empleados: list[ParteEmpleadoView] = field(default_factory=list)


# ------------------------------------------------------------------ #
# DTOs de la vista por OBRA.
# ------------------------------------------------------------------ #
@dataclass
class ObraRow:
    obra_key: str
    obra_codigo: Optional[str]
    obra_nombre: Optional[str]
    obra_ide: Optional[int]
    num_trabajadores: int
    num_partes: int
    num_registros: int
    horas_normales: float
    horas_extra: float
    num_incidencias: int
    #: F-033: empresas de la fila (ordenadas) y su texto para la columna.
    empresas: list[int] = field(default_factory=list)
    empresa_texto: str = "—"


@dataclass
class ObraDayCol:
    """Columna de dia de la rejilla de obra. F-032 (R27): solo fin de
    semana y fecha futura; los festivos son de cada fila (celda)."""
    date_iso: str
    day: int
    is_weekend: bool
    es_futuro: bool = False


@dataclass
class ObraMatrixCell:
    date_iso: str
    label: str          # "8+2", "8", "+2", "V", ""
    normal: float
    extra: float
    has_inc: bool
    is_weekend: bool
    is_holiday: bool
    document_id: Optional[str] = None
    tiene_pdf: bool = False
    # F-032 (R26): nombre del festivo segun el calendario del DNI de la
    # fila (respaldo si la fila no tiene DNI); None si no es festivo.
    holiday_name: Optional[str] = None
    es_futuro: bool = False
    # Edicion inline desde la celda: id del registro ORDINARIO / EXTRA si
    # ese (trabajador, dia) tiene EXACTAMENTE uno de cada tipo; None si hay
    # cero o varios (en ese caso se edita desde 'Lineas del periodo').
    edit_normal_id: Optional[int] = None
    edit_extra_id: Optional[int] = None
    normal_multi: bool = False
    extra_multi: bool = False
    # TODAS las lineas de horas de la celda, para el editor inline:
    # [{'id':..,'t':'n'|'e','h':horas,'p':partida|None}, ...]
    regs: list = field(default_factory=list)
    # F-025 (R15): peor nivel de las lineas de la celda y su motivo.
    incompat_nivel: str | None = None
    incompat_motivo: str | None = None


@dataclass
class ObraMatrixRow:
    worker_key: str
    nombre: str
    matched: bool
    cells: list[ObraMatrixCell]
    total_normal: float
    total_extra: float
    # Categoria predominante del trabajador en el periodo (nueva columna).
    categoria: Optional[str] = None
    # Recurso del trabajador y si TIENE codigo de hora extra en Sigrid.
    # Si no lo tiene, sus horas NO cuentan en totales (KPIs, dia, obra).
    recurso_ide: Optional[int] = None
    tiene_extra: bool = True
    # DNI del trabajador (empleado_dni, o el CIF del recurso). F-003 lo
    # necesita para evaluar el festivo de CADA fila con el calendario de
    # su propietario; la clave visual de la matriz sigue siendo el nombre.
    dni: Optional[str] = None


@dataclass
class ObraColTotal:
    date_iso: str
    normal: float
    extra: float


@dataclass
class ObraDetail:
    obra_key: str
    obra_codigo: Optional[str]
    obra_nombre: Optional[str]
    obra_ide: Optional[int]
    mode: str
    period_key: Optional[str]
    period_label: Optional[str]
    range_label: Optional[str]
    period_options: list[Any]
    days: list[ObraDayCol]
    rows: list[ObraMatrixRow]
    col_totals: list[ObraColTotal]
    total_normal: float
    total_extra: float
    total_incidencias: int
    registros: list[RegistroView] = field(default_factory=list)


# ------------------------------------------------------------------ #
# Helpers.
# ------------------------------------------------------------------ #
def _strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def _norm(text: str | None) -> str:
    if not text:
        return ""
    return " ".join(_strip_accents(str(text)).upper().split())


#: F-030: metodos de una linea casada por sv3 contra la «ficha de recurso»
#: de quien no tiene ficha de empleado: `empleado_ide` NULL y casada.
METODOS_RECURSO: frozenset[str] = frozenset({"recurso_dni", "recurso_nombre"})

#: F-035 (R13): linea sin ficha de empleado a la que el portal le asigno a
#: mano un recurso activo (Conciliar, reasignar, nuevo parte). Va aparte de
#: `METODOS_RECURSO`, que es el espejo de la constante de sv3 (F-030).
METODO_RECURSO_MANUAL = "recurso_manual"

#: Metodos con los que una linea SIN ficha cuenta como casada: los de sv3
#: (F-030) y el manual del portal (F-035).
_METODOS_CASADO_SIN_FICHA: frozenset[str] = (
    METODOS_RECURSO | {METODO_RECURSO_MANUAL})


def esta_casado(reg: ParteRegistroOrm) -> bool:
    """F-030 (R18): casado con una ficha de empleado (`empleado_ide`) o, sin
    ficha, con su recurso (`recurso_dni`/`recurso_nombre` de sv3 o
    `recurso_manual` del portal, F-035). Unico punto de las vistas que
    pintan «casado»."""
    return (
        reg.empleado_ide is not None
        or reg.empleado_match_method in _METODOS_CASADO_SIN_FICHA
    )


def _sin_casar_en_cola():
    """F-030 (R19): filtro de la cola de conciliacion y de su confirmacion:
    sin ficha y no casado por recurso (un metodo NULL sigue en la cola)."""
    return (
        ParteRegistroOrm.empleado_ide.is_(None),
        or_(
            ParteRegistroOrm.empleado_match_method.is_(None),
            ParteRegistroOrm.empleado_match_method.not_in(
                sorted(_METODOS_CASADO_SIN_FICHA)),
        ),
    )


def _error_sin_dia(periodo: str) -> Exception:
    """F-056 (R6, R7): no se puede ajustar sin dia de ajuste ni obra."""
    return fq.AjusteCambiadoError(
        f"no se puede ajustar la franquicia de {periodo}: sin dia de ajuste "
        "ni obra (calendario no disponible o sin lineas de trabajo)")


def _ahora_utc() -> datetime:
    """Reloj del seguimiento del recalculo (F-043); los tests lo parchean."""
    return datetime.now(timezone.utc)


def _clave_trabajador(*, casada: bool, empleado_ide: int | None,
                      recurso: int | None, nombre_leido: str | None) -> str:
    """F-050 (R1-R2): clave estable y URL-safe de la persona de una linea.

    Orden: casada y con recurso, `rec-{recurso}` (con o sin ficha: el
    recurso persona es de UNA empresa y comun a toda linea casada, asi que
    una fila es (obra, empresa, persona)); con ficha y sin recurso,
    `emp-{ficha}`; si no, `nom-` + leido normalizado; si no,
    `sin-trabajador`. Una linea sin casar nunca es `rec-` (R2) y las suyas
    son byte a byte las de antes de F-050 (R3)."""
    if casada and recurso is not None:
        return f"rec-{recurso}"
    if empleado_ide is not None:
        return f"emp-{empleado_ide}"
    nombre = _norm(nombre_leido)
    if nombre:
        return "nom-" + nombre.replace(" ", "_")
    return "sin-trabajador"


def _recurso_de(reg: ParteRegistroOrm) -> int | None:
    """Recurso de la linea: `recurso_ide` y, si es NULL, `empleado_reside`."""
    if reg.recurso_ide is not None:
        return reg.recurso_ide
    return reg.empleado_reside


def worker_key_for_registro(reg: ParteRegistroOrm) -> str:
    """Clave de trabajador de una linea (F-050): la UNICA agrupacion por
    trabajador del portal (vistas, acciones por clave y URL)."""
    return _clave_trabajador(
        casada=esta_casado(reg), empleado_ide=reg.empleado_ide,
        recurso=_recurso_de(reg), nombre_leido=reg.trabajador_nombre_leido)


def _empresa_por_recurso(regs: list[ParteRegistroOrm]) -> dict[int, set[int]]:
    """F-033 (R4): empresa de cada recurso, deducida de los partes con
    empresa donde aparece (cualquier obra). Sin consulta nueva."""
    empresa_por_recurso: dict[int, set[int]] = {}
    for reg in regs:
        if reg.recurso_ide is not None and reg.document.empresa is not None:
            empresa_por_recurso.setdefault(
                reg.recurso_ide, set()).add(reg.document.empresa)
    return empresa_por_recurso


def _empresas_de_lineas(
    regs: list[ParteRegistroOrm], empresa_por_recurso: dict[int, set[int]],
) -> list[int]:
    """F-050 (R23-R25, DA11): empresas de las lineas de una persona con la
    regla de «Por obra»: las de sus partes o, si ninguno la tiene, las de
    su recurso deducidas de otros partes."""
    return empresas_de_fila(
        {r.document.empresa for r in regs},
        {_recurso_de(r) for r in regs}, empresa_por_recurso)


def fila_para_alta_manual(
    regs_doc: list[ParteRegistroOrm], clave: str, nombre: str | None,
) -> tuple[int | None, str | None]:
    """F-050 (R16-R17): `(empleado_line_no, trabajador_nombre_leido)` de una
    linea dada de alta a mano en un parte con las lineas `regs_doc`
    (papelera incluida).

    Si la persona (`clave`) ya tiene lineas activas en el parte, hereda la
    fila y el leido de la de menor `line_index`: asi cae en su fila del
    papel. Si no, fila nueva al final (maximo del parte + 1, o 1) con el
    nombre que manda el alta."""
    suyas = [r for r in regs_doc
             if r.deleted_at_utc is None
             and worker_key_for_registro(r) == clave]
    if suyas:
        ref = min(suyas, key=lambda r: r.line_index)
        return ref.empleado_line_no, ref.trabajador_nombre_leido
    filas = [r.empleado_line_no for r in regs_doc
             if r.empleado_line_no is not None]
    return (max(filas) + 1 if filas else 1), nombre


def persona_de(reg: ParteRegistroOrm) -> str:
    """F-025 (R4, DA11): quien es la persona de una linea para cruzar sus
    lineas de un mismo dia. El DNI normalizado (sin espacios ni guiones,
    en mayusculas) cruza obras y casados distintos; sin DNI, la clave de
    trabajador del portal, que no pierde el conflicto dentro de un parte
    sin casar."""
    dni = "".join((reg.empleado_dni or "").replace("-", "").split()).upper()
    if dni:
        return "dni:" + dni
    return worker_key_for_registro(reg)


def _linea_dia(reg: ParteRegistroOrm) -> LineaDia:
    """F-025: lo que la deteccion necesita de una linea del portal."""
    return LineaDia(
        registro_id=reg.id, persona=persona_de(reg), fecha_int=reg.fecha_int,
        es_incidencia=bool(reg.es_incidencia),
        incidencia_codigo=reg.incidencia_codigo, hora_codigo=reg.hora_codigo,
        es_extra=_is_extra(reg), horas=reg.horas,
    )


@dataclass(frozen=True)
class ResultadoHora:
    """F-085 (R9, R11): lo que deja `set_registro_hora` en la linea."""

    clase_cambiada: bool
    tipo_hora: str | None
    es_incidencia: bool
    incidencia_codigo: str | None
    recurso_ide: int | None
    fecha_int: int | None
    document_id: str


#: F-085 (R10): accion de deshacer de un guardado con cambio de clase.
ACCION_REGISTRO_CLASE = "registro_clase"

#: F-089: la entrada de `undo_log` que escribe sv3 al juntar lineas
#: guardadas (una por parte; formato en `tests/fixtures/
#: f089_entrada_junta.json` de la raiz). No sale en la lista ni en el
#: contador y nunca se deshace sola (R22): se separa al deshacer la accion
#: anterior a la que va ligada (R20, DA6).
ACCION_JUNTAR_LINEAS = "juntar_lineas"

#: F-089 (R24): acciones que restauran lineas y hasta F-089 no pedian
#: recalculo al deshacerse; ahora piden uno compartido de sus partes.
ACCIONES_DESHACER_EDICION = frozenset({
    "registro_edit", "registro_partida", "registro_hora", "parte_obra"})

#: Las columnas de `parte_registros`: la absorbida vuelve entera.
_COLUMNAS_REGISTRO = tuple(c.name for c in ParteRegistroOrm.__table__.columns)


def _payload_de(entrada: UndoLogOrm) -> dict:
    """El payload JSON de una entrada de deshacer; `{}` si no se lee."""
    try:
        payload = json.loads(entrada.payload)
    except Exception:  # noqa: BLE001
        return {}
    return payload if isinstance(payload, dict) else {}


def _ids_de_junta(payload: dict) -> set:
    """F-089: las lineas de una entrada de junta (supervivientes y
    absorbidas)."""
    ids: set = set()
    for junta in payload.get("juntas") or []:
        ids.add((junta.get("superviviente") or {}).get("id"))
        ids.update(a.get("id") for a in junta.get("absorbidas") or []
                   if isinstance(a, dict))
    ids.discard(None)
    return ids


def _igual(columna, valor):
    """`columna = valor` que tambien casa NULL con NULL."""
    return columna.is_(None) if valor is None else columna == valor


@dataclass(frozen=True)
class ResultadoCorreccion:
    """F-086 (R5-R9): lo que deja `corregir_clase`. `pares` son los
    (recurso, fecha_int) de las convertidas, para el recalculo, y
    `documentos` sus partes (el respaldo de `set_registro_hora` cuando una
    linea no tiene recurso o fecha)."""

    convertidas: list[int]
    saltadas: dict[int, str]
    pares: list[tuple[int, int]]
    documentos: list[str] = field(default_factory=list)


# ------------------------------------------------------------------ #
# DESHACER: snapshots de filas (estado ANTERIOR) y su restauracion.
# Un snapshot de registro captura TODOS los campos que cualquier accion
# puede tocar, asi la restauracion es uniforme para cualquier tipo de cambio.
# ------------------------------------------------------------------ #
_REG_UNDO_FIELDS = (
    "empleado_ide", "empleado_codigo", "empleado_nombre", "empleado_dni",
    "tipo_hora", "horas", "es_incidencia",
    "hora_ide", "hora_codigo", "hora_descripcion", "hora_ext",
    "hora_precio_coste", "hora_precio_nomina", "hora_match_method",
    "fecha", "fecha_int", "obra_ide", "obra_codigo", "obra_nombre",
    "partida_ide", "partida_cod", "partida_res", "partida_capitulo",
    "partida_match_method",
    # F-035 (R16): el recurso elegido y la marca `recurso_manual`.
    "empleado_reside", "empleado_match_method",
    # F-085 (R10): la letra de la incidencia (un cambio de clase la toca).
    "incidencia_codigo",
)
_DOC_UNDO_FIELDS = (
    "fecha", "fecha_int", "obra_ide", "obra_codigo", "obra_nombre",
    "obra_match_method", "obra_match_score",
)


def _reg_snapshot(reg: ParteRegistroOrm) -> dict:
    snap = {"id": reg.id}
    for f in _REG_UNDO_FIELDS:
        snap[f] = getattr(reg, f, None)
    return snap


def _apply_reg_snapshot(reg: ParteRegistroOrm, snap: dict) -> None:
    # F-049 (R25, R28): las marcas solo vienen en las entradas `celda_edit`
    # y, desde F-085 (R10), en las `registro_clase`.
    for f in _REG_UNDO_FIELDS + _REG_UNDO_MARCAS:
        if f in snap:
            setattr(reg, f, snap[f])


def _aplicar_clase(reg: ParteRegistroOrm, clase: ClaseNueva) -> None:
    """F-085 (R2-R4, R7): la clase que `conversion_clase.decidir` le da a
    la linea. Sin cambio de clase, solo el `tipo_hora` de F-066 (si lo
    hay); con el, la forma canonica (incidencia: letra en `tipo_hora` e
    `incidencia_codigo`, horas y `horas_orig` nulos y nunca `extra_auto`,
    o sv3 la borraria como extra de la pareja) o la vuelta a horas con
    las horas vacias (D3)."""
    if not clase.cambia:
        if not reg.es_incidencia and clase.tipo_hora is not None:
            reg.tipo_hora = clase.tipo_hora
        return
    reg.es_incidencia = clase.es_incidencia
    reg.tipo_hora = clase.tipo_hora
    reg.incidencia_codigo = clase.incidencia_codigo
    if clase.vaciar_horas:
        reg.horas = None
        reg.horas_orig = None
        reg.extra_auto = False


def _doc_snapshot(doc: ParteDocumentOrm) -> dict:
    snap = {"id": doc.id}
    for f in _DOC_UNDO_FIELDS:
        snap[f] = getattr(doc, f, None)
    return snap


def _apply_doc_snapshot(doc: ParteDocumentOrm, snap: dict) -> None:
    for f in _DOC_UNDO_FIELDS:
        if f in snap:
            setattr(doc, f, snap[f])


def _reg_label(reg: ParteRegistroOrm) -> str:
    """Etiqueta legible de un registro para el historial."""
    nom = reg.empleado_nombre or reg.trabajador_nombre_leido or "trabajador"
    return f"{nom} ({reg.fecha or '?'})"


def _fmt_h(x: float) -> str:
    """Formatea horas sin decimales superfluos: 8.0->'8', 8.5->'8.5'."""
    if x is None:
        return ""
    if float(x).is_integer():
        return str(int(x))
    return ("%g" % round(float(x), 2))


def _cell_label(normal: float, extra: float, inc_codes: list[str],
                hay_lineas: bool = False) -> str:
    """Etiqueta de celda de la matriz: '8+2', '8', '+2', 'V', o combinada.

    F-086 (R15, D5): con lineas de horas que suman 0 y sin incidencia, '0'
    (no ''): asi la casilla es `mx-pick` con su fecha y el filtro por dia y
    el editor de F-049 la tratan como a las demas."""
    parts: list[str] = []
    if normal and extra:
        # Extra negativa: '8-1' (no '8+-1'); _fmt_h ya emite el signo.
        sep = "+" if extra > 0 else ""
        parts.append(f"{_fmt_h(normal)}{sep}{_fmt_h(extra)}")
    elif normal:
        parts.append(_fmt_h(normal))
    elif extra:
        parts.append(f"+{_fmt_h(extra)}" if extra > 0 else _fmt_h(extra))
    if inc_codes:
        uniq = sorted(set(c for c in inc_codes if c))
        if uniq:
            parts.append("/".join(uniq))
    if not parts and hay_lineas:
        return "0"
    return " ".join(parts)


#: F-072 (R32): la partida de una linea con marca de entrada es fija.
MOTIVO_PARTIDA_FIJA = "partida fija: cambia la entrada del parte"


class PartidaFijaError(CongeladoError):
    """F-072 (R32): cambiar la partida de una linea de una entrada de obra
    agrupada. La capa web lo traduce a 409, como toda `CongeladoError`."""

    def __init__(self) -> None:
        super().__init__(MOTIVO_PARTIDA_FIJA)


def es_de_entrada(reg: Any) -> bool:
    """F-072: la linea es de una entrada de obra agrupada (marca de entrada
    en `partida_match_method`, con obra y partida)."""
    return (reg.partida_match_method in MARCAS_ENTRADA
            and reg.obra_ide is not None and bool(reg.partida_ide))


def rotulo_entrada(reg: Any) -> tuple[str, str | None]:
    """F-072 (R24): `Postv-<partida>` / `<VAR>-<partida>` y la descripcion
    de la partida (o la de la obra si no la hay). El codigo de la obra VAR
    sale de la propia linea: no hace falta la configuracion."""
    return (codigo_entrada(reg.partida_match_method, reg.obra_codigo,
                           reg.partida_cod),
            reg.partida_res or reg.obra_nombre)


def obra_key_for_registro(reg: ParteRegistroOrm) -> str:
    """Clave estable y URL-safe para agrupar registros por obra. F-072
    (R23): una entrada de obra agrupada es `agr-<obra_ide>-<partida_ide>`."""
    if es_de_entrada(reg):
        return f"agr-{reg.obra_ide}-{int(reg.partida_ide)}"
    if reg.obra_ide is not None:
        return f"obr-{reg.obra_ide}"
    if reg.obra_codigo:
        return "cod-" + _norm(reg.obra_codigo).replace(" ", "_")
    nombre = _norm(reg.obra_nombre)
    if nombre:
        return "nom-" + nombre.replace(" ", "_")
    return "sin-obra"


def _obra_de(reg: ParteRegistroOrm) -> dict[str, Any]:
    """La obra de una linea tal como viaja a sv5."""
    return {"ide": reg.obra_ide, "codigo": reg.obra_codigo,
            "nombre": reg.obra_nombre}


def _incompatibilidades(
    regs: list[ParteRegistroOrm], incidencias: TablaIncidencias | None,
) -> dict[int, Incompatibilidad]:
    """F-025: el nivel de cada linea; vacio sin tabla (R23)."""
    if incidencias is None:
        return {}
    return detectar([_linea_dia(r) for r in regs], incidencias)


def _peor(actual: Incompatibilidad | None,
          nueva: Incompatibilidad | None) -> Incompatibilidad | None:
    """F-025 (R15): el peor de dos niveles (gana `bloqueo`)."""
    if actual is None or (nueva is not None
                          and nueva.nivel == NIVEL_BLOQUEO
                          and actual.nivel != NIVEL_BLOQUEO):
        return nueva
    return actual


def _excluida_detalle(reg: ParteRegistroOrm, estado: str,
                      motivo: str | None = None) -> dict[str, Any]:
    """F-022 (R26): una linea que la aprobacion deja fuera, y por que.

    F-025 (R9): las `incompatible` traen su `motivo` (el de la deteccion).
    """
    parte = reg.sigrid_parte_cod
    if motivo is None and estado == ESTADO_REGISTRADO:
        motivo = f"ya registrada en Sigrid (parte {parte or '?'}): no se reenvia"
    elif motivo is None:
        motivo = ("borrada en Sigrid: para reenviarla marca «Incluir las "
                  "borradas en Sigrid» o usa «Reaprobar»")
    return {
        "registro_id": reg.id,
        "fecha_int": int(reg.fecha_int or 0),
        "nombre": reg.empleado_nombre or reg.trabajador_nombre_leido,
        "obra_codigo": reg.obra_codigo,
        "horas": reg.horas,
        "hora_codigo": reg.hora_codigo,
        "estado": estado,
        "parte_cod": parte,
        "motivo": motivo,
    }


def _is_extra(reg: ParteRegistroOrm) -> bool:
    # Mismo criterio que el badge de la lista: es extra si el tipo es 'extra'
    # o el auxhor resuelto es extra (ext=1). NO depende de que hora_ext sea
    # exactamente 1 (puede quedar 0/None y el tipo seguir siendo 'extra').
    return (reg.tipo_hora or "") == "extra" or reg.hora_ext == 1


# ------------------------------------------------------------------ #
# CONGELACION (F-004). La decision vive en
# `application/services/congelacion.py`; aqui solo se lee el estado de la
# fila (documento aprobado + `sigrid_estado`) y se aplica DENTRO de la
# misma sesion que la mutacion: sin ventana entre comprobar y escribir.
#
# Ojo: `doc.registros` incluye las lineas en PAPELERA a proposito. Una
# linea borrada del portal puede seguir viva en Sigrid, y cambiar la
# fecha o la obra del parte propaga a TODAS.
# ------------------------------------------------------------------ #
def _motivo_congelado_reg(reg: ParteRegistroOrm) -> str | None:
    doc = reg.document
    return motivo_congelacion_linea(
        doc_aprobado=bool(doc is not None and doc.approved),
        sigrid_estado=reg.sigrid_estado,
    )


def _exigir_reg_editable(reg: ParteRegistroOrm) -> None:
    doc = reg.document
    exigir_linea_editable(
        doc_aprobado=bool(doc is not None and doc.approved),
        sigrid_estado=reg.sigrid_estado,
    )


def _estados_de_doc(doc: ParteDocumentOrm) -> list[str | None]:
    return [r.sigrid_estado for r in doc.registros]


def _motivo_congelado_doc(doc: ParteDocumentOrm) -> str | None:
    return motivo_congelacion_documento(
        aprobado=bool(doc.approved), estados_lineas=_estados_de_doc(doc),
    )


def _exigir_doc_editable(doc: ParteDocumentOrm) -> None:
    exigir_documento_editable(
        aprobado=bool(doc.approved), estados_lineas=_estados_de_doc(doc),
    )


def _parte_nuevo_en_espera(doc: ParteDocumentOrm) -> bool:
    """F-047 (R16, R17, DA3-B): el parte es NUEVO (pedido = su id, lo
    escribio sv3 al guardarlo), esta activo y sigue `pendiente`. El de un
    recalculo de sv4 (uuid4) no cuenta: F-046 «Aplicar» lo pide y registra
    sus lineas en la misma peticion."""
    return (bool(doc.is_active)
            and motivo_espera(doc.id, doc.recalculo_pedido_id) == MOTIVO_NUEVO
            and estado_seguimiento(
                doc.recalculo_pedido_id, doc.recalculo_terminado_id,
                doc.recalculo_pedido_at_utc, _ahora_utc()) == ESTADO_PENDIENTE)


def _exigir_sin_recalculo(doc: ParteDocumentOrm | None) -> None:
    """F-043 (R38): rechaza la edicion de un parte EN ESPERA.

    Mientras sv3 recalcula (estado `pendiente`), una edicion confirmada
    entre su lectura y su escritura se pisa (design §9 R-a). Va DETRAS de
    cada guarda de congelacion de F-004 (su motivo manda si los dos
    aplican) salvo en `update_parte_fecha`, y deshacer no la usa: los dos
    piden su propia pasada (DA11). `RecalculandoError` es un
    `CongeladoError`: el 409 y los `except` de F-004 la tratan igual.
    """
    if doc is None:
        return
    if estado_seguimiento(doc.recalculo_pedido_id, doc.recalculo_terminado_id,
                          doc.recalculo_pedido_at_utc,
                          _ahora_utc()) == ESTADO_PENDIENTE:
        raise RecalculandoError()


def _reg_de_celda(reg: ParteRegistroOrm, tipo: str) -> dict:
    """Linea tal como la ve el popup de la celda de la matriz (R15).

    `c` = 1 si esta congelada: el popup la pinta solo-lectura y, si TODAS
    lo estan, no ofrece ni guardar ni crear la extra. El flag lo calcula
    el servidor (misma funcion que la guarda), no el JS.
    """
    fila = {
        "id": reg.id, "t": tipo, "h": reg.horas or 0.0,
        "p": reg.partida_cod or reg.partida or None,
    }
    if _motivo_congelado_reg(reg) is not None:
        fila["c"] = 1
    if reg.extra_auto:
        # F-049 (R10): extra calculada por sv3 por exceso de jornada; el
        # popup la rotula «Extra (jornada)».
        fila["a"] = 1
    return fila


#: F-049: lo que una entrada `celda_edit` de deshacer guarda además de
#: `_REG_UNDO_FIELDS` (R25). Se restaura solo si viene en el snapshot, así
#: que deshacer cualquier otra acción no cambia (R28).
_REG_UNDO_MARCAS = ("horas_orig", "extra_auto")

#: F-049 (R21): campos del código de hora de una línea nueva de la celda.
CAMPOS_HORA = ("hora_ide", "hora_codigo", "hora_descripcion", "hora_ext",
               "hora_precio_coste", "hora_precio_nomina", "hora_match_method")

#: F-049 (R20): lo que una línea nueva de la celda clona de la plantilla.
_CAMPOS_CLON_CELDA = (
    "document_id", "fecha", "fecha_int", "categoria",
    "empleado_ide", "empleado_codigo", "empleado_nombre", "empleado_dni",
    "empleado_reside", "empleado_match_score", "empleado_match_method",
    "obra_ide", "obra_codigo", "obra_nombre",
    "partida", "partida_ide", "partida_cod", "partida_res",
    "partida_capitulo", "partida_match_method", "partida_match_score",
    "recurso_ide", "recurso_cif", "hora_candef", "recurso_precio_hora",
    "hmo_ide", "parte_estado",
)


#: F-072 (R31): lo que una linea nueva copia de su base de una entrada.
_CAMPOS_PARTIDA_ENTRADA = (
    "partida_ide", "partida_cod", "partida_res", "partida_capitulo",
    "partida_match_method", "partida_match_score",
)


def _poner_entrada(reg: ParteRegistroOrm, entrada: Any) -> None:
    """F-072 (R27, R30): la partida y la marca de la entrada en la linea."""
    reg.partida_ide = int(entrada.partida_ide)
    reg.partida_cod = entrada.partida_cod
    reg.partida_res = entrada.partida_res
    reg.partida_capitulo = entrada.partida_capitulo
    reg.partida_match_method = entrada.tipo
    reg.partida_match_score = 1.0


def _fecha_int_iso(fecha_iso: str) -> int:
    """`YYYY-MM-DD` -> `YYYYMMDD` (la ruta ya validó que es una fecha)."""
    return int(date.fromisoformat(fecha_iso).strftime("%Y%m%d"))


def _linea_celda(reg: ParteRegistroOrm) -> LineaCelda:
    """F-049: lo que el plan de la celda necesita de una línea."""
    return LineaCelda(
        id=reg.id, tipo=EXTRA if _is_extra(reg) else ORDINARIA,
        horas=reg.horas or 0.0,
        congelada=_motivo_congelado_reg(reg) is not None,
        extra_auto=bool(reg.extra_auto), con_orig=reg.horas_orig is not None,
        clave=(reg.document_id, reg.line_index, reg.empleado_line_no,
               reg.fecha_int),
        document_id=reg.document_id,
    )


def _snapshot_celda(reg: ParteRegistroOrm) -> dict:
    """F-049 (R25): el snapshot de siempre más las marcas y el documento."""
    snap = _reg_snapshot(reg)
    for f in _REG_UNDO_MARCAS:
        snap[f] = getattr(reg, f)
    snap["document_id"] = reg.document_id
    return snap


def _separar_congeladas(
    regs: list[ParteRegistroOrm],
) -> tuple[list[ParteRegistroOrm], int]:
    """(libres, nº congeladas) de una edicion MASIVA (R8/R9/R13).

    D5: estas herramientas tocan N filas. Abortarlas enteras por UNA
    congelada las volveria inservibles en cuanto hubiera un mes
    registrado; omitir en silencio ocultaria que la accion fue parcial.
    Se actualiza lo libre, se cuenta lo omitido y quien llama lo reporta.
    """
    libres = [r for r in regs if _motivo_congelado_reg(r) is None]
    return libres, len(regs) - len(libres)


def _documentos_de(regs) -> list[str]:
    """F-068 (design §4): los `document_id` de esas lineas, en orden de `id`
    de linea, sin repetir y sin vacios. Son los partes a los que casar,
    reasignar o deshacer un trabajador pide el recalculo de extras."""
    return list(dict.fromkeys(
        r.document_id for r in sorted(regs, key=lambda r: r.id)
        if r.document_id))


def _soltar_recurso(reg: ParteRegistroOrm) -> None:
    """F-023 (R42): al casar o reasignar el EMPLEADO de una linea, el
    recurso que tenia era el de la persona anterior. Se suelta todo lo que
    colgaba de el (reside de la ficha, recurso, cif, parte `hmo` y estado)
    y lo vuelven a resolver sv3 en su siguiente pasada y sv5 al registrar
    (DA8). Solo se llama sobre lineas NO congeladas."""
    reg.empleado_reside = None
    reg.recurso_ide = None
    reg.recurso_cif = None
    reg.hmo_ide = None
    reg.parte_estado = None


def _poner_trabajador(
    reg: ParteRegistroOrm, *, ide: int | None, codigo: str | None,
    nombre: str | None, dni: str | None, reside: int | None,
) -> None:
    """Escribe el trabajador elegido en una linea NO congelada.

    Suelta el recurso como F-023 (R42). F-035: con `reside` (el recurso
    elegido en el portal) lo deja como preferido para sv3; sin ficha
    (`ide` None) marca `recurso_manual`, que cuenta como casada (R13). Con
    ficha se quita esa marca si la tenia (ya casa por `empleado_ide`; otras
    marcas, como las de sv3, no se tocan). Sin `reside`, por lo demas igual
    que antes de F-035."""
    reg.empleado_ide = ide
    reg.empleado_codigo = codigo
    reg.empleado_nombre = nombre
    reg.empleado_dni = dni
    _soltar_recurso(reg)
    if ide is not None and reg.empleado_match_method == METODO_RECURSO_MANUAL:
        reg.empleado_match_method = None
    if reside is not None:
        reg.empleado_reside = reside
        if ide is None:
            reg.empleado_match_method = METODO_RECURSO_MANUAL


def _tiene_linea_registrada(doc: ParteDocumentOrm) -> bool:
    """R12: `sigrid_hmores_ide`/`sigrid_parte_cod` son la UNICA referencia
    local a la linea escrita en Sigrid; un hard-delete la borra para
    siempre. F-019 (R16): igual una linea publicada en dedicacion."""
    return any(vive_fuera(e) for e in _estados_de_doc(doc))


# ---- F-096: la accion que saca lineas del grupo anula su reparto ---- #
#: `resultado.anulado.accion` de cada ruta de R2.
ANULA_BORRAR_LINEA = "borrar_linea"
ANULA_BORRAR_PARTE = "borrar_parte"
ANULA_BORRAR_OBRA = "borrar_obra"
ANULA_BORRAR_TRABAJADOR = "borrar_trabajador"
ANULA_DESHACER_CELDA = "deshacer_celda"
ANULA_DESHACER_RECUPERAR = "deshacer_recuperar"
ANULA_DEFINITIVO_LINEA = "borrado_definitivo_linea"
ANULA_DEFINITIVO_PARTE = "borrado_definitivo_parte"


@dataclass(frozen=True)
class AnulacionReparto:
    """F-096 (R1, R10): lo que anulo una accion. `reparto_ids`, los
    repartos que paso a `obsoleto`; `documentos_restantes`, los partes que
    la accion NO toco y conservan lineas activas de esos grupos;
    `documentos_tocados`, los tocados que aun las conservan."""

    reparto_ids: tuple[int, ...] = ()
    documentos_restantes: tuple[str, ...] = ()
    documentos_tocados: tuple[str, ...] = ()

    def recalcular(self) -> dict:
        """R10 (D6 a): con seguimiento, los partes no tocados que quedan en
        el grupo; si no hay ninguno y queda alguno tocado, ese sin
        seguimiento (no deja en espera el parte en que se esta borrando);
        si no queda ninguno, nada."""
        seguidos = sorted(self.documentos_restantes)
        suelto = (None if seguidos or not self.documentos_tocados
                  else sorted(self.documentos_tocados)[0])
        return {"seguidos": seguidos, "suelto": suelto}


class ParteReviewRepository:
    def __init__(self, session_factory: SessionFactory) -> None:
        self._session_factory = session_factory

    def initialize(self) -> bool:
        """Crea lo que falte del esquema y lo completa (idempotente).

        Ejecuta el MISMO `ddl_complementario()` que sv3: es la misma base
        `partes`. Antes habia aqui ~80 lineas de DDL a mano que no cubrian
        `horas_orig` ni `extra_auto` (F-010).

        Devuelve `False` en vez de propagar (D6): el portal se levanta
        igual y ensena que las tablas no estan listas; el worker de sv3, en
        cambio, no debe procesar nada con el esquema roto.
        """
        try:
            Base.metadata.create_all(self._session_factory.engine)
            sentencias = ddl_complementario()
            with self._session_factory.engine.begin() as conn:
                for ddl in sentencias:
                    conn.execute(text(ddl))
            logger.info(
                "[parte-repo-sv4] esquema inicializado (%s sentencias "
                "complementarias).", len(sentencias),
            )
            return True
        except Exception:
            logger.exception("[parte-repo-sv4] create_all fallo (continua).")
            return False

    # ----------------------------------------------------------------- #
    # Listado por TRABAJADOR.
    # ----------------------------------------------------------------- #
    def list_workers(
        self,
        *,
        search: str | None = None,
        include_deleted: bool = False,
    ) -> list[WorkerRow]:
        with self._session_factory.create_session() as session:
            stmt = (
                select(ParteRegistroOrm)
                .join(ParteDocumentOrm)
                .where(ParteRegistroOrm.deleted_at_utc.is_(None))
                .options(selectinload(ParteRegistroOrm.document))
            )
            if not include_deleted:
                stmt = stmt.where(ParteDocumentOrm.is_active.is_(True))
            regs = list(session.execute(stmt).scalars().all())

        groups: dict[str, dict[str, Any]] = {}
        for reg in regs:
            key = worker_key_for_registro(reg)
            g = groups.get(key)
            if g is None:
                g = {
                    "worker_key": key,
                    "nombre": reg.empleado_nombre
                    or reg.trabajador_nombre_leido
                    or "(sin identificar)",
                    "codigo": reg.empleado_codigo,
                    "dni": reg.empleado_dni,
                    "categoria": reg.categoria,
                    "empleado_ide": reg.empleado_ide,
                    "matched": esta_casado(reg),
                    "docs": set(),
                    "num_registros": 0,
                    "horas_normales": 0.0,
                    "horas_extra": 0.0,
                    "num_incidencias": 0,
                    "lineas": [],
                }
                groups[key] = g
            g["docs"].add(reg.document_id)
            g["lineas"].append(reg)
            g["num_registros"] += 1
            if reg.es_incidencia:
                g["num_incidencias"] += 1
            elif _is_extra(reg):
                g["horas_extra"] += reg.horas or 0.0
            else:
                g["horas_normales"] += reg.horas or 0.0
            if not g["categoria"] and reg.categoria:
                g["categoria"] = reg.categoria

        # F-050 (R23, DA11): empresa de cada persona, con lo ya cargado.
        empresa_por_recurso = _empresa_por_recurso(regs)
        for g in groups.values():
            g["empresas"] = _empresas_de_lineas(g["lineas"], empresa_por_recurso)

        rows = [
            WorkerRow(
                worker_key=g["worker_key"],
                nombre=g["nombre"],
                codigo=g["codigo"],
                dni=g["dni"],
                categoria=g["categoria"],
                empleado_ide=g["empleado_ide"],
                matched=g["matched"],
                num_partes=len(g["docs"]),
                num_registros=g["num_registros"],
                horas_normales=round(g["horas_normales"], 2),
                horas_extra=round(g["horas_extra"], 2),
                num_incidencias=g["num_incidencias"],
                empresas=g["empresas"],
                empresa_texto=texto_empresas(g["empresas"]),
            )
            for g in groups.values()
        ]

        if search:
            needle = _norm(search)
            rows = [
                r for r in rows
                if needle in _norm(r.nombre)
                or needle in _norm(r.dni)
                or needle in _norm(r.codigo)
            ]
        # F-050 (R26): los homonimos, por menor empresa; sin empresa, detras.
        rows.sort(key=lambda r: (
            0 if r.matched else 1, _norm(r.nombre),
            r.empresas[0] if r.empresas else 10**9,
        ))
        return rows

    def get_worker(
        self, worker_key: str, *,
        incidencias: TablaIncidencias | None = None,
    ) -> WorkerDetail | None:
        """Lineas activas del trabajador. F-025 (R17, R18): con
        `incidencias`, cada linea lleva el nivel de su dia-trabajador,
        calculado sobre TODAS las lineas activas (cruza obras)."""
        with self._session_factory.create_session() as session:
            stmt = (
                select(ParteRegistroOrm)
                .join(ParteDocumentOrm)
                .where(ParteRegistroOrm.deleted_at_utc.is_(None))
                .options(selectinload(ParteRegistroOrm.document))
                .where(ParteDocumentOrm.is_active.is_(True))
            )
            todas = list(session.execute(stmt).scalars().all())
            regs = [
                r for r in todas
                if worker_key_for_registro(r) == worker_key
            ]
        incompat = _incompatibilidades(todas, incidencias)

        if not regs:
            return None

        head = regs[0]
        detail = WorkerDetail(
            worker_key=worker_key,
            nombre=head.empleado_nombre or head.trabajador_nombre_leido
            or "(sin identificar)",
            codigo=head.empleado_codigo,
            dni=head.empleado_dni,
            empleado_ide=head.empleado_ide,
            matched=esta_casado(head),
            horas_normales=0.0,
            horas_extra=0.0,
            num_incidencias=0,
        )
        regs.sort(key=lambda r: (r.fecha_int or 0, r.line_index))
        # F-050 (R19): la ficha es la de su linea mas reciente que la tenga
        # (con la clave `rec-` puede haber lineas sin ficha).
        detail.empleado_ide = next(
            (r.empleado_ide for r in reversed(regs)
             if r.empleado_ide is not None), None)
        # F-050 (R24, DA11): su empresa, con las lineas ya cargadas.
        detail.empresas = _empresas_de_lineas(regs, _empresa_por_recurso(todas))
        detail.empresa_texto = texto_empresas(detail.empresas)
        for reg in regs:
            if reg.es_incidencia:
                detail.num_incidencias += 1
            elif _is_extra(reg):
                detail.horas_extra += reg.horas or 0.0
            else:
                detail.horas_normales += reg.horas or 0.0
            detail.registros.append(
                _registro_view(reg, incompat.get(reg.id)))
        detail.horas_normales = round(detail.horas_normales, 2)
        detail.horas_extra = round(detail.horas_extra, 2)
        return detail

    def clave_actual_de_clave_antigua(self, clave: str) -> str | None:
        """F-050 (R14, R15): a donde redirigir un enlace `nom-…` o `emp-{E}`
        de antes de F-050 que ya no tiene lineas.

        Toma las lineas activas que con la regla anterior (ficha ⇒ `emp-`;
        si no, leido ⇒ `nom-`) daban `clave`. Si hoy tienen todas una misma
        clave distinta, la devuelve; si no hay ninguna o dan varias, None."""
        if not clave.startswith(("nom-", "emp-")):
            return None
        with self._session_factory.create_session() as session:
            activas = session.execute(
                select(ParteRegistroOrm)
                .join(ParteDocumentOrm)
                .where(ParteRegistroOrm.deleted_at_utc.is_(None))
                .where(ParteDocumentOrm.is_active.is_(True))
            ).scalars().all()
            actuales = {
                worker_key_for_registro(r) for r in activas
                if _clave_trabajador(
                    casada=False, empleado_ide=r.empleado_ide, recurso=None,
                    nombre_leido=r.trabajador_nombre_leido) == clave
            }
        if len(actuales) == 1 and clave not in actuales:
            return actuales.pop()
        return None

    # ----------------------------------------------------------------- #
    # Vista por OBRA.
    # ----------------------------------------------------------------- #
    def list_obras(
        self,
        *,
        search: str | None = None,
        sin_extra_resolver: Callable[[set[int]], set[int]] | None = None,
    ) -> list[ObraRow]:
        with self._session_factory.create_session() as session:
            stmt = (
                select(ParteRegistroOrm)
                .join(ParteDocumentOrm)
                .where(ParteRegistroOrm.deleted_at_utc.is_(None))
                .options(selectinload(ParteRegistroOrm.document))
                .where(ParteDocumentOrm.is_active.is_(True))
            )
            regs = list(session.execute(stmt).scalars().all())

        # Trabajadores SIN codigo de hora extra (por DNI): sus horas no
        # suman en la lista.
        dnis_sin_extra: set[str] = set()
        if sin_extra_resolver is not None:
            _trab = [
                {"dni": r.empleado_dni or r.recurso_cif,
                 "recurso_ide": r.recurso_ide}
                for r in regs
            ]
            if _trab:
                dnis_sin_extra = sin_extra_resolver(_trab) or set()

        def _dni_norm(v):
            return (v or "").replace("-", "").replace(" ", "").upper()

        # F-033 (R4): empresa de cada recurso, deducida de los partes con
        # empresa donde aparece (cualquier obra). Sin consulta nueva.
        empresa_por_recurso = _empresa_por_recurso(regs)

        groups: dict[str, dict[str, Any]] = {}
        for reg in regs:
            key = obra_key_for_registro(reg)
            g = groups.get(key)
            if g is None:
                codigo, nombre = (rotulo_entrada(reg) if es_de_entrada(reg)
                                  else (reg.obra_codigo, reg.obra_nombre))
                g = {
                    "obra_key": key,
                    "obra_codigo": codigo,
                    "obra_nombre": nombre,
                    "obra_ide": reg.obra_ide,
                    "trabajadores": set(),
                    "docs": set(),
                    "num_registros": 0,
                    "horas_normales": 0.0,
                    "horas_extra": 0.0,
                    "num_incidencias": 0,
                    "empresas_doc": set(),
                    "recursos": set(),
                }
                groups[key] = g
            g["trabajadores"].add(worker_key_for_registro(reg))
            g["docs"].add(reg.document_id)
            g["empresas_doc"].add(reg.document.empresa)
            g["recursos"].add(reg.recurso_ide)
            g["num_registros"] += 1
            if reg.es_incidencia:
                g["num_incidencias"] += 1
            elif _dni_norm(reg.empleado_dni or reg.recurso_cif) in dnis_sin_extra:
                pass  # trabajador SIN codigo de hora extra: no suma horas
            elif _is_extra(reg):
                g["horas_extra"] += reg.horas or 0.0
            else:
                g["horas_normales"] += reg.horas or 0.0
            if not g["obra_codigo"] and reg.obra_codigo:
                g["obra_codigo"] = reg.obra_codigo
            if not g["obra_nombre"] and reg.obra_nombre:
                g["obra_nombre"] = reg.obra_nombre

        rows: list[ObraRow] = []
        for g in groups.values():
            empresas = empresas_de_fila(
                g["empresas_doc"], g["recursos"], empresa_por_recurso)
            rows.append(ObraRow(
                obra_key=g["obra_key"],
                obra_codigo=g["obra_codigo"],
                obra_nombre=g["obra_nombre"],
                obra_ide=g["obra_ide"],
                num_trabajadores=len(g["trabajadores"]),
                num_partes=len(g["docs"]),
                num_registros=g["num_registros"],
                horas_normales=round(g["horas_normales"], 2),
                horas_extra=round(g["horas_extra"], 2),
                num_incidencias=g["num_incidencias"],
                empresas=empresas,
                empresa_texto=texto_empresas(empresas),
            ))
        if search:
            needle = _norm(search)
            rows = [
                r for r in rows
                if needle in _norm(r.obra_codigo)
                or needle in _norm(r.obra_nombre)
            ]
        # F-033 (R7): las gemelas (mismo codigo y nombre) por menor
        # empresa; las de sin empresa, detras.
        rows.sort(key=lambda r: (
            _norm(r.obra_codigo) or "~",
            _norm(r.obra_nombre),
            r.empresas[0] if r.empresas else 10**9,
        ))
        return rows

    def get_obra(
        self,
        obra_key: str,
        *,
        period_key: str | None = None,
        mode: str = "nomina",
        holiday_name_de: Callable[
            [str | None], Callable[[date], str | None]] | None = None,
        sin_extra_resolver: Callable[[set[int]], set[int]] | None = None,
        incidencias: TablaIncidencias | None = None,
    ) -> ObraDetail | None:
        """Matriz y lineas de una obra. F-025 (R15, R17, R18): con
        `incidencias`, celdas y lineas llevan el nivel de su
        dia-trabajador, calculado sobre TODAS las lineas activas, tambien
        las de otras obras (ya se cargan antes de filtrar).

        F-032 (R26): `holiday_name_de(dni)` da el resolutor de festivos
        del DNI de cada fila (se pide UNA vez por fila; `None` para la
        fila sin DNI, que usa el respaldo). Sin el, nada es festivo."""
        with self._session_factory.create_session() as session:
            stmt = (
                select(ParteRegistroOrm)
                .join(ParteDocumentOrm)
                .where(ParteRegistroOrm.deleted_at_utc.is_(None))
                .options(selectinload(ParteRegistroOrm.document))
                .where(ParteDocumentOrm.is_active.is_(True))
            )
            todas = list(session.execute(stmt).scalars().all())
            regs = [
                r for r in todas
                if obra_key_for_registro(r) == obra_key
            ]
            if not regs:
                return None
            incompat = _incompatibilidades(todas, incidencias)

            head = next(
                (r for r in regs if r.obra_codigo or r.obra_nombre), regs[0]
            )
            obra_codigo = head.obra_codigo
            obra_nombre = head.obra_nombre
            obra_ide = head.obra_ide
            if es_de_entrada(head):     # F-072 (R24)
                obra_codigo, obra_nombre = rotulo_entrada(head)

            period_options = build_period_options([r.fecha for r in regs], mode)
            selected = parse_period_key(period_key)
            if selected is None and period_options:
                selected = parse_period_key(period_options[0].key)

            views = [_registro_view(r, incompat.get(r.id)) for r in regs]

        if selected is None:
            # Sin fechas validas: sin matriz, registros sueltos.
            return ObraDetail(
                obra_key=obra_key, obra_codigo=obra_codigo,
                obra_nombre=obra_nombre, obra_ide=obra_ide, mode=mode,
                period_key=None, period_label=None, range_label=None,
                period_options=period_options, days=[], rows=[], col_totals=[],
                total_normal=0.0, total_extra=0.0, total_incidencias=0,
                registros=sorted(
                    views, key=lambda v: ((v.fecha or ""), v.trabajador_nombre or "")
                ),
            )

        y, m = selected
        start, end = period_bounds(y, m, mode)

        # Columnas = dias del periodo (16->15).
        days: list[ObraDayCol] = []
        d = start
        while d <= end:
            days.append(ObraDayCol(
                date_iso=d.isoformat(), day=d.day,
                is_weekend=d.weekday() >= 5,
            ))
            d += timedelta(days=1)
        day_index = {dc.date_iso: i for i, dc in enumerate(days)}

        def in_period(iso: str | None) -> bool:
            return bool(iso) and iso in day_index

        # Filtra registros del periodo y agrega por (trabajador, dia).
        period_views = [v for v in views if in_period(v.fecha)]
        # agg[worker_key] = {nombre, matched, days: {iso: {normal,extra,inc:set}}}
        agg: dict[str, dict[str, Any]] = {}
        for reg in regs:
            if not in_period(reg.fecha):
                continue
            wk = worker_key_for_registro(reg)
            w = agg.get(wk)
            if w is None:
                w = {
                    "nombre": reg.empleado_nombre or reg.trabajador_nombre_leido
                    or "(sin identificar)",
                    "matched": esta_casado(reg),
                    "days": {},
                    "categoria": None,
                    "recurso_ide": None,
                    "dni": None,
                }
                agg[wk] = w
            if w["categoria"] is None and reg.categoria:
                w["categoria"] = reg.categoria
            if w["recurso_ide"] is None and reg.recurso_ide:
                w["recurso_ide"] = reg.recurso_ide
            if w["dni"] is None:
                # DNI del empleado casado, o el CIF del recurso (suele ser
                # el DNI); ancla fiable para resolver la hora extra.
                w["dni"] = reg.empleado_dni or reg.recurso_cif
            slot = w["days"].setdefault(
                reg.fecha, {"normal": 0.0, "extra": 0.0, "inc": [],
                           "doc": None, "pdf": False, "es_futuro": False,
                           "n_ids": [], "e_ids": [], "regs": [],
                           "incompat": None}
            )
            # F-025 (R15): la celda toma el peor nivel de sus lineas.
            slot["incompat"] = _peor(slot["incompat"], incompat.get(reg.id))
            if slot["doc"] is None:
                slot["doc"] = reg.document_id
                slot["pdf"] = bool(
                    reg.document is not None
                    and reg.document.sharepoint_drive_id
                    and reg.document.sharepoint_item_id
                )
                slot["es_futuro"] = _doc_es_futuro(reg.document)
            if reg.es_incidencia:
                if reg.incidencia_codigo:
                    slot["inc"].append(reg.incidencia_codigo)
            elif _is_extra(reg):
                slot["extra"] += reg.horas or 0.0
                slot["e_ids"].append(reg.id)
                slot["regs"].append(_reg_de_celda(reg, "e"))
            else:
                slot["normal"] += reg.horas or 0.0
                slot["n_ids"].append(reg.id)
                slot["regs"].append(_reg_de_celda(reg, "n"))

        # Trabajadores SIN codigo de hora extra en Sigrid (fuente: reshor).
        # Sus horas (ordinarias Y extras) NO cuentan en los totales. La
        # resolucion se hace por DNI (ancla fiable) con respaldo del
        # recurso_ide; el resolver devuelve el conjunto de DNIs sin extra.
        trabajadores = [
            {"dni": w.get("dni"), "recurso_ide": w.get("recurso_ide")}
            for w in agg.values()
        ]
        dnis_sin_extra: set[str] = set()
        if sin_extra_resolver is not None and trabajadores:
            dnis_sin_extra = sin_extra_resolver(trabajadores) or set()

        def _sin_extra(w) -> bool:
            d = (w.get("dni") or "").replace("-", "").replace(" ", "").upper()
            return bool(d) and d in dnis_sin_extra

        col_n = [0.0] * len(days)
        col_e = [0.0] * len(days)
        col_future = [False] * len(days)
        total_n = total_e = 0.0
        total_inc = 0
        rows: list[ObraMatrixRow] = []
        for wk, w in agg.items():
            tiene_extra = not _sin_extra(w)
            cells: list[ObraMatrixCell] = []
            row_n = row_e = 0.0
            festivo_de = (holiday_name_de(w.get("dni"))
                          if holiday_name_de else None)
            for dc in days:
                hn = (festivo_de(date.fromisoformat(dc.date_iso))
                      if festivo_de else None)
                slot = w["days"].get(dc.date_iso)
                if slot is None:
                    cells.append(ObraMatrixCell(
                        date_iso=dc.date_iso, label="", normal=0.0, extra=0.0,
                        has_inc=False, is_weekend=dc.is_weekend,
                        is_holiday=bool(hn), holiday_name=hn,
                    ))
                    continue
                n = float(slot["normal"]); e = float(slot["extra"])
                inc = slot["inc"]
                fut = bool(slot.get("es_futuro"))
                n_ids = slot.get("n_ids") or []
                e_ids = slot.get("e_ids") or []
                nivel_celda = slot.get("incompat")
                cells.append(ObraMatrixCell(
                    date_iso=dc.date_iso,
                    label=_cell_label(n, e, inc,
                                      hay_lineas=bool(n_ids or e_ids)),
                    normal=n, extra=e, has_inc=bool(inc),
                    is_weekend=dc.is_weekend, is_holiday=bool(hn),
                    holiday_name=hn,
                    document_id=slot.get("doc"), tiene_pdf=bool(slot.get("pdf")),
                    es_futuro=fut,
                    edit_normal_id=n_ids[0] if len(n_ids) == 1 else None,
                    edit_extra_id=e_ids[0] if len(e_ids) == 1 else None,
                    normal_multi=len(n_ids) > 1,
                    extra_multi=len(e_ids) > 1,
                    regs=sorted(
                        slot.get("regs") or [],
                        key=lambda x: (0 if x["t"] == "n" else 1, x["id"]),
                    ),
                    incompat_nivel=(nivel_celda.nivel
                                    if nivel_celda else None),
                    incompat_motivo=(nivel_celda.motivo
                                     if nivel_celda else None),
                ))
                idx = day_index[dc.date_iso]
                if tiene_extra:
                    col_n[idx] += n; col_e[idx] += e
                    total_n += n; total_e += e
                if fut:
                    col_future[idx] = True
                row_n += n; row_e += e
                total_inc += len(inc)
            rows.append(ObraMatrixRow(
                worker_key=wk, nombre=w["nombre"], matched=w["matched"],
                cells=cells, total_normal=round(row_n, 2),
                total_extra=round(row_e, 2),
                categoria=w.get("categoria"),
                recurso_ide=w.get("recurso_ide"),
                tiene_extra=tiene_extra,
                dni=w.get("dni"),
            ))
        rows.sort(key=lambda r: (0 if r.matched else 1, _norm(r.nombre)))

        for i, dc in enumerate(days):
            dc.es_futuro = col_future[i]

        col_totals = [
            ObraColTotal(date_iso=days[i].date_iso,
                         normal=round(col_n[i], 2), extra=round(col_e[i], 2))
            for i in range(len(days))
        ]

        opt = next((o for o in period_options if o.key == f"{y:04d}-{m:02d}"), None)
        period_label = opt.label if opt else f"{y:04d}-{m:02d}"
        range_label = (
            f"{start.day:02d}/{start.month:02d} – {end.day:02d}/{end.month:02d}"
        )

        return ObraDetail(
            obra_key=obra_key, obra_codigo=obra_codigo, obra_nombre=obra_nombre,
            obra_ide=obra_ide, mode=mode, period_key=f"{y:04d}-{m:02d}",
            period_label=period_label, range_label=range_label,
            period_options=period_options, days=days, rows=rows,
            col_totals=col_totals, total_normal=round(total_n, 2),
            total_extra=round(total_e, 2), total_incidencias=total_inc,
            registros=sorted(
                period_views,
                key=lambda v: ((v.fecha or ""), v.trabajador_nombre or "")
            ),
        )

    # ----------------------------------------------------------------- #
    # Listado por PARTE DIARIO.
    # ----------------------------------------------------------------- #
    def list_partes(
        self,
        *,
        search: str | None = None,
        only_pending: bool = False,
        include_deleted: bool = False,
    ) -> list[ParteRow]:
        with self._session_factory.create_session() as session:
            stmt = select(ParteDocumentOrm).options(
                selectinload(ParteDocumentOrm.registros)
            )
            if not include_deleted:
                stmt = stmt.where(ParteDocumentOrm.is_active.is_(True))
            docs = list(session.execute(stmt).scalars().all())

        rows: list[ParteRow] = []
        for doc in docs:
            # F-061 (R13): solo cuentan las lineas vivas (semantica 3).
            vivas = [r for r in doc.registros if not r.deleted_at_utc]
            # F-050 (R7): claves de trabajador distintas del parte.
            empleados = {worker_key_for_registro(r) for r in vivas}
            horas_n = sum(
                (r.horas or 0.0) for r in vivas
                if not r.es_incidencia and not _is_extra(r)
            )
            horas_e = sum(
                (r.horas or 0.0) for r in vivas
                if not r.es_incidencia and _is_extra(r)
            )
            rows.append(
                ParteRow(
                    document_id=doc.id,
                    fecha=doc.fecha,
                    obra_codigo=doc.obra_codigo or doc.obra_numero_leido,
                    obra_nombre=doc.obra_nombre or doc.obra_nombre_leido,
                    encargado_nombre=doc.encargado_nombre,
                    num_empleados=len(empleados),
                    num_registros=len(vivas),
                    horas_normales=round(horas_n, 2),
                    horas_extra=round(horas_e, 2),
                    firmado=doc.firmado,
                    firmante_rol=doc.firmante_rol,
                    review_required=doc.review_required,
                    approved=doc.approved,
                    es_futuro=_doc_es_futuro(doc),
                    sin_lineas=not vivas,
                )
            )

        if only_pending:
            rows = [r for r in rows if not r.approved]
        if search:
            needle = _norm(search)
            rows = [
                r for r in rows
                if needle in _norm(r.obra_codigo)
                or needle in _norm(r.obra_nombre)
                or needle in _norm(r.encargado_nombre)
                or needle in _norm(r.fecha)
            ]
        rows.sort(key=lambda r: (r.fecha or ""), reverse=True)
        return rows

    def get_parte(self, document_id: str) -> ParteDetail | None:
        with self._session_factory.create_session() as session:
            stmt = (
                select(ParteDocumentOrm)
                .options(selectinload(ParteDocumentOrm.registros))
                .where(ParteDocumentOrm.id == document_id)
            )
            doc = session.execute(stmt).scalar_one_or_none()
            if doc is None or not doc.is_active:
                return None

            detail = ParteDetail(
                document_id=doc.id,
                fecha=doc.fecha,
                fecha_int=doc.fecha_int,
                obra_ide=doc.obra_ide,
                obra_codigo=doc.obra_codigo,
                obra_nombre=doc.obra_nombre or doc.obra_nombre_leido,
                obra_numero_leido=doc.obra_numero_leido,
                encargado_nombre=doc.encargado_nombre,
                jefe_obra_nombre=doc.jefe_obra_nombre,
                firmado=doc.firmado,
                firma_encargado=doc.firma_encargado,
                firma_jefe_obra=doc.firma_jefe_obra,
                firma_administracion=doc.firma_administracion,
                firmante_rol=doc.firmante_rol,
                firmante_nombre=doc.firmante_nombre,
                review_required=doc.review_required,
                approved=doc.approved,
                approved_by=doc.approved_by,
                source_filename=doc.source_filename,
                sharepoint_url=doc.sharepoint_url,
                es_futuro=_doc_es_futuro(doc),
                congelado_doc=_motivo_congelado_doc(doc),   # F-004 R17
            )

            # Agrupar registros por trabajador (F-050 R6): la clave unica;
            # las `sin-trabajador`, por su fila del papel.
            by_emp: dict[Any, ParteEmpleadoView] = {}
            order: list[Any] = []
            for reg in sorted(
                doc.registros, key=lambda r: (r.empleado_line_no or 0, r.line_index)
            ):
                if reg.deleted_at_utc:
                    continue  # linea en papelera
                key: Any = worker_key_for_registro(reg)
                if key == "sin-trabajador":
                    key = (key, reg.empleado_line_no)
                if key not in by_emp:
                    by_emp[key] = ParteEmpleadoView(
                        nombre_leido=reg.trabajador_nombre_leido,
                        categoria=reg.categoria,
                        empleado_ide=reg.empleado_ide,
                        empleado_nombre=reg.empleado_nombre,
                        matched=esta_casado(reg),
                    )
                    order.append(key)
                by_emp[key].registros.append(_registro_view(reg))
            detail.empleados = [by_emp[k] for k in order]
            return detail

    # ----------------------------------------------------------------- #
    # F-043: alcance del parte y seguimiento del recalculo (solo lectura).
    # ----------------------------------------------------------------- #
    def alcance_parte(self, document_id: str) -> dict | None:
        """Trabajadores y lineas ACTIVAS del parte (R2); None si no existe
        o esta en papelera (R3). No escribe nada (R4)."""
        with self._session_factory.create_session() as session:
            doc = session.execute(
                select(ParteDocumentOrm)
                .options(selectinload(ParteDocumentOrm.registros))
                .where(ParteDocumentOrm.id == document_id)
            ).scalar_one_or_none()
            if doc is None or not doc.is_active:
                return None
            activas = [r for r in doc.registros if r.deleted_at_utc is None]
            return {
                "document_id": doc.id,
                "fecha": doc.fecha,
                "trabajadores": len({worker_key_for_registro(r)
                                     for r in activas}),
                "lineas": len(activas),
            }

    def estados_recalculo(self, ids: list[str]) -> dict[str, dict]:
        """Estado del seguimiento de cada documento (R17), en UNA consulta.

        Un id desconocido o de un parte en papelera da `no_existe`.
        """
        if not ids:
            return {}
        with self._session_factory.create_session() as session:
            filas = session.execute(
                select(ParteDocumentOrm.id, ParteDocumentOrm.is_active,
                       ParteDocumentOrm.recalculo_pedido_id,
                       ParteDocumentOrm.recalculo_pedido_at_utc,
                       ParteDocumentOrm.recalculo_terminado_id,
                       ParteDocumentOrm.recalculo_terminado_at_utc)
                .where(ParteDocumentOrm.id.in_(ids))
            ).all()
        por_id = {f.id: f for f in filas if f.is_active}
        ahora = _ahora_utc()
        estados: dict[str, dict] = {}
        for doc_id in ids:
            fila = por_id.get(doc_id)
            if fila is None:
                estados[doc_id] = {"estado": ESTADO_NO_EXISTE,
                                   "pedido_at_utc": None,
                                   "terminado_at_utc": None}
                continue
            estados[doc_id] = {
                "estado": estado_seguimiento(
                    fila.recalculo_pedido_id, fila.recalculo_terminado_id,
                    fila.recalculo_pedido_at_utc, ahora),
                "pedido_at_utc": fila.recalculo_pedido_at_utc,
                "terminado_at_utc": fila.recalculo_terminado_at_utc,
            }
        return estados

    def motivos_espera(self, ids) -> dict[str, str]:
        """F-047 (R12): `{id: motivo}` de los documentos ACTIVOS en espera
        (`pendiente`), en UNA consulta. Con `ids`, de entre ellos (ignora
        None y repetidos; vacio => `{}` sin consultar); con None, de toda la
        base, filtrando en ella a los activos con pedido sin terminar."""
        stmt = select(ParteDocumentOrm.id, ParteDocumentOrm.is_active,
                      ParteDocumentOrm.recalculo_pedido_id,
                      ParteDocumentOrm.recalculo_pedido_at_utc,
                      ParteDocumentOrm.recalculo_terminado_id)
        if ids is None:
            stmt = stmt.where(
                ParteDocumentOrm.is_active.is_(True),
                ParteDocumentOrm.recalculo_pedido_id.is_not(None),
                or_(ParteDocumentOrm.recalculo_terminado_id.is_(None),
                    ParteDocumentOrm.recalculo_terminado_id
                    != ParteDocumentOrm.recalculo_pedido_id))
        else:
            unicos = list(dict.fromkeys(i for i in ids if i))
            if not unicos:
                return {}
            stmt = stmt.where(ParteDocumentOrm.id.in_(unicos))
        with self._session_factory.create_session() as session:
            filas = session.execute(stmt).all()
        ahora = _ahora_utc()
        return {f.id: motivo_espera(f.id, f.recalculo_pedido_id)
                for f in filas
                if f.is_active and estado_seguimiento(
                    f.recalculo_pedido_id, f.recalculo_terminado_id,
                    f.recalculo_pedido_at_utc, ahora) == ESTADO_PENDIENTE}

    def marcar_recalculo_pedido(self, document_id: str, *, peticion_id: str,
                                ahora_utc: datetime | None = None) -> bool:
        """R12: anota en el documento el recalculo que sv4 va a pedir.

        Se confirma ANTES de publicar: sv3 lee este id antes de su pasada
        y lo copia a `recalculo_terminado_id` al acabar. Sin guarda de
        congelacion ni `undo_log`: no es una edicion del usuario, es
        seguimiento. `ahora_utc` por defecto es el reloj del modulo (el
        mismo con el que se decide el estado). True si toco el documento.
        """
        ahora = ahora_utc or _ahora_utc()
        with self._session_factory.create_session() as session:
            resultado = session.execute(
                update(ParteDocumentOrm)
                .where(ParteDocumentOrm.id == document_id)
                .values(recalculo_pedido_id=peticion_id,
                        recalculo_pedido_at_utc=ahora.isoformat())
                .execution_options(synchronize_session=False))
            session.commit()
            return resultado.rowcount == 1

    def anular_recalculo_pedido(self, document_id: str, *,
                                peticion_id: str) -> None:
        """R13: si publicar fallo, quita la marca SOLO si sigue siendo
        `peticion_id` (otra peticion posterior pudo escribir la suya)."""
        with self._session_factory.create_session() as session:
            session.execute(
                update(ParteDocumentOrm)
                .where(ParteDocumentOrm.id == document_id,
                       ParteDocumentOrm.recalculo_pedido_id == peticion_id)
                .values(recalculo_pedido_id=None,
                        recalculo_pedido_at_utc=None)
                .execution_options(synchronize_session=False))
            session.commit()

    def documentos_en_espera(self, ids) -> set[str]:
        """Los documentos `pendiente` de entre `ids` (R37): las vistas los
        pintan en espera. Ignora None y repetidos."""
        unicos = list(dict.fromkeys(i for i in ids if i))
        return {doc_id for doc_id, e in self.estados_recalculo(unicos).items()
                if e["estado"] == ESTADO_PENDIENTE}

    # ----------------------------------------------------------------- #
    # Edicion de registros.
    # ----------------------------------------------------------------- #
    def crear_extra_desde(
        self,
        *,
        registro_id: int,
        horas: float,
        hora: dict | None = None,
    ) -> int | None:
        """Crea una linea EXTRA nueva clonando el contexto (parte, dia,
        trabajador, obra, recurso) de un registro ORDINARIO existente.

        Para el editor de celda de la matriz cuando el (trabajador, dia)
        no tiene aun linea extra. ``hora`` (opcional) trae el codigo de
        hora EXTRA del recurso resuelto contra reshor; si no llega, la
        linea queda sin codigo y se asigna en la vista de lineas. No es
        deshacible con Undo: se elimina con el aspa de la linea."""
        with self._session_factory.create_session() as session:
            base = session.get(ParteRegistroOrm, registro_id)
            if base is None or base.es_incidencia:
                return None
            # F-004 R5: un parte aprobado no cambia de contenido, tampoco
            # por adicion. Se aplica la misma matriz que a la edicion (no
            # solo `approved`): la vista pinta la celda congelada con esa
            # decision y el popup no ofrece crear extra, asi que el
            # servidor tiene que decir lo mismo.
            _exigir_reg_editable(base)
            _exigir_sin_recalculo(base.document)   # F-043 R38
            h = hora or {}
            nuevo = ParteRegistroOrm(
                document_id=base.document_id,
                line_index=base.line_index,
                empleado_line_no=base.empleado_line_no,
                categoria=base.categoria,
                trabajador_nombre_leido=base.trabajador_nombre_leido,
                empleado_ide=base.empleado_ide,
                empleado_codigo=base.empleado_codigo,
                empleado_nombre=base.empleado_nombre,
                empleado_dni=base.empleado_dni,
                empleado_reside=base.empleado_reside,
                empleado_match_score=base.empleado_match_score,
                empleado_match_method=base.empleado_match_method,
                fecha=base.fecha,
                fecha_int=base.fecha_int,
                obra_codigo=base.obra_codigo,
                obra_nombre=base.obra_nombre,
                obra_ide=base.obra_ide,
                tipo_hora="extra",
                es_incidencia=False,
                horas=horas,
                hora_ide=h.get("ide"),
                hora_codigo=h.get("cod"),
                hora_descripcion=h.get("res"),
                hora_ext=1 if h else None,
                hora_candef=base.hora_candef,
                hora_precio_coste=h.get("pre"),
                hora_match_method="manual" if h else None,
                recurso_ide=base.recurso_ide,
                recurso_cif=base.recurso_cif,
                hmo_ide=base.hmo_ide,
                parte_estado=base.parte_estado,
            )
            if es_de_entrada(base):     # F-072 (R31): partida y marca
                for campo in _CAMPOS_PARTIDA_ENTRADA:
                    setattr(nuevo, campo, getattr(base, campo))
            session.add(nuevo)
            session.commit()
            logger.info(
                "[repo] extra creada id=%s desde registro=%s horas=%s cod=%s",
                nuevo.id, registro_id, horas, h.get("cod"),
            )
            return nuevo.id

    # ----------------------------------------------------------------- #
    # F-049: editor de celda de la matriz de obra (guardar entero, con
    # CAS, deshacer y pedido de recálculo compartido).
    # ----------------------------------------------------------------- #
    @staticmethod
    def _celda(session, obra_key: str, worker_key: str,
               fecha_int: int) -> list[ParteRegistroOrm]:
        """Las líneas de horas de la celda (glosario): no incidencia,
        fuera de la papelera, de parte activo, de esa fecha (SQL) y con
        esas claves de obra y de trabajador (Python, las de las vistas)."""
        regs = session.execute(
            select(ParteRegistroOrm)
            .join(ParteDocumentOrm)
            .where(ParteDocumentOrm.is_active.is_(True))
            .where(ParteRegistroOrm.deleted_at_utc.is_(None))
            .where(ParteRegistroOrm.fecha_int == fecha_int)
            .options(selectinload(ParteRegistroOrm.document))
            .order_by(ParteRegistroOrm.id)).scalars().all()
        return [r for r in regs
                if not r.es_incidencia
                and obra_key_for_registro(r) == obra_key
                and worker_key_for_registro(r) == worker_key]

    def _afectadas(self, session, celda) -> list[dict]:
        """R38: un elemento por documento con líneas de horas activas del
        grupo del día de la celda (`_claves_de`: recurso y fecha) que no
        son de la celda; nunca de otro día ni de otro recurso. `congelada`
        si alguna de esas líneas lo está. Sin recurso en la celda, []."""
        claves = self._claves_de(celda)
        if not claves:
            return []
        de_la_celda = {r.id for r in celda}
        regs = session.execute(
            select(ParteRegistroOrm)
            .join(ParteDocumentOrm)
            .where(ParteDocumentOrm.is_active.is_(True))
            .where(ParteRegistroOrm.deleted_at_utc.is_(None))
            .where(ParteRegistroOrm.recurso_ide.in_(
                sorted({c[0] for c in claves})))
            .where(ParteRegistroOrm.fecha_int.in_(
                sorted({c[1] for c in claves})))
            .options(selectinload(ParteRegistroOrm.document))
            .order_by(ParteRegistroOrm.id)).scalars().all()
        por_doc: dict[str, dict] = {}
        for reg in regs:
            if (reg.es_incidencia or reg.id in de_la_celda
                    or (reg.recurso_ide, reg.fecha_int) not in claves):
                continue
            fila = por_doc.setdefault(reg.document_id, {
                "obra_key": obra_key_for_registro(reg),
                "obra_codigo": reg.obra_codigo,
                "document_id": reg.document_id, "congelada": False})
            if _motivo_congelado_reg(reg) is not None:
                fila["congelada"] = True
        return sorted(por_doc.values(),
                      key=lambda f: (f["obra_key"], f["document_id"]))

    def contexto_celda(self, *, obra_key: str, worker_key: str,
                       fecha_iso: str) -> dict | None:
        """Lo que la ruta necesita antes de guardar (solo lectura): la
        plantilla esperada (R19), su recurso y su categoría para los
        códigos de hora de las nuevas (R21). None si la celda está vacía
        (⇒ 409 de R12); con todo congelado, plantilla None."""
        with self._session_factory.create_session() as session:
            celda = self._celda(session, obra_key, worker_key,
                                _fecha_int_iso(fecha_iso))
            if not celda:
                return None
            base = plantilla([_linea_celda(r) for r in celda])
            if base is None:
                return {"plantilla_id": None, "reside": None,
                        "categoria": None}
            reg = next(r for r in celda if r.id == base.id)
            return {"plantilla_id": reg.id, "reside": _recurso_de(reg),
                    "categoria": reg.categoria}

    def otras_de_celda(self, *, obra_key: str, worker_key: str,
                       fecha_iso: str) -> list[dict]:
        """R36, R38: las afectadas de la celda, sin escribir nada."""
        with self._session_factory.create_session() as session:
            celda = self._celda(session, obra_key, worker_key,
                                _fecha_int_iso(fecha_iso))
            return self._afectadas(session, celda)

    @staticmethod
    def _crear_en_celda(session, base: ParteRegistroOrm, *, worker_key: str,
                        nuevas: list[tuple[str, float, dict | None]],
                        ) -> list[ParteRegistroOrm]:
        """R20, R34: las líneas nuevas, en el parte y la fecha de la
        plantilla, con `line_index` propio (máximo del parte, papelera
        incluida, + 1, + 2...) y la fila del papel de la persona."""
        regs_doc = list(base.document.registros)
        maximo = max(r.line_index for r in regs_doc)
        fila, leido = fila_para_alta_manual(
            regs_doc, worker_key, base.trabajador_nombre_leido)
        creadas: list[ParteRegistroOrm] = []
        for k, (tipo, horas, hora) in enumerate(nuevas, start=1):
            datos = {c: getattr(base, c) for c in _CAMPOS_CLON_CELDA}
            datos.update({c: (hora or {}).get(c) for c in CAMPOS_HORA})
            nuevo = ParteRegistroOrm(
                **datos, line_index=maximo + k, empleado_line_no=fila,
                trabajador_nombre_leido=leido, tipo_hora=tipo, horas=horas,
                es_incidencia=False, extra_auto=False, horas_orig=None,
                horas_extra_leidas=None)
            session.add(nuevo)
            creadas.append(nuevo)
        session.flush()
        return creadas

    def guardar_celda(
        self, *, obra_key: str, worker_key: str, fecha_iso: str,
        cambios: list[Cambio], nueva_ordinaria: float | None,
        nueva_extra: float | None, hora_ordinaria: dict | None,
        hora_extra: dict | None, plantilla_esperada: int | None,
        by: str | None,
    ) -> dict:
        """F-049 (design §5): guarda la celda entera en UNA sesión, con su
        entrada de deshacer (R16), o lanza sin escribir nada:
        `CongeladoError` (R14; `RecalculandoError`, R15) o `CeldaInvalida`
        (R11-R13, R33, R35). Las guardas van antes que el plan y sobre la
        misma sesión que la escritura (sin ventana entre mirar y escribir).

        La plantilla siempre es una de las líneas enviadas (R12 exige que
        sean exactamente las libres), así que sus guardas R14/R15 ya están
        hechas. Sin cambios ni nuevas, no escribe ni registra deshacer.

        F-057 (R12): `de_la_celda` son los demás partes de la celda (los
        que no son `documentos`, en el orden de su primera línea), que
        reciben el mismo pedido de recálculo sin escribirse.
        """
        vacio = {"editadas": [], "materializadas": [], "creadas": [],
                 "documentos": [], "de_la_celda": [], "afectadas": []}
        with self._session_factory.create_session() as session:
            celda = self._celda(session, obra_key, worker_key,
                                _fecha_int_iso(fecha_iso))
            por_id = {r.id: r for r in celda}
            for c in cambios:
                reg = por_id.get(c.id)
                if reg is not None:
                    _exigir_reg_editable(reg)             # R14
                    _exigir_sin_recalculo(reg.document)   # R15
            if self._filas_reparto(session, self._claves_de(celda),
                                   (REPARTO_APLICANDO,)):
                raise CeldaInvalida(MOTIVO_REPARTO_APLICANDO, 409)   # R33
            plan = planificar_celda(
                [_linea_celda(r) for r in celda], cambios, nueva_ordinaria,
                nueva_extra, admite_nuevas=worker_key != "sin-trabajador")
            if plan.plantilla_id != plantilla_esperada:
                raise CeldaInvalida(MOTIVO_CELDA_CAMBIADA, 409)      # R12
            if not plan.hay_algo:
                return vacio
            de_la_celda = list(partes_restantes(
                (r.document_id for r in celda), plan.documentos))  # F-057
            tocadas = list(dict.fromkeys(
                [i for i, _ in plan.cambios]
                + [i for i, _ in plan.materializar]))
            snaps = [_snapshot_celda(por_id[i]) for i in tocadas]
            for rid, horas in plan.cambios:
                por_id[rid].horas = horas                         # R17
            for rid, horas in plan.materializar:                  # R18
                reg = por_id[rid]
                reg.horas = horas
                reg.horas_orig = None
                reg.extra_auto = False
            nuevas = []
            if plan.crear_ordinaria is not None:
                nuevas.append(("normal", plan.crear_ordinaria,
                               hora_ordinaria))
            if plan.crear_extra is not None:
                nuevas.append(("extra", plan.crear_extra, hora_extra))
            creadas = []
            if nuevas:
                creadas = self._crear_en_celda(
                    session, por_id[plan.plantilla_id],
                    worker_key=worker_key, nuevas=nuevas)
            self._record_undo(
                session, action="celda_edit",
                description=("Editar celda · "
                             + _reg_label(por_id[plan.plantilla_id])),
                registros=snaps, creadas=[r.id for r in creadas])
            afectadas = self._afectadas(session, celda + creadas)
            session.commit()
            return {
                "editadas": tocadas,
                "materializadas": [i for i, _ in plan.materializar],
                "creadas": [r.id for r in creadas],
                "documentos": list(plan.documentos),
                "de_la_celda": de_la_celda,
                "afectadas": afectadas,
            }

    def marcar_recalculo_pedido_compartido(
            self, ids, *, peticion_id: str,
            ahora_utc: datetime | None = None) -> int:
        """F-049 (R39, DA13-C): el MISMO pedido en todos esos documentos,
        en UNA sentencia y un commit, ANTES de publicar UN mensaje; sv3
        lo da por terminado en todos (R41). Seguimiento, no edición: sin
        guarda de congelación ni deshacer (F-043). Devuelve las filas
        tocadas."""
        unicos = list(dict.fromkeys(i for i in ids if i))
        if not unicos:
            return 0
        ahora = ahora_utc or _ahora_utc()
        with self._session_factory.create_session() as session:
            resultado = session.execute(
                update(ParteDocumentOrm)
                .where(ParteDocumentOrm.id.in_(unicos))
                .values(recalculo_pedido_id=peticion_id,
                        recalculo_pedido_at_utc=ahora.isoformat())
                .execution_options(synchronize_session=False))
            session.commit()
            return resultado.rowcount

    def anular_recalculo_pedido_compartido(self, ids, *,
                                           peticion_id: str) -> None:
        """F-049 (R39): si publicar falló, quita el pedido SOLO donde siga
        siendo `peticion_id` (un pedido posterior se respeta)."""
        unicos = list(dict.fromkeys(i for i in ids if i))
        with self._session_factory.create_session() as session:
            session.execute(
                update(ParteDocumentOrm)
                .where(ParteDocumentOrm.id.in_(unicos),
                       ParteDocumentOrm.recalculo_pedido_id == peticion_id)
                .values(recalculo_pedido_id=None,
                        recalculo_pedido_at_utc=None)
                .execution_options(synchronize_session=False))
            session.commit()

    # ------------------------------------------------------------------ #
    # REGISTRO EN SIGRID (aprobacion). sv4 solo prepara y marca; la
    # escritura la hace partes-transfer (sv5).
    # ------------------------------------------------------------------ #

    def lineas_para_registro(
        self, registro_ids: list[int], *, incluir_borradas: bool = False,
        incidencias: TablaIncidencias | None = None,
        repartos_decididos: frozenset[int] = frozenset(),
        mover_ciz: bool = False,
        mover_inicio: bool = False,
    ) -> dict[str, Any]:
        """Payload para sv5: obra + lineas de esos registros (activos).

        F-085 (R29): con `mover_inicio` (y `mover_ciz`), un `inicio` cuyo
        siguiente dia que cuenta es de su misma clave no da
        `racha_desordenada`: sv5 recoloca su inicio previo.

        F-024 (R22, DA7): nunca viajan las lineas `registrado` (reenviarlas
        reescribiria en Sigrid lo que Administracion borro a proposito) y,
        salvo `incluir_borradas`, tampoco las `borrado_sigrid`. `excluidas`
        cuenta las que se quedaron fuera y por que. `encolado` SI viaja
        (DA8): es la salida de un atasco.

        F-022 (R14, R26): `grupos` reparte las lineas que viajan por SU
        obra (`obra_key_for_registro`), en orden de clave, con el estado
        previo de cada una (para el listado del modal; NO va en el payload
        de sv5, R33); `excluidas_detalle` dice cuales se quedaron fuera y
        por que. `obra`, `lineas` y `excluidas` no cambian.

        F-025 (R9-R13): con `incidencias`, se miran TODAS las lineas activas
        de las fechas pedidas (de cualquier obra y estado, pedidas o no).
        Despues de las exclusiones de F-024, una linea de un dia en
        `bloqueo` no viaja: cuenta en `excluidas["incompatible"]` (que solo
        existe si es > 0) y sale en el detalle con su motivo, sin excepcion
        posible. Las extras positivas de un dia en `aviso` viajan y se
        listan en `avisos_incidencia` de su grupo. Sin `incidencias`, como
        antes de F-025 (R23).

        F-046 (R32): las lineas de un dia con reparto `pendiente`,
        `aplicando` o `rechazado` no viajan salvo que su reparto este en
        `repartos_decididos` (decidido «Aplicar» en esta peticion): cuentan
        en `excluidas["reparto_pendiente"]` (solo si es > 0) y salen en el
        detalle con su motivo.

        F-060 (R1-R12): con `mover_ciz`, el rol de cada incidencia que
        viaja sale del historico de su persona (`_roles_de_racha`, una
        consulta por persona) y, con `fin`, lleva `racha_registro_ids`; las
        demas lineas la llevan vacia. Cada grupo lleva `avisos_racha`
        (R10): lineas de trabajo o `inicio` antes de una incidencia ya
        registrada. Sin `mover_ciz` (R26 bis, DA12; `MOVER_CIZ` apagado),
        el rol de dev 0926857 linea a linea (`_rol_incidencia_anterior`),
        con `racha_registro_ids` y `avisos_racha` vacias.

        F-062 (R1-R4): con `mover_ciz`, cada `inicio` final lleva en
        `racha_registro_ids` su tramo delante y `ciz_mismo_dia` verdadero
        (sv5 escribe su CI* y un CIZ el mismo dia) salvo que su `fin` viaje
        en la misma aprobacion, de esta obra o de otra (R2). Toda otra linea,
        y todas sin `mover_ciz`, con `ciz_mismo_dia` falso.
        """
        ids = sorted({int(i) for i in registro_ids if i})
        excluidas = {ESTADO_REGISTRADO: 0, ESTADO_BORRADO_SIGRID: 0}
        if not ids:
            return {"obra": {}, "lineas": [], "excluidas": excluidas,
                    "grupos": [], "excluidas_detalle": []}
        with self._session_factory.create_session() as session:
            regs = list(session.execute(
                select(ParteRegistroOrm)
                .where(ParteRegistroOrm.id.in_(ids))
                .where(ParteRegistroOrm.deleted_at_utc.is_(None))
                .options(joinedload(ParteRegistroOrm.document))
            ).scalars().all())
            excl_reparto = self._excluidas_reparto(
                session, regs, repartos_decididos)
            # F-047 (R17, DA3-B): los partes nuevos en espera; el documento
            # llega en el mismo SELECT (`joinedload`): 0 sentencias nuevas.
            en_espera = {r.document_id for r in regs
                         if _parte_nuevo_en_espera(r.document)}
            incompat: dict[int, Incompatibilidad] = {}
            if incidencias is not None:
                incompat = detectar(
                    [_linea_dia(x) for x in self._activas_de_fechas(
                        session, {r.fecha_int for r in regs if r.fecha_int})],
                    incidencias)
            lineas: list[dict[str, Any]] = []
            obra: dict[str, Any] = {}
            grupos: dict[str, dict[str, Any]] = {}
            detalle: list[dict[str, Any]] = []
            viajan: list[tuple[ParteRegistroOrm, dict, dict]] = []
            for r in regs:
                estado = _estado_norm(r.sigrid_estado)
                if estado == ESTADO_REGISTRADO or (
                        estado == ESTADO_BORRADO_SIGRID
                        and not incluir_borradas):
                    excluidas[estado] += 1
                    detalle.append(_excluida_detalle(r, estado))
                    continue
                if estado == ESTADO_DEDICACION:
                    # F-019 (R17): ya publicada; la clave solo si hay alguna.
                    excluidas[estado] = excluidas.get(estado, 0) + 1
                    detalle.append(_excluida_detalle(
                        r, estado, MOTIVO_EXCLUIDA_DEDICACION))
                    continue
                if r.id in excl_reparto:
                    # F-046 (R32): sin decision sobre su reparto, no viaja.
                    excluidas[EXCLUIDA_REPARTO] = excluidas.get(
                        EXCLUIDA_REPARTO, 0) + 1
                    detalle.append(_excluida_detalle(
                        r, EXCLUIDA_REPARTO, excl_reparto[r.id]))
                    continue
                if r.document_id in en_espera:
                    # F-047 (R17): sus horas aun no estan repartidas.
                    excluidas[EXCLUIDA_RECALCULANDO] = excluidas.get(
                        EXCLUIDA_RECALCULANDO, 0) + 1
                    detalle.append(_excluida_detalle(
                        r, EXCLUIDA_RECALCULANDO,
                        MOTIVO_EXCLUIDA_RECALCULANDO))
                    continue
                nivel = incompat.get(r.id)
                if nivel is not None and nivel.nivel == NIVEL_BLOQUEO:
                    excluidas[EXCLUIDA_INCOMPATIBLE] = excluidas.get(
                        EXCLUIDA_INCOMPATIBLE, 0) + 1
                    detalle.append(_excluida_detalle(
                        r, EXCLUIDA_INCOMPATIBLE, nivel.motivo))
                    continue
                if not obra and (r.obra_ide or r.obra_codigo):
                    obra = _obra_de(r)
                grupo = grupos.setdefault(obra_key_for_registro(r), {
                    "obra": {}, "lineas": [], "estado_previo": {},
                    "avisos_incidencia": [], "avisos_racha": []})
                if not grupo["obra"] and (r.obra_ide or r.obra_codigo):
                    grupo["obra"] = _obra_de(r)
                grupo["estado_previo"][r.id] = estado
                lineas.append({
                    "registro_id": r.id,
                    "fecha_int": int(r.fecha_int or 0),
                    "recurso_ide": r.recurso_ide,
                    "dni": r.empleado_dni,
                    "nombre": r.empleado_nombre or r.trabajador_nombre_leido,
                    "tipo_hora": r.tipo_hora,
                    "es_incidencia": bool(r.es_incidencia),
                    "horas": r.horas,
                    "hora_ide": r.hora_ide,
                    "hora_codigo": r.hora_codigo,
                    "partida_ide": r.partida_ide,
                    "partida_cod": r.partida_cod,
                    # F-072 (R33): la marca, solo en una entrada.
                    **({"partida_metodo": r.partida_match_method}
                       if es_de_entrada(r) else {}),
                    "candef": r.hora_candef,
                    "incidencia_codigo": r.incidencia_codigo,
                    # F-060: los rellena `_roles_de_racha` al final.
                    "incidencia_rol": None,
                    "racha_registro_ids": [],
                    # F-062 (R1-R4): lo rellena `_roles_de_racha`.
                    "ciz_mismo_dia": False,
                })
                grupo["lineas"].append(lineas[-1])
                viajan.append((r, lineas[-1], grupo))
                if (nivel is not None and nivel.nivel == NIVEL_AVISO
                        and _is_extra(r) and (r.horas or 0.0) > 0.0):
                    grupo["avisos_incidencia"].append({
                        "registro_id": r.id, "fecha": r.fecha,
                        "nombre": lineas[-1]["nombre"], "horas": r.horas,
                        "motivo": nivel.motivo,
                    })
            if mover_ciz:
                roles_de, rachas, avisos, ciz = self._roles_de_racha(
                    session, [r for r, _l, _g in viajan], incidencias,
                    mover_inicio=mover_inicio)
            else:
                # R26 bis (DA12): el rol de dev 0926857, linea a linea.
                roles_de = {r.id: self._rol_incidencia_anterior(session, r)
                            for r, _l, _g in viajan if r.es_incidencia}
                rachas, avisos, ciz = {}, {}, set()
            for r, linea, grupo in viajan:
                if r.es_incidencia:
                    linea["incidencia_rol"] = roles_de[r.id]
                    linea["racha_registro_ids"] = rachas.get(r.id, [])
                    linea["ciz_mismo_dia"] = r.id in ciz
                if r.id in avisos:
                    grupo["avisos_racha"].append({
                        "registro_id": r.id, "fecha": r.fecha,
                        "nombre": linea["nombre"],
                        "motivo": motivo_desordenada(avisos[r.id])})
            roles = {l["registro_id"]: l["incidencia_rol"]
                     for l in lineas if l["es_incidencia"]}
            if roles:
                logger.info("[registro-payload] roles de incidencia: %s",
                            roles)
        detalle.sort(key=lambda d: (d["fecha_int"], d["registro_id"]))
        return {"obra": obra, "lineas": lineas, "excluidas": excluidas,
                "grupos": [dict(clave=k, **grupos[k]) for k in sorted(grupos)],
                "excluidas_detalle": detalle}

    @staticmethod
    def _activas_de_fechas(session, fechas: set[int]) -> list:
        """F-025 (R9): las lineas activas (fuera de la papelera y de un
        documento activo) de esas fechas, de cualquier obra y estado. En
        lotes de `LOTE_IDS_CONSULTA` fechas."""
        orden = sorted(fechas)
        out: list = []
        for i in range(0, len(orden), LOTE_IDS_CONSULTA):
            out.extend(session.execute(
                select(ParteRegistroOrm)
                .join(ParteDocumentOrm)
                .where(ParteRegistroOrm.deleted_at_utc.is_(None))
                .where(ParteDocumentOrm.is_active.is_(True))
                .where(ParteRegistroOrm.fecha_int.in_(
                    orden[i:i + LOTE_IDS_CONSULTA]))
            ).scalars().all())
        return out

    @staticmethod
    def _fin_movido(session, reg: ParteRegistroOrm, e: dict, *,
                    usuario: str | None, ahora: str) -> None:
        """F-060 (R28, R29): la linea X que tenia el CIZ movido a `reg` (D).

        CAS: solo si X sigue `registrado` con ese mismo `hmores_ide`; sus
        referencias (`sigrid_hmores_ide`, parte) se quedan como traza.
        Sin CAS no se toca nada: si X ya esta `omitido` con este mismo
        motivo (reentrega del resultado por el otro canal) es silencio; si
        no, un WARNING sin datos personales."""
        x = e.get("movida_de")
        if x is None or int(x) == reg.id:
            return
        # F-085 (R28): lo movido no es un CIZ => era el inicio de la racha
        # (sv5 lo recoloco hacia atras); mismo CAS.
        cod = (e.get("hora_codigo") or "").strip().upper()
        if cod and not es_codigo_fin(cod):
            motivo = motivo_inicio_movido(cod, e.get("hmores_ide"),
                                          reg.fecha_int)
        else:
            motivo = motivo_fin_movido(e.get("hmores_ide"), reg.fecha_int)
        cambiadas = session.execute(
            update(ParteRegistroOrm)
            .where(ParteRegistroOrm.id == int(x),
                   ParteRegistroOrm.sigrid_estado == "registrado",
                   ParteRegistroOrm.sigrid_hmores_ide == e.get("hmores_ide"))
            .values(sigrid_estado="omitido", sigrid_motivo=motivo,
                    sigrid_registrado_at_utc=ahora,
                    sigrid_registrado_by=usuario)
            .execution_options(synchronize_session="fetch")).rowcount
        if cambiadas:
            return
        previa = session.get(ParteRegistroOrm, int(x))
        if (previa is not None and previa.sigrid_estado == "omitido"
                and previa.sigrid_motivo == motivo):
            return
        logger.warning(
            "[repo] fin_movido_sin_cas registro_id=%s movida_de=%s "
            "hmores_ide=%s", reg.id, x, e.get("hmores_ide"))

    @staticmethod
    def _rol_incidencia_anterior(session, reg: ParteRegistroOrm) -> str:
        """Rol de una incidencia (dev 0926857; MOVER_CIZ apagado, DA12).

        En Sigrid solo se registran el PRIMER dia de la racha (con su
        codigo CI*) y el ULTIMO (fin); los INTERMEDIOS no se registran.
        La racha se mira en el historico del trabajador cruzando partes y
        obras, saltando dias sin lineas:
          - hacia ATRAS: dia anterior con lineas trabajado (o sin
            historico) -> candidata a inicio; con incidencia -> continua.
          - hacia DELANTE: siguiente dia con lineas con incidencia ->
            la racha sigue; trabajado o sin nada -> aqui termina.
        inicio si el anterior fue trabajo; si no, intermedio cuando la
        racha continua por delante, y fin cuando termina aqui. Un dia
        suelto (trabajo antes y despues) es inicio, con su codigo.
        """
        if not reg.fecha_int:
            return "inicio"
        base = select(ParteRegistroOrm).where(
            ParteRegistroOrm.deleted_at_utc.is_(None),
            ParteRegistroOrm.fecha_int.isnot(None),
        )
        # Identidad del trabajador: DNI si lo hay; si no, empleado_ide.
        if reg.empleado_dni:
            base = base.where(
                ParteRegistroOrm.empleado_dni == reg.empleado_dni)
        elif reg.empleado_ide:
            base = base.where(
                ParteRegistroOrm.empleado_ide == reg.empleado_ide)
        else:
            return "inicio"

        def _dia_es_incidencia(regs: list) -> bool:
            # Si ese dia hubo CUALQUIER linea de trabajo, fue trabajado.
            return not any(not p.es_incidencia for p in regs)

        # --- hacia atras ---
        previos = list(session.execute(
            base.where(ParteRegistroOrm.fecha_int < int(reg.fecha_int))
            .order_by(ParteRegistroOrm.fecha_int.desc()).limit(50)
        ).scalars().all())
        if previos:
            ult = previos[0].fecha_int
            atras_incidencia = _dia_es_incidencia(
                [p for p in previos if p.fecha_int == ult])
        else:
            atras_incidencia = False

        if not atras_incidencia:
            return "inicio"

        # --- hacia delante (solo si la racha viene de atras) ---
        siguientes = list(session.execute(
            base.where(ParteRegistroOrm.fecha_int > int(reg.fecha_int))
            .order_by(ParteRegistroOrm.fecha_int.asc()).limit(50)
        ).scalars().all())
        if siguientes:
            prim = siguientes[0].fecha_int
            delante_incidencia = _dia_es_incidencia(
                [p for p in siguientes if p.fecha_int == prim])
        else:
            delante_incidencia = False

        return "intermedio" if delante_incidencia else "fin"

    @classmethod
    def _roles_de_racha(
        cls, session, regs: list[ParteRegistroOrm],
        incidencias: TablaIncidencias | None, *,
        mover_inicio: bool = False,
    ) -> tuple[dict[int, str], dict[int, list[int]], dict[int, int],
               set[int]]:
        """F-060 (R1-R12): para las lineas que viajan, el rol de cada
        incidencia, la racha de cada `fin` y la fecha del aviso
        `racha_desordenada` de cada linea que lo merece. F-062 (R1, R2):
        tambien el tramo delante de cada `inicio` final (`racha_delante`,
        con el mismo historico: ninguna consulta nueva) y los `inicio` que
        escriben su CIZ el mismo dia (`inicios_con_ciz`).

        Por persona (`persona_de`: DNI normalizado o, sin DNI, la clave de
        trabajador, R6) con alguna linea de trabajo o de incidencia, UNA
        consulta del historico (R12) desde el inicio de la ventana mas
        temprana hasta el ultimo dia del mes siguiente al de su linea mas
        tardia, de cualquier obra y estado, con la papelera marcada
        (`activa`, R5). `decidir` da el rol de cada incidencia y `colapsar`
        los ajusta sobre TODA la aprobacion (R7, R8), antes del reparto por
        obra de F-022. Una incidencia sin fecha es `inicio`, como antes.

        F-085 (R29): con `mover_inicio`, el aviso de un `inicio` se calcula
        con su clave (`aviso_desordenada(..., clave)`)."""
        por_persona: dict[str, list[ParteRegistroOrm]] = {}
        for r in regs:
            trabajo = (not r.es_incidencia
                       and abs(float(r.horas or 0.0)) > 1e-9)
            if r.fecha_int and (r.es_incidencia or trabajo):
                por_persona.setdefault(persona_de(r), []).append(r)
        roles: dict[int, str] = {r.id: INICIO for r in regs
                                 if r.es_incidencia}
        historicos: dict[str, list[LineaHist]] = {}
        lineas_rol: list[LineaRol] = []
        for persona, suyas in por_persona.items():
            hist = cls._historico(session, persona, suyas, incidencias)
            historicos[persona] = hist
            for r in suyas:
                if not r.es_incidencia:
                    continue
                clave = clave_incidencia(r.incidencia_codigo, r.hora_codigo,
                                         incidencias)
                d = decidir(hist, int(r.fecha_int), clave)
                lineas_rol.append(LineaRol(
                    registro_id=r.id, persona=persona,
                    fecha_int=int(r.fecha_int), clave=clave, rol=d.rol,
                    racha_registro_ids=d.racha_registro_ids))
        roles.update(colapsar(lineas_rol))
        rachas = {l.registro_id: list(l.racha_registro_ids)
                  for l in lineas_rol if roles[l.registro_id] == FIN}
        # F-062 (R1): el `inicio` final lleva su tramo delante.
        rachas.update({
            l.registro_id: list(racha_delante(historicos[l.persona],
                                              l.fecha_int, l.clave))
            for l in lineas_rol if roles[l.registro_id] == INICIO})
        ciz = inicios_con_ciz(lineas_rol, roles)
        avisos: dict[int, int] = {}
        for persona, suyas in por_persona.items():
            for r in suyas:
                if r.es_incidencia and roles[r.id] != INICIO:
                    continue
                clave = (clave_incidencia(r.incidencia_codigo,
                                          r.hora_codigo, incidencias)
                         if mover_inicio and r.es_incidencia else None)
                f = aviso_desordenada(historicos[persona], int(r.fecha_int),
                                      clave)
                if f is not None:
                    avisos[r.id] = f
        return roles, rachas, avisos, ciz

    @staticmethod
    def _historico(session, persona: str, suyas: list[ParteRegistroOrm],
                   incidencias: TablaIncidencias | None) -> list[LineaHist]:
        """F-060 (R6, R12): las lineas de la persona en la ventana de sus
        lineas, en UNA consulta. El prefiltro SQL (DNI normalizado,
        recurso, ficha o sin ficha) solo acota: decide `persona_de`."""
        desde = min(ventana(int(r.fecha_int))[0] for r in suyas)
        hasta = max(hasta_delante(int(r.fecha_int)) for r in suyas)
        q = (select(ParteRegistroOrm, ParteDocumentOrm.is_active)
             .join(ParteDocumentOrm)
             .where(ParteRegistroOrm.fecha_int.between(desde, hasta)))
        tipo, _sep, valor = persona.partition(":")
        if tipo == "dni":
            q = q.where(func.upper(func.replace(func.replace(
                ParteRegistroOrm.empleado_dni, "-", ""), " ", "")) == valor)
        elif persona.startswith("rec-"):
            rec = int(persona[len("rec-"):])
            q = q.where(or_(
                ParteRegistroOrm.recurso_ide == rec,
                (ParteRegistroOrm.recurso_ide.is_(None))
                & (ParteRegistroOrm.empleado_reside == rec)))
        elif persona.startswith("emp-"):
            q = q.where(ParteRegistroOrm.empleado_ide
                        == int(persona[len("emp-"):]))
        else:
            q = q.where(ParteRegistroOrm.empleado_ide.is_(None))
        out: list[LineaHist] = []
        for reg, doc_activo in session.execute(q).all():
            if persona_de(reg) != persona:
                continue
            out.append(LineaHist(
                registro_id=reg.id, fecha_int=int(reg.fecha_int),
                es_incidencia=bool(reg.es_incidencia),
                clave=(clave_incidencia(reg.incidencia_codigo,
                                        reg.hora_codigo, incidencias)
                       if reg.es_incidencia else ""),
                horas=reg.horas, sigrid_estado=_estado_norm(reg.sigrid_estado),
                activa=reg.deleted_at_utc is None and bool(doc_activo)))
        return out

    def registro_ids_de_obra(
        self, obra_key: str, *, period_key: str | None = None,
        mode: str = "nomina",
    ) -> list[int]:
        """Ids de los registros VISIBLES de una obra/periodo (para
        'Aprobar todo'). Excluye borrados; INCLUYE incidencias (se
        registran con su codigo CI*)."""
        detail = self.get_obra(obra_key, period_key=period_key, mode=mode)
        if detail is None:
            return []
        return [v.id for v in detail.registros]

    def registro_ids_de_trabajador(self, worker_key: str) -> list[int]:
        """F-022 (R10, DA12): ids de la tabla de la vista de persona (todos
        sus meses y obras), para validar el ambito de una aprobacion."""
        detail = self.get_worker(worker_key)
        if detail is None:
            return []
        return [v.id for v in detail.registros]

    def registro_ids_existentes(self, ids) -> set[int]:
        """F-069 (R20, R21): de esos ids, los que existen en
        `parte_registros` (cualquier fila: papelera y partes borrados
        incluidos). Una consulta por lote de `LOTE_IDS_CONSULTA`."""
        orden = sorted({int(i) for i in ids})
        if not orden:
            return set()
        out: set[int] = set()
        with self._session_factory.create_session() as session:
            for i in range(0, len(orden), LOTE_IDS_CONSULTA):
                out.update(session.execute(
                    select(ParteRegistroOrm.id).where(
                        ParteRegistroOrm.id.in_(
                            orden[i:i + LOTE_IDS_CONSULTA]))
                ).scalars().all())
        return out

    # ------------------------------------------------------------------ #
    # F-024 · comprobacion de las lineas `registrado` contra Sigrid. sv4 no
    # lee Sigrid: prepara las lineas, sv5 da los veredictos y aqui se
    # aplican con CAS por linea.
    # ------------------------------------------------------------------ #

    def _registros_por_ids(self, session, ids: list[int]) -> list:
        out: list = []
        for i in range(0, len(ids), LOTE_IDS_CONSULTA):
            out.extend(session.execute(
                select(ParteRegistroOrm).where(
                    ParteRegistroOrm.id.in_(ids[i:i + LOTE_IDS_CONSULTA]))
            ).scalars().all())
        return out

    def registrados_para_comprobar(
        self, registro_ids: list[int],
    ) -> list[dict[str, Any]]:
        """De esos ids, los `registrado` fuera de la papelera, con lo que
        sv5 necesita para comprobarlos (R17)."""
        ids = sorted({int(i) for i in registro_ids if i})
        if not ids:
            return []
        with self._session_factory.create_session() as session:
            regs = self._registros_por_ids(session, ids)
            return [{
                "registro_id": r.id,
                "hmores_ide": r.sigrid_hmores_ide,
                "hmoide": r.sigrid_hmoide,
                "recurso_ide": r.recurso_ide,
                "fecha_int": r.fecha_int,
                "horas": r.horas,
                "es_incidencia": bool(r.es_incidencia),
            } for r in sorted(regs, key=lambda x: x.id)
                if r.deleted_at_utc is None
                and _estado_norm(r.sigrid_estado) == ESTADO_REGISTRADO]

    def aplicar_comprobacion_sigrid(
        self, veredictos: list[dict], enviados: dict[int, int | None],
        ahora_iso: str,
    ) -> dict[str, list[int]]:
        """Aplica los veredictos de sv5 en UNA transaccion, con CAS (R11).

        Solo se toca una linea si sigue en `registrado` y con el MISMO
        `sigrid_hmores_ide` que se envio: si entre la lectura y el veredicto
        se reaprobo o cambio de estado, el veredicto ya no habla de ella.
        `borrada` -> `borrado_sigrid` conservando las referencias y la
        traza del registro (R10, DA4); `presente` con referencias nuevas
        -> se actualizan y sigue `registrado` (R12).
        """
        borradas: list[int] = []
        actualizadas: list[int] = []
        with self._session_factory.create_session() as session:
            for v in veredictos:
                rid = int(v.get("registro_id") or 0)
                if rid not in enviados:
                    continue
                reg = session.get(ParteRegistroOrm, rid, with_for_update=True)
                if (reg is None
                        or _estado_norm(reg.sigrid_estado) != ESTADO_REGISTRADO
                        or reg.sigrid_hmores_ide != enviados[rid]):
                    continue
                if v.get("estado") == "borrada":
                    reg.sigrid_estado = ESTADO_BORRADO_SIGRID
                    reg.sigrid_motivo = _motivo_borrada(reg, v, ahora_iso)
                    borradas.append(rid)
                elif v.get("estado") == "presente":
                    cambio = False
                    for campo, columna in (("hmores_ide", "sigrid_hmores_ide"),
                                           ("hmoide", "sigrid_hmoide"),
                                           ("parte_cod", "sigrid_parte_cod")):
                        nuevo = v.get(campo)
                        if nuevo is not None and getattr(reg, columna) != nuevo:
                            setattr(reg, columna, nuevo)
                            cambio = True
                    if cambio:
                        actualizadas.append(rid)
            session.commit()
        logger.info("[repo] comprobacion Sigrid: %s borrada(s), %s con "
                    "referencias actualizadas", len(borradas),
                    len(actualizadas))
        return {"borradas": borradas, "actualizadas": actualizadas}

    # ------------------------------------------------------------------ #
    # F-052 · sincronizar con Sigrid: lecturas (la comparacion es pura, en
    # `application/services/sincronizacion.py`).
    # ------------------------------------------------------------------ #

    def lineas_para_sincronizar(
        self, *, desde: int, hasta: int, obra_ide: int | None = None,
        recurso_ide: int | None = None,
    ) -> list[LineaPortal]:
        """R7: las lineas activas (fuera de la papelera, parte activo) de la
        obra `obr-{obra_ide}` O de la persona `rec-{recurso_ide}` (F-050)
        con `fecha_int` en [desde, hasta], por id. El prefiltro SQL solo
        acota: la persona la decide `worker_key_for_registro`."""
        if (obra_ide is None) == (recurso_ide is None):
            raise ValueError("lineas_para_sincronizar: obra_ide o "
                             "recurso_ide, uno y solo uno")
        q = (select(ParteRegistroOrm).join(ParteDocumentOrm)
             .where(ParteRegistroOrm.deleted_at_utc.is_(None))
             .where(ParteDocumentOrm.is_active.is_(True))
             .where(ParteRegistroOrm.fecha_int.between(int(desde),
                                                        int(hasta))))
        if obra_ide is not None:
            q = q.where(ParteRegistroOrm.obra_ide == int(obra_ide))
        else:
            q = q.where(or_(
                ParteRegistroOrm.recurso_ide == int(recurso_ide),
                ParteRegistroOrm.recurso_ide.is_(None)
                & (ParteRegistroOrm.empleado_reside == int(recurso_ide))))
        clave = None if recurso_ide is None else f"rec-{int(recurso_ide)}"
        with self._session_factory.create_session() as session:
            regs = [r for r in session.execute(q).scalars().all()
                    if clave is None or worker_key_for_registro(r) == clave]
            return [LineaPortal(
                registro_id=r.id, fecha_int=r.fecha_int,
                recurso_ide=_recurso_de(r), obra_ide=r.obra_ide,
                horas=r.horas, extra=_is_extra(r),
                es_incidencia=bool(r.es_incidencia),
                hora_codigo=r.hora_codigo, partida_ide=r.partida_ide,
                partida_cod=r.partida_cod, sigrid_estado=r.sigrid_estado,
                sigrid_motivo=r.sigrid_motivo,
                sigrid_hmores_ide=r.sigrid_hmores_ide,
                sigrid_hmoide=r.sigrid_hmoide)
                for r in sorted(regs, key=lambda x: x.id)]

    def donde_estan(self, registro_ids) -> dict[int, str]:
        """R12 (DA16): donde esta en el portal cada linea de esos ids.

        `papelera` (la linea, o su parte borrado o retirado: `deleted_by`
        o `deleted_at_utc` del parte), `parte_reemplazado` (parte
        desactivado por la reingesta de sv3, sin ninguno de los dos),
        `otro_ambito` (activa, fuera de lo sincronizado) o `no_existe`."""
        ids = sorted({int(i) for i in registro_ids if i})
        out = {i: "no_existe" for i in ids}
        if not ids:
            return out
        with self._session_factory.create_session() as session:
            for r in self._registros_por_ids(session, ids):
                doc = r.document
                if r.deleted_at_utc is not None:
                    out[r.id] = "papelera"
                elif not doc.is_active:
                    out[r.id] = ("parte_reemplazado"
                                 if doc.deleted_by is None
                                 and doc.deleted_at_utc is None
                                 else "papelera")
                else:
                    out[r.id] = "otro_ambito"
        return out

    # ------------------------------------------------------------------ #
    # F-052 · acciones de sincronizar hacia el portal (R19-R23, design §6).
    # Que el item no cambio desde que el usuario lo vio (clase y firma) lo
    # comprueba `SincronizadorAmbito.aplicar` releyendo el ambito; aqui se
    # repite el CAS por linea DENTRO de la transaccion, bajo FOR UPDATE.
    # Sin `undo_log`: deshacer una linea `registrado` ya lo prohibe la
    # congelacion, y la vuelta atras es volver a sincronizar (design §6).
    # ------------------------------------------------------------------ #

    @staticmethod
    def _bloquear_para_sincronizar(session, items: list[dict]):
        """(item, linea | None, motivo de descarte | None) por item, en
        orden de id (FOR UPDATE en orden: sin interbloqueos)."""
        out = []
        for it in sorted(items, key=lambda x: int(x["registro_id"])):
            reg = session.get(ParteRegistroOrm, int(it["registro_id"]),
                              with_for_update=True)
            if reg is None:
                out.append((it, None, DESCARTE_NO_EXISTE))
            elif (reg.deleted_at_utc is not None or reg.document is None
                  or not reg.document.is_active):
                out.append((it, None, DESCARTE_PAPELERA))
            else:
                out.append((it, reg, None))
        return out

    def aplicar_marcar_registrada(self, items: list[dict], *,
                                  actor: str | None,
                                  ahora_iso: str) -> dict[str, list]:
        """R19: `en_sigrid_sin_registrar` -> `registrado` con las
        referencias de la linea de Sigrid, en UNA transaccion.

        Cada item: `registro_id`, `estado_visto` y `hmores_ide_visto` (lo
        que se clasifico) y `hmores_ide`, `hmoide`, `parte_cod` (de
        Sigrid). CAS: activa, estado marcable y el MISMO estado y
        `sigrid_hmores_ide` que se vieron; si no, descartada sin escribir.
        Desde aqui la linea queda congelada (`registrado`)."""
        aplicados: list[int] = []
        descartados: list[dict] = []
        with self._session_factory.create_session() as session:
            for it, reg, motivo in self._bloquear_para_sincronizar(
                    session, items):
                rid = int(it["registro_id"])
                estado = _estado_norm(reg.sigrid_estado) if reg else ""
                if motivo is None and estado not in ESTADOS_MARCAR_REGISTRADA:
                    motivo = DESCARTE_NO_MARCABLE.format(estado=estado)
                if motivo is None and (
                        estado != _estado_norm(it.get("estado_visto"))
                        or reg.sigrid_hmores_ide != it.get(
                            "hmores_ide_visto")):
                    motivo = DESCARTE_CAMBIO
                if motivo is not None:
                    descartados.append({"registro_id": rid,
                                        "motivo": motivo})
                    continue
                reg.sigrid_estado = ESTADO_REGISTRADO
                reg.sigrid_hmores_ide = it.get("hmores_ide")
                reg.sigrid_hmoide = it.get("hmoide")
                reg.sigrid_parte_cod = it.get("parte_cod")
                reg.sigrid_registrado_by = actor
                reg.sigrid_registrado_at_utc = ahora_iso
                reg.sigrid_motivo = _motivo_sincronizar(
                    f"estado {estado or 'sin estado'}→{ESTADO_REGISTRADO}",
                    actor, ahora_iso)
                aplicados.append(rid)
            session.commit()
        return {"aplicados": aplicados, "descartados": descartados}

    def aplicar_traer_de_sigrid(self, items: list[dict], *,
                                actor: str | None,
                                ahora_iso: str) -> dict[str, list]:
        """R20-R22: las horas de Sigrid a lineas `registrado` (DA3 = A:
        solo horas; `anulada_en_sigrid` llega con 0), en UNA transaccion.

        La excepcion controlada de R20 (R28): NO pasa por
        `_exigir_reg_editable`, como la materializacion de F-046 en sv3;
        la regla de congelacion no cambia. Cada item: `registro_id`,
        `horas_vistas`, `hmores_ide_visto` y `horas_nuevas`. CAS: activa,
        `registrado`, mismas horas y `sigrid_hmores_ide`. R21: un parte en
        espera (F-043/F-047, `_exigir_sin_recalculo`) o un dia con reparto
        que bloquea (F-046, `ESTADOS_BLOQUEAN`) descartan sin escribir.
        `horas_orig` no se toca. Devuelve tambien los `documentos` y los
        `pares` (recurso, fecha) tocados, para el recalculo de R23."""
        aplicados: list[int] = []
        descartados: list[dict] = []
        documentos: set[str] = set()
        pares: set[tuple[int, int]] = set()
        with self._session_factory.create_session() as session:
            bloqueadas = self._bloquear_para_sincronizar(session, items)
            con_reparto = {
                (f.recurso_ide, f.fecha_int) for f in self._filas_reparto(
                    session, self._claves_de(
                        [reg for _i, reg, _m in bloqueadas if reg]),
                    ESTADOS_BLOQUEAN)}
            for it, reg, motivo in bloqueadas:
                rid = int(it["registro_id"])
                if motivo is None and (_estado_norm(reg.sigrid_estado)
                                       != ESTADO_REGISTRADO):
                    motivo = DESCARTE_NO_REGISTRADA.format(
                        estado=_estado_norm(reg.sigrid_estado)
                        or "sin estado")
                if motivo is None and (
                        reg.sigrid_hmores_ide != it.get("hmores_ide_visto")
                        or not _mismas_horas(reg.horas,
                                             it.get("horas_vistas"))):
                    motivo = DESCARTE_CAMBIO
                if motivo is None:
                    try:
                        _exigir_sin_recalculo(reg.document)   # R21
                    except CongeladoError as exc:
                        motivo = str(exc)
                if motivo is None and (reg.recurso_ide,
                                       reg.fecha_int) in con_reparto:
                    motivo = MOTIVO_REPARTO_SINCRONIZAR
                if motivo is not None:
                    descartados.append({"registro_id": rid,
                                        "motivo": motivo})
                    continue
                nuevas = float(it["horas_nuevas"])
                reg.sigrid_motivo = _motivo_sincronizar(
                    f"horas {_fmt_h(reg.horas or 0.0)}→{_fmt_h(nuevas)}",
                    actor, ahora_iso)
                reg.horas = nuevas
                aplicados.append(rid)
                documentos.add(reg.document_id)
                recurso = _recurso_de(reg)
                if recurso and reg.fecha_int:
                    pares.add((int(recurso), int(reg.fecha_int)))
            session.commit()
        return {"aplicados": aplicados, "descartados": descartados,
                "documentos": sorted(documentos), "pares": sorted(pares)}

    def documentos_de_los_dias(self, pares) -> list[str]:
        """R23 (DA15): los partes activos con alguna linea activa de esos
        (recurso, fecha), de cualquier obra: el grupo que sv3 reparte por
        dia (`otras_de_celda` va por celda). Ordenados."""
        claves = {(int(r), int(f)) for r, f in pares or []}
        if not claves:
            return []
        with self._session_factory.create_session() as session:
            regs = session.execute(
                select(ParteRegistroOrm)
                .join(ParteDocumentOrm)
                .where(ParteDocumentOrm.is_active.is_(True))
                .where(ParteRegistroOrm.deleted_at_utc.is_(None))
                .where(ParteRegistroOrm.fecha_int.in_(
                    sorted({f for _r, f in claves})))).scalars().all()
            return sorted({r.document_id for r in regs
                           if (_recurso_de(r), r.fecha_int) in claves})

    def recuento_estados(self, registro_ids: list[int]) -> dict[str, Any]:
        """R28: cuantas lineas hay en cada `sigrid_estado` (solo lectura).
        `pendientes` son las que siguen `encolado`."""
        ids = sorted({int(i) for i in registro_ids if i})
        estados: dict[str, int] = {}
        if ids:
            with self._session_factory.create_session() as session:
                for r in self._registros_por_ids(session, ids):
                    clave = _estado_norm(r.sigrid_estado) or "sin_estado"
                    estados[clave] = estados.get(clave, 0) + 1
        return {"total": sum(estados.values()),
                "pendientes": estados.get(ESTADO_ENCOLADO, 0),
                "estados": estados}

    def marcar_registros_encolado(
        self, registro_ids: list[int], usuario: str | None,
    ) -> int:
        """R2: deja las lineas de la peticion en 'encolado'.

        El motivo se limpia a proposito: si la linea venia de un intento
        anterior omitido o con error, dejar el texto viejo mientras la
        peticion esta en vuelo confundiria a quien mire el portal.
        """
        ids = sorted({int(i) for i in registro_ids if i})
        ahora = datetime.now(timezone.utc).isoformat()
        n = 0
        with self._session_factory.create_session() as session:
            for rid in ids:
                reg = session.get(ParteRegistroOrm, rid)
                if reg is None:
                    continue
                reg.sigrid_estado = ESTADO_ENCOLADO
                reg.sigrid_motivo = None
                reg.sigrid_registrado_at_utc = ahora
                reg.sigrid_registrado_by = usuario
                n += 1
            session.commit()
        logger.info("[repo] %s linea(s) marcadas como encoladas", n)
        return n

    def marcar_registros_sigrid(
        self, *, escritas: list[dict], omitidas: list[dict],
        ya_registradas: list[int], usuario: str | None,
        conflictos: list[dict] | None = None,
        error_global: str | None = None,
        registro_ids: list[int] | None = None,
        motivo_ok: str | None = None,
        dedicacion: list[dict] | None = None,
        prueba: bool = False,
        incidencias: TablaIncidencias | None = None,
    ) -> int:
        """Guarda la traza del registro en cada linea.

        `motivo_ok` es la anotacion que se escribe en las lineas que
        quedan OK, donde normalmente va `None`. La usaba F-003 para marcar
        `[SIN-SESAME]` un registro forzado sin calendario fiable; desde
        F-032 (DA17 = B) nadie la pasa, pero las lineas ya marcadas
        conservan su motivo y su badge (R24).

        `conflictos` son los `pendientes_confirmacion` de sv5: sus lineas
        NO se escribieron y quedan en 'conflicto' a la espera de que un
        humano confirme el pisado desde el modal (R12).

        `error_global` (con `registro_ids`) marca la peticion ENTERA en
        'error' cuando sv5 no pudo completarla (R14). Reaprobar despues
        es seguro: la idempotencia por synckey evita duplicar.

        Aplicar dos veces el mismo resultado deja el mismo estado (R13):
        la reentrega del mensaje de `q-transfer-result` es benigna.

        F-019 (R9-R14): `dedicacion` son las lineas de mensuales que sv5
        mando a dedicacion. Cada una queda en 'dedicacion' y se publica en
        `dedicacion_bandeja` en ESTA MISMA transaccion: si la bandeja
        falla, no se marca nada y la excepcion sube (la cola reintenta).
        `prueba` es el `forzada_pruebas` del resultado; con `incidencias`,
        la fila lleva la clase de la incidencia.

        F-060 (R28, R29): una escrita con `movida_de` = X (sv5 movio a la
        linea D el CIZ que tenia X) deja X `omitido` con motivo
        `fin_movido`, en ESTA MISMA transaccion y con CAS (`_fin_movido`).
        """
        ahora = datetime.now(timezone.utc).isoformat()
        n = 0
        with self._session_factory.create_session() as session:
            if error_global:
                for rid in sorted({int(i) for i in (registro_ids or []) if i}):
                    reg = session.get(ParteRegistroOrm, rid)
                    if reg is None:
                        continue
                    reg.sigrid_estado = ESTADO_ERROR
                    reg.sigrid_motivo = str(error_global)[:255]
                    reg.sigrid_registrado_at_utc = ahora
                    reg.sigrid_registrado_by = usuario
                    n += 1
                session.commit()
                logger.warning("[repo] registro FALLIDO en %s linea(s): %s",
                               n, error_global)
                return n
            movidas: list[tuple[ParteRegistroOrm, dict]] = []
            for e in escritas or []:
                reg = session.get(ParteRegistroOrm, int(e["registro_id"]))
                if reg is None:
                    continue
                reg.sigrid_estado = "registrado"
                reg.sigrid_registrado_at_utc = ahora
                reg.sigrid_registrado_by = usuario
                reg.sigrid_hmoide = e.get("hmoide")
                reg.sigrid_hmores_ide = e.get("hmores_ide")
                reg.sigrid_parte_cod = e.get("parte_cod")
                # F-088 (R19): la escrita anadida trae su motivo de sv5
                # («anadida: convive con...»); sin el, como siempre.
                motivo = e.get("motivo") or motivo_ok or None
                reg.sigrid_motivo = motivo[:255] if motivo else None
                n += 1
                movidas.append((reg, e))
            for reg, e in movidas:
                self._fin_movido(session, reg, e, usuario=usuario,
                                 ahora=ahora)
            for o in omitidas or []:
                reg = session.get(ParteRegistroOrm, int(o["registro_id"]))
                if reg is None:
                    continue
                reg.sigrid_estado = "omitido"
                reg.sigrid_registrado_at_utc = ahora
                reg.sigrid_registrado_by = usuario
                reg.sigrid_motivo = (o.get("motivo") or "")[:255]
                n += 1
            for rid in ya_registradas or []:
                reg = session.get(ParteRegistroOrm, int(rid))
                # Se respeta un veredicto FINAL anterior ('registrado' u
                # 'omitido'), pero no los estados en vuelo: una linea que
                # entro por la cola esta en 'encolado' y, sin esto, se
                # quedaria ahi para siempre pese a estar ya en Sigrid.
                if reg is not None and reg.sigrid_estado in ESTADOS_EN_VUELO:
                    reg.sigrid_estado = "registrado"
                    reg.sigrid_motivo = (motivo_ok or None) and motivo_ok[:255]
                    reg.sigrid_registrado_at_utc = ahora
                    reg.sigrid_registrado_by = usuario
                    n += 1
            for c in conflictos or []:
                parte = c.get("parte_cod")
                motivo = (
                    "ya hay lineas en Sigrid para ese dia y codigo de hora"
                    + (f" (parte {parte})" if parte else "")
                    + ": hay que decidir si se pisan, se anade la nueva o no "
                    "se registra")                        # F-088 (R20)
                for rid in c.get("registros") or []:
                    reg = session.get(ParteRegistroOrm, int(rid))
                    if reg is None:
                        continue
                    reg.sigrid_estado = ESTADO_CONFLICTO
                    reg.sigrid_motivo = motivo[:255]
                    reg.sigrid_registrado_at_utc = ahora
                    reg.sigrid_registrado_by = usuario
                    n += 1
            for d in dedicacion or []:
                reg = session.get(ParteRegistroOrm, int(d["registro_id"]))
                if reg is None:
                    continue
                codigo = str(d.get("codigo_mes") or "")
                reg.sigrid_estado = ESTADO_DEDICACION
                reg.sigrid_motivo = f"enviada a dedicación ({codigo})"
                reg.sigrid_registrado_at_utc = ahora
                reg.sigrid_registrado_by = usuario
                clase = (incidencias.clase_de(reg.incidencia_codigo,
                                              reg.hora_codigo)
                         if incidencias is not None and reg.es_incidencia
                         else None)
                self._upsert_bandeja(
                    session, reg, recurso_ide=d.get("recurso_ide"),
                    codigo_mes=codigo, prueba=prueba,
                    clase=clase.clase if clase is not None else None,
                    actor=usuario, ahora=ahora)
                n += 1
            session.commit()
        logger.info("[repo] traza de registro guardada en %s linea(s)", n)
        return n

    @staticmethod
    def _upsert_bandeja(session, reg: ParteRegistroOrm, *,
                        recurso_ide: int | None, codigo_mes: str,
                        prueba: bool, clase: str | None, actor: str | None,
                        ahora: str) -> bool:
        """F-019 (R10-R13): la fila de la bandeja de esa linea. True si
        cambio. Nueva: version 1. Vigente con el mismo contenido: no se
        toca (R12). Retirada o con otro contenido: vigente, version + 1."""
        datos = _datos_bandeja(reg, recurso_ide=recurso_ide,
                               codigo_mes=codigo_mes, prueba=prueba,
                               clase=clase)
        fila = session.get(DedicacionBandejaOrm, reg.id)
        if fila is None:
            fila = DedicacionBandejaOrm(registro_id=reg.id, version=0)
            session.add(fila)
        elif fila.vigente and all(getattr(fila, k) == v
                                  for k, v in datos.items()):
            return False
        for campo, valor in datos.items():
            setattr(fila, campo, valor)
        fila.version += 1
        fila.vigente = True
        fila.enviado_por, fila.enviado_at_utc = actor, ahora
        fila.retirado_por = fila.retirado_at_utc = None
        fila.actualizado_at_utc = ahora
        return True

    def retirar_de_dedicacion(self, registro_ids: list[int],
                              actor: str | None) -> dict[str, int]:
        """F-019 (R21, R22): «Retirar de dedicacion».

        Cada linea en `dedicacion`, en UNA transaccion: su fila de la
        bandeja pasa a `vigente = false` con `version + 1` y el autor y la
        hora de la retirada; la linea vuelve a `sigrid_estado = NULL`
        (editable y reaprobable) con el motivo «retirada de dedicacion».
        Las que no estan en `dedicacion` no se tocan y cuentan en
        `no_aplica`.
        """
        ids = sorted({int(i) for i in registro_ids if i})
        ahora = datetime.now(timezone.utc).isoformat()
        retiradas = 0
        with self._session_factory.create_session() as session:
            for rid in ids:
                reg = session.get(ParteRegistroOrm, rid)
                if reg is None or (_estado_norm(reg.sigrid_estado)
                                   != ESTADO_DEDICACION):
                    continue
                fila = session.get(DedicacionBandejaOrm, rid)
                if fila is not None:
                    fila.vigente = False
                    fila.version += 1
                    fila.retirado_por, fila.retirado_at_utc = actor, ahora
                    fila.actualizado_at_utc = ahora
                reg.sigrid_estado = None
                reg.sigrid_motivo = "retirada de dedicación"
                reg.sigrid_registrado_at_utc = ahora
                reg.sigrid_registrado_by = actor
                retiradas += 1
            session.commit()
        no_aplica = len(ids) - retiradas
        logger.info("[dedicacion] %s linea(s) retiradas, %s no aplica(n); "
                    "actor=%s", retiradas, no_aplica, actor)
        return {"retiradas": retiradas, "no_aplica": no_aplica}

    def update_registro(
        self,
        *,
        registro_id: int,
        tipo_hora: str | None = None,
        horas: float | None = None,
    ) -> bool:
        with self._session_factory.create_session() as session:
            reg = session.get(ParteRegistroOrm, registro_id)
            if reg is None:
                return False
            _exigir_reg_editable(reg)   # F-004 R3
            _exigir_sin_recalculo(reg.document)   # F-043 R38
            snap = _reg_snapshot(reg)
            label = _reg_label(reg)
            if tipo_hora is not None:
                reg.tipo_hora = tipo_hora or None
            if horas is not None:
                reg.horas = horas
            self._record_undo(
                session, action="registro_edit",
                description=f"Editar horas · {label}", registros=[snap],
            )
            session.commit()
        return True

    def set_registro_hora(
        self,
        *,
        registro_id: int,
        hora_ide: int | None,
        hora_codigo: str | None,
        hora_descripcion: str | None,
        hora_ext: int | None,
        hora_precio_coste: float | None,
        hora_precio_nomina: float | None,
        incidencias: TablaIncidencias | None = None,
    ) -> ResultadoHora | bool:
        """Guarda el codigo de hora elegido (F-066) y, desde F-085, la
        clase que ese codigo le da a la linea (`conversion_clase.decidir`
        con su estado, dentro de esta transaccion; `incidencias` es la
        tabla de F-025).

        Un codigo que no se puede guardar (CIZ o CI* sin letra) lanza
        `ValueError` sin tocar nada: el endpoint ya lo rechaza antes. Sin
        cambio de clase, la entrada de deshacer es `registro_hora` (F-066);
        con el, `registro_clase`, que guarda ademas `horas_orig` y
        `extra_auto` (R10). Devuelve `ResultadoHora`, o False si la linea
        no existe."""
        with self._session_factory.create_session() as session:
            reg = session.get(ParteRegistroOrm, registro_id)
            if reg is None:
                return False
            _exigir_reg_editable(reg)   # F-004 R3
            _exigir_sin_recalculo(reg.document)   # F-043 R38
            clase = decidir_clase(
                es_incidencia=bool(reg.es_incidencia),
                incidencia_codigo=reg.incidencia_codigo,
                tipo_hora=reg.tipo_hora, codigo=hora_codigo,
                tabla=incidencias)
            if clase.error is not None:
                raise ValueError(clase.error)
            snap = _reg_snapshot(reg)
            if clase.cambia:
                for f in _REG_UNDO_MARCAS:
                    snap[f] = getattr(reg, f)
            label = _reg_label(reg)
            reg.hora_ide = hora_ide
            reg.hora_codigo = hora_codigo
            reg.hora_descripcion = hora_descripcion
            reg.hora_ext = hora_ext
            reg.hora_precio_coste = hora_precio_coste
            reg.hora_precio_nomina = hora_precio_nomina
            reg.hora_match_method = "manual"
            # F-066 (R12-R15): la clase sale del codigo (prefijo `HE`, sin
            # los excluidos), no de `auxhor.ext`; sin codigo no se sabe y
            # no se toca. F-085 (R2-R4): un CI* con letra la convierte en
            # incidencia y un codigo de horas devuelve una incidencia a
            # horas (`_aplicar_clase`).
            _aplicar_clase(reg, clase)
            if not clase.cambia:
                accion, texto = "registro_hora", "Cambiar codigo de hora"
            elif clase.es_incidencia:
                accion, texto = ACCION_REGISTRO_CLASE, "Cambiar a incidencia"
            else:
                accion, texto = ACCION_REGISTRO_CLASE, "Cambiar a horas"
            self._record_undo(
                session, action=accion, description=f"{texto} · {label}",
                registros=[snap],
            )
            resultado = ResultadoHora(
                clase_cambiada=clase.cambia, tipo_hora=reg.tipo_hora,
                es_incidencia=bool(reg.es_incidencia),
                incidencia_codigo=reg.incidencia_codigo,
                recurso_ide=_recurso_de(reg), fecha_int=reg.fecha_int,
                document_id=reg.document_id)
            session.commit()
        return resultado

    def corregir_clase(
        self, registro_ids, *, incidencias: TablaIncidencias | None,
    ) -> ResultadoCorreccion:
        """F-086 (R5-R8): convierte, en UNA transaccion y con las filas
        bloqueadas, las lineas que se corrigen solas por su codigo
        (`incoherencia` convertible) a lo que da `decidir` con ese mismo
        codigo (`_aplicar_clase`, como F-085); los `hora_*` no cambian.

        Por fila, en orden de id, se salta con su motivo: la inexistente,
        la de la papelera (o de un parte en la papelera), la congelada
        (F-004), la de un parte en espera (F-043), la coherente y la que
        solo avisa. Con alguna convertida, UNA entrada `registro_clase`
        con las marcas de F-085 R10; sin ninguna, nada."""
        ids = sorted({int(i) for i in registro_ids})
        convertidas: list[int] = []
        saltadas: dict[int, str] = {}
        pares: set[tuple[int, int]] = set()
        documentos: set[str] = set()
        snaps: list[dict] = []
        with self._session_factory.create_session() as session:
            regs = session.execute(
                select(ParteRegistroOrm)
                .where(ParteRegistroOrm.id.in_(ids))
                .order_by(ParteRegistroOrm.id)
                .with_for_update()).scalars().all()
            por_id = {r.id: r for r in regs}
            for rid in ids:
                reg = por_id.get(rid)
                motivo = self._motivo_no_corregir(reg, incidencias)
                if motivo is not None:
                    saltadas[rid] = motivo
                    continue
                clase = decidir_clase(
                    es_incidencia=bool(reg.es_incidencia),
                    incidencia_codigo=reg.incidencia_codigo,
                    tipo_hora=reg.tipo_hora, codigo=reg.hora_codigo,
                    tabla=incidencias)
                snap = _reg_snapshot(reg)
                for f in _REG_UNDO_MARCAS:
                    snap[f] = getattr(reg, f)
                _aplicar_clase(reg, clase)
                snaps.append(snap)
                convertidas.append(rid)
                documentos.add(reg.document_id)
                recurso = _recurso_de(reg)
                if recurso and reg.fecha_int:
                    pares.add((int(recurso), int(reg.fecha_int)))
            if snaps:
                self._record_undo(
                    session, action=ACCION_REGISTRO_CLASE,
                    description=("Corregir el tipo por el código "
                                 f"(automático) · {len(snaps)} línea(s)"),
                    registros=snaps)
                session.commit()
        return ResultadoCorreccion(convertidas=convertidas,
                                   saltadas=saltadas, pares=sorted(pares),
                                   documentos=sorted(documentos))

    @staticmethod
    def _motivo_no_corregir(reg: ParteRegistroOrm | None,
                            incidencias: TablaIncidencias | None
                            ) -> str | None:
        """F-086 (R7): por que `corregir_clase` no toca esta linea, o None
        si se corrige."""
        if reg is None:
            return "no existe"
        doc = reg.document
        if reg.deleted_at_utc is not None or doc is None \
                or not doc.is_active:
            return "en la papelera"
        congelado = _motivo_congelado_reg(reg)
        if congelado is not None:
            return congelado
        try:
            _exigir_sin_recalculo(doc)
        except RecalculandoError:
            return MOTIVO_RECALCULANDO
        inc = incoherencia(
            es_incidencia=bool(reg.es_incidencia),
            incidencia_codigo=reg.incidencia_codigo,
            tipo_hora=reg.tipo_hora, hora_codigo=reg.hora_codigo,
            tabla=incidencias)
        if inc is None:
            return "ya es coherente"
        if not inc.convertible:
            return inc.texto
        return None

    def aplicar_partida_recasada(
        self, *, registro_id: int, partida: dict | None,
        metodo: str | None, score: float | None,
    ) -> None:
        """Fija la partida re-casada tras un cambio de obra (o la deja en
        blanco si no hubo match). Sin undo propio: el undo del cambio de
        obra ya restaura el estado anterior completo."""
        with self._session_factory.create_session() as session:
            reg = session.get(ParteRegistroOrm, registro_id)
            if reg is None:
                return
            if partida:
                reg.partida_ide = partida.get("ide")
                reg.partida_cod = partida.get("cod")
                reg.partida_res = partida.get("res")
                reg.partida_capitulo = partida.get("capitulo")
                reg.partida_match_method = metodo
                reg.partida_match_score = score
            session.commit()

    def set_registro_partida(
        self,
        *,
        registro_id: int,
        partida_ide: int | None,
        partida_cod: str | None,
        partida_res: str | None,
        partida_capitulo: str | None,
    ) -> bool:
        """Reasigna la PARTIDA (imputacion) de un registro manualmente.

        Marca ``partida_match_method='manual'`` y registra el snapshot ANTERIOR
        para que la accion sea deshacible. La obra del registro no cambia: solo
        se permite imputar a una partida-hoja del presupuesto de SU obra (el
        front carga las partidas con ``/api/sigrid/partidas?obra_ide=...``).
        """
        with self._session_factory.create_session() as session:
            reg = session.get(ParteRegistroOrm, registro_id)
            if reg is None:
                return False
            _exigir_reg_editable(reg)   # F-004 R3
            _exigir_sin_recalculo(reg.document)   # F-043 R38
            if es_de_entrada(reg):      # F-072 (R32)
                raise PartidaFijaError()
            snap = _reg_snapshot(reg)
            label = _reg_label(reg)
            reg.partida_ide = partida_ide
            reg.partida_cod = partida_cod or None
            reg.partida_res = partida_res or None
            reg.partida_capitulo = partida_capitulo or None
            reg.partida_match_method = "manual"
            self._record_undo(
                session, action="registro_partida",
                description=f"Cambiar partida · {label}",
                registros=[snap],
            )
            session.commit()
        return True

    # ----------------------------------------------------------------- #
    # Conciliacion de trabajadores SIN CASAR.
    # ----------------------------------------------------------------- #
    def list_unmatched_workers(self) -> list[dict]:
        """Nombres LEIDOS sin casar (empleado_ide NULL y no casados por
        recurso, F-030) en registros activos, agrupados por nombre
        normalizado, con conteo y obras/categorias."""
        with self._session_factory.create_session() as session:
            stmt = (
                select(ParteRegistroOrm)
                .join(ParteDocumentOrm)
                .where(ParteRegistroOrm.deleted_at_utc.is_(None))
                .where(ParteDocumentOrm.is_active.is_(True))
                .where(*_sin_casar_en_cola())
            )
            regs = list(session.execute(stmt).scalars().all())

            groups: dict[str, dict] = {}
            for r in regs:
                leido = (r.trabajador_nombre_leido or "").strip()
                norm = tm.normalize(leido)
                if not norm:
                    continue
                g = groups.get(norm)
                if g is None:
                    g = {
                        "nombre_leido": leido or norm,
                        "nombre_norm": norm,
                        "num_registros": 0,
                        "obras": set(),
                        "categorias": set(),
                        "empresas": set(),
                        "partes": {},
                    }
                    groups[norm] = g
                g["num_registros"] += 1
                if r.obra_codigo:
                    g["obras"].add(r.obra_codigo)
                if r.categoria:
                    g["categorias"].add(r.categoria)
                if r.document_id and r.document_id not in g["partes"]:
                    doc = r.document  # sesion abierta: lazy load OK
                    # F-035 (R8): empresas de sus partes (Conciliar).
                    if doc is not None and doc.empresa is not None:
                        g["empresas"].add(doc.empresa)
                    g["partes"][r.document_id] = {
                        "document_id": r.document_id,
                        "fecha": r.fecha,
                        "obra_codigo": r.obra_codigo,
                        "tiene_pdf": bool(
                            doc is not None
                            and doc.sharepoint_drive_id
                            and doc.sharepoint_item_id
                        ),
                        "es_futuro": _doc_es_futuro(doc),
                    }

        out = []
        for g in groups.values():
            out.append({
                "nombre_leido": g["nombre_leido"],
                "nombre_norm": g["nombre_norm"],
                "num_registros": g["num_registros"],
                "obras": sorted(g["obras"]),
                "categorias": sorted(g["categorias"]),
                "empresas": sorted(g["empresas"]),
                "partes": sorted(
                    g["partes"].values(), key=lambda x: x["fecha"] or ""
                ),
            })
        out.sort(key=lambda x: (-x["num_registros"], x["nombre_leido"].lower()))
        return out

    def count_unmatched_workers(self) -> int:
        return len(self.list_unmatched_workers())

    def backfill_empleado(
        self, *, nombre_leido: str, ide: int | None,
        codigo: str | None, nombre: str | None, dni: str | None,
        reside: int | None = None, documentos: list[str] | None = None,
    ) -> tuple[int, int]:
        """Asigna el empleado a TODOS los registros activos sin casar cuyo
        nombre leido (normalizado) coincide.

        Devuelve (filas tocadas, filas omitidas por congelacion: R8).

        F-068 (R4, R22): con `documentos`, tras el commit se le añaden los
        partes de las lineas escritas (`_documentos_de`); el retorno no
        cambia.
        """
        target = tm.normalize(nombre_leido)
        if not target:
            return 0, 0
        with self._session_factory.create_session() as session:
            stmt = (
                select(ParteRegistroOrm)
                .join(ParteDocumentOrm)
                .where(ParteRegistroOrm.deleted_at_utc.is_(None))
                .where(ParteDocumentOrm.is_active.is_(True))
                .where(*_sin_casar_en_cola())
            )
            regs = list(session.execute(stmt).scalars().all())
            candidatos = [
                r for r in regs
                if tm.normalize(r.trabajador_nombre_leido) == target
            ]
            affected, congeladas = _separar_congeladas(candidatos)
            if not affected:
                return 0, congeladas
            reg_snaps = [_reg_snapshot(r) for r in affected]
            alias_snaps = [self._alias_snapshot(session, target)]
            for r in affected:
                _poner_trabajador(r, ide=ide, codigo=codigo, nombre=nombre,
                                  dni=dni, reside=reside)
            self._record_undo(
                session, action="empleado",
                description=f"Casar '{nombre_leido}' → "
                            f"{nombre or codigo or ide} ({len(affected)} reg.)",
                registros=reg_snaps, aliases=alias_snaps,
            )
            partes = _documentos_de(affected)
            session.commit()
        if documentos is not None:
            documentos.extend(partes)
        return len(affected), congeladas

    def upsert_empleado_alias(
        self, *, nombre_leido: str, ide: int | None,
        codigo: str | None, nombre: str | None, dni: str | None,
        created_by: str | None = None, recurso_ide: int | None = None,
    ) -> None:
        """Persiste/actualiza el alias (nombre leido -> empleado) para que la
        INGESTA futura case esa variante de forma exacta.

        F-040 (R17-R18): tambien de un recurso sin ficha (`ide` None y
        `recurso_ide` el `res.ide`); sin ninguno de los dos no escribe
        nada (la regla «ficha o recurso» que la tabla no impone)."""
        norm = tm.normalize(nombre_leido)
        if not norm or (ide is None and recurso_ide is None):
            return
        now = datetime.now(timezone.utc).isoformat()
        with self._session_factory.create_session() as session:
            row = session.get(EmpleadoAliasOrm, norm)
            if row is None:
                row = EmpleadoAliasOrm(nombre_norm=norm, created_at_utc=now)
                session.add(row)
            row.empleado_ide = ide
            row.empleado_codigo = codigo
            row.empleado_nombre = nombre
            row.empleado_dni = dni
            row.recurso_ide = recurso_ide
            row.created_by = created_by
            session.commit()

    # ----------------------------------------------------------------- #
    # DESHACER: registrar, restaurar y listar acciones.
    # ----------------------------------------------------------------- #
    def _alias_snapshot(self, session, norm: str) -> dict:
        row = session.get(EmpleadoAliasOrm, norm)
        if row is None:
            return {"nombre_norm": norm, "existed": False}
        return {
            "nombre_norm": norm, "existed": True,
            "empleado_ide": row.empleado_ide,
            "empleado_codigo": row.empleado_codigo,
            "empleado_nombre": row.empleado_nombre,
            "empleado_dni": row.empleado_dni,
            "recurso_ide": row.recurso_ide,      # F-040 (R19)
            "created_at_utc": row.created_at_utc,
            "created_by": row.created_by,
        }

    def _apply_alias_snapshot(self, session, snap: dict) -> None:
        norm = snap.get("nombre_norm")
        if not norm:
            return
        row = session.get(EmpleadoAliasOrm, norm)
        if not snap.get("existed"):
            if row is not None:
                session.delete(row)
            return
        if row is None:
            row = EmpleadoAliasOrm(
                nombre_norm=norm,
                created_at_utc=snap.get("created_at_utc")
                or datetime.now(timezone.utc).isoformat(),
            )
            session.add(row)
        row.empleado_ide = snap.get("empleado_ide")
        row.empleado_codigo = snap.get("empleado_codigo")
        row.empleado_nombre = snap.get("empleado_nombre")
        row.empleado_dni = snap.get("empleado_dni")
        # F-040 (R19): un snapshot anterior a F-040 no trae la clave: NULL.
        row.recurso_ide = snap.get("recurso_ide")
        row.created_by = snap.get("created_by")

    def _record_undo(
        self, session, *, action: str, description: str,
        registros: list[dict] | None = None,
        documents: list[dict] | None = None,
        aliases: list[dict] | None = None,
        creadas: list[int] | None = None,
        reactivados: list[str] | None = None,
        actor: str | None = None,
    ) -> int:
        """Inserta una entrada de historial DENTRO de la sesion dada (atomico
        con la mutacion). Devuelve el id.

        F-049 (R25): `creadas` son los ids de las líneas que creó la acción
        (deshacer las manda a la papelera); solo entra en el payload si se
        pasa, así que el de las demás acciones no cambia.

        F-084 (R17, R23): `reactivados` son los partes que la acción volvió
        a activar (deshacer los desactiva) y entra igual, solo si se pasa;
        `actor` va a `UndoLogOrm.actor`."""
        payload = {
            "registros": registros or [],
            "documents": documents or [],
            "aliases": aliases or [],
        }
        if creadas is not None:
            payload["creadas"] = list(creadas)
        if reactivados is not None:
            payload["reactivados"] = list(reactivados)
        row = UndoLogOrm(
            created_at_utc=datetime.now(timezone.utc).isoformat(),
            action=action, description=description,
            payload=json.dumps(payload, default=str), undone=False,
            actor=actor,
        )
        session.add(row)
        session.flush()
        return row.id

    def list_undo(self, *, limit: int = 15) -> list[dict]:
        with self._session_factory.create_session() as session:
            stmt = (
                select(UndoLogOrm)
                .where(UndoLogOrm.undone.is_(False))
                .where(UndoLogOrm.action != ACCION_JUNTAR_LINEAS)   # F-089
                .order_by(UndoLogOrm.id.desc())
                .limit(limit)
            )
            rows = list(session.execute(stmt).scalars().all())
            return [
                {"id": r.id, "action": r.action,
                 "description": r.description, "created_at": r.created_at_utc}
                for r in rows
            ]

    # ---------------- excepciones de jornada (F-015) ---------------- #
    def list_jornadas_empleado(self) -> list[dict]:
        """Filas ACTIVAS de `empleado_jornada`, tal cual estan.

        No filtra por fecha ni por DNI: la vigencia la resuelve
        `JornadaEmpleadoProvider`, que es quien sabe por que dia se
        pregunta. La tabla nace vacia y se espera que tenga unidades de
        filas, asi que leerla entera sale mas barato que una consulta por
        trabajador y dia (DA8 del diseno).
        """
        with self._session_factory.create_session() as session:
            filas = session.execute(
                select(EmpleadoJornadaOrm).where(
                    EmpleadoJornadaOrm.is_active.is_(True)
                )
            ).scalars().all()
            return [
                {
                    "id": f.id,
                    "dni_norm": f.dni_norm,
                    "jornada_semanal": f.jornada_semanal,
                    "h_lun": f.h_lun, "h_mar": f.h_mar, "h_mie": f.h_mie,
                    "h_jue": f.h_jue, "h_vie": f.h_vie, "h_sab": f.h_sab,
                    "h_dom": f.h_dom,
                    "desde": f.desde, "hasta": f.hasta,
                    "origen": f.origen, "nota": f.nota,
                }
                for f in filas
            ]

    def list_festivos_trabajador(self) -> list[dict]:
        """Filas de `festivos_trabajador` (F-032), tal cual estan.

        Solo lectura: la tabla la escribe sv3 al ingerir. Son unas 220
        filas por ano; el `CalendarioProvider` la lee entera, la valida
        con `festivos_guardados.fila_de` y la cachea <= 60 s. Lleva DNIs:
        dato personal, nunca a un log.
        """
        with self._session_factory.create_session() as session:
            filas = session.execute(
                select(FestivoTrabajadorOrm).order_by(FestivoTrabajadorOrm.id)
            ).scalars().all()
            return [
                {
                    "id": f.id,
                    "dni_norm": f.dni_norm,
                    "ano": f.ano,
                    "festivos_json": f.festivos_json,
                    "n_festivos": f.n_festivos,
                    "leido_en_utc": f.leido_en_utc,
                }
                for f in filas
            ]

    # --------- administracion de `empleado_jornada` (F-016) ---------- #
    #
    # AQUI NO HAY NINGUN `DELETE`, y no es un descuido: la papelera de
    # esta tabla es logica (`is_active`), semantica 8 de
    # `docs/ARCHITECTURE.md`. Una fila mal puesta cambia el computo de
    # extras de sv3, asi que toda fila se queda con su auditoria.

    @staticmethod
    def _jornada_admin_dict(fila: EmpleadoJornadaOrm) -> dict:
        """Las 19 columnas de la fila, planas. Fuente del listado y del
        control de solape (una sola lectura por peticion, DA8)."""
        return {
            "id": fila.id,
            "dni_norm": fila.dni_norm,
            "jornada_semanal": fila.jornada_semanal,
            "h_lun": fila.h_lun, "h_mar": fila.h_mar, "h_mie": fila.h_mie,
            "h_jue": fila.h_jue, "h_vie": fila.h_vie, "h_sab": fila.h_sab,
            "h_dom": fila.h_dom,
            "desde": fila.desde, "hasta": fila.hasta,
            "origen": fila.origen, "nota": fila.nota,
            "is_active": bool(fila.is_active),
            "created_at_utc": fila.created_at_utc,
            "created_by": fila.created_by,
            "updated_at_utc": fila.updated_at_utc,
            "updated_by": fila.updated_by,
        }

    def list_jornadas_admin(self) -> list[dict]:
        """TODAS las filas, activas e inactivas (R2).

        Orden `dni_norm` ascendente y, dentro de cada DNI, `desde`
        DESCENDENTE: lo primero que se quiere ver de un trabajador es su
        vigencia mas reciente. `desde` es texto ISO, asi que el orden
        lexicografico y el cronologico son el mismo.
        """
        with self._session_factory.create_session() as session:
            filas = session.execute(
                select(EmpleadoJornadaOrm).order_by(
                    EmpleadoJornadaOrm.dni_norm.asc(),
                    EmpleadoJornadaOrm.desde.desc(),
                    EmpleadoJornadaOrm.id.desc(),
                )
            ).scalars().all()
            return [self._jornada_admin_dict(f) for f in filas]

    def crear_jornada(self, *, entrada: dict, actor: str | None) -> int:
        """Alta de una excepcion (R3). Devuelve el id nuevo.

        `origen` lo pone el servidor y siempre vale `manual`: no es un
        campo del cliente. Importar de Sigrid o de Sesame es otra feature.
        """
        ahora = datetime.now(timezone.utc).isoformat()
        with self._session_factory.create_session() as session:
            fila = EmpleadoJornadaOrm(
                dni_norm=entrada["dni_norm"],
                jornada_semanal=entrada.get("jornada_semanal"),
                desde=entrada["desde"],
                hasta=entrada.get("hasta"),
                origen="manual",
                nota=entrada.get("nota"),
                is_active=True,
                created_at_utc=ahora,
                created_by=actor,
                **columnas_patron(entrada.get("patron")),
            )
            session.add(fila)
            session.commit()
            logger.info("[jornada-admin] alta id=%s dni=%s desde=%s hasta=%s "
                        "por=%s", fila.id, fila.dni_norm, fila.desde,
                        fila.hasta, actor)
            return fila.id

    def actualizar_jornada(self, *, jornada_id: int, entrada: dict,
                           actor: str | None) -> bool:
        """Edicion (R4). `False` si el id no existe (-> 404 de R16).

        NO toca `id`, `dni_norm`, `origen`, `created_at_utc` ni
        `created_by`: la autoria del alta se conserva aunque edite otro.
        """
        with self._session_factory.create_session() as session:
            fila = session.get(EmpleadoJornadaOrm, jornada_id)
            if fila is None:
                return False
            fila.jornada_semanal = entrada.get("jornada_semanal")
            for columna, valor in columnas_patron(entrada.get("patron")).items():
                setattr(fila, columna, valor)
            fila.desde = entrada["desde"]
            fila.hasta = entrada.get("hasta")
            fila.nota = entrada.get("nota")
            fila.updated_at_utc = datetime.now(timezone.utc).isoformat()
            fila.updated_by = actor
            session.commit()
            logger.info("[jornada-admin] edicion id=%s por=%s",
                        jornada_id, actor)
            return True

    def cerrar_jornada(self, *, jornada_id: int, hasta: str | None,
                       actor: str | None) -> bool:
        """Cierre de vigencia (R5): solo `hasta`, y la fila sigue ACTIVA.

        Cerrar no es desactivar (DA2): «la excepcion dejo de aplicar el
        31/07» es historia legitima, no una fila que sobre.
        """
        with self._session_factory.create_session() as session:
            fila = session.get(EmpleadoJornadaOrm, jornada_id)
            if fila is None:
                return False
            fila.hasta = hasta
            fila.updated_at_utc = datetime.now(timezone.utc).isoformat()
            fila.updated_by = actor
            session.commit()
            logger.info("[jornada-admin] cierre id=%s hasta=%s por=%s",
                        jornada_id, hasta, actor)
            return True

    def set_jornada_activa(self, *, jornada_id: int, activa: bool,
                           actor: str | None) -> bool:
        """Papelera logica (R6): desactivar y reactivar. Nunca borra."""
        with self._session_factory.create_session() as session:
            fila = session.get(EmpleadoJornadaOrm, jornada_id)
            if fila is None:
                return False
            fila.is_active = bool(activa)
            fila.updated_at_utc = datetime.now(timezone.utc).isoformat()
            fila.updated_by = actor
            session.commit()
            logger.info("[jornada-admin] id=%s activa=%s por=%s",
                        jornada_id, activa, actor)
            return True

    def count_undo(self) -> int:
        with self._session_factory.create_session() as session:
            return self._pendientes_de_deshacer(session)

    @staticmethod
    def _pendientes_de_deshacer(session) -> int:
        """Entradas que se pueden deshacer; F-089 (R22): sin las juntas."""
        return len(list(session.execute(
            select(UndoLogOrm.id)
            .where(UndoLogOrm.undone.is_(False))
            .where(UndoLogOrm.action != ACCION_JUNTAR_LINEAS)).all()))

    def undo_last(self, *, actor: str | None = None) -> dict:
        """Deshace la accion no-deshecha mas reciente: restaura el estado
        anterior de registros/documento/alias y la marca como deshecha.

        F-004 R9: los snapshots de filas HOY congeladas se OMITEN. El
        snapshot es de antes; entre medias la linea pudo irse a Sigrid, y
        restaurar los valores viejos la dejaria divergente para siempre.
        Se aplica el resto y se devuelve cuantos se omitieron (D5).

        F-042 (R9): devuelve ademas la `action` de la entrada deshecha y los
        `document_ids` de sus snapshots de documento, para que deshacer un
        cambio de fecha pida el recalculo de extras de esos partes.

        F-049 (R26): en una `celda_edit`, además, las líneas que creó van a
        la papelera (`deleted_by` = `actor`; las hoy congeladas se omiten),
        `document_ids` son los partes de sus líneas y `afectadas`, las otras
        obras del mismo día en ese momento (R38), para su recálculo (R27).

        F-068 (R19, D4-b): en una entrada `empleado` (casar o reasignar),
        `document_ids` son los partes de las lineas RESTAURADAS
        (`_documentos_de`); las omitidas por congelacion no cuentan.

        F-084 (R23): en una `parte_recuperar`, ademas, cada parte de
        `reactivados` que siga activo vuelve a inactivo, salvo el hoy
        congelado (ya contado en `omitidos` por su snapshot).

        F-089 (R20-R24): la entrada es la ultima que no es una junta. Antes
        de restaurar nada se separan, en la misma transaccion y de la mas
        nueva a la mas vieja, las juntas posteriores ligadas a ella
        (`_juntas_ligadas`); las que no se pueden separar cuentan en
        `omitidos`. Devuelve `lineas_separadas` y `documentos_separados`;
        en las acciones de `ACCIONES_DESHACER_EDICION`, `document_ids` son
        tambien los partes de las lineas restauradas.
        """
        with self._session_factory.create_session() as session:
            stmt = (
                select(UndoLogOrm)
                .where(UndoLogOrm.undone.is_(False))
                .where(UndoLogOrm.action != ACCION_JUNTAR_LINEAS)   # F-089
                .order_by(UndoLogOrm.id.desc())
                .limit(1)
            )
            row = session.execute(stmt).scalars().first()
            if row is None:
                return {"ok": False, "error": "No hay nada que deshacer."}
            description = row.description
            action = row.action
            try:
                payload = json.loads(row.payload)
            except Exception:  # noqa: BLE001
                payload = {}
            omitidos = 0
            # F-089 (R20, R21): primero se separan las juntas ligadas, para
            # que la linea absorbida exista cuando llegue su snapshot.
            separadas, docs_separados, juntas_omitidas, reinsertadas = (
                self._separar_juntas(
                    session, self._juntas_ligadas(session, row, payload)))
            omitidos += juntas_omitidas
            restauradas: list[ParteRegistroOrm] = []
            con_marcas: set[int] = set()
            for snap in payload.get("documents", []):
                doc = session.get(ParteDocumentOrm, snap.get("id"))
                if doc is None:
                    continue
                if _motivo_congelado_doc(doc) is not None:
                    omitidos += 1
                    continue
                _apply_doc_snapshot(doc, snap)
            for snap in payload.get("registros", []):
                reg = session.get(ParteRegistroOrm, snap.get("id"))
                if reg is None:
                    continue
                if _motivo_congelado_reg(reg) is not None:
                    omitidos += 1
                    continue
                _apply_reg_snapshot(reg, snap)
                restauradas.append(reg)
                if any(f in snap for f in _REG_UNDO_MARCAS):
                    con_marcas.add(reg.id)
            for snap in payload.get("aliases", []):
                self._apply_alias_snapshot(session, snap)
            celda = None
            if action == "celda_edit":
                celda, creadas_omitidas = self._deshacer_creadas(
                    session, payload, actor=actor)
                omitidos += creadas_omitidas
            anulados: list[int] = list((celda or {}).get(
                "repartos_anulados") or [])
            if action == "parte_recuperar":
                anulados += self._deshacer_reactivados(
                    session, payload, actor=actor).reparto_ids
            # Ciclo 2, C-3: la linea que vuelve con un snapshot CON marcas
            # (`celda_edit`, `registro_clase`) ya esta como antes de la
            # accion y coherente con su pareja: no se toca.
            self._sin_partir(session, reinsertadas - con_marcas)
            row.undone = True
            partes_empleado = _documentos_de(restauradas)
            pares_clase = {(int(_recurso_de(r)), int(r.fecha_int))
                           for r in restauradas
                           if _recurso_de(r) and r.fecha_int}
            session.commit()
            remaining = self._pendientes_de_deshacer(session)
        if separadas or juntas_omitidas:
            # Ciclo 1, C-2: la accion, no su `description` (lleva el nombre).
            logger.info(
                "[undo] F-089 juntas separadas: lineas=%s documentos=%s "
                "omitidas=%s accion=%s", separadas, docs_separados,
                juntas_omitidas, action)
        if omitidos:
            logger.info(
                "[undo] %s fila(s) omitidas por congelacion (%s)",
                omitidos, description,
            )
        res = {"ok": True, "description": description,
               "remaining": remaining, "omitidos": omitidos,
               "action": action,
               "document_ids": [snap.get("id")
                                for snap in payload.get("documents", [])],
               "lineas_separadas": separadas,
               "documentos_separados": docs_separados}
        if action == "empleado":
            res["document_ids"] = partes_empleado
        if action in ACCIONES_DESHACER_EDICION:
            # F-089 (R24): los partes de la accion y los de las lineas
            # restauradas, para su recalculo.
            res["document_ids"] = list(dict.fromkeys(
                res["document_ids"] + partes_empleado))
        if action == ACCION_REGISTRO_CLASE:
            # F-085 (R11): los partes de los dias de las lineas restauradas,
            # de cualquier obra (el grupo que sv3 reparte por dia).
            res["document_ids"] = self.documentos_de_los_dias(pares_clase)
        if celda is not None:
            res.update(celda)
        # F-096 (R11): lo que anulo el deshacer (su recalculo es el suyo).
        res["repartos_anulados"] = sorted(set(anulados))
        return res

    def _deshacer_creadas(self, session, payload: dict, *,
                          actor: str | None) -> tuple[dict, int]:
        """F-049 (R26): papelera de las creadas de una `celda_edit` que
        siguen activas y libres, y `document_ids` y `afectadas` de esa
        celda ahora. Devuelve `(campos de la respuesta, omitidas)`.

        F-061 (R2, R3): bloquea los partes de las creadas antes de
        tocarlas y retira el que se queda sin lineas vivas.

        F-057 (R13, R14): `de_la_celda`, los demas partes de esa celda
        ahora (los que no estan en `document_ids`), para el mismo pedido.

        F-096 (R1, R6): antes de mandar ninguna a la papelera, anula los
        repartos de las que salen del grupo (`repartos_anulados`) o, con
        uno `aplicando`, `RepartoEnCursoError` sin escribir nada."""
        ahora = datetime.now(timezone.utc).isoformat()
        omitidas = 0
        creadas = [reg for rid in payload.get("creadas") or []
                   if (reg := session.get(ParteRegistroOrm, rid)) is not None]
        self._bloquear_documentos(session, {r.document_id for r in creadas})
        regs: list[ParteRegistroOrm] = []
        borradas: list[ParteRegistroOrm] = []
        for reg in creadas:
            regs.append(reg)
            if reg.deleted_at_utc:
                continue
            if _motivo_congelado_reg(reg) is not None:
                omitidas += 1
                continue
            borradas.append(reg)
        anulacion = self._anular_por_salida(
            session, borradas, actor=actor, accion=ANULA_DESHACER_CELDA)
        for reg in borradas:
            reg.deleted_at_utc = ahora
            reg.deleted_by = actor
        self._retirar_si_vacios(
            session, {r.document_id for r in borradas}, by=actor)
        for snap in payload.get("registros", []):
            reg = session.get(ParteRegistroOrm, snap.get("id"))
            if reg is not None:
                regs.append(reg)
        documentos = list(dict.fromkeys(
            [snap.get("document_id") for snap in payload.get("registros", [])]
            + [r.document_id for r in regs]))
        session.flush()
        celda = self._celdas_de(session, regs)
        document_ids = [d for d in documentos if d]
        de_la_celda = list(partes_restantes(                     # F-057
            (r.document_id for r in celda), document_ids))
        return ({"document_ids": document_ids, "de_la_celda": de_la_celda,
                 "afectadas": self._afectadas(session, celda),
                 "repartos_anulados": list(anulacion.reparto_ids)},
                omitidas)

    def _deshacer_reactivados(self, session, payload: dict, *,
                              actor: str | None = None) -> AnulacionReparto:
        """F-084 (R23): devuelve a inactivos los partes que recupero la
        accion. El que ya no esta activo (se descarto despues) o esta hoy
        congelado no se toca; el congelado ya cuenta en `omitidos`, porque
        toda `parte_recuperar` lleva su snapshot de documento.

        F-096 (R1, R6, R8): bloquea esos partes antes y anula los repartos
        de sus lineas activas en la misma transaccion (o, con uno
        `aplicando`, `RepartoEnCursoError` sin escribir nada)."""
        docs = self._bloquear_documentos(
            session, list(payload.get("reactivados") or []))
        apagar = [doc for doc in docs
                  if doc.is_active and _motivo_congelado_doc(doc) is None]
        anulacion = self._anular_por_salida(
            session, [r for d in apagar for r in d.registros], actor=actor,
            accion=ANULA_DESHACER_RECUPERAR)
        for doc in apagar:
            doc.is_active = False
        return anulacion

    @staticmethod
    def _sql_bloqueo_registros(documentos):
        """Ciclo 1, O5: `SELECT id ... FOR UPDATE` de las lineas de esos
        partes, por `id` ascendente (el orden del paso 1 de sv3). En SQLite
        el `FOR UPDATE` desaparece al compilar."""
        return (
            select(ParteRegistroOrm.id)
            .where(ParteRegistroOrm.document_id.in_(sorted(documentos)))
            .order_by(ParteRegistroOrm.id)
            .with_for_update()
        )

    @staticmethod
    def _juntas_ligadas(session, entrada: UndoLogOrm,
                        payload: dict) -> list[tuple[UndoLogOrm, dict]]:
        """F-089 (R20, DA6): las entradas de junta no deshechas posteriores
        a `entrada` que comparten con ella parte o linea, de la mas nueva a
        la mas vieja.

        Los partes de la accion son los de sus snapshots de documento, sus
        `reactivados` y los de sus lineas que existen; sus lineas, las de
        sus snapshots y sus `creadas` (una absorbida no existe hasta que se
        reinserta: va por su id). La relacion se cierra: una junta ligada
        aporta su parte y sus lineas, para que la que absorbio a su
        superviviente tambien se separe."""
        ids = {s.get("id") for s in payload.get("registros") or []}
        ids.update(payload.get("creadas") or [])
        ids.discard(None)
        docs = {s.get("id") for s in payload.get("documents") or []}
        docs.update(payload.get("reactivados") or [])
        if ids:
            # Solo columnas: ninguna linea entra aun en la sesion, asi que
            # nada queda viejo tras esperar el bloqueo de abajo.
            docs.update(session.scalars(
                select(ParteRegistroOrm.document_id)
                .where(ParteRegistroOrm.id.in_(sorted(ids)))))
        docs.discard(None)
        if docs:
            # Ciclo 2, C-4: el parte antes que sus lineas (el orden de
            # F-061). sv3 no bloquea partes, asi que no espera a nadie.
            session.execute(
                ParteReviewRepository._sql_bloqueo_documentos(docs)
            ).scalars().all()
            # Ciclo 1, O5: las lineas de esos partes, FOR UPDATE, ANTES de
            # leer las juntas: si sv3 esta escribiendo una, se espera a su
            # commit y la lectura de abajo ya la ve.
            session.execute(
                ParteReviewRepository._sql_bloqueo_registros(docs)).all()
        candidatas = [(e, _payload_de(e)) for e in session.execute(
            select(UndoLogOrm)
            .where(UndoLogOrm.undone.is_(False))
            .where(UndoLogOrm.action == ACCION_JUNTAR_LINEAS)
            .where(UndoLogOrm.id > entrada.id)
            .order_by(UndoLogOrm.id.desc())).scalars()]
        ligadas: set[int] = set()
        cambio = True
        while cambio:
            cambio = False
            for e, p in candidatas:
                propios = _ids_de_junta(p)
                if e.id in ligadas or not (p.get("documento") in docs
                                           or propios & ids):
                    continue
                ligadas.add(e.id)
                docs.add(p.get("documento"))
                ids |= propios
                cambio = True
        return [(e, p) for e, p in candidatas if e.id in ligadas]

    def _separar_juntas(self, session, ligadas: list[tuple[UndoLogOrm, dict]]
                        ) -> tuple[int, list[str], int, set[int]]:
        """F-089 (R20, R21): separa cada junta, de la mas nueva a la mas
        vieja, con sus partes bloqueados. Devuelve `(lineas reinsertadas,
        partes separados, juntas omitidas, ids a dejar sin partir)`: las
        absorbidas y las supervivientes. Toda entrada queda deshecha,
        tambien la omitida."""
        if not ligadas:
            return 0, [], 0, set()
        self._bloquear_documentos(
            session, [p.get("documento") for _e, p in ligadas])
        lineas, omitidas = 0, 0
        documentos: list[str] = []
        reinsertadas: set[int] = set()
        for entrada, payload in ligadas:
            for junta in payload.get("juntas") or []:
                ids = self._separar_una(session, junta)
                if ids is None:
                    omitidas += 1
                    continue
                lineas += len(ids) - 1
                reinsertadas.update(ids)
                documentos.append(payload.get("documento"))
            entrada.undone = True
        return (lineas, list(dict.fromkeys(d for d in documentos if d)),
                omitidas, reinsertadas)

    @staticmethod
    def _separar_una(session, junta: dict) -> list[int] | None:
        """F-089 (R20, R21): una junta. La superviviente vuelve a sus
        `horas` y `horas_orig` de antes de la junta (ciclo 1, C-1; una
        entrada sin ellas: a lo trabajado, sin partir), con sus
        `horas_extra_leidas` y sus marcas, y pierde sus `extra_auto`; cada
        absorbida vuelve con todas sus columnas y su id. `_sin_partir` las
        deja a todas sin partir DESPUES de los snapshots de la accion.
        Devuelve `[superviviente, absorbidas...]`; None (nada se toca) si
        la superviviente no existe, esta en la papelera o congelada
        (tambien por su pareja) o el id de una absorbida ya existe."""
        estado = junta.get("superviviente") or {}
        absorbidas = [a for a in junta.get("absorbidas") or []
                      if isinstance(a, dict) and a.get("id") is not None]
        sup = (session.get(ParteRegistroOrm, estado["id"])
               if estado.get("id") is not None else None)
        if (sup is None or sup.deleted_at_utc
                or _motivo_congelado_reg(sup) is not None):
            return None
        pareja = list(session.execute(
            select(ParteRegistroOrm)
            .where(ParteRegistroOrm.id != sup.id)
            .where(_igual(ParteRegistroOrm.document_id, sup.document_id))
            .where(_igual(ParteRegistroOrm.line_index, sup.line_index))
            .where(_igual(ParteRegistroOrm.empleado_line_no,
                          sup.empleado_line_no))
            .where(_igual(ParteRegistroOrm.fecha_int, sup.fecha_int))
        ).scalars())
        miembros = [r for r in pareja if r.extra_auto or (
            (r.tipo_hora or "").strip().lower() in ("", "normal"))]
        if any(_motivo_congelado_reg(r) is not None for r in miembros):
            return None
        if any(session.get(ParteRegistroOrm, a["id"]) is not None
               for a in absorbidas):
            return None
        if "horas" in estado:
            sup.horas = estado.get("horas")
            sup.horas_orig = estado.get("horas_orig")
        else:
            # Solo entradas anteriores al ciclo 1 (sin `horas`): nunca se
            # han escrito en produccion, porque F-089 no se ha desplegado.
            sup.horas = estado.get("trabajado")
            sup.horas_orig = None
        sup.horas_extra_leidas = estado.get("horas_extra_leidas")
        sup.partida_match_method = estado.get("partida_match_method")
        sup.hora_match_method = estado.get("hora_match_method")
        for r in pareja:
            if r.extra_auto:
                session.delete(r)
        for fila in absorbidas:
            session.add(ParteRegistroOrm(**{
                c: fila[c] for c in _COLUMNAS_REGISTRO if c in fila}))
        session.flush()
        return [sup.id] + [a["id"] for a in absorbidas]

    @staticmethod
    def _sin_partir(session, ids: set[int]) -> None:
        """F-089 (R20, ciclo 1 C-1): absorbidas y supervivientes quedan sin
        partir: `horas` = lo trabajado. Va DESPUES de los snapshots de la
        accion, que pueden devolverles las `horas` de cuando estaban
        partidas (la pieza ordinaria); con `horas_orig` aun puesto, lo
        trabajado no se pierde. Ciclo 2, C-3: `undo_last` no le pasa las
        restauradas por un snapshot con marcas (su `horas_orig` y su
        `extra_auto` ya son los de antes de la accion)."""
        for rid in sorted(ids):
            reg = session.get(ParteRegistroOrm, rid)
            if reg is None:
                continue
            if reg.horas_orig is not None:
                reg.horas = reg.horas_orig
            reg.horas_orig = None
            reg.extra_auto = False

    def _celdas_de(self, session, regs) -> list[ParteRegistroOrm]:
        """F-049: las celdas actuales de esas líneas (normalmente una) más
        las propias líneas, para calcular sus afectadas (R26)."""
        claves = {(obra_key_for_registro(r), worker_key_for_registro(r),
                   r.fecha_int) for r in regs if r.fecha_int}
        celda = {r.id: r for r in regs}
        for obra_key, worker_key, fecha_int in sorted(claves):
            for r in self._celda(session, obra_key, worker_key, fecha_int):
                celda.setdefault(r.id, r)
        return list(celda.values())

    def get_registro_recurso(self, registro_id: int) -> int | None:
        """recurso_ide del registro (para resolver su hora extra)."""
        with self._session_factory.create_session() as session:
            r = session.get(ParteRegistroOrm, registro_id)
            return r.recurso_ide if r is not None else None

    def get_registro_documento(self, registro_id: int) -> str | None:
        """F-089 (R16, R17): el parte de la linea, para pedir su recalculo
        (None si la linea no existe)."""
        with self._session_factory.create_session() as session:
            r = session.get(ParteRegistroOrm, registro_id)
            return r.document_id if r is not None else None

    def get_registro_leido(self, registro_id: int) -> str | None:
        with self._session_factory.create_session() as session:
            r = session.get(ParteRegistroOrm, registro_id)
            return r.trabajador_nombre_leido if r is not None else None

    def reassign_empleado_by_leido(
        self, *, nombre_leido: str, ide: int | None,
        codigo: str | None, nombre: str | None, dni: str | None,
        reside: int | None = None, documentos: list[str] | None = None,
    ) -> tuple[int, int]:
        """Reasigna el empleado a TODOS los registros activos cuyo nombre
        leido (normalizado) coincide, ESTEN o no casados (correccion).

        Devuelve (filas tocadas, omitidas por congelacion: R8). F-068
        (R17, R22): `documentos` como en `backfill_empleado`.
        """
        target = tm.normalize(nombre_leido)
        if not target:
            return 0, 0
        with self._session_factory.create_session() as session:
            stmt = (
                select(ParteRegistroOrm)
                .join(ParteDocumentOrm)
                .where(ParteRegistroOrm.deleted_at_utc.is_(None))
                .where(ParteDocumentOrm.is_active.is_(True))
            )
            affected, congeladas = _separar_congeladas([
                r for r in session.execute(stmt).scalars().all()
                if tm.normalize(r.trabajador_nombre_leido) == target
            ])
            if not affected:
                return 0, congeladas
            reg_snaps = [_reg_snapshot(r) for r in affected]
            alias_snaps = [self._alias_snapshot(session, target)]
            for r in affected:
                _poner_trabajador(r, ide=ide, codigo=codigo, nombre=nombre,
                                  dni=dni, reside=reside)
            self._record_undo(
                session, action="empleado",
                description=f"Reasignar '{nombre_leido}' → "
                            f"{nombre or codigo or ide} ({len(affected)} reg.)",
                registros=reg_snaps, aliases=alias_snaps,
            )
            partes = _documentos_de(affected)
            session.commit()
        if documentos is not None:
            documentos.extend(partes)
        return len(affected), congeladas

    def reassign_empleado_by_worker_key(
        self, *, worker_key: str, ide: int | None,
        codigo: str | None, nombre: str | None, dni: str | None,
        reside: int | None = None, documentos: list[str] | None = None,
    ) -> tuple[int, list[str], int]:
        """Reasigna todos los registros activos del grupo (worker_key).

        Devuelve (filas, nombres_leidos_distintos, omitidas por
        congelacion: R8); los nombres leidos sirven para escribir alias.
        F-068 (R17, R22): `documentos` como en `backfill_empleado`.
        """
        with self._session_factory.create_session() as session:
            stmt = (
                select(ParteRegistroOrm)
                .join(ParteDocumentOrm)
                .where(ParteRegistroOrm.deleted_at_utc.is_(None))
                .where(ParteDocumentOrm.is_active.is_(True))
            )
            affected, congeladas = _separar_congeladas([
                r for r in session.execute(stmt).scalars().all()
                if worker_key_for_registro(r) == worker_key
            ])
            if not affected:
                return 0, [], congeladas
            reg_snaps = [_reg_snapshot(r) for r in affected]
            leidos = sorted({
                r.trabajador_nombre_leido for r in affected
                if r.trabajador_nombre_leido
            })
            alias_snaps = [
                self._alias_snapshot(session, tm.normalize(l)) for l in leidos
            ]
            for r in affected:
                _poner_trabajador(r, ide=ide, codigo=codigo, nombre=nombre,
                                  dni=dni, reside=reside)
            self._record_undo(
                session, action="empleado",
                description=f"Reasignar trabajador → "
                            f"{nombre or codigo or ide} ({len(affected)} reg.)",
                registros=reg_snaps, aliases=alias_snaps,
            )
            partes = _documentos_de(affected)
            session.commit()
        if documentos is not None:
            documentos.extend(partes)
        return len(affected), leidos, congeladas

    def reassign_empleado_by_registro_ids(
        self, *, registro_ids: list[int], ide: int | None,
        codigo: str | None, nombre: str | None, dni: str | None,
        reside: int | None = None, documentos: list[str] | None = None,
    ) -> tuple[int, int]:
        """Reasigna el empleado SOLO a los registros indicados (activos).

        A diferencia de ``reassign_empleado_by_leido`` (que afecta a TODOS los
        registros con el mismo nombre leido), esto acota el cambio exactamente
        a ``registro_ids`` y NO crea alias: es una correccion por linea, no una
        regla de mapeo nombre->empleado. F-068 (R17, R22): `documentos`
        como en `backfill_empleado`.
        """
        ids = [int(x) for x in registro_ids if x is not None]
        if not ids:
            return 0, 0
        with self._session_factory.create_session() as session:
            stmt = (
                select(ParteRegistroOrm)
                .join(ParteDocumentOrm)
                .where(ParteRegistroOrm.id.in_(ids))
                .where(ParteRegistroOrm.deleted_at_utc.is_(None))
                .where(ParteDocumentOrm.is_active.is_(True))
            )
            affected, congeladas = _separar_congeladas(
                list(session.execute(stmt).scalars().all()))
            if not affected:
                return 0, congeladas
            reg_snaps = [_reg_snapshot(r) for r in affected]
            for r in affected:
                _poner_trabajador(r, ide=ide, codigo=codigo, nombre=nombre,
                                  dni=dni, reside=reside)
            self._record_undo(
                session, action="empleado",
                description=f"Reasignar {len(affected)} línea(s) → "
                            f"{nombre or codigo or ide}",
                registros=reg_snaps,
            )
            partes = _documentos_de(affected)
            session.commit()
        if documentos is not None:
            documentos.extend(partes)
        return len(affected), congeladas

    def get_sharepoint_ref(self, document_id: str) -> dict | None:
        """Datos para descargar el PDF de SharePoint por Graph."""
        with self._session_factory.create_session() as session:
            doc = session.get(ParteDocumentOrm, document_id)
            if doc is None:
                return None
            return {
                "drive_id": doc.sharepoint_drive_id,
                "item_id": doc.sharepoint_item_id,
                "url": doc.sharepoint_url,
                "filename": doc.source_filename,
            }

    # ----------------------------------------------------------------- #
    # Edicion de cabecera del parte (fecha / obra). Propaga a los
    # registros (desnormalizados) para que la vista de Trabajadores y el
    # calendario queden consistentes.
    # ----------------------------------------------------------------- #
    def update_parte_fecha(
        self, *, document_id: str, fecha_iso: str, fecha_int: int
    ) -> bool:
        with self._session_factory.create_session() as session:
            doc = session.get(ParteDocumentOrm, document_id)
            if doc is None:
                return False
            _exigir_doc_editable(doc)   # F-004 R6
            doc_snap = _doc_snapshot(doc)
            reg_snaps = [_reg_snapshot(r) for r in doc.registros]
            old = doc.fecha
            doc.fecha = fecha_iso
            doc.fecha_int = fecha_int
            for reg in doc.registros:
                reg.fecha = fecha_iso
                reg.fecha_int = fecha_int
            self._record_undo(
                session, action="parte_fecha",
                description=f"Cambiar fecha del parte {doc.obra_codigo or ''} "
                            f"({old or '?'} → {fecha_iso})",
                documents=[doc_snap], registros=reg_snaps,
            )
            session.commit()
        return True

    def update_parte_obra(
        self,
        *,
        document_id: str,
        obra_ide: int | None,
        obra_codigo: str | None,
        obra_nombre: str | None,
        entrada: Any = None,
    ) -> list[dict] | None:
        """Cambia la obra del parte (y de sus registros). Devuelve la lista
        de partidas a RE-CASAR contra la obra nueva (None si el parte no
        existe): los ide de partida del presupuesto viejo no valen en el
        nuevo aunque el codigo coincida.

        F-072: con `entrada` (R27), la obra es la agrupada y las lineas no
        congeladas reciben la partida y la marca de la entrada; nada que
        re-casar. Una linea que SALE de una entrada (R29) no se re-casa:
        queda en `sin` (su partida leida no es de la obra nueva)."""
        with self._session_factory.create_session() as session:
            doc = session.get(ParteDocumentOrm, document_id)
            if doc is None:
                return False
            _exigir_doc_editable(doc)   # F-004 R6
            _exigir_sin_recalculo(doc)   # F-043 R38
            doc_snap = _doc_snapshot(doc)
            reg_snaps = [_reg_snapshot(r) for r in doc.registros]
            doc.obra_ide = obra_ide
            doc.obra_codigo = obra_codigo
            doc.obra_nombre = obra_nombre
            doc.obra_match_method = "manual"
            doc.obra_match_score = 1.0
            objetivos: list[dict] = []
            for reg in doc.registros:
                era_entrada = es_de_entrada(reg)
                reg.obra_ide = obra_ide
                reg.obra_codigo = obra_codigo
                reg.obra_nombre = obra_nombre
                if entrada is not None:             # F-072 (R27)
                    if _motivo_congelado_reg(reg) is None:
                        _poner_entrada(reg, entrada)
                    continue
                if era_entrada:                     # F-072 (R29)
                    objetivos.append({
                        "registro_id": reg.id, "objetivo_cod": None,
                        "metodo_previo": reg.partida_match_method,
                        "score_previo": reg.partida_match_score,
                    })
                    for campo in _CAMPOS_PARTIDA_ENTRADA:
                        setattr(reg, campo, None)
                    reg.partida_match_method = "sin"
                    continue
                # La partida pertenece al presupuesto de la obra ANTERIOR:
                # su ide (paride) no vale en la nueva aunque el codigo
                # coincida. Se limpia y se re-casa contra la obra nueva.
                if reg.partida_ide or reg.partida_cod or reg.partida:
                    objetivos.append({
                        "registro_id": reg.id,
                        # criterio de re-casado: la leida del parte si
                        # existe; si no, el codigo que tenia asignado.
                        "objetivo_cod": reg.partida or reg.partida_cod,
                        "metodo_previo": reg.partida_match_method,
                        "score_previo": reg.partida_match_score,
                    })
                reg.partida_ide = None
                reg.partida_cod = None
                reg.partida_res = None
                reg.partida_capitulo = None
                reg.partida_match_method = None
                reg.partida_match_score = None
            self._record_undo(
                session, action="parte_obra",
                description=f"Cambiar obra del parte → {obra_codigo or obra_nombre or '?'}",
                documents=[doc_snap], registros=reg_snaps,
            )
            session.commit()
        return objetivos

    # ----------------------------------------------------------------- #
    # Estado del parte (documento).
    # ----------------------------------------------------------------- #
    def approve_document(self, *, document_id: str, approved_by: str | None) -> bool:
        """F-046 (R36, DA13): no se aprueba un parte con lineas de un dia
        con reparto `pendiente`, `aplicando` o `rechazado`: aprobarlo
        congelaria el ideal sin que nadie lo decidiera."""
        with self._session_factory.create_session() as session:
            doc = session.get(ParteDocumentOrm, document_id)
            if doc is not None:
                activas = [r for r in doc.registros if not r.deleted_at_utc]
                if self._filas_reparto(session, self._claves_de(activas),
                                       ESTADOS_BLOQUEAN):
                    raise RepartoPendienteError()
                # F-047 (R16, DA3-B): ni un parte nuevo en espera: sv3 no
                # reparte lo aprobado. Mismo motivo que el 409 de F-043.
                if _parte_nuevo_en_espera(doc):
                    raise RecalculandoError()
        return self._set_approval(document_id, True, approved_by)

    # ----------------------------------------------------------------- #
    # F-046: reparto pendiente (aviso, decision humana y CAS).
    # sv3 crea y materializa `reparto_pendiente`; el portal lo ensena y
    # recoge «Aplicar» / «Mantener lo registrado». Toda transicion es CAS
    # sobre `estado` (sv4 corre con varias replicas: nunca un lock de
    # proceso, R-h). Las decisiones NO entran en `undo_log` (DA16).
    # ----------------------------------------------------------------- #
    @staticmethod
    def _claves_de(regs) -> set[tuple[int, int]]:
        """(recurso, fecha) de esas lineas: la clave del grupo de sv3."""
        return {(int(r.recurso_ide), int(r.fecha_int)) for r in regs
                if r.recurso_ide and r.fecha_int}

    @staticmethod
    def _filas_reparto(session, claves: set[tuple[int, int]],
                       estados) -> list[RepartoPendienteOrm]:
        """Los repartos de esos grupos en esos estados."""
        if not claves:
            return []
        filas = session.execute(
            select(RepartoPendienteOrm)
            .where(RepartoPendienteOrm.recurso_ide.in_(
                sorted({c[0] for c in claves})))
            .where(RepartoPendienteOrm.fecha_int.in_(
                sorted({c[1] for c in claves})))
            .where(RepartoPendienteOrm.estado.in_(list(estados)))
            .order_by(RepartoPendienteOrm.id)).scalars().all()
        return [f for f in filas if (f.recurso_ide, f.fecha_int) in claves]

    def _anular_por_salida(self, session, regs, *, actor: str | None,
                           accion: str) -> AnulacionReparto:
        """F-096 (R1, R4-R7, R9): anula los repartos de los que salen
        `regs`, dentro de la transaccion de quien llama.

        Quien llama ya tiene bloqueados (R8) los partes de `regs` y aun no
        ha escrito nada: si un reparto `aplicando` tiene en `ids_grupo`
        alguna de las que salen, `RepartoEnCursoError` y no se escribe
        nada (R6). Solo cuentan las lineas que siguen en el grupo (fuera
        de la papelera y de parte activo): sacar lo que ya estaba fuera no
        anula nada (R3). Cada `pendiente`/`rechazado` con alguna en su
        `ids_grupo` pasa a `obsoleto` por CAS (R7), con
        `resultado.anulado` y sin perder reservas ni respuesta de sv5
        (R9). No entra en `undo_log`."""
        salen = [r for r in regs
                 if r is not None and not r.deleted_at_utc
                 and r.document is not None and r.document.is_active]
        if not salen:
            return AnulacionReparto()
        ids_salen = {int(r.id) for r in salen}
        filas = self._filas_reparto(
            session, self._claves_de(salen),
            (*ESTADOS_ANULABLES, ESTADO_APLICANDO))
        if not filas:
            return AnulacionReparto()
        por_id = {int(f.id): f for f in filas}
        anulables, en_curso = repartos_afectados(
            [{"id": f.id, "estado": f.estado,
              "ids_grupo": self._json(f.cambios).get("ids_grupo")}
             for f in filas], ids_salen)
        if en_curso:
            raise RepartoEnCursoError()
        ahora = datetime.now(timezone.utc).isoformat()
        anulados: list[int] = []
        claves: set[tuple[int, int]] = set()
        for rid in anulables:
            fila = por_id[rid]
            grupo = {int(i) for i in
                     self._json(fila.cambios).get("ids_grupo") or []}
            resultado = self._json(fila.resultado)
            resultado["anulado"] = {
                "por": actor, "at_utc": ahora, "accion": accion,
                "registro_ids": sorted(ids_salen & grupo)}
            res = session.execute(
                update(RepartoPendienteOrm)
                .where(RepartoPendienteOrm.id == rid,
                       RepartoPendienteOrm.estado.in_(
                           list(ESTADOS_ANULABLES)))
                .values(estado=REPARTO_OBSOLETO,
                        resultado=json.dumps(resultado),
                        actualizado_at_utc=ahora)
                .execution_options(synchronize_session=False))
            if res.rowcount != 1:
                continue        # R7: sv3 u otro usuario ya lo cambio
            anulados.append(rid)
            claves.add((int(fila.recurso_ide), int(fila.fecha_int)))
            logger.info(
                "[reparto] reparto %s anulado (recurso=%s fecha=%s "
                "accion=%s lineas=%s, por %s)", rid, fila.recurso_ide,
                fila.fecha_int, accion, sorted(ids_salen & grupo), actor)
        if not anulados:
            return AnulacionReparto()
        tocados = {r.document_id for r in salen}
        restantes = self._documentos_del_grupo(session, claves, ids_salen)
        return AnulacionReparto(
            reparto_ids=tuple(anulados),
            documentos_restantes=tuple(sorted(restantes - tocados)),
            documentos_tocados=tuple(sorted(restantes & tocados)))

    @staticmethod
    def _documentos_del_grupo(session, claves: set[tuple[int, int]],
                              fuera: set[int]) -> set[str]:
        """F-096 (R10): los partes activos con alguna linea activa de esos
        grupos que no este en `fuera` (las que la accion saca)."""
        if not claves:
            return set()
        filas = session.execute(
            select(ParteRegistroOrm.id, ParteRegistroOrm.document_id,
                   ParteRegistroOrm.recurso_ide, ParteRegistroOrm.fecha_int)
            .join(ParteDocumentOrm)
            .where(ParteDocumentOrm.is_active.is_(True))
            .where(ParteRegistroOrm.deleted_at_utc.is_(None))
            .where(ParteRegistroOrm.recurso_ide.in_(
                sorted({c[0] for c in claves})))
            .where(ParteRegistroOrm.fecha_int.in_(
                sorted({c[1] for c in claves})))).all()
        return {f.document_id for f in filas
                if (f.recurso_ide, f.fecha_int) in claves
                and int(f.id) not in fuera}

    @staticmethod
    def _lineas_activas(session, ids) -> list[ParteRegistroOrm]:
        """Las lineas de esos ids fuera de la papelera y de un parte
        activo, en lotes de `LOTE_IDS_CONSULTA`."""
        orden = sorted({int(i) for i in ids if i})
        out: list[ParteRegistroOrm] = []
        for i in range(0, len(orden), LOTE_IDS_CONSULTA):
            out.extend(session.execute(
                select(ParteRegistroOrm)
                .join(ParteDocumentOrm)
                .where(ParteDocumentOrm.is_active.is_(True))
                .where(ParteRegistroOrm.deleted_at_utc.is_(None))
                .where(ParteRegistroOrm.id.in_(
                    orden[i:i + LOTE_IDS_CONSULTA]))).scalars().all())
        return out

    @staticmethod
    def _json(texto: str | None) -> dict:
        try:
            datos = json.loads(texto or "{}")
        except (TypeError, ValueError):
            return {}
        return datos if isinstance(datos, dict) else {}

    def _reparto_dict(self, session, fila: RepartoPendienteOrm,
                      registro_ids=()) -> dict[str, Any]:
        """El reparto para el aviso y para sv5: cada cambio con el parte de
        Sigrid de su linea (`parte_cod`) y, si es una extra nueva, lo que
        el registro necesita de su base (recurso, fecha, partida, obra y
        codigo de hora extra)."""
        datos = self._json(fila.cambios)
        cambios: list[dict] = []
        for c in datos.get("cambios") or []:
            c = dict(c)
            rid, base = c.get("registro_id"), c.get("base_registro_id")
            ref = session.get(ParteRegistroOrm,
                              int(rid if rid is not None else base or 0))
            if ref is not None:
                c.setdefault("parte_cod", ref.sigrid_parte_cod)
                if rid is None:
                    for campo in ("recurso_ide", "fecha_int", "partida_ide",
                                  "partida_cod", "obra_ide", "obra_codigo"):
                        c.setdefault(campo, getattr(ref, campo))
                    # F-072 (enmienda b): la marca de entrada de la base.
                    if ref.partida_match_method in MARCAS_ENTRADA:
                        c.setdefault("partida_metodo",
                                     ref.partida_match_method)
            if rid is None:
                hora = c.get("hora_ext") or {}
                c.setdefault("hora_ide", hora.get("ide"))
                c.setdefault("hora_codigo", hora.get("cod"))
            cambios.append(c)
        ids_grupo = [int(i) for i in datos.get("ids_grupo") or []]
        docs = {reg.document_id for reg in
                (session.get(ParteRegistroOrm, i) for i in ids_grupo)
                if reg is not None}
        return {
            "id": fila.id, "estado": fila.estado,
            "recurso_ide": fila.recurso_ide, "fecha_int": fila.fecha_int,
            "firma": fila.firma, "error": fila.error,
            "decision": fila.decision, "decidido_por": fila.decidido_por,
            "cambios": cambios, "ids_grupo": ids_grupo,
            "registro_ids": sorted(int(i) for i in registro_ids),
            "reservas": dict(self._json(fila.resultado).get("reservas")
                             or {}),
            "document_ids": sorted(docs),
        }

    def repartos_de_registros(self, ids,
                              estados=ESTADOS_BLOQUEAN) -> list[dict]:
        """R30: los repartos vivos (por defecto los que bloquean el
        registro) de los grupos de esas lineas; `registro_ids` son las de
        `ids` que caen en cada uno."""
        with self._session_factory.create_session() as session:
            regs = self._lineas_activas(session, ids)
            out = []
            for f in self._filas_reparto(session, self._claves_de(regs),
                                         estados):
                propias = [r.id for r in regs
                           if (r.recurso_ide, r.fecha_int)
                           == (f.recurso_ide, f.fecha_int)]
                out.append(self._reparto_dict(session, f, propias))
            return out

    def registros_con_reparto(self, ids) -> set[int]:
        """R37: las de esas lineas cuyo dia tiene un reparto `pendiente`,
        `aplicando` o `rechazado` (las vistas las marcan)."""
        with self._session_factory.create_session() as session:
            regs = self._lineas_activas(session, ids)
            claves = {(f.recurso_ide, f.fecha_int) for f in
                      self._filas_reparto(session, self._claves_de(regs),
                                          ESTADOS_BLOQUEAN)}
            return {r.id for r in regs
                    if (r.recurso_ide, r.fecha_int) in claves}

    def _excluidas_reparto(self, session, regs,
                           decididos: frozenset[int]) -> dict[int, str]:
        """R32: las lineas de `regs` que no viajan por su reparto."""
        filas = self._filas_reparto(session, self._claves_de(regs),
                                    ESTADOS_BLOQUEAN)
        return excluidas_por_reparto(
            [{"id": f.id, "estado": f.estado,
              "registro_ids": [r.id for r in regs
                               if (r.recurso_ide, r.fecha_int)
                               == (f.recurso_ide, f.fecha_int)]}
             for f in filas],
            {int(i): DECISION_APLICAR for i in decididos})

    @staticmethod
    def _reservar_id(session, ya: dict) -> int:
        """R33 (DA5): un `registro_id` para la extra nueva, de la secuencia
        de `parte_registros` (sv3 la creara con el, R15). Sin PostgreSQL
        (SQLite de los tests) no hay secuencia: el siguiente al mayor id de
        las lineas y de las reservas ya hechas."""
        if session.get_bind().dialect.name == "postgresql":
            return int(session.execute(text(
                "SELECT nextval(pg_get_serial_sequence("
                "'parte_registros', 'id'))")).scalar())
        maximo = session.execute(
            select(func.max(ParteRegistroOrm.id))).scalar() or 0
        return max([int(maximo), *(int(v) for v in ya.values())]) + 1

    def iniciar_aplicacion(self, reparto_id: int, *,
                           actor: str | None) -> dict:
        """R33 (1-2): `pendiente` (o `aplicando`, reintento de R34) ->
        `aplicando` por CAS, SOLO si sus lineas siguen con las horas y el
        estado «antes», el dia no tiene lineas nuevas ni le faltan, y
        ningun parte del dia esta en espera de sv3 (F-043). Reserva los ids
        de las extras nuevas (los de un intento anterior se conservan). Si
        algo no cuadra, `RepartoCambiadoError` (409) sin tocar nada.

        F-096 (R15-R17): todo en UNA transaccion, con los partes de las
        lineas activas del grupo y de `ids_grupo` bloqueados (`FOR
        UPDATE`, por id ascendente, como los borrados) ANTES de comprobar
        nada: un borrado concurrente espera o ya esta confirmado y se ve.
        Con `foto` (la escribe sv3 al proponer), cada linea debe seguir
        como en ella (`diferencia_foto`); sin ella (los anteriores a
        F-096), WARNING y solo lo de F-046. La llamada a sv5 va fuera."""
        with self._session_factory.create_session() as session:
            fila = session.get(RepartoPendienteOrm, reparto_id)
            if fila is None:
                raise RepartoCambiadoError("el reparto ya no existe")
            self._bloquear_documentos(session, self._documentos_a_bloquear(
                session, fila.recurso_ide, fila.fecha_int,
                self._json(fila.cambios).get("ids_grupo") or []))
            # Lo que valga es lo que dejo quien tenia el bloqueo.
            fila = session.get(RepartoPendienteOrm, reparto_id,
                               populate_existing=True)
            if fila is None:
                raise RepartoCambiadoError("el reparto ya no existe")
            if fila.estado not in (REPARTO_PENDIENTE, REPARTO_APLICANDO):
                raise RepartoCambiadoError(
                    f"el reparto ya no esta pendiente (esta {fila.estado}): "
                    "recarga la pagina")
            datos = self._json(fila.cambios)
            for c in datos.get("cambios") or []:
                if c.get("registro_id") is None:
                    continue
                reg = session.get(ParteRegistroOrm, int(c["registro_id"]))
                if reg is None or reg.deleted_at_utc:
                    raise RepartoCambiadoError(
                        f"la linea {c['registro_id']} ya no esta en el "
                        "portal: recarga la pagina")
                if abs(float(reg.horas or 0.0) - float(c["antes"])) > 1e-6:
                    raise RepartoCambiadoError(
                        f"la linea {reg.id} cambio: tiene "
                        f"{float(reg.horas or 0.0):g} h y el aviso decia "
                        f"{float(c['antes']):g} h; recarga la pagina")
                if _estado_norm(reg.sigrid_estado) != _estado_norm(
                        c.get("sigrid_estado")):
                    raise RepartoCambiadoError(
                        f"la linea {reg.id} cambio de estado en Sigrid: "
                        "recarga la pagina")
            actuales = session.execute(
                select(ParteRegistroOrm).join(ParteDocumentOrm)
                .where(ParteDocumentOrm.is_active.is_(True))
                .where(ParteRegistroOrm.deleted_at_utc.is_(None))
                .where(ParteRegistroOrm.recurso_ide == fila.recurso_ide)
                .where(ParteRegistroOrm.fecha_int == fila.fecha_int)
            ).scalars().all()
            grupo = {int(i) for i in datos.get("ids_grupo") or []}
            # Las extras automaticas de lo libre las rehace sv3 en cada
            # pasada (ids nuevos): no son lineas nuevas del dia.
            nuevas = sorted(r.id for r in actuales
                            if r.id not in grupo and not r.extra_auto)
            if nuevas:
                raise RepartoCambiadoError(
                    f"el dia tiene lineas nuevas ({', '.join(map(str, nuevas))}"
                    "): recarga la pagina y vuelve a decidir")
            faltan = sorted(grupo - {r.id for r in actuales})
            if faltan:
                raise RepartoCambiadoError(
                    f"faltan lineas del dia ({', '.join(map(str, faltan))}): "
                    "recarga la pagina")
            self._comprobar_foto(fila, datos, actuales)
            if self._alguno_en_espera(
                    {r.document for r in actuales if r.document is not None}):
                raise RepartoCambiadoError(
                    "un parte de ese dia se esta recalculando: espera unos "
                    "segundos y vuelve a intentarlo")
            ahora = datetime.now(timezone.utc).isoformat()
            res = session.execute(
                update(RepartoPendienteOrm)
                .where(RepartoPendienteOrm.id == reparto_id,
                       RepartoPendienteOrm.estado.in_(
                           [REPARTO_PENDIENTE, REPARTO_APLICANDO]))
                .values(estado=REPARTO_APLICANDO, decision=DECISION_APLICAR,
                        decidido_por=actor, decidido_at_utc=ahora,
                        error=None, actualizado_at_utc=ahora)
                .execution_options(synchronize_session=False))
            if res.rowcount != 1:
                session.rollback()
                raise RepartoCambiadoError(
                    "otro usuario decidio este reparto: recarga la pagina")
            resultado = self._json(fila.resultado)
            reservas = dict(resultado.get("reservas") or {})
            for c in datos.get("cambios") or []:
                clave = str(c.get("base_registro_id"))
                if c.get("registro_id") is None and clave not in reservas:
                    reservas[clave] = self._reservar_id(session, reservas)
            resultado["reservas"] = reservas
            session.execute(
                update(RepartoPendienteOrm)
                .where(RepartoPendienteOrm.id == reparto_id)
                .values(resultado=json.dumps(resultado))
                .execution_options(synchronize_session=False))
            session.commit()
            logger.info("[reparto] reparto %s -> aplicando (por %s, "
                        "reservas=%s)", reparto_id, actor, reservas)
            session.expire_all()
            return self._reparto_dict(
                session, session.get(RepartoPendienteOrm, reparto_id))

    @staticmethod
    def _documentos_a_bloquear(session, recurso_ide, fecha_int,
                               ids_grupo) -> set[str]:
        """F-096 (R15): los partes de las lineas activas del grupo y los de
        `ids_grupo` (esten donde esten): los que bloquean los borrados que
        pueden sacar una linea de este reparto. Solo columnas: nada entra
        en la sesion antes del bloqueo."""
        activos = session.scalars(
            select(ParteRegistroOrm.document_id).join(ParteDocumentOrm)
            .where(ParteDocumentOrm.is_active.is_(True))
            .where(ParteRegistroOrm.deleted_at_utc.is_(None))
            .where(ParteRegistroOrm.recurso_ide == recurso_ide)
            .where(ParteRegistroOrm.fecha_int == fecha_int)).all()
        ids = sorted({int(i) for i in ids_grupo})
        del_grupo: list[str] = []
        for i in range(0, len(ids), LOTE_IDS_CONSULTA):
            del_grupo.extend(session.scalars(
                select(ParteRegistroOrm.document_id)
                .where(ParteRegistroOrm.id.in_(
                    ids[i:i + LOTE_IDS_CONSULTA]))).all())
        return set(activos) | set(del_grupo)

    @staticmethod
    def _comprobar_foto(fila: RepartoPendienteOrm, datos: dict,
                        actuales) -> None:
        """F-096 (R16, R17): con `foto`, 409 si alguna linea cambio desde
        la propuesta; sin ella, WARNING y nada mas (F-046)."""
        foto = datos.get("foto")
        if not isinstance(foto, dict):
            logger.warning(
                "[reparto] reparto %s sin foto (anterior a F-096): solo las "
                "comprobaciones de F-046", fila.id)
            return
        motivo = diferencia_foto(foto, {
            r.id: {"horas": r.horas, "tipo_hora": r.tipo_hora,
                   "sigrid_estado": r.sigrid_estado} for r in actuales})
        if motivo is not None:
            raise RepartoCambiadoError(motivo)

    @staticmethod
    def _alguno_en_espera(docs) -> bool:
        """F-043 con los partes ya bloqueados (F-096 R15): alguno activo
        con su recalculo `pendiente` (la regla de `documentos_en_espera`)."""
        ahora = _ahora_utc()
        return any(
            d.is_active and estado_seguimiento(
                d.recalculo_pedido_id, d.recalculo_terminado_id,
                d.recalculo_pedido_at_utc, ahora) == ESTADO_PENDIENTE
            for d in docs)

    def cerrar_aplicacion(self, reparto_id: int, *, ok: bool | None,
                          sv5: dict | None, error: str | None,
                          actor: str | None) -> str:
        """R33 (4), R34: `aplicando` -> `aplicado` (ok), -> `pendiente` con
        el error (sv5 lo rechazo: nada escrito) o se queda `aplicando` con
        el error (sin respuesta: el reintento es seguro, R26). Guarda la
        respuesta de sv5 junto a las reservas. Devuelve el estado final."""
        nuevo = (REPARTO_APLICADO if ok is True
                 else REPARTO_PENDIENTE if ok is False else REPARTO_APLICANDO)
        ahora = datetime.now(timezone.utc).isoformat()
        with self._session_factory.create_session() as session:
            fila = session.get(RepartoPendienteOrm, reparto_id)
            if fila is None:
                return ""
            resultado = self._json(fila.resultado)
            if sv5 is not None:
                resultado["sv5"] = sv5
            res = session.execute(
                update(RepartoPendienteOrm)
                .where(RepartoPendienteOrm.id == reparto_id,
                       RepartoPendienteOrm.estado == REPARTO_APLICANDO)
                .values(estado=nuevo, resultado=json.dumps(resultado),
                        error=None if ok else ((error or "")[:255] or None),
                        actualizado_at_utc=ahora)
                .execution_options(synchronize_session=False))
            session.commit()
            if res.rowcount != 1:
                session.expire_all()
                return session.get(RepartoPendienteOrm, reparto_id).estado
        logger.info("[reparto] reparto %s -> %s (por %s)%s", reparto_id,
                    nuevo, actor, f": {error}" if error and not ok else "")
        return nuevo

    def rechazar_reparto(self, reparto_id: int, *,
                         actor: str | None) -> dict:
        """R35: «Mantener lo registrado». `pendiente` -> `rechazado` por CAS
        (repetirlo no hace nada). Devuelve el reparto con
        `documentos_libres`: los partes de sus lineas NO congeladas, a los
        que hay que pedir el recalculo seguido."""
        ahora = datetime.now(timezone.utc).isoformat()
        with self._session_factory.create_session() as session:
            fila = session.get(RepartoPendienteOrm, reparto_id)
            if fila is None:
                raise RepartoCambiadoError("el reparto ya no existe")
            if fila.estado != REPARTO_RECHAZADO:
                res = session.execute(
                    update(RepartoPendienteOrm)
                    .where(RepartoPendienteOrm.id == reparto_id,
                           RepartoPendienteOrm.estado == REPARTO_PENDIENTE)
                    .values(estado=REPARTO_RECHAZADO,
                            decision=DECISION_MANTENER, decidido_por=actor,
                            decidido_at_utc=ahora, actualizado_at_utc=ahora)
                    .execution_options(synchronize_session=False))
                if res.rowcount != 1:
                    session.rollback()
                    raise RepartoCambiadoError(
                        f"el reparto ya no esta pendiente (esta "
                        f"{fila.estado}): recarga la pagina")
                session.commit()
                logger.info("[reparto] reparto %s -> rechazado (por %s)",
                            reparto_id, actor)
            session.expire_all()
            fila = session.get(RepartoPendienteOrm, reparto_id)
            libres = set()
            for i in self._json(fila.cambios).get("ids_grupo") or []:
                reg = session.get(ParteRegistroOrm, int(i))
                if reg is not None and motivo_congelacion_linea(
                        doc_aprobado=bool(reg.document.approved),
                        sigrid_estado=reg.sigrid_estado) is None:
                    libres.add(reg.document_id)
            return dict(self._reparto_dict(session, fila),
                        documentos_libres=sorted(libres))

    # ------------------------------------------------------------------ #
    # F-056: franquicia de extras (`franquicia_ajuste`). La decision humana
    # y lo ultimo que respondio sv5; X NO vive aqui (campo extendido).
    # ------------------------------------------------------------------ #
    def lineas_trabajador_periodo(self, recurso_ide: int, inicio: int,
                                  fin: int) -> list[dict]:
        """R7, R12: las lineas activas del trabajador entre `inicio` y `fin`
        (`YYYYMMDD`, incluidos): las de su recurso y las de cualquier otro
        recurso de la misma persona (por DNI), para ver si tiene extras con
        mas de uno (DA16). Sin la papelera ni documentos borrados."""
        with self._session_factory.create_session() as session:
            dnis = [d for d in session.execute(
                select(ParteRegistroOrm.empleado_dni).distinct()
                .where(ParteRegistroOrm.recurso_ide == int(recurso_ide))
                .where(ParteRegistroOrm.empleado_dni.isnot(None))
            ).scalars().all() if d]
            quien = ParteRegistroOrm.recurso_ide == int(recurso_ide)
            if dnis:
                quien = or_(quien, ParteRegistroOrm.empleado_dni.in_(dnis))
            regs = session.execute(
                select(ParteRegistroOrm).join(ParteDocumentOrm)
                .where(ParteDocumentOrm.is_active.is_(True))
                .where(ParteRegistroOrm.deleted_at_utc.is_(None))
                .where(ParteRegistroOrm.fecha_int >= int(inicio))
                .where(ParteRegistroOrm.fecha_int <= int(fin))
                .where(quien)
                .order_by(ParteRegistroOrm.fecha_int, ParteRegistroOrm.id)
            ).scalars().all()
            return [{
                "registro_id": x.id, "fecha_int": int(x.fecha_int or 0),
                "recurso_ide": x.recurso_ide, "dni": x.empleado_dni,
                "candef": x.hora_candef,
                "tipo_hora": "extra" if _is_extra(x) else x.tipo_hora,
                "es_incidencia": bool(x.es_incidencia),
                "horas": float(x.horas or 0.0), "obra_ide": x.obra_ide,
                "obra_codigo": x.obra_codigo, "partida_ide": x.partida_ide,
                "partida_cod": x.partida_cod,
                # F-072 (enmienda b): la marca de entrada de la linea base.
                "partida_metodo": x.partida_match_method,
                "sigrid_estado": _estado_norm(x.sigrid_estado),
            } for x in regs]

    def recurso_fechas_de(self, registro_ids) -> list[tuple[int, int]]:
        """R15: `(recurso_ide, fecha_int)` de esas lineas activas (sin la
        papelera ni documentos borrados), para saber que claves de
        franquicia son de la seleccion. Incluye las ya registradas."""
        ids = sorted({int(i) for i in registro_ids or []})
        if not ids:
            return []
        out: set[tuple[int, int]] = set()
        with self._session_factory.create_session() as session:
            for i in range(0, len(ids), 500):
                out.update(session.execute(
                    select(ParteRegistroOrm.recurso_ide,
                           ParteRegistroOrm.fecha_int)
                    .join(ParteDocumentOrm)
                    .where(ParteRegistroOrm.id.in_(ids[i:i + 500]))
                    .where(ParteDocumentOrm.is_active.is_(True))
                    .where(ParteRegistroOrm.deleted_at_utc.is_(None))
                    .where(ParteRegistroOrm.recurso_ide.isnot(None))
                ).tuples().all())
        return sorted((int(r), int(f or 0)) for r, f in out)

    def encolados_de(self, recurso_ide: int, inicio: int, fin: int) -> int:
        """R18: lineas del trabajador y periodo aun en `encolado`."""
        return sum(1 for x in self.lineas_trabajador_periodo(
            recurso_ide, inicio, fin) if x["sigrid_estado"] == "encolado")

    @staticmethod
    def _fila_ajuste(session, recurso_ide: int,
                     periodo: str) -> FranquiciaAjusteOrm | None:
        return session.execute(
            select(FranquiciaAjusteOrm)
            .where(FranquiciaAjusteOrm.recurso_ide == int(recurso_ide))
            .where(FranquiciaAjusteOrm.periodo == str(periodo))
        ).scalars().first()

    @staticmethod
    def _ajuste_dict(f: FranquiciaAjusteOrm) -> dict[str, Any]:
        return {
            "id": f.id, "recurso_ide": f.recurso_ide, "periodo": f.periodo,
            "fecha_int": f.fecha_int, "obra_ide": f.obra_ide,
            "obra_codigo": f.obra_codigo, "partida_ide": f.partida_ide,
            "partida_cod": f.partida_cod, "franquicia": f.franquicia,
            "extras": f.extras, "ajuste": f.ajuste, "estado": f.estado,
            "decision": f.decision, "hmores_ide": f.hmores_ide,
            "hmoide": f.hmoide, "parte_cod": f.parte_cod, "error": f.error,
            "decidido_por": f.decidido_por, "aplicado_por": f.aplicado_por,
            "decidido_at_utc": f.decidido_at_utc,
            "aplicado_at_utc": f.aplicado_at_utc,
        }

    def ajuste(self, ajuste_id: int) -> dict | None:
        with self._session_factory.create_session() as session:
            f = session.get(FranquiciaAjusteOrm, int(ajuste_id))
            return None if f is None else self._ajuste_dict(f)

    def ajustes_de(self, claves) -> dict[tuple[int, str], dict]:
        """R10, R11: las filas de esos `(recurso_ide, periodo)`."""
        pedidas = {(int(r), str(p)) for r, p in claves}
        if not pedidas:
            return {}
        with self._session_factory.create_session() as session:
            filas = session.execute(
                select(FranquiciaAjusteOrm).where(
                    FranquiciaAjusteOrm.recurso_ide.in_(
                        sorted({r for r, _p in pedidas})))
            ).scalars().all()
            return {(f.recurso_ide, f.periodo): self._ajuste_dict(f)
                    for f in filas if (f.recurso_ide, f.periodo) in pedidas}

    @staticmethod
    def _campos_ajuste(datos: dict | None) -> dict[str, Any]:
        """Dia, obra y partida de la propuesta (R7, R8); ceros sin ella."""
        datos = datos or {}
        return {"fecha_int": int(datos.get("fecha_int") or 0),
                "obra_ide": int(datos.get("obra_ide") or 0),
                "obra_codigo": datos.get("obra_codigo"),
                "partida_ide": datos.get("partida_ide"),
                "partida_cod": datos.get("partida_cod")}

    @staticmethod
    def _propuesta_completa(datos: dict | None) -> bool:
        return bool(datos and datos.get("fecha_int")
                    and (datos.get("obra_ide") or datos.get("obra_codigo")))

    def decidir_ajuste(self, recurso_ide: int, periodo: str, decision: str,
                       datos: dict | None, *, actor: str | None
                       ) -> dict | None:
        """R15, R16: guarda la decision del modal (o de la vista).

        `ajustar` crea la fila `decidido` con dia, obra y partida (o pasa a
        `decidido` una `rechazado`, sin cambiarle el dia ni la obra si ya
        los tenia, R8); `no_ajustar` la crea `rechazado` (repetirlo no hace
        nada); `recalcular` pasa a `decidido` una `aplicado`, `decidido` o
        `error`; `mantener` no toca nada. El cambio es un CAS sobre el
        estado leido y el alta va contra el indice unico: si otro usuario
        se adelanto, o la decision no cuadra con el estado, es
        `AjusteCambiadoError` (409) sin tocar nada. El actor llega por
        parametro (F-017)."""
        ahora = datetime.now(timezone.utc).isoformat()
        rec, per = int(recurso_ide), str(periodo)
        sin_dia = _error_sin_dia(per)
        with self._session_factory.create_session() as session:
            fila = self._fila_ajuste(session, rec, per)
            if decision == fq.MANTENER:
                return None if fila is None else self._ajuste_dict(fila)
            if fila is None:
                if decision == fq.RECALCULAR:
                    raise fq.AjusteCambiadoError(
                        f"no hay ajuste de franquicia que recalcular en "
                        f"{per}: recarga la pagina")
                if decision == fq.AJUSTAR and not self._propuesta_completa(
                        datos):
                    raise sin_dia
                nueva = FranquiciaAjusteOrm(
                    recurso_ide=rec, periodo=per,
                    estado=(fq.DECIDIDO if decision == fq.AJUSTAR
                            else fq.RECHAZADO),
                    decision=decision, decidido_por=actor,
                    decidido_at_utc=ahora, creado_at_utc=ahora,
                    actualizado_at_utc=ahora, **self._campos_ajuste(datos))
                session.add(nueva)
                try:
                    session.commit()
                except IntegrityError:
                    session.rollback()
                    raise fq.AjusteCambiadoError(
                        "otro usuario decidio este ajuste de franquicia: "
                        "recarga la pagina") from None
                logger.info("[franquicia] ajuste %s recurso=%s periodo=%s "
                            "-> %s (por %s)", nueva.id, rec, per,
                            nueva.estado, actor)
                return self._ajuste_dict(nueva)
            leido = fila.estado
            if decision == fq.NO_AJUSTAR and leido == fq.RECHAZADO:
                return self._ajuste_dict(fila)
            permitido = ((decision == fq.AJUSTAR and leido == fq.RECHAZADO)
                         or (decision == fq.RECALCULAR
                             and leido in fq.ESTADOS_VIVOS))
            if not permitido:
                raise fq.AjusteCambiadoError(
                    f"el ajuste de franquicia de {per} esta {leido} y no "
                    f"admite «{decision}»: recarga la pagina")
            valores: dict[str, Any] = {
                "estado": fq.DECIDIDO, "decision": decision,
                "decidido_por": actor, "decidido_at_utc": ahora,
                "actualizado_at_utc": ahora}
            if not fila.fecha_int:
                if not self._propuesta_completa(datos):
                    raise sin_dia
                valores.update(self._campos_ajuste(datos))
            res = session.execute(
                update(FranquiciaAjusteOrm)
                .where(FranquiciaAjusteOrm.id == fila.id,
                       FranquiciaAjusteOrm.estado == leido)
                .values(**valores)
                .execution_options(synchronize_session=False))
            if res.rowcount != 1:
                session.rollback()
                raise fq.AjusteCambiadoError(
                    "otro usuario decidio este ajuste de franquicia: "
                    "recarga la pagina")
            session.commit()
            logger.info("[franquicia] ajuste %s recurso=%s periodo=%s %s -> "
                        "decidido (%s, por %s)", fila.id, rec, per, leido,
                        decision, actor)
            session.expire_all()
            return self._ajuste_dict(session.get(FranquiciaAjusteOrm,
                                                 fila.id))

    def cerrar_ajuste(self, ajuste_id: int, *, ok: bool, sv5: dict | None,
                      error: str | None, actor: str | None) -> dict | None:
        """R17: `decidido`/`error` -> `aplicado` (ok) o `error` con el
        motivo; guarda lo que respondio sv5 (E, A, la X que uso, la linea y
        el parte) y quien aplico. Sin respuesta de sv5 deja lo que habia.
        Una fila que ya no esta en esos estados no se toca."""
        ahora = datetime.now(timezone.utc).isoformat()
        with self._session_factory.create_session() as session:
            fila = session.get(FranquiciaAjusteOrm, int(ajuste_id))
            if fila is None:
                return None
            valores: dict[str, Any] = {
                "estado": fq.APLICADO if ok else fq.ERROR,
                "error": None if ok else ((error or "")[:255] or None),
                "aplicado_por": actor, "aplicado_at_utc": ahora,
                "actualizado_at_utc": ahora}
            if sv5 is not None:
                valores.update(
                    extras=sv5.get("extras"), ajuste=sv5.get("objetivo"),
                    franquicia=sv5.get("franquicia"),
                    hmores_ide=sv5.get("hmores_ide"),
                    hmoide=sv5.get("hmoide"), parte_cod=sv5.get("parte_cod"),
                    resultado=json.dumps(sv5, default=str))
            res = session.execute(
                update(FranquiciaAjusteOrm)
                .where(FranquiciaAjusteOrm.id == fila.id,
                       FranquiciaAjusteOrm.estado.in_(
                           [fq.DECIDIDO, fq.ERROR]))
                .values(**valores)
                .execution_options(synchronize_session=False))
            session.commit()
            if res.rowcount == 1:
                logger.info("[franquicia] ajuste %s -> %s (por %s)%s",
                            fila.id, valores["estado"], actor,
                            f": {valores['error']}" if not ok else "")
            session.expire_all()
            return self._ajuste_dict(session.get(FranquiciaAjusteOrm,
                                                 fila.id))

    def unapprove_document(self, *, document_id: str) -> bool:
        """Desaprobar («Marcar pendiente») ES la via explicita de F-004.

        R10: se rechaza mientras haya lineas ACTIVAS en vuelo (`encolado`);
        con lineas ya `registrado` SI se permite —hace falta para corregir
        las del mismo parte que no llegaron a Sigrid— y esas siguen
        congeladas por su propio estado (R11).
        """
        with self._session_factory.create_session() as session:
            doc = session.get(ParteDocumentOrm, document_id)
            if doc is None:
                return False
            activas = [
                r.sigrid_estado for r in doc.registros
                if not r.deleted_at_utc
            ]
            if hay_linea_encolada(activas):
                raise CongeladoError(MOTIVO_UNAPPROVE_ENCOLADO)
        return self._set_approval(document_id, False, None)

    def _set_approval(
        self, document_id: str, approved: bool, by: str | None
    ) -> bool:
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._session_factory.create_session() as session:
            doc = session.get(ParteDocumentOrm, document_id)
            if doc is None:
                return False
            doc.approved = approved
            doc.approved_by = by if approved else None
            doc.approved_at_utc = now_iso if approved else None
            session.commit()
        return True

    def delete_document(self, *, document_id: str, deleted_by: str | None) -> bool:
        return self.delete_document_con_anulacion(
            document_id=document_id, deleted_by=deleted_by)[0]

    def delete_document_con_anulacion(
            self, *, document_id: str, deleted_by: str | None,
    ) -> tuple[bool, AnulacionReparto]:
        """El parte a la papelera. F-096 (R1, R6, R8): bloquea el parte
        antes de las guardas y, en la misma transaccion, anula el reparto
        de los grupos de sus lineas activas."""
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._session_factory.create_session() as session:
            docs = self._bloquear_documentos(session, [document_id])
            doc = docs[0] if docs else None
            if doc is None:
                return False, AnulacionReparto()
            _exigir_doc_editable(doc)   # F-004 R7
            _exigir_sin_recalculo(doc)   # F-043 R38
            anulacion = self._anular_por_salida(
                session, list(doc.registros), actor=deleted_by,
                accion=ANULA_BORRAR_PARTE)
            doc.is_active = False
            doc.deleted_at_utc = now_iso
            doc.deleted_by = deleted_by
            session.commit()
        return True, anulacion

    # ----------------------------------------------------------------- #
    # F-084: partes con problemas (pestaña y contador) y recuperar un
    # parte sustituido por el reemplazo de sv3.
    # ----------------------------------------------------------------- #
    @staticmethod
    def _doc_problema(doc: ParteDocumentOrm) -> pcp.DocProblema:
        return pcp.DocProblema(
            id=doc.id, is_active=bool(doc.is_active),
            deleted_at_utc=doc.deleted_at_utc, deleted_by=doc.deleted_by,
            fecha_int=doc.fecha_int, obra_ide=doc.obra_ide,
            obra_codigo=doc.obra_codigo,
            obra_numero_leido=doc.obra_numero_leido,
            email_id=doc.email_id,
            email_received_datetime=doc.email_received_datetime,
            created_at_utc=doc.created_at_utc or "",
            sustituido_por_id=doc.sustituido_por_id,
            lineas_vivas=sum(1 for r in doc.registros if not r.deleted_at_utc),
            es_futuro=_doc_es_futuro(doc))

    @staticmethod
    def _insignia_congelado(doc: ParteDocumentOrm) -> str | None:
        """R11: «aprobado» o «sigrid» (vive en Sigrid), o None."""
        motivo = _motivo_congelado_doc(doc)
        if motivo is None:
            return None
        return "aprobado" if motivo == MOTIVO_DOC_APROBADO else "sigrid"

    @staticmethod
    def _fila_problema(fila: pcp.Clasificado, doc: ParteDocumentOrm,
                       sustituto: ParteDocumentOrm | None) -> dict:
        vivas = [r for r in doc.registros if not r.deleted_at_utc]
        horas_n = sum((r.horas or 0.0) for r in vivas
                      if not r.es_incidencia and not _is_extra(r))
        horas_e = sum((r.horas or 0.0) for r in vivas
                      if not r.es_incidencia and _is_extra(r))
        return {
            "document_id": doc.id,
            "motivo": fila.motivo,
            "motivos": list(fila.motivos),
            "texto_motivo": pcp.TEXTOS[fila.motivo],
            "cuenta": fila.cuenta,
            "is_active": bool(doc.is_active),
            "fecha": doc.fecha,
            "obra_codigo": doc.obra_codigo or doc.obra_numero_leido,
            "obra_nombre": doc.obra_nombre or doc.obra_nombre_leido,
            "page_number": doc.page_number,
            "page_count": doc.page_count,
            "email_subject": doc.email_subject,
            "email_received_datetime": doc.email_received_datetime,
            "num_trabajadores": len({worker_key_for_registro(r)
                                     for r in vivas}),
            "horas_normales": round(horas_n, 2),
            "horas_extra": round(horas_e, 2),
            "congelado": ParteReviewRepository._insignia_congelado(doc),
            "tiene_pdf": bool(doc.sharepoint_drive_id
                              and doc.sharepoint_item_id),
            "sustituido_at_utc": doc.sustituido_at_utc,
            "sustituto": None if sustituto is None else {
                "id": sustituto.id,
                "fecha": sustituto.fecha,
                "obra_codigo": (sustituto.obra_codigo
                                or sustituto.obra_numero_leido),
                "obra_nombre": (sustituto.obra_nombre
                                or sustituto.obra_nombre_leido),
                "activo": bool(sustituto.is_active),
            },
        }

    def _problemas(self, *, con_filas: bool) -> tuple[list, list[dict]]:
        """UNA consulta de los partes fuera de la papelera y su
        clasificacion: la pestaña y el contador salen de aqui (R10)."""
        with self._session_factory.create_session() as session:
            docs = list(session.execute(
                select(ParteDocumentOrm)
                .options(selectinload(ParteDocumentOrm.registros))
                .where(ParteDocumentOrm.deleted_at_utc.is_(None))
            ).scalars().all())
            clasificados = pcp.clasificar(self._doc_problema(d) for d in docs)
            if not con_filas:
                return clasificados, []
            por_id = {d.id: d for d in docs}
            filas = [self._fila_problema(
                f, por_id[f.doc.id],
                por_id[f.sustituto.id] if f.sustituto is not None else None)
                for f in clasificados]
        return clasificados, filas

    def list_partes_con_problemas(self) -> list[dict]:
        """Filas de la pestaña `/problemas`, por motivo y fecha (R6-R11)."""
        return self._problemas(con_filas=True)[1]

    def resumen_problemas(self) -> dict:
        """`{total, por_motivo}` del contador de la navegacion (R10, R25)."""
        return pcp.resumen(self._problemas(con_filas=False)[0])

    @staticmethod
    def _misma_obra_docs(a: ParteDocumentOrm, b: ParteDocumentOrm) -> bool:
        """R19: por `obra_ide` si los dos lo tienen; si no, por codigo; si
        no, por el numero de obra leido."""
        if a.obra_ide is not None and b.obra_ide is not None:
            return a.obra_ide == b.obra_ide
        ca = (a.obra_codigo or "").strip()
        cb = (b.obra_codigo or "").strip()
        if ca or cb:
            return ca == cb
        na = (a.obra_numero_leido or "").strip()
        return bool(na) and na == (b.obra_numero_leido or "").strip()

    def _choques(self, session, doc: ParteDocumentOrm,
                 fecha_int: int | None) -> list[dict]:
        """R19: partes ACTIVOS del mismo dia y obra con alguna clave de
        trabajador del portal en comun (lineas vivas)."""
        claves = {worker_key_for_registro(r) for r in doc.registros
                  if not r.deleted_at_utc}
        if not fecha_int or not claves:
            return []
        otros = session.execute(
            select(ParteDocumentOrm)
            .options(selectinload(ParteDocumentOrm.registros))
            .where(ParteDocumentOrm.is_active.is_(True))
            .where(ParteDocumentOrm.id != doc.id)
            .where(ParteDocumentOrm.fecha_int == fecha_int)
            .order_by(ParteDocumentOrm.id)
        ).scalars().all()
        return [
            {"id": o.id, "fecha": o.fecha,
             "obra": o.obra_codigo or o.obra_numero_leido}
            for o in otros
            if self._misma_obra_docs(doc, o)
            and claves & {worker_key_for_registro(r) for r in o.registros
                          if not r.deleted_at_utc}
        ]

    def recuperar_parte(self, *, document_id: str,
                        fecha_iso: str | None = None,
                        fecha_int: int | None = None,
                        actor: str | None = None) -> dict | None:
        """Devuelve activo un parte SUSTITUIDO, con la fecha corregida si
        viene (R17). None si no existe; sin escribir nada lanza
        `NoRecuperableError` (R22), `CongeladoError` con fecha (R21),
        `RecalculandoError` (R21), `DuplicadoActivoError` (R20) o
        `ChoqueRecuperarError` (R19). Conserva el rastro de sv3."""
        with self._session_factory.create_session() as session:
            bloqueados = self._bloquear_documentos(session, [document_id])
            if not bloqueados:
                return None
            doc = bloqueados[0]
            motivo = pcp.motivo_no_recuperable(self._doc_problema(doc))
            if motivo is not None:
                raise pcp.NoRecuperableError(motivo)
            con_fecha = fecha_iso is not None
            if con_fecha:
                _exigir_doc_editable(doc)   # F-004
            _exigir_sin_recalculo(doc)      # F-043
            self._exigir_sin_duplicado_activo(session, doc)   # F-061
            choques = self._choques(
                session, doc, fecha_int if con_fecha else doc.fecha_int)
            if choques:
                raise pcp.ChoqueRecuperarError(choques)
            doc_snap = _doc_snapshot(doc)
            reg_snaps = [_reg_snapshot(r) for r in doc.registros]
            anterior = doc.fecha
            if con_fecha:
                doc.fecha = fecha_iso
                doc.fecha_int = fecha_int
                for reg in doc.registros:
                    reg.fecha = fecha_iso
                    reg.fecha_int = fecha_int
            doc.is_active = True
            self._record_undo(
                session, action="parte_recuperar",
                description=(
                    f"Recuperar parte {doc.obra_codigo or doc.obra_numero_leido or ''} "
                    f"({anterior or '?'} → {doc.fecha or '?'})"),
                documents=[doc_snap], registros=reg_snaps,
                reactivados=[doc.id], actor=actor,
            )
            session.commit()
            nueva = doc.fecha
        logger.info(
            "[parte-repo] recuperar parte %s: fecha %s -> %s (actor=%s)",
            document_id, anterior, nueva, actor,
        )
        return {"document_id": document_id, "fecha": nueva}

    # ----------------------------------------------------------------- #
    # BORRADO: linea / obra / persona.  soft (-> papelera) -> hard.
    # ----------------------------------------------------------------- #
    @staticmethod
    def _obra_key_for_doc(doc: ParteDocumentOrm) -> str:
        """F-072 (R23): si alguna linea activa es de una entrada, la clave
        comun de las lineas activas; con varias, `mixta-<id>` (sin vista).
        Si no, la de siempre, por la obra del documento."""
        claves = {obra_key_for_registro(r) for r in doc.registros
                  if r.deleted_at_utc is None}
        if any(k.startswith("agr-") for k in claves):
            return claves.pop() if len(claves) == 1 else f"mixta-{doc.id}"
        if doc.obra_ide is not None:
            return f"obr-{doc.obra_ide}"
        if doc.obra_codigo:
            return "cod-" + _norm(doc.obra_codigo).replace(" ", "_")
        nombre = _norm(doc.obra_nombre or doc.obra_nombre_leido)
        if nombre:
            return "nom-" + nombre.replace(" ", "_")
        return "sin-obra"

    # ---- F-061: el parte que se queda sin lineas vivas se RETIRA ---- #
    @staticmethod
    def _sql_bloqueo_documentos(ids):
        """`SELECT ... FOR UPDATE` de esos partes, por `id` ascendente (R3).

        Todo camino que borra lineas bloquea antes su parte y, si son
        varios, siempre en el mismo orden: asi dos borrados simultaneos de
        las dos ultimas lineas no dejan el parte activo y vacio, y no hay
        abrazo mortal. En SQLite el `FOR UPDATE` desaparece al compilar.
        `populate_existing` relee el parte ya cargado en la sesion: tras
        esperar el bloqueo, lo que vale es lo que dejo el otro.
        """
        return (
            select(ParteDocumentOrm)
            .where(ParteDocumentOrm.id.in_(list(ids)))
            .order_by(ParteDocumentOrm.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

    def _bloquear_documentos(self, session, ids) -> list[ParteDocumentOrm]:
        ids = sorted({i for i in ids if i})
        if not ids:
            return []
        return list(session.execute(
            self._sql_bloqueo_documentos(ids)).scalars().all())

    @staticmethod
    def _retirar_si_vacios(session, ids, *, by: str | None) -> list[str]:
        """Retira cada parte ACTIVO de `ids` sin ninguna linea viva (R1).

        Es el UNICO sitio que escribe la regla: `is_active = False` y la
        marca `sin-lineas` en `deleted_by`; `deleted_at_utc` sigue a NULL,
        asi que no sale en la papelera de partes (DA1, DA7). Quien llama ya
        tiene esos partes bloqueados. Devuelve los ids retirados.
        """
        session.flush()
        retirados: list[str] = []
        for did in sorted({i for i in ids if i}):
            doc = session.get(ParteDocumentOrm, did)
            if doc is None or not doc.is_active:
                continue
            viva = session.execute(
                select(ParteRegistroOrm.id)
                .where(ParteRegistroOrm.document_id == did)
                .where(ParteRegistroOrm.deleted_at_utc.is_(None))
                .limit(1)
            ).first()
            if viva is not None:
                continue
            doc.is_active = False
            doc.deleted_by = marca_retirado(by)
            retirados.append(did)
        return retirados

    # ---- LINEA (registro) ---- #
    def borrar_linea(self, *, registro_id: int,
                     by: str | None = None) -> dict:
        """Manda la linea a la papelera y retira su parte si se queda sin
        lineas vivas, en la misma transaccion (F-061 R1).

        Devuelve `{"ok": False}` si la linea no existe o ya estaba borrada;
        si no, `{"ok": True, "parte_retirado": bool, "document_id": id}`.

        F-096 (R1, R6, R10): en la misma transaccion anula el reparto
        `pendiente`/`rechazado` de su grupo (`repartos_anulados`) y dice
        que recalculo pedir (`recalcular`, de `AnulacionReparto`); con un
        `aplicando`, `RepartoEnCursoError` sin escribir nada.
        """
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._session_factory.create_session() as session:
            reg = session.get(ParteRegistroOrm, registro_id)
            if reg is None or reg.deleted_at_utc:
                return {"ok": False}
            # R3: el parte, bloqueado ANTES de las guardas y de la linea.
            self._bloquear_documentos(session, [reg.document_id])
            session.refresh(reg)
            if reg.deleted_at_utc:   # la borro otro mientras esperabamos
                return {"ok": False}
            _exigir_reg_editable(reg)   # F-004 R4
            _exigir_sin_recalculo(reg.document)   # F-043 R38
            anulacion = self._anular_por_salida(
                session, [reg], actor=by, accion=ANULA_BORRAR_LINEA)
            reg.deleted_at_utc = now_iso
            reg.deleted_by = by
            retirados = self._retirar_si_vacios(
                session, [reg.document_id], by=by)
            document_id = reg.document_id
            session.commit()
        res = {"ok": True, "parte_retirado": bool(retirados),
               "document_id": document_id}
        if anulacion.reparto_ids:   # sin anulacion, el dict de F-061
            res["repartos_anulados"] = list(anulacion.reparto_ids)
            res["recalcular"] = anulacion.recalcular()
        return res

    def soft_delete_registro(self, *, registro_id: int, by: str | None = None) -> bool:
        return self.borrar_linea(registro_id=registro_id, by=by)["ok"]

    @staticmethod
    def _exigir_sin_duplicado_activo(session, doc: ParteDocumentOrm) -> None:
        """F-061 (R7): devolver activo un parte cuyo sha256 ya tiene OTRO
        parte activo (se reproceso) chocaria con el indice unico parcial
        `WHERE is_active`. Se rechaza antes de escribir nada."""
        otro = session.execute(
            select(ParteDocumentOrm.id)
            .where(ParteDocumentOrm.source_sha256 == doc.source_sha256)
            .where(ParteDocumentOrm.is_active.is_(True))
            .where(ParteDocumentOrm.id != doc.id)
            .limit(1)
        ).first()
        if otro is not None:
            raise DuplicadoActivoError()

    @staticmethod
    def _es_retirado(doc: ParteDocumentOrm | None) -> bool:
        return doc is not None and es_retirado(
            is_active=doc.is_active, deleted_at_utc=doc.deleted_at_utc,
            deleted_by=doc.deleted_by)

    def restore_registro(self, *, registro_id: int) -> bool:
        """Saca la linea de la papelera y devuelve su parte si estaba en la
        papelera de partes o RETIRADO por quedarse sin lineas (F-061 R6).
        Con otro parte activo del mismo sha256, `DuplicadoActivoError` sin
        escribir nada (R7)."""
        with self._session_factory.create_session() as session:
            reg = session.get(ParteRegistroOrm, registro_id)
            if reg is None:
                return False
            docs = self._bloquear_documentos(session, [reg.document_id])
            doc = docs[0] if docs else None
            en_papelera = bool(doc is not None and doc.deleted_at_utc
                               and not doc.is_active)
            retirado = self._es_retirado(doc)
            if en_papelera or retirado:
                self._exigir_sin_duplicado_activo(session, doc)
            reg.deleted_at_utc = None
            reg.deleted_by = None
            # Si su documento estaba en papelera (p.ej. quedo vacio), recuperarlo.
            if en_papelera:
                doc.is_active = True
                doc.deleted_at_utc = None
                doc.deleted_by = None
            elif retirado:   # F-061 R6: vuelve con su linea.
                doc.is_active = True
                doc.deleted_by = None
            session.commit()
        return True

    @classmethod
    def _borrar_retirados_sin_filas(cls, session, ids=None) -> int:
        """Borra FISICAMENTE cada parte retirado que no conserva ninguna
        fila (F-061 R9–R11, DA3, decidido por el humano).

        Con `ids=None` barre todos; si no, solo esos. Es el UNICO sitio de
        este borrado: un parte con filas, o que no este retirado (activo,
        en la papelera de partes, desactivado por sv3 con `deleted_by`
        NULL), nunca entra. Un parte APROBADO tampoco (observacion 1 de la
        review, decision del humano): una pestaña abierta puede aprobar un
        parte ya retirado. Devuelve cuantos borro.
        """
        session.flush()
        stmt = (select(ParteDocumentOrm)
                .where(ParteDocumentOrm.is_active.is_(False))
                .where(ParteDocumentOrm.deleted_at_utc.is_(None))
                .where(ParteDocumentOrm.approved.is_(False)))
        if ids is not None:
            ids = [i for i in ids if i]
            if not ids:
                return 0
            stmt = stmt.where(ParteDocumentOrm.id.in_(ids))
        borrados = 0
        for doc in session.execute(stmt).scalars().all():
            if not cls._es_retirado(doc):
                continue
            fila = session.execute(
                select(ParteRegistroOrm.id)
                .where(ParteRegistroOrm.document_id == doc.id)
                .limit(1)
            ).first()
            if fila is not None:
                continue
            session.delete(doc)
            borrados += 1
        return borrados

    def hard_delete_registro(self, *, registro_id: int) -> bool:
        return self.hard_delete_registro_con_anulacion(
            registro_id=registro_id)[0]

    def hard_delete_registro_con_anulacion(
            self, *, registro_id: int, actor: str | None = None,
    ) -> tuple[bool, AnulacionReparto]:
        """Borrado definitivo de una linea. F-096 (R2, R3, R8): con su
        parte bloqueado antes; si la linea seguia en el grupo (activa y de
        parte activo), anula su reparto en la misma transaccion; si ya
        estaba en la papelera, no toca ninguno."""
        with self._session_factory.create_session() as session:
            reg = session.get(ParteRegistroOrm, registro_id)
            if reg is None:
                return False, AnulacionReparto()
            self._bloquear_documentos(session, [reg.document_id])
            session.refresh(reg)
            motivo = motivo_borrado_definitivo([reg.sigrid_estado])
            if motivo is not None:   # F-004 R12, F-019 R16
                raise CongeladoError(motivo)
            anulacion = self._anular_por_salida(
                session, [reg], actor=actor, accion=ANULA_DEFINITIVO_LINEA)
            document_id = reg.document_id
            session.delete(reg)
            # F-061 R10: el parte retirado que se queda sin filas, tambien.
            self._borrar_retirados_sin_filas(session, [document_id])
            session.commit()
        return True, anulacion

    # ---- OBRA (todos sus partes) ---- #
    def soft_delete_obra(
        self, *, obra_key: str, by: str | None = None,
    ) -> tuple[int, int]:
        """Manda a la papelera los partes de la obra.

        Devuelve (partes movidos, partes omitidos por congelacion: R13).
        """
        n, congelados, _anulacion = self.soft_delete_obra_con_anulacion(
            obra_key=obra_key, by=by)
        return n, congelados

    def soft_delete_obra_con_anulacion(
        self, *, obra_key: str, by: str | None = None,
    ) -> tuple[int, int, AnulacionReparto]:
        """`soft_delete_obra` con lo que anulo. F-096 (R8): bloquea los
        partes que movera (por `id`) y vuelve a elegirlos con lo leido
        tras el bloqueo; R1, R6: anula los repartos de sus lineas activas
        en la misma transaccion, o rechaza entera la accion."""
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._session_factory.create_session() as session:
            def _elegir(avisar: bool) -> tuple[list[ParteDocumentOrm], int]:
                docs = session.execute(
                    select(ParteDocumentOrm).where(
                        ParteDocumentOrm.is_active.is_(True)
                    ).options(selectinload(ParteDocumentOrm.registros))
                    .execution_options(populate_existing=True)
                ).scalars().all()
                mover: list[ParteDocumentOrm] = []
                congelados = 0
                for doc in docs:
                    clave_doc = self._obra_key_for_doc(doc)
                    if clave_doc.startswith("mixta-") and obra_key in {
                            obra_key_for_registro(r) for r in doc.registros
                            if r.deleted_at_utc is None}:
                        if avisar:
                            logger.warning(
                                "[borrar-obra] el parte %s tiene lineas de "
                                "varias entradas o obras: no se mueve con %s",
                                doc.id, obra_key)
                        continue
                    if clave_doc != obra_key:
                        continue
                    if _motivo_congelado_doc(doc) is not None:
                        congelados += 1
                        continue
                    mover.append(doc)
                return mover, congelados

            mover, _congelados = _elegir(avisar=False)
            bloqueados = {d.id for d in mover}
            if bloqueados:
                self._bloquear_documentos(session, bloqueados)
            mover, congelados = _elegir(avisar=True)
            # Solo los bloqueados: no se mueve ninguno sin su bloqueo.
            mover = [d for d in mover if d.id in bloqueados]
            anulacion = self._anular_por_salida(
                session, [r for d in mover for r in d.registros], actor=by,
                accion=ANULA_BORRAR_OBRA)
            for doc in mover:
                doc.is_active = False
                doc.deleted_at_utc = now_iso
                doc.deleted_by = by
            session.commit()
        return len(mover), congelados, anulacion

    # ---- PERSONA (todas sus lineas) ---- #
    def soft_delete_worker(
        self, *, worker_key: str, by: str | None = None,
    ) -> tuple[int, int]:
        """Manda a la papelera las lineas del trabajador.

        F-061 (R2, R3): bloquea sus partes (por `id`) ANTES de tocar
        lineas, vuelve a leer las candidatas —pudieron cambiar mientras
        esperaba— y retira el parte que se queda sin lineas vivas, en vez
        de mandarlo a la papelera de partes.

        Devuelve (lineas movidas, lineas omitidas por congelacion: R13).
        """
        n, congelados, _anulacion = self.soft_delete_worker_con_anulacion(
            worker_key=worker_key, by=by)
        return n, congelados

    def soft_delete_worker_con_anulacion(
        self, *, worker_key: str, by: str | None = None,
    ) -> tuple[int, int, AnulacionReparto]:
        """`soft_delete_worker` con lo que anulo (F-096 R1, R6): los
        repartos de las lineas libres que van a la papelera, en la misma
        transaccion y con sus partes ya bloqueados."""
        now_iso = datetime.now(timezone.utc).isoformat()
        n = 0
        with self._session_factory.create_session() as session:
            def _suyas() -> list[ParteRegistroOrm]:
                rows = session.execute(
                    select(ParteRegistroOrm)
                    .join(ParteDocumentOrm)
                    .where(ParteDocumentOrm.is_active.is_(True))
                    .where(ParteRegistroOrm.deleted_at_utc.is_(None))
                    .execution_options(populate_existing=True)
                ).scalars().all()
                return [r for r in rows
                        if worker_key_for_registro(r) == worker_key]

            suyas = _suyas()
            if suyas:
                bloqueados = {r.document_id for r in suyas}
                self._bloquear_documentos(session, bloqueados)
                # Solo las de partes bloqueados: no se toca ninguno sin él.
                suyas = [r for r in _suyas() if r.document_id in bloqueados]
            libres, congelados = _separar_congeladas(suyas)
            anulacion = self._anular_por_salida(
                session, libres, actor=by, accion=ANULA_BORRAR_TRABAJADOR)
            for reg in libres:
                reg.deleted_at_utc = now_iso
                reg.deleted_by = by
                n += 1
            self._retirar_si_vacios(
                session, {r.document_id for r in libres}, by=by)
            session.commit()
        return n, congelados, anulacion

    # ---- PAPELERA ---- #
    @staticmethod
    def _etiqueta_obra(codigo, nombre, clave: str) -> str:
        """F-091 (R7): «código · nombre» de la obra, o «Sin obra»."""
        if clave == SIN_OBRA:
            return "Sin obra"
        return " · ".join(p for p in (codigo, nombre) if p) or clave

    def list_papelera(self, filtro: FiltroPapelera | None = None) -> dict:
        """La papelera: partes borrados y lineas sueltas, en el orden de
        siempre (lo ultimo borrado, primero).

        F-091: cada fila lleva su `obra_key` (la del portal), su etiqueta
        y, las lineas, su `worker_key`. Con `filtro`, `documentos` y
        `registros` son solo los que lo cumplen; `total_*` y `opciones`
        son de TODA la papelera (R1, R7, R8).
        """
        with self._session_factory.create_session() as session:
            docs = session.execute(
                select(ParteDocumentOrm)
                .options(selectinload(ParteDocumentOrm.registros))
                .where(ParteDocumentOrm.deleted_at_utc.is_not(None))
                .order_by(ParteDocumentOrm.deleted_at_utc.desc())
            ).scalars().all()
            documentos = []
            for d in docs:
                clave = self._obra_key_for_doc(d)
                nombre = d.obra_nombre or d.obra_nombre_leido
                documentos.append({
                    "document_id": d.id,
                    "fecha": d.fecha,
                    "obra_codigo": d.obra_codigo,
                    "obra_nombre": nombre,
                    "num_lineas": len(d.registros),
                    "deleted_at_utc": d.deleted_at_utc,
                    "deleted_by": d.deleted_by,
                    "obra_key": clave,
                    "obra_etiqueta": self._etiqueta_obra(
                        d.obra_codigo, nombre, clave),
                })
            # Lineas sueltas en papelera (su documento NO esta borrado).
            regs = session.execute(
                select(ParteRegistroOrm)
                .join(ParteDocumentOrm)
                .where(ParteRegistroOrm.deleted_at_utc.is_not(None))
                .where(ParteDocumentOrm.deleted_at_utc.is_(None))
                .order_by(ParteRegistroOrm.deleted_at_utc.desc())
            ).scalars().all()
            registros = []
            for r in regs:
                clave = obra_key_for_registro(r)
                registros.append({
                    "registro_id": r.id,
                    "fecha": r.fecha,
                    "trabajador": (r.empleado_nombre
                                   or r.trabajador_nombre_leido),
                    "categoria": r.categoria,
                    "obra_codigo": r.obra_codigo,
                    "obra_nombre": r.obra_nombre,
                    "tipo_hora": r.tipo_hora,
                    "horas": r.horas,
                    "deleted_at_utc": r.deleted_at_utc,
                    "deleted_by": r.deleted_by,
                    "obra_key": clave,
                    "obra_etiqueta": (
                        rotulo_entrada(r)[0] if es_de_entrada(r)
                        else self._etiqueta_obra(
                            r.obra_codigo, r.obra_nombre, clave)),
                    "worker_key": worker_key_for_registro(r),
                })
        res = {"documentos": documentos, "registros": registros,
               "total_documentos": len(documentos),
               "total_registros": len(registros),
               "opciones": opciones_papelera(documentos, registros)}
        if filtro is not None and filtro.activo:
            res["documentos"] = [
                d for d in documentos if cumple_parte(
                    filtro, obra_key=d["obra_key"], fecha=d["fecha"],
                    deleted_by=d["deleted_by"])]
            res["registros"] = [
                r for r in registros if cumple_linea(
                    filtro, obra_key=r["obra_key"],
                    worker_key=r["worker_key"], fecha=r["fecha"],
                    tipo_hora=r["tipo_hora"], deleted_by=r["deleted_by"])]
        return res

    def count_papelera(self) -> int:
        p = self.list_papelera()
        return len(p["documentos"]) + len(p["registros"])

    def restore_document(self, *, document_id: str) -> bool:
        """Saca el parte de la papelera de partes.

        F-061: con otro parte activo del mismo sha256,
        `DuplicadoActivoError` sin escribir nada (R7). Si no le queda
        ninguna linea viva (el legado del `soft_delete_worker` anterior),
        vuelven tambien todas sus lineas de la papelera (R8): si no,
        volveria activo y vacio.
        """
        with self._session_factory.create_session() as session:
            docs = self._bloquear_documentos(session, [document_id])
            doc = docs[0] if docs else None
            if doc is None:
                return False
            if not doc.is_active:
                self._exigir_sin_duplicado_activo(session, doc)
            if all(r.deleted_at_utc for r in doc.registros):
                for r in doc.registros:
                    r.deleted_at_utc = None
                    r.deleted_by = None
            doc.is_active = True
            doc.deleted_at_utc = None
            doc.deleted_by = None
            session.commit()
        return True

    def hard_delete_document(self, *, document_id: str) -> bool:
        return self.hard_delete_document_con_anulacion(
            document_id=document_id)[0]

    def hard_delete_document_con_anulacion(
            self, *, document_id: str, actor: str | None = None,
    ) -> tuple[bool, AnulacionReparto]:
        """Borrado definitivo de un parte. F-096 (R2, R3, R8): bloqueado
        antes de las guardas; si seguia activo, anula los repartos de sus
        lineas activas en la misma transaccion; si ya estaba en la
        papelera, no toca ninguno."""
        with self._session_factory.create_session() as session:
            docs = self._bloquear_documentos(session, [document_id])
            doc = docs[0] if docs else None
            if doc is None:
                return False, AnulacionReparto()
            if _tiene_linea_registrada(doc):   # F-004 R12, F-019 R16
                raise CongeladoError(
                    motivo_borrado_definitivo(_estados_de_doc(doc)))
            anulacion = self._anular_por_salida(
                session, list(doc.registros), actor=actor,
                accion=ANULA_DEFINITIVO_PARTE)
            # Las lineas las borra la CASCADA del ORM (`all, delete-orphan`).
            # Un DELETE masivo previo las borraria por detras de la sesion,
            # que ya las tiene cargadas por `_tiene_linea_registrada`, y la
            # cascada avisaria de que no encuentra nada que borrar (F-010 R11).
            session.delete(doc)
            session.commit()
        return True, anulacion

    #: F-091 (design §4): ids por `SELECT ... FOR UPDATE` al vaciar.
    BLOQUE_BLOQUEO = 1000

    @staticmethod
    def _sql_bloqueo_lineas(ids):
        """F-091 (R21): `SELECT ... FOR UPDATE` de esas lineas, por `id`
        ascendente, releyendo lo que ya estuviera en la sesion (como
        `_sql_bloqueo_documentos`). En SQLite el `FOR UPDATE` desaparece
        al compilar. No es `_sql_bloqueo_registros` (F-089), que bloquea
        las lineas de unos PARTES y lo usa el deshacer."""
        return (
            select(ParteRegistroOrm)
            .where(ParteRegistroOrm.id.in_(list(ids)))
            .order_by(ParteRegistroOrm.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

    @classmethod
    def _bloques(cls, ids) -> list[list]:
        orden = sorted(set(ids))
        n = cls.BLOQUE_BLOQUEO
        return [orden[i:i + n] for i in range(0, len(orden), n)]

    @staticmethod
    def _texto_filtros_log(filtro: FiltroPapelera) -> str:
        """R31: obra, fechas y tipo con su valor; trabajador y quien lo
        borro solo como «sí» (son una persona y un correo)."""
        valores = a_dict_filtro(filtro)
        partes = [f"{c}=sí" if c in ("trabajador", "borrado_por")
                  else f"{c}={v}" for c, v in valores.items()]
        return ",".join(partes) or "ninguno"

    def vaciar_papelera(self, *, partes, lineas,
                        filtro: FiltroPapelera) -> dict:
        """F-091: borra DEFINITIVAMENTE lo que la pagina pinto, y nada mas.

        `partes` y `lineas` son `(id, firma)`: la firma es el
        `deleted_at_utc` que se vio (repetidos fuera, gana el primero).
        Sin listas no hay vaciado (R32, D2). En UNA transaccion (R28):

        1. lee el parte de cada linea pedida;
        2. bloquea, por `id` ascendente, los partes pedidos y los de esas
           lineas (el orden global de `restore_*`, `borrar_linea` y
           `soft_delete_worker`: sin abrazo mortal), y despues las lineas
           (R21);
        3. un parte se borra solo si sigue en la papelera de partes, con
           la misma firma y cumpliendo `filtro` (R22, R24); una linea,
           solo si sigue en la papelera, su parte no esta en la de partes,
           con la misma firma y cumpliendo `filtro` (R23). Si no, cuenta
           en `desfasados` y no se toca (R26, R30);
        4. lo que vive fuera (Sigrid o dedicacion) se queda y cuenta en
           `omitidos` (F-004 R12, F-019 R16; R25);
        5. el parte retirado de las lineas vaciadas que ya no conserva
           ninguna fila se borra; ningun otro (F-061 R9; R27).
        """
        pedidos_partes = dict()
        for did, firma in partes:
            pedidos_partes.setdefault(did, firma)
        pedidas_lineas = dict()
        for rid, firma in lineas:
            pedidas_lineas.setdefault(rid, firma)
        docs_borrados = 0
        regs_borrados = 0
        omitidos = 0
        desfasados = 0
        with self._session_factory.create_session() as session:
            # 1. El parte de cada linea pedida (sin bloqueo).
            parte_de: dict[int, str] = {}
            for bloque in self._bloques(pedidas_lineas):
                for rid, did in session.execute(
                        select(ParteRegistroOrm.id,
                               ParteRegistroOrm.document_id)
                        .where(ParteRegistroOrm.id.in_(bloque))).all():
                    parte_de[rid] = did
            # 2. Bloqueo: partes y, despues, lineas; por id ascendente.
            docs: dict[str, ParteDocumentOrm] = {}
            for bloque in self._bloques(set(pedidos_partes)
                                        | set(parte_de.values())):
                for d in self._bloquear_documentos(session, bloque):
                    docs[d.id] = d
            regs: dict[int, ParteRegistroOrm] = {}
            for bloque in self._bloques(pedidas_lineas):
                for r in session.execute(
                        self._sql_bloqueo_lineas(bloque)).scalars():
                    regs[r.id] = r
            # 3-4. Partes pedidos, comprobados con lo leido tras el bloqueo.
            for did, firma in pedidos_partes.items():
                doc = docs.get(did)
                if (doc is None or doc.deleted_at_utc is None
                        or doc.deleted_at_utc != firma
                        or not cumple_parte(
                            filtro, obra_key=self._obra_key_for_doc(doc),
                            fecha=doc.fecha, deleted_by=doc.deleted_by)):
                    desfasados += 1
                    continue
                if _tiene_linea_registrada(doc):
                    omitidos += 1
                    continue
                # Sus lineas se van por la cascada del ORM (F-010 R11).
                session.delete(doc)
                docs_borrados += 1
            # 3-4. Lineas sueltas pedidas.
            tocados: set[str] = set()
            for rid, firma in pedidas_lineas.items():
                reg = regs.get(rid)
                # Su parte tiene que estar bloqueado (si la linea cambio de
                # parte entre la lectura y el bloqueo, no lo esta).
                doc = docs.get(reg.document_id) if reg is not None else None
                if (reg is None or doc is None
                        or reg.deleted_at_utc is None
                        or reg.deleted_at_utc != firma
                        or doc.deleted_at_utc is not None
                        or not cumple_linea(
                            filtro, obra_key=obra_key_for_registro(reg),
                            worker_key=worker_key_for_registro(reg),
                            fecha=reg.fecha, tipo_hora=reg.tipo_hora,
                            deleted_by=reg.deleted_by)):
                    desfasados += 1
                    continue
                if vive_fuera(reg.sigrid_estado):   # F-019 R16
                    omitidos += 1
                    continue
                tocados.add(reg.document_id)
                session.delete(reg)
                regs_borrados += 1
            # 5. F-061 R9, acotado a los partes de las lineas vaciadas.
            partes_borrados = self._borrar_retirados_sin_filas(
                session, sorted(tocados))
            session.commit()
        logger.info(
            "[papelera] vaciado: documentos=%s registros=%s omitidos=%s "
            "desfasados=%s partes_borrados=%s filtros=%s", docs_borrados,
            regs_borrados, omitidos, desfasados, partes_borrados,
            self._texto_filtros_log(filtro))
        res = {"documentos": docs_borrados, "registros": regs_borrados,
               "omitidos": omitidos, "desfasados": desfasados}
        # Solo si es > 0, como `EXCLUIDA_REPARTO`: el resultado de siempre
        # no cambia cuando no hay partes retirados que borrar.
        if partes_borrados:
            res["partes_borrados"] = partes_borrados
        return res

    # ---- F-061 (DA4): los partes vacios que ya existian ---- #
    def partes_vacios_activos(self) -> list[dict]:
        """Partes ACTIVOS sin ninguna linea viva, con lo que el informe de
        `limpiar_partes_vacios.py` necesita (R14). Solo `SELECT`.

        Sin nombres ni DNIs: de la extraccion guardada solo sale cuantos
        empleados traia.
        """
        viva = (select(ParteRegistroOrm.id)
                .where(ParteRegistroOrm.document_id == ParteDocumentOrm.id)
                .where(ParteRegistroOrm.deleted_at_utc.is_(None))
                .exists())
        with self._session_factory.create_session() as session:
            docs = session.execute(
                select(ParteDocumentOrm)
                .options(selectinload(ParteDocumentOrm.registros))
                .where(ParteDocumentOrm.is_active.is_(True))
                .where(~viva)
                .order_by(ParteDocumentOrm.id)
            ).scalars().all()
            return [{
                "document_id": d.id,
                "fecha": d.fecha,
                "obra_codigo": d.obra_codigo,
                "created_at_utc": d.created_at_utc,
                "approved": bool(d.approved),
                "filas": len(d.registros),
                "manual": d.source_mime_type == "manual",
                "empleados_leidos": empleados_leidos(d.raw_extraction_json),
                "estados": [r.sigrid_estado for r in d.registros],
                "partes_sigrid": [r.sigrid_parte_cod for r in d.registros],
            } for d in docs]

    def limpiar_vacios(self, document_ids, *, by: str) -> dict:
        """Aplica la regla de F-061 a esos partes (R17), en UNA transaccion.

        Bloquea los partes por `id` y recomprueba cada uno: activo, sin
        lineas vivas y sin motivo de exclusion. El que lo cumple se retira
        (`_retirar_si_vacios`) y, si no conserva ninguna fila, se borra
        fisicamente (`_borrar_retirados_sin_filas`): ninguna fila de
        `parte_registros` se borra. El resto se salta.
        Devuelve `{"borrados", "retirados", "saltados"}` (listas de ids).
        """
        pedidos = list(dict.fromkeys(i for i in document_ids if i))
        with self._session_factory.create_session() as session:
            docs = {d.id: d for d in
                    self._bloquear_documentos(session, pedidos)}
            validos: list[str] = []
            saltados: list[str] = []
            for did in pedidos:
                doc = docs.get(did)
                if (doc is None or not doc.is_active
                        or any(not r.deleted_at_utc for r in doc.registros)
                        or motivo_exclusion_limpieza(
                            aprobado=bool(doc.approved),
                            estados=[r.sigrid_estado for r in doc.registros],
                            partes_sigrid=[r.sigrid_parte_cod
                                           for r in doc.registros],
                        ) is not None):
                    saltados.append(did)
                    continue
                validos.append(did)
            retirados = self._retirar_si_vacios(session, validos, by=by)
            self._borrar_retirados_sin_filas(session, retirados)
            session.flush()
            borrados = [did for did in retirados
                        if session.get(ParteDocumentOrm, did) is None]
            session.commit()
        return {"borrados": borrados,
                "retirados": [d for d in retirados if d not in borrados],
                "saltados": saltados}

    # ----------------------------------------------------------------- #
    # CREAR parte manualmente (un dia o un periodo).
    # ----------------------------------------------------------------- #
    def crear_parte_manual(
        self, *,
        obra_ide: int | None, obra_codigo: str | None, obra_nombre: str | None,
        empleado_ide: int | None, empleado_codigo: str | None,
        empleado_nombre: str | None, empleado_dni: str | None,
        empleado_reside: int | None, categoria: str | None,
        dias: list[str], horas_ordinaria: float, horas_extra: float,
        partida_ide: int | None = None, partida_cod: str | None = None,
        partida_res: str | None = None, partida_capitulo: str | None = None,
        partida_match_method: str | None = None,
        partida_match_score: float | None = None,
        hora_normal=None, hora_extra=None,
        incidencia_codigo: str | None = None,
        hora_incidencia=None,
        by: str | None = None,
        entrada: Any = None,
    ) -> dict:
        """Crea lineas de parte para una lista de dias (ISO). Por cada dia
        busca (o crea) el documento activo de ese dia+obra y le añade una
        linea ORDINARIA (horas_ordinaria) y/o EXTRA (horas_extra). El codigo
        de hora / partida / recurso quedan pendientes de conciliacion (sv3).

        F-072 (R30): con `entrada`, la partida y la marca son las suyas y el
        documento que se reutiliza es el de la misma entrada."""
        if entrada is not None:
            partida_ide, partida_cod = int(entrada.partida_ide), entrada.partida_cod
            partida_res = entrada.partida_res
            partida_capitulo = entrada.partida_capitulo
            partida_match_method, partida_match_score = entrada.tipo, 1.0
        now_iso = datetime.now(timezone.utc).isoformat()
        docs_creados = 0
        lineas = 0
        # F-089 (R17): los partes tocados, en orden, para UN recalculo.
        tocados: list[str] = []
        # Horas e incidencia son EXCLUYENTES (lo valida tambien el endpoint).
        incidencia = (incidencia_codigo or "").strip().upper() or None
        tipos: list[tuple[str, float]] = []
        if not incidencia:
            if horas_ordinaria and float(horas_ordinaria) > 0:
                tipos.append(("normal", float(horas_ordinaria)))
            # La extra admite valores NEGATIVOS (ajuste de jornada: viernes
            # tipico ordinaria 8 y extra -2); solo se descarta el 0.
            if horas_extra and abs(float(horas_extra)) > 1e-9:
                tipos.append(("extra", float(horas_extra)))
        if not tipos and not incidencia:
            return {"documentos": 0, "lineas": 0,
                    "error": "Sin horas ni incidencia que crear."}
        # F-035 (R19): sin ficha y con recurso elegido, casada por recurso.
        metodo_empleado = (
            METODO_RECURSO_MANUAL
            if empleado_ide is None and empleado_reside is not None
            else None
        )
        # F-050: la clave que tendran las lineas nuevas (su recurso es el
        # `empleado_reside` elegido).
        clave = _clave_trabajador(
            casada=empleado_ide is not None or metodo_empleado is not None,
            empleado_ide=empleado_ide, recurso=empleado_reside,
            nombre_leido=empleado_nombre)

        with self._session_factory.create_session() as session:
            for iso in dias:
                iso = (iso or "").strip()
                digits = iso.replace("-", "")
                if len(digits) != 8 or not digits.isdigit():
                    continue
                fint = int(digits)
                stmt = (
                    select(ParteDocumentOrm)
                    .where(ParteDocumentOrm.is_active.is_(True))
                    .where(ParteDocumentOrm.fecha_int == fint)
                )
                if obra_ide is not None:
                    stmt = stmt.where(ParteDocumentOrm.obra_ide == obra_ide)
                elif obra_codigo:
                    stmt = stmt.where(ParteDocumentOrm.obra_codigo == obra_codigo)
                if entrada is None:
                    doc = session.execute(stmt).scalars().first()
                else:
                    # F-072 (R30): el del dia, la obra y la MISMA entrada.
                    clave = f"agr-{entrada.obra_ide}-{entrada.partida_ide}"
                    doc = next((d for d in session.execute(stmt).scalars()
                                if self._obra_key_for_doc(d) == clave), None)
                if doc is None:
                    doc = ParteDocumentOrm(
                        id=str(uuid.uuid4()),
                        source_filename="(manual)",
                        source_mime_type="manual",
                        source_sha256="manual-" + uuid.uuid4().hex,
                        created_at_utc=now_iso,
                        fecha=iso, fecha_int=fint,
                        obra_ide=obra_ide, obra_codigo=obra_codigo,
                        obra_nombre=obra_nombre,
                        is_active=True,
                    )
                    session.add(doc)
                    session.flush()
                    docs_creados += 1
                if doc.id not in tocados:
                    tocados.append(doc.id)

                maxli = session.execute(
                    select(func.max(ParteRegistroOrm.line_index)).where(
                        ParteRegistroOrm.document_id == doc.id
                    )
                ).scalar()
                nli = (maxli if maxli is not None else -1) + 1
                # F-050 (R16-R17): fila y leido de la persona en este parte
                # (los comparten la incidencia y cada tipo del dia).
                regs_doc = list(session.execute(
                    select(ParteRegistroOrm).where(
                        ParteRegistroOrm.document_id == doc.id)
                ).scalars().all())
                fila, leido = fila_para_alta_manual(regs_doc, clave, empleado_nombre)
                if incidencia:
                    hm = hora_incidencia
                    session.add(ParteRegistroOrm(
                        document_id=doc.id, line_index=nli, empleado_line_no=fila,
                        categoria=categoria,
                        trabajador_nombre_leido=leido,
                        empleado_ide=empleado_ide, empleado_codigo=empleado_codigo,
                        empleado_nombre=empleado_nombre, empleado_dni=empleado_dni,
                        empleado_reside=empleado_reside,
                        empleado_match_method=metodo_empleado,
                        fecha=iso, fecha_int=fint,
                        obra_codigo=obra_codigo, obra_nombre=obra_nombre,
                        obra_ide=obra_ide,
                        tipo_hora=incidencia, horas=None,
                        es_incidencia=True, incidencia_codigo=incidencia,
                        recurso_ide=empleado_reside,
                        recurso_cif=empleado_dni,
                        hora_ide=(hm.ide if hm else None),
                        hora_codigo=(hm.codigo if hm else None),
                        hora_descripcion=(hm.descripcion if hm else None),
                        hora_ext=(hm.ext if hm else None),
                        hora_precio_coste=(hm.pre if hm else None),
                        hora_precio_nomina=(hm.prenom if hm else None),
                        hora_match_method=(hm.method if hm else None),
                        partida_ide=partida_ide, partida_cod=partida_cod,
                        partida_res=partida_res, partida_capitulo=partida_capitulo,
                        partida_match_method=(
                            partida_match_method
                            or ("manual" if partida_ide else None)
                        ),
                        partida_match_score=(
                            partida_match_score
                            if partida_match_score is not None
                            else (1.0 if partida_ide else None)
                        ),
                    ))
                    nli += 1
                    lineas += 1
                for tipo, horas in tipos:
                    hm = hora_extra if tipo == "extra" else hora_normal
                    session.add(ParteRegistroOrm(
                        document_id=doc.id, line_index=nli, empleado_line_no=fila,
                        categoria=categoria,
                        trabajador_nombre_leido=leido,
                        empleado_ide=empleado_ide, empleado_codigo=empleado_codigo,
                        empleado_nombre=empleado_nombre, empleado_dni=empleado_dni,
                        empleado_reside=empleado_reside,
                        empleado_match_method=metodo_empleado,
                        fecha=iso, fecha_int=fint,
                        obra_codigo=obra_codigo, obra_nombre=obra_nombre,
                        obra_ide=obra_ide,
                        tipo_hora=tipo, horas=horas, es_incidencia=False,
                        recurso_ide=empleado_reside,
                        recurso_cif=empleado_dni,
                        hora_ide=(hm.ide if hm else None),
                        hora_codigo=(hm.codigo if hm else None),
                        hora_descripcion=(hm.descripcion if hm else None),
                        hora_ext=(hm.ext if hm else None),
                        hora_precio_coste=(hm.pre if hm else None),
                        hora_precio_nomina=(hm.prenom if hm else None),
                        hora_match_method=(hm.method if hm else None),
                        partida_ide=partida_ide, partida_cod=partida_cod,
                        partida_res=partida_res, partida_capitulo=partida_capitulo,
                        partida_match_method=(
                            partida_match_method
                            or ("manual" if partida_ide else None)
                        ),
                        partida_match_score=(
                            partida_match_score
                            if partida_match_score is not None
                            else (1.0 if partida_ide else None)
                        ),
                    ))
                    nli += 1
                    lineas += 1
            session.commit()
        return {"documentos": docs_creados, "lineas": lineas,
                "document_ids": tocados if lineas else []}


def extras_por_jornada(registros: list["RegistroView"]) -> dict:
    """Extras por EXCESO de jornada usando el CanDefecto del recurso.

    Por cada (trabajador, dia) suma las horas ORDINARIAS y, si superan la
    jornada por defecto del recurso (``hora_candef``), cuenta el exceso como
    extra. NO incluye las horas ya marcadas como extra (esas se cuentan
    aparte). Es INFORMATIVO (no reescribe datos). ``candef`` se devuelve solo
    si todos los registros comparten la misma jornada (vista de 1 trabajador).
    """
    por: dict[tuple, float] = {}
    candef_wk: dict[object, float] = {}
    for r in registros:
        if r.es_incidencia:
            continue
        wk = r.recurso_ide if r.recurso_ide is not None else (
            r.trabajador_nombre or "?")
        if r.hora_candef and wk not in candef_wk:
            candef_wk[wk] = float(r.hora_candef)
        if r.hora_ext == 1 or (r.tipo_hora or "") == "extra":
            continue  # las extra explicitas ya se contabilizan aparte
        key = (wk, r.fecha)
        por[key] = por.get(key, 0.0) + (r.horas or 0.0)
    total = 0.0
    dias = 0
    for (wk, _dia), normal in por.items():
        cd = candef_wk.get(wk)
        if cd and normal > cd:
            total += normal - cd
            dias += 1
    vals = set(candef_wk.values())
    candef = next(iter(vals)) if len(vals) == 1 else None
    return {"total_exceso": round(total, 2), "dias": dias, "candef": candef}


def _registro_view(
    reg: ParteRegistroOrm, incompat: Incompatibilidad | None = None,
) -> RegistroView:
    doc = reg.document
    motivo = _motivo_congelado_reg(reg)
    return RegistroView(
        id=reg.id,
        document_id=reg.document_id,
        fecha=reg.fecha,
        obra_codigo=reg.obra_codigo,
        obra_nombre=reg.obra_nombre,
        obra_ide=reg.obra_ide,
        categoria=reg.categoria,
        tipo_hora=reg.tipo_hora,
        es_incidencia=reg.es_incidencia,
        incidencia_codigo=reg.incidencia_codigo,
        incidencia_texto=reg.incidencia_texto,
        horas=reg.horas,
        hora_ide=reg.hora_ide,
        hora_codigo=reg.hora_codigo,
        hora_descripcion=reg.hora_descripcion,
        hora_ext=reg.hora_ext,
        hora_match_method=reg.hora_match_method,
        hora_candef=reg.hora_candef,
        recurso_precio_hora=reg.recurso_precio_hora,
        confianza_pct=reg.confianza_pct,
        parte_firmado=bool(doc.firmado) if doc is not None else False,
        parte_firmante_rol=doc.firmante_rol if doc is not None else None,
        parte_aprobado=bool(doc.approved) if doc is not None else False,
        trabajador_nombre=reg.empleado_nombre or reg.trabajador_nombre_leido,
        tiene_pdf=bool(
            doc is not None
            and doc.sharepoint_drive_id
            and doc.sharepoint_item_id
        ),
        es_futuro=_doc_es_futuro(doc),
        sigrid_estado=reg.sigrid_estado,
        sigrid_parte_cod=reg.sigrid_parte_cod,
        sigrid_motivo=reg.sigrid_motivo,
        partida_leida=reg.partida,
        partida_cod=reg.partida_cod,
        partida_res=reg.partida_res,
        partida_capitulo=reg.partida_capitulo,
        partida_match_method=reg.partida_match_method,
        recurso_ide=reg.recurso_ide,
        recurso_cif=reg.recurso_cif,
        hmo_ide=reg.hmo_ide,
        parte_estado=reg.parte_estado,
        congelado=motivo is not None,
        congelado_motivo=motivo,
        incompat_nivel=incompat.nivel if incompat else None,
        incompat_motivo=incompat.motivo if incompat else None,
        horas_extra_leidas=reg.horas_extra_leidas,
    )

# application/services/recurso_conciliador.py
"""Conciliacion automatica del RECURSO / parte de trabajo para TODOS los
partes (sv3). Se lanza al persistir, junto al casado de partidas.

Por cada linea de parte (de un trabajador ya conciliado contra ``emp``):
  1. Localiza su RECURSO de Sigrid (``res``). F-023 (R25-R29): candidatos =
     recursos de la persona (``res.conide`` = una de sus fichas o
     ``res.cif`` = su DNI) de ALTA a la fecha de la linea y de la empresa de
     su obra (sin obra, la del parte; sin ninguna, cualquiera). Con uno, ese;
     con varios, el ``emp.reside`` de la ficha si es candidato o el unico de
     la ficha casada. ``emp.reside`` NUNCA se asigna fuera de los candidatos.
  2. Localiza el PARTE DE TRABAJO (``hmo``) donde se imputarian las horas:
     por ``reside + obra + ano + mes`` (la fecha del registro da ano/mes).

Resultado por registro: ``recurso_ide`` / ``recurso_cif`` / ``hmo_ide`` /
``parte_estado`` (``ok`` = hay parte; ``sin_parte`` = recurso si pero sin
parte de ese mes/obra; ``sin_recurso`` = no se localizo el recurso).

NO escribe en Sigrid. Best-effort: si Sigrid falla para una obra, esos
registros NO se tocan (se reintentan en la siguiente persistencia). Las
lineas CONGELADAS (F-004) no cambian de recurso ni de estado (R30).
"""
from __future__ import annotations

import logging
import re
import threading
import time
from collections import defaultdict
from contextlib import nullcontext
from datetime import date
from typing import Callable, Mapping

from application.services import text_match as tm
from application.services.jornada_resolver import (
    DetalleJornada,
    Excepcion,
    detalle_jornada_dia,
    jornada_efectiva,
    jornada_semanal_de,
)
from application.services.juntar_lineas import (
    Junta,
    PeticionJuntar,
    planificar_juntas,
    vista_juntada,
)
from application.services.pareja_extra import clave_pareja
from application.services.reajuste_reparto import (
    CONGELAR,
    MATERIALIZAR,
    REAJUSTABLE,
    RESIDUAL,
    RESIDUAL_MANTENER,
    clase_linea,
    decidir_grupo,
    es_rechazado,
    firma_grupo,
)
from application.services.reparto_ponderado import (
    EXTRA,
    ORDINARIA,
    LineaDia,
    PropuestaDia,
    ResultadoDia,
    diferencias_ideal,
    proponer_dia,
    repartir_dia,
)
from application.services.seleccion_sigrid import IndicePersonas
from domain.models.sigrid_models import HmoRow, RecursoRow
from domain.ports.calendario_laboral_port import CalendarioLaboralPort
from domain.ports.jornada_empleado_port import (
    JornadaEmpleadoPort,
    JornadaEmpleadoRow,
)

logger = logging.getLogger(__name__)

#: F-085 (R15): `hora_match_method` de un codigo de hora elegido a mano en
#: el portal (sv4 `set_registro_hora`); el casado de recurso no lo pisa.
METODO_MANUAL = "manual"

#: Mapa candef -> jornada semanal por defecto (F-015). El de verdad llega
#: del cableado (`JORNADA_SEMANAL_POR_CANDEF`, espejo del de sv4); este
#: existe para que los conciliadores construidos sin el —todos los tests
#: anteriores a F-015— sigan calculando exactamente lo de siempre.
MAPA_SEMANAL_POR_DEFECTO: dict[float, float] = {8.0: 40.0, 9.0: 42.0}


def _ano_mes(fecha_int: int | None) -> tuple[int | None, int | None]:
    if not fecha_int:
        return None, None
    return fecha_int // 10000, (fecha_int // 100) % 100


_INCID_TIPOS = {"V", "B", "AT", "FJ", "F", "H", "M"}


def _tipo_inc(res: str | None) -> str | None:
    """Tipo de incidencia (V|B|AT|FJ|F|H|M) leido del parentesis final de la
    descripcion de un codigo de hora, p.ej. 'Vacaciones(V)' -> 'V',
    'Accidente/Enf. Profesional(AT)' -> 'AT'. None si no es una incidencia."""
    if not res:
        return None
    m = re.search(r"\(([A-Za-z]{1,3})\)\s*$", res)
    if not m:
        return None
    t = m.group(1).strip().upper()
    return t if t in _INCID_TIPOS else None


def _tipo(reg: dict) -> str:
    return (reg.get("tipo_hora") or "").strip().lower()


#: Motivos de `elegir_recurso` que dejan la linea sin recurso y el parte a
#: revision (F-023, R29). `desconocido` (la persona no tiene recursos) es
#: el `sin_recurso` de siempre y no sube la revision. F-040 (R11):
#: `con_dni`, el recurso de una linea sin DNI que ahora tiene DNI.
MOTIVOS_SIN_RECURSO_A_REVISAR: frozenset[str] = frozenset(
    {"ambiguo", "solo_baja", "otra_empresa", "con_dni"}
)

#: Estados de `sigrid_estado` que significan "esto ya viajo al ERP" (F-004).
#: F-019 (R15): `dedicacion` (linea publicada en la bandeja de dedicacion)
#: congela igual que `registrado`.
ESTADOS_CONGELADOS: frozenset[str] = frozenset(
    {"encolado", "registrado", "dedicacion"})


def esta_congelado(sigrid_estado: str | None, doc_approved: object) -> bool:
    """True si esa linea NO se puede recalcular (F-004; F-015 R31/R32).

    Misma regla que el portal: linea encolada o registrada en Sigrid, o
    parte aprobado. Escrita UNA vez para que el conciliador y el
    repositorio no puedan discrepar: si uno congelase y el otro no, la
    reversion borraria lo que el calculo da por bueno.
    """
    if bool(doc_approved):
        return True
    return (sigrid_estado or "").strip().lower() in ESTADOS_CONGELADOS


def _congelado(reg: dict) -> bool:
    """`esta_congelado` sobre un registro tal como lo trae el repositorio.

    F-037 (R10): tambien la linea congelada POR SU PAREJA
    (`congelada_por_pareja`, que calcula el repositorio): la base de una
    extra automatica ya en Sigrid, o la extra de una base que ya lo esta.
    Para sv3 cuenta como congelada a todos los efectos (no re-resuelve su
    recurso, suma en el dia, nunca es candidata a recorte ni pivote). La
    regla por linea, `esta_congelado`, no cambia.
    """
    return (esta_congelado(reg.get("sigrid_estado"), reg.get("doc_approved"))
            or bool(reg.get("congelada_por_pareja")))


def _upd(registro_id, recurso_ide, recurso_cif, hmo_ide, estado) -> dict:
    return {
        "registro_id": registro_id, "recurso_ide": recurso_ide,
        "recurso_cif": recurso_cif, "hmo_ide": hmo_ide,
        "parte_estado": estado,
    }


class RecursoConciliador:
    def __init__(
        self,
        *,
        repository,
        lookup,
        calendario: CalendarioLaboralPort | None = None,
        jornada_ordinaria_horas: float = 8.0,
        candef_minimo: float = 2.0,
        ttl_seconds: int = 600,
        mapa_semanal: Mapping[float, float] | None = None,
        jornadas: JornadaEmpleadoPort | None = None,
        jornada_cache_ttl_s: int = 600,
        indice_provider: Callable[[], IndicePersonas] | None = None,
        hoy: Callable[[], date] = date.today,
        reajuste: bool = False,
        juntar_guardadas: bool = False,
    ) -> None:
        # F-046 (DA2): interruptor `REPARTO_REAJUSTE`. Apagado (defecto),
        # la pasada es exactamente la de F-045 y no lee ni escribe
        # `reparto_pendiente` (R10).
        self._reajuste = bool(reajuste)
        # F-089 (R13): interruptor `JUNTAR_GUARDADAS` (en `Settings`, `true`
        # por defecto). Apagado, una pasada con peticion da lo de antes.
        self._juntar_guardadas = bool(juntar_guardadas)
        # repository: SqlAlchemyParteRepository. lookup: SigridLookupPort
        # (fetch_recursos, fetch_reshor, fetch_hmo_obra).
        self._repository = repository
        self._lookup = lookup
        # F-023: fichas y recursos de TODAS las empresas. En produccion es
        # el indice del `SigridMatcherProvider` (el mismo de la ingesta);
        # sin el, solo los recursos del lookup. `hoy` es la fecha de las
        # lineas que no traen fecha.
        self._indice_provider = indice_provider
        self._hoy = hoy
        # Calendario laboral (fin de semana + festivos). Si es None, no
        # se aplica la regla de no laborable (comportamiento anterior).
        self._calendario = calendario
        # Jornada ordinaria por defecto cuando el recurso no informa el
        # CanDefecto (candef vacio): se resta esta cantidad y el resto va
        # a extra.
        self._jornada = float(jornada_ordinaria_horas)
        # CanDefecto <= a este umbral se trata como no informado y se usa
        # la jornada por defecto (evita que un 0/1/2 mande todo a extra).
        self._candef_min = float(candef_minimo)
        self._ttl = int(ttl_seconds)
        self._lock = threading.RLock()
        # costes de horas por recurso: reside -> {ord, ext, candef} (+ ts).
        self._reshor_cache: tuple[float, dict[int, dict]] | None = None
        # hmo por obra: obra_ide -> (timestamp, {(reside,ano,mes): hmo_ide})
        self._hmo_cache: dict[int, tuple[float, dict[tuple, int]]] = {}
        # F-003 (R26): partes cuyo computo se hizo con calendario degradado
        # en la pasada EN CURSO. `conciliar_todos` lo vacia al empezar.
        self._docs_degradados: set[str] = set()
        # F-023 (R29): partes con alguna linea sin recurso por ambiguedad o
        # por tener la persona solo recursos de baja o de otra empresa.
        self._docs_sin_recurso: set[str] = set()
        # F-015: mapa candef -> jornada semanal (`JORNADA_SEMANAL_POR_CANDEF`)
        # y excepciones por trabajador (`empleado_jornada`). Los dos son
        # opcionales: sin ellos, la jornada del dia es el candef efectivo de
        # siempre.
        self._mapa_semanal: Mapping[float, float] = dict(
            MAPA_SEMANAL_POR_DEFECTO if mapa_semanal is None else mapa_semanal
        )
        self._jornadas = jornadas
        self._jornada_ttl = int(jornada_cache_ttl_s)
        # (timestamp, {dni_norm: [filas ordenadas por 'desde' descendente]}).
        self._jornadas_cache: tuple[
            float, dict[str, list[JornadaEmpleadoRow]]
        ] | None = None
        # Avisos de la pasada EN CURSO, que `conciliar_todos` vacia igual que
        # `_docs_degradados`: recursos con el candef fuera del mapa (R10) y si
        # ya se aviso de que `empleado_jornada` no se pudo leer (R17).
        self._avisados_mapa: set[int] = set()
        self._aviso_jornadas_fallo = False
        # F-045 (R25): dias cuyo reparto ideal cambiaria lineas congeladas.
        self._repartos_con_congeladas = 0
        # F-046: estado del reajuste de la pasada EN CURSO (solo con el
        # interruptor): repartos vigentes por (recurso, fecha), lo que se
        # propone y los rechazados que se reparten en residual.
        self._vigentes: dict[tuple, dict] = {}
        self._propuestas: list[dict] = []
        self._mantenidos: list[int] = []
        self._grupos_vistos: set[tuple] = set()
        self._grupos_presentes: set[tuple] = set()

    # ----- fichas y recursos (maestros, F-023) ----- #
    def _indice(self) -> IndicePersonas:
        """El indice de personas de esta pasada. Con proveedor, el de la
        ingesta; sin el (tests y herramientas), los recursos del lookup."""
        if self._indice_provider is not None:
            return self._indice_provider()
        try:
            recursos: list[RecursoRow] = self._lookup.fetch_recursos()
        except Exception as exc:  # noqa: BLE001
            logger.warning("[recurso-concil] fallo leyendo recursos: %r", exc)
            recursos = []
        return IndicePersonas([], recursos)

    # ----- costes de horas por recurso (reshor) ----- #
    def _reshor_index(self, by_ide: dict[int, RecursoRow]) -> dict[int, dict]:
        """reside -> {'ord': ReshorRow|None, 'ext': ReshorRow|None,
        'candef': float|None}. ``ord`` es la hora LABORABLE (la hora por
        defecto del recurso, ``res.horide``; si falta, la primera ext=0);
        ``ext`` la primera hora extra; ``candef`` la cantidad por defecto de
        la hora laborable (jornada por defecto)."""
        now = time.time()
        with self._lock:
            if self._reshor_cache is not None and (
                now - self._reshor_cache[0]
            ) < self._ttl:
                return self._reshor_cache[1]
        try:
            filas = self._lookup.fetch_reshor()
        except Exception as exc:  # noqa: BLE001
            logger.warning("[recurso-concil] fallo leyendo reshor: %r", exc)
            return {}   # sin reshor: no se pisa la hora (solo categoria)
        por_reside: dict[int, list] = defaultdict(list)
        for f in filas:
            por_reside[f.reside].append(f)
        idx: dict[int, dict] = {}
        for reside, lst in por_reside.items():
            rec = by_ide.get(reside)
            horide_def = rec.horide_def if rec is not None else None
            # Separar el grupo del recurso en INCIDENCIAS (por el (TIPO) de la
            # descripcion) y horas de TRABAJO (el resto; los codigos de
            # incidencia CIx que no mapean a un tipo de parte, p.ej. CIZ, se
            # descartan).
            incidencias: dict[str, object] = {}
            trabajo: list = []
            for f in lst:
                t = _tipo_inc(f.res)
                cod = (f.cod or "").upper()
                if t:
                    incidencias.setdefault(t, f)
                elif cod.startswith("CI"):
                    continue
                else:
                    trabajo.append(f)
            # Ordinaria: hora por defecto del recurso; si falta, la primera
            # no-extra; si no, la primera de trabajo.
            ordinaria = None
            if horide_def is not None:
                ordinaria = next(
                    (f for f in trabajo if f.horide == horide_def), None
                )
            if ordinaria is None:
                ordinaria = next((f for f in trabajo if f.ext == 0), None)
            if ordinaria is None and trabajo:
                ordinaria = trabajo[0]
            # Extra: por el flag ext=1; si el flag no la marca (Sigrid no
            # siempre lo informa), por la palabra "extra" en la descripcion;
            # como ultimo recurso, la hora de trabajo distinta de la ordinaria.
            extra = next((f for f in trabajo if f.ext == 1), None)
            if extra is None:
                extra = next(
                    (f for f in trabajo
                     if "extra" in tm.normalize(f.res or "")), None
                )
            if extra is None and ordinaria is not None:
                extra = next(
                    (f for f in trabajo if f.horide != ordinaria.horide), None
                )
            idx[reside] = {
                "ord": ordinaria,
                "ext": extra,
                "candef": ordinaria.candef if ordinaria is not None else None,
                "incidencias": incidencias,
            }
        with self._lock:
            self._reshor_cache = (now, idx)
        logger.info("[recurso-concil] reshor: %s recursos con horas", len(idx))
        return idx

    # ----- pisado de categoria + codigo de hora desde el recurso ----- #
    def _overwrite(
        self,
        reg: dict,
        ride: int,
        by_ide: dict[int, RecursoRow],
        reshor_idx: dict[int, dict],
    ) -> dict:
        """Campos que el RECURSO impone sobre el registro al casar: categoria
        (clasificacion del recurso), codigo de hora (su hora laborable/extra)
        y la jornada por defecto (candef). Devuelve solo las claves a pisar;
        las incidencias NO pisan la hora (D2). Emite warning si el codigo de
        hora impuesto difiere del que ya tenia el registro.

        F-085 (R15, R16, D8): un codigo elegido a mano en el portal
        (`hora_match_method = "manual"`) no se pisa, sea de horas o de
        incidencia; solo categoria, `hora_candef` y `recurso_precio_hora`.
        Si el del recurso difiere, INFO `hora_manual_respetada` con el
        registro y los codigos (sin nombres ni DNIs)."""
        out: dict = {}
        rec = by_ide.get(ride)
        if rec is not None and rec.restip_res:
            out["categoria"] = rec.restip_res
        hsel = reshor_idx.get(ride)
        if not hsel:
            return out
        if hsel.get("candef") is not None:
            out["hora_candef"] = hsel["candef"]
        ord_row = hsel.get("ord")
        if ord_row is not None and ord_row.pre is not None:
            out["recurso_precio_hora"] = ord_row.pre
        hora = self._hora_del_recurso(reg, hsel)
        if reg.get("hora_match_method") == METODO_MANUAL:
            # F-085 (R15, R16, D8): el codigo elegido a mano en el portal
            # no se pisa (como la partida); solo categoria, candef y precio.
            if hora is not None and reg.get("hora_ide") != hora.horide:
                logger.info(
                    "[recurso-concil] hora_manual_respetada registro=%s "
                    "recurso=%s manual=%s/%s recurso_propone=%s/%s",
                    reg.get("registro_id"), ride, reg.get("hora_ide"),
                    reg.get("hora_codigo"), hora.horide, hora.cod)
            return out
        if hora is None:
            return out
        prev_ide = reg.get("hora_ide")
        if prev_ide is not None and prev_ide != hora.horide:
            logger.warning(
                "[recurso-concil] DIFERENCIA codigo de hora en registro=%s "
                "recurso=%s: previo=%s/%s -> recurso=%s/%s "
                "(categoria leida=%r recurso=%r)",
                reg.get("registro_id"), ride, prev_ide, reg.get("hora_codigo"),
                hora.horide, hora.cod, reg.get("categoria"),
                out.get("categoria"),
            )
            metodo = "recurso_difiere"
        else:
            metodo = "recurso"
        out["hora_ide"] = hora.horide
        out["hora_codigo"] = hora.cod
        out["hora_descripcion"] = hora.res
        out["hora_ext"] = hora.ext
        out["hora_match_method"] = metodo
        return out

    @staticmethod
    def _hora_del_recurso(reg: dict, hsel: dict):
        """El codigo de hora que el recurso impone a la linea, o None."""
        tipo = (reg.get("tipo_hora") or "").strip().lower()
        if tipo not in ("", "normal", "extra"):
            # Incidencia (V|B|AT|FJ|F|H|M): coge SU codigo del grupo del
            # recurso (reshor), nunca la ordinaria. Si el recurso no tiene ese
            # codigo de incidencia, no se pisa (se mantiene el resuelto).
            return (hsel.get("incidencias") or {}).get(tipo.upper())
        if tipo == "extra":
            return hsel.get("ext") or hsel.get("ord")  # D3: sin extra -> normal
        return hsel.get("ord")


    # ----- hmo por obra ----- #
    def _hmo_index(self, obra_ide: int) -> dict[tuple, int] | None:
        now = time.time()
        with self._lock:
            hit = self._hmo_cache.get(obra_ide)
            if hit is not None and (now - hit[0]) < self._ttl:
                return hit[1]
        try:
            filas: list[HmoRow] = self._lookup.fetch_hmo_obra(obra_ide)
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "[recurso-concil] fallo leyendo hmo obra=%s: %r", obra_ide, exc
            )
            return None
        idx: dict[tuple, int] = {}
        for h in filas:
            if h.reside is None or h.ano is None or h.mes is None:
                continue
            idx.setdefault((h.reside, h.ano, h.mes), h.ide)
        with self._lock:
            self._hmo_cache[obra_ide] = (now, idx)
        logger.info(
            "[recurso-concil] obra=%s hmo=%s partes indexados", obra_ide, len(idx)
        )
        return idx

    def _resuelve_recurso(self, reg: dict, indice: IndicePersonas) -> int | None:
        """R25-R29: el recurso de la linea, o None."""
        fecha = reg.get("fecha_int") or int(self._hoy().strftime("%Y%m%d"))
        empresa = indice.empresa_de_obra(reg.get("obra_ide"))
        if empresa is None:
            empresa = reg.get("parte_empresa")
        res = indice.elegir_recurso(
            reg.get("empleado_dni"), reg.get("empleado_ide"),
            reg.get("empleado_reside"), empresa, fecha,
        )
        if res.descartados_baja or res.descartados_otra_empresa:
            logger.info(
                "[recurso-concil] registro=%s: %s recurso(s) descartado(s) "
                "(baja=%s, otra empresa=%s) empresa=%s fecha=%s",
                reg.get("registro_id"),
                res.descartados_baja + res.descartados_otra_empresa,
                res.descartados_baja, res.descartados_otra_empresa,
                empresa, fecha,
            )
        if res.motivo in MOTIVOS_SIN_RECURSO_A_REVISAR:
            logger.warning(
                "[recurso-concil] registro=%s SIN recurso: %s (empresa=%s "
                "fecha=%s); el parte %s va a revision.",
                reg.get("registro_id"), res.motivo, empresa, fecha,
                reg.get("document_id"),
            )
            self._docs_sin_recurso.add(str(reg.get("document_id")))
        return res.ide

    @staticmethod
    def _fijar_congelada(reg: dict, ride_por_reg: dict[int, int]) -> bool:
        """R30: una linea congelada no se re-resuelve; su recurso actual
        cuenta en el dia. Devuelve True si la linea esta congelada."""
        if not _congelado(reg):
            return False
        if reg.get("recurso_ide"):
            ride_por_reg[reg["registro_id"]] = reg["recurso_ide"]
        return True

    def conciliar_todos(self, juntar: PeticionJuntar | None = None) -> dict:
        """Una pasada completa. F-046 (R18): bajo el candado de la pasada
        del repositorio (serializa replicas de sv3); si no se obtiene a
        tiempo, la excepcion sube y el mensaje se reintenta. Un repositorio
        sin candado (dobles anteriores a F-046) corre sin el.

        F-089 (R1, R8, R11): con `juntar` y el interruptor encendido, junta
        en la misma pasada las lineas pendientes de esos partes (y solo de
        esos) antes del casado y del reparto."""
        candado = getattr(self._repository, "candado_pasada", None)
        with (candado() if candado is not None else nullcontext()):
            return self._pasada(juntar)

    def _reiniciar_pasada(self) -> None:
        """Las marcas son de ESTE calculo, no un residuo del anterior."""
        self._propuestas = []
        self._mantenidos = []
        self._grupos_vistos = set()
        self._docs_degradados = set()
        self._docs_sin_recurso = set()
        self._avisados_mapa = set()
        self._aviso_jornadas_fallo = False
        self._jornadas_cache = None
        self._repartos_con_congeladas = 0

    @staticmethod
    def _planificar(lectura, peticion: PeticionJuntar | None) -> list[Junta]:
        """F-089 (R12): las juntas de la pasada; si planificar lanza,
        WARNING y ninguna."""
        if peticion is None:
            return []
        try:
            return planificar_juntas(
                lectura.registros, peticion,
                getattr(lectura, "aplicando", frozenset()))
        except Exception as exc:  # noqa: BLE001
            logger.warning("[recurso-concil] F-089 planificar la junta fallo "
                           "(%s): se reparte sin juntar.", type(exc).__name__)
            return []

    def _pasada(self, juntar: PeticionJuntar | None = None) -> dict:
        # Idempotencia: el dia se recalcula desde el estado original del
        # parte, con las extras por jornada de pasadas anteriores revertidas
        # (bases restauradas, `extra_auto` fuera). F-037: la base y sus
        # extras automaticas se congelan JUNTAS; si una ya esta en Sigrid,
        # la pareja ni se revierte ni se vuelve a partir.
        # F-069: ese revert ya NO se escribe antes de calcular. La lectura
        # (`leer_pasada`) lo aplica en memoria y la escritura final
        # (`escribir_pasada`) hace revert, casados y splits en UNA
        # transaccion, reutilizando el `id` de las extras que siguen
        # haciendo falta; nadie ve una pareja a medias.
        # F-046 (R15): lo aplicado en Sigrid se lleva a `partes` ANTES de
        # leer y repartir, para que el dia se calcule ya con ello.
        materializacion = {"materializados": 0, "descuadrados": 0}
        if self._reajuste:
            materializacion = self._repository.materializar_repartos()
        self._reiniciar_pasada()

        lectura = self._repository.leer_pasada()
        self._vigentes = (self._repository.repartos_vigentes()
                          if self._reajuste else {})
        indice = self._indice()
        by_ide = {r.ide: r for r in indice.recursos}
        reshor_idx = self._reshor_index(by_ide)

        # F-089 (R8, R12, R13): la junta va antes del casado y del reparto,
        # que se calculan ya sobre la linea juntada. Si aplicarla falla, la
        # pasada se repite sin juntar nada.
        peticion = juntar if self._juntar_guardadas else None
        juntas = self._planificar(lectura, peticion)
        try:
            calculo = self._calcular_y_escribir(
                lectura, juntas, peticion, indice, by_ide, reshor_idx)
        except Exception as exc:
            if not juntas:
                raise
            logger.warning("[recurso-concil] F-089 aplicar la junta fallo "
                           "(%s): se reparte sin juntar.", type(exc).__name__)
            self._reiniciar_pasada()
            calculo = self._calcular_y_escribir(
                lectura, [], peticion, indice, by_ide, reshor_idx)
        escritura, registros, con_parte, pisados = calculo
        actualizados = escritura.actualizados
        reclasificadas = escritura.aplicados
        guardado = {"propuestos": 0, "mantenidos": 0}
        if self._reajuste:
            guardado = self._guardar_repartos()
        a_revisar = self._marcar_partes_degradados()
        sin_recurso = self._marcar_revision(
            self._docs_sin_recurso, "linea SIN recurso (ambiguo, de baja o "
            "de otra empresa)")
        logger.info(
            "[recurso-concil] registros=%s actualizados=%s con_parte=%s "
            "pisados=%s extras_reclasificadas=%s partes_a_revisar=%s "
            "partes_sin_recurso=%s repartos_con_congeladas=%s "
            "extras_nuevas=%s extras_reutilizadas=%s extras_borradas=%s "
            "parejas_cambiadas=%s",
            len(registros), actualizados, con_parte, pisados, reclasificadas,
            a_revisar, sin_recurso, self._repartos_con_congeladas,
            escritura.nuevas, escritura.reutilizadas, escritura.borradas,
            escritura.parejas_cambiadas,
        )
        resultado = {
            "registros": len(registros),
            "actualizados": actualizados,
            "con_parte": con_parte,
            "pisados": pisados,
            "extras_reclasificadas": reclasificadas,
            "partes_a_revisar": a_revisar,
            "partes_sin_recurso": sin_recurso,
            "repartos_con_congeladas": self._repartos_con_congeladas,
        }
        if peticion is not None:
            # F-089 (R14): solo con peticion y el interruptor encendido.
            resultado["juntas"] = int(getattr(escritura, "juntas", 0))
            resultado["absorbidas"] = int(getattr(escritura, "absorbidas", 0))
            logger.info(
                "[recurso-concil] F-089 juntas: alcance=%s grupos=%s "
                "absorbidas=%s", len(peticion.documentos),
                resultado["juntas"], resultado["absorbidas"])
        if self._reajuste:
            # R19: solo con el interruptor (apagado, el dict de F-045).
            resultado.update({
                "repartos_propuestos": int(guardado.get("propuestos", 0)),
                "repartos_materializados": int(
                    materializacion.get("materializados", 0)),
                "repartos_mantenidos": int(guardado.get("mantenidos", 0)),
                "repartos_descuadrados": int(
                    materializacion.get("descuadrados", 0)),
                # F-096 (R23): pendientes que no nacieron por tener ya
                # lineas fuera del grupo.
                "repartos_descartados": int(guardado.get("descartados", 0)),
            })
            logger.info(
                "[recurso-concil] reajuste: propuestos=%s materializados=%s "
                "mantenidos=%s descuadrados=%s descartados=%s",
                resultado["repartos_propuestos"],
                resultado["repartos_materializados"],
                resultado["repartos_mantenidos"],
                resultado["repartos_descuadrados"],
                resultado["repartos_descartados"])
        return resultado

    def _calcular_y_escribir(self, lectura, juntas: list[Junta],
                             peticion: PeticionJuntar | None, indice,
                             by_ide: dict, reshor_idx: dict) -> tuple:
        """Casado, reparto y la escritura unica de F-069 sobre la vista
        juntada (F-089). Devuelve `(escritura, registros, con_parte,
        pisados)`."""
        registros = (vista_juntada(lectura.registros, juntas) if juntas
                     else lectura.registros)
        por_obra: dict[int | None, list[dict]] = defaultdict(list)
        for r in registros:
            por_obra[r.get("obra_ide")].append(r)

        ride_por_reg: dict[int, int] = {}
        updates: list[dict] = []
        con_parte = 0
        pisados = 0
        for obra_ide, regs in por_obra.items():
            if not obra_ide:
                # Sin obra casada: no se puede localizar el parte, pero si el
                # recurso se resuelve igualmente se pisa categoria/hora.
                for r in regs:
                    if self._fijar_congelada(r, ride_por_reg):
                        continue
                    ride = self._resuelve_recurso(r, indice)
                    estado = "sin_parte" if ride else "sin_recurso"
                    u = _upd(r["registro_id"], ride, r.get("empleado_dni"),
                             None, estado)
                    if ride:
                        ride_por_reg[r["registro_id"]] = ride
                        ov = self._overwrite(r, ride, by_ide, reshor_idx)
                        if ov:
                            pisados += 1
                        u.update(ov)
                    updates.append(u)
                continue
            idx = self._hmo_index(obra_ide)
            if idx is None:
                continue  # Sigrid fallo: no tocar, se reintenta luego
            for r in regs:
                if self._fijar_congelada(r, ride_por_reg):
                    continue
                ride = self._resuelve_recurso(r, indice)
                if not ride:
                    updates.append(
                        _upd(r["registro_id"], None, r.get("empleado_dni"),
                             None, "sin_recurso")
                    )
                    continue
                ride_por_reg[r["registro_id"]] = ride
                ano, mes = _ano_mes(r.get("fecha_int"))
                hmo_ide = idx.get((ride, ano, mes)) if ano and mes else None
                if hmo_ide:
                    con_parte += 1
                    estado = "ok"
                else:
                    estado = "sin_parte"
                u = _upd(r["registro_id"], ride, r.get("empleado_dni"),
                         hmo_ide, estado)
                ov = self._overwrite(r, ride, by_ide, reshor_idx)
                if ov:
                    pisados += 1
                u.update(ov)
                updates.append(u)

        # Segunda pasada: pasar a extra el exceso de horas ORDINARIAS sobre
        # la JORNADA DEL DIA, por (recurso, dia) across obras.
        splits = self._reclasificar_extras_jornada(
            registros, ride_por_reg, reshor_idx
        )
        # F-069 (R8, R10): todo lo de fuera ya esta leido; una escritura.
        # F-089: la junta va en ella (y solo entonces con sus argumentos:
        # los dobles anteriores no los conocen).
        if juntas:
            escritura = self._repository.escribir_pasada(
                lectura, updates, splits, juntas=juntas,
                actor=peticion.actor if peticion is not None else None)
        else:
            escritura = self._repository.escribir_pasada(
                lectura, updates, splits)
        return escritura, registros, con_parte, pisados

    def _guardar_repartos(self) -> dict:
        """F-046: deja `reparto_pendiente` como dice la pasada. Un reparto
        vivo cuyo grupo ya no existe (todas sus lineas fuera: papelera,
        parte borrado) pasa a obsoleto; uno cuyo grupo existe pero esta
        pasada no repartio (p. ej. recurso sin hora extra) no se toca."""
        for clave in self._vigentes:
            if (clave not in self._grupos_vistos
                    and clave not in self._grupos_presentes):
                self._propuestas.append({
                    "recurso_ide": clave[0], "fecha_int": clave[1],
                    "firma": "", "cambios": None})
        return self._repository.guardar_repartos(self._propuestas,
                                                 self._mantenidos)

    def _marcar_partes_degradados(self) -> int:
        """R26: los partes calculados a ciegas quedan para revisar.

        sv3 no puede bloquear nada (es un worker de cola y la
        persistencia es best-effort), pero un festivo mal resuelto en
        silencio cambia el reparto ordinaria/extra: al menos que se sepa.
        """
        return self._marcar_revision(
            getattr(self, "_docs_degradados", set()), "calendario DEGRADADO")

    def _marcar_revision(self, documentos: set[str], motivo: str) -> int:
        """Sube `review_required` en esos partes; nunca rompe la pasada.

        Lo usan el calendario degradado (F-003, R26) y las lineas sin
        recurso por ambiguedad, baja u otra empresa (F-023, R29).
        """
        docs = sorted(documentos)
        if not docs:
            return 0
        marcar = getattr(self._repository, "marcar_review_required", None)
        if marcar is None:
            logger.warning(
                "[recurso-concil] %s en %s parte(s), pero el repositorio no "
                "sabe marcarlos para revision.", motivo, len(docs),
            )
            return 0
        logger.warning(
            "[recurso-concil] %s en %s parte(s): se marcan para revision "
            "(%s).", motivo, len(docs), ", ".join(docs[:10]),
        )
        try:
            marcar(docs)
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "[recurso-concil] no se pudieron marcar los partes para "
                "revision: %r", exc,
            )
            return 0
        return len(docs)

    # ----- exceso de jornada -> extra (por recurso y dia, across obras) ----- #
    def _reclasificar_extras_jornada(
        self,
        registros: list[dict],
        ride_por_reg: dict[int, int],
        reshor_idx: dict[int, dict],
    ) -> list[dict]:
        """Normaliza el desglose ordinaria/extra por (recurso, dia) reuniendo
        TODAS las obras. En DIA LABORABLE las ordinarias finales del dia
        suman la JORNADA DEL DIA (F-015) y la extra es la resta, que puede
        salir NEGATIVA (viernes tipico: trabaja 6 con jornada 8 -> ordinaria
        8, extra -2).

        La jornada del dia ya NO es plana: es el CanDefecto efectivo salvo
        el ULTIMO dia laborable de la semana del trabajador, que recibe el
        resto de la jornada semanal (`max(0, S - 4c)`). Con candef 8 y
        S 40 el resto vale 8 y no cambia nada respecto a antes de F-015.

        - F-045: la jornada se REPARTE en proporcion a las horas de cada
          obra (ordinarias y extras explicitas) y, dentro de cada obra, a
          las de cada ordinaria, por mayor resto y a medias horas
          (`reparto_ponderado.repartir_dia`). Cada ordinaria cuya cuota no
          sea sus horas se parte en ordinaria = cuota y una extra
          automatica = horas - cuota. Ya no hay «ultimo parte en llegar».
        - Lo CONGELADO (F-004; su pareja, F-037) no se toca y sus
          ordinarias cuentan: se reparte lo que queda de jornada. Si no
          cuadra sin tocarlo, ningun split y WARNING. Si el reparto ideal
          lo cambiaria, WARNING de medicion y `repartos_con_congeladas`.
        - Las lineas en la PAPELERA no entran en el reparto (R27).
        - Dias laborables SIN horas ordinarias (solo extras explicitas o
          incidencias) no se normalizan: se respeta el desglose del parte.
        - Fin de semana / festivo: sin jornada ordinaria, TODO lo ordinario
          pasa a extra (igual que antes).
        - RECURSO SIN CODIGO DE HORA EXTRA (p.ej. mensuales tipo encargado):
          NO se normaliza nada. Se respetan las horas del parte tal cual
          (ordinarias y extras) y se emite un WARNING: esas extras no tienen
          codigo de hora extra en Sigrid, por lo que al traspasarlas se
          quedaran a CERO.

        Solo calcula los 'splits'; la BD la toca el repositorio. Los
        registros llegan con las extras automaticas previas ya revertidas EN
        MEMORIA (F-069, `leer_pasada`), asi el calculo parte siempre del
        desglose original del parte; `escribir_pasada` aplica los splits
        reutilizando las extras que la pareja ya tenia."""
        grupos: dict[tuple[int, int | None], list[dict]] = defaultdict(list)
        for r in registros:
            if r.get("deleted_at_utc"):
                # R27 (F-045, DA9): la papelera no pesa en el dia.
                continue
            ride = ride_por_reg.get(r["registro_id"])
            if ride is None:
                continue
            grupos[(ride, r.get("fecha_int"))].append(r)
        self._grupos_presentes = set(grupos)

        splits: list[dict] = []
        for (ride, fecha_int), regs in grupos.items():
            hsel = reshor_idx.get(ride)
            if not hsel:
                continue
            hora_ext = hsel.get("ext")
            if hora_ext is None:
                # Recurso SIN codigo de hora extra en Sigrid (p.ej. mensuales
                # tipo encargado, codigo MENC): NO se calcula nada, se dejan
                # las horas del parte tal cual (ordinarias y extras). Aviso de
                # que esas extras se quedaran a CERO al traspasarlas, por no
                # existir un codigo de hora extra al que imputarlas.
                horas_extra_dia = sum(
                    (x.get("horas") or 0.0)
                    for x in regs if _tipo(x) == "extra"
                )
                if abs(horas_extra_dia) > 1e-9:
                    logger.warning(
                        "[recurso-concil] recurso=%s dia=%s SIN codigo de "
                        "hora extra: se respetan las horas del parte, pero "
                        "las %.2f h extra se traspasaran a CERO.",
                        ride, self._fecha_int_to_iso(fecha_int),
                        horas_extra_dia,
                    )
                continue

            # CanDefecto real del recurso (lo que dice Sigrid; puede ser
            # None/0/2...). Se PERSISTE tal cual para diagnostico; el
            # calculo usa el "efectivo".
            candef_real = hsel.get("candef")
            # CONGELADOS (F-015, R32): las lineas que ya viajaron a Sigrid
            # SUMAN en el total del dia —si no, un dia mixto le regalaria
            # al trabajador una segunda jornada— pero el reparto no las
            # toca (F-045: son fijas y se reparte lo que queda, R22).
            todas_ordinarias = [x for x in regs if _tipo(x) in ("", "normal")]
            total_ord = sum((x.get("horas") or 0.0) for x in todas_ordinarias)
            fecha_iso = self._fecha_int_to_iso(fecha_int)

            marca = ""
            if self._es_no_laborable(fecha_int, regs):
                # Fin de semana / festivo: NO hay jornada ordinaria, TODO
                # el trabajo ordinario pasa a extra (las extras explicitas
                # ya lo son): es un reparto de jornada 0.
                if total_ord <= 1e-9:
                    continue
                jornada = 0.0
                logger.info(
                    "[recurso-concil] dia NO laborable %s (recurso=%s): "
                    "horas ordinarias -> extra.", fecha_iso, ride,
                )
            else:
                # DIA LABORABLE sin ordinarias: no se normaliza.
                if total_ord <= 1e-9:
                    continue
                # JORNADA DEL DIA (F-015). Sigue partiendo del CanDefecto
                # efectivo de F-003 —un 0/1/2 de Sigrid no puede mandar el
                # dia entero a extra—, pero ya no es plano: el ULTIMO dia
                # laborable de la semana recibe el resto de la jornada
                # semanal. El dia ya se sabe laborable, asi que se le pasa
                # al resolutor esa respuesta hecha para no preguntarla dos
                # veces al calendario.
                memo: dict[str, bool] = {}
                if fecha_iso is not None:
                    memo[fecha_iso] = True
                detalle = self._detalle_jornada(
                    fecha_int, regs, candef_real, memo
                )
                self._avisar_candef_fuera_del_mapa(ride, detalle, candef_real)
                marca = self._marca_jornada(detalle)
                jornada = detalle.horas

            lineas = self._lineas_dia(regs, reajuste=self._reajuste)
            if self._reajuste:
                # F-046: el reparto lo decide el reajuste (design §3).
                resultado = self._reajustar(ride, fecha_int, regs, lineas,
                                            jornada, hora_ext, fecha_iso)
            else:
                if any(ln.fija for ln in lineas):
                    self._medir_ideal(lineas, jornada, fecha_iso, ride)
                resultado = repartir_dia(lineas, jornada)
            if not resultado.cuadra:
                # R32 (F-015) / R23 (F-045): si el dia no cuadra sin tocar
                # una linea congelada, no se genera NADA y se avisa.
                # Ajustar la mitad seria peor: dejaria el dia con un total
                # distinto del que firmo el encargado.
                disponible = sum(
                    max(0.0, x.get("horas") or 0.0)
                    for x in todas_ordinarias if not _congelado(x))
                logger.warning(
                    "[recurso-concil] dia %s (recurso=%s) NO se puede cuadrar "
                    "sin tocar lineas CONGELADAS (ya en Sigrid o parte "
                    "aprobado): faltan %.2f h ajustables y hay %.2f. No se "
                    "genera ningun split.",
                    fecha_iso, ride, abs(total_ord - jornada), disponible,
                )
                continue
            if resultado.n_lineas >= 2 or marca:
                # R30: traza del reparto (sin nombres ni DNIs). Cada obra
                # repartida tiene al menos una linea, asi que >= 2 obras
                # implica >= 2 lineas.
                logger.info(
                    "[recurso-concil] reparto %s (recurso=%s): jornada=%.2f "
                    "paso=%.2f obras=%s lineas=%s.%s",
                    fecha_iso, ride, jornada, resultado.paso,
                    resultado.n_obras, resultado.n_lineas, marca,
                )
            for a in resultado.ajustes:
                splits.append({
                    "normal_id": a.registro_id,
                    "horas_norm": a.horas_norm,
                    "horas_orig": a.horas_orig,
                    "extra_horas": a.extra_horas,
                    "hora_ext_ide": hora_ext.horide,
                    "hora_ext_cod": hora_ext.cod,
                    "hora_ext_desc": hora_ext.res,
                    "hora_ext_ext": hora_ext.ext,
                    "hora_candef": candef_real,
                })
        return splits

    # ----- reparto ponderado del dia (F-045) ----- #
    @staticmethod
    def _lineas_dia(regs: list[dict], reajuste: bool = False
                    ) -> list[LineaDia]:
        """Las ordinarias y extras del grupo como `LineaDia` (las
        incidencias no participan, R21). Fija = congelada, tambien por su
        pareja (R26); la ordinaria sin horas la fija el propio reparto.
        Una extra automatica lleva el `registro_id` de la base de su
        pareja, que solo usa la medicion del ideal (R25).

        F-046: con `reajuste`, cada congelada lleva ademas si es
        reajustable (`clase_linea`); sin el, `reajustable` queda en su
        defecto (falso) y todo es como en F-045."""
        ordenados = sorted(regs, key=lambda z: z["registro_id"])
        bases = {
            clave_pareja(x): x["registro_id"] for x in ordenados
            if _tipo(x) in ("", "normal")
        }
        lineas: list[LineaDia] = []
        for x in ordenados:
            tipo = _tipo(x)
            if tipo in ("", "normal"):
                tipo_linea = ORDINARIA
            elif tipo == "extra":
                tipo_linea = EXTRA
            else:
                continue
            extra_auto = bool(x.get("extra_auto"))
            fija = _congelado(x)
            lineas.append(LineaDia(
                registro_id=x["registro_id"],
                obra_ide=x.get("obra_ide"),
                tipo=tipo_linea,
                horas=x.get("horas") or 0.0,
                horas_orig=x.get("horas_orig"),
                fija=fija,
                extra_auto=extra_auto,
                # Solo una extra automatica que SIGUE siendo extra tiene base:
                # sv4 puede reclasificar una `extra_auto` a ordinaria, y
                # entonces es una linea normal (pesa por si misma, R25).
                base_id=(bases.get(clave_pareja(x))
                         if extra_auto and tipo_linea == EXTRA else None),
                reajustable=(reajuste and clase_linea(
                    x, congelada=fija) == REAJUSTABLE),
            ))
        return lineas

    # ----- reajuste del reparto (F-046) ----- #
    def _reajustar(self, ride: int, fecha_int: int | None, regs: list[dict],
                   lineas: list[LineaDia], jornada: float, hora_ext,
                   fecha_iso: str | None) -> ResultadoDia:
        """El reparto del grupo con el interruptor encendido (design §3).

        - `aplicado` (lo materializa el repositorio) o `aplicando`: ni la
          fila ni lo congelado se tocan; lo libre recibe el ideal.
        - `rechazado`/`mantenido` con la firma vigente: residual (F-045) y
          `mantenido` (R14).
        - sin ordinarias libres: residual y, si habia reparto vivo, que la
          pasada decida si queda obsoleto (R12).
        - si no, `proponer_dia`: con cambios, lo libre recibe el ideal y el
          grupo queda propuesto (R11); sin cambios, residual (el vivo pasa
          a obsoleto)."""
        clave = (ride, fecha_int)
        self._grupos_vistos.add(clave)
        firma = firma_grupo(regs)
        fila = self._vigentes.get(clave)
        hay_libres = any(ln.tipo == ORDINARIA and not ln.fija for ln in lineas)
        modo = decidir_grupo(fila, firma, hay_libres)
        residual = repartir_dia(lineas, jornada)
        if modo == RESIDUAL_MANTENER:
            if es_rechazado(fila):
                self._mantenidos.append(int(fila["id"]))  # type: ignore[index]
            return residual
        sin_propuesta = {"recurso_ide": ride, "fecha_int": fecha_int,
                         "firma": firma, "cambios": None}
        if modo == RESIDUAL:
            if fila is not None:
                self._propuestas.append(sin_propuesta)
            return residual
        p = proponer_dia(lineas, jornada)
        ideal = ResultadoDia(p.cuadra, p.paso, p.ajustes, residual.n_obras,
                             residual.n_lineas)
        if modo in (MATERIALIZAR, CONGELAR):
            return ideal
        if p.cuadra and p.cambios:
            self._propuestas.append({
                "recurso_ide": ride, "fecha_int": fecha_int, "firma": firma,
                "cambios": self._cambios_reparto(p, regs, hora_ext)})
            logger.info(
                "[recurso-concil] reparto propuesto %s (recurso=%s): %s.",
                fecha_iso, ride, ", ".join(
                    (f"registro {c.registro_id}" if c.registro_id is not None
                     else f"extra nueva de {c.base_registro_id}")
                    + f" {c.antes:.2f} -> {c.despues:.2f}"
                    for c in p.cambios))
            return ideal
        if fila is not None:
            self._propuestas.append(sin_propuesta)
        return residual

    @staticmethod
    def _cambios_reparto(p: PropuestaDia, regs: list[dict],
                         hora_ext) -> dict:
        """El JSON de `reparto_pendiente.cambios` (design §5): los ids del
        grupo y, por cambio, lo que sv4 ensena y sv5 necesita. Sin nombres
        ni DNIs; obra y linea de Sigrid las completa el repositorio."""
        por_id = {r["registro_id"]: r for r in regs}
        cambios: list[dict] = []
        for c in p.cambios:
            nueva = c.registro_id is None
            reg = por_id.get(c.base_registro_id if nueva else c.registro_id,
                             {})
            item = {
                "registro_id": c.registro_id,
                "base_registro_id": c.base_registro_id,
                "tipo": c.tipo, "antes": c.antes, "despues": c.despues,
                "extra_auto": True if nueva else bool(reg.get("extra_auto")),
                "sigrid_estado": (reg.get("sigrid_estado") or None),
                "document_id": reg.get("document_id"),
                "obra_ide": reg.get("obra_ide"),
            }
            if nueva:
                item["hora_ext"] = {"ide": hora_ext.horide,
                                    "cod": hora_ext.cod,
                                    "desc": hora_ext.res,
                                    "ext": hora_ext.ext}
            cambios.append(item)
        return {"ids_grupo": sorted(r["registro_id"] for r in regs),
                "cambios": cambios,
                "foto": RecursoConciliador._foto_reparto(p, regs)}

    @staticmethod
    def _foto_reparto(p: PropuestaDia, regs: list[dict]) -> dict:
        """F-096 (R20): lo que queda escrito para cada id del grupo tras la
        pasada, para que «Aplicar» (sv4) compruebe que nada cambio desde
        la propuesta: `horas` (las `horas_norm` del ajuste de una ordinaria
        libre ajustada por el ideal; si no, las leidas), `tipo_hora` y
        `sigrid_estado` leidos. Sin nombres ni DNIs."""
        norm = {a.registro_id: a.horas_norm for a in p.ajustes}
        foto: dict[str, dict] = {}
        for r in regs:
            rid = r["registro_id"]
            horas = norm.get(rid, r.get("horas"))
            foto[str(rid)] = {"horas": float(horas or 0.0),
                              "tipo_hora": r.get("tipo_hora"),
                              "sigrid_estado": r.get("sigrid_estado")}
        return foto

    def _medir_ideal(self, lineas: list[LineaDia], jornada: float,
                     fecha_iso: str | None, ride: int) -> None:
        """R25: si el reparto ideal cambiaria lineas ya congeladas, se
        avisa y se cuenta (lo reajustara F-046). No se aplica nada."""
        diferencias = diferencias_ideal(lineas, jornada)
        if not diferencias:
            return
        self._repartos_con_congeladas += 1
        logger.warning(
            "[recurso-concil] reparto %s (recurso=%s): el reparto ideal "
            "cambiaria lineas ya en Sigrid o de parte aprobado (se mantienen; "
            "F-046): %s.",
            fecha_iso, ride,
            ", ".join(f"registro {rid} {antes:.2f} -> {despues:.2f}"
                      for rid, antes, despues in diferencias),
        )

    # ----- avisos y trazabilidad de la jornada del dia (F-015) ----- #
    def _avisar_candef_fuera_del_mapa(
        self, ride: int, detalle: DetalleJornada, candef_real
    ) -> None:
        """R10: un candef valido que el mapa no conoce cae a jornada PLANA.

        No es un error —el resultado es exactamente el de antes de F-015—,
        pero significa que hay un regimen sin mapear. Un aviso por recurso
        y pasada; uno por registro llenaria el log.
        """
        if detalle.origen != "plana" or ride in self._avisados_mapa:
            return
        self._avisados_mapa.add(ride)
        logger.warning(
            "[recurso-concil] recurso=%s con candef=%s fuera del mapa "
            "JORNADA_SEMANAL_POR_CANDEF: se aplica jornada plana "
            "(%.2f h/dia, %.2f h/semana). Si ese regimen tiene otra jornada "
            "semanal, anadelo al mapa.",
            ride, candef_real, detalle.candef_efectivo, detalle.semanal,
        )

    @staticmethod
    def _marca_jornada(detalle: DetalleJornada) -> str:
        """R28: traza de POR QUE la jornada de ese dia no fue el candef.

        Cadena vacia cuando la jornada del dia ES el candef efectivo, que
        es el caso normal (candef 8): un log que repite lo obvio en cada
        linea de cada parte no lo lee nadie.
        """
        if abs(detalle.horas - detalle.candef_efectivo) <= 1e-9:
            return ""
        return (
            f" jornada_dia={detalle.horas:.2f} "
            f"(semanal={detalle.semanal:.2f}, origen={detalle.origen}, "
            f"ultimo_laborable={'si' if detalle.ultimo_laborable else 'no'})"
        )

    # ----- jornada del dia (F-015) ----- #
    @staticmethod
    def _dni_grupo(regs: list[dict]) -> str | None:
        """El DNI del grupo: el primer `empleado_dni` no vacio.

        Mismo criterio que `_es_no_laborable` desde F-003, para que el
        calendario y la excepcion se resuelvan con el MISMO trabajador
        que decide si el dia es festivo.
        """
        for r in regs:
            dni = (r.get("empleado_dni") or "").strip()
            if dni:
                return dni
        return None

    def _es_laborable_para(
        self, dni: str | None, regs: list[dict], memo: dict[str, bool]
    ) -> Callable[[date], bool]:
        """`es_laborable(date) -> bool` del trabajador, para el resolutor.

        Envuelve el puerto con el MISMO `try/except` que `_es_no_laborable`
        (si el calendario falla, el dia se trata como laborable, que es el
        comportamiento de siempre) y recoge la senal de degradacion: si el
        dia que decide el ultimo laborable se resolvio a ciegas, el parte
        acaba marcado para revision igual que hoy (R23).

        Sin calendario cableado, todo dia es laborable (D11) y el ultimo
        laborable de la semana acaba siendo el viernes. `memo` evita
        preguntar dos veces por la misma fecha dentro del mismo grupo.
        """
        def _es_laborable(d: date) -> bool:
            iso = d.isoformat()
            if iso in memo:
                return memo[iso]
            if self._calendario is None:
                memo[iso] = True
                return True
            try:
                valor = not bool(self._calendario.es_no_laborable(iso, dni=dni))
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "[recurso-concil] calendario laboral fallo en %s: %r",
                    iso, exc,
                )
                valor = True
            else:
                self._recoger_degradacion(regs)
            memo[iso] = valor
            return valor

        return _es_laborable

    def _jornadas_index(self) -> dict[str, list[JornadaEmpleadoRow]]:
        """Toda `empleado_jornada` indexada por DNI, con cache TTL.

        Se lee entera una vez por pasada (DA8): son unidades de filas y un
        `SELECT` por trabajador y dia seria una consulta por celda. Si la
        lectura falla, se cachea el vacio para no reintentar en bucle y se
        avisa UNA vez (R17): la excepcion de jornada es un accesorio, no
        puede tumbar la conciliacion de un parte.
        """
        now = time.time()
        with self._lock:
            if (self._jornadas_cache is not None
                    and (now - self._jornadas_cache[0]) < self._jornada_ttl):
                return self._jornadas_cache[1]
        try:
            filas = self._jornadas.fetch_jornadas()  # type: ignore[union-attr]
        except Exception as exc:  # noqa: BLE001
            if not self._aviso_jornadas_fallo:
                self._aviso_jornadas_fallo = True
                logger.warning(
                    "[recurso-concil] no se pudo leer empleado_jornada (%r): "
                    "se sigue con la jornada derivada del candef.", exc,
                )
            filas = []
        indice: dict[str, list[JornadaEmpleadoRow]] = defaultdict(list)
        ignoradas = 0
        for fila in filas:
            clave = tm.normalize_dni(fila.dni_norm)
            if not clave:
                ignoradas += 1
                continue
            if not Excepcion(
                semanal=fila.jornada_semanal, patron=fila.patron,
                origen=fila.origen,
            ).valida():
                # Hasta F-016 las filas las carga el humano por SQL: una
                # mal formada se IGNORA en vez de repartir horas raras.
                ignoradas += 1
                continue
            indice[clave].append(fila)
        if ignoradas:
            logger.warning(
                "[recurso-concil] %s fila(s) de empleado_jornada ignoradas "
                "por venir mal formadas (sin DNI, patron incompleto u horas "
                "fuera de rango).", ignoradas,
            )
        # Vigencia mas reciente primero: si dos filas solapan (F-016 lo
        # impedira; hasta entonces las carga el humano a mano), gana la de
        # `desde` mayor, que es la que alguien anadio despues.
        for lista in indice.values():
            lista.sort(key=lambda f: (f.desde or ""), reverse=True)
        plano = dict(indice)
        with self._lock:
            self._jornadas_cache = (now, plano)
        return plano

    def _excepcion_para(
        self, dni: str | None, fecha_iso: str | None
    ) -> Excepcion | None:
        """Excepcion vigente de ese trabajador ese dia, o `None`.

        Vigencia `desde <= fecha < hasta` (`hasta` nulo = abierta). Sin
        puerto cableado, sin DNI o sin fecha no se consulta nada.
        """
        if self._jornadas is None or not fecha_iso:
            return None
        clave = tm.normalize_dni(dni)
        if not clave:
            return None
        for fila in self._jornadas_index().get(clave, ()):
            if fila.desde and fecha_iso < fila.desde:
                continue
            if fila.hasta and fecha_iso >= fila.hasta:
                continue
            return Excepcion(
                semanal=fila.jornada_semanal, patron=fila.patron,
                origen=fila.origen,
            )
        return None

    def _detalle_jornada(
        self,
        fecha_int: int | None,
        regs: list[dict],
        candef_real: float | None,
        memo: dict[str, bool] | None = None,
    ) -> DetalleJornada:
        """Jornada teorica del (recurso, dia) con su explicacion.

        Es el punto donde F-015 sustituye al `candef` plano: mismo candef
        efectivo de F-003, pero repartido en la semana segun el calendario
        del trabajador y su posible excepcion.
        """
        iso = self._fecha_int_to_iso(fecha_int)
        dni = self._dni_grupo(regs)
        if iso is None:
            # Sin fecha utilizable no hay semana que mirar: la jornada del
            # dia es el candef efectivo, que es lo que hacia sv3 antes de
            # F-015. La jornada SEMANAL se informa igual (sale del mapa, no
            # de la fecha) para que el log y el KPI no mientan.
            candef_efectivo = jornada_efectiva(
                candef_real, minimo=self._candef_min, por_defecto=self._jornada,
            )
            semanal, origen = jornada_semanal_de(
                candef_efectivo, mapa=self._mapa_semanal
            )
            return DetalleJornada(
                horas=candef_efectivo, candef_efectivo=candef_efectivo,
                semanal=semanal, origen=origen, ultimo_laborable=False,
            )
        return detalle_jornada_dia(
            date.fromisoformat(iso),
            candef=candef_real,
            minimo=self._candef_min,
            por_defecto=self._jornada,
            mapa=self._mapa_semanal,
            es_laborable=self._es_laborable_para(
                dni, regs, {} if memo is None else memo
            ),
            excepcion=self._excepcion_para(dni, iso),
        )

    # ----- calendario laboral (fin de semana / festivos) ----- #
    def _es_no_laborable(
        self, fecha_int: int | None, regs: list[dict]
    ) -> bool:
        """True si el dia es fin de semana o festivo segun el calendario.
        Sin calendario cableado o sin fecha valida, devuelve False.

        Ademas recoge la senal de degradacion del adaptador (F-003, R26):
        si la resolucion no salio de Sesame, los partes de este grupo
        quedan apuntados para marcarlos al final de la pasada. La senal
        se descubre por duck-typing: no forma parte del puerto y
        `JsonCalendarioLaboral` no la tiene.
        """
        if self._calendario is None:
            return False
        iso = self._fecha_int_to_iso(fecha_int)
        if iso is None:
            return False
        dni = next(
            (r.get("empleado_dni") for r in regs if r.get("empleado_dni")),
            None,
        )
        try:
            no_laborable = bool(self._calendario.es_no_laborable(iso, dni=dni))
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "[recurso-concil] calendario laboral fallo en %s: %r",
                iso, exc,
            )
            return False
        self._recoger_degradacion(regs)
        return no_laborable

    def _recoger_degradacion(self, regs: list[dict]) -> None:
        consumir = getattr(self._calendario, "consumir_degradacion", None)
        if consumir is None:
            return
        try:
            degradado = bool(consumir())
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "[recurso-concil] no se pudo leer la senal de degradacion "
                "del calendario: %r", exc,
            )
            return
        if not degradado:
            return
        docs = getattr(self, "_docs_degradados", None)
        if docs is None:
            return
        for r in regs:
            doc = r.get("document_id")
            if doc:
                docs.add(str(doc))

    @staticmethod
    def _fecha_int_to_iso(fecha_int: int | None) -> str | None:
        try:
            fi = int(fecha_int)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return None
        if fi <= 0:
            return None
        y, m, d = fi // 10000, (fi // 100) % 100, fi % 100
        if not (1 <= m <= 12 and 1 <= d <= 31):
            return None
        return f"{y:04d}-{m:02d}-{d:02d}"

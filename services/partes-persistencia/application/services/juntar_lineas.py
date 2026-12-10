# application/services/juntar_lineas.py
"""F-080: junta en una sola las lineas de un parte del mismo recurso,
tipo (normal/extra), codigo de hora y MISMA partida (el documento ya fija
fecha y obra). Dos partidas distintas son dos lineas.

Queda la primera (menor `line_index`, en su sitio) con `horas` y
`horas_extra_leidas` sumadas. Nunca se juntan incidencias, lineas sin
recurso o codigo de hora casados, sin partida conocida (`partida_de` sin
la linea) ni con `horas` None; si la suma da 0, el grupo se deja como venia.

F-089: la misma regla sobre lo YA GUARDADO (`planificar_juntas`), que corre
en la pasada de recalculo de sv3 y solo sobre los partes de la peticion
(`PeticionJuntar`: nunca «todos», R28). Solo junta lineas PENDIENTES
(`pendiente`, DA1) y saca la clave de partida de `clave_partida`, la misma
que usa la ingesta (R2). Nucleo puro: sin base ni red.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from application.services.obras_agrupadas import MARCAS_ENTRADA
from application.services.partida_conciliador import norm_cod
from domain.models.parte_records import RegistroNormalizado


def _clave(r: RegistroNormalizado, partida_de: dict) -> tuple | None:
    partida = partida_de.get(r.line_index)
    if (r.es_incidencia or r.horas is None or partida is None
            or r.empleado.reside is None or r.hora.ide is None):
        return None
    return (r.empleado.reside, r.tipo_hora, r.hora.ide, partida)


def juntar(registros: list[RegistroNormalizado],
           partida_de: dict) -> list[RegistroNormalizado]:
    """`partida_de`: `line_index` -> clave comparable de su partida."""
    grupos: dict[tuple, list[RegistroNormalizado]] = defaultdict(list)
    for r in registros:
        k = _clave(r, partida_de)
        if k is not None:
            grupos[k].append(r)
    # Primero se calcula todo; solo despues se muta. Asi un fallo a medias
    # no deja una linea sumada sin quitar sus absorbidas.
    cambios: list[tuple[RegistroNormalizado, float, float | None]] = []
    fuera: set[int] = set()
    for regs in grupos.values():
        if len(regs) < 2:
            continue
        total = round(sum(r.horas for r in regs), 2)
        if total == 0:
            continue
        extra = round(sum(r.horas_extra_leidas or 0 for r in regs), 2)
        cambios.append((regs[0], total, extra or None))
        fuera.update(id(r) for r in regs[1:])
    for r, total, extra in cambios:
        r.horas = total
        r.horas_extra_leidas = extra
    return [r for r in registros if id(r) not in fuera]


# --------------------------------------------------------------------- #
# F-089: la regla sobre lo ya guardado.
# --------------------------------------------------------------------- #

#: Tipos que se juntan (R4): el resto (incidencias, vacio) nunca.
TIPOS_JUNTABLES: tuple[str, ...] = ("normal", "extra")

#: Marca del codigo de hora elegido a mano (F-085 R17), que se conserva.
HORA_MANUAL = "manual"


def clave_partida(partida_ide: Any, partida_leida: str | None) -> tuple:
    """R2: la clave comparable de la partida de una linea.

    Casada: `("ide", partida_ide)`. Sin casar: `("sin", <partida leida
    normalizada>)`, asi '01.01' y '1-1' son la misma. La usan la ingesta
    (F-080) y lo guardado (F-089).
    """
    if partida_ide:
        return ("ide", partida_ide)
    return ("sin", norm_cod(partida_leida))


def pendiente(fila: Mapping[str, Any]) -> bool:
    """R3 (DA1): linea de un parte activo y no aprobado, con `sigrid_estado`
    vacio, fuera de la papelera, que no es `extra_auto` ni esta congelada
    por su pareja (F-037)."""
    return (bool(fila.get("doc_activo", True))
            and not fila.get("doc_approved")
            and not (fila.get("sigrid_estado") or "").strip()
            and fila.get("deleted_at_utc") is None
            and not fila.get("extra_auto")
            and not fila.get("congelada_por_pareja"))


def trabajado(fila: Mapping[str, Any]) -> float | None:
    """Lo trabajado de una linea: `horas_orig` si lo tiene; si no, `horas`."""
    orig = fila.get("horas_orig")
    return orig if orig is not None else fila.get("horas")


def recurso_de(fila: Mapping[str, Any]) -> Any:
    """`recurso_ide` y, si es NULL, `empleado_reside`."""
    rec = fila.get("recurso_ide")
    return rec if rec is not None else fila.get("empleado_reside")


def clave_guardada(fila: Mapping[str, Any]) -> tuple | None:
    """R1, R4: la clave de junta de una fila guardada, o None si no se
    junta nunca (no pendiente, incidencia, otro tipo, sin recurso, sin
    codigo de hora, sin obra o sin horas)."""
    if not pendiente(fila) or fila.get("es_incidencia"):
        return None
    tipo = (fila.get("tipo_hora") or "").strip().lower()
    recurso = recurso_de(fila)
    if (tipo not in TIPOS_JUNTABLES or recurso is None
            or fila.get("hora_ide") is None or fila.get("obra_ide") is None
            or fila.get("horas") is None):
        return None
    return (fila.get("document_id"), recurso, fila.get("fecha_int"),
            fila.get("obra_ide"), tipo, fila.get("hora_ide"),
            clave_partida(fila.get("partida_ide"),
                          fila.get("partida_leida")))


@dataclass(frozen=True)
class PeticionJuntar:
    """Que partes junta una pasada y quien la pidio. Siempre un conjunto
    de partes: no hay «todos» (R28)."""

    documentos: frozenset[str]
    actor: str | None = None


@dataclass(frozen=True)
class Junta:
    """Un grupo de dos o mas lineas que pasan a ser una (design §3).

    `clave` es la de `clave_guardada`: la escritura la compara al
    replanificar con las filas bloqueadas (R10)."""

    documento: str
    superviviente: int
    absorbidas: tuple[int, ...]
    horas: float
    horas_extra_leidas: float | None
    partida_match_method: str | None
    hora_match_method: str | None
    recurso: Any
    fecha_int: int | None
    tipo: str
    clave: tuple = ()


def _partida_fija(metodo: str | None) -> bool:
    return metodo == "manual" or metodo in MARCAS_ENTRADA


def _marca(miembros: list[Mapping[str, Any]], campo: str, fija) -> Any:
    """R6: la de la superviviente si es fija; si no, la del primer miembro
    fijo en orden; si ninguno lo es, la de la superviviente."""
    for m in miembros:
        if fija(m.get(campo)):
            return m.get(campo)
    return miembros[0].get(campo)


def _junta(clave: tuple, miembros: list[Mapping[str, Any]]) -> Junta | None:
    """R5, R6: la junta de un grupo ya ordenado, o None si suma 0."""
    total = round(sum(trabajado(m) for m in miembros), 2)
    if total == 0:
        return None
    extra = round(sum(m.get("horas_extra_leidas") or 0 for m in miembros), 2)
    documento, recurso, fecha_int, _obra, tipo, _hora, _partida = clave
    return Junta(
        documento=documento,
        superviviente=miembros[0]["registro_id"],
        absorbidas=tuple(m["registro_id"] for m in miembros[1:]),
        horas=total,
        horas_extra_leidas=extra or None,
        partida_match_method=_marca(miembros, "partida_match_method",
                                    _partida_fija),
        hora_match_method=_marca(miembros, "hora_match_method",
                                 lambda v: v == HORA_MANUAL),
        recurso=recurso, fecha_int=fecha_int, tipo=tipo, clave=clave,
    )


def planificar_juntas(filas: Iterable[Mapping[str, Any]],
                      peticion: PeticionJuntar,
                      aplicando: frozenset = frozenset()) -> list[Junta]:
    """R1-R7: las juntas de los partes de `peticion` sobre `filas` (la
    vista revertida de la pasada). Un grupo cuyo (recurso, fecha) tiene un
    reparto F-046 en `aplicando` no se junta (R7). Orden: fecha, documento
    y superviviente. No muta nada."""
    grupos: dict[tuple, list[Mapping[str, Any]]] = defaultdict(list)
    for f in filas:
        if f.get("document_id") not in peticion.documentos:
            continue
        k = clave_guardada(f)
        if k is not None:
            grupos[k].append(f)
    juntas: list[Junta] = []
    for k, miembros in grupos.items():
        if len(miembros) < 2 or (k[1], k[2]) in aplicando:
            continue
        orden = sorted(miembros,
                       key=lambda m: (m.get("line_index"), m["registro_id"]))
        j = _junta(k, orden)
        if j is not None:
            juntas.append(j)
    return sorted(juntas, key=lambda j: (j.fecha_int is None, j.fecha_int or 0,
                                         j.documento, j.superviviente))


def vista_juntada(filas: Iterable[Mapping[str, Any]],
                  juntas: Iterable[Junta]) -> list[dict]:
    """Las filas como quedarian tras `juntas`: copia sin las absorbidas y
    con la superviviente en `horas` = total, `horas_orig` = None y las
    marcas y `horas_extra_leidas` de la junta. No muta la entrada."""
    fuera: set = set()
    por_sup: dict = {}
    for j in juntas:
        fuera.update(j.absorbidas)
        por_sup[j.superviviente] = j
    out: list[dict] = []
    for f in filas:
        rid = f.get("registro_id")
        if rid in fuera:
            continue
        copia = dict(f)
        j = por_sup.get(rid)
        if j is not None:
            copia.update(horas=j.horas, horas_orig=None,
                         horas_extra_leidas=j.horas_extra_leidas,
                         partida_match_method=j.partida_match_method,
                         hora_match_method=j.hora_match_method)
        out.append(copia)
    return out

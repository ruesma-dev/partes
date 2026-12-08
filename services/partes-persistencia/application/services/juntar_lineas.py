# application/services/juntar_lineas.py
"""F-080: junta en una sola las lineas de un parte del mismo recurso,
tipo (normal/extra), codigo de hora y MISMA partida (el documento ya fija
fecha y obra). Dos partidas distintas son dos lineas.

Queda la primera (menor `line_index`, en su sitio) con `horas` y
`horas_extra_leidas` sumadas. Nunca se juntan incidencias, lineas sin
recurso o codigo de hora casados, sin partida conocida (`partida_de` sin
la linea) ni con `horas` None; si la suma da 0, el grupo se deja como venia.
"""
from __future__ import annotations

from collections import defaultdict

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

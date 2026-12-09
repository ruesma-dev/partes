# infrastructure/database/entrada_junta.py
"""F-089 (R15): la entrada de junta que sv3 deja en `undo_log`.

Por cada parte en el que la pasada junta lineas, una fila `juntar_lineas`
con lo necesario para SEPARARLAS al deshacer (sv4, R20): el estado previo
de cada superviviente y las filas completas de sus absorbidas, que se
borran fisicamente (DA4) y sv4 reinserta con su `id`. Formato fijado por
`tests/fixtures/f089_entrada_junta.json` de la raiz:

    {"documento": "<parte>",
     "juntas": [{"superviviente": {"id", "trabajado", "horas_extra_leidas",
                                   "partida_match_method",
                                   "hora_match_method"},
                 "absorbidas": [<todas las columnas de la fila>]}]}

`description` no lleva nombres ni DNIs. Puro sobre filas ORM: no abre
sesion ni escribe; el repositorio la anade en su transaccion.
"""
from __future__ import annotations

import json
from typing import Any

from infrastructure.database.orm_models import ParteRegistroOrm, UndoLogOrm

#: `undo_log.action` de las entradas de junta (la filtra la lista de sv4).
ACCION_JUNTAR = "juntar_lineas"


def fila_completa(reg: ParteRegistroOrm) -> dict[str, Any]:
    """Todas las columnas de la fila, en el orden de la tabla."""
    return {c.name: getattr(reg, c.key)
            for c in ParteRegistroOrm.__table__.columns}


def estado_superviviente(reg: ParteRegistroOrm) -> dict[str, Any]:
    """El estado previo de la superviviente: lo trabajado (`horas_orig` si
    lo tiene; si no, `horas`), sus `horas` y `horas_orig` tal cual (ciclo
    1, C-1: sv4 sabe si estaba partida y la deja sin partir DESPUES del
    snapshot de la accion que deshace), sus `horas_extra_leidas` y sus
    marcas."""
    return {
        "id": reg.id,
        "trabajado": reg.horas_orig if reg.horas_orig is not None
        else reg.horas,
        "horas": reg.horas,
        "horas_orig": reg.horas_orig,
        "horas_extra_leidas": reg.horas_extra_leidas,
        "partida_match_method": reg.partida_match_method,
        "hora_match_method": reg.hora_match_method,
    }


def payload_entrada(documento: str,
                    juntas: list[tuple[dict, list[dict]]]) -> dict:
    """El payload de un parte: por junta, (superviviente, absorbidas)."""
    return {
        "documento": documento,
        "juntas": [{"superviviente": sup, "absorbidas": list(absorbidas)}
                   for sup, absorbidas in juntas],
    }


def descripcion(n: int) -> str:
    """Texto de la entrada: cuantas juntas hubo en el parte."""
    return f"Juntar líneas (automático) · {n}"


def nueva_entrada(documento: str, juntas: list[tuple[dict, list[dict]]], *,
                  actor: str | None, ahora: str) -> UndoLogOrm:
    """La fila `undo_log` de un parte con juntas (sin anadir a sesion)."""
    return UndoLogOrm(
        created_at_utc=ahora, action=ACCION_JUNTAR,
        description=descripcion(len(juntas)),
        payload=json.dumps(payload_entrada(documento, juntas)),
        undone=False, actor=actor,
    )

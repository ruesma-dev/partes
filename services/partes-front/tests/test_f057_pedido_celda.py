# tests/test_f057_pedido_celda.py
"""F-057 · el pedido de recálculo del editor de celda incluye todos los
partes con líneas en la celda (no solo los tocados).

Núcleo puro (`partes_restantes`, R15) y, con el montaje de F-049
(`tests/test_f049_guardar_celda.py`: SQLite en memoria con el ORM real,
cola y Sigrid falsos), guardar (R1-R12) y deshacer (R13, R14). Ni red ni
PostgreSQL. Nombres, DNIs y recursos SINTÉTICOS.
"""
from __future__ import annotations

from application.services.edicion_celda import partes_restantes


# ========================= R15 · núcleo puro ============================ #

def test_f057_r15_orden_de_aparicion_sin_repetir():
    assert partes_restantes(["d-b", "d-a", "d-b", "d-c", "d-a"], []) == (
        "d-b", "d-a", "d-c")


def test_f057_r15_sin_vacios():
    assert partes_restantes([None, "d-a", "", None, "d-b"], []) == (
        "d-a", "d-b")


def test_f057_r15_sin_los_ya_incluidos():
    assert partes_restantes(["d-y", "d-y2", "d-y", "d-y3"],
                            ("d-y", "d-y3")) == ("d-y2",)


def test_f057_r15_todo_incluido_es_vacio():
    assert partes_restantes(["d-y", "d-y"], ["d-y"]) == ()
    assert partes_restantes([], ["d-y"]) == ()


def test_f057_r15_acepta_iterables_de_un_solo_uso():
    documentos = (d for d in ["d-y", "d-y2", "d-y2"])
    incluidos = (d for d in ["d-y"])
    assert partes_restantes(documentos, incluidos) == ("d-y2",)

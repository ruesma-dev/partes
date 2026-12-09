# tests/test_f089_pasada.py
"""F-089 · R8-R15: la junta dentro de la pasada de recalculo de sv3.

Primero la entrada de junta (R15: `entrada_junta.py`, formato fijado por
`tests/fixtures/f089_entrada_junta.json` de la raiz, que tambien usa sv4
al deshacer). Despues la pasada real (`RecursoConciliador` sobre
`SqlAlchemyParteRepository` y SQLite en memoria; Sigrid en dobles).
Datos sinteticos.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from infrastructure.database import entrada_junta as ej
from infrastructure.database.orm_models import ParteRegistroOrm, UndoLogOrm

FIXTURE = (Path(__file__).resolve().parents[3] / "tests" / "fixtures"
           / "f089_entrada_junta.json")
COLUMNAS = [c.name for c in ParteRegistroOrm.__table__.columns]


def _fixture() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _absorbida_fixture() -> dict:
    return _fixture()["payload"]["juntas"][0]["absorbidas"][0]


def _reg(**campos) -> ParteRegistroOrm:
    base = dict(_absorbida_fixture())
    base.update(campos)
    return ParteRegistroOrm(**base)


# ======================= R15 · la entrada de junta ====================== #

def test_f089_r15_entrada_accion_de_la_fixture() -> None:
    assert ej.ACCION_JUNTAR == "juntar_lineas" == _fixture()["action"]


def test_f089_r15_entrada_fixture_con_todas_las_columnas() -> None:
    assert list(_absorbida_fixture()) == COLUMNAS


def test_f089_r15_entrada_fila_completa_todas_las_columnas() -> None:
    fila = _absorbida_fixture()
    assert ej.fila_completa(ParteRegistroOrm(**fila)) == fila


def test_f089_r15_entrada_superviviente_con_su_trabajado() -> None:
    sup = _fixture()["payload"]["juntas"][0]["superviviente"]
    reg = _reg(id=101, horas=3.0, horas_orig=4.0, horas_extra_leidas=None,
               partida_match_method="parte", hora_match_method="recurso")
    assert ej.estado_superviviente(reg) == sup
    sin_orig = _reg(id=101, horas=2.5, horas_orig=None)
    assert ej.estado_superviviente(sin_orig)["trabajado"] == 2.5


def test_f089_r15_entrada_payload_con_la_forma_de_la_fixture() -> None:
    sup = _reg(id=101, horas=3.0, horas_orig=4.0, horas_extra_leidas=None,
               partida_match_method="parte", hora_match_method="recurso")
    abs1 = ParteRegistroOrm(**_absorbida_fixture())
    payload = ej.payload_entrada("doc-1", [(ej.estado_superviviente(sup),
                                            [ej.fila_completa(abs1)])])
    assert payload == _fixture()["payload"]
    assert json.loads(json.dumps(payload)) == payload


def test_f089_r15_entrada_descripcion_sin_nombres() -> None:
    assert ej.descripcion(1) == _fixture()["description"]
    assert ej.descripcion(3) == "Juntar líneas (automático) · 3"


def test_f089_r15_entrada_nueva_fila_de_undo_log() -> None:
    sup = _reg(id=101, horas=3.0, horas_orig=4.0, horas_extra_leidas=None,
               partida_match_method="parte", hora_match_method="recurso")
    abs1 = ParteRegistroOrm(**_absorbida_fixture())
    juntas = [(ej.estado_superviviente(sup), [ej.fila_completa(abs1)])]
    fila = ej.nueva_entrada("doc-1", juntas, actor="revisora@ejemplo.es",
                            ahora="2026-12-09T10:00:00+00:00")
    assert isinstance(fila, UndoLogOrm)
    fx = _fixture()
    assert (fila.action, fila.description, fila.actor, fila.undone,
            fila.created_at_utc) == (
        fx["action"], fx["description"], fx["actor"], False,
        "2026-12-09T10:00:00+00:00")
    assert json.loads(fila.payload) == fx["payload"]
    assert "TRABAJADOR" not in fila.description


def test_f089_r15_entrada_descripcion_cuenta_las_juntas() -> None:
    sup = ej.estado_superviviente(_reg(id=101))
    abs1 = ej.fila_completa(_reg(id=102))
    abs2 = ej.fila_completa(_reg(id=103))
    fila = ej.nueva_entrada("doc-1", [(sup, [abs1]), (sup, [abs2])],
                            actor=None, ahora="t")
    assert fila.description == ej.descripcion(2)
    assert fila.actor is None


@pytest.mark.parametrize("columna", ["empleado_nombre", "empleado_dni",
                                     "trabajador_nombre_leido"])
def test_f089_r15_entrada_absorbida_lleva_la_fila_entera(columna) -> None:
    """La absorbida se reinserta tal cual desde la entrada (DA4): ninguna
    columna se queda fuera, tampoco las de la persona."""
    assert columna in ej.fila_completa(_reg())

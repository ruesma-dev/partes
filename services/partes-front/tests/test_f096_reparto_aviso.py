# tests/test_f096_reparto_aviso.py
"""F-096 · reglas puras de sv4 para anular y aplicar (`reparto_aviso`).

  - `repartos_afectados` (R4, R5): de los repartos de unos grupos, los
    anulables (`pendiente`/`rechazado`) y los en curso (`aplicando`) que
    tienen en `ids_grupo` alguna de las lineas que salen; los demas
    estados y las lineas fuera de `ids_grupo` no cuentan.
  - `diferencia_foto` (R16): la primera linea de la foto que ya no esta
    como cuando sv3 propuso (horas con tolerancia 1e-6, tipo de hora y
    estado en Sigrid normalizados como `_estado_norm`), o None.
  - R19: sv4 no calcula la firma de sv3 ni importa nada de sv3.

Sin base ni red. Datos sinteticos: sin nombres ni DNIs.
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest
from application.services.congelacion import CongeladoError
from application.services.reparto_aviso import (
    ESTADO_APLICANDO,
    ESTADO_PENDIENTE,
    ESTADO_RECHAZADO,
    ESTADOS_ANULABLES,
    MOTIVO_BORRAR_APLICANDO,
    RepartoEnCursoError,
    diferencia_foto,
    repartos_afectados,
)

RAIZ = Path(__file__).resolve().parents[1]


def _fila(rid, estado, ids):
    return {"id": rid, "estado": estado, "ids_grupo": list(ids)}


# ------------------------------ constantes ------------------------------ #

def test_f096_r1_anulables_son_pendiente_y_rechazado():
    assert ESTADOS_ANULABLES == (ESTADO_PENDIENTE, ESTADO_RECHAZADO)


def test_f096_r6_reparto_en_curso_es_un_409():
    exc = RepartoEnCursoError()
    assert isinstance(exc, CongeladoError)
    assert exc.motivo == MOTIVO_BORRAR_APLICANDO
    assert "reajuste" in MOTIVO_BORRAR_APLICANDO
    assert "Aplicar" in MOTIVO_BORRAR_APLICANDO


# --------------------------- repartos_afectados --------------------------- #

def test_f096_r1_linea_del_grupo_anula_el_pendiente_y_el_rechazado():
    filas = [_fila(1, "pendiente", [10, 11]), _fila(2, "rechazado", [20])]
    assert repartos_afectados(filas, {11, 20}) == ([1, 2], [])


def test_f096_r4_linea_fuera_de_ids_grupo_no_anula():
    filas = [_fila(1, "pendiente", [10, 11])]
    assert repartos_afectados(filas, {12}) == ([], [])
    assert repartos_afectados(filas, set()) == ([], [])


@pytest.mark.parametrize("estado", ["aplicado", "materializado",
                                    "mantenido", "obsoleto", "raro", None])
def test_f096_r5_estados_fuera_no_cuentan(estado):
    assert repartos_afectados([_fila(1, estado, [10])], {10}) == ([], [])


def test_f096_r6_aplicando_va_aparte():
    filas = [_fila(1, ESTADO_APLICANDO, [10]), _fila(2, "pendiente", [10]),
             _fila(3, ESTADO_APLICANDO, [99])]
    assert repartos_afectados(filas, [10]) == ([2], [1])


def test_f096_r4_ids_como_texto_o_entero_valen_igual():
    filas = [_fila(1, "pendiente", ["10"]), _fila(2, "pendiente", [11])]
    assert repartos_afectados(filas, ["11", 10]) == ([1, 2], [])


def test_f096_r1_orden_por_id_y_sin_repetir():
    filas = [_fila(7, "pendiente", [1]), _fila(3, "rechazado", [1, 2])]
    assert repartos_afectados(filas, [1, 2, 1]) == ([3, 7], [])


def test_f096_r4_ids_grupo_vacio_o_ausente():
    assert repartos_afectados([{"id": 1, "estado": "pendiente"}],
                              {1}) == ([], [])


# ----------------------------- diferencia_foto ----------------------------- #

FOTO = {"10": {"horas": 8.0, "tipo_hora": "normal",
               "sigrid_estado": "registrado"},
        "11": {"horas": 1.5, "tipo_hora": "extra", "sigrid_estado": None}}


def _act(**cambios):
    base = {10: {"horas": 8.0, "tipo_hora": "normal",
                 "sigrid_estado": "registrado"},
            11: {"horas": 1.5, "tipo_hora": "extra", "sigrid_estado": None}}
    for rid, c in cambios.items():
        base[int(rid[1:])].update(c)
    return base


def test_f096_r16_todo_igual_es_none():
    assert diferencia_foto(FOTO, _act()) is None


def test_f096_r16_dentro_de_la_tolerancia_es_igual():
    assert diferencia_foto(FOTO, _act(l10={"horas": 8.0 + 5e-7})) is None


def test_f096_r16_horas_distintas():
    motivo = diferencia_foto(FOTO, _act(l10={"horas": 8.0 + 2e-6}))
    assert motivo is not None
    assert motivo.startswith("la linea 10 cambio desde la propuesta")
    assert motivo.endswith("espera al recalculo")
    assert "horas" in motivo


def test_f096_r16_horas_vacias_cuentan_como_cero():
    foto = {"10": {"horas": 0.0, "tipo_hora": "normal",
                   "sigrid_estado": None}}
    assert diferencia_foto(foto, {10: {"horas": None, "tipo_hora": "normal",
                                       "sigrid_estado": None}}) is None


def test_f096_r16_tipo_de_hora_distinto():
    motivo = diferencia_foto(FOTO, _act(l11={"tipo_hora": "normal"}))
    assert motivo is not None and "linea 11" in motivo
    assert "tipo" in motivo


def test_f096_r16_tipo_y_estado_se_normalizan():
    actuales = _act(l10={"tipo_hora": " NORMAL ",
                         "sigrid_estado": "Registrado "},
                    l11={"sigrid_estado": ""})
    assert diferencia_foto(FOTO, actuales) is None


def test_f096_r16_estado_en_sigrid_distinto():
    motivo = diferencia_foto(FOTO, _act(l11={"sigrid_estado": "registrado"}))
    assert motivo is not None and "linea 11" in motivo
    assert "Sigrid" in motivo


def test_f096_r16_linea_que_falta():
    actuales = _act()
    del actuales[11]
    motivo = diferencia_foto(FOTO, actuales)
    assert motivo is not None and "linea 11" in motivo
    assert motivo.endswith("espera al recalculo")


def test_f096_r16_la_primera_por_id():
    actuales = _act(l10={"horas": 3.0}, l11={"horas": 3.0})
    assert "linea 10" in diferencia_foto(FOTO, actuales)
    foto = {"9": FOTO["10"], "100": FOTO["11"]}
    act = {9: dict(FOTO["10"], horas=1.0), 100: dict(FOTO["11"], horas=9.0)}
    assert "linea 9 " in diferencia_foto(foto, act)


def test_f096_r16_lineas_actuales_que_no_estan_en_la_foto_no_cuentan():
    actuales = _act()
    actuales[12] = {"horas": 4.0, "tipo_hora": "normal",
                    "sigrid_estado": None}
    assert diferencia_foto(FOTO, actuales) is None


def test_f096_r16_foto_vacia_es_none():
    assert diferencia_foto({}, _act()) is None


# ---------------------------------- R19 ---------------------------------- #

def _importados(ruta: Path) -> set[str]:
    arbol = ast.parse(ruta.read_text(encoding="utf-8"))
    mods: set[str] = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.ImportFrom) and nodo.module:
            mods.add(nodo.module)
        elif isinstance(nodo, ast.Import):
            mods.update(a.name for a in nodo.names)
    return mods


@pytest.mark.parametrize("relativa", [
    "application/services/reparto_aviso.py",
    "infrastructure/database/parte_repository.py",
])
def test_f096_r19_sv4_no_calcula_la_firma_ni_importa_sv3(relativa):
    ruta = RAIZ / relativa
    texto = ruta.read_text(encoding="utf-8")
    assert "firma_grupo" not in texto
    assert "hashlib" not in _importados(ruta)
    assert not any("reajuste_reparto" in m or "partes_persistencia" in m
                   or "recurso_conciliador" in m
                   for m in _importados(ruta))

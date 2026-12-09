# tests/test_f089_deshacer_js.py
"""F-089 · R25: el aviso de «Deshacer» dice cuántas líneas se separaron.

`avisoDeshacer(res)` de `app.js`, EJECUTADA en node (patrón de F-085 R13):
con `lineas_separadas > 0` el aviso añade «(se separan N líneas
juntadas)»; sin separar, el aviso de F-004 (R9) no cambia. Sin red ni
navegador.
"""
from __future__ import annotations

import json

import pytest
from tests.test_f085_conversion import APP_JS, _node
from tests.test_f086_app_js import _funcion

OMITIDOS = ("2 fila(s) no se han deshecho: hoy estan aprobadas o "
            "registradas en Sigrid.")


def _aviso(res):
    programa = "%s\nconsole.log(JSON.stringify(avisoDeshacer(%s)));\n" % (
        _funcion("avisoDeshacer"), json.dumps(res))
    return _node(programa)


@pytest.mark.parametrize("res, esperado", [
    ({"ok": True, "lineas_separadas": 3},
     "Deshecho (se separan 3 líneas juntadas)."),
    ({"ok": True, "lineas_separadas": 1},
     "Deshecho (se separan 1 líneas juntadas)."),
    ({"ok": True, "omitidos": 2, "lineas_separadas": 3},
     OMITIDOS + " (se separan 3 líneas juntadas)"),
    ({"ok": True, "omitidos": 2, "lineas_separadas": 0}, OMITIDOS),
    ({"ok": True, "omitidos": 2}, OMITIDOS),
    ({"ok": True, "lineas_separadas": 0}, ""),
    ({"ok": True}, ""),
    (None, ""),
])
def test_f089_r25_aviso_de_deshacer(res, esperado) -> None:
    assert _aviso(res) == esperado


def test_f089_r25_wire_undo_usa_el_aviso() -> None:
    cuerpo = _funcion("wireUndo", APP_JS.read_text(encoding="utf-8"))
    assert "avisoDeshacer(res)" in cuerpo
    assert "no se han deshecho" not in cuerpo   # un solo sitio del texto

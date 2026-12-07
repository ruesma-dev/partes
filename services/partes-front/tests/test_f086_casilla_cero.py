# tests/test_f086_casilla_cero.py
"""F-086 · parte C: la casilla de la matriz con una línea a 0 h (sv4).

- R15: la casilla sale con «0», `mx-pick`, `data-fecha`, `data-trabajador`
  y `data-regs` (vista de obra con SQLite en memoria).
- R16: `_cell_label` no cambia para las demás casillas (caracterización).
- R18: el calendario de la vista de trabajador no cambia para ese día
  (caracterización del HTML de la base 79ec438).

R17 (el clic y el doble clic en node) vive en `test_f086_app_js.py`.
Sin red ni PostgreSQL. Datos SINTÉTICOS (obra 0100, recurso 501).
"""
from __future__ import annotations

import re

import pytest
from config.settings import Settings
from fastapi.testclient import TestClient
from infrastructure.database import parte_repository
from infrastructure.database.parte_repository import (
    ParteReviewRepository,
    _cell_label,
)
from interface_adapters.web.app import build_app
from tests.dobles import FabricaSesionSqlite, sembrar_parte

OBRA = "/obras/obr-10?period=2026-03&modo=natural"
TRABAJADOR = "/trabajadores/rec-501?period=2026-03&modo=natural"


def sembrar_cero(fabrica) -> None:
    """03/03: una línea a 0 h · 04/03: 8 h · 05/03: incidencia V."""
    sembrar_parte(fabrica, [{"tipo": "normal", "horas": 0.0}],
                  document_id="doc-0", fecha="2026-03-03")
    sembrar_parte(fabrica, [{"tipo": "normal"}], document_id="doc-8",
                  fecha="2026-03-04")
    sembrar_parte(fabrica, [{"tipo": "V", "horas": None,
                             "es_incidencia": True}],
                  document_id="doc-v", fecha="2026-03-05")
    from infrastructure.database.orm_models import ParteRegistroOrm
    with fabrica.create_session() as s:
        reg = s.query(ParteRegistroOrm).filter_by(document_id="doc-v").one()
        reg.incidencia_codigo = "V"
        s.commit()


@pytest.fixture
def cliente(monkeypatch):
    for clave in ("PG_PASSWORD", "PG_ADMIN_PASSWORD"):
        monkeypatch.setenv(clave, "irrelevante-en-tests")
    monkeypatch.setenv("DEFAULT_REVIEWER", "ana")
    for clave in ("INCIDENCIAS_PATH", "COLA_PERSISTENCIA",
                  "SIGRID_API_BASE_URL", "SIGRID_API_FUNCTION_KEY"):
        monkeypatch.delenv(clave, raising=False)
    fabrica = FabricaSesionSqlite()
    sembrar_cero(fabrica)
    return TestClient(build_app(Settings(_env_file=None),
                                repository=ParteReviewRepository(fabrica)))


def celda(html: str, fecha_regs_h: float) -> str:
    """La `<td class="mx-cell…">` cuyo `data-regs` lleva esas horas."""
    for m in re.finditer(r'<td class="mx-cell[^>]*>[^<]*</td>', html):
        if f'"h": {fecha_regs_h}' in m.group(0):
            return m.group(0)
    raise AssertionError(f"sin casilla con {fecha_regs_h} h")


# ================================ R15 ================================== #

def test_f086_r15_casilla_cero(cliente) -> None:
    td = celda(cliente.get(OBRA).text, 0.0)
    assert td.endswith(">0</td>")
    assert re.match(r'<td class="mx-cell[^"]* mx-pick[ "]', td)
    assert 'data-fecha="2026-03-03"' in td
    assert 'data-trabajador="Pepe Perez"' in td
    assert "data-regs='[{\"h\": 0.0, " in td


def test_f086_r15_repositorio_da_cero() -> None:
    fabrica = FabricaSesionSqlite()
    sembrar_cero(fabrica)
    det = ParteReviewRepository(fabrica).get_obra(
        "obr-10", period_key="2026-03", mode="natural")
    (fila,) = det.rows
    etiquetas = {c.date_iso: c.label for c in fila.cells
                 if c.date_iso in ("2026-03-02", "2026-03-03", "2026-03-04",
                                   "2026-03-05")}
    assert etiquetas == {"2026-03-02": "", "2026-03-03": "0",
                         "2026-03-04": "8", "2026-03-05": "V"}


# ================================ R16 ================================== #

#: Lo que da `_cell_label` en la base de la rama (79ec438).
CARACTERIZACION = [
    ((0.0, 0.0, []), ""), ((8.0, 0.0, []), "8"), ((8.0, 2.0, []), "8+2"),
    ((8.0, -1.0, []), "8-1"), ((0.0, 2.0, []), "+2"), ((0.0, -2.0, []), "-2"),
    ((8.5, 0.0, []), "8.5"), ((0.0, 0.0, ["V"]), "V"),
    ((0.0, 0.0, ["V", "AT", "V"]), "AT/V"), ((8.0, 0.0, ["AT"]), "8 AT"),
    ((0.0, 0.0, [None, ""]), ""),
]


@pytest.mark.parametrize("args, esperado", CARACTERIZACION)
def test_f086_r16_cell_label_sin_lineas_igual(args, esperado) -> None:
    assert _cell_label(*args) == esperado


@pytest.mark.parametrize("args, esperado", [
    c for c in CARACTERIZACION if c[1]])
def test_f086_r16_cell_label_con_lineas_igual(args, esperado) -> None:
    """Con horas o incidencia, `hay_lineas` no cambia nada."""
    assert _cell_label(*args, hay_lineas=True) == esperado


def test_f086_r16_cell_label_con_lineas_sin_horas_es_cero() -> None:
    assert _cell_label(0.0, 0.0, [], hay_lineas=True) == "0"
    assert _cell_label(0.0, 0.0, [None, ""], hay_lineas=True) == "0"


def test_f086_r16_casilla_sin_lineas_y_con_horas_igual(cliente) -> None:
    html = cliente.get(OBRA).text
    ocho = celda(html, 8.0)
    assert ocho.endswith(">8</td>") and " mx-pick" in ocho
    assert 'data-fecha="2026-03-04"' in ocho
    vacias = [td for td in re.findall(r'<td class="mx-cell[^>]*>\s*</td>',
                                      html) if "data-regs" not in td]
    assert vacias, "la matriz debería tener casillas sin líneas"
    for td in vacias:
        assert "mx-pick" not in td and "data-fecha" not in td


def test_f086_r16_la_matriz_pasa_hay_lineas() -> None:
    import inspect
    fuente = inspect.getsource(parte_repository.ParteReviewRepository)
    assert "hay_lineas=bool(n_ids or e_ids)" in fuente


# ================================ R18 ================================== #

#: El día 03/03 (una línea a 0 h) del calendario del trabajador en la
#: base 79ec438, con los espacios colapsados.
DIA_CERO_BASE = (
    '<div class="cal-day cal-pick" data-fecha="2026-03-03" > '
    '<span class="cal-num">3</span> <div class="cal-obras"> '
    '<div class="cal-obra"> <span class="cal-obra-cod" title="Obra Uno">'
    '0100</span> <div class="cal-hours"> </div> </div> </div> </div>')


def test_f086_r18_calendario_del_trabajador_no_cambia(cliente) -> None:
    html = cliente.get(TRABAJADOR).text
    m = re.search(r'<div class="cal-day[^"]*"\s+data-fecha="2026-03-03"'
                  r'.*?(?=<div class="cal-day)', html, re.DOTALL)
    assert m
    assert " ".join(m.group(0).split()) == DIA_CERO_BASE

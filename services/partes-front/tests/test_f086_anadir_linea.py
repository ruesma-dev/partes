# tests/test_f086_anadir_linea.py
"""F-086 · parte B: «Añadir línea de parte» con incidencia (sv4).

- R12: `#addline-incidencia` del diálogo tiene las mismas opciones, en el
  mismo orden, que `#incidencia` de «Nuevo parte», y las dos salen de un
  único fragmento de plantilla (D6).
- R14 (integración): con `incidencia_codigo` y horas 0, la línea que crea
  `/api/partes/nuevo` nace incidencia; el servidor no cambia
  (caracterización). El cuerpo que manda el diálogo lo prueba node en
  `test_f086_app_js.py`.

SQLite en memoria y `TestClient`. Datos SINTÉTICOS.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from config.settings import Settings
from fastapi.testclient import TestClient
from infrastructure.database.orm_models import ParteRegistroOrm
from infrastructure.database.parte_repository import ParteReviewRepository
from interface_adapters.web.app import build_app
from sqlalchemy import select
from tests.dobles import FabricaSesionSqlite, sembrar_parte

SV4 = Path(__file__).resolve().parents[1]
TEMPLATES = SV4 / "templates"
FRAGMENTO = "_opciones_incidencia.html"


@pytest.fixture
def portal(monkeypatch):
    for clave in ("PG_PASSWORD", "PG_ADMIN_PASSWORD"):
        monkeypatch.setenv(clave, "irrelevante-en-tests")
    monkeypatch.setenv("DEFAULT_REVIEWER", "ana")
    for clave in ("INCIDENCIAS_PATH", "COLA_PERSISTENCIA",
                  "SIGRID_API_BASE_URL", "SIGRID_API_FUNCTION_KEY"):
        monkeypatch.delenv(clave, raising=False)
    fabrica = FabricaSesionSqlite()
    sembrar_parte(fabrica, [{"tipo": "normal"}], document_id="doc-a")
    cliente = TestClient(build_app(Settings(_env_file=None),
                                   repository=ParteReviewRepository(fabrica)))
    return cliente, fabrica


def _opciones(html: str, select_id: str) -> list[tuple[str, str]]:
    m = re.search(r'<select id="%s"[^>]*>(.*?)</select>' % select_id, html,
                  re.DOTALL)
    assert m, select_id
    return re.findall(r'<option value="([^"]*)">([^<]*)</option>',
                      m.group(1))


# ================================ R12 ================================== #

#: La lista de «Nuevo parte» en la base 79ec438, tal cual (D6 no la cambia).
OPCIONES_HOY = [
    ("", "— Sin incidencia —"), ("V", "V · Vacaciones"),
    ("B", "B · Baja enfermedad común"),
    ("AT", "AT · Accidente / Enf. profesional"),
    ("FJ", "FJ · Falta justificada / Permiso"),
    ("F", "F · Falta injustificada"), ("H", "H · Huelga"),
    ("M", "M · Maternidad / Paternidad"),
]


def test_f086_r12_nuevo_parte_igual_que_hoy(portal) -> None:
    cliente, _f = portal
    assert _opciones(cliente.get("/nuevo").text, "incidencia") == \
        OPCIONES_HOY


@pytest.mark.parametrize("ruta", ["/nuevo", "/obras/obr-10",
                                  "/partes/doc-a"])
def test_f086_r12_dialogo_con_las_mismas_opciones(portal, ruta) -> None:
    cliente, _f = portal
    html = cliente.get(ruta).text
    modal = html[html.index('id="addline-modal"'):]
    assert _opciones(modal, "addline-incidencia") == OPCIONES_HOY
    # Tras Ordinarias y Extra.
    assert modal.index('id="addline-extra"') < modal.index(
        'id="addline-incidencia"')


def test_f086_r12_un_unico_fragmento() -> None:
    fragmento = (TEMPLATES / FRAGMENTO).read_text(encoding="utf-8")
    assert fragmento.count("<option ") == 8
    for plantilla in ("nuevo_parte.html", "base.html"):
        texto = (TEMPLATES / plantilla).read_text(encoding="utf-8")
        incluir = '{% include "' + FRAGMENTO + '" %}'
        assert texto.count(incluir) == 1, plantilla
        assert '<option value="V">' not in texto, plantilla


# ============================ R14 · servidor =========================== #

def _alta(cliente, **cambios):
    cuerpo = {"obra_ide": 10, "obra_codigo": "0100", "obra_nombre": "Obra Uno",
              "empleado_ide": None, "empleado_codigo": None,
              "empleado_nombre": "Otra Persona", "empleado_dni": "00000002W",
              "empleado_reside": None, "categoria": None,
              "dias": ["2026-03-03"], "horas_ordinaria": "8",
              "horas_extra": "0", "partida_ide": None, "partida_cod": None,
              "partida_res": None, "partida_capitulo": None}
    cuerpo.update(cambios)
    return cliente.post("/api/partes/nuevo", json=cuerpo)


def _nuevas(fabrica):
    with fabrica.create_session() as s:
        return [(r.es_incidencia, r.tipo_hora, r.incidencia_codigo, r.horas)
                for r in s.execute(select(ParteRegistroOrm).where(
                    ParteRegistroOrm.fecha == "2026-03-03")).scalars()]


def test_f086_r14_con_incidencia_nace_incidencia(portal) -> None:
    cliente, fabrica = portal
    r = _alta(cliente, incidencia_codigo="V", horas_ordinaria=0,
              horas_extra=0)
    assert r.status_code == 200 and r.json()["ok"], r.text
    assert _nuevas(fabrica) == [(True, "V", "V", None)]


def test_f086_r14_sin_incidencia_como_hoy(portal) -> None:
    cliente, fabrica = portal
    r = _alta(cliente)
    assert r.status_code == 200 and r.json()["ok"], r.text
    assert _nuevas(fabrica) == [(False, "normal", None, 8.0)]


def test_f086_r14_incidencia_con_horas_400(portal) -> None:
    cliente, fabrica = portal
    r = _alta(cliente, incidencia_codigo="V")
    assert r.status_code == 400
    assert _nuevas(fabrica) == []

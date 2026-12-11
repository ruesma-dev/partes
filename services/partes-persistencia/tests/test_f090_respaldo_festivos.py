# tests/test_f090_respaldo_festivos.py
"""F-090 · El respaldo de sv3 lleva los festivos comunes de Sesame.

Un trabajador que Sesame no conoce no tiene fila en `festivos_trabajador`
y sigue con el respaldo: nacionales, Viernes Santo y el JSON. Aqui se
prueba el JSON VERSIONADO (no uno de prueba): es el dato que decide que
horas son extra.

A1-A4 son los `acceptance` de F-090 en `harness/features.json`, en su
orden. Repositorio de partes REAL sobre SQLite en memoria y repositorio de
festivos falso: sin red ni base de datos. Datos sinteticos.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from sqlalchemy import select

import contrastar_festivos_sesame as cfs
from application.services.festivos_guardados import FilaFestivos
from application.services.recurso_conciliador import RecursoConciliador
from infrastructure.calendario.json_calendario_laboral import (
    JsonCalendarioLaboral,
)
from infrastructure.calendario.tabla_calendario_laboral import (
    TablaCalendarioLaboral,
)
from infrastructure.database.orm_models import ParteRegistroOrm
from infrastructure.database.sqlalchemy_parte_repository import (
    SqlAlchemyParteRepository,
)
from tests.dobles import (
    FabricaSesionSqlite,
    LookupFake,
    reshor_par,
    sembrar_lineas,
)
from tests.test_f045_conciliar import IndiceFijo

JSON = Path(__file__).resolve().parents[1] / "config/calendario_laboral.json"
DNI = "12345678Z"                  # el de `sembrar_lineas`
RECURSO = 501
PUENTE = "2026-12-07"

#: Los dias de 2026 que marcan A LA VEZ los calendarios de Sesame de
#: Madrid, Sevilla y Tomares y que no son nacionales.
COMUNES = ["2026-01-02", "2026-01-05", "2026-04-02", "2026-11-02",
           "2026-12-07"]
#: Los nacionales de 2026 que caen de lunes a viernes.
NACIONALES_LV = ["2026-01-01", "2026-01-06", "2026-04-03", "2026-05-01",
                 "2026-10-12", "2026-12-08", "2026-12-25"]


@pytest.fixture
def respaldo() -> JsonCalendarioLaboral:
    return JsonCalendarioLaboral(path=JSON)


# ------------------------------ A1: el JSON -------------------------------- #

@pytest.mark.parametrize("dia", COMUNES)
def test_f090_a1_los_dias_comunes_no_son_laborables(respaldo, dia) -> None:
    assert respaldo.es_no_laborable(dia) is True


@pytest.mark.parametrize("dia", ["2026-12-24", "2026-12-31"])
def test_f090_a1_nochebuena_y_nochevieja_siguen_laborables(respaldo,
                                                           dia) -> None:
    assert respaldo.es_no_laborable(dia) is False


def test_f090_a1_el_json_solo_anade_los_dias_comunes() -> None:
    """Ni el ejemplo de Andalucia ni un sexto dia colado."""
    festivos = json.loads(JSON.read_text(encoding="utf-8"))["festivos"]
    assert [f["fecha"] for f in festivos] == COMUNES


# ------------------------ A2 y A3: el reparto ------------------------------ #

class RepoFestivos:
    """`festivos_trabajador` en memoria: `{(dni, ano): FilaFestivos}`."""

    def __init__(self, filas: dict) -> None:
        self.filas = filas

    def leer_todas(self) -> dict:
        return dict(self.filas)


def _reparto(dia: str, *, filas: dict) -> list[tuple]:
    """(tipo, horas) tras la pasada de 8 h ordinarias trabajadas `dia`."""
    fabrica = FabricaSesionSqlite()
    sembrar_lineas(fabrica, [{"horas": 8.0, "recurso_ide": RECURSO}],
                   fecha=dia)
    RecursoConciliador(
        repository=SqlAlchemyParteRepository(fabrica),
        lookup=LookupFake(reshor=reshor_par(RECURSO)),
        calendario=TablaCalendarioLaboral(
            repositorio=RepoFestivos(filas),
            respaldo=JsonCalendarioLaboral(path=JSON)),
        indice_provider=lambda: IndiceFijo()).conciliar_todos()
    with fabrica.create_session() as s:
        return [(r.tipo_hora, r.horas) for r in s.execute(
            select(ParteRegistroOrm).order_by(ParteRegistroOrm.id)).scalars()]


def _fila(*fechas: str) -> dict:
    return {(DNI, 2026): FilaFestivos(
        dni_norm=DNI, ano=2026, festivos={f: None for f in fechas},
        leido_en_utc="2026-12-11T10:00:00Z")}


def test_f090_a2_la_fila_de_sesame_manda_sobre_el_respaldo() -> None:
    """Su calendario no trae el 7-dic (Guadalajara): sigue laborable."""
    assert _reparto(PUENTE, filas=_fila(*NACIONALES_LV)) == [("normal", 8.0)]


def test_f090_a2_la_fila_de_sesame_marca_lo_que_el_respaldo_no() -> None:
    """El 24-dic de Madrid, que el respaldo deja laborable."""
    assert _reparto("2026-12-24", filas=_fila("2026-12-24")) == [
        ("normal", 0.0), ("extra", 8.0)]


def test_f090_a3_sin_fila_las_8_h_del_puente_pasan_a_extra() -> None:
    assert _reparto(PUENTE, filas={}) == [("normal", 0.0), ("extra", 8.0)]


# ------------------------ A4: la puerta del contraste ---------------------- #

def _calendario(fechas: list[str]) -> dict:
    return {"id": "cal", "nombre": "Calendario", "por_defecto": False,
            "festivos": [{"fecha": f, "nombre": None} for f in fechas]}


def test_f090_a4_un_dia_anadido_del_json_no_bloquea(respaldo) -> None:
    """Los comunes faltan todos: se informa, pero la puerta no salta."""
    fila = cfs.contrastar_calendario(
        _calendario(NACIONALES_LV + ["2026-05-15"]), 2026, respaldo)
    assert fila["faltan_del_respaldo"] is False
    assert fila["solo_respaldo"] == COMUNES          # la columna, igual
    assert fila["solo_sesame"] == ["2026-05-15"]


@pytest.mark.parametrize("falta", NACIONALES_LV)
def test_f090_a4_un_nacional_que_falta_sigue_bloqueando(respaldo,
                                                        falta) -> None:
    """Uno solo, con los comunes puestos y sin ellos."""
    quedan = [f for f in NACIONALES_LV if f != falta]
    completo = cfs.contrastar_calendario(
        _calendario(quedan + COMUNES), 2026, respaldo)
    assert completo["solo_respaldo"] == [falta]
    assert completo["faltan_del_respaldo"] is True
    assert cfs.contrastar_calendario(
        _calendario(quedan), 2026, respaldo)["faltan_del_respaldo"] is True


def test_f090_a4_un_nacional_repetido_en_el_json_sigue_bloqueando(
        tmp_path) -> None:
    """Escribir un nacional en «festivos» no lo saca de la puerta."""
    ruta = tmp_path / "calendario.json"
    ruta.write_text(json.dumps({"festivos": ["2026-12-25"]}),
                    encoding="utf-8")
    fila = cfs.contrastar_calendario(
        _calendario([f for f in NACIONALES_LV if f != "2026-12-25"]), 2026,
        JsonCalendarioLaboral(path=ruta))
    assert fila["faltan_del_respaldo"] is True


def test_f090_a4_el_informe_solo_marca_el_calendario_sin_nacional(
        respaldo) -> None:
    sin_comunes = cfs.contrastar_calendario(
        _calendario(NACIONALES_LV), 2026, respaldo)
    sin_nacional = cfs.contrastar_calendario(
        _calendario(NACIONALES_LV[:-1]), 2026, respaldo)
    md = cfs.render_markdown(2026, [sin_comunes, sin_nacional], None,
                             momento="2026-12-11 10:00")
    filas = [li for li in md.splitlines() if li.startswith("| Calendario (")]
    assert ["FALTAN DEL RESPALDO" in li for li in filas] == [False, True]
    assert "2026-12-07" in filas[0]

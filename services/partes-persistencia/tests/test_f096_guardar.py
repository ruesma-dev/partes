# tests/test_f096_guardar.py
"""F-096 · sv3 no crea un `pendiente` con lineas ya fuera del grupo (R23).

SI al guardar un pendiente nuevo alguna linea de su `ids_grupo` esta en
la papelera, no existe o su parte no esta activo, ENTONCES no nace:
WARNING con recurso, fecha e ids y el contador `repartos_descartados` del
resultado de `conciliar_todos`. Lo demas de `guardar_repartos` (CAS,
obsoletos, mantenidos) no cambia.

Repositorio real sobre SQLite (`FabricaSesionSqlite`, mismo ORM que
produccion) y el `RepositorioFake` con la misma guarda. Datos sinteticos:
sin nombres ni DNIs.
"""
from __future__ import annotations

import logging

import pytest
from application.services.recurso_conciliador import RecursoConciliador
from infrastructure.database.orm_models import (
    ParteDocumentOrm,
    ParteRegistroOrm,
    RepartoPendienteOrm,
)
from infrastructure.database.sqlalchemy_parte_repository import (
    SqlAlchemyParteRepository,
)
from sqlalchemy import select
from tests.dobles import (
    CalendarioFake,
    FabricaSesionSqlite,
    LookupFake,
    RepositorioFake,
    registro,
    reshor_par,
    sembrar_lineas,
)
from tests.test_f045_conciliar import IndiceFijo

FECHA = 20260320
RECURSO = 501


@pytest.fixture
def fabrica() -> FabricaSesionSqlite:
    return FabricaSesionSqlite()


def _repo(fabrica) -> SqlAlchemyParteRepository:
    return SqlAlchemyParteRepository(fabrica)  # type: ignore[arg-type]


def _grupo(fabrica) -> tuple[int, int, int]:
    base, extra = sembrar_lineas(fabrica, [
        {"horas": 8.0, "estado": "registrado", "recurso_ide": RECURSO},
        {"horas": 2.0, "tipo": "extra", "estado": "registrado",
         "recurso_ide": RECURSO}], document_id="doc-678", obra_ide=678)
    (libre,) = sembrar_lineas(fabrica, [{"horas": 9.0,
                                         "recurso_ide": RECURSO}],
                              document_id="doc-721", obra_ide=721)
    return base, extra, libre


def _prop(ids, firma="a" * 64) -> dict:
    return {"recurso_ide": RECURSO, "fecha_int": FECHA, "firma": firma,
            "cambios": {"ids_grupo": list(ids), "cambios": [], "foto": {}}}


def _filas(fabrica) -> list[tuple[str, str]]:
    with fabrica.create_session() as s:
        return [(f.estado, f.firma[:1]) for f in s.execute(
            select(RepartoPendienteOrm).order_by(RepartoPendienteOrm.id)
        ).scalars()]


def _papelera(fabrica, rid) -> None:
    with fabrica.create_session() as s:
        s.get(ParteRegistroOrm, rid).deleted_at_utc = "2026-12-17T08:54:00Z"
        s.commit()


def _inactivo(fabrica, did) -> None:
    with fabrica.create_session() as s:
        s.get(ParteDocumentOrm, did).is_active = False
        s.commit()


# ------------------------------ repositorio ------------------------------ #

def test_f096_r23_linea_en_la_papelera_no_nace_y_avisa(fabrica, caplog):
    base, extra, libre = _grupo(fabrica)
    _papelera(fabrica, libre)
    with caplog.at_level(logging.WARNING):
        res = _repo(fabrica).guardar_repartos(
            [_prop([base, extra, libre])], [])
    assert _filas(fabrica) == []
    assert res["propuestos"] == 0 and res["descartados"] == 1
    (aviso,) = [r for r in caplog.records if r.levelno == logging.WARNING]
    texto = aviso.getMessage()
    assert str(RECURSO) in texto and str(FECHA) in texto
    assert str(libre) in texto
    assert "12345678Z" not in caplog.text


def test_f096_r23_parte_inactivo_no_nace(fabrica):
    base, extra, libre = _grupo(fabrica)
    _inactivo(fabrica, "doc-721")
    res = _repo(fabrica).guardar_repartos([_prop([base, extra, libre])], [])
    assert _filas(fabrica) == []
    assert res["descartados"] == 1


def test_f096_r23_linea_que_ya_no_existe_no_nace(fabrica):
    base, extra, _libre = _grupo(fabrica)
    res = _repo(fabrica).guardar_repartos(
        [_prop([base, extra, 999_999])], [])
    assert _filas(fabrica) == [] and res["descartados"] == 1


def test_f096_r23_todas_activas_nace_como_siempre(fabrica):
    base, extra, libre = _grupo(fabrica)
    res = _repo(fabrica).guardar_repartos([_prop([base, extra, libre])], [])
    assert _filas(fabrica) == [("pendiente", "a")]
    # Sin descartes la respuesta es la de F-046 (sus tests la comparan
    # entera).
    assert res == {"propuestos": 1, "obsoletos": 0, "mantenidos": 0}


def test_f096_r23_descartar_no_impide_obsoletar_el_viejo(fabrica):
    """El vivo de otra firma pasa a obsoleto igual (R13 de F-046); lo que
    no nace es el nuevo."""
    base, extra, libre = _grupo(fabrica)
    repo = _repo(fabrica)
    repo.guardar_repartos([_prop([base, extra, libre], "a" * 64)], [])
    _papelera(fabrica, libre)
    res = repo.guardar_repartos([_prop([base, extra, libre], "b" * 64)], [])
    assert _filas(fabrica) == [("obsoleto", "a")]
    assert res["obsoletos"] == 1 and res["descartados"] == 1


def test_f096_r23_sin_cambios_no_se_comprueba_nada(fabrica):
    """Una propuesta sin cambios (residual) no crea nada: no cuenta."""
    res = _repo(fabrica).guardar_repartos(
        [{"recurso_ide": RECURSO, "fecha_int": FECHA, "firma": "a" * 64,
          "cambios": None}], [])
    assert "descartados" not in res


# ------------------------------- el doble ------------------------------- #

def test_f096_r23_repositorio_fake_tiene_la_misma_guarda():
    regs = [registro(1, dni=None, fecha_int=FECHA, horas=8.0),
            registro(2, dni=None, fecha_int=FECHA, horas=1.0,
                     deleted_at_utc="2026-12-17T08:54:00Z")]
    fake = RepositorioFake(regs)
    res = fake.guardar_repartos([_prop([1, 2]), _prop([1], "b" * 64),
                                 _prop([1, 3], "c" * 64)], [])
    assert res["descartados"] == 2 and res["propuestos"] == 1
    fake_inactivo = RepositorioFake([dict(registro(1, dni=None, fecha_int=FECHA,
                                                   horas=8.0),
                                          doc_activo=False)])
    assert fake_inactivo.guardar_repartos(
        [_prop([1])], [])["descartados"] == 1


# ------------------------------ conciliador ------------------------------ #

class _RepoGuardaDescarta(RepositorioFake):
    def guardar_repartos(self, propuestas, mantenidos) -> dict:
        super().guardar_repartos(propuestas, mantenidos)
        return {"propuestos": 0, "obsoletos": 0, "mantenidos": 0,
                "descartados": 3}


def test_f096_r23_conciliar_todos_cuenta_los_descartados(caplog):
    c = RecursoConciliador(
        repository=_RepoGuardaDescarta([]),
        lookup=LookupFake(reshor=reshor_par(RECURSO)),
        calendario=CalendarioFake(set()),
        indice_provider=lambda: IndiceFijo(), reajuste=True)
    with caplog.at_level(logging.INFO):
        res = c.conciliar_todos()
    assert res["repartos_descartados"] == 3
    assert any("descartados=3" in m for m in caplog.messages)


def test_f096_r23_conciliar_todos_sin_descartes_es_cero():
    c = RecursoConciliador(
        repository=RepositorioFake([]),
        lookup=LookupFake(reshor=reshor_par(RECURSO)),
        calendario=CalendarioFake(set()),
        indice_provider=lambda: IndiceFijo(), reajuste=True)
    assert c.conciliar_todos()["repartos_descartados"] == 0


def test_f096_r23_apagado_no_hay_contador():
    c = RecursoConciliador(
        repository=RepositorioFake([]),
        lookup=LookupFake(reshor=reshor_par(RECURSO)),
        calendario=CalendarioFake(set()),
        indice_provider=lambda: IndiceFijo(), reajuste=False)
    assert "repartos_descartados" not in c.conciliar_todos()

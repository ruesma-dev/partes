# tests/test_f091_vaciar.py
"""F-091 · la papelera filtrada y el vaciado de lo visible (repositorio).

Bloque «listado» (R1–R7): `list_papelera(filtro)` con claves, etiquetas,
totales y opciones de TODA la papelera.

Bloque «vaciado» (R20–R28, R30–R32): `vaciar_papelera(partes=, lineas=,
filtro=)` borra solo lo pedido que sigue en la papelera con su firma y
cumpliendo los filtros.

SQLite en memoria con el ORM real (`tests/dobles.py`). Ni red ni
PostgreSQL. Datos sintéticos. Los `SAWarning` son errores (F-010 R11).
"""
from __future__ import annotations

import logging
import warnings

import pytest
from dobles import FabricaSesionSqlite, sembrar_parte
from sqlalchemy import select
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import SAWarning

from application.services.papelera_filtros import FiltroPapelera
from infrastructure.database.orm_models import (
    ParteDocumentOrm,
    ParteRegistroOrm,
)
from infrastructure.database.parte_repository import ParteReviewRepository

SIN = FiltroPapelera()


@pytest.fixture(autouse=True)
def sin_sawarning():
    with warnings.catch_warnings():
        warnings.simplefilter("error", SAWarning)
        yield


def _marcar_doc(fabrica, document_id: str, **campos) -> None:
    with fabrica.create_session() as s:
        doc = s.get(ParteDocumentOrm, document_id)
        for k, v in campos.items():
            setattr(doc, k, v)
        s.commit()


def _marcar_reg(fabrica, registro_id: int, **campos) -> None:
    with fabrica.create_session() as s:
        reg = s.get(ParteRegistroOrm, registro_id)
        for k, v in campos.items():
            setattr(reg, k, v)
        s.commit()


def _doc(fabrica, document_id: str):
    with fabrica.create_session() as s:
        return s.get(ParteDocumentOrm, document_id)


def _reg(fabrica, registro_id: int):
    with fabrica.create_session() as s:
        return s.get(ParteRegistroOrm, registro_id)


def _papelera_dos_obras():
    """Dos obras con parte en la papelera de partes y líneas sueltas.

    - `p-a` (obra 10, 2026-12-01) en la papelera de partes, 2 líneas.
    - `p-b` (obra 20, 2026-12-10) en la papelera de partes, 1 línea.
    - `act-a` (obra 10, 2026-12-05) activo con una línea suelta (extra,
      de Ana) y una viva.
    - `act-b` (obra 20, 2026-12-12) activo con una línea suelta (normal,
      de Luis).
    """
    fabrica = FabricaSesionSqlite()
    sembrar_parte(fabrica, [{}, {}], document_id="p-a", fecha="2026-12-01",
                  doc_en_papelera=True)
    sembrar_parte(fabrica, [{}], document_id="p-b", fecha="2026-12-10",
                  obra_ide=20, obra_codigo="0200", doc_en_papelera=True)
    sueltas_a = sembrar_parte(
        fabrica, [{"borrada": True, "tipo": "extra"}, {}],
        document_id="act-a", fecha="2026-12-05", empleado_ide=1,
        empleado_nombre="Ana", recurso_ide=601)
    sueltas_b = sembrar_parte(
        fabrica, [{"borrada": True}], document_id="act-b",
        fecha="2026-12-12", obra_ide=20, obra_codigo="0200",
        empleado_ide=2, empleado_nombre="Luis", recurso_ide=602)
    _marcar_doc(fabrica, "p-a", deleted_at_utc="2026-12-20T10:00:00+00:00",
                deleted_by="ana@x")
    _marcar_doc(fabrica, "p-b", deleted_at_utc="2026-12-21T10:00:00+00:00",
                deleted_by=None)
    _marcar_reg(fabrica, sueltas_a[0],
                deleted_at_utc="2026-12-22T10:00:00+00:00",
                deleted_by="luis@x")
    _marcar_reg(fabrica, sueltas_b[0],
                deleted_at_utc="2026-12-19T10:00:00+00:00",
                deleted_by="ana@x")
    return fabrica, ParteReviewRepository(fabrica), {
        "suelta_a": sueltas_a[0], "viva_a": sueltas_a[1],
        "suelta_b": sueltas_b[0]}


# ============================== listado ================================ #

def test_f091_r8_sin_filtro_mismas_filas_y_orden() -> None:
    _f, repo, ids = _papelera_dos_obras()
    pap = repo.list_papelera()
    assert [d["document_id"] for d in pap["documentos"]] == ["p-b", "p-a"]
    assert [r["registro_id"] for r in pap["registros"]] == [
        ids["suelta_a"], ids["suelta_b"]]
    assert repo.list_papelera(SIN)["documentos"] == pap["documentos"]
    assert repo.list_papelera(SIN)["registros"] == pap["registros"]
    assert repo.count_papelera() == 4
    # Las claves de siempre siguen ahí, con los mismos valores.
    d = pap["documentos"][1]
    assert (d["fecha"], d["obra_codigo"], d["obra_nombre"],
            d["num_lineas"], d["deleted_at_utc"], d["deleted_by"]) == (
        "2026-12-01", "0100", "Obra Uno", 2, "2026-12-20T10:00:00+00:00",
        "ana@x")
    r = pap["registros"][0]
    assert (r["fecha"], r["trabajador"], r["obra_codigo"], r["tipo_hora"],
            r["horas"], r["deleted_at_utc"], r["deleted_by"]) == (
        "2026-12-05", "Ana", "0100", "extra", 8.0,
        "2026-12-22T10:00:00+00:00", "luis@x")


def test_f091_r2_claves_y_etiquetas_de_cada_fila() -> None:
    _f, repo, ids = _papelera_dos_obras()
    pap = repo.list_papelera()
    por_id = {d["document_id"]: d for d in pap["documentos"]}
    assert por_id["p-a"]["obra_key"] == "obr-10"
    assert por_id["p-a"]["obra_etiqueta"] == "0100 · Obra Uno"
    assert por_id["p-b"]["obra_key"] == "obr-20"
    lin = {r["registro_id"]: r for r in pap["registros"]}
    assert lin[ids["suelta_a"]]["obra_key"] == "obr-10"
    assert lin[ids["suelta_a"]]["obra_etiqueta"] == "0100 · Obra Uno"
    assert lin[ids["suelta_a"]]["worker_key"] == "rec-601"
    assert lin[ids["suelta_b"]]["worker_key"] == "rec-602"


def test_f091_r2_parte_sin_obra_y_etiqueta() -> None:
    fabrica = FabricaSesionSqlite()
    sembrar_parte(fabrica, [{}], document_id="p-sin", obra_ide=None,
                  obra_codigo=None, doc_en_papelera=True)
    _marcar_doc(fabrica, "p-sin", obra_nombre=None)
    with fabrica.create_session() as s:
        for r in s.execute(select(ParteRegistroOrm)).scalars():
            r.obra_nombre = None
        s.commit()
    repo = ParteReviewRepository(fabrica)
    (d,) = repo.list_papelera()["documentos"]
    assert (d["obra_key"], d["obra_etiqueta"]) == ("sin-obra", "Sin obra")
    pap = repo.list_papelera(FiltroPapelera(obra="sin-obra"))
    assert [x["document_id"] for x in pap["documentos"]] == ["p-sin"]


def test_f091_r1_filtro_obra_en_las_dos_tablas() -> None:
    _f, repo, ids = _papelera_dos_obras()
    pap = repo.list_papelera(FiltroPapelera(obra="obr-10"))
    assert [d["document_id"] for d in pap["documentos"]] == ["p-a"]
    assert [r["registro_id"] for r in pap["registros"]] == [ids["suelta_a"]]


def test_f091_r1_totales_y_opciones_son_de_toda_la_papelera() -> None:
    _f, repo, _ids = _papelera_dos_obras()
    pap = repo.list_papelera(FiltroPapelera(obra="obr-10"))
    assert (pap["total_documentos"], pap["total_registros"]) == (2, 2)
    op = pap["opciones"]
    assert [k for k, _e in op["obra"]] == ["obr-10", "obr-20"]
    assert op["trabajador"] == [("rec-601", "Ana"), ("rec-602", "Luis")]
    assert op["tipo"] == [("extra", "Extra"), ("normal", "Ordinaria")]
    assert op["borrado_por"] == [("sin-dato", "(sin dato)"),
                                 ("ana@x", "ana@x"), ("luis@x", "luis@x")]


def test_f091_r3_filtro_fecha() -> None:
    _f, repo, ids = _papelera_dos_obras()
    pap = repo.list_papelera(FiltroPapelera(desde="2026-12-05",
                                            hasta="2026-12-10"))
    assert [d["document_id"] for d in pap["documentos"]] == ["p-b"]
    assert [r["registro_id"] for r in pap["registros"]] == [ids["suelta_a"]]


def test_f091_r4_r5_trabajador_y_tipo_vacian_los_partes() -> None:
    _f, repo, ids = _papelera_dos_obras()
    pap = repo.list_papelera(FiltroPapelera(trabajador="rec-602"))
    assert pap["documentos"] == [] and pap["total_documentos"] == 2
    assert [r["registro_id"] for r in pap["registros"]] == [ids["suelta_b"]]
    pap = repo.list_papelera(FiltroPapelera(tipo="extra"))
    assert pap["documentos"] == []
    assert [r["registro_id"] for r in pap["registros"]] == [ids["suelta_a"]]


def test_f091_r6_filtro_borrado_por() -> None:
    _f, repo, ids = _papelera_dos_obras()
    pap = repo.list_papelera(FiltroPapelera(borrado_por="ana@x"))
    assert [d["document_id"] for d in pap["documentos"]] == ["p-a"]
    assert [r["registro_id"] for r in pap["registros"]] == [ids["suelta_b"]]
    pap = repo.list_papelera(FiltroPapelera(borrado_por="sin-dato"))
    assert [d["document_id"] for d in pap["documentos"]] == ["p-b"]
    assert pap["registros"] == []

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


def test_f091_r13_trabajador_prefiere_la_ficha_al_nombre_leido() -> None:
    fabrica, repo, ids = _papelera_dos_obras()
    _marcar_reg(fabrica, ids["suelta_a"], trabajador_nombre_leido="ANA LEIDA")
    _marcar_reg(fabrica, ids["suelta_b"], empleado_nombre=None,
                trabajador_nombre_leido="LUIS LEIDO")
    lin = {r["registro_id"]: r for r in repo.list_papelera()["registros"]}
    assert lin[ids["suelta_a"]]["trabajador"] == "Ana"
    assert lin[ids["suelta_b"]]["trabajador"] == "LUIS LEIDO"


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


# ============================== vaciado ================================ #

def _pedidos(repo, filtro: FiltroPapelera = SIN):
    """Lo que pinta la página con ese filtro: `(id, firma)` de cada fila."""
    pap = repo.list_papelera(filtro)
    return ([(d["document_id"], d["deleted_at_utc"])
             for d in pap["documentos"]],
            [(r["registro_id"], r["deleted_at_utc"])
             for r in pap["registros"]])


def _vaciar_lo_visible(repo, filtro: FiltroPapelera = SIN) -> dict:
    partes, lineas = _pedidos(repo, filtro)
    return repo.vaciar_papelera(partes=partes, lineas=lineas, filtro=filtro)


def _n_filas(fabrica, document_id: str) -> int:
    with fabrica.create_session() as s:
        return len(s.execute(select(ParteRegistroOrm.id).where(
            ParteRegistroOrm.document_id == document_id)).all())


def test_f091_r20_borra_solo_lo_pedido() -> None:
    fabrica, repo, ids = _papelera_dos_obras()
    res = _vaciar_lo_visible(repo, FiltroPapelera(obra="obr-10"))
    assert res == {"documentos": 1, "registros": 1, "omitidos": 0,
                   "desfasados": 0}
    assert _doc(fabrica, "p-a") is None and _n_filas(fabrica, "p-a") == 0
    assert _reg(fabrica, ids["suelta_a"]) is None
    # La otra obra, intacta; y la línea viva del parte activo, también.
    assert _doc(fabrica, "p-b") is not None
    assert _n_filas(fabrica, "p-b") == 1
    assert _reg(fabrica, ids["suelta_b"]) is not None
    assert _reg(fabrica, ids["viva_a"]) is not None
    assert _doc(fabrica, "act-a") is not None


def test_f091_r20_sin_filtro_vacia_todo_lo_visible() -> None:
    fabrica, repo, ids = _papelera_dos_obras()
    res = _vaciar_lo_visible(repo)
    assert res == {"documentos": 2, "registros": 2, "omitidos": 0,
                   "desfasados": 0}
    assert repo.count_papelera() == 0
    assert _reg(fabrica, ids["viva_a"]) is not None


def test_f091_r20_listas_vacias_no_borran_nada() -> None:
    _f, repo, _ids = _papelera_dos_obras()
    res = repo.vaciar_papelera(partes=[], lineas=[], filtro=SIN)
    assert res == {"documentos": 0, "registros": 0, "omitidos": 0,
                   "desfasados": 0}
    assert repo.count_papelera() == 4


def test_f091_r20_repetidos_cuentan_una_vez_gana_el_primero() -> None:
    fabrica, repo, ids = _papelera_dos_obras()
    firma_a = _doc(fabrica, "p-a").deleted_at_utc
    firma_l = _reg(fabrica, ids["suelta_a"]).deleted_at_utc
    res = repo.vaciar_papelera(
        partes=[("p-a", firma_a), ("p-a", "otra")],
        lineas=[(ids["suelta_a"], firma_l), (ids["suelta_a"], firma_l)],
        filtro=SIN)
    assert res == {"documentos": 1, "registros": 1, "omitidos": 0,
                   "desfasados": 0}
    res = repo.vaciar_papelera(partes=[("p-b", "otra"),
                                       ("p-b", _doc(fabrica, "p-b")
                                        .deleted_at_utc)],
                               lineas=[], filtro=SIN)
    assert res["desfasados"] == 1 and res["documentos"] == 0


def test_f091_r22_r23_firma_distinta_no_se_toca() -> None:
    fabrica, repo, ids = _papelera_dos_obras()
    res = repo.vaciar_papelera(
        partes=[("p-a", "2026-12-20T10:00:00")],
        lineas=[(ids["suelta_a"], "2026-12-22T10:00:00+00:00 ")],
        filtro=SIN)
    assert res == {"documentos": 0, "registros": 0, "omitidos": 0,
                   "desfasados": 2}
    assert _doc(fabrica, "p-a") is not None
    assert _reg(fabrica, ids["suelta_a"]) is not None


def test_f091_r22_r23_no_existe_cuenta_desfasado() -> None:
    _f, repo, _ids = _papelera_dos_obras()
    res = repo.vaciar_papelera(partes=[("no-existe", "x")],
                               lineas=[(999999, "x")], filtro=SIN)
    assert res == {"documentos": 0, "registros": 0, "omitidos": 0,
                   "desfasados": 2}


def test_f091_r30_restaurado_antes_no_se_borra() -> None:
    fabrica, repo, ids = _papelera_dos_obras()
    partes, lineas = _pedidos(repo)
    assert repo.restore_document(document_id="p-a") is True
    assert repo.restore_registro(registro_id=ids["suelta_b"]) is True
    res = repo.vaciar_papelera(partes=partes, lineas=lineas, filtro=SIN)
    assert res == {"documentos": 1, "registros": 1, "omitidos": 0,
                   "desfasados": 2}
    assert _doc(fabrica, "p-a").deleted_at_utc is None
    assert _n_filas(fabrica, "p-a") == 2
    assert _reg(fabrica, ids["suelta_b"]).deleted_at_utc is None


def test_f091_r23_linea_que_dejo_de_ser_suelta() -> None:
    """Su parte pasó a la papelera de partes tras cargar la página."""
    fabrica, repo, ids = _papelera_dos_obras()
    _partes, lineas = _pedidos(repo)
    _marcar_doc(fabrica, "act-a", is_active=False,
                deleted_at_utc="2026-12-23T09:00:00+00:00")
    res = repo.vaciar_papelera(partes=[], lineas=lineas, filtro=SIN)
    assert res == {"documentos": 0, "registros": 1, "omitidos": 0,
                   "desfasados": 1}
    assert _reg(fabrica, ids["suelta_a"]) is not None
    assert _doc(fabrica, "act-a") is not None


def test_f091_r23_parte_con_borrado_vacio_no_deja_suelta_la_linea() -> None:
    """Un `deleted_at_utc` "" en el parte lo lista en la papelera de partes
    (`is_not(None)`), así que su línea no es suelta: no se vacía."""
    fabrica, repo, ids = _papelera_dos_obras()
    _partes, lineas = _pedidos(repo)
    _marcar_doc(fabrica, "act-a", deleted_at_utc="")
    pedida = [(rid, f) for rid, f in lineas if rid == ids["suelta_a"]]
    res = repo.vaciar_papelera(partes=[], lineas=pedida, filtro=SIN)
    assert (res["registros"], res["desfasados"]) == (0, 1)
    assert _reg(fabrica, ids["suelta_a"]) is not None


def test_f091_r26_rebordado_con_otra_firma_no_se_borra() -> None:
    fabrica, repo, ids = _papelera_dos_obras()
    partes, lineas = _pedidos(repo)
    repo.restore_registro(registro_id=ids["suelta_b"])
    repo.borrar_linea(registro_id=ids["suelta_b"], by="ana@x")
    nueva = _reg(fabrica, ids["suelta_b"]).deleted_at_utc
    assert nueva and nueva != dict(lineas)[ids["suelta_b"]]
    res = repo.vaciar_papelera(partes=partes, lineas=lineas, filtro=SIN)
    assert (res["registros"], res["desfasados"]) == (1, 1)
    assert _reg(fabrica, ids["suelta_b"]) is not None


def test_f091_r26_lo_que_entra_despues_no_se_borra() -> None:
    fabrica, repo, ids = _papelera_dos_obras()
    partes, lineas = _pedidos(repo)
    repo.borrar_linea(registro_id=ids["viva_a"], by="ana@x")
    sembrar_parte(fabrica, [{}], document_id="p-nuevo",
                  doc_en_papelera=True)
    res = repo.vaciar_papelera(partes=partes, lineas=lineas, filtro=SIN)
    assert res["documentos"] == 2 and res["registros"] == 2
    assert _reg(fabrica, ids["viva_a"]).deleted_at_utc is not None
    assert _doc(fabrica, "p-nuevo") is not None
    assert repo.count_papelera() == 2


def test_f091_r24_con_trabajador_o_tipo_no_borra_partes() -> None:
    fabrica, repo, ids = _papelera_dos_obras()
    partes, _lineas = _pedidos(repo)
    for filtro in (FiltroPapelera(trabajador="rec-601"),
                   FiltroPapelera(tipo="normal")):
        res = repo.vaciar_papelera(partes=partes, lineas=[], filtro=filtro)
        assert res == {"documentos": 0, "registros": 0, "omitidos": 0,
                       "desfasados": 2}
    assert _doc(fabrica, "p-a") is not None
    assert _doc(fabrica, "p-b") is not None
    filtro = FiltroPapelera(trabajador="rec-601")
    res = _vaciar_lo_visible(repo, filtro)
    assert res == {"documentos": 0, "registros": 1, "omitidos": 0,
                   "desfasados": 0}
    assert _reg(fabrica, ids["suelta_a"]) is None
    assert _reg(fabrica, ids["suelta_b"]) is not None


def test_f091_r22_r23_lo_que_no_cumple_los_filtros_enviados() -> None:
    fabrica, repo, ids = _papelera_dos_obras()
    partes, lineas = _pedidos(repo)       # todo, sin filtro
    res = repo.vaciar_papelera(partes=partes, lineas=lineas,
                               filtro=FiltroPapelera(obra="obr-20"))
    assert res == {"documentos": 1, "registros": 1, "omitidos": 0,
                   "desfasados": 2}
    assert _doc(fabrica, "p-a") is not None
    assert _reg(fabrica, ids["suelta_a"]) is not None
    assert _doc(fabrica, "p-b") is None
    assert _reg(fabrica, ids["suelta_b"]) is None


def test_f091_r23_cambian_la_obra_de_la_linea_tras_cargar() -> None:
    fabrica, repo, ids = _papelera_dos_obras()
    filtro = FiltroPapelera(obra="obr-10")
    partes, lineas = _pedidos(repo, filtro)
    _marcar_reg(fabrica, ids["suelta_a"], obra_ide=30, obra_codigo="0300")
    res = repo.vaciar_papelera(partes=partes, lineas=lineas, filtro=filtro)
    assert (res["documentos"], res["registros"], res["desfasados"]) == (
        1, 0, 1)
    assert _reg(fabrica, ids["suelta_a"]) is not None


@pytest.mark.parametrize("campo, valor", [
    ("desde", "2026-12-21"), ("hasta", "2026-11-30"),
    ("borrado_por", "nadie@x"), ("obra", "obr-99")])
def test_f091_r22_r23_cada_filtro_revalida(campo, valor) -> None:
    _fabrica, repo, _ids = _papelera_dos_obras()
    partes, lineas = _pedidos(repo)
    res = repo.vaciar_papelera(partes=partes, lineas=lineas,
                               filtro=FiltroPapelera(**{campo: valor}))
    assert res == {"documentos": 0, "registros": 0, "omitidos": 0,
                   "desfasados": 4}
    assert repo.count_papelera() == 4


def test_f091_r25_vive_fuera_se_omite() -> None:
    fabrica = FabricaSesionSqlite()
    sembrar_parte(fabrica, [{"estado": "registrado"}, {}],
                  document_id="p-reg", doc_en_papelera=True)
    sembrar_parte(fabrica, [{"estado": "dedicacion"}],
                  document_id="p-ded", doc_en_papelera=True)
    sueltas = sembrar_parte(
        fabrica, [{"estado": "registrado", "borrada": True},
                  {"estado": "dedicacion", "borrada": True},
                  {"estado": "pendiente", "borrada": True}, {}],
        document_id="act")
    repo = ParteReviewRepository(fabrica)
    res = _vaciar_lo_visible(repo)
    assert res == {"documentos": 0, "registros": 1, "omitidos": 4,
                   "desfasados": 0}
    assert _doc(fabrica, "p-reg") is not None
    assert _n_filas(fabrica, "p-reg") == 2
    assert _doc(fabrica, "p-ded") is not None
    assert _reg(fabrica, sueltas[0]) is not None
    assert _reg(fabrica, sueltas[1]) is not None
    assert _reg(fabrica, sueltas[2]) is None


def _retirar(repo, fabrica, document_id: str) -> list[int]:
    ids = sembrar_parte(fabrica, [{}, {}], document_id=document_id)
    for rid in ids:
        repo.borrar_linea(registro_id=rid, by="ana@x")
    doc = _doc(fabrica, document_id)
    assert doc.is_active is False and doc.deleted_at_utc is None
    return ids


def test_f091_r27_borra_el_retirado_de_las_lineas_vaciadas() -> None:
    fabrica = FabricaSesionSqlite()
    repo = ParteReviewRepository(fabrica)
    ids = _retirar(repo, fabrica, "ret-1")
    res = _vaciar_lo_visible(repo)
    assert res == {"documentos": 0, "registros": 2, "omitidos": 0,
                   "desfasados": 0, "partes_borrados": 1}
    assert _doc(fabrica, "ret-1") is None
    assert all(_reg(fabrica, i) is None for i in ids)


def test_f091_r27_no_borra_otro_retirado() -> None:
    fabrica = FabricaSesionSqlite()
    repo = ParteReviewRepository(fabrica)
    ids_1 = _retirar(repo, fabrica, "ret-1")
    ids_2 = _retirar(repo, fabrica, "ret-2")
    # Un retirado sin filas que no viene de nada de lo vaciado.
    sembrar_parte(fabrica, [], document_id="ret-vacio")
    _marcar_doc(fabrica, "ret-vacio", is_active=False,
                deleted_by="sin-lineas · ana@x")
    firmas = {i: _reg(fabrica, i).deleted_at_utc for i in ids_1}
    res = repo.vaciar_papelera(partes=[], lineas=list(firmas.items()),
                               filtro=SIN)
    assert res["partes_borrados"] == 1 and res["registros"] == 2
    assert _doc(fabrica, "ret-1") is None
    assert _doc(fabrica, "ret-2") is not None
    assert all(_reg(fabrica, i) is not None for i in ids_2)
    assert _doc(fabrica, "ret-vacio") is not None


def test_f091_r27_retirado_al_que_le_queda_una_fila_sigue() -> None:
    fabrica = FabricaSesionSqlite()
    repo = ParteReviewRepository(fabrica)
    ids = _retirar(repo, fabrica, "ret-1")
    primera = (ids[0], _reg(fabrica, ids[0]).deleted_at_utc)
    res = repo.vaciar_papelera(partes=[], lineas=[primera], filtro=SIN)
    assert res == {"documentos": 0, "registros": 1, "omitidos": 0,
                   "desfasados": 0}
    assert _doc(fabrica, "ret-1") is not None


def test_f091_r28_un_fallo_a_mitad_no_borra_nada(monkeypatch) -> None:
    fabrica, repo, ids = _papelera_dos_obras()
    partes, lineas = _pedidos(repo)

    def _falla(cls, session, ids=None):
        session.flush()        # lo borrado ya está en la transacción
        raise RuntimeError("fallo a mitad")

    monkeypatch.setattr(ParteReviewRepository, "_borrar_retirados_sin_filas",
                        classmethod(_falla))
    with pytest.raises(RuntimeError, match="fallo a mitad"):
        repo.vaciar_papelera(partes=partes, lineas=lineas, filtro=SIN)
    assert repo.count_papelera() == 4
    assert _n_filas(fabrica, "p-a") == 2
    assert _reg(fabrica, ids["suelta_a"]) is not None


def test_f091_r30_dos_vaciados_con_las_mismas_listas() -> None:
    _f, repo, _ids = _papelera_dos_obras()
    partes, lineas = _pedidos(repo)
    primero = repo.vaciar_papelera(partes=partes, lineas=lineas, filtro=SIN)
    segundo = repo.vaciar_papelera(partes=partes, lineas=lineas, filtro=SIN)
    assert primero == {"documentos": 2, "registros": 2, "omitidos": 0,
                       "desfasados": 0}
    assert segundo == {"documentos": 0, "registros": 0, "omitidos": 0,
                       "desfasados": 4}


def test_f091_r21_bloquea_partes_y_despues_lineas(monkeypatch) -> None:
    _f, repo, ids = _papelera_dos_obras()
    partes, lineas = _pedidos(repo)
    llamadas: list[tuple[str, list]] = []
    doc_orig = ParteReviewRepository._sql_bloqueo_documentos
    reg_orig = ParteReviewRepository._sql_bloqueo_lineas

    def _docs(ids_):
        llamadas.append(("partes", list(ids_)))
        return doc_orig(ids_)

    def _regs(ids_):
        llamadas.append(("lineas", list(ids_)))
        return reg_orig(ids_)

    monkeypatch.setattr(ParteReviewRepository, "_sql_bloqueo_documentos",
                        staticmethod(_docs))
    monkeypatch.setattr(ParteReviewRepository, "_sql_bloqueo_lineas",
                        staticmethod(_regs))
    monkeypatch.setattr(ParteReviewRepository, "BLOQUE_BLOQUEO", 2)
    repo.vaciar_papelera(partes=partes, lineas=list(reversed(lineas)),
                         filtro=SIN)
    # Partes pedidos + partes de las líneas, ordenados y por bloques; luego
    # las líneas, ordenadas y por bloques.
    assert llamadas == [
        ("partes", ["act-a", "act-b"]), ("partes", ["p-a", "p-b"]),
        ("lineas", sorted([ids["suelta_a"], ids["suelta_b"]])),
    ]


def test_f091_r21_linea_que_cambio_de_parte_antes_del_bloqueo(
        monkeypatch) -> None:
    """Entre la lectura del paso 1 y el bloqueo, la línea pasa a otro
    parte: ese parte no está bloqueado, así que no se toca (desfasado)."""
    from sqlalchemy import update
    fabrica, repo, ids = _papelera_dos_obras()
    _partes, lineas = _pedidos(repo)
    pedida = [(rid, f) for rid, f in lineas if rid == ids["suelta_a"]]
    original = ParteReviewRepository._bloquear_documentos

    def _mover_y_bloquear(self, session, ids_):
        session.execute(update(ParteRegistroOrm)
                        .where(ParteRegistroOrm.id == ids["suelta_a"])
                        .values(document_id="act-b"))
        return original(self, session, ids_)

    monkeypatch.setattr(ParteReviewRepository, "_bloquear_documentos",
                        _mover_y_bloquear)
    res = repo.vaciar_papelera(partes=[], lineas=pedida, filtro=SIN)
    assert res == {"documentos": 0, "registros": 0, "omitidos": 0,
                   "desfasados": 1}
    reg = _reg(fabrica, ids["suelta_a"])
    assert reg is not None and reg.deleted_at_utc is not None


def test_f091_r21_bloque_por_defecto_de_mil() -> None:
    assert ParteReviewRepository.BLOQUE_BLOQUEO == 1000


def test_f091_r21_no_pisa_el_bloqueo_de_lineas_de_f089() -> None:
    """El de F-089 (deshacer) bloquea por PARTE; el de F-091, por línea."""
    de_f089 = str(ParteReviewRepository._sql_bloqueo_registros(["b", "a"])
                  .compile(dialect=postgresql.dialect()))
    assert "parte_registros.document_id IN" in de_f089
    assert ParteReviewRepository._sql_bloqueo_registros is not (
        ParteReviewRepository._sql_bloqueo_lineas)


def test_f091_r21_sql_de_bloqueo_de_lineas_en_postgresql() -> None:
    sql = str(ParteReviewRepository._sql_bloqueo_lineas([3, 1, 2])
              .compile(dialect=postgresql.dialect()))
    assert "FOR UPDATE" in sql
    assert "ORDER BY parte_registros.id" in sql
    assert "parte_registros.id IN" in sql
    stmt = ParteReviewRepository._sql_bloqueo_lineas([1])
    assert stmt.get_execution_options().get("populate_existing") is True


def test_f091_r31_log_con_recuentos_y_sin_datos_personales(caplog) -> None:
    _f, repo, _ids = _papelera_dos_obras()
    filtro = FiltroPapelera(obra="obr-10", desde="2026-12-01",
                            hasta="2026-12-31", borrado_por="luis@x")
    partes, lineas = _pedidos(repo, filtro)
    caplog.set_level(logging.INFO)
    repo.vaciar_papelera(partes=partes, lineas=lineas, filtro=filtro)
    (linea,) = [r.getMessage() for r in caplog.records
                if "[papelera] vaciado" in r.getMessage()]
    assert caplog.records[-1].levelno == logging.INFO
    assert ("documentos=0 registros=1 omitidos=0 desfasados=0 "
            "partes_borrados=0") in linea
    assert ("filtros=obra=obr-10,desde=2026-12-01,hasta=2026-12-31,"
            "borrado_por=sí") in linea
    assert "luis" not in linea and "@" not in linea


def test_f091_r31_log_trabajador_y_tipo(caplog) -> None:
    _f, repo, _ids = _papelera_dos_obras()
    filtro = FiltroPapelera(trabajador="rec-601", tipo="extra")
    caplog.set_level(logging.INFO)
    _vaciar_lo_visible(repo, filtro)
    (linea,) = [r.getMessage() for r in caplog.records
                if "[papelera] vaciado" in r.getMessage()]
    assert "filtros=trabajador=sí,tipo=extra" in linea
    assert "rec-601" not in linea and "Ana" not in linea


def test_f091_r31_log_sin_filtros(caplog) -> None:
    _f, repo, _ids = _papelera_dos_obras()
    caplog.set_level(logging.INFO)
    _vaciar_lo_visible(repo)
    (linea,) = [r.getMessage() for r in caplog.records
                if "[papelera] vaciado" in r.getMessage()]
    assert linea.endswith("filtros=ninguno")
    assert "documentos=2 registros=2" in linea


def test_f091_r32_sin_listas_no_hay_vaciado() -> None:
    _f, repo, _ids = _papelera_dos_obras()
    with pytest.raises(TypeError):
        repo.vaciar_papelera()
    with pytest.raises(TypeError):
        repo.vaciar_papelera([], [], SIN)
    with pytest.raises(TypeError):
        repo.vaciar_papelera(partes=[], lineas=[])
    assert repo.count_papelera() == 4

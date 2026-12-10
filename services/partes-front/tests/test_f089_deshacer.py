# tests/test_f089_deshacer.py
"""F-089 · R20-R24, R27: deshacer separa las juntas de sv3.

sv3 escribe una entrada `juntar_lineas` en `undo_log` por parte juntado
(formato fijado por `tests/fixtures/f089_entrada_junta.json` de la raiz).
Deshacer una accion separa antes, de la mas nueva a la mas vieja, las
juntas posteriores ligadas a ella por parte o por linea (DA6); las que no
se pueden separar cuentan en `omitidos`. Las juntas no salen en la lista
ni en el contador y nunca se deshacen solas.

Repositorio real sobre SQLite, sin red. Datos sinteticos.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import pytest
from config.settings import Settings
from fastapi.testclient import TestClient
from sqlalchemy import event, select
from sqlalchemy.dialects import postgresql
from infrastructure.database.orm_models import (
    ParteDocumentOrm,
    ParteRegistroOrm,
    UndoLogOrm,
)
from infrastructure.database.parte_repository import (
    ParteReviewRepository,
    obra_key_for_registro,
    worker_key_for_registro,
)
from infrastructure.persistencia import recalculo_publisher as rp
from interface_adapters.web.app import build_app
from tests.dobles import FabricaSesionSqlite, sembrar_parte
from tests.test_f042_recalculo_fecha import ColaFake

RAIZ = Path(__file__).resolve().parents[3]
FIXTURE = RAIZ / "tests" / "fixtures" / "f089_entrada_junta.json"
ACTOR = "revisora@ejemplo.es"
CABECERA = {"X-MS-CLIENT-PRINCIPAL-NAME": ACTOR}
COLUMNAS = [c.name for c in ParteRegistroOrm.__table__.columns]
PARTIDA_7 = dict(partida_ide=7, partida_cod="01.01", partida_res="UNO",
                 partida_capitulo="CI")


# ======================= lo que hace sv3 al juntar ====================== #

def _trabajado(reg) -> float:
    return reg.horas_orig if reg.horas_orig is not None else (reg.horas or 0)


def _juntar(fabrica, sup_id: int, abs_ids: list[int], *,
            documento: str | None = None) -> int:
    """Lo que escribe sv3 (F-089 §4): superviviente con la suma, absorbidas
    borradas y la entrada `juntar_lineas` con su estado previo."""
    with fabrica.create_session() as s:
        sup = s.get(ParteRegistroOrm, sup_id)
        absorbidas = [s.get(ParteRegistroOrm, i) for i in abs_ids]
        estado = {"id": sup.id, "trabajado": _trabajado(sup),
                  "horas": sup.horas, "horas_orig": sup.horas_orig,
                  "horas_extra_leidas": sup.horas_extra_leidas,
                  "partida_match_method": sup.partida_match_method,
                  "hora_match_method": sup.hora_match_method}
        filas = [{c: getattr(r, c) for c in COLUMNAS} for r in absorbidas]
        sup.horas = round(_trabajado(sup)
                          + sum(_trabajado(r) for r in absorbidas), 2)
        sup.horas_orig = None
        for r in absorbidas:
            s.delete(r)
        entrada = UndoLogOrm(
            created_at_utc=datetime.now(timezone.utc).isoformat(),
            action="juntar_lineas",
            description="Juntar líneas (automático) · 1",
            payload=json.dumps({"documento": documento or sup.document_id,
                                "juntas": [{"superviviente": estado,
                                            "absorbidas": filas}]}),
            undone=False, actor="sv3")
        s.add(entrada)
        s.commit()
        return entrada.id


def _reg(fabrica, rid: int):
    with fabrica.create_session() as s:
        reg = s.get(ParteRegistroOrm, rid)
        if reg is not None:
            s.expunge(reg)
        return reg


def _poner(fabrica, rid: int, **valores) -> None:
    with fabrica.create_session() as s:
        reg = s.get(ParteRegistroOrm, rid)
        for k, v in valores.items():
            setattr(reg, k, v)
        s.commit()


def _entradas(fabrica) -> list[tuple[int, str, bool]]:
    with fabrica.create_session() as s:
        return [(e.id, e.action, bool(e.undone)) for e in s.execute(
            select(UndoLogOrm).order_by(UndoLogOrm.id)).scalars()]


@pytest.fixture
def montaje():
    """doc-a: A (4 h, partida 7) y B (4 h, otra partida); doc-b: C."""
    fabrica = FabricaSesionSqlite()
    ids = sembrar_parte(fabrica, [{"horas": 4.0, "partida_cod": "01.01"},
                                  {"horas": 4.0, "partida_cod": "02.02"}],
                        document_id="doc-a")
    ids += sembrar_parte(fabrica, [{"horas": 8.0}], document_id="doc-b",
                         obra_ide=20, obra_codigo="0200")
    _poner(fabrica, ids[0], partida_ide=7, partida_match_method="parte")
    _poner(fabrica, ids[1], partida_ide=8)
    return fabrica, ParteReviewRepository(fabrica), ids


def _cambiar_partida(repo, rid: int) -> None:
    assert repo.set_registro_partida(registro_id=rid, **PARTIDA_7)


# ================================ R20 =================================== #

def test_f089_r20_deshacer_la_partida_separa_y_restaura(montaje) -> None:
    fabrica, repo, (a, b, _c) = montaje
    _cambiar_partida(repo, b)                 # U: la que provoca la junta
    _juntar(fabrica, a, [b])
    assert _reg(fabrica, b) is None and _reg(fabrica, a).horas == 8.0
    res = repo.undo_last(actor=ACTOR)
    assert res["ok"] and res["action"] == "registro_partida"
    assert res["lineas_separadas"] == 1
    assert res["documentos_separados"] == ["doc-a"]
    assert res["omitidos"] == 0
    sup, absorbida = _reg(fabrica, a), _reg(fabrica, b)
    assert (sup.horas, sup.horas_orig) == (4.0, None)
    assert absorbida is not None and absorbida.document_id == "doc-a"
    # Reinsertada con su id y, despues, el snapshot de U le devuelve la
    # partida de antes.
    assert (absorbida.horas, absorbida.horas_orig, absorbida.extra_auto) == (
        4.0, None, False)
    assert (absorbida.partida_ide, absorbida.partida_cod) == (8, "02.02")
    assert [u for _i, _a, u in _entradas(fabrica)] == [True, True]
    assert repo.count_undo() == 0


def test_f089_r20_la_absorbida_vuelve_entera(montaje) -> None:
    fabrica, repo, (a, b, _c) = montaje
    _poner(fabrica, b, horas_orig=5.0, horas=4.0, horas_extra_leidas=0.5,
           categoria="OFICIAL 1")
    _cambiar_partida(repo, b)
    antes = {c: getattr(_reg(fabrica, b), c) for c in COLUMNAS}
    _juntar(fabrica, a, [b])
    repo.undo_last(actor=ACTOR)
    despues = {c: getattr(_reg(fabrica, b), c) for c in COLUMNAS}
    esperado = dict(antes, horas=5.0, horas_orig=None, extra_auto=False,
                    partida_ide=8, partida_cod="02.02", partida_res=None,
                    partida_capitulo=None,
                    partida_match_method=None)
    assert despues == esperado


def test_f089_r20_la_superviviente_vuelve_con_sus_marcas(montaje) -> None:
    fabrica, repo, (a, b, _c) = montaje
    _poner(fabrica, a, horas_orig=6.0, horas=4.0, horas_extra_leidas=1.0,
           hora_match_method="recurso")
    _cambiar_partida(repo, b)
    _juntar(fabrica, a, [b])
    _poner(fabrica, a, partida_match_method="manual",
           hora_match_method="manual", horas_extra_leidas=None)
    repo.undo_last(actor=ACTOR)
    sup = _reg(fabrica, a)
    assert (sup.horas, sup.horas_orig, sup.horas_extra_leidas,
            sup.partida_match_method, sup.hora_match_method) == (
        6.0, None, 1.0, "parte", "recurso")


def test_f089_r20_borra_las_extra_auto_libres_de_la_superviviente(
        montaje) -> None:
    fabrica, repo, (a, b, _c) = montaje
    _cambiar_partida(repo, b)
    _juntar(fabrica, a, [b])
    with fabrica.create_session() as s:
        base = s.get(ParteRegistroOrm, a)
        extra = ParteRegistroOrm(**{
            c: getattr(base, c) for c in COLUMNAS if c != "id"})
        extra.tipo_hora, extra.horas, extra.extra_auto = "extra", 2.0, True
        s.add(extra)
        s.commit()
        extra_id = extra.id
    res = repo.undo_last(actor=ACTOR)
    assert res["lineas_separadas"] == 1
    assert _reg(fabrica, extra_id) is None


def test_f089_r20_ligada_solo_por_la_linea_absorbida(montaje) -> None:
    """U toca solo la linea que luego se absorbe: su snapshot no existe
    hasta reinsertarla, y la entrada de junta va con U por su id."""
    fabrica, repo, (a, b, _c) = montaje
    _cambiar_partida(repo, b)
    _juntar(fabrica, a, [b], documento="doc-x")   # otro parte en la entrada
    res = repo.undo_last(actor=ACTOR)
    assert res["lineas_separadas"] == 1
    assert _reg(fabrica, b).partida_ide == 8


def test_f089_r20_junta_de_otro_parte_no_se_toca(montaje) -> None:
    fabrica, repo, (a, b, c) = montaje
    _cambiar_partida(repo, b)
    with fabrica.create_session() as s:
        base = s.get(ParteRegistroOrm, c)
        gemela = ParteRegistroOrm(**{
            col: getattr(base, col) for col in COLUMNAS if col != "id"})
        gemela.line_index = 1
        s.add(gemela)
        s.commit()
        d = gemela.id
    ajena = _juntar(fabrica, c, [d])
    res = repo.undo_last(actor=ACTOR)
    assert res["lineas_separadas"] == 0
    assert res["documentos_separados"] == []
    assert _reg(fabrica, d) is None and _reg(fabrica, c).horas == 16.0
    assert (ajena, "juntar_lineas", False) in _entradas(fabrica)


def test_f089_r20_junta_anterior_a_la_accion_no_se_toca(montaje) -> None:
    fabrica, repo, (a, b, _c) = montaje
    previa = _juntar(fabrica, a, [b])
    repo.update_registro(registro_id=a, tipo_hora="normal", horas=7.0)
    res = repo.undo_last(actor=ACTOR)
    assert res["action"] == "registro_edit" and res["lineas_separadas"] == 0
    assert _reg(fabrica, b) is None and _reg(fabrica, a).horas == 8.0
    assert (previa, "juntar_lineas", False) in _entradas(fabrica)


def test_f089_r20_dos_juntas_de_la_mas_nueva_a_la_mas_vieja(montaje) -> None:
    """J1: A absorbe B; J2: Z (linea anterior) absorbe A. Separar primero
    J2 devuelve A con su estado de despues de J1; luego J1 devuelve B."""
    fabrica, repo, (a, b, _c) = montaje
    with fabrica.create_session() as s:
        base = s.get(ParteRegistroOrm, a)
        z = ParteRegistroOrm(**{c: getattr(base, c) for c in COLUMNAS
                                if c != "id"})
        z.line_index, z.horas = -1, 1.0
        s.add(z)
        s.commit()
        z_id = z.id
    _cambiar_partida(repo, b)
    _juntar(fabrica, a, [b])
    _juntar(fabrica, z_id, [a])
    assert _reg(fabrica, z_id).horas == 9.0
    res = repo.undo_last(actor=ACTOR)
    assert res["lineas_separadas"] == 2 and res["omitidos"] == 0
    assert [_reg(fabrica, i).horas for i in (z_id, a, b)] == [1.0, 4.0, 4.0]
    assert all(u for _i, _a, u in _entradas(fabrica))


# ================================ R21 =================================== #

def _congelar(fabrica, rid):
    _poner(fabrica, rid, sigrid_estado="registrado", sigrid_hmores_ide=77)


@pytest.mark.parametrize("caso", ["congelada", "papelera", "borrada",
                                  "absorbida_existe", "pareja_congelada"])
def test_f089_r21_no_se_separa_y_cuenta_en_omitidos(montaje, caso) -> None:
    fabrica, repo, (a, b, _c) = montaje
    _cambiar_partida(repo, b)
    _juntar(fabrica, a, [b])
    if caso == "congelada":
        _congelar(fabrica, a)
    elif caso == "papelera":
        _poner(fabrica, a, deleted_at_utc="2026-03-02T10:00:00+00:00")
    elif caso == "borrada":
        with fabrica.create_session() as s:
            s.delete(s.get(ParteRegistroOrm, a))
            s.commit()
    elif caso == "absorbida_existe":
        with fabrica.create_session() as s:
            base = s.get(ParteRegistroOrm, a)
            otra = ParteRegistroOrm(**{c: getattr(base, c) for c in COLUMNAS
                                       if c != "id"})
            otra.id, otra.line_index, otra.horas = b, 5, 1.0
            s.add(otra)
            s.commit()
    else:
        with fabrica.create_session() as s:
            base = s.get(ParteRegistroOrm, a)
            extra = ParteRegistroOrm(**{c: getattr(base, c) for c in COLUMNAS
                                        if c != "id"})
            extra.tipo_hora, extra.horas, extra.extra_auto = "extra", 1.0, True
            extra.sigrid_estado = "registrado"
            s.add(extra)
            s.commit()
    horas_antes = getattr(_reg(fabrica, a), "horas", None)
    res = repo.undo_last(actor=ACTOR)
    assert res["ok"]
    assert res["lineas_separadas"] == 0 and res["documentos_separados"] == []
    assert res["omitidos"] >= 1
    assert getattr(_reg(fabrica, a), "horas", None) == horas_antes
    if caso != "absorbida_existe":
        assert _reg(fabrica, b) is None
    assert all(u for _i, _a, u in _entradas(fabrica))   # deshecha igual


# ================================ R22 =================================== #

def test_f089_r22_lista_y_contador_sin_juntas(montaje) -> None:
    fabrica, repo, (a, b, _c) = montaje
    _cambiar_partida(repo, b)
    _juntar(fabrica, a, [b])
    assert [i["action"] for i in repo.list_undo()] == ["registro_partida"]
    assert repo.count_undo() == 1


def test_f089_r22_una_junta_nunca_se_deshace_sola(montaje) -> None:
    fabrica, repo, (a, b, _c) = montaje
    _juntar(fabrica, a, [b])
    assert repo.list_undo() == [] and repo.count_undo() == 0
    res = repo.undo_last(actor=ACTOR)
    assert res["ok"] is False
    assert _reg(fabrica, b) is None
    assert _entradas(fabrica)[0][2] is False


def test_f089_r22_remaining_no_cuenta_juntas(montaje) -> None:
    fabrica, repo, (a, b, c) = montaje
    repo.update_registro(registro_id=c, tipo_hora="normal", horas=7.0)
    _cambiar_partida(repo, b)
    _juntar(fabrica, a, [b])
    res = repo.undo_last(actor=ACTOR)
    assert res["remaining"] == 1


# ===================== el fixture de sv3 (formato) ====================== #

def test_f089_r20_consume_el_formato_del_fixture_de_sv3() -> None:
    entrada = json.loads(FIXTURE.read_text(encoding="utf-8"))
    absorbida = entrada["payload"]["juntas"][0]["absorbidas"][0]
    assert set(absorbida) == set(COLUMNAS)       # mismas columnas que sv4
    fabrica = FabricaSesionSqlite()
    repo = ParteReviewRepository(fabrica)
    with fabrica.create_session() as s:
        s.add(ParteDocumentOrm(
            id="doc-1", source_filename="parte.pdf",
            source_mime_type="application/pdf", source_sha256="sha-doc-1",
            fecha="2026-10-01", fecha_int=20261001,
            created_at_utc="2026-10-01T08:00:00+00:00", is_active=True))
        sup = dict(absorbida, id=101, line_index=0, horas=7.0,
                   horas_orig=None, horas_extra_leidas=None,
                   partida_match_method="manual", hora_match_method="manual")
        s.add(ParteRegistroOrm(**sup))
        s.flush()
        # U: el cambio de partida de 102 antes de que sv3 la absorbiera.
        snap = {"id": 102, "partida_ide": 6, "partida_cod": "01.00"}
        s.add(UndoLogOrm(created_at_utc="2026-10-01T09:00:00+00:00",
                         action="registro_partida", description="Partida",
                         payload=json.dumps({"registros": [snap],
                                             "documents": [], "aliases": []}),
                         undone=False))
        s.add(UndoLogOrm(created_at_utc="2026-10-01T09:01:00+00:00",
                         action=entrada["action"],
                         description=entrada["description"],
                         payload=json.dumps(entrada["payload"]),
                         undone=False, actor=entrada["actor"]))
        s.commit()
    res = repo.undo_last(actor=ACTOR)
    assert (res["lineas_separadas"], res["documentos_separados"]) == (
        1, ["doc-1"])
    sup, abs_ = _reg(fabrica, 101), _reg(fabrica, 102)
    assert (sup.horas, sup.partida_match_method, sup.hora_match_method) == (
        4.0, "parte", "recurso")
    assert (abs_.horas, abs_.horas_orig, abs_.horas_extra_leidas) == (
        4.0, None, 0.5)
    assert (abs_.partida_ide, abs_.partida_cod) == (6, "01.00")


# ======================= R23, R24 · la ruta /api/undo =================== #

@pytest.fixture
def portal(monkeypatch):
    for clave in ("PG_PASSWORD", "PG_ADMIN_PASSWORD"):
        monkeypatch.setenv(clave, "irrelevante-en-tests")
    monkeypatch.setenv("DEFAULT_REVIEWER", "ana")
    for clave in ("INCIDENCIAS_PATH", "COLA_PERSISTENCIA",
                  "SIGRID_API_BASE_URL", "SIGRID_API_FUNCTION_KEY"):
        monkeypatch.delenv(clave, raising=False)

    def montar(fabrica, repo=None):
        cola = ColaFake()
        app = build_app(Settings(_env_file=None),
                        repository=repo or ParteReviewRepository(fabrica),
                        cola_cliente=cola)
        return TestClient(app), cola

    return montar


def _pedido(fabrica, doc):
    with fabrica.create_session() as s:
        return s.get(ParteDocumentOrm, doc).recalculo_pedido_id


def test_f089_r23_r24_deshacer_partida_pide_recalculo_y_cuenta(
        montaje, portal) -> None:
    fabrica, repo, (a, b, _c) = montaje
    _cambiar_partida(repo, b)
    _juntar(fabrica, a, [b])
    cliente, cola = portal(fabrica)
    r = cliente.post("/api/undo", headers=CABECERA)
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    assert cuerpo["lineas_separadas"] == 1 and cuerpo["recalculo"] == "pedido"
    (m,) = [p for _q, p in cola.enviados]
    assert (m["motivo"], m["document_id"], m["solicitado_por"]) == (
        rp.MOTIVO_DESHACER_EDICION, "doc-a", ACTOR)
    assert _pedido(fabrica, "doc-a") is not None


@pytest.mark.parametrize("accion", ["registro_edit", "registro_partida"])
def test_f089_r24_deshacer_una_edicion_sin_junta_pide_recalculo(
        montaje, portal, accion) -> None:
    fabrica, repo, (_a, b, _c) = montaje
    if accion == "registro_edit":
        repo.update_registro(registro_id=b, tipo_hora="normal", horas=3.0)
    else:
        _cambiar_partida(repo, b)
    cliente, cola = portal(fabrica)
    cuerpo = cliente.post("/api/undo", headers=CABECERA).json()
    assert cuerpo["lineas_separadas"] == 0
    (m,) = [p for _q, p in cola.enviados]
    assert (m["motivo"], m["document_id"]) == (rp.MOTIVO_DESHACER_EDICION,
                                               "doc-a")


def test_f089_r23_suma_los_separados_al_recalculo_de_la_accion(
        montaje, portal) -> None:
    """Deshacer la fecha ya pedia su recalculo: los partes separados van en
    la misma lista, sin repetir."""
    fabrica, repo, (a, b, _c) = montaje
    assert repo.update_parte_fecha(document_id="doc-a",
                                   fecha_iso="2026-03-05",
                                   fecha_int=20260305)
    _juntar(fabrica, a, [b])
    cliente, cola = portal(fabrica)
    cuerpo = cliente.post("/api/undo", headers=CABECERA).json()
    assert cuerpo["action"] == "parte_fecha"
    assert cuerpo["lineas_separadas"] == 1
    mensajes = [p for _q, p in cola.enviados]
    assert [(m["motivo"], m["document_id"]) for m in mensajes] == [
        (rp.MOTIVO_DESHACER_FECHA, "doc-a")]


class RepoConSeparadas(ParteReviewRepository):
    """Una accion que hoy no pide recalculo ni restaura lineas."""

    def undo_last(self, *, actor=None):
        return {"ok": True, "description": "Otra", "remaining": 0,
                "omitidos": 0, "action": "otra", "document_ids": [],
                "lineas_separadas": 2, "documentos_separados": ["doc-b"]}


def test_f089_r23_solo_separados_pide_deshacer_junta(montaje, portal
                                                      ) -> None:
    fabrica, _repo, _ids = montaje
    cliente, cola = portal(fabrica, RepoConSeparadas(fabrica))
    cuerpo = cliente.post("/api/undo", headers=CABECERA).json()
    assert cuerpo["recalculo"] == "pedido"
    (m,) = [p for _q, p in cola.enviados]
    assert (m["motivo"], m["document_id"]) == (rp.MOTIVO_DESHACER_JUNTA,
                                               "doc-b")


# ================================ R27 =================================== #

def test_f089_r27_guardar_sobre_una_absorbida(montaje, portal) -> None:
    fabrica, repo, (a, b, _c) = montaje
    sup = _reg(fabrica, a)
    _juntar(fabrica, a, [b])
    cliente, cola = portal(fabrica)
    r = cliente.patch(f"/api/registros/{b}/partida", headers=CABECERA,
                      json=PARTIDA_7)
    assert r.status_code == 404
    r = cliente.patch(f"/api/registros/{b}", headers=CABECERA,
                      json={"horas": 2.0, "tipo_hora": "normal"})
    assert r.status_code == 404
    r = cliente.post("/api/matriz/celda", headers=CABECERA, json={
        "obra_key": obra_key_for_registro(sup),
        "worker_key": worker_key_for_registro(sup), "fecha": sup.fecha,
        "lineas": [{"id": a, "antes": 4.0}, {"id": b, "antes": 4.0,
                                              "horas": 3.0}]})
    assert r.status_code == 409, r.text
    assert _reg(fabrica, a).horas == 8.0 and _reg(fabrica, b) is None
    assert cola.enviados == []


# ============== ciclo 1 · C-1: lo trabajado no cambia al deshacer ======= #

def _trabajado_parte(fabrica, doc: str) -> float:
    """Lo trabajado del parte: cada linea viva que no es extra automatica
    cuenta `horas_orig` si esta partida; si no, `horas`."""
    with fabrica.create_session() as s:
        return round(sum(_trabajado(r) for r in s.execute(
            select(ParteRegistroOrm)
            .where(ParteRegistroOrm.document_id == doc)
            .where(ParteRegistroOrm.deleted_at_utc.is_(None))
            .where(ParteRegistroOrm.extra_auto.is_(False))).scalars()), 2)


def _partir(fabrica, rid: int, ordinaria: float, extra: float) -> int:
    """La linea queda partida por sv3 (F-045): `horas` = la ordinaria,
    `horas_orig` = lo trabajado y su `extra_auto` con la misma clave."""
    with fabrica.create_session() as s:
        base = s.get(ParteRegistroOrm, rid)
        base.horas_orig = ordinaria + extra
        base.horas = ordinaria
        x = ParteRegistroOrm(**{c: getattr(base, c) for c in COLUMNAS
                                if c != "id"})
        x.tipo_hora, x.horas, x.horas_orig, x.extra_auto = (
            "extra", extra, None, True)
        s.add(x)
        s.commit()
        return x.id


ACCIONES_C1 = ["partida_superviviente_partida", "fecha_superviviente_partida",
               "obra_superviviente_partida", "edicion_superviviente_entera"]


@pytest.mark.parametrize("accion", ACCIONES_C1)
def test_f089_c1_lo_trabajado_no_cambia_tras_accion_junta_y_deshacer(
        montaje, accion) -> None:
    """Invariante (ciclo 1, C-1): accion + junta + deshacer deja lo
    trabajado del parte como antes de la accion, con el snapshot de una
    linea (partida, edicion) y con el del parte (fecha, obra)."""
    fabrica, repo, (a, b, _c) = montaje
    if accion != "edicion_superviviente_entera":
        _partir(fabrica, a, 4.0, 2.0)              # A: 6 h = 4 + 2 extra
    antes = _trabajado_parte(fabrica, "doc-a")
    if accion == "partida_superviviente_partida":
        assert repo.set_registro_partida(registro_id=a, partida_ide=8,
                                         partida_cod="02.02",
                                         partida_res=None,
                                         partida_capitulo=None)
    elif accion == "fecha_superviviente_partida":
        assert repo.update_parte_fecha(document_id="doc-a",
                                       fecha_iso="2026-03-05",
                                       fecha_int=20260305)
    elif accion == "obra_superviviente_partida":
        assert repo.update_parte_obra(document_id="doc-a", obra_ide=30,
                                      obra_codigo="0300",
                                      obra_nombre="Obra Tres") is not None
    else:
        assert repo.update_registro(registro_id=a, tipo_hora="normal",
                                    horas=5.0)
    _juntar(fabrica, a, [b])
    res = repo.undo_last(actor=ACTOR)
    assert res["lineas_separadas"] == 1 and res["omitidos"] == 0
    assert _trabajado_parte(fabrica, "doc-a") == antes
    sup = _reg(fabrica, a)
    if accion == "edicion_superviviente_entera":
        assert (sup.horas, sup.horas_orig) == (4.0, None)  # su snapshot
    else:
        assert (sup.horas, sup.horas_orig) == (6.0, None)  # sin partir
    with fabrica.create_session() as s:
        assert not list(s.execute(select(ParteRegistroOrm).where(
            ParteRegistroOrm.extra_auto.is_(True))).scalars())


def test_f089_c1_entrada_sin_horas_vuelve_a_lo_trabajado(montaje) -> None:
    """Una entrada de antes del ciclo 1 (sin `horas` ni `horas_orig` en la
    superviviente) se sigue separando: la superviviente vuelve a lo
    trabajado, sin partir."""
    fabrica, repo, (a, b, _c) = montaje
    _cambiar_partida(repo, b)
    eid = _juntar(fabrica, a, [b])
    with fabrica.create_session() as s:
        e = s.get(UndoLogOrm, eid)
        p = json.loads(e.payload)
        del p["juntas"][0]["superviviente"]["horas"]
        del p["juntas"][0]["superviviente"]["horas_orig"]
        e.payload = json.dumps(p)
        s.commit()
    assert repo.undo_last(actor=ACTOR)["lineas_separadas"] == 1
    assert (_reg(fabrica, a).horas, _reg(fabrica, a).horas_orig) == (4.0, None)
    assert _trabajado_parte(fabrica, "doc-a") == 8.0


def test_f089_c1_reproduccion_del_reviewer(montaje) -> None:
    """A: 6 h partidas en 4 + 2; B: 4 h. Partida de A, junta y deshacer:
    el parte suma 10 h, no 8."""
    fabrica, repo, (a, b, _c) = montaje
    _partir(fabrica, a, 4.0, 2.0)
    assert repo.set_registro_partida(registro_id=a, partida_ide=8,
                                     partida_cod="02.02", partida_res=None,
                                     partida_capitulo=None)
    _juntar(fabrica, a, [b])
    repo.undo_last(actor=ACTOR)
    assert _trabajado_parte(fabrica, "doc-a") == 10.0


# ================= ciclo 1 · C-2: el log no lleva nombres =============== #

def test_f089_c2_log_de_separar_sin_nombres(montaje, caplog) -> None:
    fabrica, repo, (a, b, _c) = montaje
    _cambiar_partida(repo, b)
    _juntar(fabrica, a, [b])
    nombre = _reg(fabrica, a).empleado_nombre
    with caplog.at_level(logging.INFO):
        res = repo.undo_last(actor=ACTOR)
    linea = [r.getMessage() for r in caplog.records
             if "F-089 juntas separadas" in r.getMessage()]
    assert len(linea) == 1
    assert nombre and nombre not in linea[0]
    assert res["description"] not in linea[0]
    assert "accion=registro_partida" in linea[0]


# ========== ciclo 1 · O5: deshacer bloquea las lineas de sus partes ====== #

def test_f089_o5_bloqueo_de_lineas_es_for_update() -> None:
    sql = str(ParteReviewRepository._sql_bloqueo_registros(["b", "a"])
              .compile(dialect=postgresql.dialect()))
    assert "FOR UPDATE" in sql and "parte_registros" in sql


def test_f089_o5_bloquea_antes_de_buscar_las_juntas(montaje) -> None:
    """Un deshacer que empieza mientras sv3 escribe espera a sus filas y,
    al leer las juntas, ya ve la nueva. (Si sv3 ya confirmo, la junta ya
    se ve sin esperar: por eso aqui la accion es sobre la superviviente,
    que sigue existiendo y da el parte que bloquear.)"""
    sentencias = _sentencias_de_deshacer(montaje)
    bloqueo = next(i for i, q in enumerate(sentencias)
                   if q.startswith(BLOQUEO_LINEAS))
    juntas = next(i for i, q in enumerate(sentencias)
                  if "FROM undo_log" in q and "undo_log.id >" in q)
    assert bloqueo < juntas


BLOQUEO_LINEAS = ("SELECT parte_registros.id FROM parte_registros WHERE "
                  "parte_registros.document_id IN")


def _sentencias_de_deshacer(montaje) -> list[str]:
    """El SQL de un deshacer ligado a una junta, en orden."""
    fabrica, repo, (a, b, _c) = montaje
    assert repo.set_registro_partida(registro_id=a, partida_ide=8,
                                     partida_cod="02.02", partida_res=None,
                                     partida_capitulo=None)
    _juntar(fabrica, a, [b])
    sentencias: list[str] = []

    def apuntar(_c, _cur, sql, *_a):
        sentencias.append(" ".join(sql.split()))
    event.listen(fabrica.engine, "before_cursor_execute", apuntar)
    try:
        repo.undo_last(actor=ACTOR)
    finally:
        event.remove(fabrica.engine, "before_cursor_execute", apuntar)
    return sentencias


def test_f089_c4_bloquea_el_parte_antes_que_sus_lineas(montaje) -> None:
    """Ciclo 2, C-4: el orden de F-061 (`_sql_bloqueo_documentos`): el
    parte antes que sus lineas, para no cruzarse con borrar o restaurar
    una linea del mismo parte. sv3 no bloquea partes: O5 sigue esperando
    a su escritura en el bloqueo de las lineas."""
    sentencias = _sentencias_de_deshacer(montaje)
    partes = next(i for i, q in enumerate(sentencias)
                  if "FROM parte_documents WHERE parte_documents.id IN" in q
                  and "ORDER BY parte_documents.id" in q)
    lineas = next(i for i, q in enumerate(sentencias)
                  if q.startswith(BLOQUEO_LINEAS))
    assert partes < lineas


# ========= T18 (mutacion): las reglas de `_juntas_ligadas` y R21 ======== #

def _ligadas(fabrica, payload: dict) -> list[int]:
    """Las juntas que `_juntas_ligadas` liga a una entrada con ese payload
    (la entrada es la de menor id: todas las juntas son posteriores)."""
    with fabrica.create_session() as s:
        accion = s.execute(select(UndoLogOrm).where(
            UndoLogOrm.action != "juntar_lineas")).scalars().first()
        return [e.id for e, _p in ParteReviewRepository._juntas_ligadas(
            s, accion, payload)]


def test_f089_t18_liga_por_el_snapshot_de_documento(montaje) -> None:
    """Design §7: los partes de la accion incluyen los de sus snapshots de
    documento, aunque ninguna de sus lineas siga existiendo."""
    fabrica, repo, (a, b, _c) = montaje
    _cambiar_partida(repo, b)
    junta = _juntar(fabrica, a, [b])
    assert _ligadas(fabrica, {"documents": [{"id": "doc-a"}]}) == [junta]
    assert _ligadas(fabrica, {"documents": [{"id": "doc-b"}]}) == []


def test_f089_t18_liga_por_el_id_de_la_superviviente(montaje) -> None:
    """Design §7: una junta va con la accion si alguno de SUS ids (tambien
    el de la superviviente) esta en los snapshots, aunque esa linea ya no
    este y su parte no sea de la accion."""
    fabrica, repo, (a, b, _c) = montaje
    _cambiar_partida(repo, b)
    junta = _juntar(fabrica, a, [b], documento="doc-otro")
    with fabrica.create_session() as s:
        s.delete(s.get(ParteRegistroOrm, a))
        s.commit()
    assert _ligadas(fabrica, {"registros": [{"id": a}]}) == [junta]
    assert _ligadas(fabrica, {"registros": [{"id": 999}]}) == []


def _en_la_fila_de(fabrica, rid: int, **campos) -> None:
    """Una linea mas en la fila del parte de `rid` (misma clave de pareja:
    parte, `line_index`, `empleado_line_no` y fecha), congelada."""
    with fabrica.create_session() as s:
        ref = s.get(ParteRegistroOrm, rid)
        otra = ParteRegistroOrm(**{c: getattr(ref, c) for c in COLUMNAS
                                   if c != "id"})
        otra.sigrid_estado = "registrado"
        for k, v in campos.items():
            setattr(otra, k, v)
        s.add(otra)
        s.commit()


def test_f089_t18_r21_base_congelada_en_la_pareja_no_se_separa(montaje
                                                               ) -> None:
    """R21 (desviacion 8): una base ordinaria congelada en la pareja de la
    superviviente es miembro: la junta no se separa."""
    fabrica, repo, (a, b, _c) = montaje
    _cambiar_partida(repo, b)
    _juntar(fabrica, a, [b])
    _en_la_fila_de(fabrica, a, tipo_hora="normal", horas=1.0, hora_ide=9)
    res = repo.undo_last(actor=ACTOR)
    assert (res["lineas_separadas"], res["omitidos"]) == (0, 1)
    assert _reg(fabrica, b) is None


def test_f089_t18_r21_extra_manual_congelada_no_es_de_la_pareja(montaje
                                                                ) -> None:
    """R21 (desviacion 8): una extra MANUAL congelada en la misma fila no
    es miembro de la pareja (F-037): la junta se separa igual."""
    fabrica, repo, (a, b, _c) = montaje
    _cambiar_partida(repo, b)
    _juntar(fabrica, a, [b])
    _en_la_fila_de(fabrica, a, tipo_hora="extra", horas=1.0, hora_ide=2)
    res = repo.undo_last(actor=ACTOR)
    assert (res["lineas_separadas"], res["omitidos"]) == (1, 0)
    assert _reg(fabrica, b) is not None

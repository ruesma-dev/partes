# tests/test_f089_rutas.py
"""F-089 · R16-R19, R26: sv4 pide el recalculo donde hoy no lo pide.

Para que sv3 junte lo guardado tras cualquier cambio (D1 a), las rutas que
cambian partida, codigo de hora, tipo u horas de una linea piden un
recalculo SUELTO (sin seguimiento, DA3); las que cambian la obra, crean
lineas o restauran de la papelera piden uno con seguimiento (el parte
queda «recalculando» y sus ediciones dan 409, F-043). Las rutas que ya lo
pedian no cambian.

Sin red: repositorio real sobre SQLite, una cola doble y el cliente de
Sigrid con la red sustituida. Datos sinteticos.
"""
from __future__ import annotations

import pytest
from config.settings import Settings
from fastapi.testclient import TestClient
from infrastructure.database.orm_models import (
    ParteDocumentOrm,
    ParteRegistroOrm,
)
from infrastructure.database.parte_repository import ParteReviewRepository
from infrastructure.persistencia import recalculo_publisher as rp
from interface_adapters.web import app as app_mod
from interface_adapters.web.app import build_app
from tests.dobles import FabricaSesionSqlite, sembrar_parte
from tests.test_f042_recalculo_fecha import ColaFake
from tests.test_f085_conversion import IDE, SigridConCi

ACTOR = "revisora@ejemplo.es"
CABECERA = {"X-MS-CLIENT-PRINCIPAL-NAME": ACTOR}


# ============================== montaje ================================ #

@pytest.fixture
def portal(monkeypatch):
    for clave in ("PG_PASSWORD", "PG_ADMIN_PASSWORD"):
        monkeypatch.setenv(clave, "irrelevante-en-tests")
    monkeypatch.setenv("DEFAULT_REVIEWER", "ana")
    monkeypatch.delenv("INCIDENCIAS_PATH", raising=False)
    monkeypatch.delenv("COLA_PERSISTENCIA", raising=False)

    def montar(sembrar=None, *, con_sigrid=False, cola=None,
               sin_cola=False):
        if con_sigrid:
            monkeypatch.setenv("SIGRID_API_BASE_URL", "http://sigrid.invalid")
            monkeypatch.setenv("SIGRID_API_FUNCTION_KEY", "clave-de-prueba")
            monkeypatch.setenv("SIGRID_API_DATABASE", "ruesma_rep")
            monkeypatch.setattr(app_mod, "SigridLookupClient", SigridConCi)
        else:
            for clave in ("SIGRID_API_BASE_URL", "SIGRID_API_FUNCTION_KEY"):
                monkeypatch.delenv(clave, raising=False)
        fabrica = FabricaSesionSqlite()
        ids = (sembrar or _dos_partes)(fabrica)
        cola = None if sin_cola else (cola or ColaFake())
        app = build_app(Settings(_env_file=None),
                        repository=ParteReviewRepository(fabrica),
                        cola_cliente=cola)
        return TestClient(app), fabrica, ids, cola

    return montar


def _dos_partes(fabrica) -> list[int]:
    """doc-a (obra 10) con dos lineas y doc-b (obra 20) con una."""
    return (sembrar_parte(fabrica, [{"horas": 4.0}, {"horas": 4.0}],
                          document_id="doc-a")
            + sembrar_parte(fabrica, [{"horas": 8.0}], document_id="doc-b",
                            obra_ide=20, obra_codigo="0200"))


def _mensajes(cola) -> list[dict]:
    return [p for _q, p in cola.enviados]


def _pedido(fabrica, doc: str) -> str | None:
    with fabrica.create_session() as s:
        return s.get(ParteDocumentOrm, doc).recalculo_pedido_id


def _fila(fabrica, rid: int) -> ParteRegistroOrm | None:
    with fabrica.create_session() as s:
        reg = s.get(ParteRegistroOrm, rid)
        if reg is not None:
            s.expunge(reg)
        return reg


# --------------------------- las peticiones ----------------------------- #

def _partida(cliente, rid):
    return cliente.patch(f"/api/registros/{rid}/partida", headers=CABECERA,
                         json={"partida_ide": 7, "partida_cod": "01.01",
                               "partida_res": "UNO", "partida_capitulo": "CI"})


def _editar(cliente, rid):
    return cliente.patch(f"/api/registros/{rid}", headers=CABECERA,
                         json={"horas": 3.0, "tipo_hora": "normal"})


def _obra(cliente, doc="doc-a"):
    return cliente.patch(f"/api/partes/{doc}/obra", headers=CABECERA,
                         json={"codigo": "0300", "ide": 30,
                               "nombre": "Obra Tres"})


def _nuevo(cliente, dias=("2026-03-03",)):
    return cliente.post("/api/partes/nuevo", headers=CABECERA, json={
        "obra_ide": 10, "obra_codigo": "0100", "obra_nombre": "Obra Uno",
        "empleado_ide": None, "empleado_codigo": None,
        "empleado_nombre": "Otra Persona", "empleado_dni": "00000002W",
        "empleado_reside": None, "categoria": None, "dias": list(dias),
        "horas_ordinaria": "8", "horas_extra": "0", "partida_ide": None,
        "partida_cod": None, "partida_res": None, "partida_capitulo": None})


def _extra(cliente, rid):
    return cliente.post(f"/api/registros/{rid}/extra", headers=CABECERA,
                        json={"horas": 1.5})


def _a_papelera_linea(fabrica, rid) -> None:
    with fabrica.create_session() as s:
        s.get(ParteRegistroOrm, rid).deleted_at_utc = "2026-03-02T09:00"
        s.commit()


def _a_papelera_parte(fabrica, doc) -> None:
    with fabrica.create_session() as s:
        d = s.get(ParteDocumentOrm, doc)
        d.is_active = False
        d.deleted_at_utc = "2026-03-02T09:00"
        s.commit()


# ============== R16 · recalculo suelto (sin seguimiento) ================ #

def test_f089_r16_partida_a_mano_pide_recalculo_suelto(portal) -> None:
    cliente, fabrica, ids, cola = portal()
    r = _partida(cliente, ids[1])
    assert r.status_code == 200, r.text
    assert r.json()["recalculo"] == "pedido"
    (m,) = _mensajes(cola)
    assert (m["motivo"], m["document_id"], m["solicitado_por"]) == (
        rp.MOTIVO_CAMBIO_PARTIDA, "doc-a", ACTOR)
    assert _pedido(fabrica, "doc-a") is None      # DA3: sin seguimiento


def test_f089_r16_editar_linea_pide_recalculo_suelto(portal) -> None:
    cliente, fabrica, ids, cola = portal()
    r = _editar(cliente, ids[2])
    assert r.status_code == 200 and r.json()["recalculo"] == "pedido"
    assert r.json()["ok"] is True and r.json()["registro_id"] == ids[2]
    (m,) = _mensajes(cola)
    assert (m["motivo"], m["document_id"]) == (rp.MOTIVO_EDICION_LINEA,
                                               "doc-b")
    assert _pedido(fabrica, "doc-b") is None


def test_f089_r16_codigo_de_hora_sin_cambio_de_clase_suelto(portal) -> None:
    cliente, fabrica, ids, cola = portal(con_sigrid=True)
    r = cliente.patch(f"/api/registros/{ids[0]}/hora", headers=CABECERA,
                      json={"hora_ide": IDE["HEOF"]})
    assert r.status_code == 200, r.text
    assert r.json()["clase_cambiada"] is False
    assert r.json()["recalculo"] == "pedido"
    (m,) = _mensajes(cola)
    assert (m["motivo"], m["document_id"]) == (rp.MOTIVO_CAMBIO_CODIGO_HORA,
                                               "doc-a")
    assert _pedido(fabrica, "doc-a") is None


def test_f089_r16_r26_suelto_no_bloquea_la_siguiente_edicion(portal) -> None:
    cliente, _f, ids, _cola = portal()
    assert _partida(cliente, ids[0]).status_code == 200
    assert _partida(cliente, ids[1]).status_code == 200
    assert _editar(cliente, ids[0]).status_code == 200


# =========== R17 · recalculo con seguimiento de los tocados ============= #

def test_f089_r17_cambio_de_obra_pide_recalculo_seguido(portal) -> None:
    cliente, fabrica, _ids, cola = portal()
    r = _obra(cliente)
    assert r.status_code == 200, r.text
    assert r.json()["recalculo"] == "pedido"
    (m,) = _mensajes(cola)
    assert (m["motivo"], m["document_id"], m["solicitado_por"]) == (
        rp.MOTIVO_CAMBIO_OBRA, "doc-a", ACTOR)
    assert _pedido(fabrica, "doc-a") is not None
    assert _pedido(fabrica, "doc-b") is None


def test_f089_r17_alta_manual_un_recalculo_compartido(portal) -> None:
    cliente, fabrica, _ids, cola = portal()
    r = _nuevo(cliente, dias=("2026-03-02", "2026-03-04"))
    assert r.status_code == 200 and r.json()["ok"], r.text
    cuerpo = r.json()
    assert cuerpo["recalculo"] == "pedido"
    docs = cuerpo["document_ids"]
    assert len(docs) == 2 and docs[0] == "doc-a"     # reutiliza el del dia
    (m,) = _mensajes(cola)
    assert (m["motivo"], m["document_id"]) == (rp.MOTIVO_ALTA_MANUAL, docs[0])
    pedidos = {_pedido(fabrica, d) for d in docs}
    assert len(pedidos) == 1 and None not in pedidos


def test_f089_r17_alta_manual_fallida_no_pide(portal) -> None:
    cliente, _f, _ids, cola = portal()
    r = _nuevo(cliente, dias=("no-es-fecha",))
    assert r.status_code == 400
    assert _mensajes(cola) == []


def test_f089_r17_extra_de_la_matriz_pide_recalculo_seguido(portal) -> None:
    cliente, fabrica, ids, cola = portal()
    r = _extra(cliente, ids[2])
    assert r.status_code == 200 and r.json()["ok"], r.text
    assert r.json()["recalculo"] == "pedido"
    (m,) = _mensajes(cola)
    assert (m["motivo"], m["document_id"]) == (rp.MOTIVO_NUEVA_EXTRA, "doc-b")
    assert _pedido(fabrica, "doc-b") is not None


def test_f089_r17_restaurar_linea_pide_recalculo_seguido(portal) -> None:
    def sembrar(fabrica):
        ids = _dos_partes(fabrica)
        _a_papelera_linea(fabrica, ids[1])
        return ids
    cliente, fabrica, ids, cola = portal(sembrar)
    r = cliente.post(f"/api/registro/{ids[1]}/restore", headers=CABECERA)
    assert r.json() == {"ok": True, "recalculo": "pedido"}
    (m,) = _mensajes(cola)
    assert (m["motivo"], m["document_id"]) == (rp.MOTIVO_RESTAURAR_PAPELERA,
                                               "doc-a")
    assert _pedido(fabrica, "doc-a") is not None


def test_f089_r17_restaurar_parte_pide_recalculo_seguido(portal) -> None:
    def sembrar(fabrica):
        ids = _dos_partes(fabrica)
        _a_papelera_parte(fabrica, "doc-b")
        return ids
    cliente, fabrica, _ids, cola = portal(sembrar)
    r = cliente.post("/api/documento/doc-b/restore", headers=CABECERA)
    assert r.json() == {"ok": True, "recalculo": "pedido"}
    (m,) = _mensajes(cola)
    assert (m["motivo"], m["document_id"]) == (rp.MOTIVO_RESTAURAR_PAPELERA,
                                               "doc-b")
    assert _pedido(fabrica, "doc-b") is not None


def test_f089_r17_restaurar_lo_que_no_existe_no_pide(portal) -> None:
    cliente, _f, _ids, cola = portal()
    assert cliente.post("/api/registro/999999/restore").json() == {
        "ok": False, "recalculo": None}
    assert cliente.post("/api/documento/no-existe/restore").json() == {
        "ok": False, "recalculo": None}
    assert _mensajes(cola) == []


# ===================== R18 · cola caida o sin cola ====================== #

PETICIONES = {
    "partida": lambda c, ids: _partida(c, ids[0]),
    "editar": lambda c, ids: _editar(c, ids[0]),
    "obra": lambda c, ids: _obra(c),
    "nuevo": lambda c, ids: _nuevo(c),
    "extra": lambda c, ids: _extra(c, ids[2]),
}


@pytest.mark.parametrize("ruta", sorted(PETICIONES))
def test_f089_r18_cola_caida_lo_guardado_se_queda(portal, ruta) -> None:
    cliente, fabrica, ids, _cola = portal(
        cola=ColaFake(error=RuntimeError("cola caida")))
    with fabrica.create_session() as s:
        antes = s.query(ParteRegistroOrm).count()
    r = PETICIONES[ruta](cliente, ids)
    assert r.status_code == 200, r.text
    assert r.json()["recalculo"] == "fallo"
    # Lo guardado no se deshace y el parte no queda en espera.
    with fabrica.create_session() as s:
        despues = s.query(ParteRegistroOrm).count()
        assert all(d.recalculo_pedido_id is None
                   for d in s.query(ParteDocumentOrm))
    if ruta in ("nuevo", "extra"):
        assert despues == antes + 1
    elif ruta == "partida":
        assert _fila(fabrica, ids[0]).partida_ide == 7
    elif ruta == "editar":
        assert _fila(fabrica, ids[0]).horas == 3.0
    else:
        with fabrica.create_session() as s:
            assert s.get(ParteDocumentOrm, "doc-a").obra_codigo == "0300"


@pytest.mark.parametrize("ruta", sorted(PETICIONES))
def test_f089_r18_sin_cola(portal, ruta) -> None:
    cliente, _f, ids, _cola = portal(sin_cola=True)
    r = PETICIONES[ruta](cliente, ids)
    assert r.status_code == 200, r.text
    assert r.json()["recalculo"] == "sin_cola"


@pytest.mark.parametrize("ruta", ["partida", "editar", "extra"])
def test_f089_r18_linea_inexistente_404_sin_pedir(portal, ruta) -> None:
    cliente, _f, _ids, cola = portal()
    r = PETICIONES[ruta](cliente, [999_999, 999_999, 999_999])
    assert r.status_code == 404
    assert _mensajes(cola) == []


def test_f089_r18_obra_de_parte_inexistente_no_pide(portal) -> None:
    """Hoy esa ruta responde 200 para un parte que no existe (el
    repositorio devuelve False y la ruta mira None): F-089 no lo cambia,
    solo no pide recalculo."""
    cliente, _f, _ids, cola = portal()
    r = _obra(cliente, doc="no-existe")
    assert r.json().get("recalculo") is None
    assert _mensajes(cola) == []


# ================ R19 · las que ya pedian no cambian ==================== #

def test_f089_r19_fecha_sigue_pidiendo_lo_de_siempre(portal) -> None:
    cliente, fabrica, _ids, cola = portal()
    r = cliente.patch("/api/partes/doc-a/fecha", headers=CABECERA,
                      json={"fecha": "2026-03-05"})
    assert r.status_code == 200, r.text
    (m,) = _mensajes(cola)
    assert (m["motivo"], m["document_id"]) == (rp.MOTIVO_CAMBIO_FECHA,
                                               "doc-a")


def test_f089_r19_codigo_de_hora_con_cambio_de_clase_sigue_f085(portal
                                                                ) -> None:
    cliente, fabrica, ids, cola = portal(con_sigrid=True)
    r = cliente.patch(f"/api/registros/{ids[0]}/hora", headers=CABECERA,
                      json={"hora_ide": IDE["CIA"]})
    assert r.status_code == 200 and r.json()["clase_cambiada"] is True
    (m,) = _mensajes(cola)
    assert m["motivo"] == rp.MOTIVO_CODIGO_INCIDENCIA
    assert _pedido(fabrica, "doc-a") is not None


# ============ R26 · tras una ruta seguida, el parte espera ============== #

@pytest.mark.parametrize("ruta", ["obra", "extra"])
def test_f089_r26_tras_r17_las_ediciones_dan_409(portal, ruta) -> None:
    cliente, fabrica, ids, _cola = portal()
    assert PETICIONES[ruta](cliente, ids).status_code == 200
    doc = "doc-a" if ruta == "obra" else "doc-b"
    rid = ids[0] if ruta == "obra" else ids[2]
    antes = _fila(fabrica, rid).horas
    r = _editar(cliente, rid)
    assert r.status_code == 409, r.text
    assert _fila(fabrica, rid).horas == antes
    assert _pedido(fabrica, doc) is not None


def test_f089_r26_tras_restaurar_las_ediciones_dan_409(portal) -> None:
    def sembrar(fabrica):
        ids = _dos_partes(fabrica)
        _a_papelera_linea(fabrica, ids[1])
        return ids
    cliente, fabrica, ids, _cola = portal(sembrar)
    assert cliente.post(f"/api/registro/{ids[1]}/restore").json()["ok"]
    assert _editar(cliente, ids[0]).status_code == 409
    assert _partida(cliente, ids[1]).status_code == 409
    assert _fila(fabrica, ids[0]).horas == 4.0


def test_f089_r26_tras_nuevo_las_ediciones_del_parte_dan_409(portal) -> None:
    cliente, fabrica, ids, _cola = portal()
    assert _nuevo(cliente, dias=("2026-03-02",)).json()["ok"]
    assert _editar(cliente, ids[0]).status_code == 409
    assert _editar(cliente, ids[2]).status_code == 200   # otro parte

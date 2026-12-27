# tests/test_f096_caso_real.py
"""F-096 · R12, el caso real (reparto 3: 0678 del 18-11 y una linea de la
0721 a la papelera el 2026-12-17), sin pasada de sv3.

Grupo sintetico: base de la 0678 `omitido` 8 h y su extra automatica
`registrado` 2 h (cambios 8 -> 4 y 2 -> 6) y una linea libre de la 0721
con 9 h. Antes de borrar, el reparto `pendiente` bloquea el dia (se
comprueba para que el test no sea vacio); al mandar la libre a la
papelera, al momento: el reparto queda `obsoleto`; el preflight de aprobar
la 0678 no trae `repartos` ni la excluye por `reparto_pendiente`; aprobar
el parte de la 0678 no lo rechaza la R36 de F-046; las vistas no la
marcan; y un «Aplicar» con el id viejo da 409 sin llamar a sv5.

Repositorio real sobre SQLite (`dobles.py`) y dobles de sv5 y del
publicador del recalculo. Datos sinteticos: sin nombres ni DNIs.
"""
from __future__ import annotations

import json

import pytest
from dobles import FabricaSesionSqlite, sembrar_parte
from fastapi.testclient import TestClient

from application.services.reparto_aviso import RepartoPendienteError
from config.settings import Settings
from infrastructure.database.orm_models import (
    ParteRegistroOrm,
    RepartoPendienteOrm,
)
from infrastructure.database.parte_repository import ParteReviewRepository
from interface_adapters.web.app import build_app

FECHA = 20261118
RECURSO = 501
ACTOR = "local:revisor"
SINTETICO = {"empleado_nombre": "trabajador-sintetico",
             "empleado_dni": "DNI-SINTETICO", "fecha": "2026-11-18"}


@pytest.fixture(autouse=True)
def entorno(monkeypatch):
    for clave, valor in {
        "PG_PASSWORD": "irrelevante-en-tests",
        "PG_ADMIN_PASSWORD": "irrelevante-en-tests",
        "DEFAULT_REVIEWER": "revisor",
        "TRANSFER_BASE_URL": "http://sv5.interno",
    }.items():
        monkeypatch.setenv(clave, valor)
    return monkeypatch


class Sv5Fake:
    def __init__(self):
        self.ejecutadas: list[dict] = []
        self.preflights: list[dict] = []
        self.reajustes: list[dict] = []
        self.comprobaciones: list[dict] = []

    def ejecutar(self, payload):
        self.ejecutadas.append(payload)
        return {"ok": True, "escritas": [], "omitidas": [],
                "ya_registradas": []}

    def preflight(self, payload):
        self.preflights.append(payload)
        return {"ok": True, "conflictos": [], "acciones": []}

    def reajuste_ejecutar(self, payload):
        self.reajustes.append(payload)
        return {"ok": True, "ya_aplicada": False, "veredictos": [],
                "lineas": []}

    def reajuste_comprobar(self, payload, *, timeout_s=None):
        self.comprobaciones.append(payload)
        return {"ok": True, "veredictos": [
            {"registro_id": l["registro_id"], "editable": True,
             "ya_aplicada": False, "motivo": None}
            for l in payload["lineas"]]}


class RecalculoFake:
    def __init__(self):
        self.pedidos: list[tuple] = []

    def pedir(self, *, document_id, motivo, solicitado_por):
        self.pedidos.append((document_id, motivo, solicitado_por))


def _caso_real():
    fabrica = FabricaSesionSqlite()
    base, extra = sembrar_parte(
        fabrica, [{"estado": "omitido", "horas": 8.0},
                  {"estado": "registrado", "horas": 2.0, "tipo": "extra"}],
        document_id="doc-0678", obra_ide=678, obra_codigo="0678",
        **SINTETICO)
    with fabrica.create_session() as s:
        s.get(ParteRegistroOrm, extra).extra_auto = True
        s.commit()
    (libre,) = sembrar_parte(fabrica, [{"horas": 9.0}],
                             document_id="doc-0721", obra_ide=721,
                             obra_codigo="0721", **SINTETICO)
    cambio = {"obra_codigo": "0678", "obra_ide": 678,
              "document_id": "doc-0678"}
    datos = {
        "ids_grupo": [base, extra, libre],
        "cambios": [
            dict(cambio, registro_id=base, base_registro_id=base,
                 tipo="ordinaria", antes=8.0, despues=4.0,
                 sigrid_estado="omitido"),
            dict(cambio, registro_id=extra, base_registro_id=base,
                 tipo="extra", antes=2.0, despues=6.0,
                 sigrid_estado="registrado")],
        "foto": {str(base): {"horas": 8.0, "tipo_hora": "normal",
                             "sigrid_estado": "omitido"},
                 str(extra): {"horas": 2.0, "tipo_hora": "extra",
                              "sigrid_estado": "registrado"},
                 str(libre): {"horas": 9.0, "tipo_hora": "normal",
                              "sigrid_estado": None}}}
    with fabrica.create_session() as s:
        fila = RepartoPendienteOrm(
            recurso_ide=RECURSO, fecha_int=FECHA, estado="pendiente",
            firma="f" * 64, cambios=json.dumps(datos),
            creado_at_utc="2026-12-16T11:00:00+00:00",
            actualizado_at_utc="2026-12-16T11:00:00+00:00")
        s.add(fila)
        s.commit()
        rid = fila.id
    sv5 = Sv5Fake()
    recalculo = RecalculoFake()
    repo = ParteReviewRepository(fabrica)
    cliente = TestClient(build_app(
        Settings(_env_file=None), repository=repo, transfer_client=sv5,
        recalculo_publisher=recalculo))
    return fabrica, repo, cliente, sv5, recalculo, rid, (base, extra, libre)


def test_f096_r12_caso_real_sin_pasada_de_sv3():
    fabrica, repo, cliente, sv5, recalculo, rid, (base, extra, libre) = (
        _caso_real())

    # Antes: el reparto vivo bloquea el dia (lo que se vio en produccion).
    antes = cliente.post("/api/aprobar/preflight",
                         json={"registro_ids": [base]}).json()
    assert [b["id"] for b in antes["repartos"]] == [rid]
    assert repo.registros_con_reparto([base, extra, libre]) == {
        base, extra, libre}
    with pytest.raises(RepartoPendienteError):
        repo.approve_document(document_id="doc-0678", approved_by=ACTOR)

    # La libre de la 0721, a la papelera.
    r = cliente.post(f"/api/registro/{libre}/delete")
    assert r.status_code == 200, r.text
    assert r.json()["repartos_anulados"] == [rid]

    # Al momento, sin pasada de sv3:
    with fabrica.create_session() as s:
        fila = s.get(RepartoPendienteOrm, rid)
        assert fila.estado == "obsoleto"
        assert json.loads(fila.resultado)["anulado"]["registro_ids"] == [
            libre]
    despues = cliente.post("/api/aprobar/preflight",
                           json={"registro_ids": [base]}).json()
    assert "repartos" not in despues
    assert "reparto_pendiente" not in despues.get("excluidas", {})
    datos = repo.lineas_para_registro([base])
    assert "reparto_pendiente" not in datos["excluidas"]
    assert repo.registros_con_reparto([base, extra]) == set()
    assert repo.approve_document(document_id="doc-0678",
                                 approved_by=ACTOR) is True

    # «Aplicar» con el id viejo: 409 y sv5 sin llamar.
    comprobaciones = len(sv5.comprobaciones)
    r = cliente.post("/api/aprobar/ejecutar", json={
        "registro_ids": [base],
        "repartos": [{"id": rid, "decision": "aplicar"}]})
    assert r.status_code == 409
    assert sv5.reajustes == [] and sv5.ejecutadas == []
    assert len(sv5.comprobaciones) == comprobaciones
    # El recalculo lo pidio el borrado (la 0678 conserva lineas del dia).
    assert recalculo.pedidos == [("doc-0678", "anula_reparto", ACTOR)]


def test_f096_r12_iniciar_con_el_id_viejo_es_409_en_el_repositorio():
    from application.services.reparto_aviso import RepartoCambiadoError
    _f, repo, cliente, sv5, _r, rid, (_b, _e, libre) = _caso_real()
    cliente.post(f"/api/registro/{libre}/delete")
    with pytest.raises(RepartoCambiadoError, match="obsoleto"):
        repo.iniciar_aplicacion(rid, actor=ACTOR)
    assert sv5.reajustes == []

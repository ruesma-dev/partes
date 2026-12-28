# tests/test_f096_aplicar.py
"""F-096 · «Aplicar» en una transaccion bloqueada y con la foto (R15-R18).

  - R15: `iniciar_aplicacion` hace en UNA sesion y un solo `commit`, con
    los partes del grupo bloqueados ANTES de comprobar, las comprobaciones
    de F-046, la foto, la de partes en espera, el CAS y las reservas.
  - R16: con `foto`, una linea que cambio (horas, tipo, estado en Sigrid)
    o que falta da 409 «la linea N cambio desde la propuesta: espera al
    recalculo» sin tocar nada ni llamar a sv5.
  - R17: sin `foto` (los repartos anteriores a F-096), WARNING y F-046.
  - R18: borrar y «Aplicar» sobre el mismo grupo, en cualquier orden:
    o la linea en la papelera, el reparto `obsoleto` y sv5 sin llamar; o
    el reparto `aplicando` y el borrado rechazado. La serializacion real
    (PostgreSQL) es la MANUAL M2 (`test_f096_carrera_pg.py`); aqui, con
    espias del bloqueo.

Repositorio real sobre SQLite (`dobles.py`) y dobles de sv5 y del
publicador del recalculo. Datos sinteticos: sin nombres ni DNIs.
"""
from __future__ import annotations

import json
import logging

import pytest
from dobles import FabricaSesionSqlite, sembrar_parte
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from application.services.reparto_aviso import (
    MOTIVO_BORRAR_APLICANDO,
    RepartoCambiadoError,
    RepartoEnCursoError,
)
from config.settings import Settings
from infrastructure.database.orm_models import (
    ParteDocumentOrm,
    ParteRegistroOrm,
    RepartoPendienteOrm,
)
from infrastructure.database.parte_repository import ParteReviewRepository
from interface_adapters.web.app import build_app

FECHA = 20260302
RECURSO = 501
ACTOR = "local:revisor"
SINTETICO = {"empleado_nombre": "trabajador-sintetico",
             "empleado_dni": "DNI-SINTETICO"}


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


def _marcar(fabrica, rid, **campos):
    with fabrica.create_session() as s:
        reg = s.get(ParteRegistroOrm, rid)
        for k, v in campos.items():
            setattr(reg, k, v)
        s.commit()


def _cambio(rid, base, tipo, antes, despues):
    return {"registro_id": rid, "base_registro_id": base, "tipo": tipo,
            "antes": antes, "despues": despues,
            "sigrid_estado": "registrado", "obra_codigo": "0678",
            "obra_ide": 678, "document_id": "doc-678"}


def _foto(base, extra, libre, **cambios):
    foto = {str(base): {"horas": 8.0, "tipo_hora": "normal",
                        "sigrid_estado": "registrado"},
            str(extra): {"horas": -4.0, "tipo_hora": "extra",
                         "sigrid_estado": "registrado"},
            str(libre): {"horas": 5.5, "tipo_hora": "normal",
                         "sigrid_estado": None}}
    for rid, c in cambios.items():
        foto[rid].update(c)
    return foto


def _montar(*, con_foto=True, estado="pendiente"):
    """0678 registrada 8 + (-4) y 0704 libre con el ideal 5,5 + 2,5 que
    dejo sv3 (la extra automatica de lo libre no esta en `ids_grupo`)."""
    fabrica = FabricaSesionSqlite()
    base, extra = sembrar_parte(
        fabrica, [{"estado": "registrado", "horas": 8.0},
                  {"estado": "registrado", "horas": -4.0, "tipo": "extra"}],
        document_id="doc-678", obra_ide=678, obra_codigo="0678",
        **SINTETICO)
    libre, libre_extra = sembrar_parte(
        fabrica, [{"horas": 5.5}, {"horas": 2.5, "tipo": "extra"}],
        document_id="doc-704", obra_ide=704, obra_codigo="0704",
        **SINTETICO)
    _marcar(fabrica, extra, extra_auto=True)
    _marcar(fabrica, libre_extra, extra_auto=True)
    datos = {"ids_grupo": [base, extra, libre],
             "cambios": [_cambio(base, base, "ordinaria", 8.0, 2.5),
                         _cambio(extra, base, "extra", -4.0, 1.5)]}
    if con_foto:
        datos["foto"] = _foto(base, extra, libre)
    with fabrica.create_session() as s:
        fila = RepartoPendienteOrm(
            recurso_ide=RECURSO, fecha_int=FECHA, estado=estado,
            firma="f" * 64, cambios=json.dumps(datos),
            creado_at_utc="x", actualizado_at_utc="x")
        s.add(fila)
        s.commit()
        rid = fila.id
    return fabrica, ParteReviewRepository(fabrica), rid, (base, extra,
                                                          libre, libre_extra)


def _fila(fabrica, rid) -> RepartoPendienteOrm:
    with fabrica.create_session() as s:
        return s.get(RepartoPendienteOrm, rid)


# ----------------------------------- R15 ----------------------------------- #

def test_f096_r15_una_sola_sesion_y_un_solo_commit(monkeypatch):
    fabrica, repo, rid, _ids = _montar()
    sesiones: list = []
    commits: list = []
    crear = fabrica.create_session

    def _contar_sesion():
        sesiones.append(1)
        return crear()

    commit = Session.commit

    def _contar_commit(self):
        commits.append(1)
        return commit(self)

    monkeypatch.setattr(fabrica, "create_session", _contar_sesion)
    monkeypatch.setattr(Session, "commit", _contar_commit)
    fila = repo.iniciar_aplicacion(rid, actor=ACTOR)
    assert fila["estado"] == "aplicando"
    assert (len(sesiones), len(commits)) == (1, 1)


def test_f096_r15_bloquea_los_partes_del_grupo_antes_de_comprobar(
        monkeypatch):
    fabrica, repo, rid, (base, extra, libre, libre_extra) = _montar()
    bloqueos: list[list[str]] = []
    original = ParteReviewRepository._bloquear_documentos

    def espia(self, session, ids):
        docs = original(self, session, ids)
        bloqueos.append([d.id for d in docs])
        return docs

    monkeypatch.setattr(ParteReviewRepository, "_bloquear_documentos", espia)
    repo.iniciar_aplicacion(rid, actor=ACTOR)
    assert bloqueos == [["doc-678", "doc-704"]]


def test_f096_r15_bloquea_tambien_el_parte_de_ids_grupo_ya_fuera(
        monkeypatch):
    """Una linea de `ids_grupo` que ya no esta activa tambien bloquea su
    parte: el borrado concurrente de ese parte espera (R18)."""
    fabrica = FabricaSesionSqlite()
    (base,) = sembrar_parte(fabrica, [{"estado": "registrado", "horas": 8.0}],
                            document_id="doc-678", obra_ide=678, **SINTETICO)
    (fuera,) = sembrar_parte(fabrica, [{"horas": 4.0}],
                             document_id="doc-721", obra_ide=721,
                             doc_en_papelera=True, **SINTETICO)
    with fabrica.create_session() as s:
        s.add(RepartoPendienteOrm(
            recurso_ide=RECURSO, fecha_int=FECHA, estado="pendiente",
            firma="f" * 64, cambios=json.dumps({
                "ids_grupo": [base, fuera],
                "cambios": [_cambio(base, base, "ordinaria", 8.0, 6.0)]}),
            creado_at_utc="x", actualizado_at_utc="x"))
        s.commit()
    bloqueos: list[list[str]] = []
    original = ParteReviewRepository._bloquear_documentos

    def espia(self, session, ids):
        docs = original(self, session, ids)
        bloqueos.append([d.id for d in docs])
        return docs

    monkeypatch.setattr(ParteReviewRepository, "_bloquear_documentos", espia)
    repo = ParteReviewRepository(fabrica)
    with pytest.raises(RepartoCambiadoError, match="faltan lineas"):
        repo.iniciar_aplicacion(1, actor=ACTOR)
    assert bloqueos == [["doc-678", "doc-721"]]


def test_f096_r15_lo_escrito_mientras_se_esperaba_el_bloqueo_cuenta(
        monkeypatch):
    """R18, orden «borrar primero»: el borrado confirma mientras «Aplicar»
    espera el bloqueo; lo que se compruebe despues ya lo ve."""
    fabrica, repo, rid, (_b, _e, libre, _le) = _montar()
    original = ParteReviewRepository._bloquear_documentos

    def borrado_concurrente(self, session, ids):
        # Sin sincronizar el mapa de identidad: como una transaccion ajena,
        # el reparto ya cargado en la sesion sigue `pendiente` hasta que
        # «Aplicar» lo relee tras el bloqueo (revision de F-096, RM7 m5).
        docs = original(self, session, ids)
        session.execute(update(ParteRegistroOrm)
                        .where(ParteRegistroOrm.id == libre)
                        .values(deleted_at_utc="2026-12-17T08:54Z")
                        .execution_options(synchronize_session=False))
        session.execute(update(RepartoPendienteOrm)
                        .where(RepartoPendienteOrm.id == rid)
                        .values(estado="obsoleto")
                        .execution_options(synchronize_session=False))
        return docs

    monkeypatch.setattr(ParteReviewRepository, "_bloquear_documentos",
                        borrado_concurrente)
    with pytest.raises(RepartoCambiadoError, match="ya no esta pendiente"):
        repo.iniciar_aplicacion(rid, actor=ACTOR)
    monkeypatch.undo()
    # «Aplicar» no escribio nada (la escritura simulada va en su misma
    # sesion y se deshace con ella).
    fila = _fila(fabrica, rid)
    assert (fila.estado, fila.decision) == ("pendiente", None)


def test_f096_r15_aplicar_doble_reutiliza_las_reservas_del_primero(
        monkeypatch):
    """R15 y R34, doble clic: el primer «Aplicar» confirma `aplicando` con
    sus reservas mientras el segundo espera el bloqueo; el segundo relee el
    reparto y reutiliza esas reservas, sin reservar ids nuevos (si no,
    sv5 recibiria dos ids distintos para la misma extra nueva)."""
    fabrica, repo, rid, (base, _e, _l, _le) = _montar()
    with fabrica.create_session() as s:
        fila = s.get(RepartoPendienteOrm, rid)
        datos = json.loads(fila.cambios)
        nueva = _cambio(None, base, "extra", 0.0, 3.0)
        nueva["codigo_hora_extra"] = "HE"
        datos["cambios"].append(nueva)
        fila.cambios = json.dumps(datos)
        s.commit()
    reservas_del_primero = {str(base): 9001}
    original = ParteReviewRepository._bloquear_documentos

    def primer_aplicar(self, session, ids):
        docs = original(self, session, ids)
        session.execute(update(RepartoPendienteOrm)
                        .where(RepartoPendienteOrm.id == rid)
                        .values(estado="aplicando", decision="aplicar",
                                resultado=json.dumps(
                                    {"reservas": reservas_del_primero}))
                        .execution_options(synchronize_session=False))
        return docs

    monkeypatch.setattr(ParteReviewRepository, "_bloquear_documentos",
                        primer_aplicar)
    repo.iniciar_aplicacion(rid, actor=ACTOR)
    monkeypatch.undo()
    fila = _fila(fabrica, rid)
    assert fila.estado == "aplicando"
    assert json.loads(fila.resultado)["reservas"] == reservas_del_primero


def test_f096_r15_espera_con_los_partes_ya_bloqueados():
    fabrica, repo, rid, _ids = _montar()
    from datetime import datetime, timezone
    with fabrica.create_session() as s:
        doc = s.get(ParteDocumentOrm, "doc-704")
        doc.recalculo_pedido_id = "p-1"
        doc.recalculo_pedido_at_utc = datetime.now(timezone.utc).isoformat()
        s.commit()
    with pytest.raises(RepartoCambiadoError, match="recalcul"):
        repo.iniciar_aplicacion(rid, actor=ACTOR)
    assert _fila(fabrica, rid).estado == "pendiente"


# ----------------------------------- R16 ----------------------------------- #

@pytest.mark.parametrize("cambio", [
    {"horas": 6.0}, {"tipo_hora": "extra"}, {"sigrid_estado": "registrado"},
])
def test_f096_r16_foto_distinta_es_409_sin_tocar_nada(cambio):
    fabrica, repo, rid, (_b, _e, libre, _le) = _montar()
    _marcar(fabrica, libre, **cambio)
    with pytest.raises(RepartoCambiadoError) as exc:
        repo.iniciar_aplicacion(rid, actor=ACTOR)
    assert exc.value.motivo.startswith(
        f"la linea {libre} cambio desde la propuesta")
    assert exc.value.motivo.endswith("espera al recalculo")
    fila = _fila(fabrica, rid)
    assert (fila.estado, fila.decision, fila.resultado) == (
        "pendiente", None, None)


def test_f096_r16_dentro_de_la_tolerancia_aplica():
    fabrica, repo, rid, (_b, _e, libre, _le) = _montar()
    _marcar(fabrica, libre, horas=5.5 + 5e-7, sigrid_estado="")
    assert repo.iniciar_aplicacion(rid, actor=ACTOR)["estado"] == "aplicando"


def test_f096_r16_la_ruta_da_409_y_no_llama_a_sv5():
    fabrica, repo, rid, (_b, _e, libre, libre_extra) = _montar()
    _marcar(fabrica, libre, horas=6.0)
    cliente, sv5, recalculo = _portal(fabrica)
    r = cliente.post("/api/aprobar/ejecutar", json={
        "registro_ids": [libre, libre_extra],
        "repartos": [{"id": rid, "decision": "aplicar"}]})
    assert r.status_code == 409
    assert "cambio desde la propuesta" in r.json()["error"]
    assert sv5.reajustes == [] and sv5.ejecutadas == []
    assert _fila(fabrica, rid).estado == "pendiente"


# ----------------------------------- R17 ----------------------------------- #

def test_f096_r17_sin_foto_warning_y_lo_de_f046(caplog):
    fabrica, repo, rid, (_b, _e, libre, _le) = _montar(con_foto=False)
    _marcar(fabrica, libre, horas=6.0)     # la foto lo pararia; F-046, no
    with caplog.at_level(logging.WARNING):
        fila = repo.iniciar_aplicacion(rid, actor=ACTOR)
    assert fila["estado"] == "aplicando"
    avisos = [r.getMessage() for r in caplog.records
              if r.levelno == logging.WARNING]
    assert any(f"reparto {rid}" in m and "foto" in m for m in avisos)


def test_f096_r17_sin_foto_las_comprobaciones_de_f046_siguen():
    fabrica, repo, rid, (base, _e, _l, _le) = _montar(con_foto=False)
    _marcar(fabrica, base, horas=7.0)
    with pytest.raises(RepartoCambiadoError, match="cambio: tiene 7"):
        repo.iniciar_aplicacion(rid, actor=ACTOR)


# ----------------------------------- R18 ----------------------------------- #

def test_f096_r18_aplicar_primero_el_borrado_se_rechaza():
    fabrica, repo, rid, (_b, _e, libre, _le) = _montar()
    repo.iniciar_aplicacion(rid, actor=ACTOR)
    with pytest.raises(RepartoEnCursoError):
        repo.borrar_linea(registro_id=libre, by=ACTOR)
    assert _fila(fabrica, rid).estado == "aplicando"
    with fabrica.create_session() as s:
        assert s.get(ParteRegistroOrm, libre).deleted_at_utc is None


def test_f096_r18_borrar_primero_aplicar_da_409_sin_sv5():
    fabrica, repo, rid, (_b, _e, libre, libre_extra) = _montar()
    assert repo.borrar_linea(registro_id=libre, by=ACTOR)["ok"] is True
    cliente, sv5, _recalculo = _portal(fabrica)
    r = cliente.post("/api/aprobar/ejecutar", json={
        "registro_ids": [libre_extra],
        "repartos": [{"id": rid, "decision": "aplicar"}]})
    assert r.status_code == 409
    assert sv5.reajustes == []
    assert _fila(fabrica, rid).estado == "obsoleto"


def test_f096_r18_borrar_durante_la_llamada_a_sv5_se_rechaza():
    """Con sv5 en marcha (el reparto `aplicando`, el bloqueo ya suelto),
    el borrado de una linea del grupo se rechaza: nunca sv5 con una linea
    ya en la papelera."""
    fabrica, repo, rid, (_b, _e, libre, libre_extra) = _montar()
    rechazos: list = []

    class Sv5Borrando(Sv5Fake):
        def reajuste_ejecutar(self, payload):
            try:
                repo.borrar_linea(registro_id=libre, by=ACTOR)
            except RepartoEnCursoError as exc:
                rechazos.append(exc.motivo)
            return super().reajuste_ejecutar(payload)

    cliente, sv5, _recalculo = _portal(fabrica, sv5=Sv5Borrando())
    r = cliente.post("/api/aprobar/ejecutar", json={
        "registro_ids": [libre, libre_extra],
        "repartos": [{"id": rid, "decision": "aplicar"}]})
    assert r.status_code == 200, r.text
    assert rechazos == [MOTIVO_BORRAR_APLICANDO]
    assert _fila(fabrica, rid).estado == "aplicado"
    with fabrica.create_session() as s:
        assert s.get(ParteRegistroOrm, libre).deleted_at_utc is None


# ------------------------------- el portal ------------------------------- #

class Sv5Fake:
    def __init__(self):
        self.ejecutadas: list[dict] = []
        self.preflights: list[dict] = []
        self.reajustes: list[dict] = []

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
        return {"ok": True, "veredictos": [
            {"registro_id": l["registro_id"], "editable": True,
             "ya_aplicada": False, "motivo": None}
            for l in payload["lineas"]]}


class RecalculoFake:
    def __init__(self):
        self.pedidos: list[tuple] = []

    def pedir(self, *, document_id, motivo, solicitado_por):
        self.pedidos.append((document_id, motivo, solicitado_por))


def _portal(fabrica, *, sv5=None):
    sv5 = sv5 or Sv5Fake()
    recalculo = RecalculoFake()
    app = build_app(Settings(_env_file=None),
                    repository=ParteReviewRepository(fabrica),
                    transfer_client=sv5, recalculo_publisher=recalculo)
    return TestClient(app), sv5, recalculo

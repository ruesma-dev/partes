# tests/test_f096_huecos_campana.py
"""F-096 · huecos que destapo la campana de mutacion (T17).

Cada test mata un superviviente de `progress/mutacion_F-096.md`, o uno de
los candidatos que el muestreo dejo sin evaluar:

  - `diferencia_foto` con claves enteras y el texto exacto de las horas;
  - `AnulacionReparto` inmutable;
  - `_documentos_a_bloquear`: los partes de las lineas activas del dia que
    NO estan en `ids_grupo` (y solo esos), y el troceo por
    `LOTE_IDS_CONSULTA` sin perder el primer id;
  - borrar un parte que no existe;
  - «borrar obra» avisa del parte mixto UNA vez y con lo leido tras el
    bloqueo, y no mueve un parte que se congelo mientras esperaba.

Repositorio real sobre SQLite (`dobles.py`). Datos sinteticos: sin nombres
ni DNIs.
"""
from __future__ import annotations

import dataclasses
import logging

import pytest
from dobles import FabricaSesionSqlite, sembrar_parte
from sqlalchemy import update

import infrastructure.database.parte_repository as repo_mod
from application.services.reparto_aviso import diferencia_foto
from infrastructure.database.orm_models import ParteDocumentOrm
from infrastructure.database.parte_repository import (
    AnulacionReparto,
    ParteReviewRepository,
)
from tests.test_f072_repositorio import E29, E30, _en_entrada, _parte

FECHA = 20260302
RECURSO = 501
ACTOR = "local:revisor"
LOGGER = "infrastructure.database.parte_repository"
SINTETICO = {"empleado_nombre": "trabajador-sintetico",
             "empleado_dni": "DNI-SINTETICO"}


# ------------------------------ diferencia_foto ----------------------------- #

def test_f096_r16_foto_con_claves_enteras_vale_igual():
    linea = {"horas": 8.0, "tipo_hora": "normal", "sigrid_estado": None}
    assert diferencia_foto({10: dict(linea)}, {10: dict(linea)}) is None


def test_f096_r16_el_motivo_dice_las_horas_de_la_foto_y_las_de_ahora():
    foto = {"10": {"horas": 8.0, "tipo_hora": "normal",
                   "sigrid_estado": None}}
    assert diferencia_foto(foto, {10: {"horas": 6.5, "tipo_hora": "normal",
                                       "sigrid_estado": None}}) == (
        "la linea 10 cambio desde la propuesta (horas 8 -> 6.5): espera al "
        "recalculo")


# ------------------------------ AnulacionReparto ---------------------------- #

def test_f096_r10_la_anulacion_es_inmutable():
    anul = AnulacionReparto(reparto_ids=(1,))
    with pytest.raises(dataclasses.FrozenInstanceError):
        anul.reparto_ids = (2,)     # type: ignore[misc]


# --------------------------- _documentos_a_bloquear -------------------------- #

def _linea(fabrica, doc, **kw):
    (rid,) = sembrar_parte(fabrica, [{"horas": 8.0}], document_id=doc,
                           **SINTETICO, **kw)
    return rid


def test_f096_r15_bloquea_los_partes_activos_del_dia_y_solo_esos():
    """Las lineas activas del recurso y dia bloquean su parte aunque no
    esten en `ids_grupo`; las de otro recurso, otro dia o un parte
    inactivo, no."""
    fabrica = FabricaSesionSqlite()
    base = _linea(fabrica, "doc-678", obra_ide=678)
    _linea(fabrica, "doc-999", obra_ide=999)              # del dia, fuera
    _linea(fabrica, "doc-inactivo", obra_ide=998, doc_en_papelera=True)
    _linea(fabrica, "doc-otro-recurso", obra_ide=997, recurso_ide=502)
    _linea(fabrica, "doc-otro-dia", obra_ide=996, fecha="2026-03-03")
    with fabrica.create_session() as s:
        docs = ParteReviewRepository._documentos_a_bloquear(
            s, RECURSO, FECHA, [base])
    assert docs == {"doc-678", "doc-999"}


def test_f096_r15_el_troceo_de_ids_grupo_no_pierde_ninguno(monkeypatch):
    """`ids_grupo` en lotes de `LOTE_IDS_CONSULTA`: el parte de cada id,
    tambien el del primero, aunque su linea ya no este activa."""
    fabrica = FabricaSesionSqlite()
    primero = _linea(fabrica, "doc-fuera-1", obra_ide=901,
                     doc_en_papelera=True)
    segundo = _linea(fabrica, "doc-fuera-2", obra_ide=902,
                     doc_en_papelera=True)
    tercero = _linea(fabrica, "doc-fuera-3", obra_ide=903,
                     doc_en_papelera=True)
    esperados = {"doc-fuera-1", "doc-fuera-2", "doc-fuera-3"}
    with fabrica.create_session() as s:
        assert ParteReviewRepository._documentos_a_bloquear(
            s, RECURSO, FECHA, [tercero, primero, segundo]) == esperados
        monkeypatch.setattr(repo_mod, "LOTE_IDS_CONSULTA", 1)
        assert ParteReviewRepository._documentos_a_bloquear(
            s, RECURSO, FECHA, [tercero, primero, segundo]) == esperados


# ------------------------------ borrar un parte ------------------------------ #

def test_f096_r1_borrar_un_parte_que_no_existe():
    repo = ParteReviewRepository(FabricaSesionSqlite())
    assert repo.delete_document_con_anulacion(
        document_id="no-existe", deleted_by=ACTOR) == (
            False, AnulacionReparto())
    assert repo.delete_document(document_id="no-existe",
                                deleted_by=ACTOR) is False


# --------------------------------- borrar obra -------------------------------- #

def _obra_con_mixto():
    fabrica = FabricaSesionSqlite()
    _parte(fabrica, E29, "d29")
    a, b = _parte(fabrica, E29, "dm", n=2)
    _en_entrada(fabrica, [b], E30)
    return fabrica, ParteReviewRepository(fabrica)


def _avisos(caplog) -> list[str]:
    return [r.getMessage() for r in caplog.records
            if r.getMessage().startswith("[borrar-obra]")]


def test_f096_r8_el_parte_mixto_se_avisa_una_sola_vez(caplog):
    fabrica, repo = _obra_con_mixto()
    with caplog.at_level(logging.WARNING, logger=LOGGER):
        assert repo.soft_delete_obra(obra_key="agr-9101-91012") == (1, 0)
    assert len(_avisos(caplog)) == 1
    assert "dm" in _avisos(caplog)[0]


def test_f096_r8_el_aviso_del_mixto_sale_de_lo_leido_tras_el_bloqueo(
        monkeypatch, caplog):
    """El parte mixto deja de estar activo mientras se espera el bloqueo:
    ya no se avisa de el."""
    fabrica, repo = _obra_con_mixto()
    original = ParteReviewRepository._bloquear_documentos

    def mixto_retirado(self, session, ids):
        docs = original(self, session, ids)
        session.execute(update(ParteDocumentOrm)
                        .where(ParteDocumentOrm.id == "dm")
                        .values(is_active=False)
                        .execution_options(synchronize_session=False))
        return docs

    monkeypatch.setattr(ParteReviewRepository, "_bloquear_documentos",
                        mixto_retirado)
    with caplog.at_level(logging.WARNING, logger=LOGGER):
        assert repo.soft_delete_obra(obra_key="agr-9101-91012") == (1, 0)
    assert _avisos(caplog) == []


def test_f096_r8_no_mueve_el_parte_que_se_aprobo_mientras_esperaba(
        monkeypatch):
    """El parte se aprueba mientras «borrar obra» espera su bloqueo: con
    lo releido ya esta congelado y no se mueve."""
    fabrica, repo = _obra_con_mixto()
    original = ParteReviewRepository._bloquear_documentos

    def aprobado_mientras(self, session, ids):
        docs = original(self, session, ids)
        session.execute(update(ParteDocumentOrm)
                        .where(ParteDocumentOrm.id == "d29")
                        .values(approved=True)
                        .execution_options(synchronize_session=False))
        return docs

    monkeypatch.setattr(ParteReviewRepository, "_bloquear_documentos",
                        aprobado_mientras)
    assert repo.soft_delete_obra(obra_key="agr-9101-91012") == (0, 1)
    with fabrica.create_session() as s:
        assert s.get(ParteDocumentOrm, "d29").is_active

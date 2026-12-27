# tests/test_f096_anular.py
"""F-096 · sacar una linea del grupo anula al momento el reparto pendiente.

Repositorio (R1-R9): cada accion de R2 que saca del grupo una linea de
`ids_grupo` pasa el reparto `pendiente`/`rechazado` a `obsoleto` en su
MISMA transaccion (CAS, R7), con los partes bloqueados antes (R8) y la
traza en `resultado.anulado` (R9); con un `aplicando` la accion entera se
rechaza (R6); vaciar la papelera no toca nada (R3); una linea fuera de
`ids_grupo` no anula (R4); los demas estados no cambian (R5).

Rutas (R10, R11, R13, R14): el recalculo `anula_reparto`, las respuestas,
editar no anula y restaurar no resucita.

SQLite en memoria con el ORM real (`dobles.py`; el `FOR UPDATE`
desaparece al compilar, asi que el orden del bloqueo se prueba con
espias). Ni red ni PostgreSQL. Datos sinteticos: sin nombres ni DNIs.
"""
from __future__ import annotations

import json
import logging
from types import SimpleNamespace

import pytest
from dobles import FabricaSesionSqlite, sembrar_parte, vaciar_lo_visible
from sqlalchemy import func, select

from application.services.reparto_aviso import RepartoEnCursoError
from infrastructure.database.orm_models import (
    ParteDocumentOrm,
    ParteRegistroOrm,
    RepartoPendienteOrm,
    UndoLogOrm,
)
from infrastructure.database.parte_repository import (
    AnulacionReparto,
    ParteReviewRepository,
    worker_key_for_registro,
)

FECHA = 20260302
RECURSO = 501
ACTOR = "local:revisor"
#: Sin nombres ni DNIs reales en F-096 (R28).
SINTETICO = {"empleado_nombre": "trabajador-sintetico",
             "empleado_dni": "DNI-SINTETICO"}
RESULTADO_PREVIO = {"reservas": {"7": 990001}, "sv5": {"ok": False}}


@pytest.fixture(autouse=True)
def entorno(monkeypatch):
    for clave, valor in {
        "PG_PASSWORD": "irrelevante-en-tests",
        "PG_ADMIN_PASSWORD": "irrelevante-en-tests",
        "DEFAULT_REVIEWER": "revisor",
    }.items():
        monkeypatch.setenv(clave, valor)
    return monkeypatch


def _grupo(fabrica, *, libres=1):
    """0678 aprobada: base `omitido` 8 h y extra `registrado` 2 h
    (congeladas) y, en la 0721, `libres` lineas libres de 9 h."""
    base, extra = sembrar_parte(
        fabrica, [{"estado": "omitido", "horas": 8.0},
                  {"estado": "registrado", "horas": 2.0, "tipo": "extra"}],
        document_id="doc-678", obra_ide=678, obra_codigo="0678",
        aprobado=True, **SINTETICO)
    lib = sembrar_parte(fabrica, [{"horas": 9.0}] * libres,
                        document_id="doc-721", obra_ide=721,
                        obra_codigo="0721", **SINTETICO)
    return base, extra, lib


def _reparto(fabrica, ids_grupo, *, estado="pendiente",
             resultado=RESULTADO_PREVIO, fecha=FECHA) -> int:
    with fabrica.create_session() as s:
        fila = RepartoPendienteOrm(
            recurso_ide=RECURSO, fecha_int=fecha, estado=estado,
            firma="f" * 64,
            cambios=json.dumps({"ids_grupo": list(ids_grupo),
                                "cambios": []}),
            resultado=None if resultado is None else json.dumps(resultado),
            creado_at_utc="x", actualizado_at_utc="x")
        s.add(fila)
        s.commit()
        return fila.id


def _fila(fabrica, rid) -> RepartoPendienteOrm:
    with fabrica.create_session() as s:
        return s.get(RepartoPendienteOrm, rid)


def _reg(fabrica, rid) -> ParteRegistroOrm | None:
    with fabrica.create_session() as s:
        return s.get(ParteRegistroOrm, rid)


def _doc(fabrica, did) -> ParteDocumentOrm | None:
    with fabrica.create_session() as s:
        return s.get(ParteDocumentOrm, did)


def _fuera(fabrica, rid) -> bool:
    """La linea salio del grupo: no existe, esta en la papelera o su
    parte no esta activo."""
    reg = _reg(fabrica, rid)
    if reg is None or reg.deleted_at_utc:
        return True
    return not _doc(fabrica, reg.document_id).is_active


def _clave_trabajador(fabrica, rid) -> str:
    with fabrica.create_session() as s:
        return worker_key_for_registro(s.get(ParteRegistroOrm, rid))


def _montar(libres=1, **kw):
    fabrica = FabricaSesionSqlite()
    base, extra, lib = _grupo(fabrica, libres=libres)
    rid = _reparto(fabrica, [base, extra, *lib], **kw)
    return fabrica, ParteReviewRepository(fabrica), (base, extra, lib), rid


# ----------------- las ocho acciones de R2, sobre la libre ----------------- #

def _borrar_linea(repo, fabrica, libre):
    res = repo.borrar_linea(registro_id=libre, by=ACTOR)
    return res["repartos_anulados"]


def _borrar_parte(repo, fabrica, libre):
    ok, anul = repo.delete_document_con_anulacion(document_id="doc-721",
                                                  deleted_by=ACTOR)
    assert ok is True
    return list(anul.reparto_ids)


def _borrar_obra(repo, fabrica, libre):
    n, congelados, anul = repo.soft_delete_obra_con_anulacion(
        obra_key="obr-721", by=ACTOR)
    assert (n, congelados) == (1, 0)
    return list(anul.reparto_ids)


def _borrar_trabajador(repo, fabrica, libre):
    n, congelados, anul = repo.soft_delete_worker_con_anulacion(
        worker_key=_clave_trabajador(fabrica, libre), by=ACTOR)
    assert (n, congelados) == (1, 2)       # base y extra, congeladas
    return list(anul.reparto_ids)


def _deshacer_celda(repo, fabrica, libre):
    with fabrica.create_session() as s:
        celda, _omitidas = repo._deshacer_creadas(
            s, {"creadas": [libre], "registros": []}, actor=ACTOR)
        s.commit()
    return celda["repartos_anulados"]


def _deshacer_recuperar(repo, fabrica, libre):
    with fabrica.create_session() as s:
        anul = repo._deshacer_reactivados(
            s, {"reactivados": ["doc-721"]}, actor=ACTOR)
        s.commit()
    return list(anul.reparto_ids)


def _definitivo_linea(repo, fabrica, libre):
    ok, anul = repo.hard_delete_registro_con_anulacion(registro_id=libre,
                                                       actor=ACTOR)
    assert ok is True
    return list(anul.reparto_ids)


def _definitivo_parte(repo, fabrica, libre):
    ok, anul = repo.hard_delete_document_con_anulacion(document_id="doc-721",
                                                       actor=ACTOR)
    assert ok is True
    return list(anul.reparto_ids)


ACCIONES = {
    "borrar_linea": _borrar_linea,
    "borrar_parte": _borrar_parte,
    "borrar_obra": _borrar_obra,
    "borrar_trabajador": _borrar_trabajador,
    "deshacer_celda": _deshacer_celda,
    "deshacer_recuperar": _deshacer_recuperar,
    "borrado_definitivo_linea": _definitivo_linea,
    "borrado_definitivo_parte": _definitivo_parte,
}


# --------------------------------- R1, R2 --------------------------------- #

@pytest.mark.parametrize("estado", ["pendiente", "rechazado"])
@pytest.mark.parametrize("accion", sorted(ACCIONES))
def test_f096_r1_r2_cada_accion_anula_el_reparto(accion, estado):
    fabrica, repo, (_b, _e, (libre,)), rid = _montar(estado=estado)
    anulados = ACCIONES[accion](repo, fabrica, libre)
    assert anulados == [rid]
    assert _fuera(fabrica, libre)
    fila = _fila(fabrica, rid)
    assert fila.estado == "obsoleto"
    anulado = json.loads(fila.resultado)["anulado"]
    assert anulado["accion"] == accion
    assert anulado["registro_ids"] == [libre]


def test_f096_r1_misma_transaccion_si_falla_el_commit_no_queda_nada(
        monkeypatch):
    """Anulacion y papelera van en la MISMA transaccion: si el commit
    falla, ni la linea va a la papelera ni el reparto cambia."""
    fabrica, repo, (_b, _e, (libre,)), rid = _montar()
    from sqlalchemy.orm import Session

    def _falla(self):
        raise RuntimeError("commit roto")

    monkeypatch.setattr(Session, "commit", _falla)
    with pytest.raises(RuntimeError):
        repo.borrar_linea(registro_id=libre, by=ACTOR)
    monkeypatch.undo()
    assert _reg(fabrica, libre).deleted_at_utc is None
    assert _fila(fabrica, rid).estado == "pendiente"


# ----------------------------------- R3 ----------------------------------- #

def _a_la_papelera_sin_anular(fabrica, libre) -> None:
    """Como lo dejaba sv4 antes de F-096: linea en la papelera y reparto
    aun `pendiente`."""
    with fabrica.create_session() as s:
        s.get(ParteRegistroOrm, libre).deleted_at_utc = "2026-12-17T08:54Z"
        s.commit()


def test_f096_r3_vaciar_la_papelera_no_toca_ningun_reparto():
    fabrica, repo, (_b, _e, (libre,)), rid = _montar()
    _a_la_papelera_sin_anular(fabrica, libre)
    res = vaciar_lo_visible(repo)
    assert res["registros"] == 1
    assert _reg(fabrica, libre) is None
    fila = _fila(fabrica, rid)
    assert fila.estado == "pendiente"
    assert "anulado" not in json.loads(fila.resultado)


def test_f096_r3_definitivo_de_lo_que_ya_estaba_en_la_papelera():
    fabrica, repo, (_b, _e, (libre,)), rid = _montar()
    _a_la_papelera_sin_anular(fabrica, libre)
    ok, anul = repo.hard_delete_registro_con_anulacion(registro_id=libre,
                                                       actor=ACTOR)
    assert ok is True and list(anul.reparto_ids) == []
    assert _fila(fabrica, rid).estado == "pendiente"


def test_f096_r3_definitivo_de_un_parte_de_la_papelera():
    fabrica, repo, (_b, _e, (libre,)), rid = _montar()
    with fabrica.create_session() as s:
        doc = s.get(ParteDocumentOrm, "doc-721")
        doc.is_active = False
        doc.deleted_at_utc = "2026-12-17T08:54Z"
        s.commit()
    ok, anul = repo.hard_delete_document_con_anulacion(
        document_id="doc-721", actor=ACTOR)
    assert ok is True and list(anul.reparto_ids) == []
    assert _fila(fabrica, rid).estado == "pendiente"


# ----------------------------------- R4 ----------------------------------- #

def test_f096_r4_linea_fuera_de_ids_grupo_no_anula():
    fabrica = FabricaSesionSqlite()
    base, extra, (libre, tardia) = _grupo(fabrica, libres=2)
    rid = _reparto(fabrica, [base, extra, libre])     # `tardia`, despues
    repo = ParteReviewRepository(fabrica)
    res = repo.borrar_linea(registro_id=tardia, by=ACTOR)
    assert res["ok"] is True and res["repartos_anulados"] == []
    assert _fila(fabrica, rid).estado == "pendiente"


def test_f096_r4_otro_dia_u_otro_recurso_no_anula():
    fabrica = FabricaSesionSqlite()
    base, extra, (libre,) = _grupo(fabrica)
    otro_dia = _reparto(fabrica, [base, extra, libre], fecha=FECHA + 1)
    repo = ParteReviewRepository(fabrica)
    assert repo.borrar_linea(registro_id=libre,
                             by=ACTOR)["repartos_anulados"] == []
    assert _fila(fabrica, otro_dia).estado == "pendiente"


# ----------------------------------- R5 ----------------------------------- #

@pytest.mark.parametrize("estado", ["aplicado", "materializado",
                                    "mantenido", "obsoleto"])
@pytest.mark.parametrize("accion", sorted(ACCIONES))
def test_f096_r5_los_demas_estados_no_cambian(accion, estado):
    fabrica, repo, (_b, _e, (libre,)), rid = _montar(estado=estado)
    assert ACCIONES[accion](repo, fabrica, libre) == []
    assert _fuera(fabrica, libre)
    fila = _fila(fabrica, rid)
    assert fila.estado == estado
    assert json.loads(fila.resultado) == RESULTADO_PREVIO


# ----------------------------------- R6 ----------------------------------- #

@pytest.mark.parametrize("accion", sorted(ACCIONES))
def test_f096_r6_con_un_aplicando_la_accion_entera_se_rechaza(accion):
    fabrica, repo, (_b, _e, (libre,)), rid = _montar(estado="aplicando")
    otro = _reparto(fabrica, [libre], estado="pendiente")
    with pytest.raises(RepartoEnCursoError):
        ACCIONES[accion](repo, fabrica, libre)
    assert not _fuera(fabrica, libre)
    assert _doc(fabrica, "doc-721").is_active is True
    assert _fila(fabrica, rid).estado == "aplicando"
    assert _fila(fabrica, otro).estado == "pendiente"   # ni el anulable


def test_f096_r6_aplicando_sin_la_linea_en_su_grupo_no_bloquea():
    fabrica = FabricaSesionSqlite()
    base, extra, (libre, tardia) = _grupo(fabrica, libres=2)
    rid = _reparto(fabrica, [base, extra, libre], estado="aplicando")
    repo = ParteReviewRepository(fabrica)
    assert repo.borrar_linea(registro_id=tardia, by=ACTOR)["ok"] is True
    assert _fila(fabrica, rid).estado == "aplicando"


def test_f096_r6_borrar_obra_con_aplicando_no_mueve_ningun_parte():
    """La accion es entera: tampoco los otros partes de la obra."""
    fabrica, repo, (_b, _e, (libre,)), rid = _montar(estado="aplicando")
    sembrar_parte(fabrica, [{"horas": 4.0}], document_id="doc-721-b",
                  obra_ide=721, obra_codigo="0721", fecha="2026-03-09",
                  **SINTETICO)
    with pytest.raises(RepartoEnCursoError):
        repo.soft_delete_obra_con_anulacion(obra_key="obr-721", by=ACTOR)
    assert _doc(fabrica, "doc-721").is_active is True
    assert _doc(fabrica, "doc-721-b").is_active is True


# ----------------------------------- R7 ----------------------------------- #

def test_f096_r7_cas_si_otro_ya_lo_cambio_no_se_toca(monkeypatch):
    """sv3 (u otro usuario) lo paso a `mantenido` entre la lectura y el
    CAS: la lectura aun lo ve `pendiente`, el CAS no lo toca y la accion
    sigue adelante."""
    fabrica, repo, (_b, _e, (libre,)), rid = _montar()
    with fabrica.create_session() as s:
        s.get(RepartoPendienteOrm, rid).estado = "mantenido"
        s.commit()
    original = ParteReviewRepository._filas_reparto

    def _lectura_vieja(session, claves, estados):
        filas = original(session, claves,
                         tuple(estados) + ("mantenido",))
        return [SimpleNamespace(
            id=f.id, estado="pendiente", cambios=f.cambios,
            resultado=f.resultado, recurso_ide=f.recurso_ide,
            fecha_int=f.fecha_int) for f in filas]

    monkeypatch.setattr(ParteReviewRepository, "_filas_reparto",
                        staticmethod(_lectura_vieja))
    res = repo.borrar_linea(registro_id=libre, by=ACTOR)
    assert res["ok"] is True and res["repartos_anulados"] == []
    assert _reg(fabrica, libre).deleted_at_utc is not None
    fila = _fila(fabrica, rid)
    assert fila.estado == "mantenido"
    assert "anulado" not in json.loads(fila.resultado)


# ----------------------------------- R8 ----------------------------------- #

@pytest.mark.parametrize("accion", sorted(ACCIONES))
def test_f096_r8_bloquea_el_parte_antes_de_anular(accion, monkeypatch):
    fabrica, repo, (_b, _e, (libre,)), _rid = _montar()
    eventos: list = []
    bloquear = ParteReviewRepository._bloquear_documentos
    anular = ParteReviewRepository._anular_por_salida

    def espia_bloqueo(self, session, ids):
        docs = bloquear(self, session, ids)
        eventos.append(("bloqueo", [d.id for d in docs]))
        return docs

    def espia_anular(self, session, regs, **kw):
        eventos.append(("anular", sorted(r.id for r in regs)))
        return anular(self, session, regs, **kw)

    monkeypatch.setattr(ParteReviewRepository, "_bloquear_documentos",
                        espia_bloqueo)
    monkeypatch.setattr(ParteReviewRepository, "_anular_por_salida",
                        espia_anular)
    ACCIONES[accion](repo, fabrica, libre)
    i_anular = next(i for i, e in enumerate(eventos) if e[0] == "anular")
    assert any(e[0] == "bloqueo" and "doc-721" in e[1]
               for e in eventos[:i_anular]), eventos
    assert libre in eventos[i_anular][1]


def test_f096_r8_bloqueo_por_id_ascendente():
    sql = ParteReviewRepository._sql_bloqueo_documentos(["b", "a"])
    from sqlalchemy.dialects import postgresql
    texto = str(sql.compile(dialect=postgresql.dialect()))
    assert "FOR UPDATE" in texto and "ORDER BY" in texto


# ----------------------------------- R9 ----------------------------------- #

def test_f096_r9_traza_en_resultado_sin_borrar_reservas_ni_sv5(caplog):
    fabrica, repo, (_b, _e, (libre,)), rid = _montar()
    with fabrica.create_session() as s:
        antes_undo = s.scalar(select(func.count()).select_from(UndoLogOrm))
    with caplog.at_level(logging.INFO):
        repo.borrar_linea(registro_id=libre, by=ACTOR)
    fila = _fila(fabrica, rid)
    resultado = json.loads(fila.resultado)
    assert resultado["reservas"] == RESULTADO_PREVIO["reservas"]
    assert resultado["sv5"] == RESULTADO_PREVIO["sv5"]
    anulado = resultado["anulado"]
    assert anulado["por"] == ACTOR
    assert anulado["accion"] == "borrar_linea"
    assert anulado["registro_ids"] == [libre]
    assert anulado["at_utc"] and anulado["at_utc"] == fila.actualizado_at_utc
    # Ni en `undo_log` (no se deshace una anulacion).
    with fabrica.create_session() as s:
        assert s.scalar(select(func.count()).select_from(
            UndoLogOrm)) == antes_undo
    (traza,) = [r.getMessage() for r in caplog.records
                if "anulado" in r.getMessage()]
    assert (f"reparto {rid}" in traza and f"recurso={RECURSO}" in traza
            and f"fecha={FECHA}" in traza and str(libre) in traza)
    assert "SINTETICO" not in caplog.text
    assert "sintetico" not in caplog.text


def test_f096_r9_sin_resultado_previo_lo_crea():
    fabrica, repo, (_b, _e, (libre,)), rid = _montar(resultado=None)
    repo.borrar_linea(registro_id=libre, by=None)
    resultado = json.loads(_fila(fabrica, rid).resultado)
    assert set(resultado) == {"anulado"}
    assert resultado["anulado"]["por"] is None


def test_f096_r9_parte_entero_lista_solo_las_lineas_activas():
    fabrica = FabricaSesionSqlite()
    base, extra, (libre, otra) = _grupo(fabrica, libres=2)
    rid = _reparto(fabrica, [base, extra, libre, otra])
    with fabrica.create_session() as s:
        s.get(ParteRegistroOrm, otra).deleted_at_utc = "2026-12-17T08:00Z"
        s.commit()
    repo = ParteReviewRepository(fabrica)
    repo.delete_document_con_anulacion(document_id="doc-721",
                                       deleted_by=ACTOR)
    anulado = json.loads(_fila(fabrica, rid).resultado)["anulado"]
    assert anulado["registro_ids"] == [libre]


# ------------------------ lo que se devuelve (R10) ------------------------ #

def test_f096_r10_anulacion_dice_que_partes_quedan_en_el_grupo():
    fabrica, repo, (_b, _e, (libre,)), rid = _montar()
    res = repo.borrar_linea(registro_id=libre, by=ACTOR)
    assert res["recalcular"] == {"seguidos": ["doc-678"], "suelto": None}


def test_f096_r10_solo_queda_el_parte_tocado_va_suelto():
    fabrica = FabricaSesionSqlite()
    (libre, otra) = sembrar_parte(fabrica, [{"horas": 5.0}, {"horas": 4.0}],
                                  document_id="doc-721", obra_ide=721,
                                  **SINTETICO)
    _reparto(fabrica, [libre, otra])
    res = ParteReviewRepository(fabrica).borrar_linea(registro_id=libre,
                                                      by=ACTOR)
    assert res["recalcular"] == {"seguidos": [], "suelto": "doc-721"}


def test_f096_r10_no_queda_ninguna_no_hay_recalculo():
    fabrica = FabricaSesionSqlite()
    (libre,) = sembrar_parte(fabrica, [{"horas": 5.0}],
                             document_id="doc-721", obra_ide=721,
                             **SINTETICO)
    _reparto(fabrica, [libre])
    res = ParteReviewRepository(fabrica).borrar_linea(registro_id=libre,
                                                      by=ACTOR)
    assert res["recalcular"] == {"seguidos": [], "suelto": None}


def test_f096_r10_sin_anulacion_no_hay_nada_que_recalcular():
    anul = AnulacionReparto()
    assert anul.reparto_ids == ()
    assert anul.recalcular() == {"seguidos": [], "suelto": None}
    con = AnulacionReparto(reparto_ids=(1,), documentos_restantes=("b", "a"),
                           documentos_tocados=("c",))
    assert con.recalcular() == {"seguidos": ["a", "b"], "suelto": None}
    solo = AnulacionReparto(reparto_ids=(1,), documentos_tocados=("c", "a"))
    assert solo.recalcular() == {"seguidos": [], "suelto": "a"}


def test_f096_r2_los_metodos_de_siempre_devuelven_lo_de_siempre():
    fabrica, repo, (_b, _e, (libre,)), rid = _montar()
    assert repo.delete_document(document_id="doc-721",
                                deleted_by=ACTOR) is True
    assert _fila(fabrica, rid).estado == "obsoleto"

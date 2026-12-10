# tests/test_f089_pasada.py
"""F-089 · R8-R15: la junta dentro de la pasada de recalculo de sv3.

Primero la entrada de junta (R15: `entrada_junta.py`, formato fijado por
`tests/fixtures/f089_entrada_junta.json` de la raiz, que tambien usa sv4
al deshacer). Despues la pasada real (`RecursoConciliador` sobre
`SqlAlchemyParteRepository` y SQLite en memoria; Sigrid en dobles).
Datos sinteticos.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from infrastructure.database import entrada_junta as ej
from infrastructure.database.orm_models import ParteRegistroOrm, UndoLogOrm

FIXTURE = (Path(__file__).resolve().parents[3] / "tests" / "fixtures"
           / "f089_entrada_junta.json")
COLUMNAS = [c.name for c in ParteRegistroOrm.__table__.columns]


def _fixture() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _absorbida_fixture() -> dict:
    return _fixture()["payload"]["juntas"][0]["absorbidas"][0]


def _reg(**campos) -> ParteRegistroOrm:
    base = dict(_absorbida_fixture())
    base.update(campos)
    return ParteRegistroOrm(**base)


# ======================= R15 · la entrada de junta ====================== #

def test_f089_r15_entrada_accion_de_la_fixture() -> None:
    assert ej.ACCION_JUNTAR == "juntar_lineas" == _fixture()["action"]


def test_f089_r15_entrada_fixture_con_todas_las_columnas() -> None:
    assert list(_absorbida_fixture()) == COLUMNAS


def test_f089_r15_entrada_fila_completa_todas_las_columnas() -> None:
    fila = _absorbida_fixture()
    assert ej.fila_completa(ParteRegistroOrm(**fila)) == fila


def test_f089_r15_entrada_superviviente_con_su_trabajado() -> None:
    sup = _fixture()["payload"]["juntas"][0]["superviviente"]
    reg = _reg(id=101, horas=3.0, horas_orig=4.0, horas_extra_leidas=None,
               partida_match_method="parte", hora_match_method="recurso")
    assert ej.estado_superviviente(reg) == sup
    sin_orig = _reg(id=101, horas=2.5, horas_orig=None)
    assert ej.estado_superviviente(sin_orig)["trabajado"] == 2.5


def test_f089_c1_entrada_superviviente_dice_si_estaba_partida() -> None:
    """Ciclo 1, C-1: la entrada guarda `horas` y `horas_orig` previos de la
    superviviente para que sv4 la deje sin partir DESPUES del snapshot."""
    partida = ej.estado_superviviente(_reg(id=101, horas=3.0, horas_orig=4.0))
    assert (partida["horas"], partida["horas_orig"]) == (3.0, 4.0)
    entera = ej.estado_superviviente(_reg(id=101, horas=2.5, horas_orig=None))
    assert (entera["horas"], entera["horas_orig"]) == (2.5, None)


def test_f089_r15_entrada_payload_con_la_forma_de_la_fixture() -> None:
    sup = _reg(id=101, horas=3.0, horas_orig=4.0, horas_extra_leidas=None,
               partida_match_method="parte", hora_match_method="recurso")
    abs1 = ParteRegistroOrm(**_absorbida_fixture())
    payload = ej.payload_entrada("doc-1", [(ej.estado_superviviente(sup),
                                            [ej.fila_completa(abs1)])])
    assert payload == _fixture()["payload"]
    assert json.loads(json.dumps(payload)) == payload


def test_f089_r15_entrada_descripcion_sin_nombres() -> None:
    assert ej.descripcion(1) == _fixture()["description"]
    assert ej.descripcion(3) == "Juntar líneas (automático) · 3"


def test_f089_r15_entrada_nueva_fila_de_undo_log() -> None:
    sup = _reg(id=101, horas=3.0, horas_orig=4.0, horas_extra_leidas=None,
               partida_match_method="parte", hora_match_method="recurso")
    abs1 = ParteRegistroOrm(**_absorbida_fixture())
    juntas = [(ej.estado_superviviente(sup), [ej.fila_completa(abs1)])]
    fila = ej.nueva_entrada("doc-1", juntas, actor="revisora@ejemplo.es",
                            ahora="2026-12-09T10:00:00+00:00")
    assert isinstance(fila, UndoLogOrm)
    fx = _fixture()
    assert (fila.action, fila.description, fila.actor, fila.undone,
            fila.created_at_utc) == (
        fx["action"], fx["description"], fx["actor"], False,
        "2026-12-09T10:00:00+00:00")
    assert json.loads(fila.payload) == fx["payload"]
    assert "TRABAJADOR" not in fila.description


def test_f089_r15_entrada_descripcion_cuenta_las_juntas() -> None:
    sup = ej.estado_superviviente(_reg(id=101))
    abs1 = ej.fila_completa(_reg(id=102))
    abs2 = ej.fila_completa(_reg(id=103))
    fila = ej.nueva_entrada("doc-1", [(sup, [abs1]), (sup, [abs2])],
                            actor=None, ahora="t")
    assert fila.description == ej.descripcion(2)
    assert fila.actor is None


@pytest.mark.parametrize("columna", ["empleado_nombre", "empleado_dni",
                                     "trabajador_nombre_leido"])
def test_f089_r15_entrada_absorbida_lleva_la_fila_entera(columna) -> None:
    """La absorbida se reinserta tal cual desde la entrada (DA4): ninguna
    columna se queda fuera, tampoco las de la persona."""
    assert columna in ej.fila_completa(_reg())


# ===================================================================== #
# La pasada (R8-R15): conciliador real sobre el repositorio real.
# ===================================================================== #
import logging  # noqa: E402

from sqlalchemy import event, select  # noqa: E402

from application.services import recurso_conciliador as rc  # noqa: E402
from application.services.juntar_lineas import PeticionJuntar  # noqa: E402
from application.services.recurso_conciliador import (  # noqa: E402
    RecursoConciliador,
)
from infrastructure.database.orm_models import (  # noqa: E402
    ParteDocumentOrm,
    RepartoPendienteOrm,
)
from infrastructure.database.sqlalchemy_parte_repository import (  # noqa: E402
    SqlAlchemyParteRepository,
)
from tests.dobles import (  # noqa: E402
    CalendarioFake,
    FabricaSesionSqlite,
    LookupFake,
    reshor_par,
)
from tests.f069_comun import (  # noqa: E402
    RECURSO,
    IndiceFijo,
    base,
    extra,
    filas_cortas,
    foto,
    sembrar,
)

ACTOR = "revisora@ejemplo.es"
PET = PeticionJuntar(documentos=frozenset({"doc-1"}), actor=ACTOR)
DIA = 20261001


def _conciliador(fabrica, *, juntar_guardadas: bool = True, repo=None):
    return RecursoConciliador(
        repository=repo or SqlAlchemyParteRepository(fabrica),
        lookup=LookupFake(reshor=reshor_par(RECURSO)),
        calendario=CalendarioFake({"2026-10-03", "2026-10-04"}),
        indice_provider=lambda: IndiceFijo(),
        juntar_guardadas=juntar_guardadas,
    )


def _poner(fabrica, rid: int, **campos) -> None:
    with fabrica.create_session() as s:
        reg = s.get(ParteRegistroOrm, rid)
        for k, v in campos.items():
            setattr(reg, k, v)
        s.commit()


def _fila_dict(fabrica, rid: int) -> dict:
    with fabrica.create_session() as s:
        return ej.fila_completa(s.get(ParteRegistroOrm, rid))


def _entradas(fabrica) -> list[UndoLogOrm]:
    with fabrica.create_session() as s:
        filas = s.execute(select(UndoLogOrm).order_by(UndoLogOrm.id)
                          ).scalars().all()
        for f in filas:
            s.expunge(f)
        return list(filas)


def _dos_lineas(fabrica, a: float = 4.0, b: float = 5.0) -> list[int]:
    """doc-1: dos bases del recurso 501 el jueves, misma partida (sin)."""
    return sembrar(fabrica, [base(a, li=0), base(b, li=1)])


def _commits(fabrica) -> list[int]:
    cuenta: list[int] = []
    event.listen(fabrica._sessionmaker, "after_commit",
                 lambda _s: cuenta.append(1))
    return cuenta


# ========================== R8, R9 · se junta =========================== #

def test_f089_r8_junta_y_reparte_sobre_la_linea_juntada() -> None:
    fabrica = FabricaSesionSqlite()
    a, b = _dos_lineas(fabrica)
    res = _conciliador(fabrica).conciliar_todos(juntar=PET)
    filas = filas_cortas(fabrica)
    # A queda con lo trabajado de las dos (9 h): 8 ordinarias y 1 extra.
    assert filas[0] == (a, "doc-1", 0, 8.0, 9.0, False)
    assert filas[1][1:] == ("doc-1", 0, 1.0, None, True)
    assert len(filas) == 2
    assert (res["juntas"], res["absorbidas"]) == (1, 1)


def test_f089_r8_todo_en_una_transaccion() -> None:
    fabrica = FabricaSesionSqlite()
    _dos_lineas(fabrica)
    commits = _commits(fabrica)
    _conciliador(fabrica).conciliar_todos(juntar=PET)
    assert commits == [1]


def test_f089_r8_reutiliza_las_extras_de_la_superviviente() -> None:
    fabrica = FabricaSesionSqlite()
    a, xa, b, xb = sembrar(fabrica, [
        base(8.0, 9.0, li=0), extra(1.0, li=0),
        base(3.0, 4.0, li=1), extra(1.0, li=1)])
    _conciliador(fabrica).conciliar_todos(juntar=PET)
    assert filas_cortas(fabrica) == [
        (a, "doc-1", 0, 8.0, 13.0, False),
        (xa, "doc-1", 0, 5.0, None, True)]


def test_f089_r9_absorbidas_borradas_sin_papelera_con_sus_extras() -> None:
    fabrica = FabricaSesionSqlite()
    a, xa, b, xb = sembrar(fabrica, [
        base(8.0, 9.0, li=0), extra(1.0, li=0),
        base(3.0, 4.0, li=1), extra(1.0, li=1)])
    _conciliador(fabrica).conciliar_todos(juntar=PET)
    with fabrica.create_session() as s:
        assert s.get(ParteRegistroOrm, b) is None
        assert s.get(ParteRegistroOrm, xb) is None
        assert s.execute(select(ParteRegistroOrm.id).where(
            ParteRegistroOrm.deleted_at_utc.isnot(None))).all() == []


def test_f089_r8_superviviente_con_marcas_y_extra_leidas() -> None:
    fabrica = FabricaSesionSqlite()
    a, b = _dos_lineas(fabrica, 4.0, 4.0)
    _poner(fabrica, a, partida_match_method="parte", horas_extra_leidas=0.5)
    _poner(fabrica, b, partida_match_method="manual",
           hora_match_method="manual", horas_extra_leidas=1.0)
    _conciliador(fabrica).conciliar_todos(juntar=PET)
    with fabrica.create_session() as s:
        sup = s.get(ParteRegistroOrm, a)
        assert (sup.horas, sup.horas_orig, sup.horas_extra_leidas,
                sup.partida_match_method, sup.hora_match_method) == (
            8.0, None, 1.5, "manual", "manual")


def test_f089_r8_otro_parte_fuera_de_la_peticion_no_se_junta() -> None:
    fabrica = FabricaSesionSqlite()
    sembrar(fabrica, [base(3.0, li=0), base(2.0, li=1)],
            document_id="doc-2", fecha="2026-10-02")
    _dos_lineas(fabrica)
    _conciliador(fabrica).conciliar_todos(juntar=PET)
    with fabrica.create_session() as s:
        quedan = s.execute(select(ParteRegistroOrm.document_id)
                           .where(ParteRegistroOrm.extra_auto.is_(False))
                           ).scalars().all()
    assert sorted(quedan) == ["doc-1", "doc-2", "doc-2"]


def test_f089_r8_no_pendientes_quedan_fuera() -> None:
    fabrica = FabricaSesionSqlite()
    a, b, c = sembrar(fabrica, [base(4.0, li=0, estado="omitido"),
                                base(3.0, li=1), base(1.0, li=2)])
    _conciliador(fabrica).conciliar_todos(juntar=PET)
    with fabrica.create_session() as s:
        assert s.get(ParteRegistroOrm, a).horas == 4.0
        assert s.get(ParteRegistroOrm, b).horas == 4.0
        assert s.get(ParteRegistroOrm, c) is None


# ======================= R10 · cambios entre medias ===================== #

def _cambiar_tras_leer(repo, fabrica, cambio) -> None:
    original = repo.leer_pasada

    def _leer():
        lectura = original()
        cambio(fabrica)
        return lectura
    repo.leer_pasada = _leer


def _sin_tocar(fabrica, a: int, b: int, horas_b: float = 5.0) -> None:
    with fabrica.create_session() as s:
        ra, rb = s.get(ParteRegistroOrm, a), s.get(ParteRegistroOrm, b)
        assert (ra.horas, ra.horas_orig) == (4.0, None)
        assert (rb.horas, rb.horas_orig) == (horas_b, None)
        assert s.execute(select(ParteRegistroOrm.id).where(
            ParteRegistroOrm.extra_auto.is_(True))).all() == []
    assert _entradas(fabrica) == []


def test_f089_r10_miembro_cambia_de_partida_junta_descartada() -> None:
    fabrica = FabricaSesionSqlite()
    a, b = _dos_lineas(fabrica)
    repo = SqlAlchemyParteRepository(fabrica)
    _cambiar_tras_leer(repo, fabrica,
                       lambda f: _poner(f, b, partida_ide=99))
    res = _conciliador(fabrica, repo=repo).conciliar_todos(juntar=PET)
    _sin_tocar(fabrica, a, b)
    assert (res["juntas"], res["absorbidas"]) == (0, 0)


def test_f089_r10_miembro_cambia_de_horas_junta_descartada() -> None:
    fabrica = FabricaSesionSqlite()
    a, b = _dos_lineas(fabrica)
    repo = SqlAlchemyParteRepository(fabrica)
    _cambiar_tras_leer(repo, fabrica, lambda f: _poner(f, b, horas=6.0))
    _conciliador(fabrica, repo=repo).conciliar_todos(juntar=PET)
    _sin_tocar(fabrica, a, b, horas_b=6.0)


def test_f089_r10_miembro_nuevo_junta_descartada() -> None:
    fabrica = FabricaSesionSqlite()
    a, b = _dos_lineas(fabrica)
    repo = SqlAlchemyParteRepository(fabrica)

    def _nueva(f):
        with f.create_session() as s:
            ref = ej.fila_completa(s.get(ParteRegistroOrm, b))
            ref.update(id=None, line_index=2, horas=1.0)
            s.add(ParteRegistroOrm(**ref))
            s.commit()
    _cambiar_tras_leer(repo, fabrica, _nueva)
    _conciliador(fabrica, repo=repo).conciliar_todos(juntar=PET)
    _sin_tocar(fabrica, a, b)


def test_f089_r10_solo_se_descarta_la_junta_cambiada() -> None:
    fabrica = FabricaSesionSqlite()
    a, b, e1, e2 = sembrar(fabrica, [
        base(4.0, li=0), base(5.0, li=1),
        extra(-1.0, li=2, auto=False), extra(-1.0, li=3, auto=False)])
    repo = SqlAlchemyParteRepository(fabrica)
    _cambiar_tras_leer(repo, fabrica,
                       lambda f: _poner(f, b, partida_ide=99))
    res = _conciliador(fabrica, repo=repo).conciliar_todos(juntar=PET)
    with fabrica.create_session() as s:
        assert s.get(ParteRegistroOrm, e2) is None
        assert s.get(ParteRegistroOrm, e1).horas == -2.0
        assert s.get(ParteRegistroOrm, b) is not None
    assert (res["juntas"], res["absorbidas"]) == (1, 1)


# ================== R7 · reparto en aplicando, en la base =============== #

def _reparto(fabrica, estado: str) -> None:
    with fabrica.create_session() as s:
        s.add(RepartoPendienteOrm(recurso_ide=RECURSO, fecha_int=DIA,
                                  estado=estado, firma="f", cambios="{}",
                                  creado_at_utc="t", actualizado_at_utc="t"))
        s.commit()


def test_f089_r7_leer_pasada_trae_lo_que_esta_aplicando() -> None:
    fabrica = FabricaSesionSqlite()
    _dos_lineas(fabrica)
    _reparto(fabrica, "aplicando")
    lectura = SqlAlchemyParteRepository(fabrica).leer_pasada()
    assert lectura.aplicando == frozenset({(RECURSO, DIA)})


def test_f089_r7_dia_aplicando_no_se_junta_en_la_pasada() -> None:
    fabrica = FabricaSesionSqlite()
    a, b = _dos_lineas(fabrica)
    _reparto(fabrica, "aplicando")
    res = _conciliador(fabrica).conciliar_todos(juntar=PET)
    with fabrica.create_session() as s:
        assert s.get(ParteRegistroOrm, b) is not None
    assert res["juntas"] == 0


@pytest.mark.parametrize("estado", ["pendiente", "rechazado", "obsoleto"])
def test_f089_r7_otros_estados_de_reparto_si_se_juntan(estado) -> None:
    fabrica = FabricaSesionSqlite()
    _dos_lineas(fabrica)
    _reparto(fabrica, estado)
    res = _conciliador(fabrica).conciliar_todos(juntar=PET)
    assert res["juntas"] == 1


# ===================== R12 · si falla, sin juntar ======================= #

def _sin_peticion(seed) -> list[tuple]:
    fabrica = FabricaSesionSqlite()
    seed(fabrica)
    _conciliador(fabrica).conciliar_todos()
    return foto(fabrica)


def test_f089_r12_planificar_que_lanza_reparte_sin_juntar(monkeypatch,
                                                           caplog) -> None:
    def _roto(*_a, **_k):
        raise RuntimeError("roto")
    monkeypatch.setattr(rc, "planificar_juntas", _roto)
    fabrica = FabricaSesionSqlite()
    _dos_lineas(fabrica)
    with caplog.at_level(logging.WARNING):
        res = _conciliador(fabrica).conciliar_todos(juntar=PET)
    assert foto(fabrica) == _sin_peticion(_dos_lineas)
    assert res["juntas"] == 0
    assert any("F-089" in r.getMessage() and r.levelno == logging.WARNING
               for r in caplog.records)


def test_f089_r12_aplicar_que_lanza_reparte_sin_juntar(monkeypatch,
                                                        caplog) -> None:
    def _roto(*_a, **_k):
        raise RuntimeError("roto")
    monkeypatch.setattr(SqlAlchemyParteRepository, "_aplicar_juntas", _roto)
    fabrica = FabricaSesionSqlite()
    _dos_lineas(fabrica)
    with caplog.at_level(logging.WARNING):
        res = _conciliador(fabrica).conciliar_todos(juntar=PET)
    assert foto(fabrica) == _sin_peticion(_dos_lineas)
    assert res["juntas"] == 0
    assert _entradas(fabrica) == []
    assert any("F-089" in r.getMessage() and r.levelno == logging.WARNING
               for r in caplog.records)


def test_f089_r12_sin_juntas_un_fallo_de_escritura_sube(monkeypatch) -> None:
    """Sin nada que juntar no hay reintento: el error es el de siempre."""
    def _roto(*_a, **_k):
        raise RuntimeError("bd caida")
    monkeypatch.setattr(SqlAlchemyParteRepository, "escribir_pasada", _roto)
    fabrica = FabricaSesionSqlite()
    _dos_lineas(fabrica)
    with pytest.raises(RuntimeError, match="bd caida"):
        _conciliador(fabrica).conciliar_todos()


# ===================== R13 · interruptor y sin peticion ================= #

def test_f089_r13_interruptor_apagado_da_lo_de_antes() -> None:
    fabrica = FabricaSesionSqlite()
    _dos_lineas(fabrica)
    res = _conciliador(fabrica, juntar_guardadas=False).conciliar_todos(
        juntar=PET)
    otra = FabricaSesionSqlite()
    _dos_lineas(otra)
    antes = _conciliador(otra).conciliar_todos()
    assert foto(fabrica) == foto(otra)
    assert res == antes
    assert "juntas" not in res and "absorbidas" not in res


def test_f089_r13_por_defecto_el_conciliador_no_junta() -> None:
    fabrica = FabricaSesionSqlite()
    a, b = _dos_lineas(fabrica)
    c = RecursoConciliador(
        repository=SqlAlchemyParteRepository(fabrica),
        lookup=LookupFake(reshor=reshor_par(RECURSO)),
        calendario=CalendarioFake({"2026-10-03", "2026-10-04"}),
        indice_provider=lambda: IndiceFijo())
    res = c.conciliar_todos(juntar=PET)
    with fabrica.create_session() as s:
        assert s.get(ParteRegistroOrm, b) is not None
    assert "juntas" not in res


def test_f089_r13_sin_peticion_no_junta() -> None:
    fabrica = FabricaSesionSqlite()
    a, b = _dos_lineas(fabrica)
    res = _conciliador(fabrica).conciliar_todos()
    with fabrica.create_session() as s:
        assert s.get(ParteRegistroOrm, b) is not None
    assert "juntas" not in res and _entradas(fabrica) == []


@pytest.fixture
def entorno(monkeypatch):
    for clave, valor in {
        "PG_PASSWORD": "irrelevante-en-tests",
        "PG_ADMIN_PASSWORD": "irrelevante-en-tests",
        "SIGRID_API_BASE_URL": "http://sigrid.invalid",
        "SIGRID_API_FUNCTION_KEY": "clave-de-test",
        "SIGRID_API_DATABASE": "bd",
    }.items():
        monkeypatch.setenv(clave, valor)
    monkeypatch.delenv("JUNTAR_GUARDADAS", raising=False)
    return monkeypatch


def _cableado(settings):
    from interface_adapters.api.app import construir_casado_sigrid
    from tests.dobles import JornadasFake, RepositorioFake

    return construir_casado_sigrid(
        settings, repository=RepositorioFake(), jornadas=JornadasFake(),
        mapa_semanal={8.0: 40.0})[3]


def test_f089_r13_interruptor_encendido_por_defecto(entorno) -> None:
    from config.settings import Settings

    s = Settings(_env_file=None)
    assert s.juntar_guardadas is True
    assert _cableado(s)._juntar_guardadas is True


def test_f089_r13_interruptor_apagado_llega_al_conciliador(entorno) -> None:
    from config.settings import Settings

    entorno.setenv("JUNTAR_GUARDADAS", "false")
    s = Settings(_env_file=None)
    assert s.juntar_guardadas is False
    assert _cableado(s)._juntar_guardadas is False


# ============================ R14 · los INFO ============================ #

def test_f089_r14_info_por_pasada_y_por_junta_sin_nombres(caplog) -> None:
    fabrica = FabricaSesionSqlite()
    a, b = _dos_lineas(fabrica)
    with caplog.at_level(logging.INFO):
        _conciliador(fabrica).conciliar_todos(juntar=PET)
    textos = [r.getMessage() for r in caplog.records]
    assert any("F-089 juntas: alcance=1 grupos=1 absorbidas=1" in t
               for t in textos), textos
    assert any(f"F-089 junta documento=doc-1 superviviente={a} "
               f"absorbidas=[{b}] fecha={DIA} tipo=normal horas=9.0" in t
               for t in textos), textos
    todo = "\n".join(textos)
    for prohibido in ("12345678Z", "Obra Uno"):
        assert prohibido not in todo


def test_f089_r14_sin_juntas_no_hay_info_por_junta(caplog) -> None:
    fabrica = FabricaSesionSqlite()
    sembrar(fabrica, [base(4.0, li=0)])
    with caplog.at_level(logging.INFO):
        res = _conciliador(fabrica).conciliar_todos(juntar=PET)
    textos = [r.getMessage() for r in caplog.records]
    assert not any("F-089 junta documento=" in t for t in textos)
    assert any("F-089 juntas: alcance=1 grupos=0 absorbidas=0" in t
               for t in textos)
    assert (res["juntas"], res["absorbidas"]) == (0, 0)


# ====================== R15 · la entrada de junta ======================= #

def test_f089_r15_una_entrada_por_parte_con_el_estado_previo() -> None:
    fabrica = FabricaSesionSqlite()
    a, xa, b, xb = sembrar(fabrica, [
        base(8.0, 9.0, li=0), extra(1.0, li=0),
        base(3.0, 4.0, li=1), extra(1.0, li=1)])
    _poner(fabrica, b, horas_extra_leidas=0.5, partida_match_method="parte")
    previa_b = _fila_dict(fabrica, b)
    _conciliador(fabrica).conciliar_todos(juntar=PET)
    entradas = _entradas(fabrica)
    assert len(entradas) == 1
    e = entradas[0]
    assert (e.action, e.actor, e.undone, e.description) == (
        "juntar_lineas", ACTOR, False, ej.descripcion(1))
    payload = json.loads(e.payload)
    assert payload == {"documento": "doc-1", "juntas": [{
        "superviviente": {"id": a, "trabajado": 9.0,
                          "horas": 8.0, "horas_orig": 9.0,
                          "horas_extra_leidas": None,
                          "partida_match_method": None,
                          "hora_match_method": None},
        "absorbidas": [previa_b]}]}
    fx = _fixture()["payload"]
    assert set(payload) == set(fx)
    assert set(payload["juntas"][0]) == set(fx["juntas"][0])


def test_f089_r15_dos_partes_dos_entradas_actor_sv3_por_defecto() -> None:
    fabrica = FabricaSesionSqlite()
    sembrar(fabrica, [base(3.0, li=0), base(2.0, li=1)],
            document_id="doc-2", fecha="2026-10-02")
    _dos_lineas(fabrica)
    pet = PeticionJuntar(documentos=frozenset({"doc-1", "doc-2"}), actor=None)
    res = _conciliador(fabrica).conciliar_todos(juntar=pet)
    entradas = _entradas(fabrica)
    assert sorted(json.loads(e.payload)["documento"] for e in entradas) == [
        "doc-1", "doc-2"]
    assert {e.actor for e in entradas} == {"sv3"}
    assert (res["juntas"], res["absorbidas"]) == (2, 2)


def test_f089_r15_doc_inactivo_no_se_junta() -> None:
    fabrica = FabricaSesionSqlite()
    _dos_lineas(fabrica)
    with fabrica.create_session() as s:
        s.get(ParteDocumentOrm, "doc-1").is_active = False
        s.commit()
    res = _conciliador(fabrica).conciliar_todos(juntar=PET)
    assert res["juntas"] == 0 and _entradas(fabrica) == []


# ============ ciclo 1 · O3: el doble admite los argumentos ============== #

def test_f089_o3_repositorio_fake_admite_juntas_y_actor() -> None:
    """Si el doble no los admitiera, R12 se tragaria el `TypeError` como
    «sin juntar» y un test daria verde en falso."""
    from application.services.pareja_extra import LecturaPasada
    from tests.dobles import RepositorioFake

    repo = RepositorioFake([])
    junta = object()
    res = repo.escribir_pasada(LecturaPasada(registros=[], huellas={}), [],
                               [], juntas=[junta], actor=ACTOR)
    assert res.actualizados == 0
    assert repo.juntas == [junta] and repo.actores == [ACTOR]


# ========== T18 (mutacion): huecos que dejo vivos la campana ============ #

def test_f089_t18_entrada_trabajado_cero_es_el_de_la_junta() -> None:
    """El `trabajado` de la entrada es el MISMO que sumo la junta
    (`juntar_lineas.trabajado`): un `horas_orig` de 0 cuenta como valor,
    no como «sin partir»."""
    from application.services.juntar_lineas import trabajado

    reg = _reg(id=101, horas=3.0, horas_orig=0.0)
    estado = ej.estado_superviviente(reg)
    assert estado["trabajado"] == 0.0
    assert estado["trabajado"] == trabajado(ej.fila_completa(reg))


def test_f089_t18_escritura_sin_contadores_de_junta_da_cero() -> None:
    """R14: una escritura que no trae `juntas` ni `absorbidas` (la forma
    anterior a F-089) cuenta 0 y 0, no inventa una junta."""
    from types import SimpleNamespace

    from tests.dobles import RepositorioFake

    class RepoForma069(RepositorioFake):
        def escribir_pasada(self, lectura, updates, splits, **_k):
            super().escribir_pasada(lectura, updates, splits)
            return SimpleNamespace(actualizados=0, aplicados=0, nuevas=0,
                                   reutilizadas=0, borradas=0,
                                   parejas_cambiadas=0)

    fabrica = FabricaSesionSqlite()
    res = _conciliador(fabrica, repo=RepoForma069([])).conciliar_todos(
        juntar=PET)
    assert (res["juntas"], res["absorbidas"]) == (0, 0)


def test_f089_t18_r10_pareja_leida_de_un_miembro_que_ya_no_esta(
        caplog) -> None:
    """R10 (desviacion 2): la junta descartada mete en `cambiadas` las
    parejas de TODOS sus miembros, tambien la que tenia en la LECTURA uno
    que ya no esta (otra pasada lo absorbio entre leer y escribir). Esa
    extra manual va sola en su fila: no es miembro de pareja y su clave no
    cambia de huella, asi que solo la lectura la aporta."""
    fabrica = FabricaSesionSqlite()
    _a, _e1, e2 = sembrar(fabrica, [
        base(4.0, li=0), extra(1.0, li=0, auto=False),
        extra(1.0, li=1, auto=False)])
    repo = SqlAlchemyParteRepository(fabrica)

    def _absorbida_por_otra(f):
        with f.create_session() as s:
            s.delete(s.get(ParteRegistroOrm, e2))
            s.commit()
    _cambiar_tras_leer(repo, fabrica, _absorbida_por_otra)
    with caplog.at_level(logging.INFO):
        res = _conciliador(fabrica, repo=repo).conciliar_todos(juntar=PET)
    assert (res["juntas"], res["absorbidas"]) == (0, 0)
    assert "parejas_cambiadas=2" in caplog.text

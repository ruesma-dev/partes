# tests/test_f089_despacho.py
"""F-089 · R11, R28, R29: a quien junta cada pasada.

La pasada de un recalculo de sv4 junta solo en el parte del mensaje y en
los que llevan su pedido aun no terminado (DA2); la ingesta no junta lo
guardado y ningun mensaje junta todo lo activo (no hay barrido). Adaptador
sobre SQLite en memoria y handler con dobles. Datos sinteticos.
"""
from __future__ import annotations

import logging

import pytest
from sqlalchemy import update

from application.pipelines.persist_parte_pipeline import PersistPartePipeline
from application.services.juntar_lineas import PeticionJuntar
from infrastructure.database.orm_models import ParteDocumentOrm
from infrastructure.database.recalculo_seguimiento import (
    SqlAlchemyRecalculoSeguimiento,
)
from interface_adapters.workers.despacho import construir_handler
from interface_adapters.workers.mensajes import CLASE_RECALCULO, clasificar
from tests.dobles import FabricaSesionSqlite, sembrar_lineas

PEDIDO = "00000000-0000-4000-8000-0000000000aa"
OTRO = "00000000-0000-4000-8000-0000000000bb"
ACTOR = "revisora@ejemplo.es"

#: Los motivos de F-089 que publica sv4 (`recalculo_publisher.py`).
MOTIVOS_F089 = ("cambio_partida", "cambio_codigo_hora", "edicion_linea",
                "cambio_obra", "alta_manual", "nueva_extra",
                "restaurar_papelera", "deshacer_edicion", "deshacer_junta")


# ===================== adaptador: documentos_del_pedido ================= #

def _poner(fabrica, doc: str, pedido: str | None,
           terminado: str | None = None) -> None:
    with fabrica.create_session() as s:
        s.execute(update(ParteDocumentOrm)
                  .where(ParteDocumentOrm.id == doc)
                  .values(recalculo_pedido_id=pedido,
                          recalculo_terminado_id=terminado))
        s.commit()


@pytest.fixture
def fabrica():
    fab = FabricaSesionSqlite()
    for doc in ("d-1", "d-2", "d-3", "d-4"):
        sembrar_lineas(fab, [{"horas": 8.0}], document_id=doc)
    return fab


def test_f089_r11_documentos_del_pedido_no_terminado(fabrica) -> None:
    _poner(fabrica, "d-1", PEDIDO)
    _poner(fabrica, "d-2", PEDIDO)
    _poner(fabrica, "d-3", PEDIDO, terminado=PEDIDO)     # ya terminado
    _poner(fabrica, "d-4", OTRO)                         # otro pedido
    seg = SqlAlchemyRecalculoSeguimiento(fabrica)
    assert seg.documentos_del_pedido(PEDIDO) == ["d-1", "d-2"]


def test_f089_r11_terminado_de_otro_pedido_cuenta(fabrica) -> None:
    _poner(fabrica, "d-1", PEDIDO, terminado=OTRO)
    seg = SqlAlchemyRecalculoSeguimiento(fabrica)
    assert seg.documentos_del_pedido(PEDIDO) == ["d-1"]


def test_f089_r11_pedido_sin_documentos_es_vacio(fabrica) -> None:
    assert SqlAlchemyRecalculoSeguimiento(fabrica).documentos_del_pedido(
        PEDIDO) == []


# ============================ el handler ================================ #

class Seguimiento:
    def __init__(self, *, pedido=PEDIDO, docs=(), error_leer=None,
                 error_docs=None) -> None:
        self.pedido, self.docs = pedido, list(docs)
        self.error_leer, self.error_docs = error_leer, error_docs
        self.pedidos_leidos: list[str] = []

    def pedido_actual(self, document_id):
        if self.error_leer is not None:
            raise self.error_leer
        return self.pedido

    def documentos_del_pedido(self, pedido):
        self.pedidos_leidos.append(pedido)
        if self.error_docs is not None:
            raise self.error_docs
        return list(self.docs)

    def marcar_terminado(self, document_id, peticion_id):
        return True


class Conciliador:
    """Con el parametro `juntar` (el de F-089)."""

    def __init__(self) -> None:
        self.llamadas: list[dict] = []

    def conciliar_todos(self, juntar=None):
        self.llamadas.append({"juntar": juntar})
        return {"registros": 0}


class ConciliadorAntiguo:
    """Un doble anterior a F-089: sin el parametro."""

    def __init__(self) -> None:
        self.llamadas = 0

    def conciliar_todos(self):
        self.llamadas += 1
        return {"registros": 0}


class NadaDeIngesta:
    def descargar(self, *_a):
        raise AssertionError("un recalculo no descarga blobs")

    def run(self, *_a):
        raise AssertionError("un recalculo no ejecuta el pipeline")


def _mensaje(**extra) -> dict:
    m = {"tipo": "recalcular", "motivo": "cambio_partida",
         "document_id": "d-1", "solicitado_por": ACTOR,
         "solicitado_at_utc": "2026-12-09T09:00:00+00:00"}
    m.update(extra)
    return m


def _correr(mensaje, *, seguimiento="defecto", conciliador=None):
    if seguimiento == "defecto":
        seguimiento = Seguimiento()
    conciliador = conciliador or Conciliador()
    nada = NadaDeIngesta()
    construir_handler(
        blob=nada, pipeline=nada, recurso_conciliador=conciliador,
        contenedor_input="in", contenedor_envelopes="env",
        recalculo_seguimiento=seguimiento)(mensaje)
    return conciliador


def test_f089_r11_junta_en_el_parte_y_en_los_de_su_pedido() -> None:
    seg = Seguimiento(docs=["d-1", "d-2", "d-3"])
    c = _correr(_mensaje(), seguimiento=seg)
    assert c.llamadas == [{"juntar": PeticionJuntar(
        documentos=frozenset({"d-1", "d-2", "d-3"}), actor=ACTOR)}]
    assert seg.pedidos_leidos == [PEDIDO]


def test_f089_r11_el_parte_del_mensaje_aunque_no_lleve_el_pedido() -> None:
    c = _correr(_mensaje(), seguimiento=Seguimiento(docs=["d-2"]))
    assert c.llamadas[0]["juntar"].documentos == frozenset({"d-1", "d-2"})


def test_f089_r11_sin_pedido_solo_el_del_mensaje() -> None:
    seg = Seguimiento(pedido=None, docs=["d-2"])
    c = _correr(_mensaje(), seguimiento=seg)
    assert c.llamadas[0]["juntar"].documentos == frozenset({"d-1"})
    assert seg.pedidos_leidos == []


def test_f089_r11_si_leer_el_pedido_falla_solo_el_del_mensaje() -> None:
    seg = Seguimiento(error_leer=OSError("bd"), docs=["d-2"])
    c = _correr(_mensaje(), seguimiento=seg)
    assert c.llamadas[0]["juntar"].documentos == frozenset({"d-1"})


def test_f089_r11_si_leer_los_documentos_falla_solo_el_del_mensaje(
        caplog) -> None:
    seg = Seguimiento(error_docs=OSError("bd"))
    with caplog.at_level(logging.WARNING):
        c = _correr(_mensaje(), seguimiento=seg)
    assert c.llamadas[0]["juntar"].documentos == frozenset({"d-1"})
    assert any("F-089" in r.getMessage() for r in caplog.records
               if r.levelno == logging.WARNING)


def test_f089_r11_sin_seguimiento_solo_el_del_mensaje() -> None:
    c = _correr(_mensaje(solicitado_por=None), seguimiento=None)
    assert c.llamadas == [{"juntar": PeticionJuntar(
        documentos=frozenset({"d-1"}), actor=None)}]


@pytest.mark.parametrize("doc", [None, 7, ""])
def test_f089_r11_sin_document_id_de_texto_no_hay_peticion(doc) -> None:
    c = _correr(_mensaje(document_id=doc))
    assert c.llamadas == [{"juntar": None}]


def test_f089_r11_dobles_sin_el_parametro_siguen_valiendo() -> None:
    c = _correr(_mensaje(), conciliador=ConciliadorAntiguo())
    assert c.llamadas == 1


def test_f089_r11_la_ingesta_no_junta_lo_guardado() -> None:
    c = Conciliador()
    pipe = PersistPartePipeline.__new__(PersistPartePipeline)
    pipe._recurso_conciliador = c
    assert pipe._conciliar_recursos_safely() is True
    assert c.llamadas == [{"juntar": None}]


# ================= R28 · sin barrido; R29 · motivos nuevos =============== #

@pytest.mark.parametrize("motivo", MOTIVOS_F089 + (
    "barrido_juntar", "juntar_todo", "cambio_fecha"))
def test_f089_r28_r29_ningun_motivo_junta_todo_lo_activo(motivo) -> None:
    m = _mensaje(motivo=motivo)
    assert clasificar(m) == CLASE_RECALCULO
    c = _correr(m, seguimiento=Seguimiento(docs=["d-1"]))
    assert c.llamadas[0]["juntar"].documentos == frozenset({"d-1"})


def test_f089_r28_peticion_sin_todos() -> None:
    with pytest.raises(TypeError):
        PeticionJuntar()   # type: ignore[call-arg]
    import interface_adapters.workers.mensajes as mensajes
    fuente = open(mensajes.__file__, encoding="utf-8").read().lower()
    assert "barrido" not in fuente and "juntar" not in fuente


class ConciliadorConKwargs:
    """Admite `**kw`: tambien recibe la peticion."""

    def __init__(self) -> None:
        self.llamadas: list[dict] = []

    def conciliar_todos(self, **kw):
        self.llamadas.append(kw)
        return {"registros": 0}


class ConciliadorOpaco:
    """Una firma que `inspect` no sabe leer: se llama sin peticion."""

    def __init__(self) -> None:
        self.llamadas = 0
        self.kwargs: list[dict] = []

        def conciliar_todos(*_a, **k):
            self.llamadas += 1
            self.kwargs.append(k)
            return {"registros": 0}
        conciliar_todos.__signature__ = "no es una firma"
        self.conciliar_todos = conciliar_todos


def test_f089_r11_conciliador_con_kwargs_recibe_la_peticion() -> None:
    c = _correr(_mensaje(), conciliador=ConciliadorConKwargs())
    assert c.llamadas[0]["juntar"].documentos == frozenset({"d-1"})


def test_f089_r11_firma_ilegible_se_llama_sin_peticion() -> None:
    c = _correr(_mensaje(), conciliador=ConciliadorOpaco())
    assert c.llamadas == 1
    assert c.kwargs == [{}]    # T18: sin `juntar`, aunque admita **kwargs

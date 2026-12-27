# tests/test_f096_carrera_pg.py
"""F-096 · R18 contra PostgreSQL real: borrar y «Aplicar» a la vez.

MANUAL M2 (design §10): se salta sin `PG_TEST_URL`. Solo contra una base
LOCAL de pruebas, nunca contra produccion ni contra el PostgreSQL
compartido. Crea las tablas del ORM si faltan y solo borra sus propias
filas (partes `f096-pg-*` y los repartos de su recurso sintetico).

    cd services/partes-front
    $env:PG_TEST_URL = "postgresql://<usuario>@localhost:5432/<base>"
    python -m pytest tests/test_f096_carrera_pg.py -q

Dos ordenes x 20 repeticiones. En cada una, el primero toma el bloqueo
(`FOR UPDATE` de los partes) y se detiene un momento con el dentro; el
segundo arranca entonces y tiene que esperar. Resultado valido, uno de
dos y nunca otro:

  - borrar primero: linea en la papelera, reparto `obsoleto` y «Aplicar»
    rechazado (409) sin llegar a `aplicando`;
  - «Aplicar» primero: reparto `aplicando` y borrado rechazado (R6), la
    linea sigue activa.

Datos sinteticos: sin nombres ni DNIs.
"""
from __future__ import annotations

import json
import os
import threading
import time

import pytest
from dobles import sembrar_parte

from application.services.reparto_aviso import (
    RepartoCambiadoError,
    RepartoEnCursoError,
)
from infrastructure.database.orm_models import (
    Base,
    ParteDocumentOrm,
    ParteRegistroOrm,
    RepartoPendienteOrm,
)
from infrastructure.database.parte_repository import ParteReviewRepository

PG_TEST_URL = os.environ.get("PG_TEST_URL")
pytestmark = pytest.mark.skipif(
    not PG_TEST_URL, reason="MANUAL M2: sin PG_TEST_URL (PostgreSQL local)")

RECURSO = 990096
FECHA = 20260302
REPETICIONES = 20
PAUSA_S = 0.3
SINTETICO = {"empleado_nombre": "trabajador-sintetico",
             "empleado_dni": "DNI-SINTETICO", "recurso_ide": RECURSO}


class FabricaPg:
    """`SessionFactory` sobre la base local de `PG_TEST_URL`."""

    def __init__(self, url: str) -> None:
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        self.engine = create_engine(url, future=True)
        Base.metadata.create_all(self.engine)
        self._sessionmaker = sessionmaker(bind=self.engine,
                                          expire_on_commit=False, future=True)

    def create_session(self):
        return self._sessionmaker()


@pytest.fixture(scope="module")
def fabrica():
    f = FabricaPg(PG_TEST_URL)   # type: ignore[arg-type]
    yield f
    _limpiar(f)
    f.engine.dispose()


def _limpiar(fabrica) -> None:
    from sqlalchemy import delete
    with fabrica.create_session() as s:
        s.execute(delete(RepartoPendienteOrm)
                  .where(RepartoPendienteOrm.recurso_ide == RECURSO))
        s.execute(delete(ParteRegistroOrm)
                  .where(ParteRegistroOrm.document_id.like("f096-pg-%")))
        s.execute(delete(ParteDocumentOrm)
                  .where(ParteDocumentOrm.id.like("f096-pg-%")))
        s.commit()


def _montar(fabrica, n: int):
    _limpiar(fabrica)
    (base,) = sembrar_parte(fabrica, [{"estado": "registrado", "horas": 8.0}],
                            document_id=f"f096-pg-{n}-a", obra_ide=678,
                            **SINTETICO)
    (libre,) = sembrar_parte(fabrica, [{"horas": 9.0}],
                             document_id=f"f096-pg-{n}-b", obra_ide=721,
                             **SINTETICO)
    datos = {"ids_grupo": [base, libre],
             "cambios": [{"registro_id": base, "base_registro_id": base,
                          "tipo": "ordinaria", "antes": 8.0,
                          "despues": 6.0, "sigrid_estado": "registrado"}],
             "foto": {str(base): {"horas": 8.0, "tipo_hora": "normal",
                                  "sigrid_estado": "registrado"},
                      str(libre): {"horas": 9.0, "tipo_hora": "normal",
                                   "sigrid_estado": None}}}
    with fabrica.create_session() as s:
        fila = RepartoPendienteOrm(
            recurso_ide=RECURSO, fecha_int=FECHA, estado="pendiente",
            firma="f" * 64, cambios=json.dumps(datos),
            creado_at_utc="x", actualizado_at_utc="x")
        s.add(fila)
        s.commit()
        return fila.id, libre


class _Lento(ParteReviewRepository):
    """Toma el bloqueo, avisa y lo retiene `PAUSA_S` antes de seguir."""

    def __init__(self, fabrica, dentro: threading.Event) -> None:
        super().__init__(fabrica)
        self._dentro = dentro

    def _bloquear_documentos(self, session, ids):
        docs = super()._bloquear_documentos(session, ids)
        self._dentro.set()
        time.sleep(PAUSA_S)
        return docs


def _carrera(fabrica, primero: str):
    rid, libre = _montar(fabrica, int(time.time() * 1000) % 10**9)
    dentro = threading.Event()
    lento = _Lento(fabrica, dentro)
    normal = ParteReviewRepository(fabrica)
    salida: dict = {}

    def borrar(repo):
        try:
            salida["borrar"] = repo.borrar_linea(registro_id=libre,
                                                 by="local:prueba")
        except RepartoEnCursoError as exc:
            salida["borrar"] = exc

    def aplicar(repo):
        try:
            salida["aplicar"] = repo.iniciar_aplicacion(rid,
                                                        actor="local:prueba")
        except RepartoCambiadoError as exc:
            salida["aplicar"] = exc

    if primero == "borrar":
        a = threading.Thread(target=borrar, args=(lento,))
        b = threading.Thread(target=aplicar, args=(normal,))
    else:
        a = threading.Thread(target=aplicar, args=(lento,))
        b = threading.Thread(target=borrar, args=(normal,))
    a.start()
    assert dentro.wait(10)
    b.start()
    a.join(30)
    b.join(30)
    with fabrica.create_session() as s:
        estado = s.get(RepartoPendienteOrm, rid).estado
        borrada = s.get(ParteRegistroOrm, libre).deleted_at_utc is not None
    return salida, estado, borrada


@pytest.mark.parametrize("vuelta", range(REPETICIONES))
def test_f096_r18_pg_borrar_primero(fabrica, vuelta):
    salida, estado, borrada = _carrera(fabrica, "borrar")
    assert isinstance(salida["aplicar"], RepartoCambiadoError)
    assert salida["borrar"]["ok"] is True
    assert (estado, borrada) == ("obsoleto", True)


@pytest.mark.parametrize("vuelta", range(REPETICIONES))
def test_f096_r18_pg_aplicar_primero(fabrica, vuelta):
    salida, estado, borrada = _carrera(fabrica, "aplicar")
    assert isinstance(salida["borrar"], RepartoEnCursoError)
    assert salida["aplicar"]["estado"] == "aplicando"
    assert (estado, borrada) == ("aplicando", False)

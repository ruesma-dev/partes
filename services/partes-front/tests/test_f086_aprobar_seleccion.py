# tests/test_f086_aprobar_seleccion.py
"""F-086 · parte D: «Aprobar seleccionadas» también reaprueba (sv4).

- R21: el servidor no cambia. Con `incluir_borradas` (lo que manda ahora
  la selección con alguna `borrado_sigrid`), las borradas viajan y salen
  como «reaprobación»; `registrado`, `dedicacion` y el parte en espera
  siguen fuera con su motivo (caracterización del preflight).

R19, R20 y R22 (el JS) viven en `test_f086_app_js.py`. Sin red ni
PostgreSQL: el portal de F-024 con un sv5 falso. Datos SINTÉTICOS.
"""
from __future__ import annotations

from infrastructure.database.orm_models import ParteDocumentOrm
from tests.test_f024_borrado_sigrid import (  # noqa: F401 (fixture)
    ESTADO_BORRADO_SIGRID,
    portal,
)

AMBITO = {"vista": "obra", "obra_key": "obr-10", "period": "2026-03",
          "mode": "natural"}


def _preflight(cliente, ids, **kw):
    return cliente.post("/api/aprobar/preflight",
                        json={"registro_ids": ids, "ambito": AMBITO, **kw})


def test_f086_r21_las_borradas_viajan_como_reaprobacion(portal) -> None:
    cliente, _f, ids, sv5, _p = portal(
        [ESTADO_BORRADO_SIGRID, "registrado", None, "dedicacion", "omitido"])
    r = _preflight(cliente, ids, incluir_borradas=True)
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    assert cuerpo["excluidas"] == {"registrado": 1, "borrado_sigrid": 0,
                                   "dedicacion": 1}
    assert [l["registro_id"] for l in sv5.preflights[0]["lineas"]] == [
        ids[0], ids[2], ids[4]]
    assert "antes: borrado_sigrid" in r.text
    assert sorted(d["estado"] for d in cuerpo["excluidas_detalle"]) == [
        "dedicacion", "registrado"]


def test_f086_r21_sin_incluir_como_hoy(portal) -> None:
    cliente, _f, ids, sv5, _p = portal([ESTADO_BORRADO_SIGRID, None])
    r = _preflight(cliente, ids)
    assert r.json()["excluidas"] == {"registrado": 0, "borrado_sigrid": 1}
    assert [l["registro_id"] for l in sv5.preflights[0]["lineas"]] == [
        ids[1]]


def test_f086_r21_parte_en_espera_sigue_fuera(portal) -> None:
    cliente, fabrica, ids, sv5, _p = portal([ESTADO_BORRADO_SIGRID, None])
    with fabrica.create_session() as s:
        # F-047 (R17): el parte NUEVO en espera (pedido = su propio id).
        doc = s.get(ParteDocumentOrm, "doc-f004")
        doc.recalculo_pedido_id = "doc-f004"
        doc.recalculo_pedido_at_utc = "2099-01-01T00:00:00+00:00"
        s.commit()
    r = _preflight(cliente, ids, incluir_borradas=True)
    cuerpo = r.json()
    assert cuerpo["excluidas"].get("recalculando") == 2
    assert sv5.preflights == []

# tests/test_f088_contrato.py
"""F-088 · Contrato HTTP (`anadir_claves`, `anadidas`) y canal en cola
(R13, R14).

«Anadir» solo viaja por HTTP sincrono: el consumidor de `q-transfer`
registra sin pisar ni anadir aunque el sobre traiga la lista.

Sin red: `TestClient` con el pipeline sobre `SigridFake`, y los adaptadores
reales de cola y blob con el SDK sustituido (como F-002). Datos SINTETICOS.
"""
from __future__ import annotations

from application.pipelines.registro_pipeline import RegistroPipeline
from fastapi.testclient import TestClient
from interface_adapters.api.app import PeticionIn, build_app
from interface_adapters.queue.transfer_consumer import _resultado_fallido
from interface_adapters.resultado_json import resultado_a_dict
from tests.dobles import SettingsFake
from tests.test_f002_pipeline_fases import _sigrid

CLAVE = "501|20260302|1"


def _con_conflicto():
    cli = _sigrid()
    cli.partes.append({"ide": 700, "obride": 10, "ano": 2026, "mes": 3,
                       "cod": "PT26/00007"})
    cli.lineas.append({"ide": 4000, "hmoide": 700, "reside": 501,
                       "fec": 20260302, "horide": 1, "hora_codigo": "HL01",
                       "can": 5.0, "tot": 50.0, "pos": 64, "synckey": None})
    return cli


def _cuerpo(**extra) -> dict:
    cuerpo = {"obra": {"ide": 10, "codigo": "0100", "nombre": "Obra Uno"},
              "lineas": [{"registro_id": 1, "fecha_int": 20260302,
                          "recurso_ide": 501, "tipo_hora": "normal",
                          "horas": 8.0}],
              "pisar_claves": [], "usuario": "ana"}
    cuerpo.update(extra)
    return cuerpo


def _api(cli) -> TestClient:
    pipeline = RegistroPipeline(cliente=cli, settings=SettingsFake())
    return TestClient(build_app(SettingsFake(), pipeline=pipeline))


# ================================== R13 ================================== #

def test_f088_r13_peticion_sin_el_campo_lo_deja_vacio() -> None:
    p = PeticionIn.model_validate(_cuerpo())
    assert p.anadir_claves == []
    p2 = PeticionIn.model_validate(_cuerpo(anadir_claves=[CLAVE]))
    assert p2.anadir_claves == [CLAVE]


def test_f088_r13_ejecutar_con_anadir_claves_por_http() -> None:
    cli = _con_conflicto()
    r = _api(cli).post("/api/registro/ejecutar",
                       json=_cuerpo(anadir_claves=[CLAVE]))
    assert r.status_code == 200
    d = r.json()
    assert d["anadidas"] == [CLAVE] and d["pisadas"] == []
    (e,) = d["escritas"]
    assert e["junto_a"] == [4000]
    assert e["motivo"] == ("anadida: convive con la linea 4000 del parte "
                           "PT26/00007; no se piso")
    assert next(l for l in cli.lineas if l["ide"] == 4000)["can"] == 5.0


def test_f088_r13_ejecutar_sin_el_campo_como_hoy() -> None:
    cli = _con_conflicto()
    d = _api(cli).post("/api/registro/ejecutar", json=_cuerpo()).json()
    assert d["anadidas"] == [] and d["escritas"] == []
    assert [c["clave"] for c in d["pendientes_confirmacion"]] == [CLAVE]


def test_f088_r13_preflight_ignora_anadir_claves() -> None:
    cli = _con_conflicto()
    d = _api(cli).post("/api/registro/preflight",
                       json=_cuerpo(anadir_claves=[CLAVE])).json()
    assert [c["clave"] for c in d["conflictos"]] == [CLAVE]
    assert "escribir" not in cli.llamadas


def test_f088_r13_resultado_a_dict_lleva_anadidas() -> None:
    cli = _sigrid()
    r = RegistroPipeline(cliente=cli, settings=SettingsFake()).ejecutar(
        obra=cli.obras["0100"], lineas=[])
    d = resultado_a_dict(r)
    assert d["anadidas"] == []
    assert set(_resultado_fallido("x")) - {"error"} <= set(d)


# ================================== R14 ================================== #

def test_f088_r14_la_cola_no_anade(monkeypatch) -> None:
    from tests.test_f002_transfer_consumer import Montaje, _peticion

    cli = _con_conflicto()
    peticion = _peticion(lineas=[{"registro_id": 1, "fecha_int": 20260302,
                                  "recurso_ide": 501, "tipo_hora": "normal",
                                  "horas": 8.0}])
    peticion["anadir_claves"] = [CLAVE]
    m = Montaje(monkeypatch, cli, peticion=peticion)
    m.handler(m.mensaje)
    r = m.resultado_publicado()["resultado"]
    assert r["anadidas"] == [] and r["escritas"] == []
    assert [c["clave"] for c in r["pendientes_confirmacion"]] == [CLAVE]
    assert not any((l.get("synckey") or "") == "partes:1" for l in cli.lineas)
    assert next(l for l in cli.lineas if l["ide"] == 4000)["can"] == 5.0

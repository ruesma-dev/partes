# tests/test_f088_envio.py
"""F-088 · Envio de «anadir» a sv5 y su traza en sv4 (R15-R20).

  - `/api/aprobar/ejecutar` reparte `anadir_claves` por obra como
    `pisar_claves` (R15) y rechaza una clave que venga en las dos (R16).
  - `/api/aprobar/encolar` rechaza `anadir_claves`; el publicador la vacia
    siempre (R17).
  - `agregar_ejecucion` concatena `anadidas` (R18).
  - `marcar_registros_sigrid` guarda el `motivo` de la escrita (R19) y los
    textos de `conflicto` nombran las tres opciones (R20).

Sin red ni PostgreSQL: SQLite en memoria con el MISMO ORM y los dobles de
F-022 y F-002. Datos SINTETICOS.
"""
from __future__ import annotations

import json

from application.services.reparto_obras import agregar_ejecucion, listado_grupo
from infrastructure.database.parte_repository import ParteReviewRepository
from tests.dobles import FabricaSesionSqlite, estados_sigrid, sembrar_registros
from tests.test_f002_publisher import (
    PAYLOAD,
    publisher,  # noqa: F401  (fixture)
)
from tests.test_f022_aprobar_seleccion import (  # noqa: F401  (fixture)
    PERSONA_A,
    Sv5Falso,
    _codigo,
    _ejecutar,
    _encolar,
    _todos,
    ej_por_defecto,
    portal,
)
from tests.test_f022_reparto_obras import _escribir, _g, _linea

K = "501|20260302|1"
K2 = "502|20260303|1"


# ================================ R15 ================================ #

def test_f088_r15_una_obra_sin_prefijo_va_a_ella(portal) -> None:  # noqa: F811
    cliente, _f, ids, sv5, _p = portal()
    r = _ejecutar(cliente, ids["o10_a"], anadir_claves=[K])
    assert r.status_code == 200
    (p,) = sv5.ejecutadas
    assert p["anadir_claves"] == [K] and p["pisar_claves"] == []


def test_f088_r15_varias_obras_cada_una_las_suyas(portal) -> None:  # noqa: F811
    cliente, _f, ids, sv5, _p = portal()
    r = _ejecutar(cliente, ids["o10_a"] + ids["o20_a"], ambito=PERSONA_A,
                  pisar_claves=["obr-10::k1"],
                  anadir_claves=[f"obr-20::{K2}", "obr-99::kx"])
    assert r.status_code == 200
    assert [(_codigo(p), p["pisar_claves"], p.get("anadir_claves"))
            for p in sv5.ejecutadas] == [
        ("0100", ["k1"], None), ("0200", [], [K2])]


def test_f088_r15_sin_prefijo_con_varias_obras_es_422(portal) -> None:  # noqa: F811
    cliente, fabrica, ids, sv5, _p = portal()
    antes = estados_sigrid(fabrica, _todos(ids))
    r = _ejecutar(cliente, ids["o10_a"] + ids["o20_a"],
                  anadir_claves=["obr-10::k1", K])
    assert r.status_code == 422
    assert r.json()["ok"] is False  # Ciclo 1: superviviente de la campana
    assert r.json()["error"] == ("con varias obras, cada clave que añadir "
                                 "tiene que llevar su obra (<obra>::<clave>)")
    assert sv5.ejecutadas == []
    assert estados_sigrid(fabrica, _todos(ids)) == antes


def test_f088_r15_sin_anadir_el_payload_es_el_de_siempre(portal) -> None:  # noqa: F811
    """F-022 R33: preflight, ejecutar sin anadir y encolar no cambian."""
    cliente, _f, ids, sv5, publisher = portal()  # noqa: F811
    cliente.post("/api/aprobar/preflight",
                 json={"registro_ids": ids["o10_a"], "anadir_claves": [K]})
    _ejecutar(cliente, ids["o10_a"], pisar_claves=[K])
    _encolar(cliente, ids["o20_a"])
    for p in [*sv5.preflights, *sv5.ejecutadas,
              *(x for x, _u in publisher.publicadas)]:
        assert set(p) == {"obra", "lineas", "pisar_claves", "usuario"}


def test_f088_r15_la_traza_guarda_el_motivo_de_sv5(portal) -> None:  # noqa: F811
    def anadida(payload):
        r = ej_por_defecto(payload)
        for e in r["escritas"]:
            e["junto_a"] = [9001]
            e["motivo"] = ("anadida: convive con la linea 9001 del parte "
                           "PT26/00314; no se piso")
        r["anadidas"] = list(payload.get("anadir_claves") or [])
        return r
    cliente, fabrica, ids, _sv5, _p = portal(
        sv5=Sv5Falso(ejecutar_por_obra={"0100": anadida}))
    r = _ejecutar(cliente, ids["o10_a"][:1], anadir_claves=[K])
    assert r.json()["anadidas"] == [K]
    (estado, motivo, *_), = estados_sigrid(fabrica, ids["o10_a"][:1]).values()
    assert estado == "registrado"
    assert motivo.startswith("anadida: convive con la linea 9001")


# ================================ R16 ================================ #

def test_f088_r16_clave_en_pisar_y_en_anadir_es_422(portal) -> None:  # noqa: F811
    cliente, fabrica, ids, sv5, _p = portal()
    antes = estados_sigrid(fabrica, _todos(ids))
    r = _ejecutar(cliente, ids["o10_a"] + ids["o20_a"], ambito=PERSONA_A,
                  pisar_claves=[f"obr-10::{K}"],
                  anadir_claves=[f"obr-10::{K}"])
    assert r.status_code == 422
    assert r.json()["ok"] is False
    assert r.json()["error"] == ("una clave no puede pisarse y añadirse a "
                                 "la vez")
    assert sv5.ejecutadas == []
    assert estados_sigrid(fabrica, _todos(ids)) == antes


def test_f088_r16_una_obra_misma_clave_con_y_sin_prefijo_es_422(portal) -> None:  # noqa: F811
    cliente, _f, ids, sv5, _p = portal()
    r = _ejecutar(cliente, ids["o10_a"], pisar_claves=[K],
                  anadir_claves=[f"obr-10::{K}"])
    assert r.status_code == 422 and sv5.ejecutadas == []


def test_f088_r16_claves_distintas_si_viajan(portal) -> None:  # noqa: F811
    cliente, _f, ids, sv5, _p = portal()
    r = _ejecutar(cliente, ids["o10_a"], pisar_claves=[K],
                  anadir_claves=[K2])
    assert r.status_code == 200
    assert (sv5.ejecutadas[0]["pisar_claves"],
            sv5.ejecutadas[0]["anadir_claves"]) == ([K], [K2])


# ================================ R17 ================================ #

def test_f088_r17_encolar_con_anadir_es_422(portal) -> None:  # noqa: F811
    cliente, fabrica, ids, sv5, publisher = portal()  # noqa: F811
    antes = estados_sigrid(fabrica, _todos(ids))
    r = _encolar(cliente, ids["o10_a"], anadir_claves=["obr-10::k"])
    assert r.status_code == 422
    assert r.json()["ok"] is False
    assert r.json()["error"] == ("añadir no viaja por la cola: usa "
                                 "/api/aprobar/ejecutar")
    assert publisher.publicadas == [] and sv5.ejecutadas == []
    assert estados_sigrid(fabrica, _todos(ids)) == antes


def test_f088_r17_encolar_con_lista_vacia_sigue(portal) -> None:  # noqa: F811
    cliente, _f, ids, _sv5, publisher = portal()  # noqa: F811
    r = _encolar(cliente, ids["o10_a"], anadir_claves=[])
    assert r.status_code == 200 and len(publisher.publicadas) == 1


def test_f088_r17_el_sobre_lleva_siempre_anadir_vacia(publisher) -> None:  # noqa: F811
    for payload in (PAYLOAD, dict(PAYLOAD, anadir_claves=[K])):
        pid = publisher.publicar(payload, usuario="ana")
        sobre = json.loads(publisher._blob.descargar(
            "transfer", f"peticiones/{pid}.json").decode("utf-8"))
        assert sobre["anadir_claves"] == [] and sobre["pisar_claves"] == []


# ================================ R18 ================================ #

def test_f088_r18_agregar_concatena_anadidas() -> None:
    a = {"clave": "obr-10", "ok": True, "anadidas": ["k1"]}
    b = {"clave": "obr-20", "ok": True, "anadidas": ["k2", "k3"]}
    c = {"clave": "obr-30", "ok": False, "error": "x", "anadidas": None}
    assert agregar_ejecucion([a, b, c])["anadidas"] == ["k1", "k2", "k3"]
    assert agregar_ejecucion([a])["anadidas"] == ["k1"]
    assert agregar_ejecucion([a, {"clave": "obr-20", "ok": True}])[
        "anadidas"] == ["k1"]


# ================================ R19 ================================ #

def _repo():
    fabrica = FabricaSesionSqlite()
    ids = sembrar_registros(fabrica, cantidad=3)
    return ParteReviewRepository(fabrica), fabrica, ids


def _escrita(rid, **kw) -> dict:
    return dict({"registro_id": rid, "hmoide": 900, "hmores_ide": 5000 + rid,
                 "parte_cod": "PT26/00314"}, **kw)


def test_f088_r19_escrita_con_motivo_lo_guarda() -> None:
    repo, fabrica, ids = _repo()
    motivo = ("anadida: convive con la linea 9001 del parte PT26/00314; "
              "no se piso")
    repo.marcar_registros_sigrid(
        escritas=[_escrita(ids[0], motivo=motivo, junto_a=[9001]),
                  _escrita(ids[1], motivo="x" * 400), _escrita(ids[2])],
        omitidas=[], ya_registradas=[], usuario="ana")
    e = estados_sigrid(fabrica, ids)
    assert e[ids[0]][:2] == ("registrado", motivo)
    assert e[ids[1]][:2] == ("registrado", "x" * 255)
    assert e[ids[2]][:2] == ("registrado", None)


def test_f088_r19_sin_motivo_manda_motivo_ok_como_hoy() -> None:
    repo, fabrica, ids = _repo()
    repo.marcar_registros_sigrid(
        escritas=[_escrita(ids[0]), _escrita(ids[1], motivo="anadida: y")],
        omitidas=[], ya_registradas=[], usuario="ana",
        motivo_ok="[SIN-SESAME]")
    e = estados_sigrid(fabrica, ids)
    assert e[ids[0]][1] == "[SIN-SESAME]"
    assert e[ids[1]][1] == "anadida: y"


# ================================ R20 ================================ #

def test_f088_r20_motivo_de_conflicto_nombra_las_tres_opciones() -> None:
    repo, fabrica, ids = _repo()
    repo.marcar_registros_sigrid(
        escritas=[], omitidas=[], ya_registradas=[], usuario="ana",
        conflictos=[{"clave": K, "parte_cod": "PT26/00314",
                     "registros": [ids[0]]},
                    {"clave": K2, "parte_cod": None, "registros": [ids[1]]}])
    e = estados_sigrid(fabrica, ids)
    assert e[ids[0]][:2] == ("conflicto", (
        "ya hay lineas en Sigrid para ese dia y codigo de hora (parte "
        "PT26/00314): hay que decidir si se pisan, se anade la nueva o no "
        "se registra"))
    assert e[ids[1]][1].endswith(
        "codigo de hora: hay que decidir si se pisan, se anade la nueva o no "
        "se registra")


def test_f088_r20_listado_decide_si_se_pisa_se_anade_o_no() -> None:
    pf = {"ok": True, "acciones": [_escribir(1)],
          "conflictos": [{"clave": "k", "parte_cod": "PT26/00003",
                          "registros": [1]}]}
    (fila,) = listado_grupo(_g([_linea(1)]), pf)
    assert (fila["estado"], fila["motivo"]) == ("conflicto", (
        "ya hay una linea en Sigrid con el mismo codigo de hora (parte "
        "PT26/00003): decide si se pisa, se anade o no se registra"))

# ================================ R29 ================================ #

def test_f088_r29_architecture_describe_anadir() -> None:
    from pathlib import Path
    texto = (Path(__file__).resolve().parents[3] / "docs"
             / "ARCHITECTURE.md").read_text(encoding="utf-8")
    plano = " ".join(texto.split())
    for nombre in ("anadir_claves", "anadidas", "junto_a", "motivo",
                   "F-088"):
        assert nombre in texto, nombre
    assert "solo viaja por `/api/aprobar/ejecutar`" in plano
    assert "«Añadir» solo viaja por HTTP síncrono" in plano

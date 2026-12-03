# tests/test_f088_pipeline_anadir.py
"""F-088 · «Anadir» un conflicto en el pipeline de registro (R1-R12).

«Anadir» escribe la linea nueva con el `INSERT` de siempre, sin `pisadas`,
y no toca las que chocan: en Sigrid quedan las dos. La escrita confirmada
al releer lleva `junto_a` y `motivo`; la clave va en
`ResultadoRegistro.anadidas` y sale un INFO `[registro] anadida ...`.

Sin red: `SigridFake` de `tests/dobles.py` (y el de F-072 para la obra
agrupada). Datos SINTETICOS (obras, codigos y personas inventados; ni
nombres reales ni DNIs).
"""
from __future__ import annotations

import pytest
from application.services.pisado import (
    LIMITE_MOTIVO,
    MOTIVO_ANADIDA,
    motivo_anadida,
)
from interface_adapters.resultado_json import resultado_a_dict
from tests.test_f053_pipeline_pisado import (
    CERRADO,
    CLAVE,
    FECHA,
    HE,
    HMO,
    HN,
    IMPUTADO,
    MOTIVO_ENL_9001,
    MOTIVO_INC_9001,
    REC,
    _abierto,
    _cli,
    _espiar,
    _fila,
    _inc,
    _lin,
    _obra,
    _parte,
    _pipeline,
)

from tests import f072_comun as c72

CLAVE_CIV = f"{REC}|{FECHA}|30"
MOTIVO_9001 = ("anadida: convive con la linea 9001 del parte PT26/00314; "
               "no se piso")


def _anadir(cli, lineas=None, claves=(CLAVE,), pisar=(), usuario="ana"):
    return _pipeline(cli).ejecutar(
        obra=_obra(), lineas=lineas or [_lin(501)],
        pisar_claves=set(pisar), anadir_claves=set(claves), usuario=usuario)


# ============================ motivo (T2, R3) ============================ #

def test_f088_r3_motivo_singular() -> None:
    assert MOTIVO_ANADIDA == "anadida"
    assert motivo_anadida([9001], "PT26/00314") == MOTIVO_9001


def test_f088_r3_motivo_plural_ordenado_y_sin_repetir() -> None:
    assert motivo_anadida([9002, 9001, 9002], "PT26/00314") == (
        "anadida: conviven con las lineas 9001, 9002 del parte PT26/00314; "
        "no se piso")


def test_f088_r3_motivo_sin_parte_y_recortado() -> None:
    assert motivo_anadida([9001], None) == (
        "anadida: convive con la linea 9001 del parte ?; no se piso")
    largo = motivo_anadida([9001], "PT26/" + "9" * 400)
    assert len(largo) == LIMITE_MOTIVO == 255
    assert largo.startswith("anadida: convive con la linea 9001 del parte ")
    corto = motivo_anadida(list(range(9001, 9004)), "PT26/00314")
    assert corto.isascii() and len(corto) < 255


# ===================== R1, R2: inserta y no toca nada ===================== #

def test_f088_r1_inserta_sin_pisadas_y_sin_sentencia_sobre_la_otra() -> None:
    cli = _abierto(_fila(9001))
    enviadas = _espiar(cli)
    r = _anadir(cli)
    assert [s["op"] for s in enviadas] == ["insert"]
    assert enviadas[0]["pisadas"] == []
    assert enviadas[0]["synckey"] == "partes:501"
    assert all(s.get("ide") != 9001 for s in enviadas)
    assert r.pisadas == [] and r.pendientes_confirmacion == []
    assert [e["registro_id"] for e in r.escritas] == [501]


def test_f088_r2_la_que_choca_conserva_can_y_tot() -> None:
    previa = _fila(9001, synckey="porcentajes:7")
    cli = _abierto(previa)
    r = _anadir(cli)
    assert cli.lineas[0] == previa
    assert r.anuladas == 0
    del_dia = [(l["ide"], l["can"]) for l in cli.lineas
               if l["reside"] == REC and l["fec"] == FECHA
               and l["horide"] == HN]
    assert del_dia == [(9001, 8.0), (r.escritas[0]["hmores_ide"], 8.0)]


def test_f088_r2_anadir_no_relee_pisadas() -> None:
    cli = _abierto(_fila(9001))
    _anadir(cli)
    assert cli.ides_leidos == []


# ======================= R3: junto_a, motivo, anadidas ===================== #

def test_f088_r3_escrita_con_junto_a_y_clave_en_anadidas() -> None:
    cli = _abierto(_fila(9001))
    r = _anadir(cli)
    (e,) = r.escritas
    assert e["junto_a"] == [9001]
    assert e["motivo"] == MOTIVO_9001
    assert r.anadidas == [CLAVE]
    d = resultado_a_dict(r)
    assert d["anadidas"] == [CLAVE]
    assert d["escritas"][0]["junto_a"] == [9001]


def test_f088_r3_varias_lineas_que_chocan_plural() -> None:
    cli = _cli(partes=[_parte(HMO, "PT26/00314"), _parte(905, "PT26/00400")],
               lineas=[_fila(9003), _fila(9001, 905),
                       _fila(9002, synckey="partes:480", tex="")])
    r = _anadir(cli)
    (e,) = r.escritas
    assert e["junto_a"] == [9001, 9002, 9003]
    assert e["motivo"].startswith(
        "anadida: conviven con las lineas 9001, 9002, 9003 del parte ")
    assert e["motivo"].endswith("; no se piso")
    assert [l["can"] for l in cli.lineas[:3]] == [8.0, 8.0, 8.0]


def test_f088_r3_dos_registros_de_la_misma_clave() -> None:
    cli = _abierto(_fila(9001))
    r = _anadir(cli, lineas=[_lin(501, horas=4.0), _lin(502, horas=4.0)])
    assert [(e["registro_id"], e["junto_a"]) for e in r.escritas] == [
        (501, [9001]), (502, [9001])]
    assert r.anadidas == [CLAVE]


def test_f088_r3_solo_la_anadida_lleva_junto_a() -> None:
    """Otra linea de la misma peticion sin conflicto sale como siempre."""
    cli = _abierto(_fila(9001))
    r = _anadir(cli, lineas=[_lin(501), _lin(502, fecha_int=FECHA + 1)])
    por_id = {e["registro_id"]: e for e in r.escritas}
    assert por_id[501]["junto_a"] == [9001]
    assert "junto_a" not in por_id[502] and "motivo" not in por_id[502]


# ============================ R4: clave ambigua ============================ #

def test_f088_r4_clave_en_las_dos_listas_no_se_escribe(caplog) -> None:
    cli = _abierto(_fila(9001))
    with caplog.at_level("INFO"):
        r = _anadir(cli, pisar=(CLAVE,))
    assert "escribir" not in cli.llamadas
    assert [c.clave for c in r.pendientes_confirmacion] == [CLAVE]
    assert r.escritas == [] and r.pisadas == [] and r.anadidas == []
    assert cli.lineas == [_fila(9001)]
    (w,) = [rec for rec in caplog.records
            if "decision_ambigua" in rec.getMessage()]
    assert w.levelname == "WARNING"
    assert w.getMessage() == f"[registro] decision_ambigua clave={CLAVE}"


def test_f088_r4_la_ambigua_no_frena_a_las_demas() -> None:
    otra = f"{REC}|{FECHA + 1}|{HN}"
    cli = _abierto(_fila(9001), _fila(9002, fec=FECHA + 1))
    r = _anadir(cli, lineas=[_lin(501), _lin(502, fecha_int=FECHA + 1)],
                claves=(CLAVE, otra), pisar=(CLAVE,))
    assert [c.clave for c in r.pendientes_confirmacion] == [CLAVE]
    assert r.anadidas == [otra]
    assert [e["registro_id"] for e in r.escritas] == [502]


def test_f088_r4_ambigua_sin_conflicto_se_escribe_sin_warning(caplog) -> None:
    """R4 enmendado (ciclo 1): sin conflicto no hay lineas que retener."""
    cli = _abierto(_fila(9001, can=0.0))
    enviadas = _espiar(cli)
    with caplog.at_level("INFO"):
        r = _anadir(cli, pisar=(CLAVE,))
    assert [e["registro_id"] for e in r.escritas] == [501]
    assert "junto_a" not in r.escritas[0]
    assert r.pendientes_confirmacion == [] and r.anadidas == []
    assert [s["op"] for s in enviadas] == ["insert"]
    assert not [rec for rec in caplog.records
                if "decision_ambigua" in rec.getMessage()]


# ===================== R5: la clave ya no es conflicto ===================== #

def test_f088_r5_clave_sin_conflicto_se_escribe_como_siempre() -> None:
    cli = _abierto(_fila(9001, can=0.0))
    enviadas = _espiar(cli)
    r = _anadir(cli)
    (e,) = r.escritas
    assert "junto_a" not in e and "motivo" not in e
    assert r.anadidas == [] and [s["op"] for s in enviadas] == ["insert"]


def test_f088_r5_clave_que_no_existe_no_cambia_nada() -> None:
    cli = _abierto(_fila(9001))
    r = _anadir(cli, claves=(f"{REC}|{FECHA}|{HE}", "basura"))
    assert [c.clave for c in r.pendientes_confirmacion] == [CLAVE]
    assert r.escritas == [] and r.anadidas == []
    assert "escribir" not in cli.llamadas


# ===================== R6: las omisiones de hoy mandan ===================== #

def test_f088_r6_parte_cerrado_se_omite_aunque_se_pida_anadir() -> None:
    cli = _abierto(_fila(9002, 905), cerrado=CERRADO)
    r = _anadir(cli)
    (om,) = r.omitidas
    assert om["motivo"].startswith("parte_cerrado: ")
    assert r.escritas == [] and r.anadidas == []
    assert "escribir" not in cli.llamadas


def test_f088_r6_incidencia_en_sigrid_se_omite() -> None:
    cli = _abierto(_fila(9001, horide=30, can=0.0))
    r = _anadir(cli, lineas=[_inc(1)], claves=(CLAVE_CIV,))
    assert r.omitidas == [{"registro_id": 1, "motivo": MOTIVO_INC_9001}]
    assert r.escritas == [] and r.anadidas == []


def test_f088_r6_linea_enlazada_se_omite() -> None:
    cli = _abierto(_fila(9001, enlazada=True))
    r = _anadir(cli, lineas=[_lin(1)])
    assert r.omitidas == [{"registro_id": 1, "motivo": MOTIVO_ENL_9001}]
    assert r.escritas == [] and r.anadidas == []
    assert cli.lineas == [_fila(9001, enlazada=True)]


# ================== R7: guarda de parte abierto y relectura ================= #

def test_f088_r7_parte_cerrado_al_escribir_sale_parte_no_abierto(caplog) -> None:
    cli = _abierto(_fila(9001))
    cli.cerrar_al_escribir = {HMO: CERRADO}
    with caplog.at_level("INFO"):
        r = _anadir(cli)
    assert r.escritas == []
    (om,) = r.omitidas
    assert om["motivo"].startswith(
        "parte_no_abierto: el parte PT26/00314 ya no esta En registro")
    assert "junto_a" not in om
    assert "[registro] anadida " not in caplog.text
    assert cli.lineas[0]["can"] == 8.0


def test_f088_r7_no_escrita_sin_parte_cerrado() -> None:
    cli = _abierto(_fila(9001))
    original = cli.escribir
    cli.escribir = lambda sts: original(
        [s for s in sts if s["op"] != "insert"])
    r = _anadir(cli)
    (om,) = r.omitidas
    assert om["motivo"].startswith("no_escrita: ")
    assert r.escritas == []


# ============================ R8: INFO de rastro ============================ #

def test_f088_r8_info_por_anadida_sin_nombres_ni_tex(caplog) -> None:
    cli = _cli(partes=[_parte(HMO, "PT26/00314")],
               lineas=[_fila(9003, synckey="porcentajes:7"), _fila(9001),
                       _fila(9002, synckey="partes:480")])
    with caplog.at_level("INFO"):
        r = _anadir(cli)
    (e,) = r.escritas
    (rec,) = [x for x in caplog.records
              if x.getMessage().startswith("[registro] anadida ")]
    assert rec.levelname == "INFO"
    assert rec.getMessage() == (
        f"[registro] anadida registro_id=501 hmores_ide={e['hmores_ide']} "
        f"hmoide=900 junto_a=9001,9002,9003 origen=manual,partes,ajena "
        f"usuario=ana")
    assert "Persona" not in caplog.text and "nota-adm" not in caplog.text


# ===================== R9: pisar y no registrar no cambian ================== #

def _caracterizar(cli_f, **kw):
    import logging
    registros: list[str] = []

    class _H(logging.Handler):
        def emit(self, record):
            if "ts=" not in record.getMessage():
                registros.append(f"{record.levelname} {record.getMessage()}")

    h = _H(level=logging.INFO)
    log = logging.getLogger("application.pipelines.registro_pipeline")
    nivel = log.level
    log.addHandler(h)
    log.setLevel(logging.INFO)
    try:
        cli = cli_f()
        enviadas = _espiar(cli)
        r = _pipeline(cli).ejecutar(obra=_obra(), lineas=[_lin(501)],
                                    usuario="ana", **kw)
    finally:
        log.removeHandler(h)
        log.setLevel(nivel)
    return enviadas, resultado_a_dict(r), registros, cli.lineas


@pytest.mark.parametrize("pisar", [{CLAVE}, set()], ids=["pisar", "no-registrar"])
def test_f088_r9_sin_anadir_todo_igual(pisar) -> None:
    def cli_f():
        return _abierto(_fila(9001), _fila(9003, horide=HE, can=2.0))
    base = _caracterizar(cli_f, pisar_claves=pisar)
    for kw in ({"anadir_claves": None}, {"anadir_claves": set()}):
        assert _caracterizar(cli_f, pisar_claves=pisar, **kw) == base
    enviadas, d, logs, lineas = base
    assert d["anadidas"] == []
    assert not any("anadida" in m or "decision_ambigua" in m for m in logs)
    if pisar:
        assert [s["op"] for s in enviadas] == ["anular", "insert"]
        assert d["pisadas"] == [CLAVE] and d["anuladas"] == 1
        (e,) = d["escritas"]
        assert set(e) == {"registro_id", "hmoide", "parte_cod",
                          "hora_codigo", "can", "tot", "caa_cod",
                          "hmores_ide"}
        assert lineas[0]["can"] == 0.0
    else:
        assert enviadas == [] and d["escritas"] == []
        assert [c["clave"] for c in d["pendientes_confirmacion"]] == [CLAVE]
        assert lineas[0]["can"] == 8.0


def test_f088_r9_pisar_una_y_anadir_otra_en_la_misma_peticion() -> None:
    """Cada clave sigue su decision: la pisada con su `anular`, la anadida
    sin el."""
    otra = f"{REC}|{FECHA + 1}|{HN}"
    cli = _abierto(_fila(9001), _fila(9002, fec=FECHA + 1))
    enviadas = _espiar(cli)
    r = _anadir(cli, lineas=[_lin(501), _lin(502, fecha_int=FECHA + 1)],
                claves=(otra,), pisar=(CLAVE,))
    assert [(s["op"], s.get("ide"), s.get("pisadas")) for s in enviadas] == [
        ("anular", 9001, None), ("insert", None, [9001]),
        ("insert", None, [])]
    assert r.pisadas == [CLAVE] and r.anadidas == [otra]
    assert r.anuladas == 1
    por_id = {e["registro_id"]: e for e in r.escritas}
    assert "junto_a" not in por_id[501] and por_id[502]["junto_a"] == [9002]
    assert [l["can"] for l in cli.lineas[:2]] == [0.0, 8.0]


# ======================== R10: obra agrupada (F-072) ======================== #

def test_f088_r10_obra_agrupada_solo_la_misma_partida() -> None:
    def fila(ide, paride):
        return {"ide": ide, "hmoide": 900, "reside": 501, "fec": c72.FECHA,
                "horide": c72.HL, "hora_codigo": "HL01", "can": 8.0,
                "tot": 80.0, "pos": 64, "synckey": "partes:999",
                "caaide": 0, "paride": paride, "tex": None,
                "enlazada": False}
    cli = c72.ClienteF072(
        partes=[{"ide": 900, "obride": c72.VARO.ide, "ano": 2026, "mes": 11,
                 "cod": "PT26/00900", "emp": 1, "est": 1}],
        lineas=[fila(7001, 91012), fila(7002, 91013)])
    from application.pipelines.registro_pipeline import RegistroPipeline
    clave = f"501|{c72.FECHA}|{c72.HL}"
    r = RegistroPipeline(cliente=cli, settings=c72.SettingsF072()).ejecutar(
        obra=c72.VARO, lineas=[c72.linea(1, 91012, "var")],
        anadir_claves={clave}, usuario="ana")
    (e,) = r.escritas
    assert e["junto_a"] == [7001] and r.anadidas == [clave]
    assert [l["can"] for l in cli.lineas[:2]] == [8.0, 8.0]
    assert cli.con_partida_pedida and all(cli.con_partida_pedida)


# ================== R11, R12: despues de anadir (D3 a) ================== #

def test_f088_r11_reaprobar_la_anadida_es_ya_registrado() -> None:
    cli = _abierto(_fila(9001))
    _anadir(cli)
    antes = [dict(l) for l in cli.lineas]
    r = _pipeline(cli).ejecutar(obra=_obra(), lineas=[_lin(501)])
    assert r.ya_registradas == [501]
    assert r.pendientes_confirmacion == [] and r.escritas == []
    assert cli.lineas == antes


def test_f088_r12_otra_linea_despues_choca_con_las_dos() -> None:
    cli = _abierto(_fila(9001))
    nueva = _anadir(cli).escritas[0]["hmores_ide"]
    r = _pipeline(cli).ejecutar(obra=_obra(), lineas=[_lin(502)])
    (c,) = r.pendientes_confirmacion
    assert c.clave == CLAVE
    assert sorted(ls.ide for ls in c.lineas) == sorted([9001, nueva])
    assert r.escritas == []


def test_f088_r1_todo_bajo_el_lock() -> None:
    import threading
    lock = threading.Lock()
    cli = _abierto(_fila(9001))
    cli.vigilar_lock(lock)
    r = _pipeline(cli, lock=lock).ejecutar(
        obra=_obra(), lineas=[_lin(501)], anadir_claves={CLAVE})
    assert r.anadidas == [CLAVE]


def test_f088_r6_imputado_tambien_manda() -> None:
    cli = _abierto(_fila(9002, 905), cerrado=IMPUTADO)
    r = _anadir(cli)
    assert r.omitidas[0]["motivo"].startswith("parte_cerrado: ")

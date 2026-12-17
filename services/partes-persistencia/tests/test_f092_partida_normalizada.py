# tests/test_f092_partida_normalizada.py
"""F-092 · R1–R10: la partida leida que no casa por `norm_cod`.

Orden de `_match_codigo_leido` (design §3), cada paso solo si el anterior
no vio NINGUN candidato:

  1. `'literal'`: la busqueda de hoy con `norm_cod` (R1).
  2. `'forma'`: la misma busqueda con `forma_partida` en los dos lados
     (R2–R4).

Enmienda del 2026-12-12 (PARADA 2, el humano): no hay paso 3. `C1` es `CI`
mal leido, asi que «C1.8» vale lo mismo que «CI.8» y «CI.08», nunca
`CI.1.8` (R5, R6); cada grupo detras de CI son dos digitos con el 0 a veces
omitido y a veces una letra detras (`2A` = `02A`).

Con la linea congelada, el paso 2 solo vale si da la partida que ya tiene
(R9). Los casos literales son los medidos el 2026-12-11 (M0) en las
obras 0720 y 0721. Sin red ni base real: hojas en memoria y, para el
repositorio, el ORM sobre SQLite.
"""
from __future__ import annotations

import logging
import time

import pytest
from application.services import partida_conciliador as pc
from application.services.juntar_lineas import clave_partida
from application.services.partida_catalog import PartidaNodo
from application.services.partida_conciliador import (
    PartidaConciliador,
    _match_codigo_leido,
    forma_partida,
    norm_cod,
)


def _hoja(ide: int, cod: str, categoria: str = "CI") -> PartidaNodo:
    return PartidaNodo(ide=ide, padide=None, cod=cod, res=f"RES {cod}",
                       tex=None, categoria=categoria, es_hoja=True)


# Las hojas de ejemplo de la spec mas las que R7 exige que sigan casando.
HOJAS = [
    _hoja(13, "CI.1.3"), _hoja(18, "CI.1.8"), _hoja(19, "CI.1.9"),
    _hoja(28, "CI.2.8"), _hoja(31, "CI.03A.1"),
    _hoja(401, "C04.01"), _hoja(1101, "CD1.01", "CD"), _hoja(501, "CO.1"),
    _hoja(6, "CI0.01.01"), _hoja(7, "CI_F1.01.01"), _hoja(8, "CI.1.19A1"),
]
POR_COD = {h.cod: h for h in HOJAS}


def _cod(resultado) -> tuple[str | None, str | None]:
    nodo, regla = resultado
    return (nodo.cod if nodo is not None else None, regla)


# ------------------------------------------------------------ forma -------

@pytest.mark.parametrize("cod, forma", [
    ("CT. 1. 8", ("CI", "1", "8")),
    ("CT.1.8", ("CI", "1", "8")),
    ("CJ.1.8", ("CI", "1", "8")),
    ("Cl.01.08", ("CI", "1", "8")),
    ("C1.01.08", ("CI", "1", "8")),
    ("C|.1.8", ("CI", "1", "8")),
    ("ci.1.8", ("CI", "1", "8")),
    ("CI1.9", ("CI", "1", "9")),
    ("CI.3A.1", ("CI", "3A", "1")),
    ("CI.03A.1", ("CI", "3A", "1")),
    ("CI0.01.01", ("CI", "0", "1", "1")),
    ("CJ28", ("CI", "28")),
    ("C.1.2.8", ("C", "1", "2", "8")),
    ("C04.01", ("C04", "1")),
    ("CD.1.8", ("CD", "1", "8")),
    ("CO.1.8", ("CO", "1", "8")),
    ("01.08", ("1", "8")),
    ("CT 0 10", ("CI", "0", "10")),
    ("00", ("0",)),
    ("", ()),
    (None, ()),
])
def test_f092_r2_forma_partida(cod, forma) -> None:
    assert forma_partida(cod) == forma


# -------------------------------------------------------------- R1 --------

@pytest.mark.parametrize("leida", ["CI.1.8", "CI.01.08", "CI 1 8"])
def test_f092_r1_lo_literal_casa_como_hoy(leida) -> None:
    assert _cod(_match_codigo_leido(leida, HOJAS)) == ("CI.1.8", "literal")


def test_f092_r1_lo_literal_gana_a_la_forma() -> None:
    hojas = HOJAS + [_hoja(100, "CL.1.8")]
    assert _cod(_match_codigo_leido("Cl.1.8", hojas)) == ("CL.1.8", "literal")


def test_f092_r1_ambiguo_literal_no_intenta_nada_mas(monkeypatch) -> None:
    llamadas: list[str] = []

    def espia(cod):
        llamadas.append(cod)
        return ()

    monkeypatch.setattr(pc, "forma_partida", espia)
    assert _match_codigo_leido("CI.1", HOJAS) == (None, None)
    assert llamadas == []


def test_f092_r1_vacio_no_casa() -> None:
    assert _match_codigo_leido("", HOJAS) == (None, None)
    assert _match_codigo_leido(" . ", HOJAS) == (None, None)


# ---------------------------------------------------------- R2, R3 --------

@pytest.mark.parametrize("leida, hoja", [
    ("CT. 1. 8", "CI.1.8"), ("CT.1.8", "CI.1.8"), ("CJ.1.8", "CI.1.8"),
    ("Cl.01.08", "CI.1.8"), ("C1.01.08", "CI.1.8"), ("C|.1.8", "CI.1.8"),
    ("CT. 1. 3", "CI.1.3"), ("CT.2.8", "CI.2.8"), ("C1.2.8", "CI.2.8"),
    ("CI1.9", "CI.1.9"), ("CI.3A.1", "CI.03A.1"),
])
def test_f092_r3_casos_medidos_casan_por_forma(leida, hoja) -> None:
    assert _cod(_match_codigo_leido(leida, HOJAS)) == (hoja, "forma")


def test_f092_r2_forma_tambien_por_prefijo_unico() -> None:
    hojas = [_hoja(181, "CI.1.8.1"), _hoja(28, "CI.2.8")]
    assert _cod(_match_codigo_leido("CT.1.8", hojas)) == ("CI.1.8.1", "forma")


def test_f092_r2_igual_unica_gana_al_prefijo() -> None:
    hojas = [_hoja(18, "CI.1.8"), _hoja(181, "CI.1.8.1")]
    assert _cod(_match_codigo_leido("CT.1.8", hojas)) == ("CI.1.8", "forma")


# -------------------------------------------------------------- R4 --------

def test_f092_r4_dos_iguales_por_forma_queda_sin() -> None:
    hojas = [_hoja(100, "CL.1.8"), _hoja(101, "CT.1.8")]
    assert _match_codigo_leido("CJ.1.8", hojas) == (None, None)


def test_f092_r4_dos_por_prefijo_queda_sin() -> None:
    hojas = [_hoja(181, "CI.1.8.1"), _hoja(182, "CI.1.8.2")]
    assert _match_codigo_leido("CT.1.8", hojas) == (None, None)


def test_f092_r4_c1_8_ambiguo_queda_sin() -> None:
    hojas = [_hoja(81, "CI.8.1"), _hoja(82, "CI.8.2")]
    assert _match_codigo_leido("C1.8", hojas) == (None, None)


# -------------------------------------------------------------- R5 --------

@pytest.mark.parametrize("hoja", ["CI.08", "CI.8"])
@pytest.mark.parametrize("leida", ["C1.8", "C1 08", "c1-8", "C1.08", "Cl.8"])
def test_f092_r5_c1_es_ci(leida, hoja) -> None:
    hojas = HOJAS + [_hoja(80, hoja), _hoja(800, "CI.80")]
    assert _cod(_match_codigo_leido(leida, hojas)) == (hoja, "forma")


@pytest.mark.parametrize("hojas", [
    HOJAS, [_hoja(18, "CI.1.8")], [_hoja(18, "CI.01.08")],
    [_hoja(181, "CI.1.8.1")],
])
@pytest.mark.parametrize("leida", ["C1.8", "C1 08", "c1-8", "C1.08", "Cl.8"])
def test_f092_r5_c1_8_nunca_es_ci_1_8(leida, hojas) -> None:
    assert _match_codigo_leido(leida, hojas) == (None, None)


def test_f092_r5_c1_8_por_prefijo_unico() -> None:
    hojas = [_hoja(81, "CI.08.01"), _hoja(18, "CI.1.8")]
    assert _cod(_match_codigo_leido("C1.8", hojas)) == ("CI.08.01", "forma")


@pytest.mark.parametrize("leida, hoja", [
    ("CI.2A.1", "CI.02A.1"), ("CI.02A.1", "CI.2A.1"), ("C1.2A", "CI.02A"),
])
def test_f092_r5_grupo_con_letra_y_cero_omitido(leida, hoja) -> None:
    hojas = HOJAS + [_hoja(21, hoja)]
    assert _cod(_match_codigo_leido(leida, hojas)) == (hoja, "forma")


# -------------------------------------------------------------- R6 --------

@pytest.mark.parametrize("leida", ["CI.8", "CI8", "CT.8", "CJ.8", "C18"])
def test_f092_r6_sin_hoja_ci_8_queda_sin(leida) -> None:
    hojas = HOJAS + [_hoja(800, "CI.80"), _hoja(181, "CI.18")]
    assert _match_codigo_leido(leida, hojas) == (None, None)


@pytest.mark.parametrize("leida, regla", [
    ("CI.8", "literal"), ("CI8", "forma"), ("CT.8", "forma"),
    ("CJ.8", "forma"), ("C18", "forma"),
])
def test_f092_r6_con_hoja_ci_08_casa(leida, regla) -> None:
    hojas = HOJAS + [_hoja(80, "CI.08"), _hoja(181, "CI.18")]
    assert _cod(_match_codigo_leido(leida, hojas)) == ("CI.08", regla)


# -------------------------------------------------------------- R7 --------

@pytest.mark.parametrize("leida", ["CD.1.8", "CP.1.8", "CO.1.8", "01.08",
                                   "CT 0 10", "CJ28", "C.1.2.8"])
def test_f092_r7_lo_demas_queda_sin(leida) -> None:
    assert _match_codigo_leido(leida, HOJAS) == (None, None)


@pytest.mark.parametrize("cod", ["C04.01", "CD1.01", "CO.1", "CI0.01.01",
                                 "CI_F1.01.01", "CI.1.19A1"])
def test_f092_r7_las_demas_hojas_siguen_casando_consigo(cod) -> None:
    assert _cod(_match_codigo_leido(cod, HOJAS)) == (cod, "literal")


# -------------------------------------------------------------- R8 --------

def test_f092_r8_norm_cod_y_clave_partida_intactos() -> None:
    assert norm_cod("Cl.01.08") == ("CL", "1", "8")
    assert norm_cod("CT. 1. 8") == ("CT", "1", "8")
    assert norm_cod("03.09") == ("3", "9")
    assert clave_partida(None, "Cl.01.08") == ("sin", ("CL", "1", "8"))
    assert clave_partida(None, "CT.1.8") != clave_partida(None, "CI.1.8")


# -------------------------------------------------------------- R9 --------

@pytest.mark.parametrize("leida", ["CT. 1. 8", "C1.1.8"])
def test_f092_r9_congelada_conserva_su_partida(leida) -> None:
    nodo, _ = _match_codigo_leido(leida, HOJAS, congelada=True,
                                  partida_actual=18)
    assert nodo is POR_COD["CI.1.8"]


@pytest.mark.parametrize("actual", [None, 13])
@pytest.mark.parametrize("leida", ["CT. 1. 8", "C1.1.8"])
def test_f092_r9_congelada_no_gana_otra_partida(leida, actual) -> None:
    assert _match_codigo_leido(leida, HOJAS, congelada=True,
                               partida_actual=actual) == (None, None)


def test_f092_r9_congelada_y_literal_como_hoy() -> None:
    assert _cod(_match_codigo_leido("CI.1.8", HOJAS, congelada=True,
                                    partida_actual=13)) == ("CI.1.8", "literal")


# ------------------------------------------------------- casar (R3, R9, R10)

OBRA = 720


def _conciliador() -> PartidaConciliador:
    c = PartidaConciliador(repository=None, lookup=None)
    ci = [h for h in HOJAS if h.categoria == "CI"]
    cd = [h for h in HOJAS if h.categoria == "CD"]
    c._cache[OBRA] = (time.time(), {"CI": ci, "CD": cd})
    return c


def _reg(rid: int, leida: str, metodo: str | None = "sin", **extra) -> dict:
    return {"registro_id": rid, "obra_ide": OBRA, "obra_codigo": "0720",
            "categoria": "PEON", "nombre": "ANA UNO",
            "partida_match_method": metodo, "partida_leida": leida, **extra}


def test_f092_r10_una_sin_guardada_pasa_a_parte(caplog) -> None:
    with caplog.at_level(logging.INFO,
                         logger="application.services.partida_conciliador"):
        [u] = _conciliador().casar([_reg(1, "CT.1.8")])
    assert u == {"registro_id": 1, "partida_ide": 18, "partida_cod": "CI.1.8",
                 "partida_res": "RES CI.1.8", "partida_capitulo": "CI",
                 "partida_match_method": "parte", "partida_match_score": 1.0}
    info = [r for r in caplog.records if r.levelno == logging.INFO
            and "casada por" in r.getMessage()]
    assert len(info) == 1
    assert info[0].getMessage() == (
        "[partida-concil] registro=1 obra=720: partida leida 'CT.1.8' "
        "casada por forma con CI.1.8")


def test_f092_r5_c1_8_sin_hoja_ci_8_sigue_sin() -> None:
    [u] = _conciliador().casar([_reg(2, "C1.8")])
    assert u["partida_ide"] is None and u["partida_match_method"] == "sin"


def test_f092_r3_lo_literal_no_deja_log_nuevo(caplog) -> None:
    with caplog.at_level(logging.INFO,
                         logger="application.services.partida_conciliador"):
        [u] = _conciliador().casar([_reg(3, "CI.1.8")])
    assert u["partida_ide"] == 18
    assert not any("casada por" in r.getMessage() for r in caplog.records)


def test_f092_r10_manual_no_se_toca() -> None:
    assert _conciliador().casar([_reg(4, "CT.1.8", metodo="manual")]) == []


# F-095 (D3 a): `casar` ya no toca las congeladas en ningun paso, asi que
# R9 se cumple sin update: la linea se queda con lo que tiene ('sin' sigue
# 'sin'; la casada por forma conserva su partida). De punta a punta, abajo.

def test_f092_r9_registrada_y_sin_sigue_sin() -> None:
    assert _conciliador().casar([_reg(5, "CT. 1. 8", congelada=True,
                                      partida_ide=None)]) == []


def test_f092_r9_congelada_casada_por_forma_conserva() -> None:
    assert _conciliador().casar([_reg(6, "CT. 1. 8", metodo="parte",
                                      congelada=True, partida_ide=18)]) == []


def test_f092_r9_sin_claves_de_congelacion_no_esta_congelada() -> None:
    [u] = _conciliador().casar([_reg(7, "CT. 1. 8", partida_ide=13)])
    assert u["partida_ide"] == 18


# ------------------------------------------------- repositorio (T11, R9) --

def _sembrar_repositorio():
    from infrastructure.database.orm_models import ParteRegistroOrm
    from infrastructure.database.sqlalchemy_parte_repository import (
        SqlAlchemyParteRepository,
    )
    from tests.dobles import FabricaSesionSqlite, sembrar_lineas

    fabrica = FabricaSesionSqlite()
    pendiente = sembrar_lineas(
        fabrica, [{"estado": None}, {"estado": "registrado"},
                  {"estado": "encolado"}, {"estado": "dedicacion"},
                  {"estado": "error"}],
        document_id="d-pend", obra_ide=OBRA)
    aprobado = sembrar_lineas(fabrica, [{"estado": None}],
                              document_id="d-apr", aprobado=True,
                              obra_ide=OBRA)
    with fabrica.create_session() as s:
        for rid in pendiente + aprobado:
            s.get(ParteRegistroOrm, rid).partida = "CT. 1. 8"
            s.get(ParteRegistroOrm, rid).partida_match_method = "sin"
        reg = s.get(ParteRegistroOrm, pendiente[2])
        reg.partida_ide, reg.partida_match_method = 18, "parte"
        s.commit()
    return fabrica, SqlAlchemyParteRepository(fabrica), pendiente, aprobado


def test_f092_r9_repositorio_devuelve_congelada_y_partida() -> None:
    _, repo, pendiente, aprobado = _sembrar_repositorio()
    filas = {f["registro_id"]: f for f in repo.fetch_registros_para_partida()}
    assert [filas[i]["congelada"] for i in pendiente] == [
        False, True, True, True, False]
    assert filas[aprobado[0]]["congelada"] is True
    assert [filas[i]["partida_ide"] for i in pendiente + aprobado] == [
        None, None, 18, None, None, None]
    assert filas[pendiente[0]]["partida_leida"] == "CT. 1. 8"


def test_f092_r9_r10_repositorio_y_conciliador_de_punta_a_punta() -> None:
    from infrastructure.database.orm_models import ParteRegistroOrm

    fabrica, repo, pendiente, aprobado = _sembrar_repositorio()
    c = _conciliador()
    c._repository = repo
    c.conciliar_todos()
    with fabrica.create_session() as s:
        estado = {rid: (s.get(ParteRegistroOrm, rid).partida_match_method,
                        s.get(ParteRegistroOrm, rid).partida_ide)
                  for rid in pendiente + aprobado}
    assert estado == {
        pendiente[0]: ("parte", 18),   # pendiente: casa por forma (R10)
        pendiente[1]: ("sin", None),   # registrada y 'sin': sigue 'sin' (R9)
        pendiente[2]: ("parte", 18),   # encolada ya casada: la conserva
        pendiente[3]: ("sin", None),   # dedicacion: congelada
        pendiente[4]: ("parte", 18),   # 'error' no congela
        aprobado[0]: ("sin", None),    # parte aprobado: congelada
    }

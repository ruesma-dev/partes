# tests/test_f095_desempate_oficio.py
"""F-095 · desempate del casado por categoria (D1 b), copia de sv4.

La misma tabla que la de sv3: `partida_matcher.py` es gemelo byte a byte
(F-095 D2) y sv4 lo usa en el alta manual de lineas, asi que su copia se
prueba con su propia suite (la campana de mutacion de sv4 solo corre esta).

Cuando dos hojas empatan en `match_partida` (misma puntuacion y ninguna con
el rol exacto), gana la del OFICIO concreto sobre la del rango generico
(OFICIAL, PEON, AYUDANTE, OPERARIO). Antes ganaba la que salia antes en el
orden de codigos, que depende de como se escriban: con «CI.1.9»/«CI.1.10»
ganaba GRUISTA por casualidad y con «CI.01.09»/«CI.01.10», OFICIAL.

El termino nuevo va detras de «rol exacto» en la clave: solo decide entre
hojas que ya empatan en puntuacion, no crea casados ni cambia el metodo.
Sin red ni base: hojas en memoria, con los roles medidos en el datamart.
"""
from __future__ import annotations

import pytest
from application.services.partida_catalog import PartidaNodo
from application.services.partida_matcher import match_partida


def _hoja(ide: int, cod: str, res: str) -> PartidaNodo:
    return PartidaNodo(ide=ide, padide=None, cod=cod, res=res, tex=None,
                       categoria="CI", es_hoja=True)


def _orden(hojas: list[PartidaNodo]) -> list[PartidaNodo]:
    """El orden de `partidas_hoja`: por codigo como texto."""
    return sorted(hojas, key=lambda n: n.cod or "")


# Los dos ordenes de codigo medidos (explore_F-095 §1).
ORDENES = {
    "CI.1.x": ("CI.1.9", "CI.1.10"),      # GRUISTA sale antes
    "CI.01.x": ("CI.01.09", "CI.01.10"),  # OFICIAL sale antes
}


def _oficial_gruista(orden: str) -> list[PartidaNodo]:
    cod_of, cod_gr = ORDENES[orden]
    return _orden([
        _hoja(1, "CI.01.01", "ENCARGADO"),
        _hoja(2, "CI.01.02", "CAPATAZ"),
        _hoja(9, cod_of, "OFICIAL"),
        _hoja(10, cod_gr, "GRUISTA"),
        _hoja(11, "CI.01.11", "PEON"),
        _hoja(12, "CI.02.01", "AYUDAS ALBAÑILERIA"),
    ])


# ------------------------------------------------- R1: OFICIAL/GRUISTA ----

@pytest.mark.parametrize("orden", sorted(ORDENES))
def test_f095_r1_ofic_gruista_casa_con_gruista(orden: str) -> None:
    m = match_partida("OFIC.1ª GRUISTA", None, _oficial_gruista(orden))
    assert m is not None
    assert (m.partida.res, m.metodo, m.score) == (
        "GRUISTA", "auto_categoria", 0.9)


@pytest.mark.parametrize("orden", sorted(ORDENES))
def test_f095_r1_desempate_no_cambia_la_puntuacion(orden: str) -> None:
    """Solo decide entre empatadas: la puntuacion es la de antes (0,90)."""
    m = match_partida("OFIC.1ª GRUISTA", None, _oficial_gruista(orden))
    assert m is not None and m.score == 0.9


# ----------------------------------------------- R1: el nombre sigue ganando

@pytest.mark.parametrize("orden", sorted(ORDENES))
def test_f095_r1_el_nombre_sigue_ganando(orden: str) -> None:
    cod_of, cod_gr = ORDENES[orden]
    hojas = _orden([
        _hoja(9, cod_of, "OFICIAL (ANTONIA PRUEBAS)"),
        _hoja(10, cod_gr, "GRUISTA"),
    ])
    m = match_partida("OFIC.1ª GRUISTA", "ANTONIA PRUEBAS", hojas)
    assert m is not None
    assert (m.partida.ide, m.metodo, m.score) == (9, "auto_nombre", 1.0)


@pytest.mark.parametrize("orden", sorted(ORDENES))
def test_f095_r1_con_nombre_en_las_dos_gana_el_oficio(orden: str) -> None:
    """Empate tambien en 1,00 (rol y nombre en las dos): decide el oficio,
    y el metodo sigue siendo `auto_nombre`."""
    cod_of, cod_gr = ORDENES[orden]
    hojas = _orden([
        _hoja(9, cod_of, "OFICIAL (ANTONIA PRUEBAS)"),
        _hoja(10, cod_gr, "GRUISTA (ANTONIA PRUEBAS)"),
    ])
    m = match_partida("OFIC.1ª GRUISTA", "ANTONIA PRUEBAS", hojas)
    assert m is not None
    assert (m.partida.ide, m.metodo, m.score) == (10, "auto_nombre", 1.0)


# --------------------------------------- R1: lo que no debe cambiar -------

@pytest.mark.parametrize("orden", sorted(ORDENES))
@pytest.mark.parametrize("categoria, rol, metodo, score", [
    ("OFIC. 1ª ALBAÑIL", "OFICIAL", "auto_categoria", 0.9),
    ("OFICIAL", "OFICIAL", "auto_categoria", 0.9),
    ("OFICIAL 1ª", "OFICIAL", "auto_categoria", 0.9),
    ("CAPATAZ", "CAPATAZ", "auto_categoria", 0.9),
    ("ENCARGADO", "ENCARGADO", "auto_categoria", 0.9),
    ("PEON", "PEON", "auto_categoria", 0.9),
])
def test_f095_r1_otras_categorias_no_cambian(
    orden: str, categoria: str, rol: str, metodo: str, score: float,
) -> None:
    m = match_partida(categoria, None, _oficial_gruista(orden))
    assert m is not None
    assert (m.partida.res, m.metodo, m.score) == (rol, metodo, score)


def test_f095_r1_sin_hoja_del_oficio_sigue_en_la_generica() -> None:
    """Sin hoja GRUISTA, «OFIC.1ª GRUISTA» sigue en OFICIAL."""
    hojas = _orden([_hoja(9, "CI.01.09", "OFICIAL"),
                    _hoja(11, "CI.01.11", "PEON")])
    m = match_partida("OFIC.1ª GRUISTA", None, hojas)
    assert m is not None and m.partida.res == "OFICIAL"


def test_f095_r1_capataz_entre_dos_hojas_sigue_la_primera() -> None:
    """FUERA de F-095: dos CAPATAZ que solo distingue el nombre siguen
    resolviendose por el orden (no hay dato para resolverlo)."""
    hojas = _orden([_hoja(2, "CI.01.02", "CAPATAZ (ANTONIA PRUEBAS)"),
                    _hoja(3, "CI.01.03", "CAPATAZ (BEATRIZ ENSAYO)")])
    m = match_partida("CAPATAZ", None, hojas)
    assert m is not None and m.partida.ide == 2


# ----------------------------------------- R1: peon y ayudante con oficio -

@pytest.mark.parametrize("categoria, oficio", [
    ("AYUDANTE ENCOFRADOR", "ENCOFRADOR"),
    ("PEÓN GRUISTA", "GRUISTA"),
    ("PEONES ENCOFRADOR", "ENCOFRADOR"),
    ("OPERARIO GRUISTA", "GRUISTA"),
])
def test_f095_r1_rango_generico_con_oficio_gana_el_oficio(
    categoria: str, oficio: str,
) -> None:
    generica = categoria.split()[0].replace("Ó", "O")
    hojas = _orden([
        _hoja(1, "CI.01.01", generica),     # sale antes
        _hoja(2, "CI.01.02", oficio),
    ])
    m = match_partida(categoria, None, hojas)
    assert m is not None
    assert (m.partida.res, m.metodo) == (oficio, "auto_categoria")


def test_f095_r1_genericos_es_una_lista_cerrada() -> None:
    from application.services.partida_matcher import GENERICOS

    assert GENERICOS == ("oficial", "peon", "ayudante", "operario")


def test_f095_r1_a_igual_rol_exacto_gana_mas_nombre() -> None:
    """Dos hojas con el rol exacto y la misma puntuacion (1,00): decide el
    nº de aciertos de nombre, como antes de F-095 (la clave conserva el
    orden de sus terminos)."""
    hojas = _orden([
        _hoja(2, "CI.01.02", "CAPATAZ (ANTONIA)"),
        _hoja(3, "CI.01.03", "CAPATAZ (ANTONIA PRUEBAS)"),
    ])
    m = match_partida("CAPATAZ", "ANTONIA PRUEBAS", hojas)
    assert m is not None
    assert (m.partida.ide, m.metodo, m.score) == (3, "auto_nombre", 1.0)


@pytest.mark.parametrize("categoria", ["OFIC. 1ª ALBAÑIL", "OFIC.1ª GRUISTA"])
def test_f095_r1_empate_entre_dos_genericas_gana_la_primera(
    categoria: str,
) -> None:
    """Dos hojas genericas (ninguna especifica) empatadas: sigue ganando la
    primera por orden de codigo, como antes de F-095."""
    hojas = _orden([
        _hoja(8, "CI.01.08", "OFICIAL (REMATES)"),
        _hoja(9, "CI.01.09", "OFICIAL (ESTRUCTURA)"),
    ])
    m = match_partida(categoria, None, hojas)
    assert m is not None
    assert (m.partida.ide, m.metodo, m.score) == (8, "auto_categoria", 0.9)

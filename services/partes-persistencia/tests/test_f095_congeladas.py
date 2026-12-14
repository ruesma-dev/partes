# tests/test_f095_congeladas.py
"""F-095 · la conciliacion de partidas no toca las lineas congeladas (D3 a).

Una linea congelada (`congelada`, que trae `fetch_registros_para_partida`
con `esta_congelado`: parte aprobado o `sigrid_estado` encolado, registrado
o dedicacion) ya viajo a Sigrid con su partida. `casar` la deja fuera en
TODOS los pasos, igual que a las `manual`: ni el paso de codigo leido (que
antes la dejaba en blanco si no encontraba el codigo) ni el de categoria
(que antes la sobrescribia) ni el de obra agrupada (F-072, R20).

Juntar lineas (F-080, F-089) llama a `casar` sin `congelada`: sigue igual.
Sin red ni base: hojas en memoria y, de punta a punta, el ORM sobre SQLite.
"""
from __future__ import annotations

import time

import pytest
from application.services.partida_catalog import PartidaNodo
from application.services.partida_conciliador import PartidaConciliador

OBRA = 730


def _hoja(ide: int, cod: str, res: str) -> PartidaNodo:
    return PartidaNodo(ide=ide, padide=None, cod=cod, res=res, tex=None,
                       categoria="CI", es_hoja=True)


HOJAS = [_hoja(9, "CI.01.09", "OFICIAL"), _hoja(10, "CI.01.10", "GRUISTA")]


def _conciliador(ajustes=None) -> PartidaConciliador:
    c = PartidaConciliador(repository=None, lookup=None, ajustes=ajustes)
    c._cache[OBRA] = (time.time(), {"CI": list(HOJAS), "CD": []})
    return c


def _reg(rid: int, *, leida: str = "", congelada: bool,
         metodo: str = "auto_categoria", partida_ide: int | None = 9) -> dict:
    return {"registro_id": rid, "obra_ide": OBRA, "obra_codigo": "0730",
            "categoria": "OFIC.1ª GRUISTA", "nombre": None,
            "partida_match_method": metodo, "partida_leida": leida,
            "congelada": congelada, "partida_ide": partida_ide}


# ------------------------------------------------- paso por categoria -----

def test_f095_r4_congelada_no_se_recasa_por_categoria() -> None:
    assert _conciliador().casar([_reg(1, congelada=True)]) == []


def test_f095_r4_no_congelada_si_se_recasa_por_categoria() -> None:
    [u] = _conciliador().casar([_reg(2, congelada=False)])
    assert (u["registro_id"], u["partida_ide"], u["partida_cod"]) == (
        2, 10, "CI.01.10")


def test_f095_r4_congelada_sin_casar_no_se_casa_por_categoria() -> None:
    assert _conciliador().casar(
        [_reg(3, congelada=True, metodo="sin", partida_ide=None)]) == []


# ------------------------------------------------- paso de codigo leido ---

@pytest.mark.parametrize("leida", ["CI.07.07", "CI.01.10", "CT.1.10"])
def test_f095_r4_congelada_no_se_toca_por_codigo_leido(leida: str) -> None:
    """Ni en blanco si no esta el codigo, ni otra partida si esta."""
    assert _conciliador().casar(
        [_reg(4, leida=leida, congelada=True, metodo="parte")]) == []


def test_f095_r4_no_congelada_con_codigo_inexistente_queda_en_blanco() -> None:
    [u] = _conciliador().casar([_reg(5, leida="CI.07.07", congelada=False,
                                     metodo="parte")])
    assert (u["partida_ide"], u["partida_match_method"]) == (None, "sin")


# ------------------------------------------------- obra agrupada (R20) ----

class _Agrupada:
    def tipo_de(self, obra_codigo):
        return "postventa"


def test_f095_r4_congelada_de_obra_agrupada_no_se_pone_en_blanco() -> None:
    assert _conciliador(_Agrupada()).casar([_reg(6, congelada=True)]) == []


def test_f095_r4_no_congelada_de_obra_agrupada_sigue_en_blanco() -> None:
    [u] = _conciliador(_Agrupada()).casar([_reg(7, congelada=False)])
    assert (u["partida_ide"], u["partida_match_method"]) == (None, "sin")


# ------------------------------------------- juntar lineas (F-080) --------

def test_f095_r4_sin_clave_congelada_se_casa_como_siempre() -> None:
    """Juntar llama a `casar` sin la clave `congelada`: se casa."""
    r = _reg(8, congelada=False)
    del r["congelada"]
    [u] = _conciliador().casar([r])
    assert u["partida_ide"] == 10


# ------------------------------------------- de punta a punta (SQLite) ----

def test_f095_r4_conciliar_todos_conserva_la_partida_de_las_congeladas() -> None:
    from infrastructure.database.orm_models import ParteRegistroOrm
    from infrastructure.database.sqlalchemy_parte_repository import (
        SqlAlchemyParteRepository,
    )
    from tests.dobles import FabricaSesionSqlite, sembrar_lineas

    fabrica = FabricaSesionSqlite()
    ids = sembrar_lineas(
        fabrica, [{"estado": None}, {"estado": "registrado"},
                  {"estado": "omitido"}, {"estado": "borrado_sigrid"}],
        document_id="d-0730", obra_ide=OBRA)
    with fabrica.create_session() as s:
        for rid in ids:
            reg = s.get(ParteRegistroOrm, rid)
            reg.categoria = "OFIC.1ª GRUISTA"
            reg.partida_ide, reg.partida_cod = 9, "CI.01.09"
            reg.partida_match_method = "auto_categoria"
        s.commit()
    c = _conciliador()
    c._repository = SqlAlchemyParteRepository(fabrica)
    c.conciliar_todos()
    with fabrica.create_session() as s:
        cods = [s.get(ParteRegistroOrm, rid).partida_cod for rid in ids]
    # Solo la registrada (congelada) se queda en OFICIAL.
    assert cods == ["CI.01.10", "CI.01.09", "CI.01.10", "CI.01.10"]

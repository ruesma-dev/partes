# tests/test_f089_planificar.py
"""F-089 · R1-R7: la regla de F-080 sobre lo ya guardado (nucleo puro).

`planificar_juntas` decide que lineas pendientes de un parte se juntan
(mismo recurso, dia, obra, tipo, codigo de hora y MISMA partida) y
`vista_juntada` deja las filas como quedarian. Sin base ni red: filas con
la forma de `fetch_registros_para_recurso`. Datos sinteticos.
"""
from __future__ import annotations

import pytest

from application.services import juntar_lineas as jl
from application.services.juntar_lineas import (
    Junta,
    PeticionJuntar,
    clave_partida,
    pendiente,
    planificar_juntas,
    vista_juntada,
)
from application.services.partida_conciliador import norm_cod

DIA = 20261001


def fila(rid: int, *, doc: str = "doc-1", li: int | None = None,
         recurso: int | None = 501, reside: int | None = 501,
         fecha: int | None = DIA, obra: int | None = 10,
         tipo: str | None = "normal", hora: int | None = 1,
         partida_ide: int | None = None, leida: str | None = None,
         horas: float | None = 4.0, horas_orig: float | None = None,
         extra_leidas: float | None = None, estado: str | None = None,
         aprobado: bool = False, borrada: str | None = None,
         extra_auto: bool = False, pareja: bool = False,
         incidencia: bool = False, pmm: str | None = None,
         hmm: str | None = None) -> dict:
    return {
        "registro_id": rid, "document_id": doc,
        "line_index": rid if li is None else li, "empleado_line_no": 1,
        "recurso_ide": recurso, "empleado_reside": reside,
        "fecha_int": fecha, "obra_ide": obra, "tipo_hora": tipo,
        "hora_ide": hora, "partida_ide": partida_ide, "partida_leida": leida,
        "horas": horas, "horas_orig": horas_orig,
        "horas_extra_leidas": extra_leidas, "sigrid_estado": estado,
        "doc_approved": aprobado, "deleted_at_utc": borrada,
        "extra_auto": extra_auto, "congelada_por_pareja": pareja,
        "es_incidencia": incidencia, "partida_match_method": pmm,
        "hora_match_method": hmm,
    }


def pet(*docs: str, actor: str | None = None) -> PeticionJuntar:
    return PeticionJuntar(documentos=frozenset(docs or ("doc-1",)),
                          actor=actor)


def plan(filas, *, docs=("doc-1",), aplicando=frozenset()) -> list[Junta]:
    return planificar_juntas(filas, pet(*docs), aplicando)


def resumen(juntas) -> list[tuple]:
    return [(j.documento, j.superviviente, j.absorbidas, j.horas)
            for j in juntas]


# ============================ R1 · se juntan ============================ #

def test_f089_r1_misma_clave_se_juntan_en_la_primera() -> None:
    juntas = plan([fila(1, horas=4.0), fila(2, horas=3.5)])
    assert resumen(juntas) == [("doc-1", 1, (2,), 7.5)]
    j = juntas[0]
    assert (j.recurso, j.fecha_int, j.tipo) == (501, DIA, "normal")


def test_f089_r1_tres_lineas_absorbidas_en_orden() -> None:
    juntas = plan([fila(5, li=2), fila(3, li=0), fila(4, li=1)])
    assert resumen(juntas) == [("doc-1", 3, (4, 5), 12.0)]


def test_f089_r1_extras_se_juntan_entre_si_y_no_con_las_normales() -> None:
    juntas = plan([fila(1), fila(2), fila(3, tipo="extra", horas=-1.0),
                   fila(4, tipo=" Extra ", horas=-1.0)])
    assert resumen(juntas) == [("doc-1", 1, (2,), 8.0),
                               ("doc-1", 3, (4,), -2.0)]
    assert [j.tipo for j in juntas] == ["normal", "extra"]


def test_f089_r1_recurso_nulo_usa_empleado_reside() -> None:
    juntas = plan([fila(1, recurso=None, reside=777),
                   fila(2, recurso=None, reside=777)])
    assert resumen(juntas) == [("doc-1", 1, (2,), 8.0)]
    assert juntas[0].recurso == 777


def test_f089_r1_recurso_casado_e_igual_reside_son_el_mismo() -> None:
    juntas = plan([fila(1, recurso=501, reside=None),
                   fila(2, recurso=None, reside=501)])
    assert resumen(juntas) == [("doc-1", 1, (2,), 8.0)]


def test_f089_r1_recurso_casado_manda_sobre_el_reside() -> None:
    # El reside coincide pero el recurso casado no: no son el mismo.
    juntas = plan([fila(1, recurso=501, reside=900),
                   fila(2, recurso=502, reside=900)])
    assert juntas == []


@pytest.mark.parametrize("campo, otro", [
    ("fecha", 20261002), ("obra", 11), ("hora", 2), ("recurso", 502),
    ("partida_ide", 7),
])
def test_f089_r1_cualquier_campo_distinto_no_se_juntan(campo, otro) -> None:
    assert plan([fila(1), fila(2, **{campo: otro})]) == []


def test_f089_r1_misma_partida_casada_se_juntan() -> None:
    juntas = plan([fila(1, partida_ide=7, leida="01.01"),
                   fila(2, partida_ide=7, leida="otra")])
    assert resumen(juntas) == [("doc-1", 1, (2,), 8.0)]


def test_f089_r1_partidas_casadas_distintas_no() -> None:
    assert plan([fila(1, partida_ide=7), fila(2, partida_ide=8)]) == []


def test_f089_r1_misma_leida_sin_casar_equivalente_se_juntan() -> None:
    juntas = plan([fila(1, leida="01.01"), fila(2, leida="1-1")])
    assert resumen(juntas) == [("doc-1", 1, (2,), 8.0)]


def test_f089_r1_una_casada_y_otra_sin_casar_no() -> None:
    assert plan([fila(1, partida_ide=7, leida="01.01"),
                 fila(2, leida="01.01")]) == []


def test_f089_r1_leidas_distintas_sin_casar_no() -> None:
    assert plan([fila(1, leida="01-01"), fila(2, leida="01-02")]) == []


# ========================= R2 · clave de partida ======================== #

def test_f089_r2_clave_partida_casada_y_sin_casar() -> None:
    assert clave_partida(7, "01.01") == ("ide", 7)
    assert clave_partida(None, "01.01") == ("sin", norm_cod("01.01"))
    assert clave_partida(None, "1-1") == clave_partida(None, "01.01")
    assert clave_partida(None, None) == ("sin", ())
    assert clave_partida(0, "x") == ("sin", norm_cod("x"))


def test_f089_r2_planificar_usa_clave_partida(monkeypatch) -> None:
    vistas: list = []

    def espia(ide, leida):
        vistas.append((ide, leida))
        return ("todo",)          # todas la misma partida

    monkeypatch.setattr(jl, "clave_partida", espia)
    juntas = plan([fila(1, partida_ide=7), fila(2, partida_ide=8)])
    assert resumen(juntas) == [("doc-1", 1, (2,), 8.0)]
    assert sorted(vistas) == [(7, None), (8, None)]


def test_f089_r2_la_ingesta_usa_la_misma_clave_partida(monkeypatch) -> None:
    from application.pipelines import persist_parte_pipeline as ppp

    assert ppp.clave_partida is jl.clave_partida
    vistas: list = []

    def espia(ide, leida):
        vistas.append((ide, leida))
        return ("todo",)

    monkeypatch.setattr(ppp, "clave_partida", espia)
    from tests.test_f080_juntar_lineas import _juntar, _parte

    # Dos partidas distintas: con la clave espia, la misma.
    p = _parte("0654", (4.0, "01-01"), (4.0, "01-02"))
    assert _juntar(p) == [(0, 8.0, "01-01")]
    assert [le for _i, le in vistas] == ["01-01", "01-02"]


# =========================== R3 · pendientes ============================ #

def test_f089_r3_pendiente_solo_lo_libre() -> None:
    assert pendiente(fila(1)) is True
    for f in (fila(1, aprobado=True), fila(1, estado="registrado"),
              fila(1, estado="encolado"), fila(1, estado="dedicacion"),
              fila(1, estado="omitido"), fila(1, estado="error"),
              fila(1, estado="conflicto"), fila(1, estado="borrado_sigrid"),
              fila(1, borrada="2026-10-02T08:00"), fila(1, extra_auto=True),
              fila(1, pareja=True)):
        assert pendiente(f) is False, f


def test_f089_r3_pendiente_estado_en_blanco_cuenta_como_vacio() -> None:
    assert pendiente(fila(1, estado="  ")) is True
    assert pendiente(fila(1, estado="")) is True


def test_f089_r3_pendiente_parte_inactivo_no() -> None:
    assert pendiente(dict(fila(1), doc_activo=False)) is False
    assert pendiente(dict(fila(1), doc_activo=True)) is True


@pytest.mark.parametrize("no_pendiente", [
    {"aprobado": True}, {"estado": "registrado"}, {"estado": "omitido"},
    {"borrada": "2026-10-02T08:00"}, {"extra_auto": True}, {"pareja": True},
])
def test_f089_r3_no_pendiente_ni_superviviente_ni_absorbida(
        no_pendiente) -> None:
    filas = [fila(1, **no_pendiente), fila(2), fila(3)]
    assert resumen(plan(filas)) == [("doc-1", 2, (3,), 8.0)]
    # Sola con otra pendiente: nada que juntar.
    assert plan([fila(1, **no_pendiente), fila(2)]) == []


# ============================ R4 · descartes ============================ #

@pytest.mark.parametrize("descarte", [
    {"incidencia": True}, {"tipo": "V"}, {"tipo": ""}, {"tipo": None},
    {"recurso": None, "reside": None}, {"hora": None}, {"obra": None},
    {"horas": None},
])
def test_f089_r4_descartes_nunca_se_juntan(descarte) -> None:
    assert plan([fila(1, **descarte), fila(2, **descarte)]) == []
    assert plan([fila(1, **descarte), fila(2)]) == []


def test_f089_r4_partes_distintos_no() -> None:
    assert plan([fila(1, doc="doc-1"), fila(2, doc="doc-2")],
                docs=("doc-1", "doc-2")) == []


def test_f089_r4_suma_cero_se_deja() -> None:
    assert plan([fila(1, horas=2.0), fila(2, horas=-2.0)]) == []
    assert plan([fila(1, horas=0.1), fila(2, horas=0.2),
                 fila(3, horas=-0.3)]) == []


# ========================= R5 · la superviviente ======================== #

def test_f089_r5_superviviente_menor_line_index_y_luego_id() -> None:
    assert plan([fila(9, li=0), fila(4, li=1)])[0].superviviente == 9
    assert plan([fila(9, li=0), fila(4, li=0)])[0].superviviente == 4
    assert plan([fila(9, li=0), fila(4, li=0)])[0].absorbidas == (9,)


def test_f089_r5_horas_suma_de_lo_trabajado_redondeada() -> None:
    juntas = plan([fila(1, horas=8.0, horas_orig=10.0),
                   fila(2, horas=2.333), fila(3, horas=1.111)])
    assert juntas[0].horas == 13.44


def test_f089_r5_horas_extra_leidas_suma_de_las_no_nulas() -> None:
    j = plan([fila(1, extra_leidas=1.0), fila(2),
              fila(3, extra_leidas=0.5)])[0]
    assert j.horas_extra_leidas == 1.5
    assert plan([fila(1), fila(2)])[0].horas_extra_leidas is None
    assert plan([fila(1, extra_leidas=1.0),
                 fila(2, extra_leidas=-1.0)])[0].horas_extra_leidas is None
    assert plan([fila(1, extra_leidas=0.111),
                 fila(2, extra_leidas=0.222)])[0].horas_extra_leidas == 0.33


# ============================ R6 · las marcas =========================== #

@pytest.mark.parametrize("marcas, esperada", [
    (("auto_nombre", "manual"), "manual"),
    (("auto_nombre", "postventa"), "postventa"),
    (("auto_nombre", "var", "manual"), "var"),
    (("manual", "postventa"), "manual"),
    (("var", "manual"), "var"),
    (("auto_nombre", "parte"), "auto_nombre"),
    ((None, None), None),
    (("parte", None), "parte"),
])
def test_f089_r6_marca_de_partida(marcas, esperada) -> None:
    filas = [fila(i + 1, pmm=m) for i, m in enumerate(marcas)]
    assert plan(filas)[0].partida_match_method == esperada


@pytest.mark.parametrize("marcas, esperada", [
    (("recurso", "manual"), "manual"),
    (("manual", None), "manual"),
    (("recurso", "auto"), "recurso"),
    ((None, "auto"), None),
])
def test_f089_r6_marca_de_codigo_de_hora(marcas, esperada) -> None:
    filas = [fila(i + 1, hmm=m) for i, m in enumerate(marcas)]
    assert plan(filas)[0].hora_match_method == esperada


# ======================= R7 · reparto en aplicando ====================== #

def test_f089_r7_dia_con_reparto_aplicando_no_se_junta() -> None:
    filas = [fila(1), fila(2), fila(3, fecha=20261002),
             fila(4, fecha=20261002)]
    juntas = plan(filas, aplicando=frozenset({(501, DIA)}))
    assert resumen(juntas) == [("doc-1", 3, (4,), 8.0)]


def test_f089_r7_aplicando_por_el_recurso_del_grupo() -> None:
    filas = [fila(1, recurso=None, reside=777),
             fila(2, recurso=None, reside=777)]
    assert plan(filas, aplicando=frozenset({(777, DIA)})) == []
    assert len(plan(filas, aplicando=frozenset({(501, DIA)}))) == 1


# ====================== alcance (R11, R28) y orden ====================== #

def test_f089_solo_los_partes_de_la_peticion() -> None:
    filas = [fila(1, doc="doc-1"), fila(2, doc="doc-1"),
             fila(3, doc="doc-2"), fila(4, doc="doc-2")]
    assert resumen(plan(filas, docs=("doc-2",))) == [("doc-2", 3, (4,), 8.0)]
    assert plan(filas, docs=("doc-9",)) == []


def test_f089_orden_fecha_documento_superviviente() -> None:
    filas = [fila(1, doc="b", fecha=20261002), fila(2, doc="b",
                                                     fecha=20261002),
             fila(3, doc="b", fecha=DIA), fila(4, doc="b", fecha=DIA),
             fila(5, doc="a", fecha=DIA, tipo="extra"),
             fila(6, doc="a", fecha=DIA, tipo="extra"),
             fila(7, doc="a", fecha=DIA), fila(8, doc="a", fecha=DIA)]
    juntas = plan(filas, docs=("a", "b"))
    assert [(j.fecha_int, j.documento, j.superviviente) for j in juntas] == [
        (DIA, "a", 5), (DIA, "a", 7), (DIA, "b", 3), (20261002, "b", 1)]


def test_f089_peticion_y_junta_inmutables() -> None:
    p = pet("doc-1", actor="ana")
    assert isinstance(p.documentos, frozenset) and p.actor == "ana"
    j = plan([fila(1), fila(2)])[0]
    with pytest.raises(AttributeError):
        j.horas = 1.0          # type: ignore[misc]
    with pytest.raises(AttributeError):
        p.actor = "otro"       # type: ignore[misc]


# ============================ vista_juntada ============================= #

def test_f089_vista_juntada_quita_absorbidas_y_suma_en_la_superviviente(
) -> None:
    filas = [fila(1, horas=8.0, horas_orig=10.0, pmm="auto_nombre"),
             fila(2, horas=2.0, extra_leidas=1.0, pmm="manual", hmm="manual"),
             fila(3, horas=5.0, hora=2)]
    copia = [dict(f) for f in filas]
    juntas = plan(filas)
    vista = vista_juntada(filas, juntas)
    assert filas == copia                     # no muta la entrada
    assert [f["registro_id"] for f in vista] == [1, 3]
    sup = vista[0]
    assert (sup["horas"], sup["horas_orig"], sup["horas_extra_leidas"],
            sup["partida_match_method"], sup["hora_match_method"]) == (
        12.0, None, 1.0, "manual", "manual")
    assert vista[1] == filas[2] and vista[1] is not filas[2]


def test_f089_vista_juntada_sin_juntas_es_una_copia() -> None:
    filas = [fila(1), fila(2, hora=2)]
    vista = vista_juntada(filas, [])
    assert vista == filas and all(a is not b for a, b in zip(vista, filas))

# tests/test_f091_filtros.py
"""F-091 · núcleo puro de los filtros de la papelera (design §3).

- R2: obra por la clave del portal; `sin-obra` casa con los que no tienen.
- R3: fechas `desde`/`hasta` inclusivas; sin fecha ISO no cumple.
- R4: trabajador por clave y tipo por `tipo_hora` (`normal` incluye NULL).
- R5/R24: con trabajador o tipo, ningún parte cumple.
- R6: quién lo borró, exacto; `sin-dato` casa con NULL o vacío.
- R7: opciones con «Todos» fuera (lo pone la plantilla), sin repetir,
  ordenadas por etiqueta.
- R9: parámetros no válidos ⇒ `FiltroNoValido`.

Sin ORM, sin red, sin base.
"""
from __future__ import annotations

import pytest

from application.services import papelera_filtros as pf
from application.services.papelera_filtros import (
    FiltroNoValido,
    FiltroPapelera,
    a_dict,
    borrado_clave,
    cumple_linea,
    cumple_parte,
    describir,
    fecha_iso,
    leer_filtro,
    opciones,
    tipo_clave,
)


def _linea(f: FiltroPapelera, **kw) -> bool:
    datos = {"obra_key": "obr-10", "worker_key": "rec-501",
             "fecha": "2026-12-05", "tipo_hora": "normal",
             "deleted_by": "ana@x"}
    datos.update(kw)
    return cumple_linea(f, **datos)


def _parte(f: FiltroPapelera, **kw) -> bool:
    datos = {"obra_key": "obr-10", "fecha": "2026-12-05",
             "deleted_by": "ana@x"}
    datos.update(kw)
    return cumple_parte(f, **datos)


# ============================== constantes ============================== #

def test_f091_constantes_del_diseno() -> None:
    assert pf.MAX_IDS_VACIAR == 5000
    assert (pf.SIN_OBRA, pf.SIN_DATO, pf.TIPO_NORMAL) == (
        "sin-obra", "sin-dato", "normal")
    assert pf.MAX_LARGO_VALOR == 200
    assert pf.CAMPOS == ("obra", "desde", "hasta", "trabajador", "tipo",
                         "borrado_por")


# ================================ R9 =================================== #

def test_f091_r9_leer_filtro_vacio_no_filtra() -> None:
    f = leer_filtro({})
    assert f == FiltroPapelera()
    assert f.activo is False and f.solo_lineas is False
    f = leer_filtro({"obra": "  ", "desde": "", "tipo": None})
    assert f == FiltroPapelera() and f.activo is False


def test_f091_r9_leer_filtro_recorta_e_ignora_claves_ajenas() -> None:
    f = leer_filtro({"obra": "  obr-10 ", "message": "hola", "x": "y"})
    assert f.obra == "obr-10"
    assert f.activo is True and f.solo_lineas is False
    assert a_dict(f) == {"obra": "obr-10"}


def test_f091_r9_leer_filtro_todos_los_campos() -> None:
    f = leer_filtro({"obra": "sin-obra", "desde": "2026-12-01",
                     "hasta": "2026-12-15", "trabajador": "rec-1",
                     "tipo": "extra", "borrado_por": "sin-dato"})
    assert a_dict(f) == {"obra": "sin-obra", "desde": "2026-12-01",
                         "hasta": "2026-12-15", "trabajador": "rec-1",
                         "tipo": "extra", "borrado_por": "sin-dato"}
    assert f.solo_lineas is True


@pytest.mark.parametrize("params", [
    {"desde": "2026-13-01"},
    {"desde": "01/12/2026"},
    {"hasta": "2026-02-30"},
    {"hasta": "2026-1-5"},
    {"desde": "2026-12-01x"},
    {"desde": "2026-12-16", "hasta": "2026-12-15"},
    {"obra": "x" * 201},
    {"borrado_por": "y" * 201},
])
def test_f091_r9_parametros_no_validos(params) -> None:
    with pytest.raises(FiltroNoValido) as error:
        leer_filtro(params)
    assert str(error.value)
    assert isinstance(error.value, ValueError)
    assert error.value.motivo == str(error.value)


def test_f091_r9_limites_validos() -> None:
    assert leer_filtro({"obra": "x" * 200}).obra == "x" * 200
    f = leer_filtro({"desde": "2026-12-15", "hasta": "2026-12-15"})
    assert (f.desde, f.hasta) == ("2026-12-15", "2026-12-15")
    assert leer_filtro({"desde": "2024-02-29"}).desde == "2024-02-29"


def test_f091_r9_motivos_legibles() -> None:
    with pytest.raises(FiltroNoValido, match="AAAA-MM-DD"):
        leer_filtro({"desde": "ayer"})
    with pytest.raises(FiltroNoValido, match="posterior"):
        leer_filtro({"desde": "2026-12-16", "hasta": "2026-12-15"})
    with pytest.raises(FiltroNoValido, match="200"):
        leer_filtro({"trabajador": "z" * 300})


def test_f091_filtro_inmutable() -> None:
    """El mismo filtro filtra la página y revalida el vaciado: no cambia."""
    import dataclasses
    f = FiltroPapelera(obra="obr-10")
    with pytest.raises(dataclasses.FrozenInstanceError):
        f.obra = "obr-20"  # type: ignore[misc]
    assert hash(f) == hash(FiltroPapelera(obra="obr-10"))


def test_f091_activo_y_solo_lineas() -> None:
    for campo in pf.CAMPOS:
        valor = "2026-12-01" if campo in ("desde", "hasta") else "v"
        f = FiltroPapelera(**{campo: valor})
        assert f.activo is True, campo
        assert f.solo_lineas is (campo in ("trabajador", "tipo")), campo


# ============================== claves ================================= #

def test_f091_tipo_y_borrado_clave() -> None:
    assert tipo_clave(None) == "normal"
    assert tipo_clave("") == "normal"
    assert tipo_clave("extra") == "extra"
    assert tipo_clave("V") == "V"
    assert borrado_clave(None) == "sin-dato"
    assert borrado_clave("") == "sin-dato"
    assert borrado_clave("ana@x") == "ana@x"


def test_f091_fecha_iso() -> None:
    assert fecha_iso("2026-12-05") == "2026-12-05"
    assert fecha_iso("2026-12-05T08:00:00") == "2026-12-05"
    assert fecha_iso(None) is None
    assert fecha_iso("") is None
    assert fecha_iso("05/12/2026") is None
    assert fecha_iso("2026-12-3") is None


# ================================ R2 =================================== #

def test_f091_r2_obra_por_clave() -> None:
    f = FiltroPapelera(obra="obr-10")
    assert _parte(f) is True and _linea(f) is True
    assert _parte(f, obra_key="obr-11") is False
    assert _linea(f, obra_key="obr-11") is False


def test_f091_r2_sin_obra() -> None:
    f = FiltroPapelera(obra="sin-obra")
    assert _parte(f, obra_key="sin-obra") is True
    assert _linea(f, obra_key="sin-obra") is True
    assert _parte(f) is False and _linea(f) is False


# ================================ R3 =================================== #

def test_f091_r3_fechas_inclusivas() -> None:
    f = FiltroPapelera(desde="2026-12-01", hasta="2026-12-15")
    for fecha, esperado in (("2026-11-30", False), ("2026-12-01", True),
                            ("2026-12-15", True), ("2026-12-16", False)):
        assert _parte(f, fecha=fecha) is esperado, fecha
        assert _linea(f, fecha=fecha) is esperado, fecha


def test_f091_r3_solo_desde_o_solo_hasta() -> None:
    f = FiltroPapelera(desde="2026-12-05")
    assert _linea(f, fecha="2026-12-05") is True
    assert _linea(f, fecha="2026-12-04") is False
    f = FiltroPapelera(hasta="2026-12-05")
    assert _linea(f, fecha="2026-12-05") is True
    assert _linea(f, fecha="2026-12-06") is False


def test_f091_r3_sin_fecha_iso_no_cumple_con_filtro_de_fecha() -> None:
    for f in (FiltroPapelera(desde="2026-01-01"),
              FiltroPapelera(hasta="2026-12-31")):
        assert _parte(f, fecha=None) is False
        assert _linea(f, fecha="sin fecha") is False
    sin = FiltroPapelera()
    assert _parte(sin, fecha=None) is True
    assert _linea(sin, fecha=None) is True


# ================================ R4 =================================== #

def test_f091_r4_trabajador_por_clave() -> None:
    f = FiltroPapelera(trabajador="rec-501")
    assert _linea(f) is True
    assert _linea(f, worker_key="rec-502") is False


def test_f091_r4_tipo_normal_incluye_null() -> None:
    f = FiltroPapelera(tipo="normal")
    assert _linea(f, tipo_hora=None) is True
    assert _linea(f, tipo_hora="") is True
    assert _linea(f, tipo_hora="normal") is True
    assert _linea(f, tipo_hora="extra") is False
    f = FiltroPapelera(tipo="extra")
    assert _linea(f, tipo_hora="extra") is True
    assert _linea(f, tipo_hora=None) is False


# ============================= R5 / R24 ================================ #

def test_f091_r5_r24_trabajador_o_tipo_ningun_parte() -> None:
    assert _parte(FiltroPapelera(trabajador="rec-501")) is False
    assert _parte(FiltroPapelera(tipo="normal")) is False
    assert _parte(FiltroPapelera(obra="obr-10", tipo="extra")) is False


# ================================ R6 =================================== #

def test_f091_r6_borrado_por_exacto_y_sin_dato() -> None:
    f = FiltroPapelera(borrado_por="ana@x")
    assert _parte(f) is True and _linea(f) is True
    assert _parte(f, deleted_by="ANA@x") is False
    assert _linea(f, deleted_by="luis@x") is False
    f = FiltroPapelera(borrado_por="sin-dato")
    assert _parte(f, deleted_by=None) is True
    assert _linea(f, deleted_by="") is True
    assert _linea(f) is False


def test_f091_r1_combinados_todos_a_la_vez() -> None:
    f = FiltroPapelera(obra="obr-10", desde="2026-12-01",
                       hasta="2026-12-31", trabajador="rec-501",
                       tipo="normal", borrado_por="ana@x")
    assert _linea(f) is True
    for campo, otro in (("obra_key", "obr-9"), ("fecha", "2027-01-01"),
                        ("worker_key", "rec-9"), ("tipo_hora", "extra"),
                        ("deleted_by", "luis@x")):
        assert _linea(f, **{campo: otro}) is False, campo
    g = FiltroPapelera(obra="obr-10", desde="2026-12-01",
                       borrado_por="ana@x")
    assert _parte(g) is True
    for campo, otro in (("obra_key", "obr-9"), ("fecha", "2026-11-01"),
                        ("deleted_by", None)):
        assert _parte(g, **{campo: otro}) is False, campo


def test_f091_r1_sin_filtro_todo_cumple() -> None:
    f = FiltroPapelera()
    assert _parte(f, obra_key="x", fecha=None, deleted_by=None) is True
    assert _linea(f, obra_key="x", worker_key="y", fecha=None,
                  tipo_hora="V", deleted_by=None) is True


# ================================ R7 =================================== #

def _filas():
    partes = [
        {"obra_key": "obr-20", "obra_etiqueta": "0720 · Zeta",
         "deleted_by": "luis@x"},
        {"obra_key": "sin-obra", "obra_etiqueta": "Sin obra",
         "deleted_by": None},
    ]
    lineas = [
        {"obra_key": "obr-10", "obra_etiqueta": "0710 · Alfa",
         "worker_key": "rec-2", "trabajador": "Zoe",
         "tipo_hora": "extra", "deleted_by": "ana@x"},
        {"obra_key": "obr-20", "obra_etiqueta": "otra etiqueta",
         "worker_key": "rec-1", "trabajador": "Ana",
         "tipo_hora": None, "deleted_by": ""},
        {"obra_key": "obr-10", "obra_etiqueta": "0710 · Alfa",
         "worker_key": "rec-1", "trabajador": "Ana",
         "tipo_hora": "V", "deleted_by": "ana@x"},
        {"obra_key": "obr-10", "obra_etiqueta": "0710 · Alfa",
         "worker_key": "sin-trabajador", "trabajador": None,
         "tipo_hora": "normal", "deleted_by": "ana@x"},
    ]
    return partes, lineas


def test_f091_r7_opciones_sin_repetir_y_ordenadas() -> None:
    partes, lineas = _filas()
    op = opciones(partes, lineas)
    assert set(op) == {"obra", "trabajador", "tipo", "borrado_por"}
    # El primero que aparece pone la etiqueta (obr-20, del parte).
    assert op["obra"] == [("obr-10", "0710 · Alfa"),
                          ("obr-20", "0720 · Zeta"),
                          ("sin-obra", "Sin obra")]
    assert op["trabajador"] == [("sin-trabajador", "(sin dato)"),
                                ("rec-1", "Ana"), ("rec-2", "Zoe")]
    assert op["tipo"] == [("extra", "Extra"), ("normal", "Ordinaria"),
                          ("V", "V")]
    assert op["borrado_por"] == [("sin-dato", "(sin dato)"),
                                 ("ana@x", "ana@x"), ("luis@x", "luis@x")]


def test_f091_r7_opciones_vacias() -> None:
    assert opciones([], []) == {"obra": [], "trabajador": [], "tipo": [],
                                "borrado_por": []}


def test_f091_r7_sin_obra_siempre_con_su_etiqueta() -> None:
    op = opciones([{"obra_key": "sin-obra", "obra_etiqueta": "",
                    "deleted_by": "a"}], [])
    assert op["obra"] == [("sin-obra", "Sin obra")]


def test_f091_r7_orden_sin_mayusculas_ni_acentos_raros() -> None:
    lineas = [{"obra_key": f"k{i}", "obra_etiqueta": e, "worker_key": "w",
               "trabajador": "w", "tipo_hora": None, "deleted_by": None}
              for i, e in enumerate(["beta", "Alfa", "gamma"])]
    assert [e for _k, e in opciones([], lineas)["obra"]] == [
        "Alfa", "beta", "gamma"]


# ============================== describir ============================== #

def test_f091_describir_sin_filtro_vacio() -> None:
    assert describir(FiltroPapelera(), opciones([], [])) == ""


def test_f091_describir_con_etiquetas() -> None:
    partes, lineas = _filas()
    op = opciones(partes, lineas)
    f = FiltroPapelera(obra="obr-10", desde="2026-12-01",
                       hasta="2026-12-15", trabajador="rec-1",
                       tipo="extra", borrado_por="sin-dato")
    assert describir(f, op) == (
        "Obra 0710 · Alfa · Fecha del 01/12/2026 al 15/12/2026 · "
        "Trabajador Ana · Tipo Extra · Borrado por (sin dato)")


def test_f091_describir_solo_desde_o_hasta_y_clave_desconocida() -> None:
    op = opciones([], [])
    assert describir(FiltroPapelera(desde="2026-12-01"), op) == (
        "Fecha desde el 01/12/2026")
    assert describir(FiltroPapelera(hasta="2026-12-15"), op) == (
        "Fecha hasta el 15/12/2026")
    assert describir(FiltroPapelera(obra="obr-99"), op) == "Obra obr-99"
    assert describir(FiltroPapelera(tipo="normal"), op) == "Tipo normal"

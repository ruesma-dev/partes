# tests/test_f096_foto.py
"""F-096 · la foto que sv3 deja al proponer un reparto (R20-R22, R24).

  - `_cambios_reparto` anade `foto`: por id de `ids_grupo`, las horas que
    quedan escritas (las `horas_norm` del ajuste de una ordinaria libre
    ajustada; si no, las leidas), el tipo de hora y el estado en Sigrid
    leidos (R20).
  - `_enriquecer` (y por tanto `guardar_repartos`) la conserva (R22).
  - Tras una pasada sin cambios concurrentes, la foto coincide con lo que
    queda escrito para esos ids (R21), con el repositorio REAL sobre
    SQLite (mismo ORM que produccion).
  - `firma_grupo` y `decidir_grupo` no cambian (R24).

Datos sinteticos: sin nombres ni DNIs (el DNI de las semillas de
`dobles` es el sintetico de siempre y no aparece en los JSON).
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from application.services.reajuste_reparto import (
    PROPONER,
    RESIDUAL_MANTENER,
    cambios_a_json,
    decidir_grupo,
    firma_grupo,
)
from application.services.recurso_conciliador import RecursoConciliador
from application.services.reparto_ponderado import (
    Ajuste,
    CambioCongelada,
    PropuestaDia,
)
from infrastructure.database.orm_models import (
    ParteRegistroOrm,
    RepartoPendienteOrm,
)
from infrastructure.database.sqlalchemy_parte_repository import (
    SqlAlchemyParteRepository,
)
from sqlalchemy import select
from tests.dobles import (
    CalendarioFake,
    FabricaSesionSqlite,
    LookupFake,
    registro,
    reshor_par,
    sembrar_lineas,
)
from tests.test_f045_conciliar import IndiceFijo

FECHA = 20260302
RECURSO = 501
HORA_EXT = SimpleNamespace(horide=200, cod="HE01", res="Hora extra", ext=1)


def _grupo() -> list[dict]:
    """Base registrada 8 + extra automatica registrada -4 (0678) y una
    ordinaria libre de otra obra con 8 h (0704)."""
    return [
        registro(1, dni=None, fecha_int=FECHA, horas=8.0, horas_orig=4.0,
                 sigrid_estado="registrado", document_id="doc-678",
                 obra_ide=678),
        registro(2, dni=None, fecha_int=FECHA, horas=-4.0, tipo="extra",
                 extra_auto=True, sigrid_estado="Registrado ",
                 document_id="doc-678", obra_ide=678, line_index=1),
        registro(3, dni=None, fecha_int=FECHA, horas=8.0, document_id="doc-704",
                 obra_ide=704),
    ]


def _propuesta(ajustes=()) -> PropuestaDia:
    return PropuestaDia(
        cuadra=True, paso=0.5, ajustes=tuple(ajustes),
        cambios=(CambioCongelada(1, 1, "ordinaria", 8.0, 2.5),
                 CambioCongelada(2, 1, "extra", -4.0, 1.5)))


# --------------------------------- R20 --------------------------------- #

def test_f096_r20_foto_con_ajuste_lleva_las_horas_norm():
    regs = _grupo()
    p = _propuesta([Ajuste(registro_id=3, horas_norm=5.5, extra_horas=2.5,
                           horas_orig=8.0)])
    datos = RecursoConciliador._cambios_reparto(p, regs, HORA_EXT)
    assert datos["foto"] == {
        "1": {"horas": 8.0, "tipo_hora": "normal",
              "sigrid_estado": "registrado"},
        "2": {"horas": -4.0, "tipo_hora": "extra",
              "sigrid_estado": "Registrado "},
        "3": {"horas": 5.5, "tipo_hora": "normal", "sigrid_estado": None},
    }


def test_f096_r20_foto_sin_ajuste_lleva_las_horas_leidas():
    regs = _grupo()
    datos = RecursoConciliador._cambios_reparto(_propuesta(), regs, HORA_EXT)
    assert datos["foto"]["3"] == {"horas": 8.0, "tipo_hora": "normal",
                                  "sigrid_estado": None}
    assert set(datos["foto"]) == {"1", "2", "3"}


def test_f096_r20_foto_cubre_exactamente_ids_grupo():
    regs = _grupo()
    datos = RecursoConciliador._cambios_reparto(_propuesta(), regs, HORA_EXT)
    assert sorted(int(k) for k in datos["foto"]) == datos["ids_grupo"]
    # Lo de F-046 sigue igual: ids y cambios.
    assert datos["ids_grupo"] == [1, 2, 3]
    assert [c["registro_id"] for c in datos["cambios"]] == [1, 2]


def test_f096_r20_ajuste_de_un_id_fuera_del_grupo_no_entra_en_la_foto():
    regs = _grupo()
    p = _propuesta([Ajuste(registro_id=99, horas_norm=1.0, extra_horas=0.0,
                           horas_orig=1.0)])
    datos = RecursoConciliador._cambios_reparto(p, regs, HORA_EXT)
    assert "99" not in datos["foto"]


def test_f096_r20_horas_vacias_son_cero():
    regs = [registro(7, dni=None, fecha_int=FECHA, horas=None)]  # type: ignore[arg-type]
    p = PropuestaDia(cuadra=True, paso=0.5, ajustes=(), cambios=())
    datos = RecursoConciliador._cambios_reparto(p, regs, HORA_EXT)
    assert datos["foto"]["7"]["horas"] == 0.0


def test_f096_r28_foto_sin_nombres_ni_dnis():
    regs = _grupo()
    datos = RecursoConciliador._cambios_reparto(_propuesta(), regs, HORA_EXT)
    texto = cambios_a_json(datos)
    assert "12345678Z" not in texto and "nombre" not in texto


# --------------------------------- R22 --------------------------------- #

def test_f096_r22_enriquecer_conserva_la_foto():
    fabrica = FabricaSesionSqlite()
    (base,) = sembrar_lineas(fabrica, [{"horas": 8.0}])
    foto = {str(base): {"horas": 8.0, "tipo_hora": "normal",
                        "sigrid_estado": None}}
    with fabrica.create_session() as s:
        out = SqlAlchemyParteRepository._enriquecer(
            s, {"ids_grupo": [base], "cambios": [], "foto": foto})
    assert out["foto"] == foto
    assert out["ids_grupo"] == [base]


def test_f096_r22_enriquecer_sin_foto_no_la_inventa():
    fabrica = FabricaSesionSqlite()
    with fabrica.create_session() as s:
        out = SqlAlchemyParteRepository._enriquecer(
            s, {"ids_grupo": [], "cambios": []})
    assert "foto" not in out


def test_f096_r22_guardar_repartos_guarda_la_foto():
    fabrica = FabricaSesionSqlite()
    (base,) = sembrar_lineas(fabrica, [{"horas": 8.0, "recurso_ide": RECURSO}])
    foto = {str(base): {"horas": 8.0, "tipo_hora": "normal",
                        "sigrid_estado": None}}
    repo = SqlAlchemyParteRepository(fabrica)  # type: ignore[arg-type]
    repo.guardar_repartos([{
        "recurso_ide": RECURSO, "fecha_int": 20260320, "firma": "a" * 64,
        "cambios": {"ids_grupo": [base], "cambios": [], "foto": foto}}], [])
    with fabrica.create_session() as s:
        fila = s.execute(select(RepartoPendienteOrm)).scalars().one()
        assert json.loads(fila.cambios)["foto"] == foto


# --------------------------------- R21 --------------------------------- #

def _conciliador(fabrica) -> RecursoConciliador:
    return RecursoConciliador(
        repository=SqlAlchemyParteRepository(fabrica),  # type: ignore[arg-type]
        lookup=LookupFake(reshor=reshor_par(RECURSO)),
        calendario=CalendarioFake(set()),
        indice_provider=lambda: IndiceFijo(), reajuste=True)


def _escrito(fabrica, ids) -> dict[str, dict]:
    with fabrica.create_session() as s:
        return {str(r.id): {"horas": r.horas, "tipo_hora": r.tipo_hora,
                            "sigrid_estado": r.sigrid_estado}
                for r in s.execute(select(ParteRegistroOrm).where(
                    ParteRegistroOrm.id.in_(ids))).scalars()}


@pytest.mark.parametrize("libres", [[8.0], [6.0, 4.0]])
def test_f096_r21_la_foto_coincide_con_lo_escrito_tras_la_pasada(libres):
    fabrica = FabricaSesionSqlite()
    sembrar_lineas(fabrica, [
        {"horas": 8.0, "horas_orig": 4.0, "estado": "registrado",
         "line_index": 0, "recurso_ide": RECURSO},
        {"horas": -4.0, "tipo": "extra", "extra_auto": True,
         "estado": "registrado", "line_index": 0, "recurso_ide": RECURSO}],
        document_id="doc-678", obra_ide=678, fecha="2026-03-02")
    sembrar_lineas(fabrica, [{"horas": h} for h in libres],
                   document_id="doc-704", obra_ide=704, fecha="2026-03-02")
    _conciliador(fabrica).conciliar_todos()
    with fabrica.create_session() as s:
        (rep,) = s.execute(select(RepartoPendienteOrm)).scalars().all()
        datos = json.loads(rep.cambios)
    foto = datos["foto"]
    assert sorted(int(k) for k in foto) == sorted(datos["ids_grupo"])
    escrito = _escrito(fabrica, [int(k) for k in foto])
    assert set(escrito) == set(foto)
    for rid, f in foto.items():
        assert abs(f["horas"] - escrito[rid]["horas"]) < 1e-6, rid
        assert f["tipo_hora"] == escrito[rid]["tipo_hora"], rid
        assert f["sigrid_estado"] == escrito[rid]["sigrid_estado"], rid
    # Y al menos una libre quedo con horas distintas de las sembradas: la
    # foto no es solo la lectura.
    assert any(abs(foto[k]["horas"] - h) > 1e-6
               for k, h in zip(sorted(foto, key=int)[2:], libres))


# --------------------------------- R24 --------------------------------- #

def test_f096_r24_firma_no_depende_de_la_foto_y_no_cambia():
    regs = _grupo()
    antes = firma_grupo(regs)
    RecursoConciliador._cambios_reparto(_propuesta(), regs, HORA_EXT)
    assert firma_grupo(regs) == antes
    # Huella fijada antes de F-096: si cambia, cambio la firma de F-046.
    assert antes == FIRMA_GRUPO_F046


def test_f096_r24_decidir_grupo_igual():
    assert decidir_grupo(None, "x", True) == PROPONER
    assert decidir_grupo({"estado": "rechazado", "firma": "x"}, "x",
                         True) == RESIDUAL_MANTENER


#: `firma_grupo(_grupo())` medida con el codigo de F-046, antes de F-096.
FIRMA_GRUPO_F046 = (
    "73e23e0b739e9dec62274096ab0e1b9070c5594e27bb2855941bc5b9ff0e5068")

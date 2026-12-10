# tests/test_f089_invariante_deshacer.py
"""F-089 ciclo 2 (C-3): invariante de deshacer con juntas, para TODAS las
acciones de `undo_log` que pueden ir ligadas a una junta.

Tras accion + junta de sv3 + deshacer, cada linea viva que no es extra
automatica vuelve con su clase (tipo, incidencia) y lo trabajado de antes
de la accion, asi que lo trabajado del parte y su reparto ordinaria /
extra manual no cambian. Y ninguna extra automatica vuelve como manual
(la extra duplicada de C-3: la manual mas la que sv3 vuelve a partir) ni
aparece una automatica que no estaba. Una automatica que habia puede
faltar: la borra la separacion y la recrea la pasada siguiente.

La junta la simula `_juntar_como_sv3`, con la regla de sv3 (R1-R7): todos
los grupos de la misma clave de las lineas pendientes del parte, en UNA
entrada; las absorbidas pierden sus `extra_auto` (el revert del paso 6) y
la superviviente reutiliza las suyas. La linea tocada va de superviviente
o de absorbida y, donde aplica, con su extra automatica.

Combinaciones imposibles (cada una, con su motivo, en `IMPOSIBLES`):
`registro_clase` vacia las horas o convierte en incidencia la linea, que
asi ya no se junta (R4); la junta ligada es la del resto del parte.

Repositorio real sobre SQLite, sin red. Datos sinteticos.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest
from application.services.edicion_celda import Cambio
from sqlalchemy import select
from infrastructure.database.orm_models import (
    ParteDocumentOrm,
    ParteRegistroOrm,
    UndoLogOrm,
)
from infrastructure.database.parte_repository import (
    ParteReviewRepository,
    obra_key_for_registro,
    worker_key_for_registro,
)
from tests.dobles import FabricaSesionSqlite, sembrar_parte
from tests.test_f025_deteccion import TABLA
from tests.test_f089_deshacer import ACTOR, COLUMNAS, PARTIDA_7, _poner, _reg

DOC = "doc-a"
HORA_HL01 = dict(hora_ide=1, hora_codigo="HL01", hora_descripcion="HORA",
                 hora_ext=0, hora_precio_coste=0.0, hora_precio_nomina=0.0)
HORA_CIV = dict(hora_ide=21, hora_codigo="CIV",
                hora_descripcion="INCIDENCIA VACACIONES", hora_ext=0,
                hora_precio_coste=0.0, hora_precio_nomina=0.0)


# ============================ el parte de partida ======================== #

def _pareja(r) -> tuple:
    return (r.document_id, r.line_index, r.empleado_line_no, r.fecha_int)


def _trabajado(r) -> float:
    return r.horas_orig if r.horas_orig is not None else (r.horas or 0.0)


def _montar(accion: str, linea: str, con_auto: bool):
    """doc-a: A (li 0, 4 h) y B (li 1, 3 h) ordinarias de la misma clave e
    Y (li 2) extra manual de 1 h. `linea` lleva, si `con_auto`, su extra
    automatica de 2 h (base partida). `_PREVIO` deja la linea como estaba
    antes de la accion (otra partida, otro codigo, otro trabajador...)."""
    fabrica = FabricaSesionSqlite()
    a, b, y = sembrar_parte(fabrica, [
        {"horas": 4.0, "partida_cod": "01.01"},
        {"horas": 3.0, "partida_cod": "01.01"},
        {"horas": 1.0, "partida_cod": "01.01", "tipo": "extra"}],
        document_id=DOC)
    ids = {"A": a, "B": b, "Y": y}
    for rid in ids.values():
        _poner(fabrica, rid, partida_ide=7)
    _poner(fabrica, y, hora_ide=2, hora_codigo="HE01")
    tocada = ids.get(linea, a)
    if accion in _PREVIO:
        _poner(fabrica, tocada, **_PREVIO[accion])
    if con_auto:
        ids["X"] = _partir(fabrica, tocada, 2.0)
    if accion == "parte_recuperar":
        sembrar_parte(fabrica, [{"horas": 8.0}], document_id="doc-n",
                      fecha="2026-03-09")
        with fabrica.create_session() as s:
            doc = s.get(ParteDocumentOrm, DOC)
            doc.is_active = False
            doc.sustituido_por_id = "doc-n"
            doc.sustituido_at_utc = "2026-03-09T10:00:00+00:00"
            s.commit()
    return fabrica, ParteReviewRepository(fabrica), ids


def _partir(fabrica, rid: int, extra: float) -> int:
    """La base queda partida por sv3 (F-045): `horas_orig` = lo trabajado y
    su `extra_auto` clonada con la misma clave de pareja."""
    with fabrica.create_session() as s:
        base = s.get(ParteRegistroOrm, rid)
        base.horas_orig = base.horas + extra
        x = ParteRegistroOrm(**{c: getattr(base, c) for c in COLUMNAS
                                if c != "id"})
        x.tipo_hora, x.horas, x.horas_orig, x.extra_auto = (
            "extra", extra, None, True)
        x.hora_ide, x.hora_codigo = 2, "HE01"
        s.add(x)
        s.commit()
        return x.id


_PREVIO = {
    "registro_partida": dict(partida_ide=8, partida_cod="02.02"),
    "registro_hora": dict(hora_ide=3, hora_codigo="HL03"),
    "empleado": dict(empleado_ide=78, empleado_nombre="Otro Trabajador",
                     empleado_dni="00000000T", recurso_ide=502),
}


# ============================== las acciones ============================= #

def _celda(fabrica, repo, editar: dict[int, float]) -> None:
    """`guardar_celda` con todas las lineas libres de la celda; `editar`:
    id -> horas nuevas."""
    with fabrica.create_session() as s:
        regs = list(s.execute(
            select(ParteRegistroOrm)
            .where(ParteRegistroOrm.document_id == DOC)
            .where(ParteRegistroOrm.deleted_at_utc.is_(None))
            .order_by(ParteRegistroOrm.id)).scalars())
        okey = obra_key_for_registro(regs[0])
        wkey = worker_key_for_registro(regs[0])
        cambios = [Cambio(id=r.id, antes=r.horas, horas=editar.get(r.id))
                   for r in regs]
        plantilla = regs[0].id
    res = repo.guardar_celda(
        obra_key=okey, worker_key=wkey, fecha_iso="2026-03-02",
        cambios=cambios, nueva_ordinaria=None, nueva_extra=None,
        hora_ordinaria=None, hora_extra=None, plantilla_esperada=plantilla,
        by=ACTOR)
    assert res["editadas"]


def _accion(accion: str, fabrica, repo, ids: dict, tocada: int) -> None:
    if accion == "registro_edit":
        assert repo.update_registro(registro_id=tocada,
                                    horas=_reg(fabrica, tocada).horas + 1)
    elif accion == "registro_partida":
        assert repo.set_registro_partida(registro_id=tocada, **PARTIDA_7)
    elif accion == "registro_hora":
        assert repo.set_registro_hora(registro_id=tocada, **HORA_HL01)
    elif accion == "registro_clase":
        res = repo.set_registro_hora(registro_id=tocada, **HORA_CIV,
                                     incidencias=TABLA)
        assert res.clase_cambiada
    elif accion == "celda_edit":
        _celda(fabrica, repo, {tocada: _reg(fabrica, tocada).horas + 1})
    elif accion == "celda_edit_extra":
        _celda(fabrica, repo, {tocada: 3.0})    # la extra auto: 2 -> 3
    elif accion == "empleado":
        assert repo.reassign_empleado_by_registro_ids(
            registro_ids=[tocada], ide=77, codigo=None, nombre="Pepe Perez",
            dni="12345678Z", reside=501) == (1, 0)
    elif accion == "parte_fecha":
        assert repo.update_parte_fecha(document_id=DOC,
                                       fecha_iso="2026-03-05",
                                       fecha_int=20260305)
    elif accion == "parte_obra":
        assert repo.update_parte_obra(document_id=DOC, obra_ide=30,
                                      obra_codigo="0300",
                                      obra_nombre="Obra Tres") is not None
    elif accion == "parte_recuperar":
        assert repo.recuperar_parte(document_id=DOC, actor=ACTOR)
    else:   # pragma: no cover - el parametrizado solo usa las de arriba
        raise AssertionError(accion)


# ============================ lo que hace sv3 ============================ #

def _clave(r) -> tuple | None:
    """La clave de junta de sv3 (`clave_guardada`) o None si no se junta."""
    recurso = r.recurso_ide if r.recurso_ide is not None else r.empleado_reside
    tipo = (r.tipo_hora or "").strip().lower()
    if (r.deleted_at_utc or r.extra_auto or (r.sigrid_estado or "").strip()
            or r.es_incidencia or r.horas is None or recurso is None
            or tipo not in ("normal", "extra") or r.hora_ide is None
            or r.obra_ide is None):
        return None
    partida = ("ide", r.partida_ide) if r.partida_ide else ("sin", r.partida)
    return (recurso, r.fecha_int, r.obra_ide, tipo, r.hora_ide, partida)


def _juntar_como_sv3(fabrica, lider: int, rol: str) -> int:
    """Todos los grupos de la misma clave del parte, en UNA entrada. En el
    grupo de `lider`, este es la superviviente (`rol` "sup") o la absorbe
    la menor de las otras ("abs"); en los demas, la menor (line_index,
    id). Devuelve cuantas lineas se absorbieron."""
    with fabrica.create_session() as s:
        regs = list(s.execute(select(ParteRegistroOrm).where(
            ParteRegistroOrm.document_id == DOC)).scalars())
        grupos: dict[tuple, list] = {}
        for r in regs:
            if (k := _clave(r)) is not None:
                grupos.setdefault(k, []).append(r)
        juntas, absorbidas_total, borradas = [], 0, set()
        for grupo in grupos.values():
            if len(grupo) < 2:
                continue
            grupo.sort(key=lambda r: (r.line_index, r.id))
            ids = [r.id for r in grupo]
            if lider in ids and rol == "sup":
                sup = next(r for r in grupo if r.id == lider)
            elif lider in ids:
                sup = next(r for r in grupo if r.id != lider)
            else:
                sup = grupo[0]
            absorbidas = [r for r in grupo if r is not sup]
            estado = {"id": sup.id, "trabajado": _trabajado(sup),
                      "horas": sup.horas, "horas_orig": sup.horas_orig,
                      "horas_extra_leidas": sup.horas_extra_leidas,
                      "partida_match_method": sup.partida_match_method,
                      "hora_match_method": sup.hora_match_method}
            filas = [{c: getattr(r, c) for c in COLUMNAS} for r in absorbidas]
            total = round(sum(_trabajado(r) for r in grupo), 2)
            autos = [x for x in regs if x.extra_auto
                     and x.id not in borradas and _pareja(x) == _pareja(sup)]
            for r in absorbidas:          # el revert borra sus extras
                for x in regs:
                    if (x.extra_auto and x.id not in borradas
                            and _pareja(x) == _pareja(r)
                            and _pareja(x) != _pareja(sup)):
                        borradas.add(x.id)
                        s.delete(x)
                borradas.add(r.id)
                s.delete(r)
            if autos and (sup.tipo_hora or "normal") == "normal":
                sup.horas_orig = total    # reparte reutilizando las suyas
                sup.horas = round(total - sum(x.horas for x in autos), 2)
            else:
                sup.horas, sup.horas_orig = total, None
            juntas.append({"superviviente": estado, "absorbidas": filas})
            absorbidas_total += len(absorbidas)
        assert juntas, "la accion tenia que dejar algo que juntar"
        s.add(UndoLogOrm(
            created_at_utc=datetime.now(timezone.utc).isoformat(),
            action="juntar_lineas",
            description=f"Juntar líneas (automático) · {len(juntas)}",
            payload=json.dumps({"documento": DOC, "juntas": juntas},
                               default=str),
            undone=False, actor="sv3"))
        s.commit()
        return absorbidas_total


# =============================== el invariante =========================== #

def _foto(fabrica) -> tuple[dict, set]:
    """(lineas vivas que no son extra automatica: id -> (tipo, incidencia,
    trabajado); ids de las extra automaticas vivas)."""
    manuales, autos = {}, set()
    with fabrica.create_session() as s:
        for r in s.execute(select(ParteRegistroOrm).where(
                ParteRegistroOrm.document_id == DOC)).scalars():
            if r.deleted_at_utc:
                continue
            if r.extra_auto:
                autos.add(r.id)
            else:
                manuales[r.id] = ((r.tipo_hora or "").strip().lower(),
                                  bool(r.es_incidencia),
                                  round(_trabajado(r), 2))
    return manuales, autos


def _reparto(manuales: dict) -> tuple[float, float]:
    """(ordinaria trabajada, extra manual) del parte."""
    ordinaria = sum(t for tipo, inc, t in manuales.values()
                    if not inc and tipo != "extra")
    extra = sum(t for tipo, inc, t in manuales.values()
                if not inc and tipo == "extra")
    return round(ordinaria, 2), round(extra, 2)


#: Linea tocada por la accion; con «sup» va de superviviente y con «abs»,
#: de absorbida. `registro_clase`: la tocada no se junta (ver docstring).
TOCADA = {"sup": "A", "abs": "B"}
CLASE_TOCADA = {True: "X", False: "Y"}

ACCIONES = ("registro_edit", "registro_partida", "registro_hora",
            "registro_clase", "celda_edit", "empleado", "parte_fecha",
            "parte_obra", "parte_recuperar")

IMPOSIBLES = {
    "registro_clase": "la tocada queda sin horas o incidencia y no se "
                      "junta (R4); se separa la junta del resto del parte",
}

CASOS = [(acc, rol, auto) for acc in ACCIONES for rol in ("sup", "abs")
         for auto in (False, True)]
CASOS += [("celda_edit_extra", rol, True) for rol in ("sup", "abs")]


@pytest.mark.parametrize(("accion", "rol", "con_auto"), CASOS)
def test_f089_c3_invariante_accion_junta_y_deshacer(accion, rol,
                                                    con_auto) -> None:
    linea = TOCADA[rol]
    if accion == "registro_clase":
        linea = CLASE_TOCADA[con_auto]
    fabrica, repo, ids = _montar(accion, TOCADA[rol], con_auto)
    tocada = ids["X"] if accion == "celda_edit_extra" else ids[linea]
    antes_manuales, antes_autos = _foto(fabrica)
    _accion(accion, fabrica, repo, ids, tocada)
    lider = ids[TOCADA[rol]] if accion == "registro_clase" else tocada
    absorbidas = _juntar_como_sv3(fabrica, lider, rol)
    res = repo.undo_last(actor=ACTOR)
    assert res["ok"] and res["action"] == accion.replace("_extra", "")
    assert res["omitidos"] == 0
    assert res["lineas_separadas"] == absorbidas >= 1
    manuales, autos = _foto(fabrica)
    assert not (antes_autos & set(manuales)), "extra automatica vuelta manual"
    assert autos <= antes_autos, "extra automatica que no estaba"
    assert manuales == antes_manuales
    assert _reparto(manuales) == _reparto(antes_manuales)


def test_f089_c3_reproduccion_del_reviewer_extra_materializada() -> None:
    """A 4/6 con su extra automatica X (2 h), B 3 h e Y manual (1 h): la
    celda pasa X a 3 (la materializa), sv3 junta X con Y y deshacer
    devuelve X automatica con 2 h: 10 h trabajadas (6 + 3 + 1), no 12."""
    for rol in ("sup", "abs"):
        fabrica, repo, ids = _montar("celda_edit_extra", "A", True)
        _accion("celda_edit_extra", fabrica, repo, ids, ids["X"])
        _juntar_como_sv3(fabrica, ids["X"], rol)
        repo.undo_last(actor=ACTOR)
        x = _reg(fabrica, ids["X"])
        assert (x.horas, x.extra_auto) == (2.0, True)
        assert sum(t for *_r, t in _foto(fabrica)[0].values()) == 10.0

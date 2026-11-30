# tests/test_f057_pedido_celda.py
"""F-057 · el pedido de recálculo del editor de celda incluye todos los
partes con líneas en la celda (no solo los tocados).

Núcleo puro (`partes_restantes`, R15) y, con el montaje de F-049
(`tests/test_f049_guardar_celda.py`: SQLite en memoria con el ORM real,
cola y Sigrid falsos), guardar (R1-R12) y deshacer (R13, R14). Ni red ni
PostgreSQL. Nombres, DNIs y recursos SINTÉTICOS.
"""
from __future__ import annotations

from application.services.edicion_celda import partes_restantes


# ========================= R15 · núcleo puro ============================ #

def test_f057_r15_orden_de_aparicion_sin_repetir():
    assert partes_restantes(["d-b", "d-a", "d-b", "d-c", "d-a"], []) == (
        "d-b", "d-a", "d-c")


def test_f057_r15_sin_vacios():
    assert partes_restantes([None, "d-a", "", None, "d-b"], []) == (
        "d-a", "d-b")


def test_f057_r15_sin_los_ya_incluidos():
    assert partes_restantes(["d-y", "d-y2", "d-y", "d-y3"],
                            ("d-y", "d-y3")) == ("d-y2",)


def test_f057_r15_todo_incluido_es_vacio():
    assert partes_restantes(["d-y", "d-y"], ["d-y"]) == ()
    assert partes_restantes([], ["d-y"]) == ()


def test_f057_r15_acepta_iterables_de_un_solo_uso():
    documentos = (d for d in ["d-y", "d-y2", "d-y2"])
    incluidos = (d for d in ["d-y"])
    assert partes_restantes(documentos, incluidos) == ("d-y2",)


# ======================================================================= #
# Guardar (`POST /api/matriz/celda`): R1-R12, E1-E8 y E10
# ======================================================================= #

import logging  # noqa: E402

from application.services.edicion_celda import Cambio  # noqa: E402
from application.services.seguimiento_recalculo import (  # noqa: E402
    MOTIVO_RECALCULANDO,
)
from infrastructure.database.orm_models import (  # noqa: E402
    ParteDocumentOrm,
)
from tests.test_f049_guardar_celda import (  # noqa: E402,F401
    ACTOR,
    AHORA,
    CABECERA,
    FECHA,
    KEY_Y,
    OBRA_X,
    OBRA_Y,
    WK,
    ColaFake,
    _doc,
    _fila,
    _poner_pedido,
    _post,
    _reg,
    _seguimiento,
    _undo,
    _undos,
    entorno,
    montaje,
)

#: Claves de la respuesta del POST (F-049 R22); F-057 no las cambia (R10).
CLAVES_RESPUESTA = {"ok", "editadas", "creadas", "recalculo", "afectadas"}


# ------------------------------ escenarios ------------------------------ #

def _dos_partes_libres(s) -> dict:
    """E1: dos partes de la obra Y, mismo recurso y día: `d-y` con 2 extra
    y `d-y2` con 8 ordinarias, las dos libres."""
    _doc(s, "d-y", OBRA_Y)
    _doc(s, "d-y2", OBRA_Y)
    return {"y": _reg(s, "d-y", OBRA_Y, 0, tipo="extra", horas=2.0),
            "y2": _reg(s, "d-y2", OBRA_Y, 0, horas=8.0)}


def _con_congelado(s) -> dict:
    """E2: `d-y` libre y `d-y2` aprobado (su línea, congelada)."""
    _doc(s, "d-y", OBRA_Y)
    _doc(s, "d-y2", OBRA_Y, aprobado=True)
    return {"y": _reg(s, "d-y", OBRA_Y, 0, tipo="extra", horas=2.0),
            "y2": _reg(s, "d-y2", OBRA_Y, 0, horas=8.0)}


def _con_otra_obra(s) -> dict:
    """E3: E1 y `d-x` (obra X) con 4 ordinarias del recurso ese día."""
    ids = _dos_partes_libres(s)
    _doc(s, "d-x", OBRA_X)
    ids["x"] = _reg(s, "d-x", OBRA_X, 0, horas=4.0)
    return ids


def _con_papelera(s) -> dict:
    """E4: `d-y` libre; la única línea de `d-y2` en la celda, en la
    papelera."""
    _doc(s, "d-y", OBRA_Y)
    _doc(s, "d-y2", OBRA_Y)
    return {"y": _reg(s, "d-y", OBRA_Y, 0, tipo="extra", horas=2.0),
            "y2": _reg(s, "d-y2", OBRA_Y, 0, horas=8.0,
                       deleted_at_utc=AHORA)}


def _con_parte_en_papelera(s) -> dict:
    """R4: `d-y2` entero en la papelera (documento inactivo)."""
    ids = _dos_partes_libres(s)
    s.get(ParteDocumentOrm, "d-y2").is_active = False
    return ids


def _dos_solo_extra(s) -> dict:
    """E5: `d-y` con 10 extra y `d-y2` con 1 extra, las dos libres."""
    _doc(s, "d-y", OBRA_Y)
    _doc(s, "d-y2", OBRA_Y)
    return {"y": _reg(s, "d-y", OBRA_Y, 0, tipo="extra", horas=10.0),
            "y2": _reg(s, "d-y2", OBRA_Y, 0, tipo="extra", horas=1.0)}


def _con_incidencia(s) -> dict:
    """E10: E1 y `d-v` (obra Y) con solo una incidencia V del recurso
    ese día."""
    ids = _dos_partes_libres(s)
    _doc(s, "d-v", OBRA_Y)
    ids["v"] = _reg(s, "d-v", OBRA_Y, 0, tipo="V", horas=None,
                    es_incidencia=True, incidencia_codigo="V")
    return ids


def _guardar_e1(cliente, ids):
    """Cambia la extra de `d-y` de 2 a 3; `d-y2` va sin cambiar (el popup
    manda todas las libres, F-049 R7/R12)."""
    r = _post(cliente, [(ids["y"], 2.0, 3.0), (ids["y2"], 8.0, 8.0)])
    assert r.status_code == 200, r.text
    return r


def _espiar_marcar(entorno, repo) -> list:
    """Apunta la lista de partes de cada `marcar_recalculo_pedido_compartido`
    (la que recibe tras quitar repetidos) y deja que marque."""
    llamadas: list = []
    original = repo.marcar_recalculo_pedido_compartido

    def espia(ids, **kw):
        llamadas.append(list(ids))
        return original(ids, **kw)
    entorno.setattr(repo, "marcar_recalculo_pedido_compartido", espia)
    return llamadas


def _guardar_directo(repo, cambios, *, nueva_ordinaria=None):
    ctx = repo.contexto_celda(obra_key=KEY_Y, worker_key=WK, fecha_iso=FECHA)
    return repo.guardar_celda(
        obra_key=KEY_Y, worker_key=WK, fecha_iso=FECHA,
        cambios=[Cambio(i, a, h) for i, a, h in cambios],
        nueva_ordinaria=nueva_ordinaria, nueva_extra=None,
        hora_ordinaria=None, hora_extra=None,
        plantilla_esperada=ctx["plantilla_id"], by=ACTOR)


# ------------------------- R1, R2, R12 · E1 ----------------------------- #

def test_f057_e1_r1_mismo_pedido_en_el_resto_de_la_celda(montaje):
    cliente, _repo, fabrica, ids, cola = montaje(_dos_partes_libres)
    r = _guardar_e1(cliente, ids)
    assert r.json()["recalculo"] == "pedido"
    pedido_y, _ = _seguimiento(fabrica, "d-y")
    pedido_y2, _ = _seguimiento(fabrica, "d-y2")
    assert pedido_y is not None and pedido_y2 == pedido_y
    ((_nombre, mensaje),) = cola.enviados
    assert mensaje["document_id"] == "d-y"
    assert mensaje["motivo"] == "edicion_celda"
    assert _fila(fabrica, ids["y2"]).horas == 8.0          # no se escribe


def test_f057_e1_r2_una_sola_marca_en_orden(montaje, entorno):
    cliente, repo, _fabrica, ids, _cola = montaje(_dos_partes_libres)
    llamadas = _espiar_marcar(entorno, repo)
    _guardar_e1(cliente, ids)
    assert llamadas == [["d-y", "d-y2"]]


def test_f057_e3_r2_tocados_resto_y_afectados(montaje, entorno):
    cliente, repo, fabrica, ids, cola = montaje(_con_otra_obra)
    llamadas = _espiar_marcar(entorno, repo)
    r = _guardar_e1(cliente, ids)
    assert llamadas == [["d-y", "d-y2", "d-x"]]
    assert [a["document_id"] for a in r.json()["afectadas"]] == ["d-x"]
    pedidos = {d: _seguimiento(fabrica, d)[0] for d in ("d-y", "d-y2", "d-x")}
    assert len(set(pedidos.values())) == 1 and None not in pedidos.values()
    ((_nombre, mensaje),) = cola.enviados
    assert mensaje["document_id"] == "d-y"


def test_f057_e1_r12_repositorio_devuelve_de_la_celda(montaje):
    _cliente, repo, _fabrica, ids, _cola = montaje(_dos_partes_libres)
    res = _guardar_directo(repo, [(ids["y"], 2.0, 3.0), (ids["y2"], 8.0, 8.0)])
    assert res["documentos"] == ["d-y"]
    assert res["de_la_celda"] == ["d-y2"]
    assert res["afectadas"] == []


def test_f057_e3_r12_el_resto_no_incluye_otras_obras(montaje):
    _cliente, repo, _fabrica, ids, _cola = montaje(_con_otra_obra)
    res = _guardar_directo(repo, [(ids["y"], 2.0, 3.0), (ids["y2"], 8.0, 8.0)])
    assert res["de_la_celda"] == ["d-y2"]
    assert [a["document_id"] for a in res["afectadas"]] == ["d-x"]


# ---------------------------- R3 · E2 ----------------------------------- #

def test_f057_e2_r3_parte_congelado_de_la_celda_recibe_el_pedido(montaje):
    cliente, _repo, fabrica, ids, cola = montaje(_con_congelado)
    r = _post(cliente, [(ids["y"], 2.0, 3.0)])
    assert r.status_code == 200, r.text
    pedido_y, _ = _seguimiento(fabrica, "d-y")
    assert pedido_y is not None
    assert _seguimiento(fabrica, "d-y2") == (pedido_y, None)
    assert len(cola.enviados) == 1
    assert r.json()["afectadas"] == []


# ------------------------- R4 · E4, E10 --------------------------------- #

def test_f057_e4_r4_linea_en_la_papelera_no_es_de_la_celda(montaje):
    cliente, _repo, fabrica, ids, _cola = montaje(_con_papelera)
    r = _post(cliente, [(ids["y"], 2.0, 3.0)])
    assert r.status_code == 200, r.text
    assert _seguimiento(fabrica, "d-y")[0] is not None
    assert _seguimiento(fabrica, "d-y2") == (None, None)


def test_f057_e4_r4_r12_de_la_celda_vacio_con_la_papelera(montaje):
    _cliente, repo, _fabrica, ids, _cola = montaje(_con_papelera)
    res = _guardar_directo(repo, [(ids["y"], 2.0, 3.0)])
    assert res["documentos"] == ["d-y"] and res["de_la_celda"] == []


def test_f057_r4_parte_en_la_papelera_no_recibe_el_pedido(montaje):
    cliente, _repo, fabrica, ids, _cola = montaje(_con_parte_en_papelera)
    r = _post(cliente, [(ids["y"], 2.0, 3.0)])
    assert r.status_code == 200, r.text
    assert _seguimiento(fabrica, "d-y")[0] is not None
    assert _seguimiento(fabrica, "d-y2") == (None, None)


def test_f057_e10_r4_parte_con_solo_incidencia_no_recibe_el_pedido(montaje):
    """Caracterización: ya verde antes de F-057 (ni tocado ni afectado)."""
    cliente, _repo, fabrica, ids, _cola = montaje(_con_incidencia)
    _guardar_e1(cliente, ids)
    assert _seguimiento(fabrica, "d-v") == (None, None)


# ------------------------------ E5 -------------------------------------- #

def test_f057_e5_r1_ordinaria_nueva_y_el_otro_parte_espera(montaje):
    cliente, _repo, fabrica, ids, cola = montaje(_dos_solo_extra)
    r = _post(cliente, [(ids["y"], 10.0, 10.0), (ids["y2"], 1.0, 1.0)],
              nueva_ordinaria=8.0)
    assert r.status_code == 200, r.text
    (nueva,) = r.json()["creadas"]
    assert _fila(fabrica, nueva).document_id == "d-y"       # plantilla d-y
    pedido_y, _ = _seguimiento(fabrica, "d-y")
    assert pedido_y is not None
    assert _seguimiento(fabrica, "d-y2") == (pedido_y, None)
    ((_nombre, mensaje),) = cola.enviados
    assert mensaje["document_id"] == "d-y"


# ---------------------------- R5 · E8 ----------------------------------- #

def test_f057_e8_r5_cola_caida_quita_el_pedido_del_resto(montaje):
    cola = ColaFake(error=RuntimeError("cola caida"))
    cliente, _repo, fabrica, ids, _ = montaje(_dos_partes_libres, cola=cola)
    r = _guardar_e1(cliente, ids)
    assert r.json()["recalculo"] == "fallo"
    assert _seguimiento(fabrica, "d-y") == (None, None)
    assert _seguimiento(fabrica, "d-y2") == (None, None)


def test_f057_e8_r5_un_pedido_posterior_en_el_resto_se_respeta(montaje):
    cola = ColaFake(error=RuntimeError("cola caida"))
    cliente, _repo, fabrica, ids, _ = montaje(_dos_partes_libres, cola=cola)
    cola.al_enviar = lambda: _poner_pedido(fabrica, "d-y2", "pedido-q")
    r = _guardar_e1(cliente, ids)
    assert r.json()["recalculo"] == "fallo"
    assert _seguimiento(fabrica, "d-y") == (None, None)
    assert _seguimiento(fabrica, "d-y2") == ("pedido-q", None)


def test_f057_e8_r5_la_marca_llego_al_resto_antes_de_publicar(montaje):
    """El pedido estaba en `d-y2` al publicar (y se quita al fallar)."""
    cola = ColaFake(error=RuntimeError("cola caida"))
    cliente, _repo, fabrica, ids, _ = montaje(_dos_partes_libres, cola=cola)
    vistos: list = []
    cola.al_enviar = lambda: vistos.append(
        (_seguimiento(fabrica, "d-y")[0], _seguimiento(fabrica, "d-y2")[0]))
    _guardar_e1(cliente, ids)
    ((pedido_y, pedido_y2),) = vistos
    assert pedido_y is not None and pedido_y2 == pedido_y


# ------------------------------ R6 -------------------------------------- #

def test_f057_r6_sin_cambios_nadie_recibe_el_pedido(montaje):
    cliente, _repo, fabrica, ids, cola = montaje(_dos_partes_libres)
    r = _post(cliente, [(ids["y"], 2.0, 2.0), (ids["y2"], 8.0, 8.0)])
    assert r.status_code == 200, r.text
    assert r.json()["recalculo"] is None
    assert cola.enviados == [] and _undos(fabrica) == []
    for d in ("d-y", "d-y2"):
        assert _seguimiento(fabrica, d) == (None, None)


def test_f057_r6_r12_sin_cambios_de_la_celda_vacio(montaje):
    _cliente, repo, _fabrica, ids, _cola = montaje(_dos_partes_libres)
    res = _guardar_directo(repo, [(ids["y"], 2.0, 2.0), (ids["y2"], 8.0, 8.0)])
    assert res["documentos"] == [] and res["de_la_celda"] == []


# ------------------------------ R7 -------------------------------------- #

def test_f057_r7_editar_el_resto_espera_al_recalculo(montaje):
    cliente, _repo, fabrica, ids, _cola = montaje(_dos_partes_libres)
    _guardar_e1(cliente, ids)
    r = cliente.patch(f"/api/registros/{ids['y2']}", json={"horas": 7.0},
                      headers=CABECERA)
    assert r.status_code == 409
    assert r.json()["error"] == MOTIVO_RECALCULANDO
    assert _fila(fabrica, ids["y2"]).horas == 8.0


# ---------------------------- R8 · E6 ----------------------------------- #

def test_f057_e6_r8_resto_libre_en_espera_es_409(montaje):
    """Caracterización de F-049 R15: ya verde antes de F-057."""
    cliente, _repo, fabrica, ids, cola = montaje(_dos_partes_libres)
    _poner_pedido(fabrica, "d-y2", "pedido-q")
    r = _post(cliente, [(ids["y"], 2.0, 3.0), (ids["y2"], 8.0, 8.0)])
    assert r.status_code == 409
    assert r.json()["error"] == MOTIVO_RECALCULANDO
    assert _fila(fabrica, ids["y"]).horas == 2.0
    assert _undos(fabrica) == [] and cola.enviados == []
    assert _seguimiento(fabrica, "d-y") == (None, None)
    assert _seguimiento(fabrica, "d-y2") == ("pedido-q", None)


# ---------------------------- R9 · E7 ----------------------------------- #

def test_f057_e7_r9_congelado_en_espera_se_sustituye_sin_409(montaje):
    cliente, _repo, fabrica, ids, cola = montaje(_con_congelado)
    _poner_pedido(fabrica, "d-y2", "pedido-q")
    r = _post(cliente, [(ids["y"], 2.0, 3.0)])
    assert r.status_code == 200, r.text
    pedido_y, _ = _seguimiento(fabrica, "d-y")
    assert pedido_y is not None and pedido_y != "pedido-q"
    assert _seguimiento(fabrica, "d-y2") == (pedido_y, None)
    assert len(cola.enviados) == 1


# ------------------------------ R10 ------------------------------------- #

def test_f057_e1_r10_la_respuesta_no_cambia(montaje):
    """Caracterización de F-049 R22: ya verde antes de F-057."""
    cliente, _repo, _fabrica, ids, _cola = montaje(_dos_partes_libres)
    cuerpo = _guardar_e1(cliente, ids).json()
    assert set(cuerpo) == CLAVES_RESPUESTA
    assert cuerpo["afectadas"] == []
    assert cuerpo["editadas"] == [ids["y"]]


# ------------------------------ R11 ------------------------------------- #

def test_f057_e1_r11_info_con_de_la_celda_sin_datos_personales(montaje,
                                                                caplog):
    cliente, _repo, _fabrica, ids, _cola = montaje(_dos_partes_libres)
    with caplog.at_level(logging.INFO):
        _guardar_e1(cliente, ids)
    (traza,) = [m.getMessage() for m in caplog.records
                if m.getMessage().startswith("[celda] guardada")]
    assert "de_la_celda=['d-y2']" in traza
    assert "documentos=['d-y']" in traza
    for prohibido in ("Persona Siete", "P. Siete", "00000077A", WK):
        assert prohibido not in traza


# ======================================================================= #
# Deshacer (`/api/undo` de una `celda_edit`): R13, R14, E9
# ======================================================================= #

def test_f057_e9_r13_deshacer_pide_tambien_en_el_resto(montaje):
    cliente, _repo, fabrica, ids, cola = montaje(_dos_partes_libres)
    _guardar_e1(cliente, ids)
    pedido_guardar, _ = _seguimiento(fabrica, "d-y")
    cuerpo = _undo(cliente).json()
    assert cuerpo["ok"] is True and cuerpo["recalculo"] == "pedido"
    pedido_y, _ = _seguimiento(fabrica, "d-y")
    assert pedido_y is not None and pedido_y != pedido_guardar
    assert _seguimiento(fabrica, "d-y2") == (pedido_y, None)
    assert len(cola.enviados) == 2
    _nombre, mensaje = cola.enviados[1]
    assert (mensaje["document_id"], mensaje["motivo"]) == (
        "d-y", "deshacer_edicion_celda")


def test_f057_e9_r14_respuesta_con_de_la_celda(montaje):
    cliente, _repo, _fabrica, ids, _cola = montaje(_dos_partes_libres)
    _guardar_e1(cliente, ids)
    cuerpo = _undo(cliente).json()
    assert cuerpo["document_ids"] == ["d-y"]
    assert cuerpo["de_la_celda"] == ["d-y2"]
    assert cuerpo["afectadas"] == []


def test_f057_e9_r14_undo_last_del_repositorio(montaje):
    cliente, repo, _fabrica, ids, _cola = montaje(_dos_partes_libres)
    _guardar_e1(cliente, ids)
    res = repo.undo_last(actor=ACTOR)
    assert res["action"] == "celda_edit"
    assert res["document_ids"] == ["d-y"] and res["de_la_celda"] == ["d-y2"]


def test_f057_e3_r13_orden_document_ids_resto_y_afectadas(montaje, entorno):
    cliente, repo, _fabrica, ids, _cola = montaje(_con_otra_obra)
    _guardar_e1(cliente, ids)
    llamadas = _espiar_marcar(entorno, repo)
    cuerpo = _undo(cliente).json()
    assert llamadas == [["d-y", "d-y2", "d-x"]]
    assert cuerpo["de_la_celda"] == ["d-y2"]
    assert [a["document_id"] for a in cuerpo["afectadas"]] == ["d-x"]


def test_f057_r13_la_celda_del_momento_de_deshacer(montaje):
    """DA2-A: un parte que entra en la celda después de guardar también
    espera al deshacer; uno que sale de ella, no."""
    cliente, _repo, fabrica, ids, _cola = montaje(_dos_partes_libres)
    _guardar_e1(cliente, ids)
    with fabrica.create_session() as s:
        _doc(s, "d-y3", OBRA_Y)
        _reg(s, "d-y3", OBRA_Y, 0, tipo="extra", horas=1.0)
        s.get(ParteDocumentOrm, "d-y2").is_active = False
        s.commit()
    cuerpo = _undo(cliente).json()
    assert cuerpo["de_la_celda"] == ["d-y3"]
    pedido_y, _ = _seguimiento(fabrica, "d-y")
    assert _seguimiento(fabrica, "d-y3") == (pedido_y, None)


def test_f057_e5_r13_la_creada_en_la_papelera_no_cuenta_dos_veces(
        montaje, entorno):
    cliente, repo, fabrica, ids, _cola = montaje(_dos_solo_extra)
    r = _post(cliente, [(ids["y"], 10.0, 10.0), (ids["y2"], 1.0, 1.0)],
              nueva_ordinaria=8.0)
    (nueva,) = r.json()["creadas"]
    llamadas = _espiar_marcar(entorno, repo)
    cuerpo = _undo(cliente).json()
    assert _fila(fabrica, nueva).deleted_at_utc is not None
    assert cuerpo["document_ids"] == ["d-y"]
    assert cuerpo["de_la_celda"] == ["d-y2"]
    assert llamadas == [["d-y", "d-y2"]]


def test_f057_r14_deshacer_otra_accion_no_lleva_de_la_celda(montaje):
    cliente, _repo, _fabrica, ids, _cola = montaje(_dos_partes_libres)
    assert cliente.patch(f"/api/registros/{ids['y2']}", json={"horas": 7.0},
                         headers=CABECERA).status_code == 200
    cuerpo = _undo(cliente).json()
    assert cuerpo["ok"] is True and cuerpo["action"] != "celda_edit"
    assert "de_la_celda" not in cuerpo

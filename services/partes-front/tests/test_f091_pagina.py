# tests/test_f091_pagina.py
"""F-091 · la página `/papelera` con filtros y `POST /api/papelera/vaciar`.

- R1, R5, R7–R9, R11–R13: lo que pinta el HTML.
- R19: los 422 no borran nada (sin cuerpo, vacío, por encima del tope,
  filtro no válido); repetidos cuentan una vez.
- R29: la forma de la respuesta.
- R33: restaurar y «Eliminar» uno a uno, como hoy.

`TestClient` sobre SQLite en memoria con el ORM real. Datos sintéticos.
"""
from __future__ import annotations

import html
import json
import re
import warnings

import pytest
from dobles import FabricaSesionSqlite, sembrar_parte
from fastapi.testclient import TestClient
from sqlalchemy.exc import SAWarning

import interface_adapters.web.app as app_mod
from config.settings import Settings
from infrastructure.database.orm_models import (
    ParteDocumentOrm,
    ParteRegistroOrm,
)
from infrastructure.database.parte_repository import ParteReviewRepository
from interface_adapters.web.app import build_app


@pytest.fixture(autouse=True)
def entorno(monkeypatch):
    for clave, valor in {
        "PG_PASSWORD": "irrelevante-en-tests",
        "PG_ADMIN_PASSWORD": "irrelevante-en-tests",
        "DEFAULT_REVIEWER": "ana",
    }.items():
        monkeypatch.setenv(clave, valor)
    with warnings.catch_warnings():
        warnings.simplefilter("error", SAWarning)
        yield monkeypatch


def _marcar_doc(fabrica, document_id: str, **campos) -> None:
    with fabrica.create_session() as s:
        doc = s.get(ParteDocumentOrm, document_id)
        for k, v in campos.items():
            setattr(doc, k, v)
        s.commit()


def _marcar_reg(fabrica, registro_id: int, **campos) -> None:
    with fabrica.create_session() as s:
        reg = s.get(ParteRegistroOrm, registro_id)
        for k, v in campos.items():
            setattr(reg, k, v)
        s.commit()


def _montar():
    """Obra 10: parte `p-a` (2 líneas) y una línea suelta extra de Ana.
    Obra 20: parte `p-b` (1 línea) y una línea suelta normal de Luis."""
    fabrica = FabricaSesionSqlite()
    sembrar_parte(fabrica, [{}, {}], document_id="p-a", fecha="2026-12-01",
                  doc_en_papelera=True)
    sembrar_parte(fabrica, [{}], document_id="p-b", fecha="2026-12-10",
                  obra_ide=20, obra_codigo="0200", doc_en_papelera=True)
    (sa, _viva) = sembrar_parte(
        fabrica, [{"borrada": True, "tipo": "extra"}, {}],
        document_id="act-a", fecha="2026-12-05", empleado_ide=1,
        empleado_nombre="Ana", recurso_ide=601)
    (sb,) = sembrar_parte(
        fabrica, [{"borrada": True}], document_id="act-b",
        fecha="2026-12-12", obra_ide=20, obra_codigo="0200",
        empleado_ide=2, empleado_nombre="Luis", recurso_ide=602)
    _marcar_doc(fabrica, "p-a", deleted_at_utc="2026-12-20T10:00:00+00:00",
                deleted_by="ana@x")
    _marcar_doc(fabrica, "p-b", deleted_at_utc="2026-12-21T10:00:00+00:00")
    _marcar_reg(fabrica, sa, deleted_at_utc="2026-12-22T10:00:00+00:00",
                deleted_by="luis@x")
    _marcar_reg(fabrica, sb, deleted_at_utc="2026-12-19T10:00:00+00:00",
                deleted_by="ana@x")
    repo = ParteReviewRepository(fabrica)
    cliente = TestClient(build_app(Settings(_env_file=None),
                                   repository=repo))
    return cliente, repo, fabrica, {"sa": sa, "sb": sb}


def _pagina(cliente, **params) -> str:
    r = cliente.get("/papelera", params=params)
    assert r.status_code == 200
    return r.text


def _docs(texto: str) -> list[str]:
    return re.findall(r'data-document-id="([^"]+)"', texto)


def _regs(texto: str) -> list[int]:
    return [int(x) for x in re.findall(r'data-registro-id="(\d+)"', texto)]


def _boton(texto: str) -> str | None:
    m = re.search(r'<button[^>]*id="papelera-vaciar"[^>]*>[^<]*</button>',
                  texto)
    return m.group(0) if m else None


def _attr(etiqueta: str, nombre: str) -> str:
    m = re.search(r'%s=(["\'])(.*?)\1' % nombre, etiqueta, re.DOTALL)
    assert m, nombre
    return html.unescape(m.group(2))


# ============================ página (GET) ============================= #

def test_f091_r8_sin_filtros_la_pagina_de_hoy() -> None:
    cliente, _repo, _f, ids = _montar()
    texto = _pagina(cliente)
    assert _docs(texto) == ["p-b", "p-a"]
    assert _regs(texto) == [ids["sa"], ids["sb"]]
    assert "Partes borrados (2)" in texto
    assert "Líneas sueltas borradas (2)" in texto
    assert "Quitar filtros" not in texto
    assert ">Vaciar papelera</button>" in texto


def test_f091_r1_filtro_obra_en_la_url() -> None:
    cliente, _repo, _f, ids = _montar()
    texto = _pagina(cliente, obra="obr-10")
    assert _docs(texto) == ["p-a"]
    assert _regs(texto) == [ids["sa"]]


def test_f091_r1_filtros_combinados() -> None:
    cliente, _repo, _f, ids = _montar()
    texto = _pagina(cliente, obra="obr-20", desde="2026-12-11",
                    borrado_por="ana@x")
    assert _docs(texto) == []
    assert _regs(texto) == [ids["sb"]]


def test_f091_r8_con_filtro_n_de_total_y_quitar_filtros() -> None:
    cliente, _repo, _f, _ids = _montar()
    texto = _pagina(cliente, obra="obr-10")
    assert "Partes borrados (1 de 2)" in texto
    assert "Líneas sueltas borradas (1 de 2)" in texto
    assert re.search(r'<a[^>]*href="/papelera"[^>]*>Quitar filtros</a>',
                     texto)


def test_f091_r8_con_filtro_tabla_sin_filas_dice_0_de_n() -> None:
    cliente, _repo, _f, _ids = _montar()
    texto = _pagina(cliente, borrado_por="sin-dato")
    assert _docs(texto) == ["p-b"] and _regs(texto) == []
    assert "Líneas sueltas borradas (0 de 2)" in texto


def test_f091_r5_trabajador_o_tipo_vacian_los_partes() -> None:
    cliente, _repo, _f, ids = _montar()
    for params in ({"trabajador": "rec-601"}, {"tipo": "extra"}):
        texto = _pagina(cliente, **params)
        assert _docs(texto) == []
        assert ("Los partes no tienen trabajador ni tipo: con este filtro "
                "no se muestra ni se vacía ninguno") in texto
        assert "Partes borrados (0 de 2)" in texto
        assert _regs(texto) == [ids["sa"]]


def test_f091_r7_desplegables_con_todos_y_los_valores() -> None:
    cliente, _repo, _f, _ids = _montar()
    texto = _pagina(cliente, obra="obr-20", tipo="normal")
    for nombre in ("obra", "trabajador", "tipo", "borrado_por"):
        m = re.search(r'<select name="%s">(.*?)</select>' % nombre, texto,
                      re.DOTALL)
        assert m, nombre
        opciones = re.findall(r'<option value="([^"]*)"', m.group(1))
        assert opciones[0] == "", nombre
        assert ">Todos</option>" in m.group(1)
    obra = re.search(r'<select name="obra">(.*?)</select>', texto,
                     re.DOTALL).group(1)
    assert re.findall(r'<option value="([^"]*)"', obra) == [
        "", "obr-10", "obr-20"]
    assert '<option value="obr-20" selected>0200 · Obra Uno</option>' in obra
    assert '<option value="obr-10">0100 · Obra Uno</option>' in obra
    tipo = re.search(r'<select name="tipo">(.*?)</select>', texto,
                     re.DOTALL).group(1)
    assert '<option value="normal" selected>Ordinaria</option>' in tipo
    assert '<option value="extra">Extra</option>' in tipo
    quien = re.search(r'<select name="borrado_por">(.*?)</select>', texto,
                      re.DOTALL).group(1)
    assert re.findall(r'<option value="([^"]*)"', quien) == [
        "", "sin-dato", "ana@x", "luis@x"]
    assert '<input type="date" name="desde"' in texto
    assert '<input type="date" name="hasta"' in texto
    assert 'data-papelera-filtros' in texto


def test_f091_r7_fecha_aplicada_en_su_selector() -> None:
    cliente, _repo, _f, _ids = _montar()
    texto = _pagina(cliente, desde="2026-12-01", hasta="2026-12-15")
    assert '<input type="date" name="desde" value="2026-12-01">' in texto
    assert '<input type="date" name="hasta" value="2026-12-15">' in texto


def test_f091_r7_valor_aplicado_que_ya_no_esta_sigue_seleccionado() -> None:
    cliente, _repo, _f, _ids = _montar()
    texto = _pagina(cliente, obra="obr-99")
    assert '<option value="obr-99" selected>obr-99</option>' in texto
    assert "Nada en la papelera cumple estos filtros." in texto


@pytest.mark.parametrize("params", [
    {"desde": "2026-13-01"}, {"hasta": "ayer"},
    {"desde": "2026-12-16", "hasta": "2026-12-15"}, {"obra": "x" * 201}])
def test_f091_r9_parametro_no_valido(params) -> None:
    cliente, _repo, _f, _ids = _montar()
    texto = _pagina(cliente, **params)
    assert "data-papelera-error" in texto
    assert _docs(texto) == [] and _regs(texto) == []
    assert _boton(texto) is None
    assert "Quitar filtros" in texto


def test_f091_r11_texto_del_boton_y_sin_filas_sin_boton() -> None:
    cliente, _repo, _f, _ids = _montar()
    assert ">Vaciar lo filtrado</button>" in _pagina(cliente, obra="obr-10")
    texto = _pagina(cliente, obra="obr-99")
    assert _boton(texto) is None


def test_f091_r11_papelera_vacia_sin_boton() -> None:
    fabrica = FabricaSesionSqlite()
    cliente = TestClient(build_app(Settings(_env_file=None),
                                   repository=ParteReviewRepository(fabrica)))
    texto = _pagina(cliente)
    assert _boton(texto) is None
    assert "La papelera está vacía." in texto
    assert "data-papelera-filtros" not in texto


def test_f091_r12_por_encima_del_tope_boton_deshabilitado(entorno) -> None:
    cliente, _repo, _f, _ids = _montar()
    entorno.setattr(app_mod, "MAX_IDS_VACIAR", 3)
    texto = _pagina(cliente)
    boton = _boton(texto)
    assert boton is not None and " disabled" in boton
    assert ("Hay 4 elementos a la vista; el máximo por vaciado es 3: "
            "filtra para vaciar por partes") in texto
    texto = _pagina(cliente, obra="obr-10")
    assert " disabled" not in _boton(texto)
    assert "el máximo por vaciado" not in texto


def test_f091_r12_tope_por_defecto() -> None:
    assert app_mod.MAX_IDS_VACIAR == 5000


def test_f091_r13_ids_firmas_y_filtros_en_el_html() -> None:
    cliente, _repo, _f, ids = _montar()
    texto = _pagina(cliente, obra="obr-10", desde="2026-12-01")
    assert re.search(r'data-document-id="p-a" data-borrado='
                     r'"2026-12-20T10:00:00\+00:00" data-num-lineas="2"',
                     texto)
    assert re.search(r'data-registro-id="%s" data-borrado='
                     r'"2026-12-22T10:00:00\+00:00"' % ids["sa"], texto)
    boton = _boton(texto)
    assert json.loads(_attr(boton, "data-filtros")) == {
        "obra": "obr-10", "desde": "2026-12-01"}
    assert _attr(boton, "data-filtros-texto") == (
        "Obra 0100 · Obra Uno · Fecha desde el 01/12/2026")
    sin = _boton(_pagina(cliente))
    assert json.loads(_attr(sin, "data-filtros")) == {}
    assert _attr(sin, "data-filtros-texto") == ""


# ============================ vaciar (POST) ============================ #

def _cuerpo(repo, **filtros) -> dict:
    from application.services.papelera_filtros import leer_filtro
    pap = repo.list_papelera(leer_filtro(filtros))
    return {"partes": [{"id": d["document_id"], "borrado": d["deleted_at_utc"]}
                       for d in pap["documentos"]],
            "lineas": [{"id": r["registro_id"], "borrado": r["deleted_at_utc"]}
                       for r in pap["registros"]],
            "filtros": filtros}


def test_f091_r29_respuesta_y_solo_lo_filtrado() -> None:
    cliente, repo, fabrica, ids = _montar()
    r = cliente.post("/api/papelera/vaciar", json=_cuerpo(repo, obra="obr-10"))
    assert r.status_code == 200
    assert r.json() == {"ok": True, "documentos": 1, "registros": 1,
                        "omitidos": 0, "desfasados": 0}
    with fabrica.create_session() as s:
        assert s.get(ParteDocumentOrm, "p-a") is None
        assert s.get(ParteDocumentOrm, "p-b") is not None
        assert s.get(ParteRegistroOrm, ids["sa"]) is None
        assert s.get(ParteRegistroOrm, ids["sb"]) is not None


def test_f091_r29_partes_borrados_solo_si_hay() -> None:
    fabrica = FabricaSesionSqlite()
    repo = ParteReviewRepository(fabrica)
    for rid in sembrar_parte(fabrica, [{}], document_id="ret"):
        repo.borrar_linea(registro_id=rid, by="ana@x")
    cliente = TestClient(build_app(Settings(_env_file=None),
                                   repository=repo))
    r = cliente.post("/api/papelera/vaciar", json=_cuerpo(repo))
    assert r.json() == {"ok": True, "documentos": 0, "registros": 1,
                        "omitidos": 0, "desfasados": 0, "partes_borrados": 1}


def test_f091_r29_desfasados_en_la_respuesta() -> None:
    cliente, repo, _f, _ids = _montar()
    cuerpo = _cuerpo(repo)
    repo.restore_document(document_id="p-a")
    r = cliente.post("/api/papelera/vaciar", json=cuerpo)
    assert r.json()["desfasados"] == 1 and r.json()["documentos"] == 1


class _Espia:
    def __init__(self, monkeypatch, repo) -> None:
        self.llamadas = 0
        original = repo.vaciar_papelera

        def _vaciar(**kw):
            self.llamadas += 1
            return original(**kw)
        monkeypatch.setattr(repo, "vaciar_papelera", _vaciar)


def _sin_tocar(repo) -> None:
    assert repo.count_papelera() == 4


def test_f091_r19_sin_cuerpo_422(entorno) -> None:
    cliente, repo, _f, _ids = _montar()
    espia = _Espia(entorno, repo)
    assert cliente.post("/api/papelera/vaciar").status_code == 422
    assert espia.llamadas == 0
    _sin_tocar(repo)


def test_f091_r19_sin_elementos_422(entorno) -> None:
    cliente, repo, _f, _ids = _montar()
    espia = _Espia(entorno, repo)
    for cuerpo in ({}, {"partes": [], "lineas": [], "filtros": {}}):
        r = cliente.post("/api/papelera/vaciar", json=cuerpo)
        assert r.status_code == 422
        assert r.json() == {"ok": False, "error": "No hay nada que vaciar"}
    assert espia.llamadas == 0
    _sin_tocar(repo)


def test_f091_r19_por_encima_del_tope_sumando_422(entorno) -> None:
    cliente, repo, _f, _ids = _montar()
    espia = _Espia(entorno, repo)
    cuerpo = _cuerpo(repo)
    cuerpo["partes"] += [{"id": f"x-{i}", "borrado": "b"}
                         for i in range(2999)]
    cuerpo["lineas"] += [{"id": 100000 + i, "borrado": "b"}
                         for i in range(2000)]
    r = cliente.post("/api/papelera/vaciar", json=cuerpo)
    assert r.status_code == 422
    assert r.json() == {"ok": False, "error": (
        "Demasiados elementos (5003); el máximo es 5000: filtra para "
        "vaciar por partes")}
    assert espia.llamadas == 0
    _sin_tocar(repo)


def test_f091_r19_en_el_tope_justo_pasa(entorno) -> None:
    cliente, repo, _f, _ids = _montar()
    cuerpo = _cuerpo(repo)
    cuerpo["partes"] += [{"id": f"x-{i}", "borrado": "b"}
                         for i in range(4996)]
    r = cliente.post("/api/papelera/vaciar", json=cuerpo)
    assert r.status_code == 200
    assert r.json()["desfasados"] == 4996 and r.json()["documentos"] == 2


def test_f091_r19_5001_en_una_lista_422(entorno) -> None:
    cliente, repo, _f, _ids = _montar()
    espia = _Espia(entorno, repo)
    cuerpo = {"partes": [{"id": f"x-{i}", "borrado": "b"}
                         for i in range(5001)], "lineas": [], "filtros": {}}
    assert cliente.post("/api/papelera/vaciar",
                        json=cuerpo).status_code == 422
    assert espia.llamadas == 0
    _sin_tocar(repo)


def test_f091_r19_repetidos_cuentan_una_vez(entorno) -> None:
    cliente, repo, _f, _ids = _montar()
    espia = _Espia(entorno, repo)
    cuerpo = _cuerpo(repo, obra="obr-10")
    cuerpo["partes"] = cuerpo["partes"] * 3
    cuerpo["lineas"] = cuerpo["lineas"] * 2
    r = cliente.post("/api/papelera/vaciar", json=cuerpo)
    assert r.json() == {"ok": True, "documentos": 1, "registros": 1,
                        "omitidos": 0, "desfasados": 0}
    assert espia.llamadas == 1
    # Repetidos hasta pasar el tope en bruto, pero no tras quitarlos.
    entorno.setattr(app_mod, "MAX_IDS_VACIAR", 2)
    cuerpo = _cuerpo(repo)
    cuerpo["lineas"] = cuerpo["lineas"] * 3
    r = cliente.post("/api/papelera/vaciar", json=cuerpo)
    assert r.status_code == 200 and r.json()["registros"] == 1


@pytest.mark.parametrize("filtros", [
    {"desde": "2026-13-01"}, {"desde": "2026-12-16", "hasta": "2026-12-15"},
    {"obra": "x" * 201}])
def test_f091_r19_filtro_no_valido_422(entorno, filtros) -> None:
    cliente, repo, _f, _ids = _montar()
    espia = _Espia(entorno, repo)
    cuerpo = _cuerpo(repo)
    cuerpo["filtros"] = filtros
    r = cliente.post("/api/papelera/vaciar", json=cuerpo)
    assert r.status_code == 422
    assert r.json()["ok"] is False and r.json()["error"]
    assert espia.llamadas == 0
    _sin_tocar(repo)


def test_f091_r19_item_mal_formado_422(entorno) -> None:
    cliente, repo, _f, _ids = _montar()
    espia = _Espia(entorno, repo)
    for cuerpo in ({"partes": [{"id": "", "borrado": "b"}]},
                   {"lineas": [{"id": 0, "borrado": "b"}]},
                   {"lineas": [{"id": 1, "borrado": ""}]},
                   {"partes": [{"id": "x" * 37, "borrado": "b"}]},
                   {"partes": [{"id": "x", "borrado": "b" * 65}]}):
        assert cliente.post("/api/papelera/vaciar",
                            json=cuerpo).status_code == 422, cuerpo
    assert espia.llamadas == 0


def test_f091_r19_limites_de_los_items() -> None:
    """Id de parte de 1 carácter y firma de 64 valen; firma de 65, no."""
    cliente, repo, _f, ids = _montar()
    for cuerpo in ({"partes": [{"id": "x", "borrado": "b"}]},
                   {"lineas": [{"id": ids["sa"], "borrado": "b" * 64}]},
                   {"partes": [{"id": "x" * 36, "borrado": "b" * 64}]}):
        r = cliente.post("/api/papelera/vaciar", json=cuerpo)
        assert r.status_code == 200, cuerpo
        assert r.json()["desfasados"] == 1, cuerpo
    r = cliente.post("/api/papelera/vaciar",
                     json={"lineas": [{"id": ids["sa"], "borrado": "b" * 65}]})
    assert r.status_code == 422
    _sin_tocar(repo)


def test_f091_r24_post_con_tipo_no_borra_partes() -> None:
    cliente, repo, fabrica, ids = _montar()
    cuerpo = _cuerpo(repo)            # todo lo visible sin filtro
    cuerpo["filtros"] = {"tipo": "extra"}
    r = cliente.post("/api/papelera/vaciar", json=cuerpo)
    assert r.json() == {"ok": True, "documentos": 0, "registros": 1,
                        "omitidos": 0, "desfasados": 3}
    with fabrica.create_session() as s:
        assert s.get(ParteRegistroOrm, ids["sa"]) is None


# ============================ lo que no cambia ========================= #

def test_f091_r33_restaurar_y_eliminar_uno_a_uno() -> None:
    cliente, repo, fabrica, ids = _montar()
    assert cliente.post("/api/documento/p-a/restore").json()["ok"] is True
    assert cliente.post(f"/api/registro/{ids['sb']}/restore"
                        ).json()["ok"] is True
    # F-096 (R11): las respuestas llevan ademas `repartos_anulados`.
    assert cliente.post("/api/documento/p-b/hard-delete").json() == {
        "ok": True, "repartos_anulados": []}
    assert cliente.post(f"/api/registro/{ids['sa']}/hard-delete"
                        ).json() == {"ok": True, "repartos_anulados": []}
    assert repo.count_papelera() == 0
    with fabrica.create_session() as s:
        assert s.get(ParteDocumentOrm, "p-a").deleted_at_utc is None

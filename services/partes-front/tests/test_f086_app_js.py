# tests/test_f086_app_js.py
"""F-086 · lo que hace `app.js`, EJECUTADO en node (patrón de F-085 R13).

- R10: `corregirClaseVista` manda UNA vez la corrección de las filas
  marcadas y avisa con «Actualizar» (sin recargar sola).

Sin red ni navegador: un `document` y un `fetch` dobles.
"""
from __future__ import annotations

import json
import re

from tests.test_f085_conversion import APP_JS, _node


def _funcion(nombre: str, js: str | None = None) -> str:
    """Una función de `app.js` a dos espacios de sangría (dentro del IIFE)."""
    js = js if js is not None else APP_JS.read_text(encoding="utf-8")
    m = re.search(r"\n  function %s\(.*?\n  \}\n" % re.escape(nombre), js,
                  re.DOTALL)
    assert m, f"app.js no define {nombre}"
    return m.group(0)


# ================================ R10 ================================== #

def _ejecutar_corregir(filas, respuesta, *, con_caja=True, falla=False):
    """`filas`: dicts con `id`, `congelado`, `recalculando`. Devuelve los
    pedidos, el aviso y las recargas."""
    programa = """
var FILAS = %s, RESPUESTA = %s, CON_CAJA = %s, FALLA = %s;
var pedidos = [], recargas = 0;
var window = { location: { reload: function () { recargas += 1; } } };
var boton = null;
var caja = { hidden: true, innerHTML: "",
  querySelector: function () {
    if (this.innerHTML.indexOf("data-clase-actualizar") < 0) return null;
    boton = boton || { escuchas: {}, addEventListener: function (t, f) {
      this.escuchas[t] = f; } };
    return boton; } };
function fila(f) {
  return { getAttribute: function (a) {
             return a === "data-registro-id" ? String(f.id) : null; },
           hasAttribute: function (a) {
             return a === "data-congelado" ? !!f.congelado : false; },
           closest: function (sel) {
             return (sel.indexOf("data-recalculando") >= 0 && f.recalculando)
               ? {} : null; } };
}
var document = {
  querySelectorAll: function (sel) {
    if (sel.indexOf('data-clase-corregir="1"') < 0) return [];
    return FILAS.map(fila); },
  getElementById: function (id) {
    return (id === "clase-aviso" && CON_CAJA) ? caja : null; } };
function fetch(url, opts) {
  pedidos.push({ url: url, metodo: opts.method,
                 cuerpo: JSON.parse(opts.body) });
  if (FALLA) return Promise.reject(new Error("red"));
  return Promise.resolve({ ok: RESPUESTA !== null,
    status: RESPUESTA === null ? 500 : 200,
    json: function () { return Promise.resolve(RESPUESTA || {}); } });
}
%s
corregirClaseVista();
setTimeout(function () {
  var pulsado = 0;
  if (boton && boton.escuchas.click) { boton.escuchas.click(); pulsado = 1; }
  console.log(JSON.stringify({ pedidos: pedidos, aviso: caja.innerHTML,
    oculto: caja.hidden, recargas_antes: 0, recargas: recargas,
    pulsado: pulsado }));
}, 50);
""" % (json.dumps(filas), json.dumps(respuesta), json.dumps(con_caja),
       json.dumps(falla), _funcion("corregirClaseVista"))
    return _node(programa)


def test_f086_r10_manda_una_vez_las_marcadas() -> None:
    out = _ejecutar_corregir(
        [{"id": 5}, {"id": 6, "congelado": True},
         {"id": 7, "recalculando": True}, {"id": 8}],
        {"ok": True, "convertidas": [5, 8], "saltadas": {},
         "recalculo": "pedido"})
    assert out["pedidos"] == [{"url": "/api/registros/corregir-clase",
                               "metodo": "POST",
                               "cuerpo": {"registro_ids": [5, 8]}}]


def test_f086_r10_sin_filas_ninguna_peticion() -> None:
    out = _ejecutar_corregir([], None)
    assert out["pedidos"] == [] and out["oculto"] is True
    out = _ejecutar_corregir([{"id": 6, "congelado": True},
                              {"id": 7, "recalculando": True}], None)
    assert out["pedidos"] == []


def test_f086_r10_avisa_con_actualizar_sin_recargar_sola() -> None:
    out = _ejecutar_corregir(
        [{"id": 5}, {"id": 8}],
        {"ok": True, "convertidas": [5, 8], "saltadas": {},
         "recalculo": "pedido"})
    assert out["oculto"] is False
    assert "2 línea(s) pasaron a incidencia por su código" in out["aviso"]
    assert ">Actualizar</button>" in out["aviso"]
    # Recargar solo al pulsar «Actualizar» (F-024 DA9).
    assert out["pulsado"] == 1 and out["recargas"] == 1


def test_f086_r10_sin_convertidas_o_error_nada() -> None:
    for respuesta in ({"ok": True, "convertidas": [], "saltadas": {"5": "x"},
                       "recalculo": None}, None):
        out = _ejecutar_corregir([{"id": 5}], respuesta)
        assert len(out["pedidos"]) == 1
        assert out["oculto"] is True and out["aviso"] == ""
        assert out["recargas"] == 0
    out = _ejecutar_corregir([{"id": 5}], None, falla=True)
    assert out["oculto"] is True and out["recargas"] == 0


def test_f086_r10_se_llama_al_cargar() -> None:
    """Una sola llamada, en el `DOMContentLoaded` del bloque del selector
    (corre sin transfer), antes de pedir los tipos de hora."""
    js = APP_JS.read_text(encoding="utf-8")
    assert js.count("corregirClaseVista();") == 1
    i = js.index("corregirClaseVista();")
    bloque = js[js.rindex('document.addEventListener("DOMContentLoaded"',
                          0, i):i]
    assert "wireAddLine();" in bloque

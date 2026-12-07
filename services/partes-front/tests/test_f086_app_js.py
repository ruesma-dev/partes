# tests/test_f086_app_js.py
"""F-086 · lo que hace `app.js`, EJECUTADO en node (patrón de F-085 R13).

- R10: `corregirClaseVista` manda UNA vez la corrección de las filas
  marcadas y avisa con «Actualizar» (sin recargar sola).
- R13, R14: `wireIncidencia` compartida y el diálogo «Añadir línea».
- R17: la casilla «0» (atributos de la vista real) en el filtro por día y
  en el editor de F-049.
- R19, R20, R22: «Aprobar seleccionadas» con borradas, el aviso del modal
  y los botones por línea.

Sin red ni navegador: un `document` y un `fetch` dobles.
"""
from __future__ import annotations

import json
import re

import pytest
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
    # No recarga sola (F-024 DA9): el botón es el «Actualizar» de F-024,
    # cuyo clic recoge el bloque de aprobar (`data-sigrid-actualizar`).
    assert "data-sigrid-actualizar>Actualizar</button>" in out["aviso"]
    assert out["recargas"] == 0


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


# ====================== Parte B · R13 y R14 (diálogo) ===================== #

_EL = """
function El(id, v) { this.id = id; this.value = v === undefined ? "" : v;
  this.hidden = false; this.disabled = false; this.textContent = "";
  this.className = ""; this.checked = false; this._l = {};
  this.classList = { add: function () {}, remove: function () {} }; }
El.prototype.addEventListener = function (t, f) {
  (this._l[t] = this._l[t] || []).push(f); };
El.prototype.dispatchEvent = function (ev) { var self = this;
  (this._l[ev.type] || []).forEach(function (f) { f.call(self, ev); });
  return true; };
El.prototype.fire = function (t) { return this.dispatchEvent({ type: t,
  target: this }); };
"""


def test_f086_r13_wire_incidencia_excluyente() -> None:
    programa = _EL + """
var inc = new El("inc", ""), ord = new El("ord", "8"), ext = new El("ext", "0");
var cambios = 0, pasos = [];
function foto() { pasos.push([inc.disabled, ord.disabled, ext.disabled,
  String(ord.value), String(ext.value)]); }
%s
wireIncidencia(inc, ord, ext, function () { cambios += 1; });
foto();
ord.value = "0"; ord.fire("input"); foto();
inc.value = "V"; inc.fire("change"); foto();
inc.value = ""; inc.fire("change"); foto();
ext.value = "-2"; ext.fire("input"); foto();
console.log(JSON.stringify({ pasos: pasos, cambios: cambios }));
""" % _funcion("wireIncidencia")
    out = _node(programa)
    assert out["pasos"] == [
        [True, False, False, "8", "0"],      # al montar: 8 h, sin incidencia
        [False, False, False, "0", "0"],     # sin horas: incidencia libre
        [False, True, True, "0", "0"],       # con incidencia: horas a 0
        [False, False, False, "0", "0"],     # sin incidencia: horas libres
        [True, False, False, "0", "-2"],     # con horas: incidencia bloqueada
    ]
    assert out["cambios"] == 5


def test_f086_r13_una_sola_funcion_compartida() -> None:
    js = APP_JS.read_text(encoding="utf-8")
    assert len(re.findall(r"function wireIncidencia\(", js)) == 1
    assert "\n  function wireIncidencia(inc, ord, ext, alCambiar) {" in js
    nuevo = _funcion("wireNuevoParte", js)
    assert "function wireIncidencia" not in nuevo
    assert re.search(r"wireIncidencia\(document\.getElementById\(\"incidencia\"\)",
                     nuevo)
    assert "updateBtn);" in nuevo
    anadir = _funcion("wireAddLine", js)
    assert anadir.count("wireIncidencia(") == 1


_ADDLINE = _EL + """
var els = {};
var document = { getElementById: function (id) {
    return els[id] || (els[id] = new El(id)); },
  body: new El("body") };
var abrir = null, pedidos = [];
function _bindClick(sel, fn) { abrir = fn; }
function _partidaCombo() { return { reload: function () {} }; }
function _comboSimple() {}
function fetchObras() { return Promise.resolve([]); }
function fijarEmpresa() {} function empresaDeSelect() { return null; }
function deLaEmpresaDe() { return null; }
function obraLabel() {} function recLabel() {} function dniSufijo() {}
var window = { location: { reload: function () {} } };
function fetch(url, opts) {
  pedidos.push({ url: url, cuerpo: JSON.parse(opts.body) });
  return Promise.resolve({ json: function () {
    return Promise.resolve({ ok: false, error: "x" }); } });
}
%s
%s
wireAddLine();
var BOTON = { dataset: { obraIde: "10", obraCodigo: "0100",
  obraNombre: "Obra Uno", obraLabel: "0100", empNombre: "Pepe Perez",
  empLabel: "Pepe Perez", empIde: "77", fecha: "2026-03-03" } };
function foto() { var g = document.getElementById;
  return [g("addline-incidencia").value, g("addline-incidencia").disabled,
          String(g("addline-ord").value), g("addline-ord").disabled,
          String(g("addline-extra").value), g("addline-extra").disabled]; }
function enviar() { document.getElementById("addline-submit").fire("click"); }
"""


def _ejecutar_addline(pasos: str):
    programa = (_ADDLINE % (_funcion("wireIncidencia"),
                            _funcion("wireAddLine"))) + pasos
    return _node(programa)


CUERPO_HOY = {"obra_ide", "obra_codigo", "obra_nombre", "empleado_ide",
              "empleado_codigo", "empleado_nombre", "empleado_dni",
              "empleado_reside", "categoria", "dias", "horas_ordinaria",
              "horas_extra", "partida_ide", "partida_cod", "partida_res",
              "partida_capitulo"}


def test_f086_r13_dialogo_al_abrir_y_al_elegir() -> None:
    out = _ejecutar_addline("""
abrir(BOTON); var alAbrir = foto();
var inc = document.getElementById("addline-incidencia");
inc.value = "V"; inc.fire("change"); var conV = foto();
abrir(BOTON); var otraVez = foto();
var ord = document.getElementById("addline-ord");
ord.value = "4"; ord.fire("input"); var conHoras = foto();
console.log(JSON.stringify({ alAbrir: alAbrir, conV: conV, otraVez: otraVez,
  conHoras: conHoras, escuchas: (inc._l.change || []).length }));
""")
    assert out["alAbrir"] == ["", True, "8", False, "0", False]
    assert out["conV"] == ["V", False, "0", True, "0", True]
    assert out["otraVez"] == ["", True, "8", False, "0", False]
    assert out["conHoras"] == ["", True, "4", False, "0", False]
    assert out["escuchas"] == 1          # se cablea una vez, al montarse


def test_f086_r14_cuerpo_con_incidencia() -> None:
    out = _ejecutar_addline("""
abrir(BOTON);
var inc = document.getElementById("addline-incidencia");
inc.value = "AT"; inc.fire("change"); enviar();
console.log(JSON.stringify(pedidos));
""")
    (pedido,) = out
    assert pedido["url"] == "/api/partes/nuevo"
    cuerpo = pedido["cuerpo"]
    assert set(cuerpo) == CUERPO_HOY | {"incidencia_codigo"}
    assert cuerpo["incidencia_codigo"] == "AT"
    assert (cuerpo["horas_ordinaria"], cuerpo["horas_extra"]) == (0, 0)
    assert cuerpo["dias"] == ["2026-03-03"]


def test_f086_r14_cuerpo_sin_incidencia_el_de_hoy() -> None:
    out = _ejecutar_addline("""
abrir(BOTON); enviar();
console.log(JSON.stringify(pedidos));
""")
    (pedido,) = out
    cuerpo = pedido["cuerpo"]
    assert set(cuerpo) == CUERPO_HOY
    assert (cuerpo["horas_ordinaria"], cuerpo["horas_extra"]) == ("8", "0")


# ===================== Parte C · R17 (la casilla «0») ===================== #

def _atributos_td(td: str) -> dict:
    clase = re.search(r'class="([^"]*)"', td).group(1).split()
    attrs = dict(re.findall(r'(data-[\w-]+)="([^"]*)"', td))
    regs = re.search(r"data-regs='([^']*)'", td)
    if regs:
        attrs["data-regs"] = regs.group(1)
    return {"clases": clase, "attrs": attrs}


@pytest.fixture
def casilla_cero(monkeypatch) -> dict:
    """Los atributos de la casilla «0» tal como la pinta la vista de obra."""
    from tests.test_f086_casilla_cero import OBRA, celda, sembrar_cero
    from config.settings import Settings
    from fastapi.testclient import TestClient
    from infrastructure.database.parte_repository import ParteReviewRepository
    from interface_adapters.web.app import build_app
    from tests.dobles import FabricaSesionSqlite
    for clave in ("PG_PASSWORD", "PG_ADMIN_PASSWORD"):
        monkeypatch.setenv(clave, "irrelevante-en-tests")
    monkeypatch.setenv("DEFAULT_REVIEWER", "ana")
    for clave in ("INCIDENCIAS_PATH", "COLA_PERSISTENCIA",
                  "SIGRID_API_BASE_URL", "SIGRID_API_FUNCTION_KEY"):
        monkeypatch.delenv(clave, raising=False)
    fabrica = FabricaSesionSqlite()
    sembrar_cero(fabrica)
    cliente = TestClient(build_app(Settings(_env_file=None),
                                   repository=ParteReviewRepository(fabrica)))
    return _atributos_td(celda(cliente.get(OBRA).text, 0.0))


_TD = """
var TD = %s;
function Td() { var self = this; this._l = {}; this.clases = TD.clases.slice();
  this.dataset = {
    regs: TD.attrs["data-regs"], fecha: TD.attrs["data-fecha"],
    trabajador: TD.attrs["data-trabajador"] };
  this.classList = {
    add: function (c) { if (self.clases.indexOf(c) < 0) self.clases.push(c); },
    remove: function (c) { var i = self.clases.indexOf(c);
      if (i >= 0) self.clases.splice(i, 1); },
    contains: function (c) { return self.clases.indexOf(c) >= 0; } }; }
Td.prototype.getAttribute = function (a) {
  return TD.attrs[a] === undefined ? null : TD.attrs[a]; };
Td.prototype.addEventListener = function (t, f) { this._l[t] = f; };
Td.prototype.closest = function (sel) {
  if (sel === "tr") return { dataset: { wk: "rec-501" } };
  if (sel === "table") return { dataset: { obraKey: "obr-10" } };
  return null; };
var td = new Td();
/* El selector de la matriz (app.js ≈1450): `td.mx-pick[data-fecha]`. */
function seleccionables() {
  return (td.classList.contains("mx-pick") && TD.attrs["data-fecha"])
    ? [td] : []; }
"""


def test_f086_r17_clic_filtra_el_dia_sin_pdf(casilla_cero) -> None:
    programa = (_TD % json.dumps(casilla_cero)) + """
var document = { querySelector: function () { return null; } };
function avisarCambioLineas() {}
function _norm(s) { return String(s || "").toLowerCase(); }
var tabla = { querySelector: function () { return { rows: [] }; } };
%s
var h = _setupDaySelection(seleccionables(), tabla,
  function (c) { return _norm(c.getAttribute("data-trabajador")) + "|"
                        + (c.getAttribute("data-fecha") || ""); },
  function () { return ""; }, true);
var parados = 0;
if (td._l.click) td._l.click({ target: { closest: function () { return null; } },
  stopPropagation: function () { parados += 1; } });
console.log(JSON.stringify({ claves: h ? h.claves() : null,
  parados: parados, marcada: td.classList.contains("day-selected") }));
""" % _funcion("_setupDaySelection")
    out = _node(programa)
    # El clic lo coge el filtro por día y no sube al visor del PDF.
    assert out == {"claves": ["pepe perez|2026-03-03"], "parados": 1,
                   "marcada": True}


def test_f086_r17_doble_clic_abre_el_editor_con_su_fecha(casilla_cero) -> None:
    programa = (_TD % json.dumps(casilla_cero)) + _EL + """
var pedidos = [];
var document = { createElement: function (t) { var e = new El(t);
    e.children = []; e.style = {};
    e.appendChild = function (c) { this.children.push(c); return c; };
    e.querySelector = function () { return null; }; return e; } };
var window = { location: { reload: function () {} } };
var MotivoHttp = { lanzarSiFalla: function (r) { return r; } };
function camposCelda(regs) {
  return regs.map(function (r) { return { etiqueta: "Ordinarias",
    valor: r.h, congelada: false }; }); }
function textoOtras() { return ""; } function cuerpoCelda() { return null; }
function mostrarAfectadas() {}
function fetch(url) { pedidos.push(url);
  return Promise.resolve({ afectadas: [] }); }
%s
var pop = abrirPopupCelda(td, function () {});
console.log(JSON.stringify({ abierto: !!pop,
  titulo: pop ? pop.children[0].textContent : null, pedidos: pedidos }));
""" % _funcion("abrirPopupCelda")
    out = _node(programa)
    assert out["abierto"] is True
    assert out["titulo"] == "Pepe Perez · 2026-03-03"
    assert out["pedidos"] == [
        "/api/matriz/celda/otras?obra_key=obr-10&worker_key=rec-501"
        "&fecha=2026-03-03"]


# =================== Parte D · R19, R20 y R22 (aprobar) =================== #

def test_f086_r19_conjunto_cuenta_las_borradas_seleccionadas() -> None:
    programa = """
function tr(id, estado, visible) { return { visible: visible,
  dataset: { registroId: String(id), sigridEstado: estado || "" } }; }
var FILAS = [tr(5, "borrado_sigrid", true), tr(6, "", true),
             tr(7, "borrado_sigrid", false), tr(8, "omitido", true),
             tr(9, "borrado_sigrid", true)];
var MARCADAS = [];
function filasTabla() { return FILAS; }
var PartidaSel = { ids: function () { return MARCADAS; },
  visible: function (t) { return t.visible; } };
%s
var r = {};
MARCADAS = ["5", "6", "7", "8"]; r.seleccion = conjuntoAprobacion();
MARCADAS = ["6", "8"]; r.sinBorradas = conjuntoAprobacion();
MARCADAS = []; r.visibles = conjuntoAprobacion();
FILAS.forEach(function (t) { t.visible = true; });
r.todo = conjuntoAprobacion();
console.log(JSON.stringify(r));
""" % _funcion("conjuntoAprobacion")
    out = _node(programa)
    assert out["seleccion"]["modo"] == "seleccion"
    assert out["seleccion"]["ids"] == [5, 6, 8]
    assert out["seleccion"]["borradas"] == 1        # la 7 está oculta
    assert out["sinBorradas"]["borradas"] == 0
    assert (out["visibles"]["modo"], out["visibles"]["borradas"]) == (
        "visibles", 0)
    assert (out["todo"]["modo"], out["todo"]["borradas"]) == ("todo", 0)


def _bloque_clic() -> str:
    js = APP_JS.read_text(encoding="utf-8")
    m = re.search(r"\n  ready\(function \(\) \{\n    document\.addEventListener"
                  r"\(\"click\", function \(ev\) \{\n      if \(clicSync\(ev\)\)"
                  r" return;.*?\n  \}\);\n", js, re.DOTALL)
    assert m, "app.js no tiene el bloque del clic de aprobar"
    return m.group(0)


def _clic(objetivos: dict, conjunto: dict | None = None):
    programa = """
var OBJ = %s, CONJ = %s, llamadas = [], escuchas = {};
var document = { addEventListener: function (t, f) { escuchas[t] = f; } };
function ready(f) { f(); }
function clicSync() { return false; }
function aprobar(p, c) { llamadas.push([p, c]); }
function conjuntoAprobacion() { return CONJ; }
function ambitoDe() { return { vista: "obra", obra_key: "obr-10" }; }
function actualizarBoton() {} function comprobarVista() {}
function vigilarEncoladas() {} function idsPorEstado() { return []; }
%s
escuchas.click({ preventDefault: function () {}, target: {
  closest: function (sel) { return OBJ[sel] || null; } } });
console.log(JSON.stringify(llamadas));
""" % (json.dumps(objetivos), json.dumps(conjunto), _bloque_clic())
    return _node(programa)


@pytest.mark.parametrize("borradas, incluir", [(1, True), (2, True),
                                               (0, False)])
def test_f086_r19_seleccion_con_borradas_las_incluye(borradas,
                                                    incluir) -> None:
    conj = {"modo": "seleccion", "ids": [5, 6], "borradas": borradas}
    ((peticion, contexto),) = _clic({"#aprobar-todo": {"dataset": {}}}, conj)
    esperado = {"registro_ids": [5, 6],
                "ambito": {"vista": "obra", "obra_key": "obr-10"}}
    if incluir:
        esperado["incluir_borradas"] = True
    assert peticion == esperado and contexto == conj


@pytest.mark.parametrize("modo", ["visibles", "todo"])
def test_f086_r19_visibles_y_todo_como_hoy(modo) -> None:
    conj = {"modo": modo, "ids": [5, 6], "borradas": 0}
    ((peticion, _c),) = _clic({"#aprobar-todo": {"dataset": {}}}, conj)
    assert "incluir_borradas" not in peticion


@pytest.mark.parametrize("dataset, esperado", [
    ({"registroId": "5"}, {"registro_ids": [5]}),
    ({"registroId": "5", "incluirBorradas": "1"},
     {"registro_ids": [5], "incluir_borradas": True}),
])
def test_f086_r22_botones_por_linea_como_hoy(dataset, esperado) -> None:
    """Aprobar, ↻ y Revisar mandan solo su línea; Reaprobar, además,
    `incluir_borradas` (F-024). Ninguno lleva `ambito` ni contexto."""
    llamadas = _clic({".aprobar-linea": {"dataset": dataset}},
                     {"modo": "seleccion", "ids": [5, 6, 7], "borradas": 1})
    assert llamadas == [[esperado, None]]


TEXTO_R20 = ("línea(s) borradas en Sigrid van incluidas porque las "
             "seleccionaste: se volverán a escribir en Sigrid")


def _aprobar(peticion: dict, contexto: dict | None, pf: dict):
    programa = _EL + """
var PF = %s, PET = %s, CTX = %s, modales = [], posts = [];
function modal(titulo, html, acciones) {
  var caja = { titulo: titulo, html: html, ids: {},
    querySelector: function (sel) { var id = sel.replace("#", "");
      if (html.indexOf("id='" + id + "'") < 0
          && html.indexOf('id="' + id + '"') < 0) return null;
      return this.ids[id] || (this.ids[id] = new El(id)); } };
  modales.push(caja); return caja; }
function post(url, p) { posts.push([url, JSON.parse(JSON.stringify(p))]);
  return Promise.resolve(PF); }
function vacio() { return ""; }
var cabeceraHtml = vacio, repartosHtml = vacio, franquiciasHtml = vacio,
    incompatiblesHtml = vacio, avisosIncidenciaHtml = vacio,
    avisosRachaHtml = vacio, grupoHtml = vacio, excluidasDetalleHtml = vacio,
    noSePuedeHtml = vacio;
function filasListado() { return 0; } function esc(x) { return String(x); }
function vigilarDecisionesFranquicia() {} function cerrar() {}
%s
aprobar(PET, CTX);
setTimeout(function () {
  var ultimo = modales[modales.length - 1];
  var casilla = ultimo.querySelector("#ap-excluir-borradas");
  if (casilla) { casilla.checked = true; casilla.fire("change"); }
  setTimeout(function () {
    console.log(JSON.stringify({ posts: posts,
      modales: modales.map(function (m) { return [m.titulo, m.html]; }),
      casilla: !!casilla }));
  }, 30);
}, 30);
""" % (json.dumps(pf), json.dumps(peticion), json.dumps(contexto),
       _funcion("aprobar"))
    return _node(programa)


PF_OK = {"ok": True, "excluidas": {"registrado": 0, "borrado_sigrid": 0},
         "grupos": [], "conflictos": []}
PETICION = {"registro_ids": [5, 6], "ambito": {"vista": "obra"},
            "incluir_borradas": True}


def test_f086_r20_aviso_de_borradas_incluidas_y_no_incluirlas() -> None:
    out = _aprobar(PETICION, {"modo": "seleccion", "borradas": 1}, PF_OK)
    titulo, html = out["modales"][1]
    assert titulo == "Confirmar registro en Sigrid"     # no cambia
    assert "ap-borradas-incluidas" in html
    assert f"1 {TEXTO_R20}" in html
    assert "No incluirlas" in html
    assert out["casilla"] is True
    # «No incluirlas» repite el preflight sin ellas, con lo demás igual.
    assert [p for _u, p in out["posts"]] == [
        PETICION, dict(PETICION, incluir_borradas=False)]
    assert all(u == "/api/aprobar/preflight" for u, _p in out["posts"])


@pytest.mark.parametrize("peticion, contexto", [
    (dict(PETICION, incluir_borradas=False), {"borradas": 1}),
    ({"registro_ids": [5], "incluir_borradas": True}, None),   # Reaprobar
    (PETICION, {"modo": "visibles", "borradas": 0}),
])
def test_f086_r20_sin_borradas_seleccionadas_sin_aviso(peticion,
                                                      contexto) -> None:
    out = _aprobar(peticion, contexto, PF_OK)
    _t, html = out["modales"][1]
    assert TEXTO_R20 not in html and "ap-borradas-incluidas" not in html
    assert out["casilla"] is False and len(out["posts"]) == 1

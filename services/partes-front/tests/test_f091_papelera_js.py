# tests/test_f091_papelera_js.py
"""F-091 · lo que hace `app.js` en la papelera, EJECUTADO en node.

- R10: cambiar un desplegable o una fecha recarga con los filtros (submit).
- R14: el aviso con y sin filtros.
- R15: sin confirmar no hay `fetch`.
- R16: UNA petición con el cuerpo exacto de las filas pintadas.
- R17: aviso del resultado y `reload`.
- R18: error ⇒ motivo, botón habilitado y sin `reload`.

Sin red ni navegador: `document`, `fetch`, `confirm` y `alert` dobles
(patrón de `test_f086_app_js.py`).
"""
from __future__ import annotations

import json

from tests.test_f085_conversion import _node
from tests.test_f086_app_js import _funcion

_FUNCIONES = ("itemsPapelera", "avisoVaciarPapelera",
              "resultadoVaciarPapelera", "wirePapelera")


def _codigo() -> str:
    return "".join(_funcion(n) for n in _FUNCIONES)


_DOBLES = """
var PARTES = %(partes)s, LINEAS = %(lineas)s;
function fila(attrs) {
  return { getAttribute: function (a) {
    return Object.prototype.hasOwnProperty.call(attrs, a) ? attrs[a] : null; } };
}
var raiz = { querySelectorAll: function (sel) {
  if (sel === "tr[data-document-id]") return PARTES.map(fila);
  if (sel === "tr[data-registro-id]") return LINEAS.map(fila);
  return []; } };
"""


def _items(partes, lineas):
    programa = (_DOBLES % {"partes": json.dumps(partes),
                           "lineas": json.dumps(lineas)}
                + _funcion("itemsPapelera")
                + "console.log(JSON.stringify(itemsPapelera(raiz)));")
    return _node(programa)


def _aviso(items, texto):
    programa = (_funcion("avisoVaciarPapelera")
                + "console.log(JSON.stringify(avisoVaciarPapelera(%s, %s)));"
                % (json.dumps(items), json.dumps(texto)))
    return _node(programa)


def _resultado(d):
    programa = (_funcion("resultadoVaciarPapelera")
                + "console.log(JSON.stringify(resultadoVaciarPapelera(%s)));"
                % json.dumps(d))
    return _node(programa)


_PARTES = [{"data-document-id": "p-a", "data-borrado": "2026-12-20T10:00",
            "data-num-lineas": "2"},
           {"data-document-id": "p-b", "data-borrado": "2026-12-21T10:00",
            "data-num-lineas": "3"}]
_LINEAS = [{"data-registro-id": "7", "data-borrado": "2026-12-22T10:00"}]


# ============================ itemsPapelera ============================ #

def test_f091_r16_items_de_las_filas_pintadas() -> None:
    assert _items(_PARTES, _LINEAS) == {
        "partes": [{"id": "p-a", "borrado": "2026-12-20T10:00"},
                   {"id": "p-b", "borrado": "2026-12-21T10:00"}],
        "lineas": [{"id": 7, "borrado": "2026-12-22T10:00"}],
        "lineasDePartes": 5}


def test_f091_r16_items_sin_filas() -> None:
    assert _items([], []) == {"partes": [], "lineas": [],
                              "lineasDePartes": 0}


def test_f091_r16_num_lineas_no_numerico_cuenta_cero() -> None:
    out = _items([{"data-document-id": "p", "data-borrado": "b"}], [])
    assert out["lineasDePartes"] == 0


# ========================= avisoVaciarPapelera ========================= #

def _it(partes=2, lineas=1, de_partes=5):
    return {"partes": [{"id": str(i), "borrado": "b"} for i in range(partes)],
            "lineas": [{"id": i + 1, "borrado": "b"} for i in range(lineas)],
            "lineasDePartes": de_partes}


def test_f091_r14_aviso_con_filtros() -> None:
    texto = _aviso(_it(), "Obra 0100 · Fecha del 01/12/2026 al 15/12/2026")
    assert "2 parte(s) (con 5 línea(s) en total)" in texto
    assert "1 línea(s) suelta(s)" in texto
    assert ("Filtros: Obra 0100 · Fecha del 01/12/2026 al 15/12/2026"
            in texto)
    assert "Sin filtros" not in texto
    assert "Lo que siga en Sigrid o en dedicación se queda" in texto
    assert ("Lo que entre en la papelera después de cargar esta página no "
            "se borra") in texto
    assert "No se puede deshacer" in texto
    assert texto.startswith("¿Vaciar lo filtrado?")


def test_f091_r14_aviso_sin_filtros() -> None:
    texto = _aviso(_it(partes=0, lineas=3, de_partes=0), "")
    assert texto.startswith("¿Vaciar la papelera?")
    assert "Sin filtros: todo lo que ves en la papelera" in texto
    assert "Filtros:" not in texto
    assert "0 parte(s) (con 0 línea(s) en total)" in texto
    assert "3 línea(s) suelta(s)" in texto
    assert "No se puede deshacer" in texto


# ======================= resultadoVaciarPapelera ======================= #

def test_f091_r17_resultado_borrado_omitido_y_desfasado() -> None:
    texto = _resultado({"ok": True, "documentos": 2, "registros": 3,
                        "omitidos": 1, "desfasados": 4,
                        "partes_borrados": 1})
    assert "Borrados: 2 parte(s) y 3 línea(s) suelta(s)" in texto
    assert "1 parte(s) retirado(s) sin filas" in texto
    assert ("1 elemento(s) siguen en la papelera: están en Sigrid o en "
            "dedicación") in texto
    assert ("4 elementos ya no estaban en la papelera o cambiaron desde que "
            "cargaste la página: no se han tocado") in texto


def test_f091_r17_resultado_sin_omitidos_ni_desfasados() -> None:
    texto = _resultado({"ok": True, "documentos": 1, "registros": 0,
                        "omitidos": 0, "desfasados": 0})
    assert texto == "Borrados: 1 parte(s) y 0 línea(s) suelta(s)."


def test_f091_r17_resultado_sin_campos_cuenta_cero() -> None:
    assert _resultado({"ok": True}) == (
        "Borrados: 0 parte(s) y 0 línea(s) suelta(s).")


# ============================= wirePapelera ============================ #

def _wire(*, confirma=True, respuesta=None, status=200, falla=False,
          sin_json=False, disabled=False, cambiar=None, pulsar=True,
          filtros='{"obra":"obr-10"}', texto="Obra 0100"):
    programa = (_DOBLES % {"partes": json.dumps(_PARTES),
                           "lineas": json.dumps(_LINEAS)} + """
var CONFIRMA = %(confirma)s, RESPUESTA = %(respuesta)s, STATUS = %(status)s,
    FALLA = %(falla)s, SIN_JSON = %(sin_json)s, CAMBIAR = %(cambiar)s,
    PULSAR = %(pulsar)s;
var pedidos = [], avisos = [], confirmaciones = [], recargas = 0,
    envios = 0, deshabilitado_al_pedir = null;
function confirm(m) { confirmaciones.push(m); return CONFIRMA; }
function alert(m) { avisos.push(m); }
var window = { location: { reload: function () { recargas += 1; } } };
function control(nombre) {
  return { name: nombre, escuchas: {},
    addEventListener: function (t, f) { this.escuchas[t] = f; } };
}
var controles = [control("obra"), control("desde"), control("hasta"),
                 control("trabajador"), control("tipo"),
                 control("borrado_por")];
var form = { submit: function () { envios += 1; },
  querySelectorAll: function (sel) {
    return sel.indexOf("select") >= 0 ? controles : []; } };
var boton = { disabled: %(disabled)s, escuchas: {},
  attrs: { "data-filtros": %(filtros)s, "data-filtros-texto": %(texto)s },
  getAttribute: function (a) {
    return Object.prototype.hasOwnProperty.call(this.attrs, a)
      ? this.attrs[a] : null; },
  addEventListener: function (t, f) { this.escuchas[t] = f; } };
var document = {
  getElementById: function (id) {
    return id === "papelera-vaciar" ? boton : null; },
  querySelector: function (sel) {
    if (sel === "[data-papelera-filtros]") return form;
    if (sel === "[data-papelera]") return raiz;
    return null; } };
function fetch(url, opts) {
  deshabilitado_al_pedir = boton.disabled;
  pedidos.push({ url: url, metodo: opts.method, cabeceras: opts.headers,
                 cuerpo: JSON.parse(opts.body) });
  if (FALLA) return Promise.reject(new Error("red"));
  return Promise.resolve({ ok: STATUS < 400, status: STATUS,
    json: function () {
      return SIN_JSON ? Promise.reject(new Error("no json"))
                      : Promise.resolve(RESPUESTA); } });
}
%(codigo)s
wirePapelera();
if (CAMBIAR !== null) {
  controles.forEach(function (c) {
    if (c.name === CAMBIAR && c.escuchas.change) c.escuchas.change(); });
}
if (PULSAR && boton.escuchas.click) boton.escuchas.click();
setTimeout(function () {
  console.log(JSON.stringify({ pedidos: pedidos, avisos: avisos,
    confirmaciones: confirmaciones, recargas: recargas, envios: envios,
    deshabilitado: boton.disabled, deshabilitado_al_pedir:
      deshabilitado_al_pedir, escucha_click: !!boton.escuchas.click }));
}, 50);
""" % {"confirma": json.dumps(confirma), "respuesta": json.dumps(respuesta),
       "status": status, "falla": json.dumps(falla),
       "sin_json": json.dumps(sin_json), "cambiar": json.dumps(cambiar),
       "pulsar": json.dumps(pulsar), "disabled": json.dumps(disabled),
       "filtros": json.dumps(filtros), "texto": json.dumps(texto),
       "codigo": _codigo()})
    return _node(programa)


_OK = {"ok": True, "documentos": 2, "registros": 1, "omitidos": 0,
       "desfasados": 1}


def test_f091_r10_cambiar_un_filtro_envia_el_formulario() -> None:
    for nombre in ("obra", "desde", "hasta", "trabajador", "tipo",
                   "borrado_por"):
        out = _wire(cambiar=nombre, pulsar=False)
        assert out["envios"] == 1, nombre
        assert out["pedidos"] == []


def test_f091_r10_sin_cambio_no_envia() -> None:
    out = _wire(pulsar=False)
    assert out["envios"] == 0


def test_f091_r15_sin_confirmar_no_manda_nada() -> None:
    out = _wire(confirma=False, respuesta=_OK)
    assert len(out["confirmaciones"]) == 1
    assert "Filtros: Obra 0100" in out["confirmaciones"][0]
    assert out["pedidos"] == []
    assert out["recargas"] == 0 and out["deshabilitado"] is False


def test_f091_r16_una_peticion_con_el_cuerpo_exacto() -> None:
    out = _wire(respuesta=_OK)
    assert out["pedidos"] == [{
        "url": "/api/papelera/vaciar", "metodo": "POST",
        "cabeceras": {"Content-Type": "application/json",
                      "Accept": "application/json"},
        "cuerpo": {"partes": [{"id": "p-a", "borrado": "2026-12-20T10:00"},
                              {"id": "p-b", "borrado": "2026-12-21T10:00"}],
                   "lineas": [{"id": 7, "borrado": "2026-12-22T10:00"}],
                   "filtros": {"obra": "obr-10"}}}]
    assert out["deshabilitado_al_pedir"] is True
    assert "2 parte(s) (con 5 línea(s) en total)" in out["confirmaciones"][0]


def test_f091_r16_sin_filtros_manda_filtros_vacios() -> None:
    out = _wire(respuesta=_OK, filtros="{}", texto="")
    assert out["pedidos"][0]["cuerpo"]["filtros"] == {}
    assert ("Sin filtros: todo lo que ves en la papelera"
            in out["confirmaciones"][0])


def test_f091_r16_filtros_ilegibles_mandan_vacios() -> None:
    out = _wire(respuesta=_OK, filtros="{no es json", texto="")
    assert out["pedidos"][0]["cuerpo"]["filtros"] == {}


def test_f091_r17_ok_avisa_y_recarga() -> None:
    out = _wire(respuesta=_OK)
    assert out["recargas"] == 1
    assert len(out["avisos"]) == 1
    assert "Borrados: 2 parte(s) y 1 línea(s) suelta(s)" in out["avisos"][0]
    assert "1 elementos ya no estaban en la papelera" in out["avisos"][0]


def test_f091_r18_422_ensena_el_motivo_y_rehabilita() -> None:
    out = _wire(respuesta={"ok": False, "error": "No hay nada que vaciar"},
                status=422)
    assert out["avisos"] == ["No hay nada que vaciar"]
    assert out["recargas"] == 0 and out["deshabilitado"] is False


def test_f091_r18_error_sin_motivo_texto_generico() -> None:
    generico = "No se pudo vaciar: recarga y vuelve a intentarlo"
    for kw in ({"status": 500, "sin_json": True},
               {"falla": True},
               {"status": 422, "respuesta": {"detail": [{"msg": "x"}]}},
               {"status": 200, "respuesta": {"ok": False}}):
        out = _wire(**kw)
        assert out["avisos"] == [generico], kw
        assert out["recargas"] == 0 and out["deshabilitado"] is False, kw


def test_f091_r12_boton_deshabilitado_no_escucha() -> None:
    out = _wire(disabled=True, respuesta=_OK)
    assert out["escucha_click"] is False
    assert out["pedidos"] == [] and out["confirmaciones"] == []


def test_f091_r16_sin_boton_no_revienta() -> None:
    programa = ("var document = { getElementById: function () { return null;"
                " }, querySelector: function () { return null; } };"
                + _codigo() + "wirePapelera(); console.log('1');")
    assert _node(programa) == 1

# tests/test_f088_modal_js.py
"""F-088 · El modal de los conflictos: pisar, anadir o no registrar
(R21-R28).

Las funciones de `app.js` se EJECUTAN con `node` (patron de
`test_f053_textos_pisado.py` y `test_f022_vistas_seleccion.py`; sin node,
se saltan). El modal de aprobar vive dentro de `aprobar` y no se puede
ejecutar suelto: de el se comprueba la fuente. Datos SINTETICOS.
"""
from __future__ import annotations

import json
import re
import subprocess

import pytest
from tests.test_f022_vistas_seleccion import (
    FUNCIONES_MODAL,
    GRUPO,
    NODE,
    VARS_MODAL,
    _ejecutar_js,
    _funcion,
    _js,
    _var,
)

sin_node = pytest.mark.skipif(NODE is None, reason="node no instalado")

CONFLICTO = {
    "clave": "501|20261015|1", "recurso_ide": 501, "nombre": "Persona Uno",
    "fecha_int": 20261015, "parte_cod": "PT26/00314", "hora_codigo": "HL01",
    "lineas": [{"ide": 9001, "hora_codigo": "HL01", "can": 6, "tot": 90},
               {"ide": 9002, "hora_codigo": "HL01", "can": 1.5, "tot": 20}],
    "contexto": [], "nuevas": [{"registro_id": 501, "can": 8, "tot": 120}],
}
# Ciclo 1: sin `nueva_can`/`nueva_tot`, como `asdict(Conflicto)` de sv5
# (son @property y no viajan; ver tests/test_f088_conflicto_real_js.py).
OTRO = dict(CONFLICTO, clave="501|20261016|1", fecha_int=20261016,
            lineas=[{"ide": 9010, "hora_codigo": "HL01", "can": 8, "tot": 1}])

#: Una `caja` minima para node: sus radios marcados salen del HTML
#: pintado (atributos `value`, `data-op` y `checked`).
CAJA = r"""
function cajaDe(html) {
  var inputs = [];
  var re = /<input([^>]*)>/g, m;
  while ((m = re.exec(html))) {
    var a = m[1];
    if (!/class='ap-conf-op'/.test(a) || !/ checked/.test(a)) continue;
    var v = /value="([^"]*)"/.exec(a)[1].replace(/&amp;/g, "&");
    var op = /data-op='([^']*)'/.exec(a)[1];
    inputs.push({ value: v, getAttribute: (function (o) {
      return function (k) { return k === "data-op" ? o : null; }; })(op) });
  }
  return { querySelectorAll: function (sel) {
    if (sel !== "input.ap-conf-op:checked") throw new Error(sel);
    return inputs; } };
}
"""


def _conf_html(conflictos, grupo="obr-10", elegidas=None) -> str:
    args = json.dumps(conflictos) + ", " + json.dumps(grupo)
    if elegidas is not None:
        args += ", " + json.dumps(elegidas)
    return _ejecutar_js(FUNCIONES_MODAL, "conflictosHtml(" + args + ")",
                        variables=VARS_MODAL)


def _radios(html: str) -> list[tuple[str, str, str, bool]]:
    """(name, value, data-op, checked) de cada radio pintado."""
    out = []
    for a in re.findall(r"<input([^>]*)>", html):
        if "ap-conf-op" not in a:
            continue
        out.append((re.search(r"name=\"([^\"]*)\"", a).group(1),
                    re.search(r"value=\"([^\"]*)\"", a).group(1),
                    re.search(r"data-op='([^']*)'", a).group(1),
                    " checked" in a))
    return out


def _node(programa: str) -> object:
    salida = subprocess.run([NODE, "-e", programa], capture_output=True,
                            text=True, encoding="utf-8", timeout=30,
                            check=True)
    return json.loads(salida.stdout)


# ============================== R21 ============================== #

@sin_node
def test_f088_r21_tres_opciones_por_conflicto_pisar_por_defecto() -> None:
    html = _conf_html([CONFLICTO, OTRO])
    k1, k2 = "obr-10::501|20261015|1", "obr-10::501|20261016|1"
    assert _radios(html) == [
        (f"ap-conf-{k1}", k1, "pisar", True),
        (f"ap-conf-{k1}", k1, "anadir", False),
        (f"ap-conf-{k1}", k1, "dejar", False),
        (f"ap-conf-{k2}", k2, "pisar", True),
        (f"ap-conf-{k2}", k2, "anadir", False),
        (f"ap-conf-{k2}", k2, "dejar", False)]
    assert all("type='radio'" in a for a in re.findall(r"<input([^>]*)>",
                                                       html))
    for texto in (" Pisar</label>", " Añadir (quedan las dos)</label>",
                  " No registrar</label>"):
        assert html.count(texto) == 2
    assert html.count("<div class='ap-conf-op'>") == 2


@sin_node
def test_f088_r21_sin_grupo_la_clave_va_sin_prefijo_y_se_escapa() -> None:
    c = dict(CONFLICTO, clave='5"01')
    (n, v, _op, _c), *_ = _radios(_conf_html([c], ""))
    assert v == "5&quot;01" and n == "ap-conf-5&quot;01"


# ============================== R22 ============================== #

@sin_node
def test_f088_r22_el_texto_explica_las_tres_y_la_suma() -> None:
    html = _conf_html([CONFLICTO])
    assert ("<strong>Pisar</strong>: la linea actual <strong>se pone a 0 en "
            "Sigrid</strong> (no se borra) y se escribe la nueva.") in html
    assert ("<strong>Añadir</strong>: la de Sigrid no se toca y se escribe "
            "la nueva al lado; Sigrid sumará las dos.") in html
    assert ("<strong>No registrar</strong>: la nueva no se escribe.") in html
    # 6 + 1,5 que ya hay + 8 de la nueva.
    assert ("Si añades: quedarán <strong>15,5 h</strong> de HL01 ese día en "
            "Sigrid") in html
    assert "→ 0 h" in html


@sin_node
def test_f088_r22_la_suma_sin_lineas_ni_nueva() -> None:
    c = dict(CONFLICTO, lineas=[{"ide": 1, "can": None}],
             nuevas=[{"registro_id": 1, "can": None, "tot": None}],
             hora_codigo=None)
    html = _conf_html([c])
    assert "quedarán <strong>0 h</strong> de ? ese día" in html
    assert "nueva: 0 h · 0 €" in html


@sin_node
def test_f088_r22_si_viene_nueva_can_manda_sobre_nuevas() -> None:
    c = dict(CONFLICTO, nueva_can=2, nueva_tot=30)
    html = _conf_html([c])
    assert "quedarán <strong>9,5 h</strong>" in html
    assert "nueva: 2 h · 30 €" in html


@sin_node
def test_f088_r22_suma_de_varias_nuevas_redondeada() -> None:
    c = dict(CONFLICTO, lineas=[{"ide": 1, "can": 0, "tot": 0}], nuevas=[
        {"can": 0.1, "tot": 0.1}, {"can": 0.2, "tot": 0.2}])
    html = _conf_html([c])
    assert "quedarán <strong>0,3 h</strong>" in html
    assert "nueva: 0.3 h · 0.3 €" in html


@sin_node
def test_f088_obs1_cabecera_y_contexto_del_conflicto_se_escapan() -> None:
    c = dict(CONFLICTO, nombre="<i>N</i>", parte_cod="<b>P</b>",
             hora_codigo="<u>H</u>", contexto=[
                 {"ide": "<s>7</s>", "hora_codigo": "<q>X</q>", "can": 1,
                  "tot": 2}])
    html = _conf_html([c])
    for crudo in ("<i>", "<b>", "<u>", "<s>", "<q>"):
        assert crudo not in html
    assert "<strong>&lt;i&gt;N&lt;/i&gt;</strong>" in html
    assert "parte &lt;b&gt;P&lt;/b&gt; · <strong>&lt;u&gt;H&lt;/u&gt;" in html
    assert "<li>linea &lt;s&gt;7&lt;/s&gt; · &lt;q&gt;X&lt;/q&gt; · 1 h" in html


# ============================== R23 ============================== #

def _decisiones(html: str) -> dict:
    fuente = "".join(_funcion(_js(), n) for n in ["decisionesConflictos"])
    return _node(fuente + CAJA + "\nprocess.stdout.write(JSON.stringify("
                 "decisionesConflictos(cajaDe(" + json.dumps(html)
                 + "))));\n")


@sin_node
def test_f088_r23_decisiones_por_defecto_todo_pisar() -> None:
    assert _decisiones(_conf_html([CONFLICTO, OTRO])) == {
        "pisar": ["obr-10::501|20261015|1", "obr-10::501|20261016|1"],
        "anadir": [], "dejar": []}


@sin_node
def test_f088_r23_decisiones_con_lo_elegido() -> None:
    html = _conf_html([CONFLICTO, OTRO], "obr-10", {
        "obr-10::501|20261015|1": "anadir",
        "obr-10::501|20261016|1": "dejar"})
    assert _decisiones(html) == {"pisar": [],
                                 "anadir": ["obr-10::501|20261015|1"],
                                 "dejar": ["obr-10::501|20261016|1"]}


def test_f088_r23_los_dos_modales_usan_decisiones_conflictos() -> None:
    js = _js()
    for nombre in ("aprobar", "mostrarResultadoGrupos"):
        cuerpo = _funcion(js, nombre)
        assert "decisionesConflictos(cj)" in cuerpo, nombre
        assert "ap-pisar" not in cuerpo, nombre
    assert "ap-pisar" not in js


# ============================== R24 ============================== #

PROGRAMA_CONFIRMAR = r"""
var llamadas = [], resultado = null;
function post(url, cuerpo) { llamadas.push([url, cuerpo]);
  return Promise.resolve({ grupos: [] }); }
function decisionesPara() { return []; }
function franquiciasPara() { return []; }
function mostrarResultadoGrupos(p, plan, r, ctx, franq, dec) {
  resultado = dec; }
function modal() { throw new Error("modal"); }
function cerrar() {}
var GRUPOS = [{ clave: "obr-10", ok: true, registro_ids: [1] },
              { clave: "obr-20", ok: true, registro_ids: [2] },
              { clave: "obr-30", ok: true, registro_ids: [3] },
              { clave: "obr-40", ok: false, registro_ids: [4] }];
var dec = { pisar: ["obr-10::k1"], anadir: ["obr-20::k2", "obr-10::k3"],
            dejar: ["obr-30::k4"] };
var plan = planEnvio(GRUPOS, dec.pisar.concat(dec.anadir));
confirmar({ ambito: { vista: "obra" } }, plan, dec, null, null);
setTimeout(function () { process.stdout.write(JSON.stringify({
  plan: [plan.sincronos.map(function (g) { return g.clave; }),
         plan.cola.map(function (g) { return g.clave; }),
         plan.fuera.map(function (g) { return g.clave; })],
  llamadas: llamadas, dec: resultado })); }, 0);
"""


@sin_node
def test_f088_r24_plan_y_confirmar_mandan_pisar_y_anadir() -> None:
    js = _js()
    fuente = _var(js, "SEPARADOR_CLAVE") + "".join(
        _funcion(js, n) for n in ("planEnvio", "idsDe", "clavesDe",
                                  "confirmar"))
    out = _node(fuente + PROGRAMA_CONFIRMAR)
    assert out["plan"] == [["obr-10", "obr-20"], ["obr-30"], ["obr-40"]]
    (url1, c1), (url2, c2) = out["llamadas"]
    assert (url1, url2) == ("/api/aprobar/ejecutar", "/api/aprobar/encolar")
    assert c1["registro_ids"] == [1, 2]
    assert c1["pisar_claves"] == ["obr-10::k1"]
    assert c1["anadir_claves"] == ["obr-20::k2", "obr-10::k3"]
    assert c2 == {"ambito": {"vista": "obra"}, "registro_ids": [3]}
    assert out["dec"]["dejar"] == ["obr-30::k4"]


# ========================= R25, R26 (resultado) ========================= #

PROGRAMA_RESULTADO = r"""
var registro = { html: null, titulo: null, acciones: null, log: [] };
var window = { location: { reload: function () { registro.log.push("reload"); } } };
function modal(titulo, html, acciones) { registro.titulo = titulo;
  registro.html = html; registro.acciones = acciones;
  return { querySelector: function () { return null; } }; }
function cerrar() { registro.log.push("cerrar"); }
function resultadoRepartosHtml() { return ""; }
function sondearGrupos() { return { terminado: true, soltar: function () {} }; }
function aplicarFranquicias() {}
function confirmar(p, plan, dec) { registro.log.push(["confirmar", dec,
  plan.sincronos.map(function (g) { return g.clave; })]); }
var G = { clave: "obr-10", ok: true, obra: { codigo: "0100" },
  escritas: [], pendientes_confirmacion: CONFLICTOS };
mostrarResultadoGrupos({}, { fuera: [] }, { sincrono: { grupos: [G] },
  cola: null }, null, null, DEC);
var html = registro.html;
registro.acciones[0].onClick(cajaDe(ELEGIR(html)), {});
process.stdout.write(JSON.stringify({ html: html, log: registro.log,
  botones: registro.acciones.map(function (a) { return a.texto; }) }));
"""

FUNCIONES_RESULTADO = ["esc", "fechaLegible", "num", "claveConGrupo",
                       "conflictosHtml", "resultadoHtml", "seccionObra",
                       "resultadoGrupoHtml", "encoladoGrupoHtml",
                       "obraTexto", "planEnvio", "decisionesConflictos",
                       "mostrarResultadoGrupos"]


def _resultado(conflictos, dec, elegir="function (h) { return h; }"):
    js = _js()
    fuente = _var(js, "SEPARADOR_CLAVE") + "".join(
        _funcion(js, n) for n in FUNCIONES_RESULTADO)
    programa = (fuente + CAJA + "var CONFLICTOS = " + json.dumps(conflictos)
                + ";\nvar DEC = " + json.dumps(dec) + ";\nvar ELEGIR = "
                + elegir + ";\n" + PROGRAMA_RESULTADO)
    return _node(programa)


@sin_node
def test_f088_r26_lo_dejado_vuelve_como_no_registrar() -> None:
    out = _resultado([CONFLICTO, OTRO], {
        "pisar": [], "anadir": [], "dejar": ["obr-10::501|20261016|1"]})
    radios = {(v, op): ch for _n, v, op, ch in _radios(out["html"])}
    assert radios[("obr-10::501|20261015|1", "pisar")] is True
    assert radios[("obr-10::501|20261016|1", "dejar")] is True
    assert radios[("obr-10::501|20261016|1", "pisar")] is False


@sin_node
def test_f088_r25_resultado_aplicar_lo_elegido_manda_lo_marcado() -> None:
    out = _resultado([CONFLICTO, OTRO], None)
    assert out["botones"] == ["Aplicar lo elegido", "Dejarlo asi"]
    (paso,) = out["log"]
    assert paso == ["confirmar", {
        "pisar": ["obr-10::501|20261015|1", "obr-10::501|20261016|1"],
        "anadir": [], "dejar": []}, ["obr-10"]]


@sin_node
def test_f088_r25_resultado_anadir_va_a_confirmar_por_ejecutar() -> None:
    """Ciclo 1: «Añadir» en el modal de RESULTADO manda `dec.anadir` y la
    obra va por `ejecutar` (`plan.sincronos`), sin pisar nada."""
    todo_anadir = ("function (h) { return h.replace(/ checked/g, '')"
                   ".replace(/(data-op='anadir')/g, '$1 checked'); }")
    out = _resultado([CONFLICTO, OTRO], None, elegir=todo_anadir)
    assert out["log"] == [["confirmar", {
        "pisar": [],
        "anadir": ["obr-10::501|20261015|1", "obr-10::501|20261016|1"],
        "dejar": []}, ["obr-10"]]]


@sin_node
def test_f088_r25_resultado_sin_nada_que_pisar_ni_anadir_cierra() -> None:
    todo_dejar = ("function (h) { return h.replace(/ checked/g, '')"
                  ".replace(/(data-op='dejar')/g, '$1 checked'); }")
    out = _resultado([CONFLICTO], None, elegir=todo_dejar)
    assert out["log"] == ["cerrar", "reload"]


def test_f088_r25_modal_de_aprobar_registrar_con_lo_elegido() -> None:
    cuerpo = _funcion(_js(), "aprobar")
    assert '"Registrar con lo elegido"' in cuerpo
    assert '"Confirmar: hay lineas que ya estan en Sigrid"' in cuerpo
    assert "planEnvio(grupos, dec.pisar.concat(dec.anadir))" in cuerpo
    assert "confirmar(peticion, plan, dec, b, contexto" in cuerpo
    assert "pisando las marcadas" not in cuerpo
    assert "Pisar las marcadas" not in _js()


# ============================== R27 ============================== #

@sin_node
def test_f088_r27_resultado_cuenta_y_marca_las_anadidas() -> None:
    r = {"anadidas": ["501|20261015|1"], "escritas": [
        {"parte_cod": "PT26/00314", "hora_codigo": "HL01", "can": 8,
         "hmores_ide": 77, "junto_a": [9001]},
        {"parte_cod": "PT26/00314", "hora_codigo": "HL01", "can": 4,
         "hmores_ide": 78, "junto_a": [9001, "<b>2</b>"]},
        {"parte_cod": "PT26/00314", "hora_codigo": "HE01", "can": 2,
         "hmores_ide": 79}]}
    html = _ejecutar_js(["esc", "num", "resultadoHtml"],
                        "resultadoHtml(" + json.dumps(r) + ")")
    assert ("<p>2 linea(s) anadidas junto a las que ya habia en Sigrid.</p>"
            in html)
    assert "→ linea 77 (añadida junto a la linea 9001)</li>" in html
    assert ("→ linea 78 (añadida junto a las lineas 9001, &lt;b&gt;2&lt;/b&gt;)"
            "</li>") in html
    assert "→ linea 79</li>" in html


@sin_node
def test_f088_obs1_resultado_escapa_parte_y_codigo() -> None:
    r = {"escritas": [{"parte_cod": "<b>P</b>", "hora_codigo": "<u>H</u>",
                       "can": 8, "hmores_ide": "<s>1</s>"}]}
    html = _ejecutar_js(["esc", "num", "resultadoHtml"],
                        "resultadoHtml(" + json.dumps(r) + ")")
    assert ("<li>&lt;b&gt;P&lt;/b&gt; · &lt;u&gt;H&lt;/u&gt; · 8 h → linea "
            "&lt;s&gt;1&lt;/s&gt;</li>") in html


@sin_node
def test_f088_r27_sin_anadidas_no_dice_nada() -> None:
    for r in ({"escritas": []}, {"escritas": [], "anadidas": []},
              {"escritas": [{"hmores_ide": 1}], "anadidas": ["k"]}):
        html = _ejecutar_js(["esc", "num", "resultadoHtml"],
                            "resultadoHtml(" + json.dumps(r) + ")")
        assert "anadidas" not in html and "añadida" not in html


# ============================== R28 ============================== #

@sin_node
def test_f088_r28_el_control_sigue_fuera_del_pliegue() -> None:
    html = _ejecutar_js(FUNCIONES_MODAL, "grupoHtml(" + json.dumps(GRUPO)
                        + ", true)", variables=VARS_MODAL)
    dentro, fuera = html.split("</details>", 1)
    assert "ap-conf-op" not in dentro
    assert fuera.count("type='radio'") == 3
    assert 'value="obr-10::501|20260302|1"' in fuera

// static/app.js — portal de partes (sv4)
// Puebla los desplegables de codigo de hora (auxhor) desde Sigrid y
// persiste el cambio por registro via PATCH /api/registros/{id}/hora.

/* ==================================================================== *
 * F-004 · rechazos del servidor con MOTIVO.
 * El 409 de congelacion trae {ok:false, congelado:true, error:"..."}.
 * Sin leer ese cuerpo, todas las ediciones mostraban un "✗ Error"
 * generico que no le dice a nadie por que no puede guardar ni que hacer
 * para poder ("Marcar pendiente", esperar al resultado de Sigrid...).
 * Compartido entre los IIFE, igual que `PartidaSel`.
 * ==================================================================== */
var MotivoHttp = (function () {
  "use strict";
  function cuerpo(r) {
    return r.json().then(function (d) { return d || {}; },
                         function () { return {}; });
  }
  // Uso: fetch(...).then(MotivoHttp.lanzarSiFalla)
  // El error lleva `congelado` para poder distinguir «el sistema dice
  // que NO» (hay que enseñarlo sí o sí) de un fallo de red (basta el
  // aviso discreto de siempre).
  function lanzarSiFalla(r) {
    if (r.ok) return r.json();
    return cuerpo(r).then(function (d) {
      var e = new Error(d.error || ("HTTP " + r.status));
      e.congelado = !!d.congelado;
      e.status = r.status;
      throw e;
    });
  }
  // True si el elemento vive en una fila congelada (el flag lo pinta el
  // servidor con la misma regla que la guarda: aqui no se recalcula).
  function congelado(el) {
    return !!(el && el.closest && el.closest('[data-congelado="1"]'));
  }
  return { lanzarSiFalla: lanzarSiFalla, congelado: congelado };
})();

/* ==================================================================== *
 * Seleccion COMUN de filas de la tabla de lineas (Ctrl/Shift+clic y,
 * desde F-022, la casilla `.sel-linea`). La usan la edicion en bloque
 * (partida, hora, trabajador, borrar) y el boton de aprobar de la
 * cabecera, que vive en otro IIFE: por eso es global, como `MotivoHttp`.
 * La partida pertenece al presupuesto de UNA obra, asi que el bloque de
 * partida solo agrupa lineas que comparten obra (`idsSameObra`).
 * ==================================================================== */
var PartidaSel = (function () {
  "use strict";
  var sel = {};               // registro_id -> tr
  // F-022 (R4): una fila esta oculta si la filtra la matriz o el
  // calendario (.filtered-day) o un filtro por columna (display:none).
  function visible(tr) {
    return !!tr && !tr.hidden && !tr.classList.contains("filtered-day")
      && tr.style.display !== "none";
  }
  return {
    has: function (id) { return !!sel[id]; },
    ids: function () { return Object.keys(sel); },
    count: function () { return Object.keys(sel).length; },
    tr: function (id) { return sel[id]; },
    set: function (id, tr) { sel[id] = tr; },
    del: function (id) { delete sel[id]; },
    clear: function () { sel = {}; },
    visible: visible,
    ocultas: function () {
      return Object.keys(sel).filter(function (id) {
        return !visible(sel[id]);
      }).length;
    },
    idsSameObra: function (obra) {
      return Object.keys(sel).filter(function (id) {
        return (sel[id].getAttribute("data-obra-ide") || "") === String(obra);
      });
    }
  };
})();

/* F-022: filtros y seleccion avisan de que cambio el conjunto de lineas
   (el contador de la barra y el boton de aprobar se repintan). */
function avisarCambioLineas() {
  document.dispatchEvent(new CustomEvent("lineas:cambio"));
}

/* F-064: los filtros de cada pantalla se guardan por usuario en
   `localStorage` (`partes.filtros.v1:<clave>`, la clave la pinta el
   servidor en `<body data-filtros-usuario>`) y se reponen al volver
   durante 8 h sin actividad. La seleccion de lineas NO se guarda nunca
   (R21). Las funciones a dos espacios son puras (las ejecuta en node
   `tests/test_f064_filtros_js.py`). */
var FiltrosSesion = (function () {
  "use strict";

  var PREFIJO = "partes.filtros.v1:";
  var VERSION = 1;
  var SESION_MS = 8 * 3600 * 1000;    // la cookie de Easy Auth (DA2, M0)
  var FUTURO_MS = 60000;              // reloj algo adelantado: se tolera
  var MAX_PANTALLAS = 50;
  var LISTAS_SERVIDOR = {
    "/partes": ["search", "pendientes"],
    "/obras": ["search"],
    "/trabajadores": ["search"],
  };

  function _tiene(obj, k) {
    return !!obj && Object.prototype.hasOwnProperty.call(obj, k);
  }

  function _esObjeto(x) {
    return !!x && typeof x === "object" && !Array.isArray(x);
  }

  // R4, R5, R9: la clave de almacen de un usuario; "" = no se guarda.
  function claveAlmacen(usuario) {
    return usuario ? PREFIJO + usuario : "";
  }

  // La pantalla: la ruta sin barras finales (DA3).
  function rutaNormal(pathname) {
    return String(pathname || "").replace(/\/+$/, "") || "/";
  }

  // R6: el estado leido, o null si es invalido, de otra version, caducado
  // (8 h o mas sin actividad) o con `t` en el futuro.
  function estadoVigente(crudo, ahoraMs) {
    var est;
    try { est = JSON.parse(crudo); } catch (e) { return null; }
    if (!_esObjeto(est) || est.v !== VERSION) return null;
    if (typeof est.t !== "number" || !_esObjeto(est.pantallas)) return null;
    if (ahoraMs - est.t >= SESION_MS || est.t > ahoraMs + FUTURO_MS) return null;
    // Una entrada de pantalla mal formada (null, no objeto o sin `t`
    // numérico) se descarta: el código nunca la escribe y, si llega,
    // no puede tumbar el init de la página.
    var pantallas = {};
    Object.keys(est.pantallas).forEach(function (r) {
      var p = est.pantallas[r];
      if (_esObjeto(p) && typeof p.t === "number") pantallas[r] = p;
    });
    est.pantallas = pantallas;
    return est;
  }

  // R14: sin columnas, ni dias, ni casilla desmarcada, ni busqueda.
  function fotoVacia(foto) {
    if (!foto) return true;
    var cols = foto.cols || {};
    var conCols = Object.keys(cols).some(function (t) {
      return Object.keys(cols[t] || {}).length > 0;
    });
    var conDias = !!(foto.dias && foto.dias.claves && foto.dias.claves.length);
    return !conCols && !conDias && foto.sinExtra !== false && !foto.query;
  }

  // R17: el aviso solo se enciende si se repuso alguna columna o algun dia.
  function filtrosRepuestos(foto) {
    return !fotoVacia({ cols: (foto && foto.cols) || {},
                        dias: (foto && foto.dias) || null });
  }

  // R7, R10, R14: estado NUEVO con la foto de `ruta` (o sin ella si esta
  // vacia), `t` renovado y como mucho las 50 pantallas mas recientes.
  function conPantalla(estado, ruta, foto, ahoraMs) {
    var previas = (estado && _esObjeto(estado.pantallas)) ? estado.pantallas : {};
    var pantallas = {};
    Object.keys(previas).forEach(function (r) {
      if (r !== ruta) pantallas[r] = previas[r];
    });
    if (!fotoVacia(foto)) {
      var nueva = JSON.parse(JSON.stringify(foto));
      nueva.t = ahoraMs;
      pantallas[ruta] = nueva;
    }
    var orden = Object.keys(pantallas).sort(function (a, b) {
      return (pantallas[b].t || 0) - (pantallas[a].t || 0);
    });
    orden.slice(MAX_PANTALLAS).forEach(function (r) { delete pantallas[r]; });
    return { v: VERSION, t: ahoraMs, pantallas: pantallas };
  }

  // R19: la busqueda de una lista del servidor, normalizada (permitidos en
  // orden fijo y sin vacios; "" si no queda ninguno). null si la ruta no
  // es una de las tres listas o la consulta trae otro parametro.
  function consultaDeLista(ruta, search) {
    if (!_tiene(LISTAS_SERVIDOR, ruta)) return null;
    var permitidos = LISTAS_SERVIDOR[ruta];
    var params = new URLSearchParams(String(search || "").replace(/^\?/, ""));
    var ajeno = false;
    params.forEach(function (_v, k) {
      if (permitidos.indexOf(k) < 0) ajeno = true;
    });
    if (ajeno) return null;
    return permitidos.filter(function (k) { return !!params.get(k); })
      .map(function (k) {
        return encodeURIComponent(k) + "=" + encodeURIComponent(params.get(k));
      }).join("&");
  }

  // R19: a donde volver al llegar a una lista SIN consulta con una
  // busqueda guardada no vacia; null si no toca.
  function destinoRestaurar(ruta, search, pantalla) {
    if (!_tiene(LISTAS_SERVIDOR, ruta) || search !== "") return null;
    if (!pantalla || !pantalla.query) return null;
    return ruta + "?" + pantalla.query;
  }

  // R12, R16: los dias guardados que existen en la pagina, en su orden,
  // y solo si son del mismo periodo.
  function diasRestaurables(guardados, periodo, disponibles) {
    if (!guardados || guardados.periodo !== periodo) return [];
    var claves = Array.isArray(guardados.claves) ? guardados.claves : [];
    return (disponibles || []).filter(function (k) {
      return claves.indexOf(k) >= 0;
    });
  }

  // ---- Con DOM. Todo acceso a localStorage va en try/catch (R5). ---- //
  var AVISO_ID = "filtros-sesion-aviso";
  var DIAS_NULOS = {
    claves: function () { return []; },
    disponibles: function () { return []; },
    seleccionar: function () {},
    limpiar: function () {},
  };
  var dias = DIAS_NULOS;
  var restaurando = false;            // sin escrituras mientras se repone

  function usuario() {
    try { return (document.body && document.body.dataset.filtrosUsuario) || ""; }
    catch (e) { return ""; }
  }
  function almacen() {
    try { return window.localStorage || null; } catch (e) { return null; }
  }
  function ruta() { return rutaNormal(window.location.pathname); }

  // R6, R9: el estado vigente de ESTE usuario; si no lo es, se borra.
  function leer() {
    var clave = claveAlmacen(usuario()), ls = almacen();
    if (!clave || !ls) return null;
    try {
      var crudo = ls.getItem(clave);
      if (crudo === null) return null;
      var est = estadoVigente(crudo, Date.now());
      if (!est) ls.removeItem(clave);
      return est;
    } catch (e) { return null; }
  }
  function escribir(estado) {
    var clave = claveAlmacen(usuario()), ls = almacen();
    if (!clave || !ls) return;
    try {
      if (!Object.keys(estado.pantallas).length) ls.removeItem(clave);
      else ls.setItem(clave, JSON.stringify(estado));
    } catch (e) { /* almacen lleno o bloqueado: se sigue sin guardar */ }
  }
  // R8: borra las claves caducadas o rotas de CUALQUIER usuario.
  function barrerCaducados(ahora) {
    var ls = almacen();
    if (!ls) return;
    try {
      var claves = [];
      for (var i = 0; i < ls.length; i++) claves.push(ls.key(i));
      claves.forEach(function (k) {
        if (k && k.indexOf(PREFIJO) === 0 &&
            !estadoVigente(ls.getItem(k), ahora)) ls.removeItem(k);
      });
    } catch (e) { /* sin almacen: nada que barrer */ }
  }

  // R11: tabla por id (o «matriz»/«tabla») y columna por su cabecera.
  function claveTabla(table) {
    if (table.id) return table.id;
    return table.classList.contains("matrix") ? "matriz" : "tabla";
  }
  function claveColumna(table, input) {
    var th = input.closest("th");
    var thead = table.querySelector("thead");
    var fila = thead ? thead.querySelector("tr") : null;
    var cab = (th && fila) ? fila.children[th.cellIndex] : null;
    if (!cab) return "";
    return (cab.getAttribute("data-col-key") || cab.textContent || "").trim();
  }
  function tablasConFiltro() {
    return Array.prototype.filter.call(document.querySelectorAll("table"),
      function (t) { return !!t.querySelector("thead tr.filter-row"); });
  }
  function filtrosDe(table) {
    return Array.prototype.slice.call(table.querySelector("thead tr.filter-row")
      .querySelectorAll(".col-filter"));
  }
  // R12: valor de #period + "|" + modo del formulario; "" sin formulario.
  function periodo() {
    var form = document.querySelector("form.cal-period");
    if (!form) return "";
    var p = document.getElementById("period");
    var m = form.querySelector('input[name="modo"]');
    return (p ? p.value : "") + "|" + (m ? m.value : "");
  }
  function casillaSinExtra() { return document.getElementById("hide-sin-extra"); }

  // La foto de la pantalla. Conserva de `previa` lo que esta pagina no
  // puede ver: la busqueda si la consulta trae otro parametro (R19) y los
  // dias de OTRO periodo si ahora no hay ninguno marcado (R12).
  function foto(previa) {
    var f = { cols: {} };
    tablasConFiltro().forEach(function (table) {
      filtrosDe(table).forEach(function (inp) {
        var col = claveColumna(table, inp);
        if (!col || !String(inp.value || "").trim()) return;
        var t = claveTabla(table);
        (f.cols[t] = f.cols[t] || {})[col] = inp.value;
      });
    });
    var per = periodo(), claves = dias.claves();
    if (claves.length) f.dias = { periodo: per, claves: claves };
    else if (previa && previa.dias && previa.dias.periodo !== per) f.dias = previa.dias;
    var casilla = casillaSinExtra();
    if (casilla && !casilla.checked) f.sinExtra = false;
    var q = consultaDeLista(ruta(), window.location.search);
    if (q === null) q = (previa && previa.query) || "";
    if (q) f.query = q;
    return f;
  }

  // R7, R10: guarda la foto de la pantalla (y renueva `t`).
  function guardar() {
    if (restaurando || !usuario() || !almacen()) return;
    var estado = leer(), r = ruta();
    var previa = estado ? estado.pantallas[r] : null;
    escribir(conPantalla(estado, r, foto(previa), Date.now()));
  }

  // R19: lista sin consulta con busqueda guardada => vuelve a ella.
  function redirigir() {
    try {
      if (!usuario()) return false;
      var estado = leer(), r = ruta();
      var destino = destinoRestaurar(r, window.location.search,
                                     estado ? estado.pantallas[r] : null);
      if (!destino) return false;
      window.location.replace(destino);
      return true;
    } catch (e) { return false; }
  }

  function quitarAviso() {
    var a = document.getElementById(AVISO_ID);
    if (a) a.remove();
  }
  // R17: el aviso con «Quitar filtros», al principio del contenido.
  function pintarAviso() {
    quitarAviso();
    var aviso = document.createElement("div");
    aviso.id = AVISO_ID;
    aviso.className = "alert info";
    aviso.setAttribute("role", "status");
    var texto = document.createElement("span");
    texto.textContent = "Filtros recuperados de tu sesión. ";
    var boton = document.createElement("button");
    boton.setAttribute("type", "button");
    boton.className = "btn secondary small";
    boton.textContent = "Quitar filtros";
    boton.addEventListener("click", quitarTodo);
    aviso.appendChild(texto);
    aviso.appendChild(boton);
    var shell = document.querySelector("main.page-shell");
    var cont = (shell && shell.querySelector(".container")) || document.body;
    cont.insertBefore(aviso, cont.firstChild);
  }

  // R17: vacia columnas y dias, vuelve a marcar la casilla y borra la
  // entrada de la pantalla.
  function quitarTodo() {
    restaurando = true;
    try {
      tablasConFiltro().forEach(function (table) {
        var limpiar = table.querySelector("thead tr.filter-row .filter-clear");
        if (limpiar) { limpiar.click(); return; }
        filtrosDe(table).forEach(function (inp) {
          if (inp.value === "") return;
          inp.value = "";
          inp.dispatchEvent(new Event("input", { bubbles: true }));
        });
      });
      dias.limpiar();
      var casilla = casillaSinExtra();
      if (casilla && !casilla.checked) {
        casilla.checked = true;
        casilla.dispatchEvent(new Event("change", { bubbles: true }));
      }
    } finally { restaurando = false; }
    var estado = leer();
    if (estado) escribir(conPantalla(estado, ruta(), null, Date.now()));
    quitarAviso();
  }

  // R15-R18: repone la foto guardada de esta pantalla (columnas, dias del
  // mismo periodo y casilla), hace UNA escritura y engancha el guardado.
  function restaurar(manejador) {
    dias = manejador || DIAS_NULOS;
    barrerCaducados(Date.now());
    if (!usuario() || !almacen()) return;           // R5
    var estado = leer();
    var previa = estado ? estado.pantallas[ruta()] : null;
    var repuesto = { cols: {}, dias: null };
    restaurando = true;
    try {
      if (previa) {
        tablasConFiltro().forEach(function (table) {
          var t = claveTabla(table);
          var guardadas = (previa.cols || {})[t];
          if (!guardadas) return;
          filtrosDe(table).forEach(function (inp) {
            var col = claveColumna(table, inp);
            var valor = col ? guardadas[col] : undefined;
            if (typeof valor !== "string" || !valor.trim()) return;  // R16
            (repuesto.cols[t] = repuesto.cols[t] || {})[col] = valor;
            if (inp.value === valor) return;
            inp.value = valor;
            inp.dispatchEvent(new Event("input", { bubbles: true }));  // R18
          });
        });
        var lista = diasRestaurables(previa.dias, periodo(), dias.disponibles());
        if (lista.length) {
          dias.seleccionar(lista);
          repuesto.dias = { periodo: periodo(), claves: lista };
        }
        var casilla = casillaSinExtra();
        if (previa.sinExtra === false && casilla && casilla.checked) {
          casilla.checked = false;
          casilla.dispatchEvent(new Event("change", { bubbles: true }));
        }
      }
    } finally { restaurando = false; }
    guardar();                                      // la UNICA escritura
    if (filtrosRepuestos(repuesto)) pintarAviso();
    document.addEventListener("lineas:cambio", guardar);
    var casillaSE = casillaSinExtra();
    if (casillaSE) casillaSE.addEventListener("change", guardar);
  }

  return {
    redirigir: redirigir,
    restaurar: restaurar,
    puras: {
      claveAlmacen: claveAlmacen, rutaNormal: rutaNormal,
      estadoVigente: estadoVigente, fotoVacia: fotoVacia,
      filtrosRepuestos: filtrosRepuestos, conPantalla: conPantalla,
      consultaDeLista: consultaDeLista, destinoRestaurar: destinoRestaurar,
      diasRestaurables: diasRestaurables,
    },
  };
})();

(function () {
  "use strict";

  var TIPOS_URL = "/api/sigrid/tipos-hora";

  function fetchTiposHora() {
    return fetch(TIPOS_URL, { headers: { Accept: "application/json" } })
      .then(function (r) { return r.json(); })
      .catch(function () { return { ok: false, items: [] }; });
  }

  function buildOptions(select, items, current) {
    // Agrupa Normales / Extra para facilitar la eleccion. F-066: la clase
    // la manda el servidor (`extra`, regla de clase_hora.py); aqui no hay
    // regla propia.
    var normales = items.filter(function (t) { return t.extra !== true; });
    var extra = items.filter(function (t) { return t.extra === true; });

    function addGroup(label, list) {
      if (!list.length) return;
      var og = document.createElement("optgroup");
      og.label = label;
      list.forEach(function (t) {
        var opt = document.createElement("option");
        opt.value = String(t.ide);
        opt.textContent = (t.codigo ? t.codigo + " · " : "") + (t.descripcion || "");
        if (current !== "" && String(t.ide) === String(current)) opt.selected = true;
        og.appendChild(opt);
      });
      select.appendChild(og);
    }
    addGroup("Horas ordinarias", normales);
    addGroup("Horas extra", extra);
  }

  function flash(select, cls) {
    select.classList.remove("saved", "error");
    if (cls) {
      select.classList.add(cls);
      setTimeout(function () { select.classList.remove(cls); }, 1600);
    }
  }

  function patchHora(registroId, horaIde) {
    return fetch("/api/registros/" + registroId + "/hora", {
      method: "PATCH",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ hora_ide: parseInt(horaIde, 10) }),
    }).then(MotivoHttp.lanzarSiFalla);
  }

  function onChange(ev) {
    var select = ev.target;
    // F-085 (R13, D16): el aviso de las lineas de una seleccion que NO se
    // guardaron (p. ej. el 409 de F-043: con la cola, las de un mismo parte
    // van de una en una). Agrupa por el texto del servidor y nombra las
    // lineas por su id, sin datos personales. Local: F-047 R23 vigila las
    // funciones con nombre de `app.js`.
    var avisoNoGuardadas = function (mal, total) {
      var grupos = {}, orden = [];
      mal.forEach(function (x) {
        var m = (x.e && x.e.message) || "Error";
        if (!grupos[m]) { grupos[m] = []; orden.push(m); }
        grupos[m].push(x.id);
      });
      return mal.length + " de " + total + " línea(s) no se han guardado:\n" +
        orden.map(function (m) {
          var ids = grupos[m];
          return "- " + m + " (" + (ids.length > 1 ? "líneas " : "línea ") +
            ids.join(", ") + ")";
        }).join("\n");
    };
    var registroId = select.getAttribute("data-registro-id");
    var value = select.value;
    var row = select.closest("tr");
    var current = row ? row.querySelector(".combo-hora-current") : null;

    if (!value) { flash(select, null); return; }
    var ids = [registroId];
    var bulk = (typeof PartidaSel !== "undefined" &&
                PartidaSel.has(registroId) && PartidaSel.count() > 1);
    if (bulk) ids = PartidaSel.ids();
    select.disabled = true;
    Promise.all(ids.map(function (id) {
      // F-085 (D16): cada peticion se resuelve sola, para saber cuales
      // fallaron sin perder las que se guardaron.
      return patchHora(id, value).then(
        function (r) { return { id: id, ok: true, r: r }; },
        function (e) { return { id: id, ok: false, e: e }; });
    }))
      .then(function (todas) {
        var mal = todas.filter(function (x) { return !x.ok; });
        var results = todas.filter(function (x) { return x.ok; })
          .map(function (x) { return x.r; });
        if (mal.length && !bulk) throw mal[0].e;   // una sola: como hoy
        if (mal.length) {
          // D16: fallo parcial de una seleccion. El `alert` bloquea, asi
          // que la recarga espera a que se lea (como F-004 R13).
          alert(avisoNoGuardadas(mal, todas.length));
          if (!results.length) {
            flash(select, "error");
            select.title = mal[0].e.message || "Error";
            return;
          }
          // Alguna se guardo (y quiza cambio de clase): sigue como la
          // seleccion sin fallos, que recarga para pintarla.
        }
        flash(select, "saved");
        if (bulk) { window.location.reload(); return; }
        // F-085 (R13): una línea que pasa a incidencia (o vuelve a horas)
        // cambia la insignia Tipo, la matriz y la celda de horas.
        var cambiada = results.some(function (r) { return r && r.clase_cambiada; });
        if (cambiada) { window.location.reload(); return; }
        var data = results[0];
        if (current) {
          current.textContent = (data.hora_codigo || "") +
            (data.hora_descripcion ? " · " + data.hora_descripcion : "");
        }
      })
      .catch(function (e) {
        flash(select, "error");
        select.title = e.message || "Error";   // F-004 R16
      })
      .finally(function () { select.disabled = false; });
  }

  // ---------------------------------------------------------------- //
  // Edicion in-situ: fecha + obra (nivel parte/documento) y horas (nivel
  // registro). Funciona tanto en el detalle del parte como en la tabla de
  // registros del trabajador (varias filas). Tras guardar fecha/obra se
  // propaga a las filas hermanas del MISMO documento que esten en pantalla.
  // ---------------------------------------------------------------- //
  function _norm(s) {
    return (s || "")
      .toString()
      .normalize("NFKD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase()
      .trim();
  }

  function flashEl(el, cls) {
    if (!el) return;
    el.classList.remove("saved", "error");
    if (cls) {
      el.classList.add(cls);
      setTimeout(function () { el.classList.remove(cls); }, 1600);
    }
  }

  function setStatus(id, text, cls) {
    if (!id) return;
    var el = document.getElementById(id);
    if (!el) return;
    el.textContent = text || "";
    el.className = "edit-status" + (cls ? " " + cls : "");
    if (cls === "saved") {
      setTimeout(function () {
        if (el.textContent === text) { el.textContent = ""; el.className = "edit-status"; }
      }, 1800);
    }
  }

  // F-023 (R41) / F-039: la empresa (con.emp) acompaña a obras y fichas en
  // los combos (un mismo código de obra puede existir en dos empresas); el
  // nombre corto lo manda el servidor (`empresa_nombre`). «Empresa N» es
  // solo el respaldo de un item sin nombre.
  function empresaSufijo(x) {
    if (!x || x.empresa == null) return "";
    return " · " + (x.empresa_nombre || ("Empresa " + x.empresa));
  }

  // F-040 (R15): el DNI de un recurso en los selectores de trabajador. Un
  // recurso persona sin DNI tambien se ofrece, marcado «sin DNI».
  function dniHtml(x) {
    var texto = x && x.dni ? "DNI " + _esc(x.dni) : "sin DNI";
    return ' <span class="cell-sub">' + texto + "</span>";
  }

  function dniSufijo(x) {
    return " · " + (x && x.dni ? x.dni : "sin DNI");
  }

  function obraLabel(o) {
    return (o.codigo ? o.codigo + " · " : "") + (o.nombre || "")
      + empresaSufijo(o);
  }

  // F-035 (R17): los combos de trabajador ofrecen solo los recursos de la
  // empresa del selector de empresa ("" = todas).
  function empresaDeSelect(sel) {
    var v = sel ? sel.value : "";
    return v ? parseInt(v, 10) : null;
  }
  function deLaEmpresaDe(sel) {
    return function (r) {
      var emp = empresaDeSelect(sel);
      return emp == null || r.empresa === emp;
    };
  }
  // F-035 (R18, DA1): con obra con empresa, el selector toma esa empresa y
  // queda bloqueado (un recurso de otra empresa lo omitiria sv5); sin
  // empresa de obra, libre. Si la empresa no esta entre las opciones, se
  // anade («Empresa N»).
  function fijarEmpresa(sel, empresa) {
    if (!sel) return;
    if (empresa == null) { sel.disabled = false; return; }
    var v = String(empresa);
    var hay = Array.prototype.some.call(sel.options, function (o) {
      return o.value === v;
    });
    if (!hay) {
      var o = document.createElement("option");
      o.value = v; o.textContent = "Empresa " + v;
      sel.appendChild(o);
    }
    sel.value = v;
    sel.disabled = true;
  }

  // F-042 (R11): que dice la pantalla segun el recalculo de extras que sv4
  // ha pedido a sv3 tras guardar (o deshacer) la fecha. [texto, clase]:
  // `saved` se borra solo; `error` se queda, porque hay que reintentar.
  // Sin `recalculo` (sv4 anterior a F-042), lo de siempre.
  function estadoRecalculo(recalculo) {
    if (recalculo === "pedido") {
      return ["✓ Guardado · recalculando extras (recarga en 1–2 min)",
              "saved"];
    }
    if (recalculo === "fallo") {
      return ["Fecha guardada, pero no se pudo pedir el recálculo de " +
              "extras: vuelve a guardar la fecha", "error"];
    }
    if (recalculo === "sin_cola") {
      return ["✓ Guardado (sin recálculo automático)", "saved"];
    }
    return ["✓ Guardado", "saved"];
  }

  // ---- F-043 · fecha del PARTE: confirmar antes de moverlo ---- //
  // La fecha de una fila es la del PARTE entero: cambiarla mueve todas sus
  // lineas y trabajadores. Antes de guardar se dice cuantos (alcance).
  function fmtFechaEs(iso) {
    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || "");
    return m ? m[3] + "/" + m[2] + "/" + m[1] : (iso || "");
  }

  // R6/R7: texto del `window.confirm`; `alcance` null si no se pudo pedir.
  function textoConfirmacionFecha(alcance, vieja, nueva) {
    var d1 = fmtFechaEs(vieja), d2 = fmtFechaEs(nueva);
    if (!alcance) {
      return "Vas a cambiar la fecha del PARTE entero (todas sus líneas y " +
        "trabajadores) al " + d2 + ". ¿Seguro?";
    }
    var n = alcance.trabajadores || 0, m = alcance.lineas || 0;
    var lineas = m + (m === 1 ? " línea" : " líneas");
    if (n === 0) {
      return "El parte no tiene líneas activas; su fecha pasa del " + d1 +
        " al " + d2 + ". ¿Seguro?";
    }
    if (n === 1) {
      return "Vas a cambiar la fecha del PARTE entero: su único trabajador (" +
        lineas + ") pasa del " + d1 + " al " + d2 + ". ¿Seguro?";
    }
    return "Vas a cambiar la fecha del PARTE entero: sus " + n +
      " trabajadores (" + lineas + ") pasan del " + d1 + " al " + d2 +
      ". ¿Seguro?";
  }

  // ---- F-043 · el parte «en espera» mientras sv3 recalcula ---- //
  // SOLO ese parte se deshabilita; el resto de la pagina sigue usable y
  // nada recarga solo (R19, R40): al terminar, una tarjeta ofrece
  // «Actualizar», que recarga conservando scroll y filtros (DA10).
  // Punto de entrada de F-044: `ponerEnEspera` + `vigilarRecalculo`.
  var RECALCULO_SONDEO_MS = 5000;
  var RECALCULO_SIN_RESPUESTA_MS = 720000;
  var VISTA_CLAVE = "partes.vista.restaurar";
  var VISTA_MAX_MS = 60000;
  var recalculoVigilados = {};        // document_id -> fecha (ISO)
  var recalculoSondeo = null;         // {ultimaValida: ms} mientras sondea
  var recalculoMotivos = {};          // document_id -> motivo (F-047)

  // R25: que hacer con el estado de `GET /api/recalculo`.
  function accionPorEstado(estado) {
    if (estado === "terminado") return "terminado";
    if (estado === "vencido") return "vencido";
    if (estado === "sin_seguimiento") return "soltar";
    if (estado === "no_existe") return "quitar";
    return "esperar";                 // pendiente o respuesta rara
  }

  // R21: la vista guardada, solo si es de esta URL y de hace < 60 s.
  function vistaRestaurable(guardada, url, ahoraMs) {
    if (!guardada || typeof guardada !== "object") return null;
    if (guardada.url !== url || typeof guardada.t !== "number") return null;
    var edad = ahoraMs - guardada.t;
    return (edad >= 0 && edad < VISTA_MAX_MS) ? guardada : null;
  }

  // F-047 (R19-R21): con `motivo` "nuevo", los textos del parte que sv3
  // aun no ha repartido; si no, los de F-043 tal cual (R22).
  function textoAvisoRecalculo(tipo, fecha, motivo) {
    var d = fmtFechaEs(fecha);
    if (motivo === "nuevo") {
      if (tipo === "espera") {
        return "Procesando el parte nuevo del " + d + ": se están " +
          "repartiendo sus horas normales y extra (suele tardar menos de " +
          "1 min; con más partes en cola, unos minutos). Puedes seguir " +
          "trabajando con el resto.";
      }
      if (tipo === "terminado") {
        return "Parte nuevo del " + d + " procesado: horas repartidas.";
      }
      if (tipo === "vencido") {
        return "No se ha podido confirmar el reparto de horas del parte " +
          "nuevo del " + d + ". Pulsa Actualizar; si siguen sin repartir, " +
          "avisa a quien mantiene el portal.";
      }
    }
    if (tipo === "espera") {
      return "Recalculando extras del parte del " + d + " (suele tardar " +
        "1–2 min). Puedes seguir trabajando con el resto.";
    }
    if (tipo === "terminado") return "Extras del parte del " + d + " recalculadas.";
    if (tipo === "vencido") {
      return "No se ha podido confirmar el recálculo de extras del parte del " +
        d + ". Pulsa Actualizar; si las extras no cambian, vuelve a guardar " +
        "la fecha.";
    }
    if (tipo === "soltar") return estadoRecalculo("pedido")[0];
    return estadoRecalculo("fallo")[0];
  }

  // Filas del parte (vistas de obra y trabajador, listado), contenedores
  // del detalle del parte (R37) y su barra de acciones (F-047 R18).
  function contenedoresEspera(docId) {
    return Array.prototype.slice.call(document.querySelectorAll(
      'tr[data-document-id="' + docId + '"], ' +
      '[data-parte-contenido][data-document-id="' + docId + '"], ' +
      '[data-parte-acciones][data-document-id="' + docId + '"]'));
  }

  // La marca junto a la fecha (o al final de la primera celda); `texto`
  // null la quita.
  function marcarEspera(cont, texto) {
    var marcas = cont.querySelectorAll(".recalculando-marca");
    if (texto === null) {
      Array.prototype.forEach.call(marcas, function (m) { m.remove(); });
      return;
    }
    var marca = marcas[0];
    if (!marca) {
      var fecha = cont.querySelector(".fecha-edit");
      var sitio = fecha ? fecha.parentNode : cont.querySelector("td");
      if (!sitio) return;
      marca = document.createElement("span");
      marca.className = "recalculando-marca";
      sitio.appendChild(marca);
    }
    marca.textContent = texto;
  }

  // R18: deshabilita los controles del parte recordando cuales ya lo
  // estaban, para que `soltarEspera` los devuelva tal cual (R23).
  // F-047: `motivo` "nuevo" (parte que sv3 aun no reparte) cambia la marca
  // y los textos; sin el (cambio de fecha de `wireFechaInput`), F-043.
  function ponerEnEspera(docId, motivo) {
    recalculoMotivos[docId] = motivo || "";
    contenedoresEspera(docId).forEach(function (cont) {
      cont.setAttribute("data-recalculando", "1");
      Array.prototype.forEach.call(
        cont.querySelectorAll("input,select,textarea,button"), function (c) {
          if (c.hasAttribute("data-espera-previo")) return;
          c.setAttribute("data-espera-previo", c.disabled ? "1" : "0");
          c.disabled = true;
        });
      marcarEspera(cont, recalculoMotivos[docId] === "nuevo"
        ? "procesando…" : "recalculando…");
    });
  }

  function soltarEspera(docId) {
    contenedoresEspera(docId).forEach(function (cont) {
      cont.removeAttribute("data-recalculando");
      Array.prototype.forEach.call(
        cont.querySelectorAll("input,select,textarea,button"), function (c) {
          var previo = c.getAttribute("data-espera-previo");
          if (previo === null) return;
          c.disabled = previo === "1";
          c.removeAttribute("data-espera-previo");
        });
      marcarEspera(cont, null);
    });
  }

  // Tarjeta no modal y descartable por documento (R18, R20, R22-R24);
  // `tipo` null la quita.
  function avisoRecalculo(docId, tipo, fecha) {
    if (!document.body) return;
    var caja = document.getElementById("recalculo-avisos");
    var vieja = caja && caja.querySelector(
      '.recalculo-tarjeta[data-document-id="' + docId + '"]');
    if (vieja) vieja.remove();
    if (tipo === null) return;
    if (!caja) {
      caja = document.createElement("div");
      caja.setAttribute("id", "recalculo-avisos");
      caja.setAttribute("role", "status");
      caja.setAttribute("aria-live", "polite");
      document.body.appendChild(caja);
    }
    var tarjeta = document.createElement("div");
    tarjeta.className = "recalculo-tarjeta" +
      (tipo === "vencido" || tipo === "fallo" ? " aviso" : "");
    tarjeta.setAttribute("data-document-id", docId);
    var texto = document.createElement("span");
    texto.className = "recalculo-texto";
    texto.textContent = textoAvisoRecalculo(tipo, fecha,
                                            recalculoMotivos[docId]);
    tarjeta.appendChild(texto);
    if (tipo === "terminado" || tipo === "vencido") {
      var actualizar = document.createElement("button");
      actualizar.setAttribute("type", "button");
      actualizar.setAttribute("data-recalculo-actualizar", "");
      actualizar.className = "btn small primary";
      actualizar.textContent = "Actualizar";
      actualizar.addEventListener("click", actualizarVista);
      tarjeta.appendChild(actualizar);
    }
    var cerrar = document.createElement("button");
    cerrar.setAttribute("type", "button");
    cerrar.setAttribute("aria-label", "Descartar aviso");
    cerrar.className = "recalculo-cerrar";
    cerrar.textContent = "×";
    cerrar.addEventListener("click", function () { tarjeta.remove(); });
    tarjeta.appendChild(cerrar);
    caja.appendChild(tarjeta);
  }

  // Anade el parte a los vigilados y, si no hay ya, arranca UN sondeo
  // para todos (R18). Nunca recarga.
  function vigilarRecalculo(docId, fecha) {
    recalculoVigilados[docId] = fecha || recalculoVigilados[docId] || "";
    if (recalculoSondeo) return;
    recalculoSondeo = { ultimaValida: Date.now() };
    setTimeout(sondearRecalculo, RECALCULO_SONDEO_MS);
  }

  function sondearRecalculo() {
    var ids = Object.keys(recalculoVigilados);
    fetch("/api/recalculo?ids=" + ids.map(encodeURIComponent).join(","), {
      headers: { Accept: "application/json" },
    }).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    }).then(function (d) {
      if (!d || !d.ok || !d.estados) throw new Error("respuesta sin estados");
      recalculoSondeo.ultimaValida = Date.now();
      ids.forEach(function (id) {
        aplicarEstadoRecalculo(id, (d.estados[id] || {}).estado);
      });
    }).catch(function () {}).then(function () {
      // R23: un fallo de red o un 5xx no corta nada... salvo 12 min seguidos.
      if (Date.now() - recalculoSondeo.ultimaValida >= RECALCULO_SIN_RESPUESTA_MS) {
        Object.keys(recalculoVigilados).forEach(function (id) {
          aplicarEstadoRecalculo(id, "vencido");
        });
      }
      if (!Object.keys(recalculoVigilados).length) {
        recalculoSondeo = null;
        return;
      }
      setTimeout(sondearRecalculo, RECALCULO_SONDEO_MS);
    });
  }

  function aplicarEstadoRecalculo(docId, estado) {
    var accion = accionPorEstado(estado);
    if (accion === "esperar") return;
    var fecha = recalculoVigilados[docId];
    delete recalculoVigilados[docId];
    if (accion === "terminado" || accion === "vencido") {
      // R20/R22: siguen deshabilitadas: sus datos estan viejos.
      contenedoresEspera(docId).forEach(function (cont) {
        marcarEspera(cont, accion !== "terminado"
          ? "sin confirmar · pulsa Actualizar"
          : (recalculoMotivos[docId] === "nuevo"
            ? "procesado · pulsa Actualizar"
            : "recalculado · pulsa Actualizar"));
      });
      avisoRecalculo(docId, accion, fecha);
      return;
    }
    soltarEspera(docId);
    avisoRecalculo(docId, accion === "soltar" ? "soltar" : null, fecha);
  }

  // R21: «Actualizar». Guarda la vista (si se puede) y recarga: es la
  // unica recarga de F-043 y siempre la pide un clic (R40).
  function actualizarVista() {
    try {
      var vista = {
        url: window.location.href, t: Date.now(),
        x: window.scrollX || 0, y: window.scrollY || 0,
        scrolls: Array.prototype.map.call(
          document.querySelectorAll(".table-scroll, .matrix-scroll"),
          function (e) { return [e.scrollTop, e.scrollLeft]; }),
        filtros: Array.prototype.map.call(
          document.querySelectorAll(".col-filter"),
          function (e) { return e.value; }),
      };
      window.sessionStorage.setItem(VISTA_CLAVE, JSON.stringify(vista));
    } catch (e) { /* sin sessionStorage: recarga sin mas */ }
    window.location.reload();
  }

  // Al cargar: la vista que guardo «Actualizar», una sola vez.
  function restaurarVista() {
    var vista = null;
    try {
      var cruda = window.sessionStorage.getItem(VISTA_CLAVE);
      window.sessionStorage.removeItem(VISTA_CLAVE);
      vista = vistaRestaurable(JSON.parse(cruda), window.location.href,
                               Date.now());
    } catch (e) { return; }
    if (!vista) return;
    Array.prototype.forEach.call(document.querySelectorAll(".col-filter"),
      function (f, i) {
        var valor = (vista.filtros || [])[i];
        if (typeof valor !== "string" || valor === f.value) return;
        f.value = valor;
        f.dispatchEvent(new Event("input", { bubbles: true }));
      });
    Array.prototype.forEach.call(
      document.querySelectorAll(".table-scroll, .matrix-scroll"),
      function (e, i) {
        var pos = (vista.scrolls || [])[i];
        if (!pos) return;
        e.scrollTop = pos[0]; e.scrollLeft = pos[1];
      });
    window.scrollTo(vista.x || 0, vista.y || 0);
  }

  // R18/R26: los partes que el servidor pinta en espera (R37) esperan al
  // cargar, con su aviso y un unico sondeo.
  function esperasDeLaPagina() {
    var vistos = {}, motivos = {};
    Array.prototype.forEach.call(document.querySelectorAll(
      '[data-recalculando="1"][data-document-id]'), function (cont) {
        var docId = cont.getAttribute("data-document-id");
        var fecha = cont.getAttribute("data-fecha");
        if (!fecha) {
          var inp = cont.querySelector(".fecha-edit");
          fecha = inp ? inp.defaultValue : "";
        }
        if (!vistos[docId]) vistos[docId] = fecha || "";
        // F-047 (R19): el motivo, del primer contenedor del documento.
        if (!(docId in motivos)) {
          motivos[docId] = cont.getAttribute("data-recalculo-motivo") || "";
        }
      });
    Object.keys(vistos).forEach(function (docId) {
      ponerEnEspera(docId, motivos[docId]);
      avisoRecalculo(docId, "espera", vistos[docId]);
      vigilarRecalculo(docId, vistos[docId]);
    });
  }

  // ---- Fecha (todas las .fecha-edit) ---- //
  // F-043 (R5-R11): la fecha GUARDADA es el `defaultValue` del input (el
  // `value` que pinto el servidor); se confirma con el alcance del parte
  // al salir del campo, con Enter o con un `change` sin foco (DA3), nunca
  // por tecla. Cancelar o un error devuelven la guardada.
  function wireFechaInput(inp) {
    var ocupado = false;                  // R11: confirmacion o PATCH en curso
    var tituloBase = inp.title || "";
    function guardada() { return inp.defaultValue || ""; }
    function guardar(docId, statusId, val) {
      var despues = null;     // tras rehabilitar el input (R18, R24)
      setStatus(statusId, "Guardando…", null);
      inp.disabled = true;
      fetch("/api/partes/" + docId + "/fecha", {
        method: "PATCH",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ fecha: val }),
      }).then(MotivoHttp.lanzarSiFalla).then(function (data) {
        var fecha = data.fecha || val;
        flashEl(inp, "saved");
        inp.title = tituloBase;
        var estado = estadoRecalculo(data.recalculo);   // F-042 (R11)
        setStatus(statusId, estado[0], estado[1]);
        // R10: la nueva fecha es la guardada en el y en sus hermanos.
        document.querySelectorAll(
          '.fecha-edit[data-document-id="' + docId + '"]'
        ).forEach(function (o) { o.value = fecha; o.defaultValue = fecha; });
        inp.value = fecha; inp.defaultValue = fecha;
        if (data.recalculo === "pedido") {
          despues = function () {
            ponerEnEspera(docId);
            avisoRecalculo(docId, "espera", fecha);
            vigilarRecalculo(docId, fecha);
          };
        } else if (data.recalculo === "fallo") {
          despues = function () { avisoRecalculo(docId, "fallo", fecha); };
        }
      }).catch(function (e) {
        flashEl(inp, "error");
        inp.value = guardada();                         // R9
        // F-004 R16: el motivo del servidor, no un "✗ Error" mudo.
        setStatus(statusId, "✗ " + (e.message || "Error"), "error");
        inp.title = e.message || "";
      }).finally(function () {
        inp.disabled = false; ocupado = false;
        if (despues) despues();
      });
    }
    function intentar() {
      var val = inp.value;
      if (ocupado || !val || val === guardada()) return;    // R5, R11
      ocupado = true;
      var docId = inp.getAttribute("data-document-id");
      var statusId = inp.getAttribute("data-status");
      var vieja = guardada();
      fetch("/api/partes/" + docId + "/alcance", {
        headers: { Accept: "application/json" },
      }).then(MotivoHttp.lanzarSiFalla).then(null, function () { return null; })
        .then(function (alcance) {
          if (!window.confirm(textoConfirmacionFecha(alcance, vieja, val))) {
            inp.value = guardada();                       // R8
            ocupado = false;
            return;
          }
          guardar(docId, statusId, val);
        });
    }
    inp.addEventListener("change", function () {
      if (document.activeElement !== inp) intentar();     // sin foco
    });
    inp.addEventListener("blur", intentar);
    inp.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter") { ev.preventDefault(); intentar(); }
    });
  }

  // ---- Horas (todas las .horas-edit) ---- //
  function wireHorasInput(inp) {
    inp.addEventListener("change", function () {
      var regId = inp.getAttribute("data-registro-id");
      var val = inp.value;
      if (val === "") return;
      var ids = [regId];
      var bulk = (typeof PartidaSel !== "undefined" &&
                  PartidaSel.has(regId) && PartidaSel.count() > 1);
      if (bulk) ids = PartidaSel.ids();
      inp.disabled = true;
      Promise.all(ids.map(function (id) {
        return fetch("/api/registros/" + id, {
          method: "PATCH",
          headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify({ horas: val }),
        }).then(MotivoHttp.lanzarSiFalla);
      })).then(function () {
        flashEl(inp, "saved");
        inp.title = "";
        if (bulk) window.location.reload();
      }).catch(function (e) {
        // F-004 R16: en la celda no cabe un texto largo, asi que el
        // motivo va al tooltip del input; y si es una CONGELACION —el
        // sistema diciendo que no— ademas se enseña, porque el usuario
        // no lo espera y tiene que saber que hacer.
        flashEl(inp, "error");
        inp.title = e.message || "Error";
        if (e.congelado) alert(e.message);
      }).finally(function () { inp.disabled = false; });
    });
  }

  // ---- Obra: combo type-ahead local sobre el catalogo de Sigrid ---- //
  var OBRAS_URL = "/api/sigrid/obras";
  var _obrasCache = null;

  function fetchObras() {
    if (_obrasCache) return Promise.resolve(_obrasCache);
    return fetch(OBRAS_URL, { headers: { Accept: "application/json" } })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        _obrasCache = (data && data.ok && data.items) ? data.items : [];
        return _obrasCache;
      })
      .catch(function () { _obrasCache = []; return _obrasCache; });
  }

  function wireObraCombo(wrap) {
    var input = wrap.querySelector(".combo-input");
    var panel = wrap.querySelector(".combo-panel");
    if (!input || !panel) return;
    var statusId = wrap.getAttribute("data-status");
    var docId = wrap.getAttribute("data-document-id");
    var shown = [];
    var activeIdx = -1;
    var repos = null;

    function place() { positionPanel(input, panel); }
    function close() {
      panel.hidden = true; activeIdx = -1;
      if (repos) {
        window.removeEventListener("scroll", repos, true);
        window.removeEventListener("resize", repos);
        repos = null;
      }
    }
    function render() {
      panel.innerHTML = "";
      if (!shown.length) {
        var d = document.createElement("div");
        d.className = "combo-msg";
        d.textContent = _obrasCache === null ? "Cargando…" : "Sin coincidencias";
        panel.appendChild(d);
      } else {
        shown.forEach(function (o, i) {
          var it = document.createElement("div");
          it.className = "combo-item" + (i === activeIdx ? " active" : "");
          it.textContent = obraLabel(o);
          it.addEventListener("mousedown", function (e) {
            e.preventDefault(); pick(o);
          });
          panel.appendChild(it);
        });
      }
      panel.hidden = false;
      place();
      if (!repos) {
        repos = function (e) {
          if (e && e.type === "scroll" && e.target && panel.contains(e.target)) return;
          close();
        };
        window.addEventListener("scroll", repos, true);
        window.addEventListener("resize", repos);
      }
    }
    function open() {
      fetchObras().then(function (obras) {
        var tokens = _norm(input.value).split(/\s+/).filter(Boolean);
        shown = obras.filter(function (o) {
          if (!tokens.length) return true;
          var nl = _norm(obraLabel(o));
          return tokens.every(function (t) { return nl.indexOf(t) !== -1; });
        }).slice(0, 200);
        activeIdx = -1;
        render();
      });
    }
    function patchObra(d, o) {
      return fetch("/api/partes/" + d + "/obra", {
        method: "PATCH",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        // F-072 (R35): una entrada de obra agrupada manda su partida.
        body: JSON.stringify({ codigo: o.codigo, ide: o.ide, nombre: o.nombre,
                               partida_ide: o.partida_ide != null ? o.partida_ide : null }),
      });
    }
    function pick(o) {
      input.value = obraLabel(o);
      close();
      // ¿La fila esta dentro de una seleccion multiple? -> cambio en bloque.
      // La obra es por PARTE (documento): se aplica a todos los documentos
      // unicos de la seleccion, afectando a TODAS sus lineas (no solo las
      // seleccionadas). Por eso se pide confirmacion.
      var tr = wrap.closest("[data-registro-id]");
      var regId = tr ? tr.getAttribute("data-registro-id") : null;
      if (regId && PartidaSel.has(regId) && PartidaSel.count() > 1) {
        var docs = {};
        PartidaSel.ids().forEach(function (id) {
          var t = PartidaSel.tr(id);
          var d = t && t.getAttribute("data-document-id");
          if (d) docs[d] = true;
        });
        var docIds = Object.keys(docs);
        if (!confirm("Vas a cambiar la obra de " + docIds.length + " parte(s) " +
            "—todas sus líneas, no solo las seleccionadas— a «" + obraLabel(o) +
            "». ¿Continuar?")) {
          return;
        }
        setStatus(statusId, "Guardando…", null);
        Promise.all(docIds.map(function (d) {
          return patchObra(d, o).then(MotivoHttp.lanzarSiFalla);
        }))
          .then(function () { window.location.reload(); })
          .catch(function (e) {
            flashEl(input, "error");
            setStatus(statusId, "✗ " + (e.message || "Error"), "error");
            if (e.congelado) alert(e.message);   // F-004 R16
          });
        return;
      }
      setStatus(statusId, "Guardando…", null);
      patchObra(docId, o).then(MotivoHttp.lanzarSiFalla).then(function () {
        flashEl(input, "saved");
        setStatus(statusId, "✓ Guardado", "saved");
        // Propaga a filas hermanas del mismo documento.
        var label = obraLabel(o);
        document.querySelectorAll(
          '.combo-obra[data-document-id="' + docId + '"]'
        ).forEach(function (w) {
          if (w === wrap) return;
          var si = w.querySelector(".combo-input");
          if (si) si.value = label;
          w.setAttribute("data-codigo", o.codigo || "");
        });
      }).catch(function (e) {
        flashEl(input, "error");
        setStatus(statusId, "✗ " + (e.message || "Error"), "error");  // R16
      });
    }

    input.addEventListener("focus", open);
    input.addEventListener("click", open);
    input.addEventListener("input", open);
    input.addEventListener("keydown", function (e) {
      if (panel.hidden) {
        if (e.key === "ArrowDown" || e.key === "Enter") open();
        return;
      }
      if (e.key === "ArrowDown") { e.preventDefault(); activeIdx = Math.min(activeIdx + 1, shown.length - 1); render(); }
      else if (e.key === "ArrowUp") { e.preventDefault(); activeIdx = Math.max(activeIdx - 1, 0); render(); }
      else if (e.key === "Enter") { e.preventDefault(); if (activeIdx >= 0 && shown[activeIdx]) pick(shown[activeIdx]); }
      else if (e.key === "Escape") { close(); }
    });
    input.addEventListener("blur", function () { setTimeout(close, 150); });
  }

  // ---------------------------------------------------------------- //
  // Filtro por columna (cliente). Cualquier tabla con una fila
  // <tr class="filter-row"> cuyas celdas lleven <input class="col-filter">
  // filtra sus filas por el texto de la columna correspondiente.
  // ---------------------------------------------------------------- //
  function _filterCellText(cell) {
    var parts = [];
    cell.querySelectorAll("input, select, textarea").forEach(function (el) {
      // F-022 (R4): la casilla de seleccion no es dato (su value es "on").
      if (el.classList.contains("col-filter")) return;
      if (el.classList.contains("sel-linea")) return;
      if (el.tagName === "SELECT") {
        var o = el.selectedOptions && el.selectedOptions[0];
        if (o) parts.push(o.textContent);
      } else {
        parts.push(el.value || "");
      }
    });
    parts.push(cell.textContent || "");
    return _norm(parts.join(" "));
  }

  function wireColumnFilters(table) {
    var frow = table.querySelector("thead tr.filter-row");
    if (!frow) return;
    var tbody = table.querySelector("tbody");
    if (!tbody) return;
    var filters = Array.prototype.slice.call(frow.querySelectorAll(".col-filter"));

    function apply() {
      var active = filters
        .map(function (inp) {
          var th = inp.closest("th");
          return { col: th ? th.cellIndex : -1, val: _norm(inp.value) };
        })
        .filter(function (f) { return f.col >= 0 && f.val !== ""; });
      Array.prototype.forEach.call(tbody.rows, function (row) {
        var show = true;
        for (var i = 0; i < active.length; i++) {
          var cell = row.cells[active[i].col];
          if (!cell || _filterCellText(cell).indexOf(active[i].val) === -1) {
            show = false; break;
          }
        }
        row.style.display = show ? "" : "none";
      });
      avisarCambioLineas();                     // F-022 (R5, R6)
    }
    filters.forEach(function (inp) { inp.addEventListener("input", apply); });
    frow.querySelectorAll(".filter-clear").forEach(function (btn) {
      btn.addEventListener("click", function () {
        filters.forEach(function (inp) { inp.value = ""; });
        apply();
      });
    });
  }

  // ---------------------------------------------------------------- //
  // Filtro por SELECCION de dias. Vista trabajador: casillas del
  // calendario (.cal-pick[data-fecha]). Vista obra: celdas de la matriz
  // (td.mx-pick[data-fecha][data-trabajador]). Marca con .filtered-day
  // las filas de #lines-table que NO casan; se combina en AND con el
  // filtro por columnas (que usa display inline) gracias al !important.
  // ---------------------------------------------------------------- //
  function _setupDaySelection(cells, table, keyFromCell, keyFromRow, stopProp) {
    if (!cells.length || !table) return null;
    var tbody = table.querySelector("tbody");
    if (!tbody) return null;
    var selected = new Set();
    var badge = document.querySelector("[data-day-badge]");
    var countEl = badge ? badge.querySelector("[data-count]") : null;
    var clearBtn = document.querySelector("[data-day-clear]");

    function apply() {
      Array.prototype.forEach.call(tbody.rows, function (row) {
        var pass = selected.size === 0 || selected.has(keyFromRow(row));
        row.classList.toggle("filtered-day", !pass);
      });
      avisarCambioLineas();                     // F-022 (R5, R6)
      if (badge) {
        if (selected.size === 0) {
          badge.hidden = true;
        } else {
          badge.hidden = false;
          if (countEl) countEl.textContent = String(selected.size);
        }
      }
    }
    function clearAll() {
      selected.clear();
      cells.forEach(function (c) { c.classList.remove("day-selected"); });
      apply();
    }
    cells.forEach(function (cell) {
      cell.addEventListener("click", function (ev) {
        if (ev.target.closest("a, button, input, select")) return;
        if (stopProp) ev.stopPropagation();
        var key = keyFromCell(cell);
        if (!key) return;
        if (selected.has(key)) {
          selected.delete(key);
          cell.classList.remove("day-selected");
        } else {
          selected.add(key);
          cell.classList.add("day-selected");
        }
        apply();
      });
    });
    if (clearBtn) clearBtn.addEventListener("click", clearAll);

    // F-064 (R12, R15-R17): el manejador con el que FiltrosSesion lee,
    // repone y limpia la seleccion de dias. El clic y «Quitar filtro»
    // siguen como estaban.
    function disponibles() {
      var vistas = [];
      cells.forEach(function (c) {
        var k = keyFromCell(c);
        if (k && vistas.indexOf(k) < 0) vistas.push(k);
      });
      return vistas;
    }
    return {
      claves: function () { return Array.from(selected); },
      disponibles: disponibles,
      seleccionar: function (lista) {
        var hay = disponibles();
        (lista || []).forEach(function (k) {
          if (hay.indexOf(k) >= 0) selected.add(k);
        });
        cells.forEach(function (c) {
          if (selected.has(keyFromCell(c))) c.classList.add("day-selected");
        });
        apply();
      },
      limpiar: clearAll,
    };
  }

  // F-064: devuelve el manejador de dias de la pagina (calendario o
  // matriz; una pagina tiene uno o ninguno) o uno nulo que no hace nada.
  function wireDayFilters() {
    var nulo = {
      claves: function () { return []; },
      disponibles: function () { return []; },
      seleccionar: function () {},
      limpiar: function () {},
    };
    var manejador = null;
    var table = document.getElementById("lines-table");
    if (!table) return nulo;
    // Vista TRABAJADOR: calendario .cal-grid, casillas .cal-pick[data-fecha].
    var cal = document.querySelector(".cal-grid");
    if (cal) {
      var calCells = Array.prototype.slice.call(
        cal.querySelectorAll(".cal-pick[data-fecha]"));
      manejador = _setupDaySelection(
        calCells, table,
        function (c) { return c.getAttribute("data-fecha") || ""; },
        function (r) { return r.getAttribute("data-fecha") || ""; },
        false);
    }
    // Vista OBRA: matriz table.matrix, celdas td.mx-pick (trabajador + dia).
    var matrix = document.querySelector("table.matrix");
    if (matrix) {
      var mxCells = Array.prototype.slice.call(
        matrix.querySelectorAll("td.mx-pick[data-fecha]"));
      manejador = _setupDaySelection(
        mxCells, table,
        function (c) {
          return _norm(c.getAttribute("data-trabajador")) + "|" +
                 (c.getAttribute("data-fecha") || "");
        },
        function (r) {
          return _norm(r.getAttribute("data-trabajador")) + "|" +
                 (r.getAttribute("data-fecha") || "");
        },
        true) || manejador;
    }
    return manejador || nulo;
  }

  // ---------------------------------------------------------------- //
  // Ordenacion por columna al pinchar la cabecera (con flechita ▲/▼).
  // ---------------------------------------------------------------- //
  function _sortKey(cell) {
    var txt = _filterCellText(cell);
    var num = parseFloat(txt.replace(/\s/g, "").replace(",", "."));
    var isNum = txt !== "" && !isNaN(num) && /^[-+]?[\d.,\s]+$/.test(txt.trim());
    return { txt: txt, num: num, isNum: isNum };
  }

  function _sortRows(tbody, col, dir) {
    var rows = Array.prototype.slice.call(tbody.rows);
    rows.sort(function (a, b) {
      var ca = a.cells[col], cb = b.cells[col];
      var ka = ca ? _sortKey(ca) : { txt: "", isNum: false };
      var kb = cb ? _sortKey(cb) : { txt: "", isNum: false };
      var empA = ka.txt === "", empB = kb.txt === "";
      if (empA && empB) return 0;
      if (empA) return 1;          // vacios siempre al final
      if (empB) return -1;
      var cmp;
      if (ka.isNum && kb.isNum) cmp = ka.num - kb.num;
      else cmp = ka.txt < kb.txt ? -1 : (ka.txt > kb.txt ? 1 : 0);
      return cmp * dir;
    });
    rows.forEach(function (r) { tbody.appendChild(r); });
  }

  function wireSortable(table) {
    var headRow = table.querySelector("thead tr:first-child");
    var tbody = table.querySelector("tbody");
    if (!headRow || !tbody) return;
    var ths = Array.prototype.slice.call(headRow.children);
    var state = { th: null, dir: 1 };
    ths.forEach(function (th) {
      if (!th.textContent.trim() || th.classList.contains("no-sort")) return;
      th.classList.add("sortable-th");
      var arrow = document.createElement("span");
      arrow.className = "sort-arrow";
      th.appendChild(arrow);
      th.addEventListener("click", function () {
        if (state.th === th) state.dir = -state.dir;
        else { state.th = th; state.dir = 1; }
        Array.prototype.forEach.call(headRow.children, function (t) {
          t.classList.remove("sorted");
          var a = t.querySelector(".sort-arrow");
          if (a) a.textContent = "";
        });
        th.classList.add("sorted");
        arrow.textContent = state.dir > 0 ? " ▲" : " ▼";
        _sortRows(tbody, th.cellIndex, state.dir);  // cellIndex VIVO
      });
    });
  }

  // ---------------------------------------------------------------- //
  // Conciliacion de trabajadores: casar (confirmar) + buscar manual.
  // ---------------------------------------------------------------- //
  // F-068 (R14-R16, D6-a): que dice la tarjeta del recalculo de extras que
  // pidio el casado. `[texto, clase]`, o null si no hay nada que decir
  // (`recalculo` null o una respuesta de un sv4 anterior, sin la clave).
  function textoRecalculoCasado(recalculo, partes) {
    if (recalculo === "pedido")
      return ["· recalculando extras de " + partes + " parte(s) (1–2 min)",
              "recon-recalculo"];
    if (recalculo === "sin_cola")
      return ["(sin recálculo automático)", "recon-recalculo"];
    if (recalculo === "fallo")
      return ["Casado guardado, pero no se pudo pedir el recálculo de " +
              "extras: se hará en la siguiente pasada. No apruebes esos " +
              "partes hasta ver sus extras.", "recon-status error"];
    return null;
  }

  // F-035 (R11): se casa con un RECURSO activo (con o sin ficha de empleado).
  function _confirmarCasado(nombre, recursoIde, card, statusEl) {
    if (statusEl) { statusEl.textContent = "Casando…"; statusEl.className = "recon-status"; }
    return fetch("/api/conciliacion/confirmar", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ nombre_leido: nombre, recurso_ide: recursoIde }),
    }).then(function (r) { return r.json().then(function (d) { return { ok: r.ok, d: d }; }); })
      .then(function (res) {
        if (!res.ok || !res.d.ok) throw new Error((res.d && res.d.error) || "Error");
        var emp = res.d.empleado || {};
        var label = (emp.codigo ? emp.codigo + " · " : "") + (emp.nombre || "");
        if (res.d.congeladas) {   // F-004 R8
          alert(res.d.congeladas + " linea(s) se han omitido al casar: "
                + "estan aprobadas o registradas en Sigrid.");
        }
        if (!res.d.updated && statusEl) {
          statusEl.textContent = "⚠ Casado pero 0 registros actualizados (revisa el nombre leido).";
          statusEl.className = "recon-status error";
          return;
        }
        if (card) {
          // F-068: el fallo va aparte y se queda (estilo de error); el
          // pedido y el «sin cola», a continuacion del recuento.
          var rec = textoRecalculoCasado(res.d.recalculo, res.d.partes_recalculo);
          var esFallo = rec && rec[1] !== "recon-recalculo";
          card.classList.add("recon-done");
          card.innerHTML = '<div class="recon-head"><div class="recon-id">' +
            '<span class="recon-name">' + _esc(nombre) + '</span>' +
            '<span class="recon-meta">✓ Casado con <strong>' + _esc(label) + '</strong> · ' +
            res.d.updated + ' registro(s) actualizados' +
            (rec && !esFallo ? ' <span class="' + rec[1] + '">' + _esc(rec[0]) + '</span>' : '') +
            '</span></div>' +
            '<span class="badge ok">Hecho</span></div>' +
            (esFallo ? '<div class="' + rec[1] + '">' + _esc(rec[0]) + '</div>' : '');
        }
      }).catch(function (e) {
        if (statusEl) { statusEl.textContent = "✗ " + (e.message || "Error"); statusEl.className = "recon-status error"; }
      });
  }

  function _esc(s) {
    return (s || "").replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }

  function wireConciliacion() {
    var list = document.querySelector(".recon-list");
    if (!list) return;

    // Botones "Casar" de los candidatos (delegacion).
    list.addEventListener("click", function (e) {
      var btn = e.target.closest(".btn-casar");
      if (!btn) return;
      var card = btn.closest(".recon-card");
      var statusEl = card ? card.querySelector(".recon-status") : null;
      _confirmarCasado(btn.getAttribute("data-nombre"),
        parseInt(btn.getAttribute("data-recurso-ide"), 10), card, statusEl);
    });

    // F-035 (R10): el selector de empresa de cada tarjeta oculta los
    // candidatos de otra empresa y relanza la busqueda manual con ella.
    list.querySelectorAll(".recon-empresa").forEach(function (sel) {
      var card = sel.closest(".recon-card");
      function aplicar() {
        var v = sel.value;
        card.querySelectorAll("tr.recon-cand").forEach(function (tr) {
          tr.hidden = !!v && tr.getAttribute("data-empresa") !== v;
        });
      }
      sel.addEventListener("change", function () {
        aplicar();
        var q = card.querySelector(".manual-q");
        if (q && q.value.trim().length >= 2) q.dispatchEvent(new Event("input"));
      });
      aplicar();
    });

    // Buscadores manuales (uno por tarjeta).
    list.querySelectorAll(".manual-q").forEach(function (input) {
      var card = input.closest(".recon-card");
      var results = card.querySelector(".manual-results");
      var nombre = input.getAttribute("data-nombre");
      var timer = null;
      input.addEventListener("input", function () {
        if (timer) clearTimeout(timer);
        var q = input.value.trim();
        if (q.length < 2) { results.innerHTML = ""; return; }
        timer = setTimeout(function () {
          var selEmp = card.querySelector(".recon-empresa");
          var emp = selEmp ? selEmp.value : "";
          fetch("/api/conciliacion/buscar?q=" + encodeURIComponent(q)
            + (emp ? "&empresa=" + encodeURIComponent(emp) : ""),
            { headers: { Accept: "application/json" } })
            .then(function (r) { return r.json(); })
            .then(function (data) {
              var items = (data && data.items) || [];
              if (!items.length) { results.innerHTML = '<div class="manual-empty">Sin resultados</div>'; return; }
              results.innerHTML = "";
              items.forEach(function (it) {
                var row = document.createElement("div");
                row.className = "manual-item";
                var label = (it.codigo ? it.codigo + " · " : "") + (it.nombre || "")
                  + empresaSufijo(it);
                row.innerHTML = '<span class="mi-score">' + it.score + '%</span>' +
                  '<span class="mi-emp">' + _esc(label) + dniHtml(it) + '</span>';
                var b = document.createElement("button");
                b.type = "button"; b.className = "btn primary small"; b.textContent = "Casar";
                b.addEventListener("click", function () {
                  _confirmarCasado(nombre, it.ide, card, card.querySelector(".recon-status"));
                });
                row.appendChild(b);
                results.appendChild(row);
              });
            }).catch(function () { results.innerHTML = '<div class="manual-empty">Error en la busqueda</div>'; });
        }, 250);
      });
    });
  }

  // ---------------------------------------------------------------- //
  // Combo de TRABAJADOR (autocompletar sobre los RECURSOS activos de
  // Sigrid, F-035) para reasignar el trabajador de un registro / grupo.
  // En el detalle de obra, `data-empresa` limita a la empresa de la obra
  // (R20). Al elegir, reasigna por `recurso_ide` (R21) y recarga.
  // ---------------------------------------------------------------- //
  function _empReasignar(wrap, recursoIde, label) {
    var body = { recurso_ide: recursoIde };
    var regId = wrap.getAttribute("data-registro-id");
    if (regId) {
      // Vista de detalle: acota la reasignacion a la(s) linea(s). Si la fila
      // esta en una seleccion multiple, aplica a TODAS las seleccionadas; si
      // no, solo a esta. No toca el resto de lineas del mismo trabajador.
      if (typeof PartidaSel !== "undefined" &&
          PartidaSel.has(regId) && PartidaSel.count() > 1) {
        body.registro_ids = PartidaSel.ids().map(function (x) {
          return parseInt(x, 10);
        });
      } else {
        body.registro_ids = [parseInt(regId, 10)];
      }
    } else if (wrap.getAttribute("data-worker-key"))
      body.worker_key = wrap.getAttribute("data-worker-key");
    else if (wrap.getAttribute("data-nombre-leido"))
      body.nombre_leido = wrap.getAttribute("data-nombre-leido");
    var input = wrap.querySelector(".combo-input");
    if (input) { input.disabled = true; input.value = label; }
    fetch("/api/empleado/reasignar", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(body),
    }).then(function (r) { return r.json().then(function (d) { return { ok: r.ok, d: d }; }); })
      .then(function (res) {
        if (!res.ok || !res.d.ok) throw new Error((res.d && res.d.error) || "Error");
        if (res.d.congeladas) {   // F-004 R8
          alert(res.d.congeladas + " linea(s) se han omitido: estan "
                + "aprobadas o registradas en Sigrid.");
        }
        if (!res.d.updated) {
          flashEl(input, "error");
          if (input) { input.disabled = false; input.value = ""; input.placeholder = "No se encontraron registros — reintenta"; }
          return;
        }
        flashEl(input, "saved");
        // F-068 (R18): la recarga ya pinta el parte en espera; si no se
        // pudo pedir el recalculo, se avisa ANTES de recargar.
        if (res.d.recalculo === "fallo")
          alert(textoRecalculoCasado("fallo", res.d.partes_recalculo)[0]);
        // El agrupado por trabajador cambia: recargamos para reflejarlo.
        window.location.reload();
      }).catch(function () {
        flashEl(input, "error");
        if (input) input.disabled = false;
      });
  }

  var REC_URL = "/api/sigrid/recursos";
  var _recCache = null;

  // F-035 (R5): recursos activos, una sola peticion por pagina; el filtro
  // por empresa se hace en cliente.
  function fetchRecursos() {
    if (_recCache) return Promise.resolve(_recCache);
    return fetch(REC_URL, { headers: { Accept: "application/json" } })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        _recCache = (data && data.ok && data.items) ? data.items : [];
        return _recCache;
      }).catch(function () { _recCache = []; return _recCache; });
  }

  function recLabel(r) {
    return (r.codigo ? r.codigo + " · " : "") + (r.nombre || "")
      + empresaSufijo(r);
  }

  function wireEmpleadoCombo(wrap) {
    var input = wrap.querySelector(".combo-input");
    var panel = wrap.querySelector(".combo-panel");
    if (!input || !panel) return;
    var shown = [];
    var activeIdx = -1;
    var repos = null;

    function place() {
      var r = input.getBoundingClientRect();
      panel.style.top = (r.bottom + 4) + "px";
      panel.style.left = r.left + "px";
      panel.style.minWidth = Math.max(r.width, 320) + "px";
      panel.style.maxWidth = "560px";
    }
    function close() {
      panel.hidden = true; activeIdx = -1;
      if (repos) {
        window.removeEventListener("scroll", repos, true);
        window.removeEventListener("resize", repos);
        repos = null;
      }
    }
    function render() {
      panel.innerHTML = "";
      if (!shown.length) {
        var d = document.createElement("div");
        d.className = "combo-msg";
        d.textContent = _recCache === null ? "Cargando recursos…" : "Sin coincidencias";
        panel.appendChild(d);
      } else {
        shown.forEach(function (e, i) {
          var it = document.createElement("div");
          it.className = "combo-item" + (i === activeIdx ? " active" : "");
          it.innerHTML = _esc(recLabel(e)) + dniHtml(e);
          it.addEventListener("mousedown", function (ev) {
            ev.preventDefault(); _empReasignar(wrap, e.ide, recLabel(e));
          });
          panel.appendChild(it);
        });
      }
      panel.hidden = false; place();
      if (!repos) {
        repos = function (ev) {
          if (ev && ev.type === "scroll" && ev.target && panel.contains(ev.target)) return;
          close();
        };
        window.addEventListener("scroll", repos, true);
        window.addEventListener("resize", repos);
      }
    }
    function open() {
      fetchRecursos().then(function (recs) {
        var tokens = _norm(input.value).split(/\s+/).filter(Boolean);
        // R20: en el detalle de obra, solo los de la empresa de la obra.
        var empObra = wrap.getAttribute("data-empresa");
        shown = recs.filter(function (e) {
          if (empObra && String(e.empresa) !== empObra) return false;
          if (!tokens.length) return true;
          var hay = _norm(recLabel(e) + " " + (e.dni || ""));
          return tokens.every(function (t) { return hay.indexOf(t) !== -1; });
        }).slice(0, 100);
        activeIdx = -1;
        render();
      });
    }

    input.addEventListener("focus", function () { input.select(); open(); });
    input.addEventListener("click", open);
    input.addEventListener("input", open);
    input.addEventListener("keydown", function (e) {
      if (panel.hidden) { if (e.key === "ArrowDown" || e.key === "Enter") open(); return; }
      if (e.key === "ArrowDown") { e.preventDefault(); activeIdx = Math.min(activeIdx + 1, shown.length - 1); render(); }
      else if (e.key === "ArrowUp") { e.preventDefault(); activeIdx = Math.max(activeIdx - 1, 0); render(); }
      else if (e.key === "Enter") {
        e.preventDefault();
        if (activeIdx >= 0 && shown[activeIdx]) _empReasignar(wrap, shown[activeIdx].ide, recLabel(shown[activeIdx]));
      } else if (e.key === "Escape") { close(); }
    });
    input.addEventListener("blur", function () { setTimeout(close, 150); });
  }

  function wireNameEditToggles() {
    document.querySelectorAll(".name-edit-toggle").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var cell = btn.closest("td") || btn.parentElement;
        var combo = cell ? cell.querySelector(".combo-emp") : null;
        if (!combo) return;
        combo.classList.toggle("combo-emp-hidden");
        if (!combo.classList.contains("combo-emp-hidden")) {
          var inp = combo.querySelector(".combo-input");
          if (inp) inp.focus();
        }
      });
    });
  }

  // ---------------------------------------------------------------- //
  // Modal de PDF del parte. Cualquier elemento con [data-parte-pdf]
  // (= document_id) lo abre; opcional [data-parte-title] para el titulo.
  // ---------------------------------------------------------------- //
  function openPdfModal(documentId, title) {
    var modal = document.getElementById("pdf-modal");
    if (!modal) return;
    var frame = document.getElementById("pdf-modal-frame");
    var open = document.getElementById("pdf-modal-open");
    var ttl = document.getElementById("pdf-modal-title");
    var loading = document.getElementById("pdf-modal-loading");
    var url = "/partes/" + encodeURIComponent(documentId) + "/preview";
    if (ttl) ttl.textContent = title || "Parte";
    if (open) open.href = url;
    if (loading) loading.style.display = "";
    if (frame) {
      frame.onload = function () { if (loading) loading.style.display = "none"; };
      frame.src = url;
    }
    modal.hidden = false;
    document.body.classList.add("modal-open");
  }

  function closePdfModal() {
    var modal = document.getElementById("pdf-modal");
    if (!modal) return;
    var frame = document.getElementById("pdf-modal-frame");
    modal.hidden = true;
    document.body.classList.remove("modal-open");
    if (frame) { frame.src = "about:blank"; }
  }

  // ---------------------------------------------------------------- //
  // F-084 (R25): contador de «Problemas» en la navegacion. Un fallo de
  // la peticion se traga: no se pinta nada y la pagina sigue.
  // ---------------------------------------------------------------- //
  function wireProblemasBadge() {
    var badge = document.getElementById("problemas-badge");
    if (!badge) return;
    fetch("/api/problemas/resumen", { headers: { Accept: "application/json" } })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        var total = (data && data.ok && data.total) || 0;
        if (total > 0) {
          badge.textContent = String(total);
          badge.title = total + " parte(s) con problemas";
          badge.hidden = false;
        }
      })
      .catch(function () { badge.hidden = true; });
  }

  // F-084 (R17-R22): «Recuperar» un parte sustituido desde /problemas.
  // Pide la fecha (la actual por defecto; vacia = sin cambio), confirma y
  // hace el POST; un 409 de choque lista los otros partes.
  function _isoADma(iso) {
    return iso && iso.length >= 10
      ? iso.slice(8, 10) + "/" + iso.slice(5, 7) + "/" + iso.slice(0, 4) : "";
  }

  function wireRecuperar() {
    document.body.addEventListener("click", function (e) {
      var btn = e.target.closest("[data-recuperar]");
      if (!btn) return;
      e.preventDefault();
      var docId = btn.getAttribute("data-recuperar");
      var actual = _isoADma(btn.getAttribute("data-fecha") || "");
      var fecha = window.prompt(
        "Fecha del parte (dd/mm/aaaa). Déjala como está si es correcta:", actual);
      if (fecha === null) return;
      fecha = fecha.trim();
      if (!window.confirm("¿Recuperar este parte" +
          (fecha && fecha !== actual ? " con fecha " + fecha : "") + "?")) return;
      var cuerpo = (fecha && fecha !== actual) ? { fecha: fecha } : {};
      btn.disabled = true;
      fetch("/api/partes/" + encodeURIComponent(docId) + "/recuperar", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(cuerpo),
      }).then(function (r) {
        return r.json().then(function (d) { return { ok: r.ok, d: d || {} }; });
      }).then(function (res) {
        if (!res.ok || !res.d.ok) {
          var texto = res.d.error || res.d.detail || "No se pudo recuperar.";
          (res.d.partes || []).forEach(function (p) {
            texto += "\n· " + _isoADma(p.fecha || "") + " · " + (p.obra || "") +
              " → /partes/" + p.id;
          });
          window.alert(texto);
          btn.disabled = false;
          return;
        }
        var msg = "Parte recuperado";
        if (res.d.recalculo === "fallo") {
          msg += ". Ojo: no se pudo pedir el recálculo de extras; vuelve a guardar la fecha.";
        }
        window.location.href = "/problemas?message=" + encodeURIComponent(msg);
      }).catch(function () {
        window.alert("No se pudo recuperar el parte.");
        btn.disabled = false;
      });
    });
  }

  function wirePdfModal() {
    var modal = document.getElementById("pdf-modal");
    if (!modal) return;
    // Disparadores en toda la pagina.
    document.body.addEventListener("click", function (e) {
      var trg = e.target.closest("[data-parte-pdf]");
      if (trg) {
        e.preventDefault();
        openPdfModal(trg.getAttribute("data-parte-pdf"), trg.getAttribute("data-parte-title"));
        return;
      }
      if (e.target.closest("[data-pdf-close]")) { e.preventDefault(); closePdfModal(); }
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && !modal.hidden) closePdfModal();
    });
  }

  // ---------------------------------------------------------------- //
  // DESHACER: widget global. Lee el historial del servidor (persiste
  // aunque cambies de pantalla) y deshace el ultimo cambio.
  // ---------------------------------------------------------------- //
  function _undoActionLabel(a) {
    return ({
      empleado: "Trabajador", registro_edit: "Horas",
      registro_hora: "Codigo hora", parte_fecha: "Fecha",
      parte_obra: "Obra", parte_recuperar: "Recuperar parte",
    })[a] || "Cambio";
  }

  function refreshUndo() {
    var widget = document.getElementById("undo-widget");
    if (!widget) return;
    fetch("/api/undo/list", { headers: { Accept: "application/json" } })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        var items = (data && data.items) || [];
        if (!items.length) { widget.hidden = true; return; }
        widget.hidden = false;
        var cnt = document.getElementById("undo-count");
        if (cnt) cnt.textContent = " (" + items.length + ")";
        var ul = document.getElementById("undo-list");
        if (ul) {
          ul.innerHTML = "";
          items.forEach(function (it, i) {
            var li = document.createElement("li");
            li.className = "undo-item" + (i === 0 ? " undo-next" : "");
            li.innerHTML = '<span class="undo-tag">' + _esc(_undoActionLabel(it.action)) +
              '</span> ' + _esc(it.description || "");
            ul.appendChild(li);
          });
        }
      }).catch(function () {});
  }

  // F-089 (R25): el aviso de «Deshacer». El de F-004 (R9) si hubo filas
  // omitidas y, si se separaron lineas que sv3 habia juntado, cuantas.
  // "" si no hay nada que avisar.
  function avisoDeshacer(res) {
    if (!res) return "";
    var separadas = Number(res.lineas_separadas) || 0;
    var cola = separadas > 0
      ? "(se separan " + separadas + " líneas juntadas)" : "";
    if (res.omitidos) {
      return res.omitidos + " fila(s) no se han deshecho: hoy estan "
        + "aprobadas o registradas en Sigrid." + (cola ? " " + cola : "");
    }
    return cola ? "Deshecho " + cola + "." : "";
  }

  function wireUndo() {
    var widget = document.getElementById("undo-widget");
    if (!widget) return;
    var btn = document.getElementById("undo-btn");
    var toggle = document.getElementById("undo-toggle");
    var panel = document.getElementById("undo-panel");
    if (btn) {
      btn.addEventListener("click", function () {
        btn.disabled = true;
        fetch("/api/undo", {
          method: "POST", headers: { Accept: "application/json" },
        }).then(function (r) { return r.json(); })
          .then(function (res) {
            var aviso = avisoDeshacer(res);   // F-004 R9, F-089 R25
            if (aviso) alert(aviso);
            if (res && res.recalculo === "fallo") {   // F-042 (R11)
              alert(estadoRecalculo("fallo")[0]);
            }
            if (res && res.ok) {
              window.location.reload();  // refleja el cambio revertido
            } else {
              btn.disabled = false;
              refreshUndo();
            }
          }).catch(function () { btn.disabled = false; });
      });
    }
    if (toggle && panel) {
      toggle.addEventListener("click", function () {
        panel.hidden = !panel.hidden;
        if (!panel.hidden) refreshUndo();
      });
    }
    refreshUndo();
  }

  function _postJSON(url) {
    return fetch(url, { method: "POST", headers: { Accept: "application/json" } })
      .then(function (r) {
        return r.json().catch(function () { return { ok: r.ok }; });
      })
      .catch(function () { return { ok: false }; });
  }

  function _bindClick(sel, handler) {
    document.querySelectorAll(sel).forEach(function (btn) {
      btn.addEventListener("click", function () { handler(btn); });
    });
  }

  // F-061 (R12): tras borrar líneas, ¿se retiró algún parte por quedarse
  // sin líneas vivas? Si estamos en su detalle, recargar daría 404: se va
  // a /partes. `respuestas` son los JSON de cada borrado (en bloque, N).
  function destinoTrasBorrar(respuestas, ruta) {
    var aviso = "El parte se ha quedado sin líneas y se ha retirado; " +
      "sus líneas siguen en la papelera.";
    var retirados = (respuestas || []).filter(function (d) {
      return d && d.parte_retirado;
    });
    if (!retirados.length) return { aviso: null, destino: null };
    var aqui = String(ruta || "").replace(/\/+$/, "");
    var enSuDetalle = retirados.some(function (d) {
      return aqui === "/partes/" + d.document_id;
    });
    return { aviso: aviso, destino: enSuDetalle ? "/partes" : null };
  }

  // Avisa y, si toca, navega a /partes. Devuelve false si quien llama
  // debe recargar como siempre.
  function _irTrasBorrar(respuestas) {
    var r = destinoTrasBorrar(respuestas, window.location.pathname);
    if (r.aviso) alert(r.aviso);
    if (!r.destino) return false;
    window.location.href = r.destino;
    return true;
  }

  function wireBorrado() {
    // Borrar LINEA (✕ en filas) -> soft delete -> papelera.
    _bindClick(".line-del", function (btn) {
      var row = btn.closest("[data-registro-id]");
      if (!row) return;
      var id = row.getAttribute("data-registro-id");
      if (!confirm("¿Mover esta línea a la papelera?")) return;
      btn.disabled = true;
      _postJSON("/api/registro/" + id + "/delete").then(function (d) {
        if (d && d.ok) { if (!_irTrasBorrar([d])) window.location.reload(); }
        else {
          btn.disabled = false;
          // F-004 R16: si el 409 es de congelacion, trae el motivo.
          alert((d && d.error) || "No se pudo borrar la línea.");
        }
      });
    });
    // Borrar OBRA completa (todos sus partes).
    _bindClick("[data-del-obra]", function (btn) {
      var key = btn.getAttribute("data-del-obra");
      var label = btn.getAttribute("data-label") || "esta obra";
      var partes = btn.getAttribute("data-partes");
      var msg = "¿Mover a la papelera TODOS los partes de «" + label + "»"
        + (partes ? " (" + partes + " partes)" : "") + "?";
      if (!confirm(msg)) return;
      btn.disabled = true;
      _postJSON("/api/obra/" + encodeURIComponent(key) + "/delete").then(function (d) {
        // F-004 R13: los partes congelados se omiten; hay que DECIRLO.
        if (d && d.congelados) {
          alert(d.congelados + " parte(s) no se han movido a la papelera: "
                + "estan aprobados o tienen lineas en Sigrid.");
        }
        if (d && d.ok) { window.location.href = "/obras"; return; }
        btn.disabled = false;
        if (!d || !d.congelados) alert("No se pudo borrar la obra.");
      });
    });
    // Borrar PERSONA completa (todas sus líneas).
    _bindClick("[data-del-worker]", function (btn) {
      var key = btn.getAttribute("data-del-worker");
      var label = btn.getAttribute("data-label") || "esta persona";
      if (!confirm("¿Mover a la papelera TODAS las líneas de «" + label + "»?")) return;
      btn.disabled = true;
      _postJSON("/api/trabajador/" + encodeURIComponent(key) + "/delete").then(function (d) {
        if (d && d.congelados) {   // F-004 R13
          alert(d.congelados + " linea(s) no se han movido a la papelera: "
                + "estan aprobadas o registradas en Sigrid.");
        }
        if (d && d.ok) { window.location.href = "/trabajadores"; return; }
        btn.disabled = false;
        if (!d || !d.congelados) alert("No se pudo borrar la persona.");
      });
    });
    // PAPELERA: restaurar / eliminar (documento y línea). Vaciar: wirePapelera.
    _bindClick("[data-restore-doc]", function (btn) {
      btn.disabled = true;
      _postJSON("/api/documento/" + btn.getAttribute("data-restore-doc") + "/restore")
        .then(function (d) {
          if (d && d.ok) { window.location.reload(); return; }
          btn.disabled = false;
          if (d && d.error) alert(d.error);   // F-061 R7
        });
    });
    _bindClick("[data-hard-doc]", function (btn) {
      var label = btn.getAttribute("data-label") || "este parte";
      if (!confirm("Eliminar DEFINITIVAMENTE " + label + "?\nNo se puede deshacer.")) return;
      btn.disabled = true;
      _postJSON("/api/documento/" + btn.getAttribute("data-hard-doc") + "/hard-delete")
        .then(function (d) {
          if (d && d.ok) { window.location.reload(); return; }
          btn.disabled = false;
          if (d && d.error) alert(d.error);   // F-004 R12/R16
        });
    });
    _bindClick("[data-restore-line]", function (btn) {
      btn.disabled = true;
      _postJSON("/api/registro/" + btn.getAttribute("data-restore-line") + "/restore")
        .then(function (d) {
          if (d && d.ok) { window.location.reload(); return; }
          btn.disabled = false;
          if (d && d.error) alert(d.error);   // F-061 R7
        });
    });
    _bindClick("[data-hard-line]", function (btn) {
      var label = btn.getAttribute("data-label") || "esta línea";
      if (!confirm("Eliminar DEFINITIVAMENTE " + label + "?\nNo se puede deshacer.")) return;
      btn.disabled = true;
      _postJSON("/api/registro/" + btn.getAttribute("data-hard-line") + "/hard-delete")
        .then(function (d) {
          if (d && d.ok) { window.location.reload(); return; }
          btn.disabled = false;
          if (d && d.error) alert(d.error);   // F-004 R12/R16
        });
    });
  }

  // F-091 (R13, R16): las filas que la papelera pintó, con su firma
  // (`data-borrado`). Es exactamente lo que «Vaciar» manda al servidor.
  function itemsPapelera(raiz) {
    var partes = [], lineas = [], lineasDePartes = 0;
    raiz.querySelectorAll("tr[data-document-id]").forEach(function (tr) {
      partes.push({ id: tr.getAttribute("data-document-id"),
                    borrado: tr.getAttribute("data-borrado") });
      lineasDePartes += parseInt(tr.getAttribute("data-num-lineas"), 10) || 0;
    });
    raiz.querySelectorAll("tr[data-registro-id]").forEach(function (tr) {
      lineas.push({ id: parseInt(tr.getAttribute("data-registro-id"), 10),
                    borrado: tr.getAttribute("data-borrado") });
    });
    return { partes: partes, lineas: lineas, lineasDePartes: lineasDePartes };
  }

  // F-091 (R14): el aviso antes de vaciar, con lo que se va a borrar y con
  // qué filtros. `filtrosTexto` vacío = sin filtros.
  function avisoVaciarPapelera(items, filtrosTexto) {
    return [
      filtrosTexto ? "¿Vaciar lo filtrado?" : "¿Vaciar la papelera?",
      "Se eliminarán DEFINITIVAMENTE:",
      "· " + items.partes.length + " parte(s) (con " + items.lineasDePartes
        + " línea(s) en total)",
      "· " + items.lineas.length + " línea(s) suelta(s)",
      filtrosTexto ? "Filtros: " + filtrosTexto
                   : "Sin filtros: todo lo que ves en la papelera",
      "Lo que siga en Sigrid o en dedicación se queda.",
      "Lo que entre en la papelera después de cargar esta página no se borra.",
      "No se puede deshacer."
    ].join("\n");
  }

  // F-091 (R17): lo borrado, lo omitido por vivir fuera y lo desfasado.
  function resultadoVaciarPapelera(d) {
    var n = function (v) { return Number(v) || 0; };
    var texto = "Borrados: " + n(d.documentos) + " parte(s) y "
      + n(d.registros) + " línea(s) suelta(s)";
    if (n(d.partes_borrados)) {
      texto += ", y " + n(d.partes_borrados)
        + " parte(s) retirado(s) sin filas";
    }
    texto += ".";
    if (n(d.omitidos)) {   // F-004 R12, F-019 R16
      texto += "\n" + n(d.omitidos) + " elemento(s) siguen en la papelera: "
        + "están en Sigrid o en dedicación.";
    }
    if (n(d.desfasados)) {
      texto += "\n" + n(d.desfasados) + " elementos ya no estaban en la "
        + "papelera o cambiaron desde que cargaste la página: no se han "
        + "tocado.";
    }
    return texto;
  }

  // F-091: los filtros de la papelera (R10) y «Vaciar» de lo visible
  // (R14-R18). UNA petición con las filas pintadas y los filtros.
  function wirePapelera() {
    var form = document.querySelector("[data-papelera-filtros]");
    if (form) {
      form.querySelectorAll("select, input[type=date]").forEach(function (el) {
        el.addEventListener("change", function () { form.submit(); });
      });
    }
    var vaciar = document.getElementById("papelera-vaciar");
    if (!vaciar || vaciar.disabled) return;   // R12: por encima del tope
    vaciar.addEventListener("click", function () {
      var raiz = document.querySelector("[data-papelera]") || document;
      var items = itemsPapelera(raiz);
      var texto = vaciar.getAttribute("data-filtros-texto") || "";
      if (!confirm(avisoVaciarPapelera(items, texto))) return;   // R15
      var filtros = {};
      try {
        filtros = JSON.parse(vaciar.getAttribute("data-filtros") || "{}") || {};
      } catch (e) {
        filtros = {};
      }
      var fallo = "No se pudo vaciar: recarga y vuelve a intentarlo";
      vaciar.disabled = true;
      fetch("/api/papelera/vaciar", {
        method: "POST",
        headers: { "Content-Type": "application/json",
                   Accept: "application/json" },
        body: JSON.stringify({ partes: items.partes, lineas: items.lineas,
                               filtros: filtros })
      }).then(function (r) {
        return r.json().then(function (d) { return d || {}; },
                             function () { return {}; });
      }).then(function (d) {
        if (d.ok) {   // R17
          alert(resultadoVaciarPapelera(d));
          window.location.reload();
          return;
        }
        vaciar.disabled = false;   // R18
        alert(typeof d.error === "string" && d.error ? d.error : fallo);
      }).catch(function () {
        vaciar.disabled = false;
        alert(fallo);
      });
    });
  }

  // ----- Crear parte (calendario + combos) ----- //
  function _comboSimple(rootId, inputId, panelId, url, render, onPick,
                        filtro) {
    var input = document.getElementById(inputId);
    var panel = document.getElementById(panelId);
    if (!input || !panel) return;
    var cache = null;
    function load() {
      if (cache) return Promise.resolve(cache);
      return fetch(url, { headers: { Accept: "application/json" } })
        .then(function (r) { return r.json(); })
        .then(function (d) { cache = (d && d.items) || []; return cache; })
        .catch(function () { cache = []; return cache; });
    }
    function norm(s) { return (s || "").toString().toLowerCase(); }
    function show(items) {
      panel.innerHTML = "";
      if (!items.length) { panel.hidden = true; return; }
      items.slice(0, 15).forEach(function (it) {
        var row = document.createElement("div");
        row.className = "combo-option";
        row.textContent = render(it);
        row.addEventListener("mousedown", function (ev) {
          ev.preventDefault();
          onPick(it);
          input.value = render(it);
          panel.hidden = true;
        });
        panel.appendChild(row);
      });
      panel.hidden = false;
    }
    input.addEventListener("input", function () {
      var q = norm(input.value);
      if (q.length < 1) { panel.hidden = true; return; }
      load().then(function (items) {
        show(items.filter(function (it) {
          if (filtro && !filtro(it)) return false;   // F-023 (R41)
          return norm(render(it)).indexOf(q) !== -1
            || norm(it.dni).indexOf(q) !== -1
            || norm(it.codigo).indexOf(q) !== -1;
        }));
      });
    });
    input.addEventListener("focus", function () {
      if (input.value) input.dispatchEvent(new Event("input"));
    });
    document.addEventListener("click", function (ev) {
      if (!panel.hidden && !document.getElementById(rootId).contains(ev.target)) {
        panel.hidden = true;
      }
    });
  }

  function _partidaCombo(prefix, getObraIde) {
    var input = document.getElementById(prefix + "-input");
    var panel = document.getElementById(prefix + "-panel");
    var rootSel = prefix + "-combo";
    if (!input || !panel) return { reload: function () {}, clear: function () {} };
    var items = [];
    function setHidden(p) {
      document.getElementById(prefix + "-ide").value = p && p.ide != null ? p.ide : "";
      document.getElementById(prefix + "-cod").value = p ? (p.cod || "") : "";
      document.getElementById(prefix + "-res").value = p ? (p.res || "") : "";
      document.getElementById(prefix + "-capitulo").value = p ? (p.capitulo || "") : "";
    }
    function label(p) {
      return "[" + (p.capitulo || "?") + "] " + (p.cod ? p.cod + " · " : "") + (p.res || "");
    }
    var capFilter = "";           // "" = todas | "CD" | "CI"
    function filtrados() {
      var q = input.value.toLowerCase();
      return items.filter(function (p) {
        if (capFilter && (p.capitulo || "") !== capFilter) return false;
        return !q || label(p).toLowerCase().indexOf(q) !== -1;
      });
    }
    function chipsRow() {
      var bar = document.createElement("div");
      bar.className = "combo-chips";
      [["", "Todas"], ["CD", "CD"], ["CI", "CI"]].forEach(function (c) {
        var b = document.createElement("button");
        b.type = "button";
        b.className = "chip" + (capFilter === c[0] ? " on" : "");
        b.textContent = c[1];
        b.addEventListener("mousedown", function (ev) {
          ev.preventDefault(); capFilter = c[0]; show(filtrados());
        });
        bar.appendChild(b);
      });
      return bar;
    }
    function show(list) {
      panel.innerHTML = "";
      panel.appendChild(chipsRow());
      if (!list.length) {
        var v = document.createElement("div");
        v.className = "combo-empty";
        v.textContent = "Sin partidas con ese filtro";
        panel.appendChild(v); panel.hidden = false; return;
      }
      list.slice(0, 40).forEach(function (p) {
        var row = document.createElement("div");
        row.className = "combo-option";
        row.textContent = label(p);
        row.addEventListener("mousedown", function (ev) {
          ev.preventDefault(); setHidden(p); input.value = label(p); panel.hidden = true;
        });
        panel.appendChild(row);
      });
      panel.hidden = false;
    }
    input.addEventListener("input", function () { show(filtrados()); });
    input.addEventListener("focus", function () {
      if (!input.disabled) show(filtrados());
    });
    document.addEventListener("click", function (ev) {
      var root = document.getElementById(rootSel);
      if (!panel.hidden && root && !root.contains(ev.target)) panel.hidden = true;
    });
    function clear() { setHidden(null); input.value = ""; }
    function reload() {
      clear();
      var obra = getObraIde();
      if (!obra) {
        items = []; input.disabled = true;
        input.placeholder = "Selecciona obra primero…";
        return;
      }
      input.disabled = true; input.placeholder = "Cargando partidas…";
      fetch("/api/sigrid/partidas?obra_ide=" + encodeURIComponent(obra),
        { headers: { Accept: "application/json" } })
        .then(function (r) { return r.json(); })
        .then(function (d) {
          items = (d && d.items) || [];
          input.disabled = false;
          input.placeholder = items.length
            ? ("Buscar partida… (" + items.length + ")")
            : "Esta obra no tiene partidas";
        })
        .catch(function () {
          items = []; input.disabled = false; input.placeholder = "Error al cargar partidas";
        });
    }
    return { reload: reload, clear: clear };
  }

  // F-050 (R20): el «Ver» de «Nuevo parte» lleva a la clave que tendran las
  // lineas creadas: `rec-` si se eligio recurso, `emp-` si solo ficha.
  function verHrefNuevoParte(reside, emp) {
    if (reside) return "/trabajadores/rec-" + reside;
    if (emp) return "/trabajadores/emp-" + emp;
    return "/partes";
  }

  /* Incidencia y horas son EXCLUYENTES (F-003; F-086 R13 la comparten
     «Nuevo parte» y «Añadir línea de parte»): elegir una incidencia pone
     las horas a 0 y las bloquea; con horas distintas de 0, la incidencia
     se bloquea. `alCambiar` se llama tras cada cambio. */
  function wireIncidencia(inc, ord, ext, alCambiar) {
    if (!inc || !ord || !ext) return;
    function sync() {
      if (inc.value) {
        // Incidencia elegida: las horas se anulan y bloquean.
        ord.value = 0; ext.value = 0;
        ord.disabled = true; ext.disabled = true;
      } else {
        ord.disabled = false; ext.disabled = false;
      }
      // Horas con valor: la incidencia se bloquea.
      var hayHoras = (parseFloat(ord.value) || 0) !== 0
        || (parseFloat(ext.value) || 0) !== 0;
      inc.disabled = !inc.value && hayHoras;
      alCambiar();
    }
    inc.addEventListener("change", sync);
    ord.addEventListener("input", sync);
    ext.addEventListener("input", sync);
    sync();
  }

  function wireNuevoParte() {
    var grid = document.getElementById("cal-grid");
    if (!grid) return;
    var root = document.querySelector(".nuevo-grid");
    var selected = {};            // iso -> true
    var rangeStart = null;
    var cur = new Date(root.getAttribute("data-hoy") + "T00:00:00");
    var y = cur.getFullYear(), m = cur.getMonth();
    var MESES = ["Enero","Febrero","Marzo","Abril","Mayo","Junio","Julio",
      "Agosto","Septiembre","Octubre","Noviembre","Diciembre"];
    var DOW = ["L","M","X","J","V","S","D"];

    function iso(yy, mm, dd) {
      return yy + "-" + ("0" + (mm + 1)).slice(-2) + "-" + ("0" + dd).slice(-2);
    }
    function countSel() { return Object.keys(selected).length; }

    // ---- Calendario laboral (F-003, R17): festivos y domingos ----
    // Se pide a /api/calendario el mes visible, con el DNI del trabajador
    // elegido si lo hay. Sirve para MARCAR los dias, no para prohibirlos:
    // trabajar en festivo es legitimo, lo que no vale es hacerlo sin darse
    // cuenta.
    var calDias = {};        // iso -> {festivo, fin_de_semana, festivo_nombre}
    var calFiable = true;
    var calPedido = "";      // clave de la ultima peticion lanzada

    function calDniActual() {
      var el = document.getElementById("emp-dni");
      return (el && el.value) || "";
    }
    function calAviso() {
      var box = document.getElementById("cal-aviso");
      if (!box) return;
      box.hidden = calFiable;
    }
    function cargarCalendario() {
      var desde = iso(y, m, 1);
      var hasta = iso(y, m, new Date(y, m + 1, 0).getDate());
      var dni = calDniActual();
      var clave = desde + "|" + dni;
      if (clave === calPedido) return;
      calPedido = clave;
      var url = "/api/calendario?desde=" + desde + "&hasta=" + hasta
        + (dni ? "&dni=" + encodeURIComponent(dni) : "");
      fetch(url, { headers: { Accept: "application/json" } })
        .then(function (r) { return r.json(); })
        .then(function (d) {
          if (!d || !d.ok) return;
          calFiable = d.fiable !== false;
          (d.data || []).forEach(function (x) { calDias[x.fecha] = x; });
          calAviso();
          renderCal();
        })
        .catch(function () {
          // El calendario es una AYUDA: si no se puede pintar, el alta
          // sigue funcionando igual que antes de F-003.
          calPedido = "";
        });
    }
    function esDomingo(isoStr) {
      var info = calDias[isoStr];
      if (info) return !!info.fin_de_semana
        && new Date(isoStr + "T00:00:00").getDay() === 0;
      return new Date(isoStr + "T00:00:00").getDay() === 0;
    }
    function esFestivo(isoStr) {
      var info = calDias[isoStr];
      return !!(info && info.festivo);
    }
    function diasDelicados() {
      return Object.keys(selected).filter(function (k) {
        return esFestivo(k) || esDomingo(k);
      }).sort();
    }

    function renderChips() {
      var box = document.getElementById("dias-chips");
      var keys = Object.keys(selected).sort();
      document.getElementById("dias-count").textContent = keys.length;
      box.innerHTML = "";
      keys.forEach(function (k) {
        var c = document.createElement("span");
        c.className = "dia-chip";
        c.textContent = k.slice(8) + "/" + k.slice(5, 7);
        var x = document.createElement("button");
        x.type = "button"; x.textContent = "×"; x.title = "Quitar día";
        x.addEventListener("click", function () { delete selected[k]; renderCal(); });
        c.appendChild(x); box.appendChild(c);
      });
      updateBtn();
    }
    function updateBtn() {
      var obraOk = !!(document.getElementById("obra-ide").value
        || document.getElementById("obra-codigo").value);
      var empOk = !!document.getElementById("emp-nombre").value;
      // Horas e incidencia son EXCLUYENTES: hace falta una de las dos.
      var inc = document.getElementById("incidencia");
      var incVal = inc ? inc.value : "";
      var hayHoras = _hayHoras();
      document.getElementById("crear-btn").disabled =
        !(countSel() > 0 && obraOk && empOk && (hayHoras || incVal));
    }
    function _hayHoras() {
      var ord = parseFloat(document.getElementById("horas-ord").value) || 0;
      var ext = parseFloat(document.getElementById("horas-extra").value) || 0;
      return ord !== 0 || ext !== 0;
    }
    // F-086 (R13): la exclusion con las horas, compartida con el dialogo.
    wireIncidencia(document.getElementById("incidencia"),
                   document.getElementById("horas-ord"),
                   document.getElementById("horas-extra"), updateBtn);
    function clickDay(isoStr) {
      var mode = (document.querySelector("input[name=cal-mode]:checked") || {}).value;
      if (mode === "rango") {
        if (!rangeStart) { rangeStart = isoStr; selected[isoStr] = true; }
        else {
          var a = rangeStart < isoStr ? rangeStart : isoStr;
          var b = rangeStart < isoStr ? isoStr : rangeStart;
          var d = new Date(a + "T00:00:00"), end = new Date(b + "T00:00:00");
          while (d <= end) {
            selected[iso(d.getFullYear(), d.getMonth(), d.getDate())] = true;
            d.setDate(d.getDate() + 1);
          }
          rangeStart = null;
        }
      } else {
        if (selected[isoStr]) delete selected[isoStr]; else selected[isoStr] = true;
      }
      renderCal();
    }
    function renderCal() {
      document.getElementById("cal-title").textContent = MESES[m] + " " + y;
      grid.innerHTML = "";
      DOW.forEach(function (d) {
        var h = document.createElement("div"); h.className = "cal-dow"; h.textContent = d;
        grid.appendChild(h);
      });
      var first = new Date(y, m, 1);
      var lead = (first.getDay() + 6) % 7;   // lunes=0
      for (var i = 0; i < lead; i++) {
        grid.appendChild(document.createElement("div"));
      }
      var days = new Date(y, m + 1, 0).getDate();
      for (var dd = 1; dd <= days; dd++) {
        var isoStr = iso(y, m, dd);
        var cell = document.createElement("button");
        cell.type = "button"; cell.className = "cal-day"; cell.textContent = dd;
        if (selected[isoStr]) cell.classList.add("sel");
        if (rangeStart === isoStr) cell.classList.add("range-start");
        if (esFestivo(isoStr)) {
          cell.classList.add("cal-day-fest");
          var info = calDias[isoStr];
          cell.title = (info && info.festivo_nombre) || "Festivo";
        } else if (esDomingo(isoStr)) {
          cell.classList.add("cal-day-dom");
          cell.title = "Domingo";
        }
        (function (s) {
          cell.addEventListener("click", function () { clickDay(s); });
        })(isoStr);
        grid.appendChild(cell);
      }
      renderChips();
    }

    document.getElementById("cal-prev").addEventListener("click", function () {
      m--; if (m < 0) { m = 11; y--; } renderCal(); cargarCalendario();
    });
    document.getElementById("cal-next").addEventListener("click", function () {
      m++; if (m > 11) { m = 0; y++; } renderCal(); cargarCalendario();
    });
    document.getElementById("cal-clear").addEventListener("click", function () {
      selected = {}; rangeStart = null; renderCal();
    });
    document.querySelectorAll("input[name=cal-mode]").forEach(function (r) {
      r.addEventListener("change", function () { rangeStart = null; renderCal(); });
    });

    var partidaC = _partidaCombo("partida", function () {
      return document.getElementById("obra-ide").value;
    });

    // F-023 (R41) / F-035 (R17, R18): la empresa del selector filtra los
    // recursos; con obra con empresa, la toma y se bloquea (DA1).
    var selEmpresa = document.getElementById("emp-empresa");
    var empEmpresa = null;
    function vaciarTrabajador() {
      ["emp-ide", "emp-codigo", "emp-nombre", "emp-dni", "emp-reside",
       "emp-input"].forEach(function (id) {
        document.getElementById(id).value = "";
      });
      empEmpresa = null;
    }
    function trabajadorDeOtraEmpresa() {
      // El recurso elegido es de otra empresa: se descarta (logica F-023).
      var emp = empresaDeSelect(selEmpresa);
      if (empEmpresa != null && emp != null && empEmpresa !== emp) {
        vaciarTrabajador();
      }
      updateBtn();
    }
    if (selEmpresa) selEmpresa.addEventListener("change", trabajadorDeOtraEmpresa);
    // F-072 (R35): la partida de la entrada elegida (null = obra normal).
    var obraEntradaPartida = null;
    _comboSimple("obra-combo", "obra-input", "obra-panel", "/api/sigrid/obras",
      obraLabel,
      function (o) {
        obraEntradaPartida = o.partida_ide != null ? o.partida_ide : null;
        document.getElementById("obra-ide").value = o.ide != null ? o.ide : "";
        document.getElementById("obra-codigo").value = o.codigo || "";
        document.getElementById("obra-nombre").value = o.nombre || "";
        fijarEmpresa(selEmpresa, o.empresa != null ? o.empresa : null);
        trabajadorDeOtraEmpresa();
        partidaC.reload();
      });
    _comboSimple("emp-combo", "emp-input", "emp-panel", "/api/sigrid/recursos",
      function (r) {
        return recLabel(r) + dniSufijo(r);
      },
      function (r) {
        // R19: se guardan los empleado_* de la asignacion del servidor
        // (ficha si la hay; si no, el recurso) y su `reside`.
        var g = r.guardar || {};
        empEmpresa = r.empresa != null ? r.empresa : null;
        document.getElementById("emp-ide").value =
          g.empleado_ide != null ? g.empleado_ide : "";
        document.getElementById("emp-codigo").value = g.empleado_codigo || "";
        document.getElementById("emp-nombre").value = g.empleado_nombre || "";
        document.getElementById("emp-dni").value = g.empleado_dni || "";
        document.getElementById("emp-reside").value =
          g.empleado_reside != null ? g.empleado_reside : "";
        // Categoria: viene del trabajador en Sigrid (campo bloqueado).
        document.getElementById("categoria").value = r.categoria || "";
        // Sugerir la jornada por defecto del trabajador (editable).
        if (r.jornada_sugerida != null) {
          document.getElementById("horas-ord").value = r.jornada_sugerida;
        }
        // Su calendario puede tener festivos distintos (F-003).
        calDias = {}; calPedido = ""; cargarCalendario();
        updateBtn();
      }, deLaEmpresaDe(selEmpresa));

    document.getElementById("crear-btn").addEventListener("click", function () {
      var btn = this;
      var dias = Object.keys(selected).sort();
      // R17: aviso NO bloqueante. Registrar horas en festivo o domingo es
      // legitimo (y frecuente en obra); lo que no puede pasar es hacerlo
      // sin enterarse por haber pintado un rango de un tiron.
      var raros = diasDelicados();
      if (raros.length) {
        var lista = raros.map(function (k) {
          return k.slice(8) + "/" + k.slice(5, 7);
        }).join(", ");
        var msg = raros.length + " día(s) son festivo/domingo (" + lista
          + ") — ¿continuar?";
        if (!window.confirm(msg)) return;
      }
      var incSel = (document.getElementById("incidencia") || {}).value || "";
      var payload = {
        obra_ide: document.getElementById("obra-ide").value || null,
        obra_codigo: document.getElementById("obra-codigo").value || null,
        obra_nombre: document.getElementById("obra-nombre").value || null,
        empleado_ide: document.getElementById("emp-ide").value || null,
        empleado_codigo: document.getElementById("emp-codigo").value || null,
        empleado_nombre: document.getElementById("emp-nombre").value || null,
        empleado_dni: document.getElementById("emp-dni").value || null,
        empleado_reside: document.getElementById("emp-reside").value || null,
        categoria: document.getElementById("categoria").value || null,
        dias: dias,
        horas_ordinaria: incSel ? 0
          : (document.getElementById("horas-ord").value || 0),
        horas_extra: incSel ? 0
          : (document.getElementById("horas-extra").value || 0),
        incidencia_codigo: incSel || null,
        partida_ide: obraEntradaPartida != null ? obraEntradaPartida
          : (document.getElementById("partida-ide").value || null),
        partida_cod: document.getElementById("partida-cod").value || null,
        partida_res: document.getElementById("partida-res").value || null,
        partida_capitulo: document.getElementById("partida-capitulo").value || null
      };
      var st = document.getElementById("crear-status");
      btn.disabled = true; st.hidden = false; st.className = "form-status";
      st.textContent = "Creando…";
      fetch("/api/partes/nuevo", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(payload)
      }).then(function (r) { return r.json(); }).then(function (d) {
        if (d && d.ok) {
          st.className = "form-status ok";
          var verHref = verHrefNuevoParte(document.getElementById("emp-reside").value,
                                          document.getElementById("emp-ide").value);
          st.innerHTML = "Creado: " + d.lineas + " línea(s) en "
            + dias.length + " día(s). "
            + '<a href="' + verHref + '">Ver</a> · listo para otro parte.';
          // Nos quedamos AQUI: mismos datos (obra, trabajador, partida,
          // horas/incidencia) y solo se vacian los DIAS, para encadenar
          // la creacion de mas partes sin volver a rellenar.
          Object.keys(selected).forEach(function (k) { delete selected[k]; });
          rangeStart = null;
          renderCal();
          updateBtn();
          btn.disabled = true;   // hasta elegir nuevos dias
        } else {
          st.className = "form-status error";
          st.textContent = (d && d.error) || "No se pudo crear el parte.";
          btn.disabled = false;
        }
      }).catch(function () {
        st.className = "form-status error";
        st.textContent = "Error de red al crear el parte.";
        btn.disabled = false;
      });
    });

    renderCal();
    cargarCalendario();
  }

  function wireAddLine() {
    var modal = document.getElementById("addline-modal");
    if (!modal) return;
    var g = function (id) { return document.getElementById(id); };

    function setLock(prefix, locked, label, vals) {
      var lockEl = g("addline-" + prefix + "-locked");
      var combo = g("addline-" + prefix + "-combo");
      if (locked) {
        lockEl.textContent = label || "";
        lockEl.hidden = false;
        combo.hidden = true;
      } else {
        lockEl.hidden = true;
        combo.hidden = false;
        g("addline-" + prefix + "-input").value = "";
      }
      g("addline-" + prefix + "-ide").value = (vals && vals.ide) || "";
      g("addline-" + prefix + "-codigo").value = (vals && vals.codigo) || "";
      g("addline-" + prefix + "-nombre").value = (vals && vals.nombre) || "";
      if (prefix === "emp") {
        g("addline-emp-dni").value = (vals && vals.dni) || "";
        // F-050 (R19): el recurso del trabajador fijado por la pagina.
        g("addline-emp-reside").value = (vals && vals.reside) || "";
        // Con el trabajador fijado por la pagina, el selector de empresa
        // no aplica (F-035).
        g("addline-empresa-field").hidden = !!locked;
      }
    }

    function todayISO() {
      var d = new Date();
      return d.getFullYear() + "-" + ("0" + (d.getMonth() + 1)).slice(-2)
        + "-" + ("0" + d.getDate()).slice(-2);
    }

    var partidaC = _partidaCombo("addline-partida", function () {
      return g("addline-obra-ide").value;
    });
    // F-023 (R41) / F-035 (R18): empresa de la obra del alta (la fijada por
    // el parte o la elegida en el combo): el selector la toma y se bloquea
    // (DA1); sin obra, libre y en «Todas».
    var selAddEmpresa = g("addline-empresa");
    var addlineEmpEmpresa = null;
    function addlineOtraEmpresa() {
      var emp = empresaDeSelect(selAddEmpresa);
      if (addlineEmpEmpresa != null && emp != null
          && addlineEmpEmpresa !== emp && !g("addline-emp-combo").hidden) {
        ["addline-emp-ide", "addline-emp-codigo", "addline-emp-nombre",
         "addline-emp-dni", "addline-emp-reside", "addline-emp-input"]
          .forEach(function (id) { g(id).value = ""; });
        addlineEmpEmpresa = null;
      }
    }
    selAddEmpresa.addEventListener("change", addlineOtraEmpresa);

    function open(btn) {
      var d = btn.dataset;
      var obraLocked = !!(d.obraCodigo || d.obraIde);
      selAddEmpresa.disabled = false;
      selAddEmpresa.value = "";
      addlineEmpEmpresa = null;
      if (obraLocked && d.obraIde) {
        fetchObras().then(function (obras) {
          var o = obras.filter(function (x) {
            return String(x.ide) === String(d.obraIde);
          })[0];
          fijarEmpresa(selAddEmpresa,
            (o && o.empresa != null) ? o.empresa : null);
        });
      }
      setLock("obra", obraLocked, d.obraLabel, obraLocked
        ? { ide: d.obraIde, codigo: d.obraCodigo, nombre: d.obraNombre } : null);
      var empLocked = !!d.empNombre;
      setLock("emp", empLocked, d.empLabel, empLocked
        ? { ide: d.empIde, codigo: d.empCodigo, nombre: d.empNombre, dni: d.empDni,
            reside: d.empReside } : null);
      g("addline-categoria").value = d.categoria || "";
      g("addline-fecha").value = d.fecha || todayISO();
      g("addline-ord").value = "8";
      g("addline-extra").value = "0";
      // F-086 (R13): sin incidencia al abrir; `change` reaplica la regla.
      g("addline-incidencia").value = "";
      g("addline-incidencia").dispatchEvent(new Event("change"));
      partidaC.reload();
      var st = g("addline-status"); st.hidden = true; st.textContent = "";
      g("addline-submit").disabled = false;
      modal.hidden = false;
      document.body.classList.add("modal-open");
    }
    function close() {
      modal.hidden = true;
      document.body.classList.remove("modal-open");
    }

    // Combos del modal (una sola vez).
    // F-072 (R35): la partida de la entrada elegida (null = obra normal).
    var addlineEntradaPartida = null;
    _comboSimple("addline-obra-combo", "addline-obra-input", "addline-obra-panel",
      "/api/sigrid/obras",
      obraLabel,
      function (o) {
        addlineEntradaPartida = o.partida_ide != null ? o.partida_ide : null;
        g("addline-obra-ide").value = o.ide != null ? o.ide : "";
        g("addline-obra-codigo").value = o.codigo || "";
        g("addline-obra-nombre").value = o.nombre || "";
        fijarEmpresa(selAddEmpresa, o.empresa != null ? o.empresa : null);
        addlineOtraEmpresa();
        partidaC.reload();
      });
    _comboSimple("addline-emp-combo", "addline-emp-input", "addline-emp-panel",
      "/api/sigrid/recursos",
      function (r) {
        return recLabel(r) + dniSufijo(r);
      },
      function (r) {
        // F-035 (R19): los empleado_* de la asignacion y el `reside`.
        var gu = r.guardar || {};
        addlineEmpEmpresa = r.empresa != null ? r.empresa : null;
        g("addline-emp-ide").value =
          gu.empleado_ide != null ? gu.empleado_ide : "";
        g("addline-emp-codigo").value = gu.empleado_codigo || "";
        g("addline-emp-nombre").value = gu.empleado_nombre || "";
        g("addline-emp-dni").value = gu.empleado_dni || "";
        g("addline-emp-reside").value =
          gu.empleado_reside != null ? gu.empleado_reside : "";
        g("addline-categoria").value = r.categoria || "";
        if (r.jornada_sugerida != null) {
          g("addline-ord").value = r.jornada_sugerida;
        }
      }, deLaEmpresaDe(selAddEmpresa));
    // F-086 (R13): incidencia y horas excluyentes, como en «Nuevo parte».
    wireIncidencia(g("addline-incidencia"), g("addline-ord"),
                   g("addline-extra"), function () {});
    _bindClick("[data-add-line]", function (btn) { open(btn); });
    g("addline-close").addEventListener("click", close);
    g("addline-cancel").addEventListener("click", close);
    modal.addEventListener("click", function (ev) { if (ev.target === modal) close(); });

    g("addline-submit").addEventListener("click", function () {
      var st = g("addline-status");
      var fecha = g("addline-fecha").value;
      var obra = g("addline-obra-codigo").value || g("addline-obra-ide").value;
      var emp = g("addline-emp-nombre").value;
      if (!obra) { st.hidden = false; st.className = "form-status error"; st.textContent = "Falta la obra."; return; }
      if (!emp) { st.hidden = false; st.className = "form-status error"; st.textContent = "Falta el trabajador."; return; }
      if (!fecha) { st.hidden = false; st.className = "form-status error"; st.textContent = "Falta la fecha."; return; }
      var payload = {
        obra_ide: g("addline-obra-ide").value || null,
        obra_codigo: g("addline-obra-codigo").value || null,
        obra_nombre: g("addline-obra-nombre").value || null,
        empleado_ide: g("addline-emp-ide").value || null,
        empleado_codigo: g("addline-emp-codigo").value || null,
        empleado_nombre: g("addline-emp-nombre").value || null,
        empleado_dni: g("addline-emp-dni").value || null,
        empleado_reside: g("addline-emp-reside").value || null,   // F-035 (R19)
        categoria: g("addline-categoria").value || null,
        dias: [fecha],
        horas_ordinaria: g("addline-ord").value || 0,
        horas_extra: g("addline-extra").value || 0,
        partida_ide: addlineEntradaPartida != null ? addlineEntradaPartida
          : (g("addline-partida-ide").value || null),
        partida_cod: g("addline-partida-cod").value || null,
        partida_res: g("addline-partida-res").value || null,
        partida_capitulo: g("addline-partida-capitulo").value || null
      };
      // F-086 (R14): con incidencia, su letra y horas 0 (el servidor
      // rechaza una incidencia con horas); sin ella, el cuerpo de siempre.
      var incidencia = g("addline-incidencia").value;
      if (incidencia) {
        payload.incidencia_codigo = incidencia;
        payload.horas_ordinaria = 0;
        payload.horas_extra = 0;
      }
      var btn = this; btn.disabled = true;
      st.hidden = false; st.className = "form-status"; st.textContent = "Añadiendo…";
      fetch("/api/partes/nuevo", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(payload)
      }).then(function (r) { return r.json(); }).then(function (res) {
        if (res && res.ok) {
          st.className = "form-status ok";
          st.textContent = "Añadida: " + res.lineas + " línea(s).";
          setTimeout(function () { window.location.reload(); }, 500);
        } else {
          st.className = "form-status error";
          st.textContent = (res && res.error) || "No se pudo añadir.";
          btn.disabled = false;
        }
      }).catch(function () {
        st.className = "form-status error";
        st.textContent = "Error de red.";
        btn.disabled = false;
      });
    });
  }

  // ---------------------------------------------------------------- //
  // Mover columnas (arrastrar cabecera) + redimensionar (arrastrar el
  // borde derecho). Funciona en cualquier tabla; persiste orden y anchos
  // por tabla en localStorage. Usa table-layout:fixed para que el ancho
  // sea fiable y, al ensanchar, la tabla crezca y aparezca scroll.
  // ---------------------------------------------------------------- //
  function _ctKey(table) {
    if (table.dataset.ctkey) return table.dataset.ctkey;
    var hr = table.querySelector("thead tr:first-child");
    var heads = hr
      ? Array.prototype.map.call(hr.children, function (th) {
          return (th.getAttribute("data-col-key") || th.textContent || "").trim();
        }).join("|")
      : "";
    var base = table.id || heads;
    var k = "ct:" + location.pathname.replace(/\/+$/, "") + ":" + base.slice(0, 140);
    table.dataset.ctkey = k;
    return k;
  }
  function _ctLoad(table) {
    try { return JSON.parse(localStorage.getItem(_ctKey(table)) || "{}") || {}; }
    catch (e) { return {}; }
  }
  function _ctSave(table, st) {
    try { localStorage.setItem(_ctKey(table), JSON.stringify(st)); } catch (e) {}
  }

  function wireColumnTools(table) {
    var headRow = table.querySelector("thead tr:first-child");
    var tbody = table.querySelector("tbody");
    if (!headRow || !tbody) return;
    var filterRow = table.querySelector("thead tr.filter-row");

    // 1) Clave estable por columna (texto limpio, ANTES de flechas/handles).
    Array.prototype.forEach.call(headRow.children, function (th, i) {
      if (!th.getAttribute("data-col-key")) {
        th.setAttribute("data-col-key", (th.textContent || "").trim() || ("col" + i));
      }
    });

    function moveInRow(row, from, to) {
      var cells = row.children;
      if (from >= cells.length || to >= cells.length || from === to) return;
      var cell = cells[from];
      if (to > from) row.insertBefore(cell, cells[to].nextSibling);
      else row.insertBefore(cell, cells[to]);
    }
    function moveColumn(from, to) {
      if (from === to) return;
      moveInRow(headRow, from, to);
      if (filterRow) moveInRow(filterRow, from, to);
      Array.prototype.forEach.call(tbody.rows, function (r) { moveInRow(r, from, to); });
    }
    function applyOrder(order) {
      order.forEach(function (key, target) {
        var curr = Array.prototype.slice.call(headRow.children);
        var from = curr.findIndex(function (th) {
          return th.getAttribute("data-col-key") === key;
        });
        if (from >= 0 && from !== target) moveColumn(from, target);
      });
    }

    var saved = _ctLoad(table);

    // 2) Orden guardado.
    if (saved.order && saved.order.length) applyOrder(saved.order);

    // 3) Anchos: fijar ancho de cada cabecera (guardado o el actual) y pasar
    //    la tabla a table-layout:fixed para que el ancho mande.
    var savedW = saved.widths || {};
    Array.prototype.forEach.call(headRow.children, function (th) {
      var key = th.getAttribute("data-col-key");
      var w = savedW[key] || th.offsetWidth || 80;
      th.style.width = w + "px";
    });
    table.style.tableLayout = "fixed";
    table.style.minWidth = "100%";
    function syncTableWidth() {
      var total = 0;
      Array.prototype.forEach.call(headRow.children, function (th) {
        total += parseInt(th.style.width, 10) || th.offsetWidth || 0;
      });
      table.style.width = total + "px";
    }
    syncTableWidth();

    function curState() {
      var order = Array.prototype.map.call(headRow.children, function (th) {
        return th.getAttribute("data-col-key");
      });
      var widths = {};
      Array.prototype.forEach.call(headRow.children, function (th) {
        var w = parseInt(th.style.width, 10);
        if (w) widths[th.getAttribute("data-col-key")] = w;
      });
      return { order: order, widths: widths };
    }
    function persist() { _ctSave(table, curState()); }

    // 4) Manijas de REDIMENSIONADO (borde derecho de cada cabecera).
    Array.prototype.forEach.call(headRow.children, function (th) {
      th.classList.add("ct-th");
      var handle = document.createElement("span");
      handle.className = "col-resize";
      handle.setAttribute("draggable", "false");
      th.appendChild(handle);
      var startX = 0, startW = 0;
      handle.addEventListener("mousedown", function (ev) {
        ev.preventDefault();
        ev.stopPropagation();           // no arranca reorder ni orden-por-clic
        startX = ev.pageX;
        startW = th.offsetWidth;
        document.body.classList.add("col-resizing");
        function mm(e) {
          var w = Math.max(48, startW + (e.pageX - startX));
          th.style.width = w + "px";
          syncTableWidth();
        }
        function mu() {
          document.removeEventListener("mousemove", mm);
          document.removeEventListener("mouseup", mu);
          document.body.classList.remove("col-resizing");
          persist();
        }
        document.addEventListener("mousemove", mm);
        document.addEventListener("mouseup", mu);
      });
      handle.addEventListener("click", function (ev) { ev.stopPropagation(); });
      handle.addEventListener("dblclick", function (ev) {
        ev.stopPropagation();           // doble clic: ancho automatico
        th.style.width = "";
        var max = 0;
        var ci = th.cellIndex;
        Array.prototype.forEach.call(tbody.rows, function (r) {
          var c = r.cells[ci];
          if (c) max = Math.max(max, c.scrollWidth);
        });
        th.style.width = Math.max(60, max + 22) + "px";
        syncTableWidth();
        persist();
      });
    });

    // 5) REORDENAR con drag&drop nativo (no interfiere con el orden-por-clic:
    //    un clic ordena, un arrastre mueve la columna).
    var dragKey = null;
    Array.prototype.forEach.call(headRow.children, function (th) {
      th.setAttribute("draggable", "true");
      th.addEventListener("dragstart", function (ev) {
        dragKey = th.getAttribute("data-col-key");
        if (ev.dataTransfer) {
          ev.dataTransfer.effectAllowed = "move";
          try { ev.dataTransfer.setData("text/plain", dragKey); } catch (e) {}
        }
        th.classList.add("col-dragging");
      });
      th.addEventListener("dragend", function () {
        th.classList.remove("col-dragging");
        Array.prototype.forEach.call(headRow.children, function (t) {
          t.classList.remove("col-drop-target");
        });
        dragKey = null;
      });
      th.addEventListener("dragover", function (ev) {
        if (dragKey == null) return;
        ev.preventDefault();
        if (ev.dataTransfer) ev.dataTransfer.dropEffect = "move";
        if (th.getAttribute("data-col-key") !== dragKey) {
          th.classList.add("col-drop-target");
        }
      });
      th.addEventListener("dragleave", function () {
        th.classList.remove("col-drop-target");
      });
      th.addEventListener("drop", function (ev) {
        ev.preventDefault();
        th.classList.remove("col-drop-target");
        if (dragKey == null) return;
        var kids = Array.prototype.slice.call(headRow.children);
        var from = kids.findIndex(function (t) {
          return t.getAttribute("data-col-key") === dragKey;
        });
        var to = kids.indexOf(th);
        if (from >= 0 && to >= 0 && from !== to) {
          moveColumn(from, to);
          persist();
        }
      });
    });
  }

  // ============ Edicion de PARTIDA + seleccion multiple (coordinados) ===========
  // El estado de seleccion es `PartidaSel` (global desde F-022, al principio
  // del fichero): editar la partida de una linea seleccionada la aplica a
  // TODA la seleccion de la misma obra.

  // Posiciona un panel (position:fixed) bajo/sobre un input, escapando del
  // overflow horizontal de las tablas (misma estrategia que combo-obra/emp).
  function positionPanel(input, panel) {
    var r = input.getBoundingClientRect();
    panel.style.position = "fixed";
    panel.style.left = r.left + "px";
    panel.style.width = Math.max(r.width, 240) + "px";
    var below = window.innerHeight - r.bottom;
    if (below > 220 || below >= r.top) {
      panel.style.top = (r.bottom + 4) + "px";
      panel.style.bottom = "auto";
      panel.style.maxHeight = Math.max(120, Math.min(300, below - 12)) + "px";
    } else {
      panel.style.top = "auto";
      panel.style.bottom = (window.innerHeight - r.top + 4) + "px";
      panel.style.maxHeight = Math.max(120, Math.min(300, r.top - 12)) + "px";
    }
  }

  var _partidasCache = {};
  function loadPartidas(obra) {
    if (!_partidasCache[obra]) {
      _partidasCache[obra] = fetch(
        "/api/sigrid/partidas?obra_ide=" + encodeURIComponent(obra),
        { headers: { Accept: "application/json" } }
      ).then(function (r) { return r.json(); })
       .then(function (d) { return (d && d.items) || []; })
       .catch(function () { return []; });
    }
    return _partidasCache[obra];
  }

  function plabel(p) {
    return "[" + (p.capitulo || "?") + "] " +
      (p.cod ? p.cod + " \u00b7 " : "") + (p.res || "");
  }

  function applyPartidaToIds(ids, p) {
    var body = JSON.stringify({
      partida_ide: p.ide != null ? p.ide : null,
      partida_cod: p.cod || null,
      partida_res: p.res || null,
      partida_capitulo: p.capitulo || null
    });
    return Promise.all(ids.map(function (id) {
      return fetch("/api/registros/" + id + "/partida", {
        method: "PATCH",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: body
        // F-004 R16: antes NO se miraba el estado de la respuesta y un
        // rechazo del servidor acababa en un reload que fingia exito.
      }).then(MotivoHttp.lanzarSiFalla);
    }));
  }

  // Buscador type-ahead de partidas dentro de `host` para `obra`; al elegir
  // invoca onPick(partida).
  function buildPartidaPicker(host, obra, onPick) {
    host.innerHTML =
      '<input type="text" class="combo-input" autocomplete="off" ' +
      'placeholder="Cargando partidas\u2026" disabled>' +
      '<div class="combo-panel partida-panel" hidden></div>';
    var input = host.querySelector(".combo-input");
    var panel = host.querySelector(".combo-panel");
    var items = [];

    var capFilter = "";           // "" = todas | "CD" | "CI"
    function filtrados() {
      var q = input.value.toLowerCase();
      return items.filter(function (p) {
        if (capFilter && (p.capitulo || "") !== capFilter) return false;
        return !q || plabel(p).toLowerCase().indexOf(q) !== -1;
      });
    }
    function show(list) {
      panel.innerHTML = "";
      var bar = document.createElement("div");
      bar.className = "combo-chips";
      [["", "Todas"], ["CD", "CD"], ["CI", "CI"]].forEach(function (c) {
        var b = document.createElement("button");
        b.type = "button";
        b.className = "chip" + (capFilter === c[0] ? " on" : "");
        b.textContent = c[1];
        b.addEventListener("mousedown", function (ev) {
          ev.preventDefault(); capFilter = c[0]; show(filtrados());
        });
        bar.appendChild(b);
      });
      panel.appendChild(bar);
      // F-082: fila fija «Sin partida», SIEMPRE visible (con filtro, con
      // chips y en una obra sin presupuesto). Manda la partida vacia: el
      // PATCH deja los cuatro campos a null y el metodo en `manual`.
      var sin = document.createElement("div");
      sin.className = "combo-option combo-sin-partida";
      sin.textContent = "— Sin partida —";
      sin.addEventListener("mousedown", function (ev) {
        ev.preventDefault();
        onPick({ ide: null, cod: null, res: null, capitulo: null });
      });
      panel.appendChild(sin);
      if (!list.length) {
        var v = document.createElement("div");
        v.className = "combo-empty";
        v.textContent = items.length ? "Sin partidas con ese filtro"
                                     : "Esta obra no tiene partidas";
        panel.appendChild(v);
        panel.hidden = false; positionPanel(input, panel); return;
      }
      list.slice(0, 60).forEach(function (p) {
        var row = document.createElement("div");
        row.className = "combo-option";
        row.textContent = plabel(p);
        row.addEventListener("mousedown", function (ev) {
          ev.preventDefault(); onPick(p);
        });
        panel.appendChild(row);
      });
      panel.hidden = false;
      positionPanel(input, panel);
    }
    input.addEventListener("input", function () { show(filtrados()); });
    input.addEventListener("focus", function () {
      if (!input.disabled) show(filtrados());
    });
    function reposition() { if (!panel.hidden) positionPanel(input, panel); }
    window.addEventListener("scroll", reposition, true);
    window.addEventListener("resize", reposition);

    loadPartidas(obra).then(function (list) {
      items = list;
      input.disabled = false;
      input.placeholder = items.length
        ? ("Buscar partida\u2026 (" + items.length + ")")
        : "Esta obra no tiene partidas";
      input.focus();
    });
    return { input: input };
  }

  // Editor por-celda (boton \u270e). Si la fila esta en una seleccion multiple,
  // la partida elegida se aplica a TODAS las seleccionadas de la MISMA obra;
  // las de otra obra se omiten con aviso.
  function wirePartidaEdit() {
    function wireCell(cell) {
      var tr = cell.closest("[data-registro-id]");
      if (!tr) return;
      var regId = tr.getAttribute("data-registro-id");
      var obra = tr.getAttribute("data-obra-ide");
      if (!obra) return;
      var btn = document.createElement("button");
      btn.type = "button"; btn.className = "partida-edit-btn";
      btn.title = "Editar la partida (imputacion)"; btn.textContent = "\u270e";
      btn.addEventListener("click", function () {
        openEditor(cell, regId, obra);
      });
      cell.appendChild(btn);
    }
    function openEditor(cell, regId, obra) {
      if (cell.querySelector(".partida-editor")) return;
      var prev = cell.innerHTML;
      var ed = document.createElement("div");
      ed.className = "partida-editor";
      ed.innerHTML = '<div class="pe-host"></div>' +
        '<div class="partida-editor-actions">' +
        '<button type="button" class="btn-link partida-cancel">Cancelar</button>' +
        '</div>';
      cell.innerHTML = ""; cell.appendChild(ed);
      function onDocDown(ev) {
        // Clic FUERA del editor (y de su panel flotante): cerrar.
        if (ed.contains(ev.target) || ev.target.closest(".partida-panel")) return;
        restore();
      }
      function restore() {
        document.removeEventListener("mousedown", onDocDown, true);
        cell.innerHTML = prev; wireCell(cell);
      }
      setTimeout(function () {
        document.addEventListener("mousedown", onDocDown, true);
      }, 0);
      ed.querySelector(".partida-cancel").addEventListener("click", restore);
      buildPartidaPicker(ed.querySelector(".pe-host"), obra, function (p) {
        var targets, omitidas = 0;
        if (PartidaSel.has(regId) && PartidaSel.count() > 1) {
          targets = PartidaSel.idsSameObra(obra);
          omitidas = PartidaSel.count() - targets.length;
        } else {
          targets = [regId];
        }
        applyPartidaToIds(targets, p).then(function () {
          if (omitidas > 0) {
            alert("Partida aplicada a " + targets.length + " l\u00ednea(s). " +
                  omitidas + " omitida(s) por ser de otra obra.");
          }
          window.location.reload();
        }).catch(function (e) {
          alert(e.message || "Error al cambiar la partida.");   // R16
          restore();
        });
      });
    }
    document.querySelectorAll("td.cell-partida").forEach(function (cell) {
      if (!MotivoHttp.congelado(cell)) wireCell(cell);   // F-004 R14
    });
  }

  // F-022 (R5): \u00abN seleccionadas\u00bb y, si las hay, \u00ab(M ocultas: no se
  // aprueban)\u00bb. Puro: lo usan el contador de la barra y la `.bulk-bar`.
  function textoSeleccion(n, ocultas) {
    if (!n) return "";
    return n + (n === 1 ? " seleccionada" : " seleccionadas")
      + (ocultas ? " (" + ocultas + (ocultas === 1 ? " oculta" : " ocultas")
                   + ": no se aprueban)" : "");
  }

  // Seleccion multiple (Ctrl/Shift+click y, desde F-022, la casilla
  // `.sel-linea` de la celda Fecha) + barra de acciones en bloque.
  function wireBulkSelect() {
    var rows = Array.prototype.slice.call(
      document.querySelectorAll("tr[data-registro-id]"));
    if (!rows.length) return;
    var lastTr = null, bar = null, pickerOpen = false;

    function isInteractive(t) {
      return !!(t.closest("input,select,textarea,button,a,label,.combo-panel," +
        ".partida-editor,.combo-obra,.combo-emp,.row-detail"));
    }
    function paint(tr, on) {
      tr.classList.toggle("row-selected", on);
      var casilla = tr.querySelector("input.sel-linea");     // F-022 (R2)
      if (casilla) casilla.checked = on;
    }
    function toggle(tr, on) {
      var id = tr.getAttribute("data-registro-id");
      if (on === undefined) on = !PartidaSel.has(id);
      if (on) { PartidaSel.set(id, tr); paint(tr, true); }
      else { PartidaSel.del(id); paint(tr, false); }
    }
    function clearSel() {
      PartidaSel.ids().forEach(function (id) {
        var t = PartidaSel.tr(id); if (t) paint(t, false);
      });
      PartidaSel.clear(); renderBar();
    }
    // F-022 (R4): el rango sigue el orden ACTUAL de la tabla (tras ordenar
    // por columna) y solo marca filas visibles: lo oculto por un filtro no
    // se cuela en la seleccion.
    function selectRange(desde, hasta) {
      var cuerpo = hasta.parentNode;
      if (!desde || desde.parentNode !== cuerpo) { toggle(hasta, true); return; }
      var filas = Array.prototype.slice.call(cuerpo.rows);
      var a = filas.indexOf(desde), b = filas.indexOf(hasta);
      if (a > b) { var t = a; a = b; b = t; }
      for (var i = a; i <= b; i++) {
        if (filas[i].hasAttribute("data-registro-id")
            && PartidaSel.visible(filas[i])) toggle(filas[i], true);
      }
    }
    rows.forEach(function (tr) {
      tr.addEventListener("click", function (ev) {
        if (!(ev.ctrlKey || ev.metaKey || ev.shiftKey)) return;
        if (isInteractive(ev.target)) return;
        ev.preventDefault();
        if (ev.shiftKey && lastTr) selectRange(lastTr, tr);
        else { toggle(tr); lastTr = tr; }
        renderBar();
      });
    });
    // F-022 (R2): la casilla entra y sale de la MISMA seleccion.
    document.querySelectorAll("tr[data-registro-id] input.sel-linea")
      .forEach(function (casilla) {
        casilla.addEventListener("click", function (ev) {
          var tr = casilla.closest("tr[data-registro-id]");
          if (!tr) return;
          if (ev.shiftKey && lastTr && casilla.checked) selectRange(lastTr, tr);
          else { toggle(tr, casilla.checked); lastTr = tr; }
          renderBar();
        });
      });
    // F-022 (R3): \u00abSeleccionar visibles\u00bb y \u00abQuitar seleccion\u00bb.
    var todas = document.querySelector("[data-sel-visibles]");
    if (todas) {
      todas.addEventListener("click", function () {
        document.querySelectorAll("#lines-table tbody tr[data-registro-id]")
          .forEach(function (tr) {
            // F-043 (R18): el parte en espera queda fuera.
            if (PartidaSel.visible(tr)
                && tr.getAttribute("data-recalculando") !== "1") toggle(tr, true);
          });
        renderBar();
      });
    }
    var ninguna = document.querySelector("[data-sel-ninguna]");
    if (ninguna) ninguna.addEventListener("click", clearSel);

    function ensureBar() {
      if (bar) return bar;
      bar = document.createElement("div");
      bar.className = "bulk-bar"; bar.hidden = true;
      bar.innerHTML = '<span class="bulk-count"></span>' +
        '<div class="bulk-actions">' +
        (document.getElementById("aprobar-todo")
          ? '<button type="button" class="btn-bulk ok" data-act="aprobar">Aprobar seleccionadas</button>'
          : '') +
        '<button type="button" class="btn-bulk" data-act="partida">Editar partida</button>' +
        '<button type="button" class="btn-bulk danger" data-act="borrar">Borrar</button>' +
        '<button type="button" class="btn-bulk ghost" data-act="clear">Quitar selecci\u00f3n</button>' +
        '</div><div class="bulk-picker" hidden></div>';
      document.body.appendChild(bar);
      bar.querySelector('[data-act="clear"]').addEventListener("click", clearSel);
      bar.querySelector('[data-act="borrar"]').addEventListener("click", doBorrar);
      bar.querySelector('[data-act="partida"]').addEventListener("click", doPartida);
      var aprobarSel = bar.querySelector('[data-act="aprobar"]');
      if (aprobarSel) {
        // DA5: el mismo boton de la cabecera, que ya sabe que aprobar.
        aprobarSel.addEventListener("click", function () {
          document.getElementById("aprobar-todo").click();
        });
      }
      return bar;
    }
    function pintarContador() {
      var texto = textoSeleccion(PartidaSel.count(), PartidaSel.ocultas());
      var contador = document.querySelector("[data-sel-contador]");
      if (contador) contador.textContent = texto;
      if (bar && !bar.hidden) bar.querySelector(".bulk-count").textContent = texto;
    }
    function renderBar() {
      ensureBar();
      var n = PartidaSel.count();
      if (!n) { bar.hidden = true; closePicker(); }
      else bar.hidden = false;
      avisarCambioLineas();                 // repinta contador y boton
    }
    document.addEventListener("lineas:cambio", pintarContador);
    function doBorrar() {
      var ids = PartidaSel.ids(); if (!ids.length) return;
      if (!confirm("\u00bfMover " + ids.length + " l\u00ednea(s) a la papelera?")) return;
      Promise.all(ids.map(function (id) {
        return _postJSON("/api/registro/" + id + "/delete");
      })).then(function (respuestas) {   // F-061 R12
        if (!_irTrasBorrar(respuestas)) window.location.reload();
      })
        .catch(function () { alert("Error al borrar en bloque."); });
    }
    function closePicker() {
      pickerOpen = false;
      if (bar) {
        var p = bar.querySelector(".bulk-picker");
        if (p) { p.hidden = true; p.innerHTML = ""; }
      }
    }
    function doPartida() {
      var ids = PartidaSel.ids(); if (!ids.length) return;
      var obras = {};
      ids.forEach(function (id) {
        obras[PartidaSel.tr(id).getAttribute("data-obra-ide") || ""] = true;
      });
      var keys = Object.keys(obras).filter(function (k) { return k; });
      if (keys.length !== 1) {
        alert("Las l\u00edneas seleccionadas son de " + keys.length + " obras " +
              "distintas. La partida pertenece a una obra: selecciona l\u00edneas " +
              "de una sola obra para editarla en bloque.");
        return;
      }
      var obra = keys[0];
      var box = bar.querySelector(".bulk-picker");
      box.hidden = false; pickerOpen = true;
      buildPartidaPicker(box, obra, function (p) {
        applyPartidaToIds(PartidaSel.idsSameObra(obra), p)
          .then(function () { window.location.reload(); })
          .catch(function () { alert("Error al cambiar la partida en bloque."); });
      });
    }
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape") {
        if (pickerOpen) closePicker();
        else if (PartidaSel.count()) clearSel();
      }
    });
  }

  /* F-086 (R10, D1-a): al cargar la vista, las lineas que se corrigen
     solas por su codigo (marcadas por el servidor) se mandan en UNA
     peticion; el servidor vuelve a decidir cada una. Con convertidas, un
     aviso con «Actualizar» (sin recargar sola: F-024 DA9); sin ellas o con
     error, nada. Las congeladas y las de un parte en espera no se mandan. */
  function corregirClaseVista() {
    var ids = Array.prototype.slice.call(
      document.querySelectorAll('tr[data-clase-corregir="1"]')
    ).filter(function (tr) {
      return !tr.hasAttribute("data-congelado")
        && !tr.closest('[data-recalculando="1"]');
    }).map(function (tr) {
      return parseInt(tr.getAttribute("data-registro-id"), 10);
    });
    if (!ids.length) return;
    fetch("/api/registros/corregir-clase", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ registro_ids: ids }),
    }).then(function (r) {
      return r.ok ? r.json() : null;
    }).then(function (d) {
      var n = (d && d.convertidas && d.convertidas.length) || 0;
      var caja = document.getElementById("clase-aviso");
      if (!n || !caja) return;
      // «Actualizar» es el de F-024 (`data-sigrid-actualizar`): su clic lo
      // recoge el bloque de aprobar, que se cablea en todas las vistas.
      caja.innerHTML = "⚠ " + n + " línea(s) pasaron a incidencia por su "
        + "código. <button type=\"button\" class=\"btn small ok\" "
        + "data-sigrid-actualizar>Actualizar</button>";
      caja.hidden = false;
    }).catch(function () {});
  }

  document.addEventListener("DOMContentLoaded", function () {
    if (FiltrosSesion.redirigir()) return;      // F-064 (R19): lista con busqueda guardada
    // Toggle del visor de PDF.
    var pdfBtn = document.getElementById("pdfToggle");
    var pdfWrap = document.getElementById("pdfWrap");
    if (pdfBtn && pdfWrap) {
      pdfBtn.addEventListener("click", function () {
        var collapsed = pdfBtn.getAttribute("data-collapsed") === "1";
        if (collapsed) {
          pdfWrap.style.display = "";
          pdfBtn.textContent = "Ocultar PDF";
          pdfBtn.setAttribute("data-collapsed", "0");
        } else {
          pdfWrap.style.display = "none";
          pdfBtn.textContent = "Mostrar PDF";
          pdfBtn.setAttribute("data-collapsed", "1");
        }
      });
    }

    // F-004: en una fila congelada no se cablea NINGUN editor. El input
    // ya sale `disabled` del servidor; esto evita ademas que un cambio
    // programatico (o un `disabled` retirado desde la consola) dispare
    // una peticion que el servidor va a rechazar con un 409.
    function _cablear(sel, fn) {
      document.querySelectorAll(sel).forEach(function (el) {
        if (!MotivoHttp.congelado(el)) fn(el);
      });
    }
    _cablear(".fecha-edit", wireFechaInput);
    _cablear(".horas-edit", wireHorasInput);
    _cablear(".combo-obra", wireObraCombo);
    document.querySelectorAll("table.filterable:not(.matrix)").forEach(wireColumnTools);
    document.querySelectorAll("table").forEach(wireColumnFilters);
    var dias = wireDayFilters();
    document.querySelectorAll("table.filterable:not(.matrix)").forEach(wireSortable);
    _cablear(".combo-emp", wireEmpleadoCombo);
    wireNameEditToggles();
    wirePdfModal();
    wireProblemasBadge();
    wireRecuperar();
    wireUndo();
    wireConciliacion();
    wireBorrado();
    wirePapelera();
    wirePartidaEdit();
    wireBulkSelect();
    wireNuevoParte();
    wireAddLine();
    // F-064 (R15): los filtros de la sesion del usuario, ANTES que F-043.
    // F-043: la vista que guardo «Actualizar» y los partes en espera.
    FiltrosSesion.restaurar(dias);
    restaurarVista();
    esperasDeLaPagina();
    corregirClaseVista();               // F-086 (R10)

    var combos = Array.prototype.slice.call(
      document.querySelectorAll(".combo-hora")
    ).filter(function (s) { return !MotivoHttp.congelado(s); });
    if (!combos.length) return;

    fetchTiposHora().then(function (data) {
      var items = (data && data.items) || [];
      combos.forEach(function (select) {
        var current = select.getAttribute("data-current") || "";
        buildOptions(select, items, current);
        select.addEventListener("change", onChange);
      });
    });
  });

  /* ------------------------------------------------------------------ *
   * F-016 · Pantalla de excepciones de jornada (/admin/jornadas).
   *
   * Va DENTRO de este IIFE a proposito: `_comboSimple` —el selector de
   * trabajador que ya usa "+ Nuevo"— es privado de aqui, y un bloque
   * nuevo al final del fichero no lo veria. Asi se reutiliza sin tocar
   * ni una linea del componente ni de los combos que ya cuelgan de el
   * (DA11 del diseno).
   *
   * El servidor manda: aqui no se valida nada de negocio. Lo unico que
   * hace este bloque es recoger el formulario, mandarlo y ensenar lo que
   * conteste. Las reglas viven en `application/services/jornada_admin.py`.
   * ------------------------------------------------------------------ */
  document.addEventListener("DOMContentLoaded", function () {
    var raiz = document.getElementById("admin-jornadas");
    if (!raiz) return;

    var DIAS = ["h_lun", "h_mar", "h_mie", "h_jue", "h_vie", "h_sab", "h_dom"];
    var status = document.getElementById("adminjor-status");

    function val(id) {
      var el = document.getElementById(id);
      return el ? el.value.trim() : "";
    }
    function marcado(id) {
      var el = document.getElementById(id);
      return !!(el && el.checked);
    }
    function limpiarMarcas() {
      raiz.querySelectorAll(".input-error").forEach(function (el) {
        el.classList.remove("input-error");
      });
      raiz.querySelectorAll("tr.is-conflicto").forEach(function (tr) {
        tr.classList.remove("is-conflicto");
      });
    }
    function decir(texto, clase) {
      if (!status) return;
      status.textContent = texto;
      status.className = "form-status" + (clase ? " " + clase : "");
      status.hidden = !texto;
    }

    // --- mostrar/ocultar lo que depende de un checkbox ---------------- #
    function alternar(checkboxId, contenedorId, alMarcar) {
      var check = document.getElementById(checkboxId);
      var caja = document.getElementById(contenedorId);
      if (!check || !caja) return;
      function pintar() {
        caja.hidden = (check.checked !== alMarcar);
      }
      check.addEventListener("change", pintar);
      pintar();
    }
    alternar("jor-usar-patron", "jor-patron", true);
    alternar("jor-manual", "jor-manual-campo", true);

    // «Sin fecha de fin» deshabilita el dia de fin en vez de ocultarlo:
    // asi se ve que existe y que se puede rellenar desmarcando.
    var sinFin = document.getElementById("jor-sin-fin");
    var hasta = document.getElementById("jor-hasta");
    if (sinFin && hasta) {
      sinFin.addEventListener("change", function () {
        hasta.disabled = sinFin.checked;
        if (sinFin.checked) hasta.value = "";
      });
    }

    // --- selector de trabajador (R20): UNA llamada, cero componentes --- #
    // El filtro de `_comboSimple` ya mira la etiqueta pintada Y el `dni`,
    // asi que la busqueda incremental por DNI funciona sin anadir nada.
    var urlEmpleados = raiz.getAttribute("data-empleados-url");
    var manual = document.getElementById("jor-manual");
    var dniManual = document.getElementById("jor-dni-manual");
    if (urlEmpleados && document.getElementById("jor-emp-combo")) {
      _comboSimple("jor-emp-combo", "jor-emp-input", "jor-emp-panel",
        urlEmpleados,
        function (e) { return (e.dni || "—") + " · " + (e.nombre || ""); },
        function (e) {
          var oculto = document.getElementById("jor-dni");
          if (oculto) oculto.value = e.dni || "";
          if (manual) manual.checked = false;
          if (dniManual) dniManual.value = "";
          var caja = document.getElementById("jor-manual-campo");
          if (caja) caja.hidden = true;
        });
    }
    // El DNI viaja SIEMPRE por el mismo campo, venga del combo o de la
    // mano: el servidor no distingue el origen y lo normaliza igual (DA12).
    if (dniManual) {
      dniManual.addEventListener("input", function () {
        var oculto = document.getElementById("jor-dni");
        if (oculto) oculto.value = dniManual.value;
      });
    }

    // --- el cuerpo que se manda --------------------------------------- #
    function cuerpo() {
      var datos = {
        dni: val("jor-dni"),
        jornada_semanal: val("jor-semanal"),
        desde: val("jor-desde"),
        hasta_inclusivo: marcado("jor-sin-fin") ? null : val("jor-hasta"),
        nota: val("jor-nota")
      };
      // Sin el checkbox del patron no se manda ninguna hora: es como se
      // QUITA un patron al editar (R4).
      if (marcado("jor-usar-patron")) {
        DIAS.forEach(function (d) { datos[d] = val("jor-" + d); });
      }
      return datos;
    }

    function fallo(err) {
      var data = (err && err.data) || {};
      decir(data.error || (err && err.message) || "No se pudo guardar.",
            "error");
      if (data.campo) {
        var campo = document.getElementById("jor-" + data.campo);
        if (!campo && data.campo === "dni") campo = document.getElementById(
          manual && manual.checked ? "jor-dni-manual" : "jor-emp-input");
        if (!campo && data.campo === "hasta_inclusivo") {
          campo = document.getElementById("jor-hasta");
        }
        if (campo) { campo.classList.add("input-error"); campo.focus(); }
      }
      if (data.conflicto && data.conflicto.id != null) {
        var fila = raiz.querySelector(
          'tr[data-jornada-id="' + data.conflicto.id + '"]');
        if (fila) {
          fila.classList.add("is-conflicto");
          fila.scrollIntoView({ block: "center" });
        }
      }
    }

    function volver(aviso) {
      var url = "/admin/jornadas";
      if (aviso) url += "?aviso=" + encodeURIComponent(aviso);
      window.location.assign(url);
    }

    // `MotivoHttp.lanzarSiFalla` es la puerta de siempre (devuelve ya el
    // JSON y lanza con el motivo del servidor). Lo unico que anade F-016
    // es guardar el CUERPO del rechazo en `err.data`: sin el no se puede
    // marcar el campo culpable (422) ni senalar la fila en conflicto
    // (409). Se clona la respuesta ANTES de que la lea el componente,
    // asi no hay que tocarlo ni una linea.
    function enviar(metodo, url, datos) {
      limpiarMarcas();
      decir("Guardando…", "");
      return fetch(url, {
        method: metodo,
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(datos || {})
      }).then(function (r) {
        var copia = r.ok ? null : r.clone();
        return MotivoHttp.lanzarSiFalla(r).catch(function (err) {
          if (!copia) throw err;
          return copia.json().then(
            function (d) { err.data = d || {}; throw err; },
            function () { err.data = {}; throw err; });
        });
      });
    }

    // --- guardar (alta o edicion, segun el modo que puso el servidor) -- #
    var submit = document.getElementById("jor-submit");
    if (submit) {
      submit.addEventListener("click", function () {
        var edicion = raiz.getAttribute("data-modo") === "edicion";
        var id = raiz.getAttribute("data-jornada-id");
        submit.disabled = true;
        enviar(edicion ? "PATCH" : "POST",
               edicion ? "/api/admin/jornadas/" + id : "/api/admin/jornadas",
               cuerpo())
          .then(function (data) { volver(data && data.aviso); })
          .catch(function (err) { submit.disabled = false; fallo(err); });
      });
    }

    // --- acciones por fila, por delegacion ---------------------------- #
    raiz.addEventListener("click", function (ev) {
      var boton = ev.target.closest("button[data-jor-cerrar], " +
        "button[data-jor-desactivar], button[data-jor-reactivar]");
      if (!boton) return;

      var id = boton.getAttribute("data-jor-cerrar");
      if (id) {
        // El humano escribe el ULTIMO DIA INCLUIDO. La conversion a
        // `hasta` la hace el servidor; aqui no se suma ni un dia.
        var dia = window.prompt(
          "Ultimo dia en que se aplica esta excepcion (AAAA-MM-DD).\n" +
          "Ese dia queda INCLUIDO. Dejalo vacio para quitar la fecha de fin.",
          boton.getAttribute("data-desde") || "");
        if (dia === null) return;
        enviar("POST", "/api/admin/jornadas/" + id + "/cerrar",
               { hasta_inclusivo: dia.trim() })
          .then(function () { volver(); }).catch(fallo);
        return;
      }

      id = boton.getAttribute("data-jor-desactivar");
      if (id) {
        if (!window.confirm(
          "La excepcion dejara de aplicarse (no se borra: queda inactiva " +
          "y se puede reactivar). ¿Seguro?")) return;
        enviar("POST", "/api/admin/jornadas/" + id + "/desactivar")
          .then(function () { volver(); }).catch(fallo);
        return;
      }

      id = boton.getAttribute("data-jor-reactivar");
      if (id) {
        if (!window.confirm(
          "La excepcion volvera a aplicarse en su periodo. ¿Seguro?")) return;
        enviar("POST", "/api/admin/jornadas/" + id + "/reactivar")
          .then(function () { volver(); }).catch(fallo);
      }
    });
  });


})();

/* ==================================================================== *
 * Matriz de obra: (a) filtro 'sin codigo de hora extra' (ON por defecto)
 * y (b) editor de la celda con DOBLE CLIC (F-049): una fila por línea de
 * horas y la ordinaria o la extra que falte («(nueva)»); se guarda la
 * celda entera en UNA petición (`POST /api/matriz/celda`) y se avisa de
 * las otras obras del mismo día, que el recálculo también toca.
 * Autónomo: no depende del init principal. Las funciones a dos espacios
 * son puras o casi (las ejecuta en node `tests/test_f049_editor_js.py`).
 * ==================================================================== */
(function () {
  "use strict";

  function ready(fn) {
    if (document.readyState !== "loading") fn();
    else document.addEventListener("DOMContentLoaded", fn);
  }

  // F-049 (R1-R3, R10, R35): los campos del popup. Una fila por línea y,
  // si no todas están congeladas y la fila tiene trabajador, la ordinaria
  // (delante) y la extra (detras) que falten, a 0.
  function camposCelda(regs, admiteNuevas) {
    var campos = (regs || []).map(function (r) {
      var base = r.t === "n" ? "Ord." : (r.a ? "Extra (jornada)" : "Extra");
      return {id: r.id, tipo: r.t, etiqueta: r.p ? (base + " · " + r.p) : base,
              valor: r.h, congelada: !!r.c, nueva: false};
    });
    var libres = campos.some(function (c) { return !c.congelada; });
    if (!libres || !admiteNuevas) return campos;
    var hay = function (t) { return campos.some(function (c) { return c.tipo === t; }); };
    if (!hay("n")) {
      campos.unshift({id: null, tipo: "n", etiqueta: "Ord. (nueva)", valor: 0,
                      congelada: false, nueva: true});
    }
    if (!hay("e")) {
      campos.push({id: null, tipo: "e", etiqueta: "Extra (nueva)", valor: 0,
                   congelada: false, nueva: true});
    }
    return campos;
  }

  // F-049 (R6, R7): el cuerpo de la POST o null si no cambia nada. Un
  // valor vacío (o que no es un número) vale lo que había; una nueva a 0
  // o vacia no se pide.
  function cuerpoCelda(campos, valores, celda) {
    var lineas = [], nuevas = {n: null, e: null}, cambia = false;
    campos.forEach(function (c, i) {
      if (c.congelada) return;
      var v = valores[i], n = parseFloat(v);
      if (c.nueva) {
        if (v !== "" && !isNaN(n) && n !== 0) { nuevas[c.tipo] = n; cambia = true; }
        return;
      }
      var horas = (v === "" || isNaN(n)) ? c.valor : n;
      if (horas !== c.valor) cambia = true;
      lineas.push({id: c.id, antes: c.valor, horas: horas});
    });
    if (!cambia) return null;
    return {obra_key: celda.obraKey, worker_key: celda.wk, fecha: celda.fecha,
            lineas: lineas, nueva_ordinaria: nuevas.n, nueva_extra: nuevas.e};
  }

  // F-049 (R36): aviso al abrir si el trabajador tiene horas ese día en
  // otras obras; null si no.
  function textoOtras(afectadas) {
    if (!afectadas || !afectadas.length) return null;
    var codigos = [];
    afectadas.forEach(function (a) {
      var c = a.obra_codigo || a.obra_key;
      if (codigos.indexOf(c) < 0) codigos.push(c);
    });
    return "Este trabajador tiene horas ese día en otras obras ("
      + codigos.join(", ") + "): al guardar se recalcula el reparto del día en todas.";
  }

  // F-049 (R37): un enlace por obra afectada, con el aviso si está
  // aprobada o en Sigrid.
  function avisoAfectadas(afectadas) {
    return (afectadas || []).map(function (a) {
      var texto = a.obra_codigo || a.obra_key;
      if (a.congelada) {
        texto += " (aprobada o en Sigrid: si su reparto cambia, quedará "
          + "pendiente de decidir al aprobar)";
      }
      return {href: "/obras/" + encodeURIComponent(a.obra_key), texto: texto};
    });
  }

  // F-049 (R37): tras guardar con otras obras afectadas, el popup enseña
  // la lista con enlaces y «Cerrar», que recarga con `recargar` (la única
  // recarga del editor, R8 si el recálculo falló).
  function mostrarAfectadas(pop, data, recargar) {
    pop.replaceChildren();
    var titulo = document.createElement("div");
    titulo.className = "mxe-title";
    titulo.textContent = "Guardado. Este cambio recalcula también ese día en:";
    pop.appendChild(titulo);
    var lista = document.createElement("ul");
    lista.className = "mxe-afectadas";
    avisoAfectadas(data.afectadas).forEach(function (x) {
      var li = document.createElement("li"), a = document.createElement("a");
      a.href = x.href;
      a.textContent = x.texto;
      li.appendChild(a);
      lista.appendChild(li);
    });
    pop.appendChild(lista);
    if (data.recalculo === "fallo") {
      var aviso = document.createElement("div");
      aviso.className = "mxe-aviso";
      aviso.textContent = "Horas guardadas, pero no se pudo pedir el recálculo de "
        + "extras: se hará en la siguiente pasada.";
      pop.appendChild(aviso);
    }
    var bar = document.createElement("div");
    bar.className = "mxe-actions";
    var cerrar = document.createElement("button");
    cerrar.type = "button"; cerrar.className = "btn small"; cerrar.textContent = "Cerrar";
    cerrar.addEventListener("click", recargar);
    bar.appendChild(cerrar);
    pop.appendChild(bar);
  }

  // F-049: el popup de una celda (`td` con `data-regs`), o null si la
  // celda no tiene líneas de horas (R4). `cerrar` lo quita de la pagina.
  // La obra sale de `data-obra-key` de la tabla y la persona de `data-wk`
  // de la fila (R31).
  function abrirPopupCelda(td, cerrar) {
    var regs;
    try { regs = JSON.parse(td.dataset.regs || "[]"); } catch (e) { return null; }
    if (!regs || !regs.length) return null;
    var tr = td.closest("tr"), tabla = td.closest("table");
    var celda = {obraKey: (tabla && tabla.dataset.obraKey) || "",
                 wk: (tr && tr.dataset.wk) || "", fecha: td.dataset.fecha || ""};
    var campos = camposCelda(regs, celda.wk !== "sin-trabajador");
    var todasCongeladas = campos.every(function (c) { return c.congelada; });

    var pop = document.createElement("div");
    pop.className = "mx-edit-pop";
    var title = document.createElement("div");
    title.className = "mxe-title";
    title.textContent = (td.dataset.trabajador || "") + " · " + celda.fecha;
    pop.appendChild(title);

    var inputs = campos.map(function (c) {
      var wrap = document.createElement("label");
      wrap.className = "mxe-field" + (c.congelada ? " mxe-congelada" : "")
        + (c.nueva ? " mxe-nueva" : "");
      var span = document.createElement("span");
      span.textContent = c.congelada ? (c.etiqueta + " 🔒") : c.etiqueta;
      if (c.congelada) span.title = "Línea congelada: aprobada o ya registrada en Sigrid";
      else if (c.nueva) span.title = "Se creará una línea nueva";
      var inp = document.createElement("input");
      inp.type = "number";
      inp.step = "0.5";
      inp.value = c.valor;
      if (c.congelada) { inp.readOnly = true; inp.disabled = true; }
      wrap.appendChild(span);
      wrap.appendChild(inp);
      pop.appendChild(wrap);
      return inp;
    });

    var nota = document.createElement("div");
    nota.className = "mxe-nota";
    nota.textContent = "En día laborable, las ordinarias del día se ajustan a la "
      + "jornada y la diferencia pasa a extra. Las extras que escribas se respetan.";
    pop.appendChild(nota);
    if (td.dataset.reparto) {
      var reparto = document.createElement("div");
      reparto.className = "mxe-aviso";
      reparto.textContent = "Este día tiene un reparto entre obras pendiente de "
        + "decidir: al guardar se vuelve a calcular.";
      pop.appendChild(reparto);
    }
    var otras = document.createElement("div");
    otras.className = "mxe-aviso";
    otras.hidden = true;
    pop.appendChild(otras);
    fetch("/api/matriz/celda/otras?obra_key=" + encodeURIComponent(celda.obraKey)
          + "&worker_key=" + encodeURIComponent(celda.wk)
          + "&fecha=" + encodeURIComponent(celda.fecha),
          {headers: {Accept: "application/json"}})
      .then(MotivoHttp.lanzarSiFalla)
      .then(function (d) {
        var texto = textoOtras(d && d.afectadas);
        if (texto) { otras.textContent = texto; otras.hidden = false; }
      }, function () { /* R36: si falla, sin aviso */ });

    var bar = document.createElement("div");
    bar.className = "mxe-actions";
    var ok = document.createElement("button");
    ok.type = "button"; ok.className = "btn small"; ok.textContent = "Guardar";
    var cancel = document.createElement("button");
    cancel.type = "button"; cancel.className = "btn secondary small";
    cancel.textContent = todasCongeladas ? "Cerrar" : "Cancelar";
    if (!todasCongeladas) bar.appendChild(ok);
    bar.appendChild(cancel);
    pop.appendChild(bar);
    cancel.addEventListener("click", cerrar);
    function recargar() { window.location.reload(); }

    ok.addEventListener("click", function () {
      var cuerpo = cuerpoCelda(campos, inputs.map(function (i) { return String(i.value); }), celda);
      if (!cuerpo) { cerrar(); return; }
      ok.disabled = true;
      fetch("/api/matriz/celda", {
        method: "POST",
        headers: {"Content-Type": "application/json", Accept: "application/json"},
        body: JSON.stringify(cuerpo),
      }).then(MotivoHttp.lanzarSiFalla).then(function (data) {
        if (data.afectadas && data.afectadas.length) {
          mostrarAfectadas(pop, data, recargar);
          return;
        }
        if (data.recalculo === "fallo") {
          window.alert("Horas guardadas, pero no se pudo pedir el recálculo de "
            + "extras: se hará en la siguiente pasada.");
        }
        recargar();
      }).catch(function (e) {
        ok.disabled = false;
        // F-004 R16: el motivo real del servidor.
        title.textContent = "✗ " + (e.message || "Error guardando.");
        title.title = e.message || "";
      });
    });
    return pop;
  }

  ready(function () {
    var matrix = document.querySelector("table.matrix");

    // ---- (a) Ocultar trabajadores sin código de hora extra ---- //
    var toggle = document.getElementById("hide-sin-extra");
    function applySinExtra() {
      if (!matrix) return;
      var hide = toggle ? toggle.checked : true;
      matrix.querySelectorAll("tbody tr[data-sin-extra='1']").forEach(
        function (tr) { tr.hidden = hide; });
    }
    if (toggle) toggle.addEventListener("change", applySinExtra);
    applySinExtra(); // por defecto: ocultos

    // ---- (b) Editor de la celda (doble clic) ---- //
    if (!matrix) return;
    var pop = null;

    function closePop() {
      if (pop) { pop.remove(); pop = null; }
    }
    document.addEventListener("mousedown", function (ev) {
      if (pop && !pop.contains(ev.target)) closePop();
    });

    matrix.addEventListener("dblclick", function (ev) {
      var td = ev.target.closest("td.mx-cell");
      if (!td || !td.dataset || !td.dataset.regs) return;
      ev.preventDefault();
      closePop();
      pop = abrirPopupCelda(td, closePop);
      if (!pop) return;
      document.body.appendChild(pop);
      var r = td.getBoundingClientRect();
      pop.style.left = Math.max(8, window.scrollX + r.left - 40) + "px";
      pop.style.top = (window.scrollY + r.bottom + 4) + "px";
      var first = pop.querySelector("input:not([disabled])");
      if (first) { first.focus(); first.select(); }
      ev.stopPropagation();
    });
  });
})();


/* ==================================================================== *
 * APROBAR -> registrar en Sigrid (via partes-transfer, sv5).
 * Flujo: preflight -> si hay conflictos, modal de confirmacion
 * ("pisar o no") -> ejecutar. Boton por linea y "Aprobar todo".
 * ==================================================================== */
(function () {
  "use strict";

  function ready(fn) {
    if (document.readyState !== "loading") fn();
    else document.addEventListener("DOMContentLoaded", fn);
  }

  function post(url, body) {
    return fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(body || {}),
    }).then(function (r) {
      return r.json().catch(function () {
        return { ok: false, error: "respuesta no valida (HTTP " + r.status + ")" };
      });
    });
  }

  function fechaLegible(fint) {
    var s = String(fint || "");
    if (s.length !== 8) return s;
    return s.slice(6, 8) + "/" + s.slice(4, 6) + "/" + s.slice(0, 4);
  }

  function num(v) {
    return (v === null || v === undefined) ? "" : v;
  }

  // F-024: texto que llega del servidor y se pinta con innerHTML.
  function esc(v) {
    return String(v === null || v === undefined ? "" : v)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;")
      .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  // ---------------- modal ---------------- //
  var overlay = null;

  function cerrar() {
    if (overlay) { overlay.remove(); overlay = null; }
  }

  function modal(titulo, cuerpoHtml, acciones) {
    cerrar();
    overlay = document.createElement("div");
    overlay.className = "ap-overlay";
    var caja = document.createElement("div");
    caja.className = "ap-modal";
    var h = document.createElement("div");
    h.className = "ap-title";
    h.textContent = titulo;
    var c = document.createElement("div");
    c.className = "ap-body";
    c.innerHTML = cuerpoHtml;
    var pie = document.createElement("div");
    pie.className = "ap-actions";
    (acciones || []).forEach(function (a) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "btn " + (a.clase || "secondary");
      b.textContent = a.texto;
      b.addEventListener("click", function () { a.onClick(caja, b); });
      pie.appendChild(b);
    });
    caja.appendChild(h); caja.appendChild(c); caja.appendChild(pie);
    overlay.appendChild(caja);
    document.body.appendChild(overlay);
    overlay.addEventListener("click", function (ev) {
      if (ev.target === overlay) cerrar();
    });
    return caja;
  }

  function resumenHtml(pf) {
    var r = pf.resumen || {};
    var partes = (pf.partes || []).map(function (p) {
      var mes = String(p.mes).padStart(2, "0");
      // F-031 (R28, R30): rotulo y aviso del complementario, solo si sv5
      // los manda; sin ellos la fila es la de siempre.
      var rotulo = p.complementario
        ? " <span class='badge info'>complementario</span>" : "";
      var avisoParte = p.aviso
        ? "<div class='ap-warn'>" + esc(p.aviso) + "</div>" : "";
      return p.existe
        ? "<li>Parte <strong>" + (p.cod || "?") + "</strong>" + rotulo + " (" + mes + "/" + p.ano + "): ya existe" + avisoParte + "</li>"
        : "<li>Parte <strong>" + (p.cod || "?") + "</strong>" + rotulo + " (" + mes + "/" + p.ano + "): <em>se creara</em>" + avisoParte + "</li>";
    }).join("");
    var aviso = pf.forzada_pruebas
      ? '<p class="ap-warn">MODO PRUEBAS: se escribira en la obra <strong>'
        + (pf.obra_destino && pf.obra_destino.codigo) + " · "
        + ((pf.obra_destino && pf.obra_destino.nombre) || "")
        + "</strong>, ignorando la obra del parte.</p>"
      : "";
    var omitidas = (pf.acciones || []).filter(function (a) {
      return a.accion === "omitir";
    });
    var omHtml = "";
    if (omitidas.length) {
      omHtml = "<p><strong>No se registran " + omitidas.length
        + " linea(s):</strong></p><ul class='ap-list'>"
        + omitidas.map(function (a) {
            return "<li>" + (a.nombre || "?") + " · " + fechaLegible(a.fecha_int)
              + " — " + (a.motivo || "") + "</li>";
          }).join("") + "</ul>";
    }
    /* F-031 (R29-R30): lineas que llevan la cuenta analitica de su
       PARTIDA porque el recurso no tiene cuenta para esa hora. Informativo
       y aparte del bloque de F-021: no cambia botones ni lo que se
       registra. Sin notas (o con un sv5 anterior a F-031) no pinta nada.
       Vive dentro de `resumenHtml` (solo la usa ella): asi el resumen
       sigue siendo una unidad con las mismas dependencias externas. */
    function notasCuentaHtml(acciones) {
      var conNota = (acciones || []).filter(function (a) {
        return a.accion === "escribir" && a.caa_nota;
      });
      if (!conNota.length) return "";
      return "<div class='ap-ctx ap-cuenta-notas'><p><strong>"
        + conNota.length + "</strong> linea(s) llevaran la <strong>cuenta "
        + "analitica de su partida</strong>:</p><ul class='ap-list'>"
        + conNota.map(function (a) {
            return "<li>" + esc(a.nombre || "?") + " · "
              + esc(fechaLegible(a.fecha_int)) + " — " + esc(a.caa_nota)
              + "</li>";
          }).join("")
        + "</ul></div>";
    }
    return aviso
      + "<ul class='ap-list'>" + partes + "</ul>"
      + "<p>Se registraran <strong>" + (r.escribir || 0) + "</strong> linea(s)."
      + (r.ya_registrado ? " Ya registradas: " + r.ya_registrado + "." : "")
      + "</p>" + omHtml + avisosCuentaHtml(pf.acciones)
      + notasCuentaHtml(pf.acciones);
  }

  /* F-021 (R19-R20): lineas que se escribiran SIN cuenta analitica porque
     la obra no tiene la del recurso (o tiene varias). Informativo: no
     cambia botones ni lo que se registra. Sin avisos (o con un sv5
     anterior a F-021, que no manda `caa_aviso`) no pinta nada. */
  function avisosCuentaHtml(acciones) {
    var conAviso = (acciones || []).filter(function (a) {
      return a.accion === "escribir" && a.caa_aviso;
    });
    if (!conAviso.length) return "";
    return "<div class='ap-ctx ap-cuenta-avisos'><p><strong>"
      + conAviso.length + "</strong> linea(s) se registraran <strong>sin "
      + "cuenta analitica</strong>; se puede completar despues en "
      + "Sigrid:</p><ul class='ap-list'>"
      + conAviso.map(function (a) {
          return "<li>" + esc(a.nombre || "?") + " · "
            + esc(fechaLegible(a.fecha_int)) + " — " + esc(a.caa_aviso)
            + "</li>";
        }).join("")
      + "</ul></div>";
  }

  /* R18: horas imputadas en festivo o domingo. Informativo: no cambia
     nada de lo que se registra, solo evita que se cuele un error de
     fecha en una aprobacion de un mes entero. */
  function avisosCalendarioHtml(avisos) {
    if (!avisos || !avisos.length) return "";
    return "<div class='ap-ctx ap-cal-avisos'><p>Hay <strong>"
      + avisos.length + "</strong> linea(s) con horas en <strong>festivo o "
      + "domingo</strong>. Puede ser correcto; comprueba que no sea un error "
      + "de fecha:</p><ul class='ap-list'>"
      + avisos.map(function (a) {
          return "<li>" + (a.nombre || "?") + " · " + (a.fecha || "")
            + " · " + num(a.horas) + " h — " + (a.motivo || "") + "</li>";
        }).join("")
      + "</ul></div>";
  }

  /* F-025 (R19): lineas que el servidor dejo fuera porque su dia tiene una
     incidencia de dia completo y horas. Va FUERA del desplegable de
     excluidas: si no se ve, parece que se registro todo. */
  function incompatiblesHtml(n) {
    var k = Number(n);
    if (!(k > 0)) return "";
    return "<div class='ap-ctx ap-incompat'><p><strong>" + esc(k)
      + "</strong> línea(s) <strong>no se registran</strong>: tienen una "
      + "incidencia de día completo y horas el mismo día. Están en "
      + "«Excluidas»; corrige el día y vuelve a aprobar.</p></div>";
  }

  /* F-025 (R19): extras de un dia con una incidencia parcial. Informativo:
     se registran igual. Todo lo que llega del servidor se escapa. */
  function avisosIncidenciaHtml(avisos) {
    if (!avisos || !avisos.length) return "";
    return "<div class='ap-ctx ap-incid-avisos'><p>Hay <strong>"
      + esc(avisos.length) + "</strong> linea(s) extra en un día con una "
      + "<strong>incidencia parcial</strong>. Se registran; comprueba que "
      + "sean correctas:</p><ul class='ap-list'>"
      + avisos.map(function (a) {
          return "<li>" + esc(a.nombre || "?") + " · " + esc(a.fecha || "")
            + " · " + esc(num(a.horas)) + " h — " + esc(a.motivo || "")
            + "</li>";
        }).join("")
      + "</ul></div>";
  }

  /* F-060 (R11): lineas aprobadas antes de una incidencia ya registrada
     (`racha_desordenada`). No bloquean: se avisa para revisar a mano. */
  function avisosRachaHtml(avisos) {
    if (!avisos || !avisos.length) return "";
    return "<div class='ap-ctx ap-racha-avisos'><p>Hay <strong>"
      + esc(avisos.length) + "</strong> linea(s) aprobadas antes de una "
      + "incidencia ya registrada en Sigrid. Se registran, pero no mueven "
      + "el inicio ni el fin de esa racha: revísala a mano:</p>"
      + "<ul class='ap-list'>"
      + avisos.map(function (a) {
          return "<li>" + esc(a.nombre || "?") + " · " + esc(a.fecha || "")
            + " — " + esc(a.motivo || "") + "</li>";
        }).join("")
      + "</ul></div>";
  }

  /* F-022 (R19): la clave de sv5 no lleva la obra; con varias obras cada
     casilla de pisar lleva delante la de su grupo. */
  function claveConGrupo(grupo, clave) {
    return grupo ? grupo + SEPARADOR_CLAVE + clave : String(clave);
  }

  /* F-088 (R21, R22): cada conflicto con tres opciones excluyentes
     (Pisar, Añadir, No registrar); «Pisar» por defecto salvo que
     `elegidas` (clave con prefijo -> opcion) diga otra (R26). */
  function conflictosHtml(conflictos, grupo, elegidas) {
    var OPCIONES = [["pisar", "Pisar"], ["anadir", "Añadir (quedan las dos)"],
                    ["dejar", "No registrar"]];
    // F-053 (R19): en Sigrid no se borra; pisar pone a 0 la actual.
    return "<p class='ap-warn'>Ya hay lineas en Sigrid con el <strong>mismo "
      + "codigo de hora</strong> para ese parte, recurso y fecha. Elige que "
      + "hacer con cada una. <strong>Pisar</strong>: la linea actual "
      + "<strong>se pone a 0 en Sigrid</strong> (no se borra) y se escribe la "
      + "nueva. <strong>Añadir</strong>: la de Sigrid no se toca y se escribe "
      + "la nueva al lado; Sigrid sumará las dos. <strong>No "
      + "registrar</strong>: la nueva no se escribe. Las lineas con OTRO "
      + "codigo de ese dia no se tocan.</p>"
      + conflictos.map(function (c) {
          // F-088 (R22): sv5 manda `asdict(Conflicto)`, sin `nueva_can` ni
          // `nueva_tot` (son @property): se suman de `nuevas[]`.
          var nueva = ["can", "tot"].map(function (k) {
            var v = c["nueva_" + k];
            if (v !== null && v !== undefined) return Number(v) || 0;
            return Math.round((c.nuevas || []).reduce(function (t, n) {
              return t + (Number(n && n[k]) || 0);
            }, 0) * 100) / 100;
          });
          var nuevoTxt = num(nueva[0]) + " h · " + num(nueva[1]) + " €";
          var detalle = "";
          if ((c.nuevas || []).length > 1) {
            detalle = " <span class='ap-mini'>(" + c.nuevas.map(function (n) {
              return num(n.can) + " h" + (n.partida_cod ? " " + n.partida_cod : "");
            }).join(" + ") + ")</span>";
          }
          // Lineas que SE PISAN (F-053: quedan a 0 h en Sigrid), con la
          // nueva a la derecha.
          var lineas = (c.lineas || []).map(function (l) {
            return "<li><span class='ap-old'>linea " + esc(l.ide) + " · "
              + esc(l.hora_codigo || "?") + " · " + esc(num(l.can)) + " h · "
              + esc(num(l.tot)) + " € → 0 h"
              + (l.nuestra ? " <em>(escrita por esta app)</em>" : "")
              + "</span> <span class='ap-new'>nueva: " + nuevoTxt + "</span>"
              + detalle + "</li>";
          }).join("");
          // Lineas de ese dia con OTRO codigo: informativas.
          var ctx = "";
          if ((c.contexto || []).length) {
            ctx = "<div class='ap-ctx'>Otras lineas de ese dia que <strong>no "
              + "se tocan</strong>:<ul class='ap-list'>"
              + c.contexto.map(function (l) {
                  return "<li>linea " + esc(l.ide) + " · "
                    + esc(l.hora_codigo || "?") + " · " + esc(num(l.can))
                    + " h · " + esc(num(l.tot)) + " €</li>";
                }).join("") + "</ul></div>";
          }
          // F-088 (R22): lo que quedaria ese dia y codigo si se anade.
          var suma = (c.lineas || []).reduce(function (t, l) {
            return t + (Number(l.can) || 0);
          }, nueva[0]);
          var sumaTxt = String(Math.round(suma * 100) / 100).replace(".", ",");
          var clave = claveConGrupo(grupo, c.clave);
          var elegida = (elegidas && elegidas[clave]) || "pisar";
          var opciones = OPCIONES.map(function (o) {
            return "<label><input type='radio' class='ap-conf-op' name=\"ap-conf-"
              + esc(clave) + "\" value=\"" + esc(clave) + "\" data-op='" + o[0]
              + "'" + (o[0] === elegida ? " checked" : "") + "> " + o[1]
              + "</label>";
          }).join(" ");
          return "<div class='ap-conf'><p>"
            + "<strong>" + esc(c.nombre || ("recurso " + c.recurso_ide))
            + "</strong> · " + fechaLegible(c.fecha_int) + " · parte "
            + esc(c.parte_cod || "?") + " · <strong>"
            + esc(c.hora_codigo || "?") + "</strong>"
            + "</p><div class='ap-conf-op'>" + opciones + "</div>"
            + "<ul class='ap-list'>" + lineas + "</ul>"
            + "<p class='ap-mini'>Si añades: quedarán <strong>" + sumaTxt
            + " h</strong> de " + esc(c.hora_codigo || "?") + " ese día en "
            + "Sigrid.</p>" + ctx + "</div>";
        }).join("");
  }

  /* F-088 (R23): lo elegido en cada conflicto de la caja, por opcion, con
     la clave con su prefijo de grupo. */
  function decisionesConflictos(caja) {
    var dec = { pisar: [], anadir: [], dejar: [] };
    Array.prototype.slice.call(
      caja.querySelectorAll("input.ap-conf-op:checked")).forEach(function (i) {
        var op = i.getAttribute("data-op");
        if (dec[op]) dec[op].push(i.value);
      });
    return dec;
  }


  function resultadoHtml(r) {
    var partes = (r.partes || []).filter(function (p) { return p.creado; })
      .map(function (p) { return p.cod; });
    var html = "<p><strong>" + (r.escritas || []).length
      + "</strong> linea(s) registradas en Sigrid.</p>";
    if (partes.length) {
      html += "<p>Parte(s) creado(s): <strong>" + partes.join(", ")
        + "</strong></p>";
    }
    if (r.anuladas) {
      // F-053 (R20): pisar pone a 0 en Sigrid; no se borra nada.
      html += "<p>" + esc(r.anuladas)
        + " linea(s) anteriores puestas a 0 en Sigrid (pisadas).</p>";
    }
    // F-088 (R27): las escritas junto a lo que ya habia (no se piso nada).
    var anadidas = (r.anadidas || []).length ? (r.escritas || []).filter(
      function (e) { return (e.junto_a || []).length; }) : [];
    if (anadidas.length) {
      html += "<p>" + anadidas.length
        + " linea(s) anadidas junto a las que ya habia en Sigrid.</p>";
    }
    if ((r.omitidas || []).length) {
      // F-034 (R19): agrupadas por motivo (lo de antes de los primeros dos
      // puntos, o el motivo entero) en orden de aparicion; el texto
      // completo sigue en el title del badge «omitido».
      var claves = [], cuenta = {};
      r.omitidas.forEach(function (o) {
        var m = String((o && o.motivo) || ""), i = m.indexOf(":");
        var k = i >= 0 ? m.slice(0, i) : m;
        if (!Object.prototype.hasOwnProperty.call(cuenta, k)) {
          claves.push(k);
          cuenta[k] = 0;
        }
        cuenta[k] += 1;
      });
      html += "<p>" + r.omitidas.length + " linea(s) no registradas:</p>"
        + "<ul class='ap-list'>" + claves.map(function (k) {
          return "<li>" + esc(k) + " · " + cuenta[k] + "</li>";
        }).join("") + "</ul>";
    }
    if ((r.ya_registradas || []).length) {
      html += "<p>" + r.ya_registradas.length
        + " linea(s) ya estaban registradas (no se duplican).</p>";
    }
    if ((r.dedicacion || []).length) {
      // F-019 (R8): de mensuales; publicadas en la bandeja, no en Sigrid.
      html += "<p>" + esc(r.dedicacion.length)
        + " linea(s) enviadas a dedicación (no se escriben en Sigrid).</p>";
    }
    if ((r.escritas || []).length) {
      html += "<ul class='ap-list'>" + r.escritas.map(function (e) {
        var junto = e.junto_a || [];
        var nota = junto.length ? " (añadida junto a "
          + (junto.length > 1 ? "las lineas " : "la linea ")
          + junto.map(esc).join(", ") + ")" : "";
        return "<li>" + esc(e.parte_cod || "") + " · "
          + esc(e.hora_codigo || "") + " · " + esc(num(e.can))
          + " h → linea " + esc(e.hmores_ide || "?") + nota
          + "</li>";
      }).join("") + "</ul>";
    }
    return html;
  }

  /* F-022 (R29): que obras van por `ejecutar` (sincrono: hay claves que
     pisar o, F-088 R24, que anadir), cuales por `encolar` y cuales no se envian (preflight
     fallido). F-032 (R21): el calendario ya no bloquea ninguna. Puro. */
  function planEnvio(grupos, claves) {
    var conClave = {};
    (claves || []).forEach(function (k) {
      conClave[String(k).split(SEPARADOR_CLAVE)[0]] = true;
    });
    var plan = { sincronos: [], cola: [], fuera: [] };
    (grupos || []).forEach(function (g) {
      if (!g.ok) plan.fuera.push(g);
      else if (conClave[g.clave]) plan.sincronos.push(g);
      else plan.cola.push(g);
    });
    return plan;
  }

  function idsDe(grupos) {
    var ids = [];
    (grupos || []).forEach(function (g) {
      (g.registro_ids || []).forEach(function (i) { ids.push(i); });
    });
    return ids;
  }

  /* Las claves que pisar de esas obras, con su prefijo de grupo (R19). */
  function clavesDe(grupos, claves) {
    var de = {};
    (grupos || []).forEach(function (g) { de[g.clave] = true; });
    return (claves || []).filter(function (k) {
      return de[String(k).split(SEPARADOR_CLAVE)[0]];
    });
  }

  /* Confirmar: primero lo sincrono (pisar y anadir son decisiones humanas
     que no viajan por la cola) y luego lo encolado; cada llamada lleva los
     ids de SUS obras y el mismo `ambito`, y el servidor reparte igual.
     F-088 (R24): `dec` = {pisar, anadir, dejar} de `decisionesConflictos`. */
  function confirmar(peticion, plan, dec, boton, contexto, decisiones,
                     franq) {
    if (boton) { boton.disabled = true; boton.textContent = "Registrando…"; }
    var base = { ambito: peticion.ambito,
                 incluir_borradas: peticion.incluir_borradas };
    // F-046 (R32): cada decision de reparto va con la llamada que lleva
    // sus lineas (y una sola vez).
    var enviadas = {};
    var enviadasFranq = {};
    function conDecisiones(cuerpo) {
      var dec = decisionesPara(decisiones, cuerpo.registro_ids, enviadas);
      if (dec.length) cuerpo.repartos = dec;
      // F-056 (R15): igual con las decisiones de franquicia.
      var fr = franquiciasPara(franq && franq.decisiones, cuerpo.registro_ids,
                               enviadasFranq);
      if (fr.length) cuerpo.franquicias = fr;
      return cuerpo;
    }
    var respuestas = { sincrono: null, cola: null };
    var paso = Promise.resolve();
    if (plan.sincronos.length) {
      paso = paso.then(function () {
        var cuerpo = conDecisiones(Object.assign({}, base, {
          registro_ids: idsDe(plan.sincronos),
          pisar_claves: clavesDe(plan.sincronos, dec.pisar),
          anadir_claves: clavesDe(plan.sincronos, dec.anadir) }));
        return post("/api/aprobar/ejecutar", cuerpo).then(function (r) {
          respuestas.sincrono = r;
        });
      });
    }
    if (plan.cola.length) {
      paso = paso.then(function () {
        return post("/api/aprobar/encolar", conDecisiones(Object.assign({},
          base, { registro_ids: idsDe(plan.cola) }))).then(function (r) {
            respuestas.cola = r;
          });
      });
    }
    paso.then(function () {
      mostrarResultadoGrupos(peticion, plan, respuestas, contexto, franq,
                             dec);
    }).catch(function (e) {
      modal("Error de red", "<p class='ap-warn'>" + esc(e) + "</p>",
            [{ texto: "Cerrar", onClick: cerrar }]);
    });
  }

  function seccionObra(g, cuerpo) {
    return "<section class='ap-grupo-res' data-grupo=\"" + esc(g.clave)
      + "\"><h4 class='ap-obra'>" + esc(obraTexto(g)) + "</h4>" + cuerpo
      + "</section>";
  }

  /* F-022 (R30): el resultado de una obra registrada en sincrono. */
  function resultadoGrupoHtml(g) {
    if (!g.ok) {
      return seccionObra(g, "<p class='ap-warn'>Sin registrar: "
                         + esc(g.error || "error desconocido") + "</p>");
    }
    return seccionObra(g, resultadoHtml(g));
  }

  /* F-022 (R20, R30): una obra que se mando a la cola. */
  function encoladoGrupoHtml(g) {
    if (g.estado !== "encolado") {
      return seccionObra(g, "<p class='ap-warn'>Sin registrar: "
                         + esc(g.error || "error desconocido") + "</p>");
    }
    return seccionObra(g, "<p class='ap-estado-cola'><strong>"
      + (g.registro_ids || []).length + "</strong> linea(s) en cola; "
      + "esperando el resultado de Sigrid…</p>");
  }

  /* El resultado por obra de las dos llamadas, mas las obras que no se
     enviaron con su motivo. Si alguna obra se encolo, sondea su estado
     (F-024 R29, por obra); si quedan conflictos, ofrece decidirlos otra
     vez (F-088: pisar, anadir o no registrar; lo dejado vuelve dejado). */
  function mostrarResultadoGrupos(peticion, plan, respuestas, contexto,
                                  franq, dec) {
    var html = "", sondeos = [], pendientes = [], decididas = [];
    // F-088 (R26): lo dejado en «No registrar» vuelve asi; lo demas, «Pisar».
    var elegidas = {};
    ((dec && dec.dejar) || []).forEach(function (k) { elegidas[k] = "dejar"; });
    [respuestas.sincrono, respuestas.cola].forEach(function (r) {
      if (!r) return;
      html += resultadoRepartosHtml(r.repartos);           // F-046
      // F-056 (R16): lo que se decidio de la franquicia en esta llamada.
      (r.franquicias || []).forEach(function (f) {
        if (f.estado === "decidido") decididas.push(f);
        else html += "<p class='ap-ctx'>Recurso " + esc(f.recurso_ide)
          + " · " + esc(f.periodo) + ": ajuste de franquicia "
          + esc(f.estado) + ".</p>";
      });
      if (r.aviso) html += "<p class='ap-ctx'>" + esc(r.aviso) + "</p>";
      if (!r.grupos) {
        html += "<p class='ap-warn'>" + esc(r.error || "error desconocido")
          + "</p>";
        return;
      }
      r.grupos.forEach(function (g) {
        if (r.modo === "asincrono") {
          html += encoladoGrupoHtml(g);
          if (g.estado === "encolado") sondeos.push(g);
          return;
        }
        html += resultadoGrupoHtml(g);
        if ((g.pendientes_confirmacion || []).length) pendientes.push(g);
      });
    });
    plan.fuera.forEach(function (g) {
      html += seccionObra(g, "<p class='ap-warn'>Sin registrar: "
        + esc(g.error || "error desconocido") + "</p>");
    });
    if (decididas.length) {
      html += "<div class='ap-franquicias-res'><p class='ap-ctx'>Ajuste de "
        + "franquicia: se aplicara al terminar el registro…</p></div>";
    }
    pendientes.forEach(function (g) {
      html += "<hr><p><strong>" + esc(obraTexto(g)) + "</strong></p>"
        + conflictosHtml(g.pendientes_confirmacion, g.clave,
                         elegidas);                        // F-088 (R26)
    });
    var sondeo = { terminado: !sondeos.length, soltar: function () {} };
    var acciones = [];
    if (pendientes.length) {
      acciones.push({ texto: "Aplicar lo elegido", clase: "ok",
        onClick: function (cj, b) {
          // F-088 (R23, R25): sin nada que pisar ni anadir, como hoy.
          var dec2 = decisionesConflictos(cj);
          var claves = dec2.pisar.concat(dec2.anadir);
          sondeo.soltar();
          if (!claves.length) { cerrar(); window.location.reload(); return; }
          confirmar(peticion, planEnvio(pendientes, claves), dec2, b,
                    contexto);
        } });
      acciones.push({ texto: "Dejarlo asi", onClick: function () {
        sondeo.soltar(); cerrar(); window.location.reload();
      } });
    } else {
      acciones.push({ texto: "Cerrar", clase: "ok", onClick: function () {
        cerrar();
        if (sondeo.terminado) { window.location.reload(); return; }
        sondeo.soltar();
      } });
    }
    var caja = modal("Registro en Sigrid", html, acciones);
    if (sondeos.length) sondeo = sondearGrupos(caja, sondeos);
    // F-056 (R17): aplicar cada ajuste decidido cuando termine el registro.
    aplicarFranquicias(caja, decididas, function () { return sondeo; },
                       franq && franq.x);
  }

  /* F-024 (R29) por obra: tras encolar, el modal NO recarga la pagina (la
     recarga inmediata pintaba "encolado" antes de que llegara el
     resultado): sondea el estado de las lineas de cada obra cada 3 s
     durante 120 s como mucho. Si se cierra antes, el aviso de la vista
     sigue esperando (R30). */
  var SONDEO_MODAL_MS = 3000, PLAZO_MODAL_MS = 120000;

  function resumenEstadosTexto(estados) {
    estados = estados || {};
    return (estados.registrado || 0) + " registrada(s), "
      + (estados.omitido || 0) + " omitida(s), "
      + (estados.conflicto || 0) + " en conflicto, "
      + (estados.error || 0) + " con error";
  }

  function sondearGrupos(caja, grupos) {
    var inicio = Date.now(), soltado = false, pendientes = grupos.length;
    var estado = { terminado: false, soltar: soltar };
    function soltar() {
      if (soltado) return;
      soltado = true;
      if (!estado.terminado) {
        vigilarEncoladas(idsDe(grupos.filter(function (g) { return !g.listo; })));
      }
    }
    function linea(g) {
      return caja.querySelector('[data-grupo="' + g.clave + '"] .ap-estado-cola');
    }
    function paso(g) {
      if (soltado) return;
      if (!caja.isConnected) { soltar(); return; }
      post("/api/aprobar/estado", { registro_ids: g.registro_ids })
        .then(function (e) {
          if (soltado) return;
          var p = linea(g);
          if (e && e.ok && e.pendientes === 0) {
            g.listo = true;
            if (p) p.innerHTML = "<strong>Resultado:</strong> "
              + resumenEstadosTexto(e.estados) + ".";
            pendientes -= 1;
            if (!pendientes) estado.terminado = true;
            return;
          }
          if (Date.now() - inicio >= PLAZO_MODAL_MS) {
            if (p) p.innerHTML = "Siguen <strong>"
              + (e && e.ok ? e.pendientes : "?") + "</strong> linea(s) en "
              + "cola. Se registraran en segundo plano; el aviso de la "
              + "pagina dira cuando llegue el resultado.";
            return;
          }
          setTimeout(function () { paso(g); }, SONDEO_MODAL_MS);
        }).catch(function () {
          if (Date.now() - inicio < PLAZO_MODAL_MS) {
            setTimeout(function () { paso(g); }, SONDEO_MODAL_MS);
          }
        });
    }
    grupos.forEach(function (g) {
      setTimeout(function () { paso(g); }, SONDEO_MODAL_MS);
    });
    return estado;
  }

  // ---------------- F-024: estado en Sigrid de la vista ---------------- //
  var MAX_IDS = 5000;
  var SONDEO_VISTA_MS = 15000, PLAZO_VISTA_MS = 30 * 60 * 1000;
  var PLAZO_COMPROBAR_MS = 90000;
  var NOTA_FALLO = "No se pudo comprobar en Sigrid; los estados son los guardados.";

  function idsPorEstado(estado) {
    var ids = [];
    document.querySelectorAll(
      '#lines-table tbody tr[data-sigrid-estado="' + estado + '"]'
    ).forEach(function (tr) {
      var id = parseInt(tr.dataset.registroId, 10);
      if (id) ids.push(id);
    });
    return ids.slice(0, MAX_IDS);
  }

  function avisoSigrid(clave, html) {
    var caja = document.getElementById("sigrid-aviso");
    if (!caja) return;
    var trozo = caja.querySelector('[data-aviso="' + clave + '"]');
    if (!trozo) {
      trozo = document.createElement("div");
      trozo.setAttribute("data-aviso", clave);
      caja.appendChild(trozo);
    }
    trozo.innerHTML = html;
    caja.hidden = false;
  }

  function botonActualizar() {
    return ' <button type="button" class="btn small ok" '
      + 'data-sigrid-actualizar>Actualizar</button>';
  }

  function notaComprobacion(texto, aviso) {
    var nota = document.getElementById("comprobar-sigrid-nota");
    if (!nota) return;
    nota.textContent = texto;
    nota.className = "comprobar-sigrid-nota small "
      + (aviso ? "comprobar-sigrid-fallo" : "muted");
  }

  function horaCorta() {
    var d = new Date();
    return String(d.getHours()).padStart(2, "0") + ":"
      + String(d.getMinutes()).padStart(2, "0");
  }

  /* Las filas que Sigrid ya no tiene cambian de texto al momento; sus
     controles de edicion llegan con la recarga, que decide el usuario
     (DA9: recargar sola perderia lo que se este tecleando). */
  function marcarBorradas(ids) {
    (ids || []).forEach(function (id) {
      var tr = document.querySelector(
        '#lines-table tbody tr[data-registro-id="' + id + '"]');
      if (!tr) return;
      tr.dataset.sigridEstado = "borrado_sigrid";
      var celda = tr.querySelector("td.cell-sigrid");
      if (celda) {
        celda.innerHTML = '<span class="badge danger badge-borrado-sigrid" '
          + 'title="Ya no esta en Sigrid. Pulsa Actualizar para corregirla '
          + 'y reaprobarla.">✗ borrada en Sigrid</span>';
      }
    });
  }

  /* R18/R20: al cargar la vista se pregunta a Sigrid, en segundo plano,
     si siguen alli sus lineas registradas. La vista ya esta pintada con lo
     guardado; si algo falla, solo una nota discreta junto al boton. */
  function comprobarVista() {
    var boton = document.getElementById("comprobar-sigrid");
    if (!boton) return;
    var ids = idsPorEstado("registrado");
    if (!ids.length) return;
    var ctrl = window.AbortController ? new AbortController() : null;
    var plazo = setTimeout(function () { if (ctrl) ctrl.abort(); },
                           PLAZO_COMPROBAR_MS);
    fetch("/api/sigrid/comprobar", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ registro_ids: ids,
                             origen: boton.dataset.origen || "vista-obra" }),
      signal: ctrl ? ctrl.signal : undefined,
    }).then(function (r) {
      return r.json().catch(function () { return { ok: false }; });
    }).then(function (d) {
      clearTimeout(plazo);
      var borradas = (d && d.borradas_ids) || [];
      if (borradas.length) {
        marcarBorradas(borradas);
        avisoSigrid("borradas", "⚠ <strong>" + borradas.length
          + "</strong> linea(s) de esta vista ya no estan en Sigrid. "
          + "Actualiza para poder corregirlas y reaprobarlas."
          + botonActualizar());
      }
      if (!d || !d.ok) { notaComprobacion(NOTA_FALLO, true); return; }
      if (!borradas.length) notaComprobacion("Comprobado en Sigrid " + horaCorta());
    }).catch(function () {
      clearTimeout(plazo);
      notaComprobacion(NOTA_FALLO, true);
    });
  }

  function resultadoComprobacionHtml(d) {
    var html = "";
    if (!d.ok) {
      html += "<p class='ap-warn'>No se pudo completar: "
        + esc(d.error || "error desconocido")
        + ". Lo que no se comprobo queda como estaba.</p>";
    }
    html += "<ul class='ap-list'>"
      + "<li>Comprobadas: <strong>" + (d.comprobadas || 0) + "</strong></li>"
      + "<li>Borradas en Sigrid: <strong>" + (d.borradas || 0) + "</strong></li>"
      + "<li>Con referencias actualizadas: " + (d.actualizadas || 0) + "</li>"
      + "<li>Localizadas sin synckey: " + (d.sin_synckey || 0) + "</li>"
      + "</ul>";
    var dif = d.con_diferencias || [];
    if (dif.length) {
      html += "<p>Cambiadas a mano en Sigrid (solo informativo):</p>"
        + "<ul class='ap-list'>" + dif.map(function (x) {
            return "<li>linea " + esc(x.registro_id) + ": "
              + esc((x.diferencias || []).join("; ")) + "</li>";
          }).join("") + "</ul>";
    }
    return html;
  }

  /* R26: el boton fuerza la comprobacion (salta el TTL) de TODAS las
     lineas registradas de la vista y ensena el resultado. */
  function comprobarBoton() {
    var ids = idsPorEstado("registrado");
    if (!ids.length) {
      modal("Comprobar en Sigrid", "<p>No hay lineas registradas en Sigrid "
            + "en esta vista.</p>", [{ texto: "Cerrar", onClick: cerrar }]);
      return;
    }
    modal("Comprobando en Sigrid…", "<p>Preguntando a Sigrid por "
          + ids.length + " linea(s) registradas…</p>", []);
    post("/api/sigrid/comprobar", { registro_ids: ids, origen: "boton",
                                    forzar: true }).then(function (d) {
      d = d || {};
      var cambios = (d.borradas || 0) + (d.actualizadas || 0) > 0;
      modal(d.ok ? "Comprobado en Sigrid" : "Comprobacion incompleta",
            resultadoComprobacionHtml(d), [
        { texto: "Cerrar", clase: "ok", onClick: function () {
            cerrar();
            if (cambios) window.location.reload();
          } },
      ]);
    }).catch(function (e) {
      modal("Error de red", "<p class='ap-warn'>" + esc(e) + "</p>",
            [{ texto: "Cerrar", onClick: cerrar }]);
    });
  }

  /* R30: mientras la vista tenga lineas encoladas, un aviso sondea su
     estado cada 15 s (30 min como mucho) y, al llegar el resultado,
     ofrece «Actualizar» sin recargar sola. */
  var vigiladas = {};
  var vigilando = false;

  function vigilarEncoladas(ids) {
    (ids || []).forEach(function (i) { vigiladas[i] = true; });
    var total = Object.keys(vigiladas).length;
    if (!total) return;
    avisoSigrid("cola", "⏳ <strong>" + total + "</strong> linea(s) en cola "
                + "hacia Sigrid; esperando el resultado…");
    if (vigilando) return;
    vigilando = true;
    var inicio = Date.now();
    function paso() {
      var lista = Object.keys(vigiladas).map(Number).slice(0, MAX_IDS);
      post("/api/aprobar/estado", { registro_ids: lista }).then(function (e) {
        if (e && e.ok && e.pendientes === 0) {
          vigilando = false;
          avisoSigrid("cola", "✓ Ha llegado el resultado de Sigrid: "
            + resumenEstadosTexto(e.estados) + "." + botonActualizar());
          return;
        }
        if (Date.now() - inicio >= PLAZO_VISTA_MS) {
          vigilando = false;
          avisoSigrid("cola", "⚠ Tras 30 min siguen <strong>"
            + (e && e.ok ? e.pendientes : "?") + "</strong> linea(s) en cola "
            + "hacia Sigrid." + botonActualizar());
          return;
        }
        if (e && e.ok) {
          avisoSigrid("cola", "⏳ <strong>" + e.pendientes + "</strong> "
                      + "linea(s) en cola hacia Sigrid; esperando el resultado…");
        }
        setTimeout(paso, SONDEO_VISTA_MS);
      }).catch(function () {
        if (Date.now() - inicio < PLAZO_VISTA_MS) setTimeout(paso, SONDEO_VISTA_MS);
        else vigilando = false;
      });
    }
    setTimeout(paso, SONDEO_VISTA_MS);
  }

  // ---------------- F-022: que aprueba el boton de cabecera ------------- //

  function filasTabla() {
    return Array.prototype.slice.call(
      document.querySelectorAll("#lines-table tbody tr[data-registro-id]"));
  }

  /* R6: con seleccion, las seleccionadas VISIBLES; sin seleccion y con
     algo oculto por un filtro, las visibles; si no, toda la tabla. */
  function conjuntoAprobacion() {
    var filas = filasTabla();
    var enTabla = {};
    filas.forEach(function (tr) { enTabla[tr.dataset.registroId] = tr; });
    var marcadas = PartidaSel.ids().filter(function (id) { return enTabla[id]; });
    var visibles = filas.filter(PartidaSel.visible);
    var c = { total: filas.length, ocultas: 0, marcadas: marcadas.length };
    if (marcadas.length) {
      c.modo = "seleccion";
      c.ids = marcadas.filter(function (id) {
        return PartidaSel.visible(enTabla[id]);
      });
      c.ocultas = marcadas.length - c.ids.length;
    } else if (visibles.length < filas.length) {
      c.modo = "visibles";
      c.ids = visibles.map(function (tr) { return tr.dataset.registroId; });
    } else {
      c.modo = "todo";
      c.ids = filas.map(function (tr) { return tr.dataset.registroId; });
    }
    // F-086 (R19, D4): con seleccion explicita, sus `borrado_sigrid`
    // visibles entran (como «Reaprobar»); en visibles y todo, como hoy.
    c.borradas = c.modo !== "seleccion" ? 0 : c.ids.filter(function (id) {
      return enTabla[id].dataset.sigridEstado === "borrado_sigrid";
    }).length;
    c.ids = c.ids.map(function (id) { return parseInt(id, 10); });
    return c;
  }

  function textoBoton(c) {
    var nombre = { seleccion: "seleccionadas", visibles: "visibles",
                   todo: "todo" }[c.modo];
    return "✓ Aprobar " + nombre + " (" + c.ids.length + ")";
  }

  /* R7: por que el boton no aprueba nada ("" si aprueba algo). */
  function motivoVacio(c) {
    if (c.ids.length) return "";
    if (c.modo === "seleccion") {
      return "Las " + c.marcadas + " lineas seleccionadas estan ocultas por "
        + "los filtros: no se aprueba ninguna";
    }
    if (c.modo === "visibles") return "Ninguna linea visible con los filtros actuales";
    return "No hay lineas en la tabla";
  }

  function tituloBoton(c) {
    var motivo = motivoVacio(c);
    if (motivo) return motivo;
    if (c.modo === "seleccion") {
      return "Registrar en Sigrid las lineas seleccionadas que se ven"
        + (c.ocultas ? " (" + c.ocultas + " ocultas no se aprueban)" : "");
    }
    if (c.modo === "visibles") {
      return "Registrar en Sigrid las lineas visibles (respeta los filtros)";
    }
    return "Registrar en Sigrid todas las lineas de la tabla";
  }

  /* R27: el alcance, tal como lo ve el modal. */
  function alcanceTexto(c) {
    if (c.modo === "seleccion") return c.ids.length + " seleccionadas de " + c.total;
    if (c.modo === "visibles") return c.ids.length + " visibles de " + c.total;
    return "todas (" + c.ids.length + ") de " + c.total;
  }

  /* R8: de que vista salen los ids; el servidor lo comprueba (R10-R12). */
  function ambitoDe(boton) {
    if (boton.dataset.vista === "obra") {
      return { vista: "obra", obra_key: boton.dataset.obraKey,
               period: boton.dataset.period || null,
               mode: boton.dataset.mode || "nomina" };
    }
    return { vista: "trabajador", worker_key: boton.dataset.workerKey };
  }

  function actualizarBoton() {
    var boton = document.getElementById("aprobar-todo");
    if (!boton || !boton.dataset.vista) return;
    var c = conjuntoAprobacion();
    boton.textContent = textoBoton(c);
    boton.disabled = !c.ids.length;
    boton.title = tituloBoton(c);
  }

  // ---------------- F-022: el modal por obra (DA19) ---------------- //

  var SEPARADOR_CLAVE = "::";
  var ETIQUETAS_ESTADO = {
    nuevo: "nueva", reaprobacion: "reaprobación", conflicto: "conflicto",
    omitida: "no se registra (regla)", ya_registrada: "ya en Sigrid",
    no_se_registra: "no se registra",
    dedicacion: "a dedicación",                       // F-019 (R18)
  };
  var TIPOS = { ordinaria: "ordinaria", extra: "extra",
                incidencia: "incidencia" };

  function obraTexto(g) {
    var o = g.obra || {};
    var partes = [o.codigo, o.nombre].filter(function (x) { return x; });
    return partes.length ? partes.join(" · ") : "(obra sin identificar)";
  }

  function horasTexto(v) {
    return String(Math.round((Number(v) || 0) * 100) / 100).replace(".", ",");
  }

  /* R25: el resumen de unos `totales` en una linea. */
  function totalesTexto(t) {
    t = t || {};
    var por = t.por_estado || {};
    var estados = Object.keys(por).map(function (k) {
      return por[k] + " " + (ETIQUETAS_ESTADO[k] || k);
    }).join(", ");
    return (t.lineas || 0) + " linea(s) · " + horasTexto(t.horas_ordinarias)
      + " h ordinarias · " + horasTexto(t.horas_extra) + " h extra · "
      + (t.incidencias || 0) + " incidencia(s)"
      + (estados ? " — " + estados : "");
  }

  /* R23, R27: la tabla de lo que se va a aprobar de una obra. Viene
     construida del servidor: aqui solo se pinta (y se escapa). */
  function listadoHtml(filas) {
    if (!filas || !filas.length) return "";
    return "<div class='ap-listado'><table class='ap-tabla'><thead><tr>"
      + "<th>Fecha</th><th>Trabajador</th><th>Tipo</th><th>Cód. hora</th>"
      + "<th class='num'>Horas</th><th>Partida</th><th>Recurso</th>"
      + "<th>Estado</th></tr></thead><tbody>"
      + filas.map(function (f) {
          return "<tr class=\"ap-fila-" + esc(f.estado) + "\"><td>"
            + esc(fechaLegible(f.fecha_int)) + "</td><td>"
            + esc(f.nombre || "?") + "</td><td>"
            + esc(TIPOS[f.tipo] || f.tipo) + "</td><td>"
            + esc(f.hora_codigo || "") + "</td><td class='num'>"
            + esc(horasTexto(f.horas)) + "</td><td>"
            + esc(f.partida_cod || "") + "</td><td>"
            + esc(num(f.recurso_ide)) + "</td><td><span class=\"ap-estado "
            + "ap-estado-" + esc(f.estado) + "\" title=\"" + esc(f.motivo || "")
            + "\">" + esc(ETIQUETAS_ESTADO[f.estado] || f.estado)
            + "</span></td></tr>";
        }).join("")
      + "</tbody></table></div>";
  }

  /* R27, R28: una seccion por obra. Resumen siempre visible en el
     <summary>; dentro, partes, avisos y el listado (plegado si el total
     pasa del umbral); FUERA del pliegue, errores, el aviso de Sesame
     (F-032 R22: solo aviso, no bloquea) y conflictos. */
  function grupoHtml(g, plegar) {
    var dentro = (g.ok ? resumenHtml(g) + avisosCalendarioHtml(g.avisos_calendario)
                       : "") + listadoHtml(g.listado);
    var fuera = "";
    if (!g.ok) {
      fuera += "<p class='ap-warn'>No se registra: "
        + esc(g.error || "error desconocido") + "</p>";
    }
    if (g.aviso_sesame) {
      fuera += "<p class='ap-warn ap-aviso-sesame'>⚠ " + esc(g.aviso_sesame)
        + "</p>";
    }
    if ((g.conflictos || []).length) fuera += conflictosHtml(g.conflictos, g.clave);
    return "<section class='ap-grupo' data-grupo=\"" + esc(g.clave) + "\">"
      + "<details class='ap-grupo-det'" + (plegar ? "" : " open") + ">"
      + "<summary><strong>" + esc(obraTexto(g)) + "</strong> — "
      + esc(totalesTexto(g.totales)) + "</summary>" + dentro + "</details>"
      + fuera + "</section>";
  }

  function filasListado(grupos) {
    return (grupos || []).reduce(function (n, g) {
      return n + (g.listado || []).length;
    }, 0);
  }

  /* R26: lo que se queda fuera, aparte y plegado: lo que el servidor
     excluyo (ya registrado o borrado en Sigrid) y lo marcado que estaba
     oculto por un filtro (eso no llego a enviarse). */
  function excluidasDetalleHtml(detalle, ocultas) {
    detalle = detalle || [];
    var n = detalle.length + (ocultas || 0);
    if (!n) return "";
    return "<details class='ap-excluidas'><summary>Excluidas (" + n
      + ")</summary><ul class='ap-list'>"
      + detalle.map(function (d) {
          return "<li>" + esc(fechaLegible(d.fecha_int)) + " · "
            + esc(d.nombre || "?") + " · " + esc(d.obra_codigo || "")
            + " · " + esc(horasTexto(d.horas)) + " h — " + esc(d.motivo || "")
            + "</li>";
        }).join("")
      + (ocultas ? "<li>" + ocultas + " linea(s) marcadas estan ocultas por "
                   + "los filtros y no se envian.</li>" : "")
      + "</ul></details>";
  }

  /* R27: alcance y total general, arriba del todo. */
  function cabeceraHtml(pf, contexto) {
    var html = "";
    if (contexto) {
      html += "<p class='ap-alcance'>Alcance: <strong>"
        + esc(alcanceTexto(contexto)) + "</strong> lineas de la tabla.</p>";
    }
    var n = (pf.grupos || []).length;
    return html + "<p class='ap-total'><strong>Total"
      + (n > 1 ? " (" + n + " obras)" : "") + ":</strong> "
      + esc(totalesTexto(pf.totales)) + "</p>";
  }

  function noSePuedeHtml(pf) {
    var html = "<p class='ap-warn'>" + esc(pf.error || "error desconocido") + "</p>";
    if ((pf.obras || []).length) {
      html += "<ul class='ap-list'>" + pf.obras.map(function (o) {
        return "<li>" + esc(o.codigo || o.clave) + " · " + esc(o.nombre || "")
          + ": " + esc(o.lineas) + " linea(s)</li>";
      }).join("") + "</ul>";
    }
    return html;
  }

  /* F-046 (R30, R31): el aviso de reparto del dia en el modal de aprobar.
     Por dia, sus lineas ya en Sigrid o de parte aprobado (antes ->
     despues) y la decision: «Aplicar» (sv5 edita Sigrid y las lineas del
     dia se registran con el reparto nuevo) o «Mantener lo registrado». Un
     reparto no editable solo ofrece «Mantener», con su motivo. */
  var TEXTO_DECISION_REPARTO = {
    aplicar: "Aplicar: editar Sigrid y registrar con el reparto nuevo",
    mantener: "Mantener lo registrado",
  };

  function repartosHtml(repartos) {
    if (!repartos || !repartos.length) return "";
    var html = "<div class='ap-repartos'><p class='ap-warn'><strong>Reparto "
      + "de la jornada pendiente.</strong> Estas lineas cambian el reparto "
      + "de dias que ya tienen lineas en Sigrid o en partes aprobados. "
      + "Decide cada dia antes de registrar:</p>";
    repartos.forEach(function (r) {
      html += "<section class='ap-reparto' data-reparto-id=\"" + esc(r.id)
        + "\"><h4>" + esc(r.fecha) + " · recurso " + esc(r.recurso_ide)
        + "</h4><table class='ap-reparto-lineas'><thead><tr><th>Obra</th>"
        + "<th>Parte Sigrid</th><th>Tipo</th><th class='num'>Antes</th>"
        + "<th class='num'>Despues</th><th></th></tr></thead><tbody>"
        + (r.lineas || []).map(function (l) {
          return "<tr" + (l.editable ? "" : " class='ap-no-editable'")
            + "><td>" + esc(l.obra_codigo) + "</td><td>"
            + esc(l.parte_cod || (l.en_sigrid ? "?" : "sin registrar"))
            + "</td><td>" + esc(l.tipo) + (l.nueva ? " (nueva)" : "")
            + "</td><td class='num'>" + esc(l.nueva ? "—" : l.antes)
            + "</td><td class='num'>" + esc(l.despues) + "</td><td>"
            + esc(l.editable ? "" : (l.motivo || "")) + "</td></tr>";
        }).join("") + "</tbody></table>";
      if (r.motivo) html += "<p class='ap-warn'>" + esc(r.motivo) + "</p>";
      if (r.error) {
        html += "<p class='ap-ctx'>Ultimo intento: " + esc(r.error) + "</p>";
      }
      (r.opciones || []).forEach(function (op) {
        html += "<label class='ap-decision'><input type='radio' "
          + "name=\"reparto-" + esc(r.id) + "\" value=\"" + esc(op) + "\""
          + (r.opciones.length === 1 ? " checked" : "") + "> "
          + esc(TEXTO_DECISION_REPARTO[op] || op) + "</label>";
      });
      html += "</section>";
    });
    return html + "</div>";
  }

  /* F-046 (R32): las decisiones marcadas en el modal, o null si falta la
     de algun dia que admite decision. */
  function decisionesReparto(caja, repartos) {
    var out = [];
    for (var i = 0; i < (repartos || []).length; i++) {
      var r = repartos[i];
      if (!(r.opciones || []).length) continue;
      var marcada = caja.querySelector(
        "input[name=\"reparto-" + r.id + "\"]:checked");
      if (!marcada) return null;
      out.push({ id: r.id, decision: marcada.value,
                 registro_ids: r.registro_ids || [] });
    }
    return out;
  }

  /* F-046 (R32): las decisiones que viajan en una llamada: las de los
     repartos con alguna linea entre `ids`, y cada una UNA sola vez (el
     servidor rechaza la de un reparto ajeno a la seleccion). */
  function decisionesPara(decisiones, ids, enviadas) {
    var de = {};
    (ids || []).forEach(function (i) { de[i] = true; });
    return (decisiones || []).filter(function (d) {
      if (enviadas[d.id]) return false;
      var mia = (d.registro_ids || []).some(function (i) { return de[i]; });
      if (mia) enviadas[d.id] = true;
      return mia;
    }).map(function (d) { return { id: d.id, decision: d.decision }; });
  }

  /* F-046 (R33-R35): lo que paso con cada reparto decidido. */
  var TEXTO_ESTADO_REPARTO = {
    aplicado: "aplicado en Sigrid",
    pendiente: "NO aplicado: sigue pendiente",
    aplicando: "sin confirmar (Sigrid no respondio): vuelve a aprobar para "
      + "reintentarlo",
    rechazado: "se mantiene lo registrado; el dia se recalculara antes de "
      + "registrar sus lineas",
  };

  function resultadoRepartosHtml(repartos) {
    if (!repartos || !repartos.length) return "";
    return "<div class='ap-repartos-res'>" + repartos.map(function (r) {
      return "<p class='" + (r.ok ? "ap-ctx" : "ap-warn") + "'>Reparto "
        + esc(r.id) + ": " + esc(TEXTO_ESTADO_REPARTO[r.estado] || r.estado)
        + (r.error ? " — " + esc(r.error) : "") + "</p>";
    }).join("") + "</div>";
  }

  /* F-056 (R9-R13, R44): el aviso de franquicia de extras en el modal de
     aprobar. Por trabajador y periodo: X, E (en Sigrid) y las extras de
     esta aprobacion, A estimado («antes → despues» si ya hay linea), dia,
     obra y parte, y la decision. Lo que no se puede ajustar sale con su
     motivo y sin decision; el aviso de R44 no bloquea. */
  var TEXTO_DECISION_FRANQUICIA = {
    ajustar: "Ajustar: crear la linea de ajuste en Sigrid al terminar el "
      + "registro",
    no_ajustar: "No ajustar (se puede cambiar despues)",
    recalcular: "Recalcular la linea de ajuste con los datos de ahora",
    mantener: "Mantener la linea de ajuste como esta",
  };

  function numFranquicia(v) {
    return (v === null || v === undefined || v === "") ? "—" : String(v);
  }

  function franquiciasHtml(bloque) {
    if (!bloque || (!bloque.aviso && !(bloque.items || []).length)) return "";
    var html = "<div class='ap-franquicias'><p><strong>Franquicia de horas "
      + "extra.</strong> Las extras del periodo por encima de la franquicia "
      + "se descuentan con una linea de ajuste en Sigrid.</p>";
    if (bloque.aviso) {
      html += "<p class='ap-warn'>" + esc(bloque.aviso) + "</p>";
    }
    (bloque.items || []).forEach(function (it) {
      var obra = it.obra ? (it.obra.codigo || it.obra.ide) : null;
      var tieneActual = it.actual !== null && it.actual !== undefined;
      html += "<section class='ap-franquicia' data-clave=\"" + esc(it.clave)
        + "\"><h4>" + esc(it.nombre || ("recurso " + it.recurso_ide))
        + " · periodo " + esc(it.periodo) + " (" + esc(it.inicio) + " a "
        + esc(it.fin) + ")</h4><table class='ap-franquicia-datos'><tbody>"
        + "<tr><th>Franquicia (X)</th><td>" + esc(numFranquicia(it.franquicia))
        + (it.franquicia_estado && it.franquicia_estado !== "activa"
           ? " (" + esc(it.franquicia_estado) + ")" : "") + "</td></tr>"
        + "<tr><th>Extras en Sigrid (E)</th><td>" + esc(numFranquicia(it.extras))
        + (it.extras_pendientes
           ? " + " + esc(it.extras_pendientes) + " de esta aprobacion" : "")
        + "</td></tr><tr><th>Ajuste (A)</th><td>"
        + (tieneActual ? esc(numFranquicia(it.actual)) + " → " : "")
        + esc(numFranquicia(it.objetivo)) + "</td></tr>"
        + "<tr><th>Dia</th><td>" + esc(numFranquicia(it.dia)) + "</td></tr>"
        + "<tr><th>Obra</th><td>" + esc(numFranquicia(obra))
        + (it.partida_cod ? " · " + esc(it.partida_cod) : "") + "</td></tr>"
        + "<tr><th>Parte Sigrid</th><td>" + esc(numFranquicia(it.parte_cod))
        + "</td></tr></tbody></table>";
      if (it.motivo) html += "<p class='ap-warn'>" + esc(it.motivo) + "</p>";
      (it.decisiones || []).forEach(function (op) {
        html += "<label class='ap-decision'><input type='radio' "
          + "name=\"franq-" + esc(it.clave) + "\" value=\"" + esc(op) + "\"> "
          + esc(TEXTO_DECISION_FRANQUICIA[op] || op) + "</label>";
      });
      html += "</section>";
    });
    return html + "</div>";
  }

  /* F-056 (R13, R15): las decisiones marcadas, o null si falta la de
     algun trabajador que la pide. */
  function decisionesFranquicia(caja, bloque) {
    var out = [];
    var items = (bloque && bloque.items) || [];
    for (var i = 0; i < items.length; i++) {
      var it = items[i];
      if (!it.pide_decision) continue;
      var marcada = caja.querySelector(
        "input[name=\"franq-" + it.clave + "\"]:checked");
      if (!marcada) return null;
      out.push({ recurso_ide: it.recurso_ide, periodo: it.periodo,
                 decision: marcada.value,
                 registro_ids: it.registro_ids || [] });
    }
    return out;
  }

  /* F-056 (R13): «Registrar» no se habilita hasta que cada trabajador del
     bloque que pide decision la tenga. */
  function vigilarDecisionesFranquicia(caja, bloque) {
    var pide = ((bloque && bloque.items) || []).some(function (it) {
      return it.pide_decision;
    });
    var boton = caja.querySelector(".ap-actions .btn.ok");
    if (!pide || !boton) return;
    function revisar() {
      boton.disabled = decisionesFranquicia(caja, bloque) === null;
    }
    caja.addEventListener("change", revisar);
    revisar();
  }

  /* F-056 (R15): las decisiones que viajan en una llamada: las de los
     trabajadores con alguna linea entre `ids`, y cada una UNA sola vez
     (el servidor rechaza la de una clave ajena a la seleccion). */
  function franquiciasPara(decisiones, ids, enviadas) {
    var de = {};
    (ids || []).forEach(function (i) { de[i] = true; });
    return (decisiones || []).filter(function (d) {
      var clave = d.recurso_ide + "|" + d.periodo;
      if (enviadas[clave]) return false;
      var mia = (d.registro_ids || []).some(function (i) { return de[i]; });
      if (mia) enviadas[clave] = true;
      return mia;
    }).map(function (d) {
      return { recurso_ide: d.recurso_ide, periodo: d.periodo,
               decision: d.decision };
    });
  }

  /* F-056 (DA22): la X de cada trabajador en el aviso, para avisar si la
     que uso sv5 al aplicar es otra. */
  function xAvisoDe(bloque) {
    var x = {};
    ((bloque && bloque.items) || []).forEach(function (it) {
      x[it.clave] = it.franquicia;
    });
    return x;
  }

  /* F-056 (R17, DA22): lo que paso al aplicar un ajuste. */
  function resultadoFranquiciaHtml(r, xAviso) {
    var a = (r && r.ajuste) || {};
    var quien = a.recurso_ide
      ? "Recurso " + a.recurso_ide + " · " + a.periodo + ": " : "";
    if (!r || !r.ok) {
      return "<p class='ap-warn'>" + esc(quien) + "ajuste de franquicia NO "
        + "aplicado: " + esc((r && r.error) || "error desconocido")
        + ". Queda pendiente: se puede aplicar desde la vista del "
        + "trabajador.</p>";
    }
    var html = "<p class='ap-ctx'>" + esc(quien) + "ajuste de franquicia "
      + esc(a.estado) + " (A = " + esc(numFranquicia(a.ajuste))
      + (a.parte_cod ? ", parte " + esc(a.parte_cod) : "") + ")";
    if (xAviso !== null && xAviso !== undefined && a.franquicia !== null
        && a.franquicia !== undefined
        && Number(a.franquicia) !== Number(xAviso)) {
      html += ". Ojo: la franquicia en Sigrid era " + esc(a.franquicia)
        + " al aplicar (el aviso decia " + esc(xAviso) + ")";
    }
    return html + ".</p>";
  }

  /* F-056 (R17, design §3): al terminar el registro (sincrono: ya; con
     cola: cuando el sondeo deja de ver lineas `encolado`), aplica cada
     ajuste decidido y pinta el resultado. Si el modal se cierra antes, el
     ajuste queda `decidido` y la vista del trabajador ofrece «Aplicar». */
  function aplicarFranquicias(caja, decididas, sondeo, xAviso) {
    if (!decididas.length) return;
    var zona = caja.querySelector(".ap-franquicias-res");
    var inicio = Date.now();
    function pintar(html) { if (zona) zona.innerHTML += html; }
    function cuandoTermine() {
      if (!caja.isConnected) return;
      if (!sondeo().terminado && Date.now() - inicio < PLAZO_MODAL_MS) {
        setTimeout(cuandoTermine, SONDEO_MODAL_MS);
        return;
      }
      decididas.reduce(function (paso, f) {
        return paso.then(function () {
          return post("/api/franquicia/" + encodeURIComponent(f.id)
                      + "/aplicar", {}).then(function (r) {
            pintar(resultadoFranquiciaHtml(
              r, (xAviso || {})[f.recurso_ide + "|" + f.periodo]));
          }).catch(function (e) {
            pintar(resultadoFranquiciaHtml({ ok: false, error: String(e) },
                                           null));
          });
        });
      }, Promise.resolve());
    }
    cuandoTermine();
  }

  /* F-056 (R45, R46; DA28): «Ajustar» o «Recalcular» desde la vista del
     trabajador: `decidir` (las comprobaciones del modal) y, si sale bien,
     `aplicar` el `id` devuelto. Un 4xx ensena su error. Sin recarga nueva
     (F-043): el «Actualizar» de siempre. */
  function decidirDesdeVista(boton) {
    var decision = boton.dataset.franquiciaDecidir;
    var cuerpo = { recurso_ide: parseInt(boton.dataset.recurso, 10),
                   periodo: boton.dataset.periodo, decision: decision };
    var texto = decision === "recalcular"
      ? "Se recalculara la linea de ajuste con la franquicia y las extras de "
        + "ahora y se escribira en Sigrid."
      : "Se creara la linea de ajuste de franquicia del periodo y se "
        + "escribira en Sigrid.";
    function fallo(error) {
      modal("Ajuste de franquicia", "<p class='ap-warn'>" + esc(error)
            + "</p><p>" + botonActualizar() + "</p>",
            [{ texto: "Cerrar", onClick: cerrar }]);
    }
    modal(decision === "recalcular" ? "Recalcular el ajuste de franquicia"
                                    : "Ajustar la franquicia",
          "<p>" + esc(texto) + "</p>", [
      { texto: decision === "recalcular" ? "Recalcular" : "Ajustar",
        clase: "ok", onClick: function (cj, b) {
          b.disabled = true;
          b.textContent = "Aplicando…";
          post("/api/franquicia/decidir", cuerpo).then(function (r) {
            if (!r.ok || !r.ajuste) {
              fallo(r.error || "error desconocido");
              return null;
            }
            return post("/api/franquicia/" + encodeURIComponent(r.ajuste.id)
                        + "/aplicar", {}).then(function (ra) {
              modal("Ajuste de franquicia", resultadoFranquiciaHtml(ra, null)
                    + "<p>" + botonActualizar() + "</p>",
                    [{ texto: "Cerrar", onClick: cerrar }]);
            });
          }).catch(function (e) { fallo(String(e)); });
        } },
      { texto: "Cancelar", onClick: cerrar },
    ]);
  }

  /* F-056 (R20): «Aplicar» un ajuste decidido o con error desde la vista
     del trabajador. */
  function aplicarDesdeVista(boton) {
    var id = boton.dataset.franquiciaAplicar;
    modal("Aplicar el ajuste de franquicia", "<p>Se escribira la linea de "
          + "ajuste en Sigrid con la franquicia y las extras de ahora.</p>", [
      { texto: "Aplicar", clase: "ok", onClick: function (cj, b) {
          b.disabled = true;
          b.textContent = "Aplicando…";
          post("/api/franquicia/" + encodeURIComponent(id) + "/aplicar", {})
            .then(function (r) {
              // F-043 (R19, R40): sin recarga nueva; el «Actualizar» de
              // siempre recarga la vista cuando la persona quiera.
              modal("Ajuste de franquicia", resultadoFranquiciaHtml(r, null)
                    + "<p>" + botonActualizar() + "</p>",
                    [{ texto: "Cerrar", onClick: cerrar }]);
            }).catch(function (e) {
              modal("Error de red", "<p class='ap-warn'>" + esc(e) + "</p>",
                    [{ texto: "Cerrar", onClick: cerrar }]);
            });
        } },
      { texto: "Cancelar", onClick: cerrar },
    ]);
  }

  function aprobar(peticion, contexto) {
    modal("Comprobando en Sigrid…", "<p>Analizando el parte, el mes y las "
          + "lineas existentes…</p>", []);
    post("/api/aprobar/preflight", peticion).then(function (pf) {
      var excl = pf.excluidas || {};
      var conBorradas = function () {
        aprobar(Object.assign({}, peticion, { incluir_borradas: true }), contexto);
      };
      if (!pf.ok) {
        var accionesError = [{ texto: "Cerrar", onClick: cerrar }];
        if (excl.borrado_sigrid && !peticion.incluir_borradas) {
          // F-024 R25: si solo quedaban lineas borradas en Sigrid, se
          // ofrece repetir incluyendolas.
          accionesError.unshift({ texto: "Incluir las borradas en Sigrid",
                                  clase: "ok", onClick: conBorradas });
        }
        modal("No se puede registrar", noSePuedeHtml(pf), accionesError);
        return;
      }
      var grupos = pf.grupos || [];
      var conflictos = pf.conflictos || [];
      var plegar = filasListado(grupos) > (pf.umbral_plegado || 40);
      // F-025 (R19): los avisos de incidencia de todas las obras, juntos
      // y fuera del pliegue de cada obra, para que se vean siempre.
      var avisosIncid = grupos.reduce(function (todos, g) {
        return todos.concat(g.avisos_incidencia || []);
      }, []);
      // F-060 (R11): los de racha desordenada, en su propio bloque.
      var avisosRacha = grupos.reduce(function (todos, g) {
        return todos.concat(g.avisos_racha || []);
      }, []);
      var html = cabeceraHtml(pf, contexto)
        + repartosHtml(pf.repartos)                          // F-046 (R31)
        + franquiciasHtml(pf.franquicias)                    // F-056 (R13)
        + incompatiblesHtml(excl.incompatible)
        + avisosIncidenciaHtml(avisosIncid)
        + avisosRachaHtml(avisosRacha)                       // F-060 (R11)
        + grupos.map(function (g) { return grupoHtml(g, plegar); }).join("")
        + excluidasDetalleHtml(pf.excluidas_detalle,
                               contexto ? contexto.ocultas : 0);
      if (excl.dedicacion) {
        // F-019 (R17): ya publicadas en dedicacion; no viajan.
        html += "<p class='ap-ctx'><strong>" + esc(excl.dedicacion)
          + "</strong> linea(s) enviadas a dedicación no se incluyen (para "
          + "reenviarlas, «Retirar de dedicación»).</p>";
      }
      if (contexto && contexto.borradas && peticion.incluir_borradas) {
        // F-086 (R20): las borradas seleccionadas van incluidas; «No
        // incluirlas» repite el preflight sin ellas.
        html += "<div class='ap-ctx ap-borradas-incluidas'><p>"
          + contexto.borradas + " línea(s) borradas en Sigrid van "
          + "incluidas porque las seleccionaste: se volverán a escribir en "
          + "Sigrid.</p><label><input type='checkbox' "
          + "id='ap-excluir-borradas'> No incluirlas</label></div>";
      }
      if (excl.borrado_sigrid && !peticion.incluir_borradas) {
        html += "<div class='ap-ctx ap-borradas'><p><strong>"
          + excl.borrado_sigrid + "</strong> linea(s) estan borradas en "
          + "Sigrid y no se incluyen.</p><label><input type='checkbox' "
          + "id='ap-incluir-borradas'> Incluirlas (se volveran a escribir en "
          + "Sigrid)</label></div>";
      }
      var titulo = "Confirmar registro en Sigrid";
      if (conflictos.length) {
        titulo = "Confirmar: hay lineas que ya estan en Sigrid";  // F-088
      } else if ((pf.repartos || []).length) {
        titulo = "Confirmar: hay un reparto de jornada pendiente";
      } else if (((pf.franquicias || {}).items || []).some(function (it) {
        return it.pide_decision; })) {
        titulo = "Confirmar: hay un ajuste de franquicia de extras";
      }
      var cajaPf = modal(titulo, html, [
          { texto: conflictos.length ? "Registrar con lo elegido"
                                     : "Registrar", clase: "ok",
            onClick: function (cj, b) {
              // F-088 (R23, R24): pisar y anadir van por `ejecutar`.
              var dec = decisionesConflictos(cj);
              // F-046 (R32): sin decision, las lineas del dia no viajan.
              var decisiones = decisionesReparto(cj, pf.repartos);
              if (decisiones === null) {
                window.alert("Elige «Aplicar» o «Mantener lo registrado» en "
                  + "cada dia con reparto pendiente.");
                return;
              }
              // F-056 (R13): sin decision de franquicia no se registra.
              var decFranq = decisionesFranquicia(cj, pf.franquicias);
              if (decFranq === null) {
                window.alert("Elige una opcion en cada ajuste de franquicia "
                  + "de extras.");
                return;
              }
              var plan = planEnvio(grupos, dec.pisar.concat(dec.anadir));
              confirmar(peticion, plan, dec, b, contexto, decisiones,
                        { decisiones: decFranq,
                          x: xAvisoDe(pf.franquicias) });
            } },
          { texto: "Cancelar", onClick: cerrar },
        ]);
      vigilarDecisionesFranquicia(cajaPf, pf.franquicias);   // F-056 (R13)
      var incluir = cajaPf.querySelector("#ap-incluir-borradas");
      if (incluir) {
        incluir.addEventListener("change", function () {
          if (incluir.checked) conBorradas();   // repite el preflight
        });
      }
      var excluir = cajaPf.querySelector("#ap-excluir-borradas");
      if (excluir) {                                       // F-086 (R20)
        excluir.addEventListener("change", function () {
          if (excluir.checked) {
            aprobar(Object.assign({}, peticion, { incluir_borradas: false }),
                    contexto);
          }
        });
      }
    }).catch(function (e) {
      modal("Error de red", "<p class='ap-warn'>" + esc(e) + "</p>",
            [{ texto: "Cerrar", onClick: cerrar }]);
    });
  }

  /* F-019 (R21): «Retirar de dedicacion» de UNA linea, con el `ambito` de
     la vista (el servidor rechaza un id ajeno). Tras retirar se recarga:
     la linea vuelve a ser editable y aprobable. */
  function retirarDedicacion(registroId) {
    var peticion = {
      registro_ids: [registroId],
      ambito: ambitoDe(document.getElementById("aprobar-todo")),
    };
    modal("Retirar de dedicación", "<p>La linea dejara de estar publicada "
          + "para dedicación y quedara libre para corregirla y volver a "
          + "aprobarla.</p>", [
      { texto: "Retirar", clase: "ok", onClick: function () {
          post("/api/dedicacion/retirar", peticion).then(function (r) {
            if (r.ok) { window.location.reload(); return; }
            modal("No se pudo retirar", "<p class='ap-warn'>"
                  + esc(r.error || "error desconocido") + "</p>",
                  [{ texto: "Cerrar", onClick: cerrar }]);
          }).catch(function (e) {
            modal("Error de red", "<p class='ap-warn'>" + esc(e) + "</p>",
                  [{ texto: "Cerrar", onClick: cerrar }]);
          });
        } },
      { texto: "Cancelar", onClick: cerrar },
    ]);
  }

  /* ---------------- F-052: «Sincronizar con Sigrid» ---------------- //
     El boton pide al servidor la comparacion del periodo visible (R7) y
     pinta el panel: filtros por clase, casillas y acciones (R16). Toda
     accion se confirma con el numero de lineas ANTES de llamar (R17) y,
     al terminar, se vuelve a sincronizar (R25). Todo lo que llega del
     servidor se pinta con esc(). El resultado no se guarda (R14). */
  function etiquetasClaseSync() {
    return {
      igual: "Iguales", distinta: "Distintas",
      anulada_en_sigrid: "Anuladas en Sigrid",
      borrada_en_sigrid: "Borradas en Sigrid",
      en_sigrid_sin_registrar: "En Sigrid sin registrar",
      pendiente: "Pendientes", no_viaja: "No viajan", en_vuelo: "En vuelo",
      solo_sigrid_nuestra: "Solo en Sigrid (nuestras)",
      solo_sigrid_ajena: "Solo en Sigrid (ajenas)",
      solo_sigrid_manual: "Solo en Sigrid (manuales)",
      solo_sigrid_auxiliar: "Solo en Sigrid (auxiliares)",
    };
  }

  function etiquetasAccionSync() {
    return {
      marcar_registrada: "Marcar como registrada",
      traer_de_sigrid: "Traer las horas de Sigrid",
      a_papelera: "Mandar a la papelera",
      reaprobar: "Reaprobar",
      restaurar: "Restaurar de la papelera",
    };
  }

  /* DA13: las lineas a 0 h fuera del portal se ocultan salvo que se pida. */
  function filtrarItemsSync(items, filtro) {
    return (items || []).filter(function (it) {
      if (it.a_cero && !filtro.verACero) return false;
      return filtro.clase === "todas" || it.clase === filtro.clase;
    });
  }

  function textoDiferenciasSync(it) {
    return (it.diferencias || []).map(function (d) {
      return d.campo + ": " + num(d.portal) + " → " + num(d.sigrid);
    }).join("; ");
  }

  function accionesVisiblesSync(items) {
    var vistas = [];
    (items || []).forEach(function (it) {
      (it.acciones || []).forEach(function (a) {
        if (vistas.indexOf(a) < 0) vistas.push(a);
      });
    });
    return vistas;
  }

  function filaSyncHtml(it, idx) {
    var p = it.portal || {};
    var s = it.sigrid || {};
    var notas = (it.notas || []).slice();
    if (it.donde) notas.push("en el portal: " + it.donde);
    var sel = (it.acciones || []).length
      ? '<input type="checkbox" data-sync-sel="' + esc(idx) + '">' : "";
    return '<tr data-sync-clase="' + esc(it.clase) + '">'
      + "<td>" + sel + "</td>"
      + '<td><span class="badge sync-' + esc(it.clase) + '">'
      + esc(etiquetasClaseSync()[it.clase] || it.clase) + "</span></td>"
      + "<td>" + esc(fechaLegible(p.fecha_int || s.fecha_int)) + "</td>"
      + "<td>" + (it.portal ? "#" + esc(it.registro_id) : "—") + "</td>"
      + "<td>" + (it.portal ? esc(num(p.horas)) + " " + esc(p.hora_codigo)
                  : "—") + "</td>"
      + "<td>" + (it.sigrid ? esc(num(s.can)) + " " + esc(s.hora_cod)
                  + " <span class='muted'>(" + esc(s.hmores_ide) + ")</span>"
                  : "—") + "</td>"
      + "<td>" + esc(textoDiferenciasSync(it)) + "</td>"
      + "<td class='muted'>" + esc(notas.join(" · ")) + "</td></tr>";
  }

  function panelSyncHtml(resp, filtro, mensajeHtml) {
    var etq = etiquetasClaseSync();
    var acc = etiquetasAccionSync();
    var rec = resp.recuento || { por_clase: {}, total: 0, a_cero: 0 };
    var items = resp.items || [];
    var visibles = filtrarItemsSync(items, filtro);
    var per = resp.periodo || {};
    var h = "<div class='panel-header sync-head'><h2>Sincronizar con "
      + "Sigrid · " + esc(fechaLegible(per.desde)) + "–"
      + esc(fechaLegible(per.hasta)) + "</h2><span class='muted small'>"
      + "leído " + esc(resp.leido_at) + " · " + esc(rec.total)
      + " línea(s)</span>"
      + (resp.seco ? " <span class='badge warn' title='SINCRONIZAR_SECO: "
         + "la comparación no pasa nada a borrado_sigrid'>modo seco</span>"
         : "")
      + " <button type='button' class='btn small' data-sync-repetir>"
      + "Volver a sincronizar</button> <button type='button' "
      + "class='btn small secondary' data-sync-cerrar>Cerrar</button></div>";
    if (mensajeHtml) h += "<div class='sync-mensaje'>" + mensajeHtml + "</div>";
    var nuestras04 = items.some(function (it) {
      return it.clase === "solo_sigrid_nuestra" && it.sigrid
        && String(it.sigrid.obra_cod) === "0404";
    });
    if (nuestras04) {
      h += "<p class='ap-warn'>Obra 0404 (pruebas): sus «partes:» vienen de "
        + "bases locales y pueden chocar con ids reales; «Solo en Sigrid "
        + "(nuestras)» no es fiable aquí.</p>";
    }
    if ((resp.marcaria_borrado_sigrid || []).length) {
      h += "<p class='muted small'>Modo seco: se pasarían a borrado_sigrid "
        + esc(resp.marcaria_borrado_sigrid.length) + " línea(s): "
        + esc(resp.marcaria_borrado_sigrid.join(", ")) + ".</p>";
    }
    h += "<div class='sync-filtros'><button type='button' class='btn small"
      + (filtro.clase === "todas" ? " ok" : "") + "' data-sync-filtro='todas'>"
      + "Todas (" + esc(rec.total) + ")</button>";
    Object.keys(etq).forEach(function (c) {
      var n = (rec.por_clase || {})[c] || 0;
      if (!n) return;
      h += ' <button type="button" class="btn small'
        + (filtro.clase === c ? " ok" : "") + '" data-sync-filtro="'
        + esc(c) + '">' + esc(etq[c]) + " (" + esc(n) + ")</button>";
    });
    if (rec.a_cero) {
      h += " <label class='small'><input type='checkbox' data-sync-acero"
        + (filtro.verACero ? " checked" : "") + "> Ver las " + esc(rec.a_cero)
        + " línea(s) a 0 h de Sigrid</label>";
    }
    h += "</div>";
    var acciones = accionesVisiblesSync(visibles);
    if (acciones.length) {
      h += "<div class='sync-acciones'>";
      acciones.forEach(function (a) {
        h += '<button type="button" class="btn small ok" data-sync-accion="'
          + esc(a) + '" data-sync-alcance="seleccion">' + esc(acc[a] || a)
          + " · seleccionadas</button> ";
        if (filtro.clase !== "todas") {
          var n = visibles.filter(function (it) {
            return (it.acciones || []).indexOf(a) >= 0;
          }).length;
          h += '<button type="button" class="btn small" data-sync-accion="'
            + esc(a) + '" data-sync-alcance="clase">' + esc(acc[a] || a)
            + " · todas las de esta clase (" + esc(n) + ")</button> ";
        }
      });
      h += "</div>";
    }
    h += "<div class='table-wrap'><table class='sync-tabla'><thead><tr>"
      + "<th></th><th>Clase</th><th>Fecha</th><th>Portal</th><th>Horas "
      + "portal</th><th>Sigrid</th><th>Diferencias</th><th>Notas</th></tr>"
      + "</thead><tbody>"
      + visibles.map(function (it) {
          return filaSyncHtml(it, items.indexOf(it));
        }).join("")
      + "</tbody></table></div>";
    return h;
  }

  /* R17: lo que se va a hacer, antes de llamar al servidor. */
  function resumenAccionSyncHtml(accion, items) {
    var acc = etiquetasAccionSync();
    var h = "<p><strong>" + esc(acc[accion] || accion) + "</strong>: "
      + esc(items.length) + " línea(s).</p>";
    var muestra = items.slice(0, 10).map(function (it) {
      var p = it.portal || {};
      var s = it.sigrid || {};
      var cambio = "";
      if (accion === "traer_de_sigrid") {
        cambio = "horas " + num(p.horas) + " → "
          + (it.clase === "anulada_en_sigrid" ? 0 : num(s.can));
      } else if (accion === "marcar_registrada") {
        cambio = "estado " + (p.sigrid_estado || "sin estado")
          + " → registrado (línea " + num(s.hmores_ide) + ")";
      } else {
        cambio = etiquetasClaseSync()[it.clase] || it.clase;
      }
      return "<li>#" + esc(it.registro_id) + " · "
        + esc(fechaLegible(p.fecha_int || s.fecha_int)) + " · "
        + esc(cambio) + "</li>";
    }).join("");
    h += "<ul>" + muestra + "</ul>";
    if (items.length > 10) {
      h += "<p class='muted'>… y " + esc(items.length - 10) + " más.</p>";
    }
    if (accion === "traer_de_sigrid") {
      h += "<p class='ap-warn'>Cambia líneas ya registradas o aprobadas "
        + "(nómina y coste) y pide el recálculo de extras del día.</p>";
    }
    if (accion === "reaprobar") {
      h += "<p class='muted'>Se abrirá el modal de aprobar con estas "
        + "líneas.</p>";
    }
    return h;
  }

  function itemsAplicarSync(items) {
    return items.map(function (it) {
      return { registro_id: it.registro_id, firma: it.firma };
    });
  }

  function resultadoSyncHtml(r) {
    var h = "<p><strong>" + esc((r.aplicados || []).length)
      + "</strong> aplicada(s).</p>";
    if ((r.descartados || []).length) {
      h += "<p>No aplicadas:</p><ul>" + r.descartados.map(function (d) {
        return "<li>#" + esc(d.registro_id) + ": " + esc(d.motivo) + "</li>";
      }).join("") + "</ul>";
    }
    if (r.recalculo === "fallo") {
      h += "<p class='ap-warn'>El cambio está guardado, pero no se pudo "
        + "pedir el recálculo de extras: se hará en la siguiente pasada.</p>";
    }
    return h;
  }

  var estadoSync = { boton: null, resp: null,
                     filtro: { clase: "todas", verACero: false } };

  function ambitoSync(boton) {
    var amb = { vista: boton.dataset.vista, period: boton.dataset.period,
                mode: boton.dataset.mode || "nomina" };
    if (amb.vista === "obra") amb.obra_key = boton.dataset.obraKey;
    else amb.worker_key = boton.dataset.workerKey;
    return amb;
  }

  function pintarSync(mensajeHtml) {
    var caja = document.getElementById("sincronizar-panel");
    if (!caja || !estadoSync.resp) return;
    caja.innerHTML = panelSyncHtml(estadoSync.resp, estadoSync.filtro,
                                   mensajeHtml);
    caja.hidden = false;
  }

  function sincronizarAmbito(boton, mensajeHtml) {
    var caja = document.getElementById("sincronizar-panel");
    if (!boton || !caja) return Promise.resolve();
    estadoSync.boton = boton;
    boton.disabled = true;
    caja.hidden = false;
    caja.innerHTML = "<p class='muted'>Leyendo Sigrid y comparando…</p>";
    return post("/api/sincronizar", { ambito: ambitoSync(boton) })
      .then(function (r) {
        boton.disabled = false;
        if (!r.ok) {
          caja.innerHTML = "<p class='ap-warn'>No se pudo sincronizar: "
            + esc(r.error || "error desconocido") + "</p>";
          return;
        }
        estadoSync.resp = r;
        pintarSync(mensajeHtml);
      }).catch(function (e) {
        boton.disabled = false;
        caja.innerHTML = "<p class='ap-warn'>Error de red: " + esc(e)
          + "</p>";
      });
  }

  function seleccionSync(accion, alcance) {
    var items = (estadoSync.resp && estadoSync.resp.items) || [];
    var elegidos;
    if (alcance === "clase") {
      elegidos = filtrarItemsSync(items, estadoSync.filtro);
    } else {
      elegidos = Array.prototype.map.call(
        document.querySelectorAll("#sincronizar-panel [data-sync-sel]:checked"),
        function (c) { return items[parseInt(c.dataset.syncSel, 10)]; });
    }
    return elegidos.filter(function (it) {
      return it && (it.acciones || []).indexOf(accion) >= 0;
    });
  }

  function aplicarSync(accion, items) {
    var boton = estadoSync.boton;
    var ambito = ambitoSync(boton);
    modal("Aplicando…", "<p>Volviendo a leer Sigrid y aplicando…</p>", []);
    return post("/api/sincronizar/aplicar", {
      accion: accion, ambito: ambito, items: itemsAplicarSync(items),
    }).then(function (r) {
      if (!r.ok) {
        modal("No se pudo aplicar", "<p class='ap-warn'>"
              + esc(r.error || "error desconocido") + "</p>",
              [{ texto: "Cerrar", onClick: cerrar }]);
        return;
      }
      if (accion === "reaprobar") {
        if (r.abrir_aprobar) {
          aprobar({ registro_ids: r.aplicados, ambito: ambito,
                    incluir_borradas: !!r.incluir_borradas }, null);
        } else {
          modal("Nada que reaprobar", resultadoSyncHtml(r),
                [{ texto: "Cerrar", onClick: cerrar }]);
        }
        return;
      }
      cerrar();
      return sincronizarAmbito(boton, resultadoSyncHtml(r));   // R25
    }).catch(function (e) {
      modal("Error de red", "<p class='ap-warn'>" + esc(e) + "</p>",
            [{ texto: "Cerrar", onClick: cerrar }]);
    });
  }

  function confirmarAccionSync(accion, items) {
    if (!items.length) {
      modal("Nada seleccionado", "<p>Marca alguna línea de las que "
            + "admiten esta acción.</p>",
            [{ texto: "Cerrar", onClick: cerrar }]);
      return;
    }
    modal("Confirmar · Sincronizar con Sigrid",
          resumenAccionSyncHtml(accion, items), [
      { texto: "Aplicar a " + items.length + " línea(s)", clase: "ok",
        onClick: function () { aplicarSync(accion, items); } },
      { texto: "Cancelar", onClick: cerrar },
    ]);
  }

  /* El clic de los controles del panel; true si era suyo. */
  function clicSync(ev) {
    var b = ev.target.closest("#sincronizar-sigrid");
    if (b) {
      ev.preventDefault();
      if (!b.disabled) sincronizarAmbito(b, null);
      return true;
    }
    if (ev.target.closest("[data-sync-repetir]")) {
      ev.preventDefault();
      sincronizarAmbito(estadoSync.boton, null);
      return true;
    }
    if (ev.target.closest("[data-sync-cerrar]")) {
      ev.preventDefault();
      var caja = document.getElementById("sincronizar-panel");
      if (caja) { caja.hidden = true; caja.innerHTML = ""; }
      return true;
    }
    var f = ev.target.closest("[data-sync-filtro]");
    if (f) {
      ev.preventDefault();
      estadoSync.filtro.clase = f.dataset.syncFiltro;
      pintarSync(null);
      return true;
    }
    var a = ev.target.closest("[data-sync-accion]");
    if (a) {
      ev.preventDefault();
      confirmarAccionSync(a.dataset.syncAccion,
                          seleccionSync(a.dataset.syncAccion,
                                        a.dataset.syncAlcance));
      return true;
    }
    return false;
  }

  ready(function () {
    document.addEventListener("click", function (ev) {
      if (clicSync(ev)) return;                          // F-052
      var decidirF = ev.target.closest("[data-franquicia-decidir]");
      if (decidirF) {                                      // F-056 (R45)
        ev.preventDefault();
        decidirDesdeVista(decidirF);
        return;
      }
      var aplicarF = ev.target.closest("[data-franquicia-aplicar]");
      if (aplicarF) {                                      // F-056 (R20)
        ev.preventDefault();
        aplicarDesdeVista(aplicarF);
        return;
      }
      var retirar = ev.target.closest(".retirar-dedicacion");
      if (retirar) {
        ev.preventDefault();
        retirarDedicacion(parseInt(retirar.dataset.registroId, 10));
        return;
      }
      var linea = ev.target.closest(".aprobar-linea");
      if (linea) {
        ev.preventDefault();
        // R9: solo su linea, aunque este seleccionada, y sin `ambito`.
        var porLinea = { registro_ids: [parseInt(linea.dataset.registroId, 10)] };
        // F-024: «Reaprobar» una linea borrada en Sigrid la incluye.
        if (linea.dataset.incluirBorradas === "1") porLinea.incluir_borradas = true;
        aprobar(porLinea, null);
        return;
      }
      if (ev.target.closest("#comprobar-sigrid")) {
        ev.preventDefault();
        comprobarBoton();
        return;
      }
      if (ev.target.closest("[data-sigrid-actualizar]")) {
        ev.preventDefault();
        window.location.reload();
        return;
      }
      var todo = ev.target.closest("#aprobar-todo");
      if (todo) {
        ev.preventDefault();
        if (todo.disabled) return;
        // F-022 (R6, R8): lo seleccionado y visible, lo visible o toda la
        // tabla, siempre con el `ambito` de la vista (tambien al repetir).
        var c = conjuntoAprobacion();
        if (!c.ids.length) return;
        var peticion = { registro_ids: c.ids, ambito: ambitoDe(todo) };
        // F-086 (R19): las borradas en Sigrid seleccionadas, incluidas.
        if (c.borradas) peticion.incluir_borradas = true;
        aprobar(peticion, c);
      }
    });
    document.addEventListener("change", function (ev) {
      if (ev.target.closest("[data-sync-acero]")) {      // F-052 (DA13)
        estadoSync.filtro.verACero = ev.target.checked;
        pintarSync(null);
      }
    });
    document.addEventListener("lineas:cambio", actualizarBoton);
    actualizarBoton();
    comprobarVista();                          // R18
    vigilarEncoladas(idsPorEstado("encolado")); // R30
  });
})();


/* ==================================================================== *
 * Barra de scroll horizontal DUPLICADA encima de las tablas anchas
 * (matriz y lineas del periodo): evita tener que bajar al final de la
 * pagina para desplazarse a la derecha. Sincronizada en ambos sentidos.
 * ==================================================================== */
(function () {
  "use strict";

  function ready(fn) {
    if (document.readyState !== "loading") fn();
    else document.addEventListener("DOMContentLoaded", fn);
  }

  function anadirBarra(el) {
    if (!el || el.dataset.topScroll === "1") return;
    el.dataset.topScroll = "1";
    var bar = document.createElement("div");
    bar.className = "scroll-top";
    var inner = document.createElement("div");
    bar.appendChild(inner);
    el.parentNode.insertBefore(bar, el);

    function sync() {
      inner.style.width = el.scrollWidth + "px";
      bar.style.display = (el.scrollWidth > el.clientWidth + 2)
        ? "block" : "none";
    }
    sync();
    window.addEventListener("resize", sync);
    if (window.ResizeObserver) {
      try { new ResizeObserver(sync).observe(el); } catch (e) { /* noop */ }
    }
    // Re-medir cuando la tabla cambie (filtros, filas ocultas...).
    if (window.MutationObserver) {
      try {
        new MutationObserver(sync).observe(el, {
          childList: true, subtree: true, attributes: true,
        });
      } catch (e) { /* noop */ }
    }

    var lock = false;
    bar.addEventListener("scroll", function () {
      if (lock) return;
      lock = true; el.scrollLeft = bar.scrollLeft; lock = false;
    });
    el.addEventListener("scroll", function () {
      if (lock) return;
      lock = true; bar.scrollLeft = el.scrollLeft; lock = false;
    });
  }

  ready(function () {
    document.querySelectorAll(".table-scroll, .matrix-scroll")
      .forEach(anadirBarra);
  });
})();


/* ==================================================================== *
 * F-002 · Aviso de colas 'poison' en la cabecera.
 *
 * Una peticion de registro que agota sus reintentos acaba en la cola
 * '-poison', y sus lineas se quedan en 'encolado' sin que nadie sepa por
 * que. Esto lo saca a la vista del portal, con la accion de devolverlas
 * a la cola principal (maximo 32 por clic).
 *
 * Se consulta UNA vez al cargar la pagina: no hay polling. Es un aviso
 * accesorio; si el endpoint falla o no hay colas configuradas, no se
 * pinta nada y la pagina sigue igual.
 * ==================================================================== */
(function () {
  "use strict";

  function ready(fn) {
    if (document.readyState !== "loading") fn();
    else document.addEventListener("DOMContentLoaded", fn);
  }

  function pedir(url, opciones) {
    return fetch(url, Object.assign({
      headers: { "Content-Type": "application/json" },
    }, opciones || {})).then(function (r) {
      return r.json().then(function (cuerpo) {
        return { ok: r.ok, cuerpo: cuerpo };
      });
    });
  }

  function conMensajes(colas) {
    return (colas || []).filter(function (c) {
      return (c.mensajes_aprox || 0) > 0;
    });
  }

  function total(colas) {
    return colas.reduce(function (n, c) { return n + (c.mensajes_aprox || 0); }, 0);
  }

  function filaHtml(c) {
    return '<div class="poison-fila"><span><code>' + c.cola + "</code> · "
      + "<strong>" + c.mensajes_aprox + "</strong> mensaje(s)</span>"
      + '<button type="button" class="btn small" data-poison-reencolar="'
      + c.principal + '">Reencolar (max. 32)</button></div>';
  }

  function pintar(caja, badge, panel, colas) {
    if (!colas.length) { caja.hidden = true; return; }
    badge.textContent = "⚠ " + total(colas) + " en cola muerta";
    panel.innerHTML = "<h4>Peticiones de registro paradas</h4>"
      + colas.map(filaHtml).join("")
      + '<p class="poison-nota">Fallaron y agotaron sus reintentos. '
      + "Reencolarlas es seguro: lo ya escrito en Sigrid no se duplica.</p>"
      + '<div class="poison-estado" id="poison-estado"></div>';
    caja.hidden = false;
  }

  function cargar(caja, badge, panel) {
    return pedir("/api/admin/poison").then(function (r) {
      if (!r.ok || !r.cuerpo || !r.cuerpo.habilitado) { caja.hidden = true; return; }
      pintar(caja, badge, panel, conMensajes(r.cuerpo.colas));
    });
  }

  ready(function () {
    var caja = document.getElementById("poison-aviso");
    var badge = document.getElementById("poison-badge");
    var panel = document.getElementById("poison-panel");
    if (!caja || !badge || !panel) return;

    cargar(caja, badge, panel).catch(function () { caja.hidden = true; });

    badge.addEventListener("click", function () {
      panel.hidden = !panel.hidden;
    });

    panel.addEventListener("click", function (ev) {
      var boton = ev.target.closest("[data-poison-reencolar]");
      if (!boton) return;
      var principal = boton.dataset.poisonReencolar;
      boton.disabled = true;
      boton.textContent = "Reencolando…";
      pedir("/api/admin/poison/reencolar", {
        method: "POST",
        body: JSON.stringify({ cola: principal }),
      }).then(function (r) {
        var estado = document.getElementById("poison-estado");
        if (!r.ok || !r.cuerpo.ok) {
          if (estado) {
            estado.textContent = "No se pudo reencolar: "
              + ((r.cuerpo && r.cuerpo.error) || "error desconocido");
          }
          boton.disabled = false;
          boton.textContent = "Reencolar (max. 32)";
          return;
        }
        if (estado) {
          estado.textContent = r.cuerpo.movidos + " mensaje(s) devueltos a "
            + principal + ". Quedan ~" + (r.cuerpo.restantes_aprox === null
              ? "?" : r.cuerpo.restantes_aprox) + ".";
        }
        return cargar(caja, badge, panel).then(function () {
          panel.hidden = false;
        });
      }).catch(function () {
        boton.disabled = false;
        boton.textContent = "Reencolar (max. 32)";
      });
    });
  });
})();

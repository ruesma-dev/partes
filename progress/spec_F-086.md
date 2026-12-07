# F-086 · Resumen de la spec (spec-author, 2026-11-30)

## Puesta al día 2026-12-07

**Veredicto: VIGENTE, con retoques** (solo números de línea y dos referencias a F-057/F-088;
ninguna parte, requisito ni decisión cambia). `dev` 3e90fcf integrado en la rama por merge, sin
conflictos (66 commits; en código, solo F-057 y F-088 tocan sv4).

- **F-057** (pedido de recálculo para todos los partes de la celda): toca `edicion_celda.py`
  (`partes_restantes`), `guardar_celda`/deshacer de la celda en `parte_repository.py` y sus dos
  llamadas en `app.py`. No toca `app.js`, ni plantillas, ni `_cell_label`. Parte C intacta: la
  casilla «0» llega al mismo editor y, al guardar, su recálculo incluye además los demás partes de
  la celda (añadido a §7 de `design.md`).
- **F-088** («Añadir» en conflicto): en sv4 cambia el modal de conflictos (`conflictosHtml`,
  `decisionesConflictos`, `confirmar`, `mostrarResultadoGrupos`) y, dentro de `aprobar`, el título
  y el botón con conflictos («Registrar con lo elegido»). No toca `conjuntoAprobacion`, el clic de
  `#aprobar-todo`, la casilla de borradas de F-024 ni `conBorradas`; `confirmar` sigue mandando
  `peticion.incluir_borradas`, así que «No incluirlas» (R20) viaja igual. Parte D intacta. Lo único
  nuevo: `test_f088_modal_js.py` vigila el cuerpo de `aprobar`, que la parte D amplía; pasa a la
  verificación de T10. Una borrada que entre por D4 y choque en Sigrid se decide con las tres
  opciones de F-088 (anotado en §7). `reparto_obras._estado` solo cambió el texto del conflicto.
- **Partes A y B**: ningún fichero suyo cambió (`conversion_clase.py`, plantillas, `base.html`,
  `nuevo_parte.html`, `app.js` antes de ≈4233). sv5 mantiene `MOTIVO_CODIGO_INCIDENCIA` (D9).
- **Números de línea** (todos con «≈», actualizados en `design.md`): `app.py` +2 a +37
  (vistas ≈1242/≈1399/≈1838, `undo_apply` ≈1788, `/api/partes/nuevo` ≈4304, `_INCIDENCIAS_CI`
  ≈4294); `parte_repository.py` `_cell_label` ≈853, matriz ≈1705, `lineas_para_registro` ≈2335;
  `app.js` +67 desde F-088: `conjuntoAprobacion` ≈4855, `aprobar` ≈5402 (casilla ≈5448), por
  línea ≈5904, `#aprobar-todo` ≈5924, «Aprobar seleccionadas» ≈3375. Los de `app.js` por debajo
  de ≈4233 (≈466, ≈506, ≈1379, ≈1944, ≈2448, ≈2679, ≈3485, ≈3989) no cambian.
- **Tests nombrados**: todos existen. `test_f047_r23` ganó `F088_CONFLICTOS` (descuento como
  `F084_PROBLEMAS`; la base sigue en 301): `F086_FUNCIONES` se descuenta igual (§6). `HUELLAS` no
  cambió y no contiene ninguna función que F-086 toque.
- **Decisiones D1–D9**: ninguna cambia ni se reabre.
- **Hallazgos del código**: los 8 siguen ciertos (comprobados en 3e90fcf); en el 5,
  `_INCIDENCIAS_CI` está ahora en `app.py` ≈4294.
- **Tocado**: `design.md` (números, §5 nota sobre F-088 en `aprobar`, §6 `F088_CONFLICTOS`, §7
  F-057/F-088; 220 líneas), `tasks.md` (T10 añade `test_f088_modal_js.py`), este fichero y
  `progress/current.md`. `requirements.md` sin cambios.
- **Preguntas para el humano**: las mismas de abajo (D1–D9 y las tres al líder). Nada nuevo; M0
  sigue pendiente antes de T1 y conviene pasarla hoy (sus cuentas pueden haber cambiado desde el
  2026-11-30).

---

Copia `partes-wt-f086`, rama `feature/F-086-tipo-coherente-con-el-codigo`, base `dev` 3cc6546.
Spec: `specs/F-086-tipo-coherente-con-el-codigo/` (requirements 121 líneas, design 215, tasks 14 tareas).

## Qué se hace (solo sv4)

- **A · El tipo sigue al código (R1–R11)**. Una función pura nueva, `conversion_clase.incoherencia`,
  dice si una línea no casa con su código (5 casos) y si se corrige sola. Las vistas de obra, de
  trabajador y de parte la avisan («⚠ tipo ≠ código») y, al cargar, la página manda un
  `POST /api/registros/corregir-clase` con las corregibles: el servidor las convierte con el
  `decidir` de F-085, en una transacción, con una entrada de deshacer `registro_clase` y un recálculo
  compartido, y la página avisa con «Actualizar». Además, el desplegable de una línea incoherente
  sale sin opción elegida, para que volver a elegir el mismo código lance el `PATCH` de F-085.
- **B · «Añadir línea de parte» con incidencia (R12–R14)**. Mismo selector que «Nuevo parte» (un
  fragmento de plantilla común) y la misma regla de exclusión con las horas (la función
  `wireIncidencia` pasa a ser compartida). El servidor ya lo admitía.
- **C · Casilla de 0 h (R15–R18)**. `_cell_label` da «0» cuando hay línea sin horas: con eso la
  casilla ya es `mx-pick` con su fecha, y el doble clic abre el editor de F-049. Sin cambios en la
  vista de trabajador.
- **D · «Aprobar seleccionadas» reaprueba (R19–R22)**. Con líneas marcadas, sus `borrado_sigrid`
  entran (`incluir_borradas`), con aviso en el modal y una casilla «No incluirlas». Visibles y todo,
  como hoy. El servidor no cambia.

## Decisiones abiertas (design §10), con recomendación

D1 (a) corrección sola al cargar la vista, por POST y con aviso · D2 (a) solo se corrige sola la
línea de horas con CI* con letra; los demás casos avisan · D3 (a) volver a elegir el mismo código ·
D4 (a) solo con selección explícita · D5 (a) «0» visible · D6 (a) fragmento común con la lista de hoy
· D7 (b) una sola feature · D8 (a) `estandar` · D9 (a) sv5 sin tocar.

## Rigor y frontera

`estandar`: ninguna escritura nueva en Sigrid (la parte D usa `incluir_borradas`, la vía del botón
«Reaprobar», y siempre tras el modal); la parte A escribe en `partes` por la ruta de F-085. No cruza
la frontera: `azure-apps/partes.md` sigue siendo cierto (habla de «Aprobar todo» y «visibles»).

## Riesgos

1. Deshacer la corrección automática la deja incoherente y la siguiente carga la vuelve a corregir:
   para volver a horas hay que elegir un código de horas (F-085 R4) y teclear las horas.
2. La corrección pide un recálculo: el parte queda unos segundos en espera (F-043).
3. Dos usuarios a la vez: bloqueo `FOR UPDATE`; el segundo no hace nada (R7).

## Fuera de alcance

Coherencia `normal` ↔ `extra` por el prefijo `HE`; convertir al aprobar o en sv5; migración SQL; el
texto de la guarda de sv5; editar congeladas (F-081); abrir el PDF desde una casilla con horas; un
editor de celda en la vista de trabajador.

## Hallazgos del código

1. **Punto 1**: el servidor ya convertía si recibía el mismo código (`decidir` da `cambia` para una
   línea de horas con CI*); lo que falla es que un `<select>` nativo no lanza `change` al elegir la
   opción ya elegida. Por eso D3 es solo de plantilla.
2. **Punto 4**: `omitido`, `error`, `conflicto` y `encolado` YA entran en las aprobaciones en lote
   (F-024 DA8; el listado los llama «reaprobación»). El botón «Reaprobar» solo sale en
   `borrado_sigrid`, que es lo único que el lote deja fuera (salvo la casilla del modal). La 25012
   del caso estaba `omitido` por la guarda de sv5: en lote sí viajaba, pero mientras siguiera
   incoherente sv5 la habría vuelto a omitir.
3. **Punto 3**: dos causas, no una: sin etiqueta la casilla no es `mx-pick` (el clic sube al visor
   del PDF, que tapa la casilla antes del segundo clic) y tampoco lleva `data-fecha` (el editor
   mandaría fecha vacía: 422 de F-049 R11).
4. Un clic en una casilla CON horas nunca abre el PDF: el filtro por día corta la propagación
   (`_setupDaySelection`, `stopProp` true). El cursor de mano y el contorno de `mx-cell-pdf`
   prometen algo que solo pasa en las casillas en blanco. Leído en el código, no probado en el
   navegador; fuera de alcance.
5. `_INCIDENCIAS_CI` (`app.py` ≈4294 a 2026-12-07) repite `config/incidencias.yaml` y la lista de
   `nuevo_parte.html` tiene otros nombres («Baja enfermedad común» frente a «Baja por enfermedad o
   accidente no laboral»). D6 (b) lo unificaría; no se toca.
6. Una línea `normal` con un código `HE*` (o `extra` con `HL*`) tampoco casa con su código, y sv5
   escribiría por el tipo (`_elegir(laborables, …)`). No es lo que pidió el humano; si M0 lo
   justifica, feature aparte. Consulta de lectura sugerida: activas con `NOT es_incidencia AND
   tipo_hora = 'normal' AND UPPER(TRIM(hora_codigo)) LIKE 'HE%'`.
7. Precedente de R10: F-024 ya escribe en `partes` desde un POST lanzado al cargar la vista
   (`comprobarVista`), y su DA9 eligió avisar con «Actualizar» en vez de recargar sola.
8. `test_f047_r23` cuenta las funciones con nombre de `app.js`: la función nueva va en una tupla
   `F086_FUNCIONES`, como `F084_PROBLEMAS`. Ninguna función tocada está en sus `HUELLAS`.

## Preguntas para el líder

1. Pasar M0 (design §8, solo lectura) antes de T1: las cuentas (2) y (3) dicen si D2 importa y la
   (4) cuántas `borrado_sigrid` hay hoy.
2. Confirmar con el humano en qué estado estaba la línea que «Aprobar seleccionadas» no reaprobó
   (si era `borrado_sigrid`, D4 lo arregla; si era `omitido`, ya viajaba y la omitió sv5 por la
   guarda).
3. D1 (a) avisa con «Actualizar» en vez de recargar sola (F-024 DA9); si el humano prefiere la
   recarga inmediata (como F-085 R13), es un cambio de una línea en R10.

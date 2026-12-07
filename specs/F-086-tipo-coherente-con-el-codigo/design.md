# F-086 · Diseño

**Nivel de rigor: `estandar`** (D8). Ningún disparador de «Niveles de rigor» (`CHECKPOINTS.md`):
no hay escritura nueva en Sigrid ni en lo compartido (sv5 no cambia; la parte D usa la vía de hoy,
`incluir_borradas`, la misma del botón «Reaprobar» y de la casilla de F-024, y siempre tras el modal
de confirmación), ni contrato público, seguridad, dinero o puerta. La parte A escribe en la base
`partes` (propia, no compartida) por la misma ruta que F-085, como cualquier edición del portal.
Si el humano elige D4 (b) o D1 (c), D8 propone reconsiderarlo.

## 1. Contexto y causa (contrastado con `dev` 3cc6546; números puestos al día con `dev` 3e90fcf, 2026-12-07)

- **Punto 1**. La 25012 (0678, recurso 2777451, 18/11) tenía `hora_codigo` CIA puesto antes de F-085,
  `tipo_hora normal`, `es_incidencia false`. El `<select class="combo-hora">` se pinta con
  `data-current` = su `hora_ide` y `buildOptions` (`app.js` ≈466) preselecciona CIA; un `<select>`
  nativo no lanza `change` al elegir la opción ya elegida, así que `onChange` (≈506) no llamó al
  `PATCH`. Si lo hubiera llamado, el servidor sí convertía: `decidir` (`conversion_clase.py` ≈81) da
  `cambia` para una línea de horas con un CI* con letra, también si el código es el mismo. Nada más
  revisa la clase de una línea ya guardada: la vista solo mira `es_incidencia`
  (`obra_detail.html` ≈239) y sv5 la omite con `MOTIVO_CODIGO_INCIDENCIA` (F-085 R19). Hoy no hay
  más líneas así (M0 (1) de F-085: 0 filas el 2026-11-30); el arreglo es para que no vuelva a pasar.
- **Punto 2**. `#addline-modal` (`base.html` ≈83–147) solo tiene Ordinarias y Extra; `wireAddLine`
  (`app.js` ≈2679) no manda `incidencia_codigo`. `/api/partes/nuevo` (`app.py` ≈4304) ya lo admite
  (`_INCIDENCIAS_CI`, exclusión con horas y el 400 «Pon horas… o elige una incidencia»).
  «Nuevo parte» lo tiene (`nuevo_parte.html` ≈75, lista fija de 7 letras) con la exclusión en
  `wireIncidencia`, anidada en `wireNuevoParte` (≈2448) y atada a sus ids.
- **Punto 3**. `_cell_label` (`parte_repository.py` ≈853) da «» si ordinarias y extra suman 0 y no
  hay incidencia. La plantilla (`obra_detail.html` ≈140–145) pone `mx-pick`, `data-fecha` y
  `data-trabajador` solo `{% if c.label %}`; `data-regs` y `data-parte-pdf` sí salen. El clic en una
  `mx-pick` lo coge el filtro por día con `stopPropagation` (`_setupDaySelection`, ≈1379, `stopProp`
  true para la matriz); sin `mx-pick`, sube a `wirePdfModal` (≈1944) y abre el PDF, que tapa la
  casilla antes del segundo clic: el `dblclick` (≈3989) no llega. Aunque llegara, sin `data-fecha` el
  editor mandaría fecha vacía (F-049 R11: 422). Vista de trabajador: su calendario (`cal-day`) no
  tiene editor ni PDF por día; no pasa.
- **Punto 4**. `lineas_para_registro` (`parte_repository.py` ≈2335) excluye siempre `registrado` y
  `borrado_sigrid` salvo `incluir_borradas` (F-024 R22, DA7); `omitido`, `error`, `conflicto` y
  `encolado` ya viajan en lote y el listado los llama «reaprobación» (`reparto_obras.py` ≈164). El
  botón «Reaprobar» solo sale en `borrado_sigrid` (`obra_detail.html` ≈306) y manda
  `incluir_borradas`; «↻» (omitido, error) y «Revisar» (conflicto) aprueban la línea sin más. En lote
  (`#aprobar-todo`, y «Aprobar seleccionadas» que lo pulsa, `app.js` ≈3375, ≈5924) la borrada queda
  fuera salvo la casilla del modal (`aprobar` ≈5448).

## 2. Parte A · el tipo sigue al código (sv4)

**Modificar**
- `application/services/conversion_clase.py`: `Incoherencia(tipo, convertible, texto)` (frozen),
  `TIPOS_CONVERTIBLES = ("a_incidencia",)` (D2 la amplía) e `incoherencia(*, es_incidencia,
  incidencia_codigo, tipo_hora, hora_codigo, tabla)` (puro; R1): reusa `es_codigo_fin`,
  `es_codigo_incidencia`, `tipo_hora_de_codigo` y `_letra`. Textos: `a_incidencia` «Código de
  incidencia (<cod>) en una línea de horas: pasa a incidencia <letra>»; `fin` =
  `MOTIVO_CIZ_NO_SE_ELIGE`; `sin_letra` = `motivo_sin_letra`; `otra_letra` «El código <cod> es de la
  incidencia <letra>, no de <actual>: elige el código»; `horas_en_incidencia` «Incidencia con un
  código de horas (<cod>): elige el código». Sin datos personales.
- `infrastructure/database/parte_repository.py`:
  - Sin acción de deshacer nueva: es `registro_clase` (reusa la rama de `undo_last`, que ya junta
    `pares_clase` de varias líneas, y la de `undo_apply` de `app.py` ≈1788).
  - `corregir_clase(self, registro_ids, *, incidencias) -> ResultadoCorreccion` (`convertidas: list[int]`,
    `saltadas: dict[int, str]`, `pares: list[tuple[int, int]]`): una sesión, `select(...).where(id.in_)
    .with_for_update()` (SQLite lo ignora); por fila, en orden de id: borrada ⇒ «en la papelera»;
    `_motivo_congelado_reg` ⇒ su motivo; `RecalculandoError` de `_exigir_sin_recalculo` ⇒ su motivo;
    `incoherencia` None ⇒ «ya es coherente»; no convertible ⇒ su `texto`. Si no, `snap =
    _reg_snapshot` + `_REG_UNDO_MARCAS`, `clase = decidir_clase(..., codigo=reg.hora_codigo)` y
    `_aplicar_clase(reg, clase)`. Con alguna convertida, UN `_record_undo(action="registro_clase",
    description=f"Corregir el tipo por el código (automático) · {n} línea(s)", registros=snaps)`.
    Ids inexistentes ⇒ «no existe» (R5–R8).
- `interface_adapters/web/app.py`:
  - `LIMITE_CORREGIR_CLASE = 500` y `POST /api/registros/corregir-clase` (`include_in_schema=False`,
    `def`): valida el cuerpo (R6), llama a `corregir_clase` con `tabla_incidencias` y, con
    `convertidas`, `_pedir_recalculo_compartido(repository.documentos_de_los_dias(pares),
    MOTIVO_CODIGO_INCIDENCIA, _actor(request))`; INFO `[clase] correccion automatica ids=%s
    documentos=%s recalculo=%s` (R9). Sin `ambito`: convertir solo arregla, y R7 descarta lo demás.
  - `_avisos_clase(registros) -> dict[int, Incoherencia]` con `tabla_incidencias`; las tres vistas
    (`trabajador_detail` ≈1242, `obra_detail` ≈1399, `parte_detail` ≈1838) lo pasan como
    `avisos_clase` (R3). Solo lee: el `GET` no escribe (R11).
- `templates/obra_detail.html`, `trabajador_detail.html`, `parte_detail.html`: en Tipo, tras la
  insignia, `<span class="badge warn clase-aviso" title="{{ texto }}">⚠ tipo ≠ código</span>`; en el
  `<tr>`, `data-clase-corregir="1"` si `convertible` y no `r.congelado` (R3). En el `<select
  class="combo-hora">` de una incoherente no congelada, `data-current=""` y la primera opción «— elige
  de nuevo el código (ahora {{ r.hora_codigo }}) —» (R4): `buildOptions` no cambia. Un contenedor
  `<div class="alert info" id="clase-aviso" hidden>` para R10.
- `static/app.js`: `corregirClaseVista()` en el `ready` del bloque del selector (≈3485, corre sin
  transfer): ids de `tr[data-clase-corregir="1"]` sin `data-congelado` ni `data-recalculando`; UN
  `fetch` POST; con `convertidas`, pinta el aviso con un botón «Actualizar» que recarga (el
  patrón de `botonActualizar` de F-024, sin depender de que haya transfer); sin ellas o con error,
  nada (R10). Se cuenta en `F086_FUNCIONES` (§6).

**Crear** (en `services/partes-front/`): `tests/test_f086_coherencia.py` (unit de `incoherencia` y punto fijo; integración con
SQLite en memoria y `TestClient`: vistas, endpoint, deshacer, recálculo con publicador falso, `GET` sin
escrituras) y `tests/test_f086_app_js.py` (node, patrón de `test_f085_conversion.py` ≈725).

## 3. Parte B · «Añadir línea de parte» con incidencia (sv4)

- **Crear** `templates/_opciones_incidencia.html`: las 8 `<option>` de hoy de `nuevo_parte.html`
  (≈78–85), tal cual. `nuevo_parte.html` las sustituye por `{% include %}` (mismo HTML) y `base.html`
  añade en `#addline-modal`, tras Ordinarias/Extra, el campo «Incidencia (excluyente con las horas)»
  con `<select id="addline-incidencia">` y el mismo `include` (R12, D6).
- `static/app.js`: `wireIncidencia` sale de `wireNuevoParte` a nivel de bloque como
  `wireIncidencia(inc, ord, ext, alCambiar)` (la exclusión de ≈2453–2468, con «hay horas» sobre sus
  `ord` y `ext`); «Nuevo parte» la llama con `updateBtn`, el diálogo UNA vez al montarse, con una
  función vacía. El número de funciones con nombre no cambia por esto. `wireAddLine.open` pone la
  incidencia a «» y lanza `change` tras fijar 8 y 0; el envío añade `incidencia_codigo` y manda horas
  0 con incidencia (R13, R14). El servidor no cambia. Tests: `tests/test_f086_anadir_linea.py` (R12 y
  R14 con `TestClient`) y `test_f086_app_js.py` (R13, R14 en node).

## 4. Parte C · la casilla de 0 h (sv4)

- `parte_repository.py`: `_cell_label(normal, extra, inc_codes, hay_lineas=False)`: sin horas, sin
  incidencia y con `hay_lineas` ⇒ «0» (D5); el resto igual (R16). La matriz (≈1705) pasa
  `hay_lineas=bool(n_ids or e_ids)`. Así `{% if c.label %}` de la plantilla ya pone `mx-pick`,
  `data-fecha` y `data-trabajador` (R15, R17) y el filtro por día y el editor la tratan como a las
  demás. `obra_detail.html` y `app.js` no cambian para esto.
- Tests en `tests/test_f086_casilla_cero.py` (repositorio y HTML con SQLite; node para el `dblclick`
  con `abrirPopupCelda` sobre la casilla). R18: HTML del calendario del trabajador igual.

## 5. Parte D · «Aprobar seleccionadas» reaprueba (sv4)

- `static/app.js`: `conjuntoAprobacion` (≈4855) añade `c.borradas` = seleccionadas visibles con
  `data-sigrid-estado="borrado_sigrid"` (solo en modo selección; si no, 0). El clic de `#aprobar-todo`
  (≈5924) manda `incluir_borradas: true` si `c.borradas` (R19). En `aprobar` (≈5402), con
  `contexto.borradas` y `peticion.incluir_borradas`, un bloque `ap-borradas-incluidas` con el texto
  de R20 y la casilla «No incluirlas», que repite `aprobar` con `incluir_borradas: false` (como
  `conBorradas` en sentido contrario); el título no cambia. La aprobación por línea (≈5904) no cambia
  (R22). Si el preflight sin ellas no deja nada, el modal «No se puede registrar» de hoy ofrece
  incluirlas. `aprobar` ya lleva lo de F-088 (`decisionesConflictos`, «Registrar con lo elegido»):
  el bloque nuevo se añade sin tocarlo, y `confirmar` ya pasa `peticion.incluir_borradas` (≈4434).
- Servidor sin cambios (R21): `reparto_obras._estado` ya da «reaprobación» con «antes:
  borrado_sigrid». Tests: node para R19, R20 y R22; integración del preflight para R21 en
  `tests/test_f086_aprobar_seleccion.py`.

## 6. Ficheros que NO se tocan, gemelos y límite de servicio

- No se tocan: sv1, sv2, sv3, sv5 (ni `MOTIVO_CODIGO_INCIDENCIA`, D9), `congelacion.py` y
  `esta_congelado` (gemelos F-024), `orm_models.py`, `clase_hora.py`, `decidir` y `_aplicar_clase`
  (se reusan tal cual), `set_registro_hora` y su endpoint, `lineas_para_registro`,
  `reparto_obras.py`, `incidencias.yaml`, `_INCIDENCIAS_CI`, `/api/partes/nuevo`, el editor de
  celda (`abrirPopupCelda`, `/api/matriz/celda`), `wirePdfModal`, `_setupDaySelection`.
- Toda la lógica nueva vive en sv4 y reusa la de F-085: ninguna copia ni gemelo nuevo (lista
  cerrada de `CLAUDE.md` sin cambios).
- `tests/test_f047_portal_parte_nuevo.py`: tupla `F086_FUNCIONES = ("corregirClaseVista",)` (y las
  que el implementer justifique), descontada como `F084_PROBLEMAS` y `F088_CONFLICTOS`; las `HUELLAS` no cambian (ninguna
  de las funciones tocadas está en ellas).

## 7. Relación con otras features

- **F-085**: R1 (único sitio de «es CI*») se respeta; su test de fuente gana `incoherencia`. R13
  (recarga tras `clase_cambiada`) sigue para el `PATCH`; la corrección al cargar avisa en vez de
  recargar (F-024 DA9). D16 no aplica a R5: una transacción para todas.
- **F-024**: R22 y DA7 se matizan solo para la selección explícita (D4); R25 (casilla en visibles y
  todo) y DA8 siguen. Su comprobación al cargar (`comprobarVista`) es el precedente de R10: un POST
  desde la página, no una escritura en el `GET`.
- **F-049**: R4 matizada (una línea a 0 h es «línea de horas»: abre el editor, E6 de su tabla).
- **F-043**: la espera manda (R7). **F-022**: el `ambito` de la aprobación no cambia.
- **F-057**: guardar desde la casilla «0» pide el recálculo también para los demás partes de la
  celda (`de_la_celda`), como cualquier casilla; nada que cambiar. **F-088**: una borrada que
  entra por D4 y choca en Sigrid se decide con sus tres opciones (Pisar, Añadir, No registrar);
  sus tests de `aprobar` (`test_f088_modal_js.py`) siguen en verde (T10).

## 8. Verificaciones manuales (`MANUAL (humano)`)

Lectura P de `partes` (solo lectura): `psql -X -v ON_ERROR_STOP=1 -c "<sql>" "host=<servidor>
dbname=partes user=<usuario> sslmode=require"`. Lectura S de Sigrid: la de F-083 §8.
Activas = `JOIN parte_documents d ON d.id = r.document_id WHERE d.is_active AND r.deleted_at_utc IS NULL`.
- **M0 (líder, producción, solo lectura, antes de T1)**: P sobre activas, agrupado por
  `COALESCE(r.sigrid_estado,'')`: (1) `NOT r.es_incidencia AND UPPER(TRIM(r.hora_codigo)) LIKE
  'CI%'` (esperado 0); (2) `r.es_incidencia AND r.hora_codigo IS NOT NULL AND
  UPPER(TRIM(r.hora_codigo)) NOT LIKE 'CI%'` (casos `horas_en_incidencia`, D2); (3)
  `r.es_incidencia AND UPPER(TRIM(r.hora_codigo)) IN ('CIV','CIE','CIA','CIP','CIF','CIH','CIM') AND
  r.incidencia_codigo IS DISTINCT FROM CASE UPPER(TRIM(r.hora_codigo)) WHEN 'CIV' THEN 'V' WHEN 'CIE'
  THEN 'B' WHEN 'CIA' THEN 'AT' WHEN 'CIP' THEN 'FJ' WHEN 'CIF' THEN 'F' WHEN 'CIH' THEN 'H' ELSE 'M'
  END` (casos `otra_letra`, D2); (4) `r.sigrid_estado = 'borrado_sigrid'` (D4). Se anotan las cuentas.
- **Preparación M1–M4**: sv4 en local contra la base `partes` y sv5 en modo pruebas
  (`$env:OBRA_PRUEBAS_FORZAR = 'true'; python main.py`, `/health` ⇒ `modo_pruebas: True` o **PARA**),
  obra 0404, marca `PRUEBA-IA`, como F-085 M1. Ctrl+F5 para recargar `app.js`.
- **M1 (punto 1; con OK expreso del humano para el `UPDATE`)**: en una línea de pruebas de la 0404,
  P en transacción `UPDATE parte_registros SET hora_codigo = 'CIA', hora_ide = <ide de CIA>,
  es_incidencia = false, tipo_hora = 'normal', incidencia_codigo = NULL WHERE id = <id> AND
  obra_codigo = '0404' AND sigrid_estado IS NULL` ⇒ `UPDATE 1` (si no, `ROLLBACK` y **PARA**). Abrir
  `/obras/<0404>` ⇒ aviso «1 línea(s) pasaron a incidencia…»; «Actualizar» ⇒ Tipo «AT · …», sin
  horas, sin «⚠ tipo ≠ código». Deshacer ⇒ vuelve a `normal` con CIA y, al recargar, se corrige otra
  vez (riesgo §9). Repetir el `UPDATE` y, sin recargar sola, elegir CIA en su desplegable (primera
  opción «— elige de nuevo… (ahora CIA) —») ⇒ recarga en AT.
- **M2 (punto 2)**: «Añadir línea de parte» en la 0404 ⇒ elegir V ⇒ horas a 0 y bloqueadas; Añadir
  ⇒ línea «V · Vacaciones». Abrir otra vez ⇒ sin incidencia, 8 y 0. Poner 4 h ⇒ incidencia
  bloqueada. Limpieza: papelera.
- **M3 (punto 3)**: una línea de pruebas a 0 h (casilla Horas de la tabla) ⇒ en la matriz, «0»;
  clic ⇒ filtra el día, sin PDF; doble clic ⇒ editor; Guardar 8 ⇒ 8. Limpieza: papelera.
- **M4 (punto 4, escribe en Sigrid en modo pruebas)**: aprobar una línea de pruebas (L1) ⇒
  `registrado`; `python prueba_escritura_sigrid.py limpiar --ejecutar` (sv5); «Comprobar en
  Sigrid» ⇒ L1 `borrado_sigrid`. Marcar L1 y otra nueva (L2) ⇒ «Aprobar seleccionadas» ⇒ el modal
  dice «1 línea(s) borradas en Sigrid van incluidas…» y lista L1 «reaprobación» ⇒ Registrar ⇒ S:
  `synckey` `partes:<L1>` y `partes:<L2>`. Repetir marcando «No incluirlas» ⇒ solo L2. Con «Aprobar
  visibles» (sin marcar) ⇒ la casilla de F-024 de hoy. Limpieza con `limpiar --ejecutar` y papelera.

## 9. Documentación, frontera y riesgos

- `docs/ARCHITECTURE.md` semántica 3 (tras el párrafo de F-085: `incoherencia`, la corrección al
  cargar y el re-elegir) y 10 (la selección explícita incluye sus borradas); test de fuente (R23).
- **¿Cruza la frontera del proyecto? No.** Ningún endpoint que consuma otro proyecto (los nuevos
  son internos del portal), ni el contrato sv4↔sv5 (mismo payload; `incluir_borradas` es de sv4),
  ni tablas, colas, variables o recursos compartidos. `azure-apps/partes.md` (≈542: «Aprobar todo y
  Aprobar visibles excluyen… salvo casilla») sigue siendo cierto: no se toca.
- **Riesgos**: (1) deshacer una corrección automática la deja incoherente y la siguiente carga la
  vuelve a corregir; para volver a horas, se elige un código de horas (F-085 R4) y se ponen las
  horas. (2) Dos usuarios a la vez: el bloqueo `FOR UPDATE` y R7 hacen que el segundo no haga nada.
  (3) La corrección pide un recálculo y deja el parte en espera (F-043) unos segundos.
  (4) Descartado convertir en el `GET` (escribe al leer, sin actor claro y con recálculo en cada
  vista) y al aprobar (el recálculo de la pareja llegaría tarde a la escritura en Sigrid).

## 10. Decisiones

| Decisión | Opciones | Recomendado | Decidido |
|---|---|---|---|
| D1 Cómo se corrige una línea de horas con CI* | (a) sola al cargar obra, trabajador o parte: la página manda `POST /api/registros/corregir-clase` y avisa con «Actualizar»; (b) aviso + botón «Convertir en incidencia» por línea; (c) el servidor la convierte en el `GET`; (d) al aprobar, antes de mandar a sv5; (e) solo D3 | (a): es lo que pidió el humano, va por la ruta de F-085 con actor, deshacer y recálculo, y no escribe en un `GET` | (a), humano 2026-12-07 («f86») |
| D2 Qué casos se corrigen solos | (a) solo `a_incidencia`; `otra_letra`, `horas_en_incidencia`, `fin` y `sin_letra` avisan; (b) (a) + `otra_letra` (sv5 ya escribe por el código); (c) también `horas_en_incidencia` (pasa a horas vacías, F-085 D3) | (a): el único sentido sin duda (sv5 lo omite siempre); M0 (2)–(3) cuenta los otros | (a), humano 2026-12-07 («f86») |
| D3 Volver a elegir el mismo código | (a) la incoherente sale sin opción elegida y con «— elige de nuevo el código (ahora <cod>) —»; (b) no | (a): solo plantilla, cubre lo que (a) de D1 no corrige solo y mantiene cierto el texto de sv5 | (a), humano 2026-12-07 («f86») |
| D4 Qué reaprueba «Aprobar seleccionadas» | (a) con selección explícita entran sus `borrado_sigrid`, con aviso y «No incluirlas»; visibles y todo, como hoy; (b) también en visibles y todo (revoca F-024 DA7); (c) solo marcar por defecto la casilla de hoy | (a): las demás que ofrecen reaprobar ya entran; respeta DA7 donde el humano no eligió línea a línea | (a), humano 2026-12-07 («f86») |
| D5 Casilla con línea a 0 h | (a) «0» y editable; (b) en blanco pero editable | (a): se ve que hay línea | (a), humano 2026-12-07 («f86») |
| D6 Opciones de incidencia del diálogo | (a) fragmento común con la lista de «Nuevo parte», tal cual; (b) sacarlas de `incidencias.yaml` en las dos | (a): sin cambiar textos de «Nuevo parte» | (a), humano 2026-12-07 («f86») |
| D7 Partir | (a) dos features: 1+4 y 2+3; (b) una | (b): las cuatro son de sv4, pequeñas e independientes | (b), humano 2026-12-07 («f86») |
| D8 Rigor | (a) `estandar`; (b) `critico` (disparador 2) | (a): ninguna escritura nueva en Sigrid | (a), humano 2026-12-07 («f86») |
| D9 Texto de la guarda de sv5 | (a) sin cambios (con D3 vuelve a ser cierto); (b) cambiarlo (toca sv5) | (a) | (a), humano 2026-12-07 («f86») |

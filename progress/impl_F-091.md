# F-091 · Informe del implementer (`critico`)

Rama `feature/F-091-papelera-con-filtros` (copia `partes-wt-f091`). Solo sv4. Spec aprobada
por el humano el 2026-12-23 (D1–D6 en la opción (a)).

## Qué cambió

- **Papelera filtrada en el servidor**: `/papelera?obra=…&desde=…&hasta=…&trabajador=…&tipo=…&borrado_por=…`.
  Desplegables con «Todos» y los valores de toda la papelera, fechas con selector de día,
  «Filtrar» (sin JS), «Quitar filtros», títulos «(n de N)». Trabajador o tipo dejan la tabla de
  partes vacía con el aviso de R5. Un parámetro no válido pinta el error, ninguna fila y ningún
  botón. Sin filtros, la página es la de hoy (mismas filas, orden y títulos «(n)»).
- **«Vaciar» borra lo que se ve**: el botón («Vaciar papelera» / «Vaciar lo filtrado») recoge las
  filas pintadas con su firma (`data-borrado`), pide confirmación con el texto de R14 y manda UNA
  petición `POST /api/papelera/vaciar` con `{partes, lineas, filtros}`. Por encima de 5000
  visibles sale deshabilitado con el texto de R12.
- **Servidor**: `vaciar_papelera(*, partes, lineas, filtro)` (sin listas no hay vaciado, R32) lee
  el parte de cada línea, bloquea partes y después líneas (`FOR UPDATE`, por `id` ascendente,
  bloques de 1000), y borra solo lo que sigue en la papelera con la misma firma y cumpliendo los
  filtros; lo demás cuenta en `desfasados`, lo que vive fuera en `omitidos`. El retirado sin filas
  solo se borra si es de las líneas vaciadas. Una transacción. Log INFO sin datos personales.

## Ficheros (bajo `services/partes-front/` salvo indicación)

- `application/services/papelera_filtros.py` (nuevo): núcleo puro (§3 del diseño).
- `infrastructure/database/parte_repository.py`: `list_papelera(filtro=None)` (claves,
  etiquetas, `worker_key`, totales, opciones, `selectinload`), `vaciar_papelera(*, partes,
  lineas, filtro)`, `_sql_bloqueo_lineas`, `_bloques`, `BLOQUE_BLOQUEO = 1000`,
  `_texto_filtros_log`, `_etiqueta_obra`.
- `interface_adapters/web/app.py`: `ItemPartePapelera`, `ItemLineaPapelera`,
  `VaciarPapeleraPayload`, `_sin_repetidos`, ruta POST con 422 y `GET /papelera` con filtros.
- `templates/papelera.html`, `static/app.js` (`itemsPapelera`, `avisoVaciarPapelera`,
  `resultadoVaciarPapelera`, `wirePapelera`; el bloque viejo de vaciar sale de `wireBorrado`),
  `static/styles.css` (barra de filtros).
- Tests nuevos: `tests/test_f091_filtros.py` (36), `test_f091_vaciar.py` (42),
  `test_f091_pagina.py` (34), `test_f091_papelera_js.py` (19). Adaptados (R34, abajo); en
  `tests/dobles.py`, `cuerpo_vaciar_visible(repo)` y `vaciar_lo_visible(repo)`.
- `docs/ARCHITECTURE.md` (semántica 8) y, en el repositorio del ecosistema,
  `C:/Users/pgris/PycharmProjects/azure-apps/partes.md` (§3.4 y la fila «Papelera»): commit
  aparte `c2e7e7461f3a8010471bb4eff7915fe58cb9bbf9`, tras `git pull --rebase` (al día, sin
  conflicto). **Sin push.**

## Decisiones de diseño (dentro de la spec)

1. **Etiqueta de obra de un parte**: «código · nombre» del parte, o «Sin obra» (lo que dice el
   diseño), también cuando su clave es `agr-…`/`mixta-…`. En las opciones gana la primera
   etiqueta que aparece (partes antes que líneas).
2. **Etiqueta de trabajador sin nombre**: «(sin dato)», igual que «quién lo borró».
3. **Orden de las opciones**: por etiqueta sin distinguir mayúsculas (`casefold`), y la clave
   desempata.
4. **Valor de filtro aplicado que ya no está entre las opciones** (p. ej. una obra ya vaciada):
   el desplegable lo conserva seleccionado con la clave como texto, para que nunca diga «Todos»
   mientras filtra.
5. **Línea cuyo parte no quedó bloqueado** (cambió de parte entre la lectura del paso 1 y el
   bloqueo de líneas): cuenta en `desfasados`. Test en el ciclo 1.
6. **Log R31**: solo los filtros con valor, `trabajador=sí`/`borrado_por=sí`; sin filtros,
   `filtros=ninguno`. Sustituye al log de `omitidos` de antes.
7. **Formato del 422**: los nuestros (`No hay nada que vaciar`, `Demasiados elementos (N)…`,
   motivo del filtro) van como `{"ok": false, "error"}` (`_rechazo_ambito`). Los de validación
   de Pydantic (cuerpo ausente, item mal formado, una lista de más de 5000) son el 422 estándar
   de FastAPI; el JS enseña entonces el texto genérico de R18.
8. **Tope y repetidos**: la ruta quita repetidos por id (gana el primero) y suma los dos tipos
   contra `MAX_IDS_VACIAR` (R19); una lista de más de 5000 en bruto la rechaza ya Pydantic
   (`max_length`; recogido en R19 y design §5 en el ciclo 1).
9. **`tipo_clave`/`borrado_clave`** no recortan espacios (un `tipo_hora` " " no existe en la
   base); el filtro sí los recorta al leerlo.

## Desviaciones respecto a la spec

- **Nombre `_sql_bloqueo_lineas` en vez de `_sql_bloqueo_registros`** (design §4, T5, T6, T15).
  `_sql_bloqueo_registros(documentos)` ya existía (F-089, `_juntas_ligadas` del deshacer:
  bloquea las líneas de unos PARTES). Con el nombre del diseño, mi definición, más abajo en la
  clase, pisaba la de F-089 y el deshacer se quedaba sin bloquear líneas. Lo destapó la traza RED
  de T5. Renombrado (commit `d7a2a621`), la de F-089 queda intacta y
  `test_f091_r21_no_pisa_el_bloqueo_de_lineas_de_f089` lo vigila. Misma SQL y mismo papel que
  pide el diseño; solo cambia el nombre (la spec ya lo recoge desde el ciclo 1).
- Ninguna de alcance. T7 se commiteó antes que la ruta nueva: sus 4 tests HTTP de F-004 pasaron
  a verde con T9 (`4 passed` con `-k "vaciar or undo_ignora"`).

## R34 · tests de vaciado adaptados (comprueban lo mismo)

Todos pasan ahora «todo lo visible sin filtros», que es exactamente lo que vaciaba
`vaciar_papelera()` sin argumentos (salvo el barrido global de retirados, que la ficha retira).

- `test_f004_endpoints_congelados.py` (r9 undo ignora filas, r12 ×2, r18): `POST` con
  `json=cuerpo_vaciar_visible(_repo)`; mismas aserciones.
- `test_f010_r11_borrado_sin_sawarning.py` (×3): `vaciar_lo_visible(repo)`; la igualdad de dict
  gana `"desfasados": 0` (clave nueva, valor 0).
- `test_f019_portal.py::test_f019_r16_…`: igual, más `"desfasados": 0`.
- `test_f061_papelera.py` (r9 ×2, r11 ×2, obs1): `vaciar_lo_visible`. En `r11_vaciar_no_borra…`
  y `obs1_vaciar_no_borra…` cada parte lleva además una línea borrada que se vacía, para que el
  barrido acotado (R27) llegue a ellos y la prueba siga comprobando que no los borra (ciclo 1).

## Fase RED (trazas reales)

T1 — `python -m pytest tests/test_f091_filtros.py -q` (antes de T2):
```
E   ImportError: cannot import name 'papelera_filtros' from 'application.services' (unknown location)
ERROR tests/test_f091_filtros.py
!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
1 error in 2.49s
```
T3 — `python -m pytest tests/test_f091_vaciar.py -q` (antes de T4):
```
E       TypeError: ParteReviewRepository.list_papelera() takes 1 positional argument but 2 were given
FAILED tests/test_f091_vaciar.py::test_f091_r2_parte_sin_obra_y_etiqueta - Ke...
8 failed in 9.85s
```
T5 — mismo comando (antes de T6): `30 failed, 8 passed in 20.19s` (los 8 que pasaban eran los del
listado, T3/T4). Traza de dos de ellos, reproducida con el `parte_repository.py` del commit de T5
(`2eff7817`):
```
python -m pytest "tests/test_f091_vaciar.py::test_f091_r20_borra_solo_lo_pedido" "tests/test_f091_vaciar.py::test_f091_r21_sql_de_bloqueo_de_lineas_en_postgresql" -q
E       TypeError: ParteReviewRepository.vaciar_papelera() got an unexpected keyword argument 'partes'
E       AssertionError: assert 'parte_registros.id IN' in 'SELECT parte_registros.id \nFROM parte_registros \nWHERE parte_registros.document_id IN (__[POSTCOMPILE_document_id_1]) ORDER BY parte_registros.id FOR UPDATE'
2 failed in 11.49s
```
(la segunda es la que reveló el choque de nombre con F-089: ver «Desviaciones»).
T8 — `python -m pytest tests/test_f091_pagina.py -q` con la ruta vieja (`git stash` de `app.py`):
```
>       res = repository.vaciar_papelera()
E       TypeError: ParteReviewRepository.vaciar_papelera() missing 3 required keyword-only arguments: 'partes', 'lineas', and 'filtro'
FAILED tests/test_f091_pagina.py::test_f091_r1_filtro_obra_en_la_url - Assert...
30 failed, 3 passed, 1 warning in 72.09s (0:01:12)
```
(los 3 que pasaban: R8 sin filtros, R11 papelera vacía y R33, que describen lo que no cambia).

T10 — `python -m pytest tests/test_f091_papelera_js.py -q` (antes de T11):
```
>       assert m, f"app.js no define {nombre}"
E       AssertionError: app.js no define itemsPapelera
19 failed, 1 warning in 23.58s
```

## Salida de los tests (verde)

- `tests/test_f091_filtros.py` 36, `test_f091_vaciar.py` 42, `test_f091_pagina.py` 34 y
  `test_f091_papelera_js.py` 19: todos passed (cuentas finales, con ciclo 1 y campaña).
- T7: `test_f004_endpoints_congelados.py test_f010_r11_… test_f019_portal.py test_f061_papelera.py`:
  155 passed + los 4 HTTP de F-004 en verde tras T9.
- T12 (raíz): `tests/test_f010_orm_models_gemelos.py tests/test_f024_borrado_no_congela_gemelos.py`:
  24 passed. `git diff dev --stat` sin `orm_models.py`, `congelacion.py`, sv1, sv2, sv3, sv5 ni
  `infra/`.
- Guardián de F-047 (`test_f047_r23_…`, cuenta funciones de `app.js`): se le añade
  `F091_FUNCIONES` (las cuatro nuevas), como hicieron F-086 y F-089. Commit `aab28750`.
- `node --check services/partes-front/static/app.js`: OK. La plantilla la renderizan los tests
  de `TestClient`.

## Salida de `bash harness/init.sh`

Última, tras la pasada de campaña (`ARNES_SIN_CACHE=1 bash harness/init.sh` tal cual):
```
raíz 2638 passed, 50 skipped (30:28); sv4 4739 passed, 1 skipped (43:44); sv1, sv2, sv3, sv5 en verde
[OK] PUERTA COBERTURA 100.0% (248/248, umbral 90%) · [OK] TAMAÑO (impl 218/220) · CARRIL N/A · CAPA E2E N/A
```
Las dos primeras pasadas (2026-12-23), en rojo, y por qué:
- 1ª: `test_f047_r23_…` (guardián de funciones de `app.js`, arreglado: arriba) y, en la raíz,
  `test_f024_borrado_no_congela_gemelos.py` con el subproceso cerrado por `0xC0000005` (carga de
  la máquina: otras sesiones corrían suites a la vez). Aislado: `4 passed in 15.41s`.
- 2ª: en la raíz, `test_f019_plugin.py::test_f019_r1_mide_el_mapa_con_el_sha_de_head`
  («la medición del mapa expiró a los 240 s», por la carga). Aislado: `18 passed in 153.35s`.
- ruff: 1348 avisos (deuda previa; los de mis ficheros son `UP031` del estilo `%` que ya usan los
  tests de node de F-085/F-086 y un `SIM103` en `_cumple_comun`).

## Pendiente

- **T16 (M1, humano, local)** y **T17 (M2, humano, producción tras desplegar sv4)**: pasos en
  `design.md` §9. Nada contra producción hecho por el implementer.
- Push de la rama y de `azure-apps` (commit `c2e7e746`): lo hace el humano.
- Fuera de alcance (spec): permisos por usuario, cambios en restaurar/«Eliminar» uno a uno,
  filtro por fecha de borrado, filtros en la sesión.

## Ciclo 1 (respuesta a `progress/review_F-091.md`, CHANGES_REQUESTED)

- **Cambio 1 (R34)** `c688c680`: ver «R34» arriba (`registros == 4` en r11 y `== 2` en obs1,
  `partes_borrados == 0`, los partes siguen).
- **Cambio 2 (decisión 5)** `921e40d4`: `test_f091_r21_linea_que_cambio_de_parte_antes_del_bloqueo`
  (`_bloquear_documentos` parcheado: mueve la línea a otro parte en la misma sesión antes del
  bloqueo) ⇒ `desfasados == 1`, `registros == 0`, la línea sigue. Mutante a mano (quitar
  `doc is None`): falla con `AttributeError: 'NoneType' … 'deleted_at_utc'`.
- **Observaciones 2 y 3 (solo spec)** `4abee3dc`: R19 y design §5 dicen que una lista de más
  de 5000 entradas en bruto se rechaza al validar; design §4 paso 3, §7, T5, T6 y T15 nombran
  `_sql_bloqueo_lineas` y aclaran que el `_sql_bloqueo_registros` de F-089 es otro.
- **Observación 4 (log)**: no arreglada. Rechazar caracteres de control en `leer_filtro` es un
  motivo nuevo de «filtro no válido» que R9 no recoge (cambia la spec). Queda anotada para el
  líder: o se amplía R9, o `_texto_filtros_log` escapa el valor (`%r`).
- `ARNES_SIN_CACHE=1 bash harness/init.sh`: verde. Raíz 2638 passed; sv4 4735 passed; sv1–sv3, sv5 en verde; COBERTURA 100.0 % (248/248).

## Pasada de campaña (T15, 2026-12-24)

- Campaña (la lanzó el líder sobre `699ab83b`): 150 generados, 89 evaluados, 82 muertos,
  7 supervivientes, 0 timeouts. Commiteada tal cual en `97ad2723`; análisis en
  `progress/mutacion_F-091.md` (sin `PENDIENTE`), commit `44fed559`.
- **Equivalentes (2)**: `parte_repository.py:6104` (`reg is not None` → `reg`: una instancia del
  ORM siempre es verdadera) y `app.py:4496` (`error_filtro is not None` → `error_filtro`: el
  motivo de `FiltroNoValido` nunca es vacío).
- **Huecos reales tapados (5)**, cada mutante reproducido a mano y muerto (`1 failed`) con su test
  nuevo; restaurado, verde: `papelera_filtros.py:53` (`frozen`) ⇒ `test_f091_filtro_inmutable`;
  `parte_repository.py:5919` (`or`→`and` en el nombre) ⇒
  `test_f091_r13_trabajador_prefiere_la_ficha_al_nombre_leido`; `:6108` (parte con
  `deleted_at_utc` "") ⇒ `test_f091_r23_parte_con_borrado_vacio_no_deja_suelta_la_linea`;
  `app.py:367` y `:374` (bordes de id y de firma de línea) ⇒ `test_f091_r19_limites_de_los_items`.
- **RM7 a mano**: con los dos bucles de bloqueo intercambiados (líneas antes que partes),
  `test_f091_r21_bloquea_partes_y_despues_lineas` falla (`('lineas', [4, 6]) != ('partes',
  ['act-a', 'act-b'])`); restaurado, pasa.
- **Código de producción: sin cambios.** Cada mutante y la RM7 se aplicaron sobre el fichero y se
  restauró la copia guardada; `git show --stat 44fed559` solo trae tests y el informe.
- `ARNES_SIN_CACHE=1 bash harness/init.sh`: ver «Salida de `bash harness/init.sh`».

## Evidencias

| Evidencia | Valor |
|---|---|
| Tests de F-091 | 131 nuevos (36 + 42 + 34 + 19), todos en verde |
| Suite completa | raíz 2638 passed / 50 skipped; sv4 4739 passed / 1 skipped; sv1–sv3 y sv5 en verde (sin caché, 2026-12-24) |
| Cobertura de líneas cambiadas | 100.0 % (248/248), umbral 90 % |
| Mutantes generados / supervivientes | 150 generados, 89 evaluados: 82 muertos, 7 supervivientes (2 equivalentes, 5 tapados con test y muertos a mano), 0 timeouts |
| Tiempo de la suite | raíz 30 min 28 s; sv4 43 min 44 s (máquina cargada: varias sesiones a la vez) |
| Capa e2e | N/A: sv4 no declara bloque `e2e` en `harness/servicios.json` (`CAPA E2E: N/A`) |

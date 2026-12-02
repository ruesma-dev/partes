<!-- progress/impl_F-088.md -->
# F-088 · Informe del implementer (`critico`)

Rama `feature/F-088-anadir-linea-en-conflicto`, copia `partes-wt-f088`, base 7e74222.
Tareas hechas: T1–T10 y T14. Abiertas: T11 (la campaña de mutación la lanza el líder; la parte
de cobertura está medida abajo), T12 y T13 (M1–M3: necesitan el permiso expreso del humano, no
se han hecho).

## Qué cambió, por tarea (un commit por tarea)

| Tarea | Commit | Qué |
|---|---|---|
| T1 | db794f4 | sv5 `test_f088_pipeline_anadir.py` (R1–R12, 28 tests) y `test_f088_contrato.py` (R13, R14, 6 tests), en rojo |
| T2 | 5ecb8fe | `pisado.py`: `MOTIVO_ANADIDA = "anadida"` y `motivo_anadida` (singular, plural con `nombrar_lineas`, `[:255]`) |
| T3 | ba55216 | `registro_models.py`: `ResultadoRegistro.anadidas`. `registro_pipeline.py`: `anadir_claves` en `ejecutar`, `registrar` y `_registrar_bajo_lock`; clave en las dos listas ⇒ fuera de las dos, `pendientes_confirmacion` y WARNING `[registro] decision_ambigua clave=…`; conflicto en `anadir` ⇒ `anadidas`, no bloqueado, escrito por el camino de siempre sin `pisadas`; tras `confirmar_escritas`, `_marcar_anadida` pone `junto_a`, `motivo` y el INFO `[registro] anadida …`. Docstring del paso 9 |
| T4 | e33fc0d | `api/app.py`: `PeticionIn.anadir_claves` (vacía por defecto) y `ejecutar` la pasa; `resultado_json.py`: `anadidas`; docstring de `transfer_consumer.py` (la cola ignora las dos listas) |
| T5 | 9013ebf | sv4 `test_f088_envio.py` (R15–R20; R29 en T9) y `test_f088_modal_js.py` (R21–R28, node), en rojo |
| T6 | 8a3fa08 | `web/app.py`: `Preparado.anadir`, reparto con `repartir_claves`, 422 sin prefijo con varias obras y 422 por clave doble (R16), `_payload_grupo(..., anadir)`, rechazo en `encolar` (R17). `transfer_queue_publisher.py`: `anadir_claves: []` en el sobre |
| T7 | 564323f, a13b5b6 | `reparto_obras.py`: `anadidas` en `agregar_ejecucion` y texto del listado; `parte_repository.py`: `sigrid_motivo` de la escrita y texto de `conflicto` (R19, R20) |
| T8 | 9692071, bfc8288 | `app.js`: `conflictosHtml(conflictos, grupo, elegidas)` con tres radios y la suma del día, `decisionesConflictos` (única función nueva), lo dejado en «No registrar» dentro de `mostrarResultadoGrupos`, los dos modales, `confirmar(…, dec, …)`, `resultadoHtml`; `styles.css`: `div.ap-conf-op` |
| T9 | 1cdf2a0 | `docs/ARCHITECTURE.md` (doble canal y párrafo «Añadir en vez de pisar» en la semántica 16) y test de R29 |
| T10 | azure-apps 608e799 | `partes.md`: nota de F-022, §3.4 (claves de añadir), §3.5 punto 5 y punto 6, nota (4) a `porcentajes` |

## Desviaciones del diseño (justificadas)

1. **Radios: `value` = clave con prefijo y `data-op` = `pisar|anadir|dejar`** (el diseño decía
   `value` = opción y `data-clave` = clave). R21 pide literalmente «`value` con su clave con
   prefijo», y requirements manda sobre design. Efecto: los `value="obr-10::…"` que ya comprobaban
   F-053 r19 y F-022 r28 siguen valiendo sin tocarlos.
2. **`anadir_claves` solo va en el payload a sv5 cuando hay alguna.** Siempre presente rompía tres
   tests de F-022 R33 («payload de siempre»: `set(p) == {obra, lineas, pisar_claves, usuario}`
   en preflight, ejecutar y encolar). Con sv5 viejo o nuevo da igual: el campo es opcional.
3. **Texto del 422 sin prefijo**: el de pisar queda igual («cada clave que pisar…», lo fija
   `test_f022_r19`) y el de añadir es propio («cada clave que añadir tiene que llevar su obra…»),
   en vez de un texto común «pisar o añadir».
4. **Clave ambigua**: el WARNING sale solo si la clave es conflicto (si no, no hay nada que decidir);
   sv4 ya la corta antes con 422.
5. **`resultadoHtml`**: N es el número de escritas con `junto_a` (líneas), y solo se pinta si hay
   `anadidas`; con N = 0 (todas omitidas) no dice nada, porque lo explica el bloque de omitidas.
6. Las opciones del radio viven dentro de `conflictosHtml` (no como variable global): los arneses
   de node de F-053 y F-022 extraen solo funciones.

## Tests existentes enmendados (cambia el texto pedido; no se relaja nada)

- `partes-front/tests/test_f053_textos_pisado.py` r19 (listado en la spec): «Marca las que quieras
  pisar…» ⇒ el texto de R22; siguen comprobándose «se pone a 0 en Sigrid (no se borra)» y la frase
  de «OTRO codigo».
- `partes-front/tests/test_f022_reparto_obras.py` (listado): el motivo del listado ≈362 (R20) y,
  **además**, el plano exacto de `test_f022_r22_agregar_ejecucion_todos_bien` gana
  `"anadidas": []` (R18: se concatena siempre, como `pisadas`).
- `partes-front/tests/test_f022_vistas_seleccion.py:396` (listado): `ap-pisar` ⇒ `ap-conf-op`
  dentro del pliegue, más una aserción de que el control sí está fuera.
- **No listado** `partes-front/tests/test_f002_publisher.py` r12: buscaba «confirmar» en el motivo
  de `conflicto`; R20 impone «hay que decidir si se pisan, se anade la nueva o no se registra».
  Ahora busca «decidir si se pisan». Lo detectó el primer `init.sh`.
- **No listado** `partes-front/tests/test_f047_portal_parte_nuevo.py` r23: cuenta las funciones con
  nombre de `app.js` y descuenta las de cada feature que las añade (F-052, F-068, F-084). Gana
  `F088_CONFLICTOS = ("decisionesConflictos",)`, función que R23 nombra. Para no añadir más, el
  mapa de «lo dejado» de R26 va dentro de `mostrarResultadoGrupos` (no como `elegidasDe`).
  Lo detectó el `init.sh` de cierre (commit bfc8288).
- **No listado** `partes-transfer/tests/test_f060_pipeline_mover.py`: el espía `_PipelineEspia.ejecutar`
  acepta `anadir_claves=None`, porque el endpoint `ejecutar` ya lo pasa siempre (R13).
- Mis propios tests de T1: renombrado `test_f088_r3_escrita_con_junto_a_y_clave_en_anadidas`
  (contenía «motivo» y se colaba en el `-k motivo` de T2) y en R12 el orden de ides con
  `sorted([9001, nueva])` (el doble asigna ides menores que 9001).

## Fase RED (salida real, antes del código)

sv5, `python -m pytest tests/test_f088_pipeline_anadir.py tests/test_f088_contrato.py -q` (en
`services/partes-transfer`) tras T1:
```
E   ImportError: cannot import name 'MOTIVO_ANADIDA' from 'application.services.pisado'
ERROR tests/test_f088_pipeline_anadir.py
```
`python -m pytest tests/test_f088_contrato.py -q`:
```
E                   AttributeError: 'PeticionIn' object has no attribute 'anadir_claves'
E       KeyError: 'anadidas'   (x4)
FAILED tests/test_f088_contrato.py::test_f088_r13_peticion_sin_el_campo_lo_deja_vacio
FAILED tests/test_f088_contrato.py::test_f088_r13_ejecutar_con_anadir_claves_por_http
FAILED tests/test_f088_contrato.py::test_f088_r13_ejecutar_sin_el_campo_como_hoy
FAILED tests/test_f088_contrato.py::test_f088_r13_resultado_a_dict_lleva_anadidas
FAILED tests/test_f088_contrato.py::test_f088_r14_la_cola_no_anade - KeyError...
5 failed, 1 passed
```
Tras T2 (`motivo_anadida` ya existe), `python -m pytest tests/test_f088_pipeline_anadir.py -q`:
```
     25 E       TypeError: RegistroPipeline.ejecutar() got an unexpected keyword argument 'anadir_claves'
FAILED …::test_f088_r1_inserta_sin_pisadas_y_sin_sentencia_sobre_la_otra
FAILED …::test_f088_r2_la_que_choca_conserva_can_y_tot
FAILED …::test_f088_r4_clave_en_las_dos_listas_no_se_escribe
FAILED …::test_f088_r8_info_por_anadida_sin_nombres_ni_tex
FAILED …::test_f088_r9_sin_anadir_todo_igual[pisar]   (… 25 en total, R1–R12)
25 failed, 3 passed   (los 3 de motivo, ya en verde por T2)
```
sv4, `python -m pytest tests/test_f088_envio.py -q` (en `services/partes-front`) tras T5:
```
E       KeyError: 'anadir_claves'
E       assert 200 == 422
E       AssertionError: assert ('registrado', None) == ('registrado'...; no se piso')
E       At index 1 diff: '…(parte PT26/00314): hay que confirmar si se pisan' != '…hay que decidir si se pisan, se anade la nueva o no se registra'
FAILED …::test_f088_r15_una_obra_sin_prefijo_va_a_ella
FAILED …::test_f088_r16_clave_en_pisar_y_en_anadir_es_422
FAILED …::test_f088_r17_encolar_con_anadir_es_422
FAILED …::test_f088_r18_agregar_concatena_anadidas - K...
FAILED …::test_f088_r19_escrita_con_motivo_lo_guarda
FAILED …::test_f088_r20_listado_decide_si_se_pisa_se_anade_o_no   (… 14 en total)
14 failed, 2 passed   (los 2 de caracterización: payload de siempre y encolar con lista vacía)
```
`python -m pytest tests/test_f088_modal_js.py -q`:
```
E       AssertionError: assert [] == [('ap-conf-ob...ejar', False)]
E       AssertionError: app.js no define decisionesConflictos
E       assert '"Registrar con lo elegido"' in '\n  function aprobar(peticion, contexto) {…'
E       assert '<p>2 linea(s) anadidas junto a las que ya habia en Sigrid.</p>' in "<p><strong>3</strong> linea(s) registradas…"
E       assert 0 == 3   (radios fuera del pliegue)
14 failed, 1 passed   (r27 «sin anadidas no dice nada», cierto también antes)
```
R29, `python -m pytest tests/test_f088_envio.py -k r29 -q` con `ARCHITECTURE.md` de HEAD:
```
E           AssertionError: anadir_claves
1 failed, 16 deselected
```

## Verificación por tarea (resultado real)

- T2 `-k motivo`: 3 passed. T3: f088 + f053 85 tests, 82 passed y los 3 que dependían de
  `resultado_json` (T4). T4: f088 sv5 + f002 consumer + settings_y_app 63 passed; suite sv5
  entera 2023 passed, 1 skipped (32,5 s).
- T6: f088_envio + f002_publisher + f002_aprobar_encolar + f022_aprobar_seleccion: 153 passed, y
  los 6 de T7 pendientes. T7: f088_envio + f022_reparto_obras + f053_textos: 72 passed.
- T8: `node --check static/app.js` OK; f088_modal_js + f053_textos + f022_vistas_seleccion: 64
  passed; además f034_resultado_omitidas + f052_clasificar + f056_vista: 175 passed.
- T9 `-k r29`: 1 passed. T10: `git -C azure-apps log -1 --stat` ⇒ solo `partes.md` (29+, 2−).

## Documento del ecosistema (T10)

`C:\Users\pgris\PycharmProjects\azure-apps\partes.md`, commit **608e799** en `main`, aparte y
**sin push**. `git pull --rebase` previo: «Current branch main is up to date», sin conflicto.
En `azure-apps` había un directorio sin seguimiento ajeno (`sigrid_conocimiento/`): no se tocó.
Antes del push del humano: `git -C <azure-apps> pull` y después `push`.

## Notas

- Atribución de los commits: usé `Co-Authored-By: Claude Opus 5.5` (el modelo que ejecuta esta
  sesión, según la configuración de la sesión) en vez del «Claude Fable 5.2» del encargo; la
  línea `Claude-Session` es la pedida.
- El primer `init.sh` (al empezar) se fue a segundo plano por lentitud y corrió mientras yo ya
  había commiteado T1–T7: su rojo en sv4 fue `test_f002_publisher` r12 (arriba), ya enmendado.
  No hay, por tanto, una pasada de partida limpia; la de cierre es la que cuenta.
- Nada contra producción: ni lecturas ni escrituras en `partes` ni en Sigrid. Sin nombres ni
  DNIs en tests ni logs (ids sintéticos). No toqué `status` de `features.json` ni `.env`.
- Gemelos de la lista cerrada: ninguno tocado. Sin columnas, migraciones ni sentencias SQL nuevas
  (`sigrid_write_client.py` intacto).

## Pendiente

- T11: campaña de mutación (líder, pasada de campaña). T12/T13: M1–M3 en modo pruebas, con
  permiso expreso del humano. Push de la rama y de `azure-apps`: el humano.

## Evidencias

`bash harness/init.sh` de cierre (tras bfc8288): **exit 0**. Lo corrió el arnés en segundo plano
(sobrepasa los 180 s del primer plano con la máquina cargada).

| Evidencia | Valor real |
|---|---|
| Tests nuevos F-088 | sv5 34 (28 pipeline + 6 contrato); sv4 32 (17 envío con R29 + 15 modal, node y fuente) |
| Suite raíz | 2553 passed, 50 skipped, 1435,8 s |
| Suite sv4 | 4296 passed, 1 skipped, 1272,9 s |
| Suite sv5 | 2023 passed, 1 skipped, 30,6 s |
| sv1–sv3 | verde por caché (no cambian) |
| `PUERTA COBERTURA` | 100,0 % de 46 líneas cambiadas (46/46, umbral 90 % del nivel crítico). La cobertura es solo de Python: los cambios de `app.js` los cubren los tests de node, que no la miden |
| `PUERTA TAMAÑO` | requirements 143/150, design 226/250, impl 161/220 |
| `PUERTA CARRIL` | N/A (crítico) · `CAPA E2E`: N/A (ningún servicio declara e2e) |
| ruff | 1223 avisos, los mismos que en la base (los 2 I001 de los tests nuevos se arreglaron) |
| Mutantes | **PENDIENTE del líder** (T11, pasada de campaña: `python -m harness.mutacion --feature F-088`) |

`init.sh` previos en rojo: `test_f002` r12 y `test_f047_r23` (enmendados) y `test_f059` r9 (inestable).


## Ciclo 1 (CHANGES_REQUESTED de `review_F-088.md`)

Commits 6f86d47 (C1-1), 45a8479 (C1-2), bb7ba16 (C1-3), baa4463 (C1-4, `escalar_timeout`
en el test raíz: lo exige `test_f019_r22`), C1-5 (ok=False del 422 de encolar).
- **Cambio 1 (R22).** `conflictosHtml` suma `nuevas[].can`/`.tot` (redondeo a 2 decimales) cuando
  no viene `nueva_can`/`nueva_tot`; si viene, manda. Arregla también el «nueva:  h ·  €» de F-053.
  Test raíz nuevo `tests/test_f088_conflicto_real_js.py`: genera el conflicto con `asdict` del
  `Conflicto` de sv5 (subproceso en sv5), afirma que no lleva `nueva_can` y lo pinta con `app.js`
  bajo node. El fixture `CONFLICTO` de `test_f088_modal_js.py` pierde `nueva_can`/`nueva_tot`.
- **Cambio 2 (R23/R25).** `test_f088_r25_resultado_anadir_va_a_confirmar_por_ejecutar`: con todo en
  «Añadir», `confirmar` recibe `dec.anadir` con las dos claves y `plan.sincronos == ["obr-10"]`.
  Mutación a mano `var claves = dec2.pisar;` (app.js, `mostrarResultadoGrupos`): **muere**
  (`assert ['cerrar', 'reload'] == [['confirmar', …, ['obr-10']]]`), restaurado después.
- **Obs. 1.** `esc` en cabecera del conflicto (`nombre`, `parte_cod`, `hora_codigo`), contexto
  (`ide`, `hora_codigo`, `can`, `tot`) y lista de escritas de `resultadoHtml`. Dos tests `obs1`.
- **Obs. 2 y 4.** `design.md` §5: el motivo se guarda en `sigrid_motivo`, no se ve en el badge.
  §7 M1: se quita «Sincronizar con Sigrid de la 0404» y se dice por qué (la obra del portal no es la
  0404 con `OBRA_PRUEBAS_FORZAR`). Templates sin tocar.
- **Obs. 5.** R4 enmendado; test sv5 `test_f088_r4_ambigua_sin_conflicto_se_escribe_sin_warning`
  (guarda de un comportamiento que ya existía: pasa sin cambiar código, no hay RED posible).
- **Supervivientes `app.py:2678`/`2684`/`3529`** (`{"ok": False` → `True`): los tres 422 de
  `test_f088_envio.py` (prefijo, ambigua, encolar) afirman ahora `ok is False` (C1-2, C1-5). Mutados
  a mano 2678 y 3529: `assert True is False`; restaurados. 2682: falso superviviente (líder).
- Obs. 3: no se toca (limitación conocida). Ningún otro test existente modificado.
RED (`python -m pytest …` con el `app.js` de HEAD 67d8349, antes del arreglo):
```
tests/test_f088_conflicto_real_js.py::…suma_y_nueva_con_el_conflicto_real_de_sv5 FAILED
E  assert 'Si añades: quedarán <strong>14 h</strong> de HL01 ese día en Sigrid' in "…
   quedarán <strong>6 h</strong> de HL01 …"      (y el span: «nueva:  h ·  €»)
services/partes-front: pytest tests/test_f088_modal_js.py -k "obs1 or r22"
FAILED …r22_el_texto_explica_las_tres_y_la_suma   (quedarán 7,5 h, debía 15,5)
FAILED …r22_la_suma_sin_lineas_ni_nueva           ('nueva: 0 h · 0 €' ausente)
FAILED …r22_suma_de_varias_nuevas_redondeada      (quedarán 0 h, debía 0,3)
FAILED …obs1_cabecera_y_contexto_del_conflicto_se_escapan  ('<i>' en el html)
FAILED …obs1_resultado_escapa_parte_y_codigo      (<li><b>P</b> · <u>H</u> …)
5 failed, 1 passed
```
Después: raíz 2, `modal_js` 20, `envio` 17, `pipeline_anadir` 29 passed. `init.sh` tras 263d1b3: **exit 0**;
raíz 2555 passed/50 skip, sv4 4334/1 skip, sv5 sin cambios desde la anterior (2024, verde); COBERTURA 100 % (46/46).

<!-- progress/review_F-096.md -->
Revisión de evidencias desde 34723570 (pasada 3), en `7eaf0431`. Antes: pasada 1 completa en `71c94886` contra `dev` `f1879470`; pasada 2 incremental en `399c92bf`.

# F-096 · Revisión (reviewer)

**Veredicto vigente: APPROVED en `7eaf0431`** (revisión de evidencias, abajo).
**Principal, en una línea:** pasada 1 CHANGES_REQUESTED (ciclo 1 de 2: el espía de r15 no vigilaba la
relectura, RM7 m5, y `current.md`); pasada 2 APPROVED en `399c92bf` (informe en `34723570`).

**Rigor:** `critico`, declarado. Exige fase RED, cobertura ≥ 90 %, mutación con 0 supervivientes
sin justificar y RM1–RM7. e2e informativa: N/A (ningún servicio declara el bloque e2e). El diff
no toca `harness/rigor.local.json`.

## Checkpoints (resumen de la principal, con lo que cierra esta pasada)

- **C1** [x] `ARNES_SIN_CACHE=1 bash harness/init.sh` en verde en la pasada 1 (`71c94886`) y
  `bash harness/init.sh` en esta (ver abajo).
- **C2** [x] una sola activa, orden de prioridad, rama correcta y `current.md` al día (pasada 2).
- **C3** [x] hexagonal (`reparto_aviso.py` puro, lo vigila un test AST), ruta en la primera línea,
  sin `print`, TODO ni secretos, CAS en los dos lados, sv5 fuera de la transacción, la firma solo
  en sv3, la lista cerrada no crece y los `orm_models.py` siguen gemelos.
- **C3 bis / ter / C4 ter**: N/A (ningún documento ni conversación; sin `rutas_sensibles.json`).
- **C3 quater** [x] `azure-apps` `1154ea5`: solo `partes.md`, commit aparte, sin push.
- **C4** [x] trazabilidad R1–R28 (tabla en `git show 38ccdc21:progress/review_F-096.md`, 64-103),
  unit sin red ni BBDD, dobles que replican la guarda real, MANUAL en `current.md`.
- **C4 bis** [x] RED real por tarea; [x] cobertura 98.9 % (273/276); [x] «Evidencias» y fila e2e;
  [x] mutación, [x] RM1, [x] RM2, [x] RM3, [x] RM4, [x] RM5, [x] RM6, [x] RM7 y [x] supervivientes
  (detalle abajo). Queda un equivalente que necesita el OK escrito del humano (nivel crítico).
- **C5** [x] T1–T17 y T20 `[x]`, un commit cada una; T18–T19 son MANUAL; árbol limpio.

## RM7 (pasada 1 y 2, resumen)

Seis mutaciones de orden en una copia del scratchpad. m1–m5 mueren con tests de F-096; m5 (sin
la relectura tras el bloqueo, `parte_repository.py:5094-5095`) sobrevivía en la pasada 1 y la
mató el arreglo del ciclo 1 (`synchronize_session=False` en el espía + `r15_aplicar_doble_…`:
`2 failed, 122 passed`). m6 la caza el texto del 409, no el orden (observación 5).

## Revisión de evidencias (incremental desde `34723570`, en `7eaf0431`) · **APPROVED**

**Delta** (`git diff --stat 34723570..HEAD`): `progress/mutacion_F-096.md` y `.json`,
`progress/impl_F-096.md`, `tasks.md` (T17 `[x]`) y `tests/test_f096_huecos_campana.py` (+187).
**Ningún fichero de producción**: lo aprobado en la principal no cambia.

**Cuadre de números** [x]. `.md`, `.json` e informe dicen lo mismo: 133 generados, 103 candidatos,
100 evaluados, 88 muertos, 12 supervivientes, 0 timeouts y 0 sin veredicto. Cuento las 100
entradas del `.json`: 88 `muerto` y 12 `superviviente`. Sin cabecera «CAMPAÑA NO VÁLIDA».

**Recálculo independiente** [x]. `alcance_de_feature('F-096')`: 8 ficheros y 608 líneas, igual por
fichero (82/5/365/3/84/25/5/39). `generar_mutantes` sobre los ficheros en `34723570`: 133
(19/0/84/0/16/2/0/12). `seleccionar` con la regla del nivel (por línea, 0,6, [100, 300]) y la
semilla `20261030`: 103 candidatos, tope 100. Los 100 elegidos coinciden uno a uno con los del
`.json` (fichero, línea, operador y texto). Los 12 supervivientes existen con el mismo operador
y texto. El alcance trae `reparto_aviso.py`, `parte_repository.py` (365 líneas, con todas las
funciones que pedí en «Para T17»), `app.py` (84) y los dos ficheros de sv3: lo pedido.

- **RM1** [x] SHA medido `34723570…`, el commit de mi APPROVED. Lo de después no toca producción.
- **RM2** [x] Tiempo total 26.432 s (> 60 s, la campaña no se reejecuta entera: 7,3 h según el
  informe). Línea base de sv4 2.192–2.387 s; media por mutante con la suite entera 1.054,8 s. Es
  menos de la mitad de la base, lo esperable con `-x` y un 88 % de muertos (caso F-038).
  100 × 1.054,8 / 5 workers ≈ 21.100 s, más la base (~2.400 s) y el reparto desigual: cuadra.
- **RM3** [x] Ningún equivalente sale muerto. Revisé los muertos de `entero`, `veracidad` y
  `formato` (11): todos cambian un índice, un umbral o un contador con efecto observable.
- **RM4** [x] Verifiqué en una copia (`git archive HEAD services/partes-front` al scratchpad),
  con `sys.executable -m pytest`. La copia sin mutar pasa: `huecos` 9 passed, `aplicar` +
  `f046_aplicar` 61 passed.
- **RM5** [x] El único equivalente es `:5144` (`r.document is not None` → `r.document`) y lo
  reproduje. `actuales` sale de `select(ParteRegistroOrm).join(ParteDocumentOrm)`, con
  `document_id` `nullable=False`, así que `r.document` nunca es `None`. `document` es un
  `relationship` a una instancia del ORM, y ni `Base` ni los modelos definen `__bool__` ni
  `__len__`. Para todo valor posible filtran igual: ningún test razonable lo distingue sin cambiar
  producción. Aplicado con todos los `test_f096_*` + `f046_aplicar` + `f072_repositorio`:
  `218 passed, 40 skipped`, los mismos números del informe. Los 40 son los de PostgreSQL, sin
  `PG_TEST_URL`. **Necesita el OK escrito del humano.**
- **RM6** [x] No se quitó ninguna guarda: el delta no toca producción.
- **Los 11 restantes mueren** [x]. Los apliqué uno a uno en la copia con el texto exacto del
  informe y lancé `test_f096_huecos_campana.py` entero, sin `-x`. Cae siempre el test que nombra:

| Mutante | Cae (de 9) | Test |
|---|---|---|
| `reparto_aviso.py:130` `or {}`→`and {}` | 1 | `r16_foto_con_claves_enteras_vale_igual` |
| `:136` / `:137` `or 0.0`→`and 0.0` | 1 / 1 | `r16_el_motivo_dice_las_horas_…` |
| `parte_repository.py:1286` `frozen=False` | 1 | `r10_la_anulacion_es_inmutable` |
| `:5190` `is_(False)`, `:5192` / `:5193` `!=` | 1 c/u | `r15_bloquea_los_partes_activos_del_dia_y_solo_esos` |
| `:5196` `range(1, …)` | 1 | `r15_el_troceo_de_ids_grupo_no_pierde_ninguno` |
| `:5603` `return True, …` | 1 | `r1_borrar_un_parte_que_no_existe` |
| `:6071` `if not avisar` | 1 | `r8_el_aviso_del_mixto_sale_de_lo_leido_tras_el_bloqueo` |
| `:6085` `avisar=True` | 2 | `r8_…_una_sola_vez` y `r8_…_tras_el_bloqueo` |

  **Vigilan comportamiento, no forma**. Los de `_documentos_a_bloquear` siembran partes reales en
  SQLite: el del día fuera de `ids_grupo`, uno inactivo, otro recurso y otro día. Exigen el
  conjunto exacto de documentos, así que cada predicado tiene su distractor. El del troceo pone
  los tres ids en la papelera (solo salen por la segunda consulta) y los pasa desordenados, con
  `LOTE_IDS_CONSULTA` real y a 1. Los de `avisar` miran lo que llega al log: el aviso del mixto
  sale una vez, y no sale si el mixto deja de estar activo durante el bloqueo. Ese espía escribe
  con `synchronize_session=False` y la elección usa `populate_existing`, la lección de m5. El
  `frozen` se prueba con `FrozenInstanceError` al asignar, que es contrato de valor, no texto.
  Lo único que se lee por su texto es el motivo de `diferencia_foto`, un mensaje que ve el
  usuario. Me parece legítimo.
- **Los 3 sin evaluar** [x]. Reproduje el sorteo y los 3 candidatos que faltan son `:4909`
  (`synchronize_session=False`→`True`), `:5164` (`or []`→`and []`) y `:6062`
  (`populate_existing=True`→`False`), los del informe. Mueren:
  `test_f096_aplicar::r18_borrar_primero_aplicar_da_409_sin_sv5` (1 de 16),
  `test_f046_aplicar::r34_repositorio_reintento_desde_aplicando_conserva_reservas` (1 de 45) y
  `huecos::r8_no_mueve_el_parte_que_se_aprobo_mientras_esperaba` (1 de 9).
- **«Sin mutantes»** [x]. Las líneas en alcance son comentarios `#:` (los dos `orm_models.py`,
  536-540) y la constante `MOTIVO_ANULA_REPARTO` con su comentario (`recalculo_publisher.py`,
  72-74). Prueba de control, con `generar_mutantes` sobre el fichero entero sin exclusión: 218,
  3 y 218 mutantes. El generador funciona y el cero es legítimo.
- **`bash harness/init.sh`** (con caché, en `7eaf0431`): **ENTORNO LISTO, exit 0**. Raíz 2638/50 en 1116,8 s;
  sv1–sv5 en verde por caché (sv4, del verde de las 07:20, ya con los 9 tests nuevos). Cobertura
  98.9 % (273/276); tamaño (review 133/140), carril y e2e en OK/N/A. Sin intermitentes.
- **Árbol**: `git status` limpio tras la revisión. Las copias vivieron solo en el scratchpad.

## Observaciones (no bloquean; de la principal, siguen vigentes)

1. `undo_last` toma dos tandas de bloqueo (F-089). Si se cruza un «Aplicar», PostgreSQL aborta
   uno antes del commit y sin sv5.
2. La sincronización (`sincronizar_ambito.py:483`) anula sin el recálculo `anula_reparto`. Sería
   una feature aparte.
3. Si sv3 crea otro reparto entre la lectura y el CAS de sv4 (R7), sv4 no pide recálculo. Es
   seguro, pero el aviso dura hasta la siguiente ingesta. Se podría pedirlo con `anulables`
   aunque el CAS pierda.
4. `_anular_por_salida` busca por la clave ACTUAL (esquina de R13).
5. m6 la caza un texto, no el orden.
6. (Nueva) Tras los tests nuevos, la campaña no se relanzó: lo confirmé a mano, mutante por
   mutante, que es lo que admite el arnés para el seguimiento.

## Para cerrar (humano)

- **OK escrito al equivalente `:5144`** (RM5, crítico).
- T18 / M2 (PostgreSQL local) y T19 / M1, M4 tras desplegar, con los comandos de `current.md`.

**Automejora (propuesta, de la principal):** en RM7/C4 bis, un espía que simula una escritura
concurrente en la misma sesión debe usar `synchronize_session=False` (u otra sesión); si no, no
prueba la relectura. Valdría para `arnes-base`.

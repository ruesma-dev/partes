Revisión de evidencias desde 699ab83b · HEAD `7c952faa`, rama `feature/F-091-papelera-con-filtros`

# F-091 · Review (reviewer, 2026-12-24)

**Pasada principal (resumen):** APPROVED en la pasada 2, sobre `71f26dc8`/`699ab83b`. La pasada 1
fue CHANGES_REQUESTED por R34 y la decisión 5, ya corregidas. El detalle está en
`git show 699ab83b:progress/review_F-091.md`.

## Revisión de evidencias

**Veredicto: APPROVED** (SHA aprobado: `7c952faa`).

**Nivel de rigor:** `critico`, declarado en `harness/features.json`. Exige fase RED, cobertura del
90 %, mutación de un mutante por línea (60 %, tope entre 100 y 300), RM1–RM7 y
`supervivientes_maximos: 0` salvo justificación aceptada por el humano. La capa e2e es
informativa. El diff no toca `rigor.local.json`.

**Delta** (`git diff --stat 699ab83b HEAD`): `impl_F-091.md`, `mutacion_F-091.{md,json}`,
4 tests nuevos en `tests/test_f091_{filtros,pagina,vaciar}.py` y T15 marcada en `tasks.md`.
**No cambia ningún fichero de producción**: lo aprobado sigue valiendo y el alcance no se mueve.

### Lo ejecutado

- **`ARNES_SIN_CACHE=1 bash harness/init.sh` entero sobre `7c952faa`: exit 0, «ENTORNO LISTO».**
  No falló ningún test, así que no hubo que repetir ninguno aislado.

  | Suite o puerta | Resultado |
  |---|---|
  | raíz | 2638 passed / 50 skipped (33 min) |
  | sv1 / sv2 / sv3 | 81 / 622 (1 skipped) / 3370 (2 skipped) passed |
  | sv4 / sv5 | 4739 passed / 1 skipped (43 min) / 2024 passed / 1 skipped |
  | COBERTURA · TAMAÑO · CARRIL · E2E | 100,0 % (248/248, umbral 90 %) · OK · N/A por nivel · N/A |

- **Recálculo puro, por mi cuenta** (`alcance_de_feature`, `generar_mutantes`,
  `reducir_por_linea`, semilla 20261030 del JSON): 3 ficheros, 513 líneas (233 + 200 + 80), 150
  mutantes (83 + 49 + 18) y 89 candidatos. Coincide con el `.md`. **El conjunto de los 89 evaluados del JSON es idéntico, mutante a mutante
  (fichero, línea, operador y texto), al de mi sorteo.** El tope es máx(100, 0,6×89) = 100 ≥ 89,
  así que la campaña es completa.
- **Los totales cuadran en los tres documentos**: `.md`, `.json` (campo `veredicto`) e informe
  dan 150 generados, 89 evaluados, 82 muertos, 7 supervivientes, 0 timeouts y SHA `699ab83b`.
- **Los cinco huecos, en una copia de mi scratchpad** (`git archive HEAD services/partes-front`).
  Primero comprobé que los cinco tests pasan sin mutar. Después apliqué cada mutante con su texto
  exacto, ejecuté solo su test con `.venv/Scripts/python.exe -m pytest`, restauré y lo repetí.

  | Mutante | Test | Mutado / restaurado |
  |---|---|---|
  | `papelera_filtros.py:53` `frozen=False` | `test_f091_filtro_inmutable` | 1 failed / verde |
  | `parte_repository.py:5919` `or→and` | `test_f091_r13_trabajador_prefiere_la_ficha_al_nombre_leido` | 1 failed / verde |
  | `parte_repository.py:6108` veracidad | `test_f091_r23_parte_con_borrado_vacio_no_deja_suelta_la_linea` | 1 failed / verde |
  | `app.py:367` `min_length=2` | `test_f091_r19_limites_de_los_items` | 1 failed / verde |
  | `app.py:374` `max_length=65` | `test_f091_r19_limites_de_los_items` | 1 failed / verde |

- **Los dos equivalentes, comprobados.**
  - **`parte_repository.py:6104`.** `regs` solo se llena con
    `session.execute(_sql_bloqueo_lineas).scalars()`, así que `reg` es `None` o una instancia de
    `ParteRegistroOrm`. Ese modelo hereda de `DeclarativeBase` y no define `__bool__` ni
    `__len__`; ejecutado, `bool(ParteRegistroOrm())` da `True`.
  - **`app.py:4496`.** `error_filtro` es `None` o `exc.motivo`. `FiltroNoValido` solo se lanza en
    `leer_filtro` (grep en sv4, sin contar tests) y sus tres motivos son literales no vacíos; los
    provoqué y los tres dan `bool(motivo) == True`.
  - **RM5, muestra de uno elegida por mí: `:4496`.** Con el mutante aplicado,
    `test_f091_pagina.py` da 34 passed.
- **RM7 (R21: partes antes que líneas).** En la copia intercambié los dos bucles de bloqueo del
  paso 2 y ejecuté `test_f091_vaciar.py` sin `-x`, solo con los tests de F-091: 1 failed /
  41 passed. Cae `test_f091_r21_bloquea_partes_y_despues_lineas`, que es de la propia feature.
  Restaurado: 42 passed. Árbol limpio y copia borrada.

### Alcance pedido por la pasada principal

Mapeo AST (función → líneas del alcance → evaluados): **todas las funciones de la lista tienen
líneas en el alcance**. Evaluados: `leer_filtro` 5, `_es_fecha` 4, `_cumple_comun` 12,
`cumple_parte` 2, `cumple_linea` 4, `opciones` 5, `describir` 11, `fecha_iso` 2, y 1 en
`tipo_clave`, `borrado_clave`, `_ordenadas`, `_dia` y `solo_lineas`; `vaciar_papelera` 14,
`list_papelera` 4, `_texto_filtros_log` 2, `_etiqueta_obra` 2, y 1 en `_sql_bloqueo_lineas`,
`_bloques` y `BLOQUE_BLOQUEO`; `api_papelera_vaciar` 3, `GET /papelera` 4 y los dos `Item*` 2.
Lo pedido expresamente está muerto: firma (`:6086`, `:6107`), `doc is None` (`:6105`),
`deleted_at_utc` (`:6106`, `:6108`), `desfasados` (`:6061`, `:6090`, `:6114`), `error_filtro`
(`:4486-4487`) y `visibles` (`:4502`); `hay_filtro` es el equivalente. **Sin mutantes aunque en
alcance:** `a_dict`, `activo`, `_sin_repetidos`, `VaciarPapeleraPayload` y `tocados` (`:6099`,
`:6119`, `:6124`): el generador no tiene operador para comprensiones, `any`, `setdefault`,
`set`/`add`/`sorted` ni `max_length` con constante. Es exclusión de la herramienta; la cobertura
del 100 % y R19 los cubren. Fuera del diff: `omitidos += 1` (`:6093`, `:6117`, contexto de
F-061) y `_sql_bloqueo_registros` (F-089), como se pidió.

### C4 bis (los puntos que estaban pendientes)

- **`[x]` Mutación.** El informe lo genera la herramienta, sus totales los he verificado yo y no
  queda ningún `PENDIENTE`. Los cinco supervivientes los he reproducido a mano.
- **`[x]` Muertos comprobados.** El tiempo total es 64.087 s (más de 60 s), así que **no reejecuté
  la campaña: 17,8 h según el informe.** En su lugar hice el recálculo puro con identidad de
  conjunto y RM1–RM7. Coste por mutante: 64.087 × 3 / 89 = 2.160 s, muy por encima de 1 s.
- **`[x]` Sin «⚠ CAMPAÑA NO VÁLIDA»**, base rota = 0; línea base en 3 workers (2.547/2.621/2.543 s).
- **`[x]` RM1.** Se midió `699ab83b`. Desde ahí no cambia producción, y mi recálculo sobre HEAD da
  el mismo alcance.
- **`[x]` RM2.** 89 × 720,1 = 64.089 s, que cuadra con el tiempo total. La media con la suite
  entera, 1.895 s, queda por debajo de la base porque `-x` corta en el primer fallo (82 de 89
  muertos). No hay salto de orden de magnitud.
- **`[x]` RM3** (ningún muerto es equivalente; revisé `vaciar_papelera` y `app.py`), **RM4** (no
  hizo falta), **RM5** y **RM7** (arriba), **RM6** (no se quitó ninguna guarda: solo tests).
- **N/A con motivo:** campaña manual (es automática, 150 mutantes); PODADO (selección apagada);
  capa e2e (sv4 no declara bloque `e2e`).
- **`[x]` Supervivientes analizados** (2 equivalentes: falta el OK humano, «Para el líder»).
  **`[x]` «Evidencias»**: los cuatro números; falta el de workers (observación 1).
- **C5 `[x]`**: T1–T15 y T18 `[x]` con commits `F-091 T15: …`; T16–T17 son `MANUAL (humano)`.

### Cobertura (requisito → test)

| R | Tests |
|---|---|
| R1–R6 | `test_f091_filtros.py`, `test_f091_vaciar.py` (más r13 trabajador), `test_f091_pagina.py` |
| R7–R13 | `test_f091_pagina.py` (r7–r13), `test_f091_filtros.py` (`describir`, inmutable) |
| R10, R14–R18 | `test_f091_papelera_js.py` (19 tests, node) |
| R19, R29 | `test_f091_pagina.py`: r19 ×9 (bordes 1/36/64/65), r29 ×3 |
| R20–R28, R30–R32 | `test_f091_vaciar.py`, bloque «vaciado» (32 tests) |
| R33 | `test_f091_pagina.py::test_f091_r33_restaurar_y_eliminar_uno_a_uno` |
| R34 | los adaptados de F-004, F-010, F-019 y F-061 (r11 y obs1 reforzados) |

### Para el líder (PARADA 2)

1. **Los equivalentes `parte_repository.py:6104` y `app.py:4496` necesitan el OK del humano.**
   `critico` admite cero supervivientes salvo justificación escrita aceptada por él. La
   justificación ya está escrita y verificada; falta dejar constancia de su aceptación en
   `progress/`.
2. **Siguen abiertas** las observaciones de la pasada principal: el cambio de spec en R19 y
   design §5 tras la aprobación, el log de R31, `current.md` desfasado y los pasos de M1 y M2.

### Observaciones (no bloquean)

1. **«Evidencias» de `impl_F-091.md` no dice cuántos workers hubo.** El dato está en el informe
   de la herramienta (fila «Workers: 3»), que es más fiable, y por eso no lo marco `[ ]`. Conviene
   añadirlo al cerrar; el informe va en 219 de 220 líneas.

### Automejora (propuesta, no aplicada)

- **`CHECKPOINTS.md` (C4 bis, «Evidencias»).** Aceptar como fuente del número de workers la fila
  «Workers» del informe de la herramienta.
- **`reviewer.md`, punto 4.** Comparar **el conjunto** de evaluados del JSON con
  `seleccionar(...)` y su semilla, no solo los totales: cuesta lo mismo y caza un informe con los
  totales bien y otros mutantes dentro. Candidata a `arnes-base`.

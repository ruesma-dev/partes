Revisión incremental desde b10ae89d (pasada 2, principal) · HEAD `71f26dc8`, rama `feature/F-091-papelera-con-filtros`

# F-091 · Review (reviewer, 2026-12-23)

## Revisión 2 (incremental desde `b10ae89d`)

**Veredicto: APPROVED** (SHA aprobado: `71f26dc8`). Los dos cambios requeridos están hechos y los
he comprobado con mutantes reproducidos a mano. El portero sale en verde y lo he visto ejecutarse.
Este SHA abre la campaña de mutación (T15). Después viene la pasada de evidencias.

**Nivel de rigor:** `critico`, declarado en `harness/features.json` (disparador 2: `DELETE`
físico en la base `partes` de producción). El diff no toca `harness/rigor.local.json`.

**Delta revisado** (`git diff b10ae89d..HEAD`): 4 commits. Cambian dos ficheros de test, la spec
(R19, design §4/§5/§7, T5/T6/T15) y el informe del implementer. **Ningún fichero de producción
cambia**, así que lo aprobado en la pasada 1 sigue valiendo.

### Lo ejecutado

- **`ARNES_SIN_CACHE=1 bash harness/init.sh` entero, sobre `71f26dc8`: exit 0, «ENTORNO LISTO».**

  | Suite o puerta | Resultado |
  |---|---|
  | raíz | 2638 passed / 50 skipped (28 min) |
  | sv1 | 81 passed |
  | sv2 | 622 passed |
  | sv3 | 3370 passed |
  | sv4 | 4735 passed / 1 skipped (55 min) |
  | sv5 | 2024 passed |
  | PUERTA COBERTURA | 100,0 % (248/248, umbral 90 % de `critico`) |
  | PUERTA TAMAÑO | OK |
  | CARRIL | N/A, por nivel |
  | CAPA E2E | N/A, sv4 no declara bloque |

- **Cambio 2, mutante a mano** (en una copia de mi scratchpad, ya borrada; `git status` limpio).
  Quité `doc is None` de `parte_repository.py:6105` y
  `test_f091_r21_linea_que_cambio_de_parte_antes_del_bloqueo` falló. Sin el mutante pasa.
  Coincide con lo que dice el implementer (`AttributeError`).
- **Cambio 1, mutante a mano** (misma copia). Rompí el barrido quitando de
  `_borrar_retirados_sin_filas` el filtro `is_active` y la comprobación `_es_retirado`. Resultado:
  - `test_f061_r11_vaciar_no_borra_lo_que_no_esta_retirado` falla, cuando antes de este ciclo
    habría seguido en verde.
  - `obs1` sigue en verde, y es lo correcto: lo protege la regla de «aprobado», que no toqué.
  - Sin el mutante, los 20 tests de `test_f061_papelera.py` y el test nuevo pasan.

### Cambios requeridos de la pasada 1

1. **R34**, `c688c680`. `[x]` Cada parte del test r11 y `d-sin-filas` de obs1 llevan ahora una
   línea borrada que el vaciado se lleva. Se comprueba `registros == 4` / `== 2`, que demuestra
   que el barrido llega a ellos, y `partes_borrados == 0`. El test vuelve a comprobar lo de
   F-061 R11.
2. **Decisión 5**, `921e40d4`. `[x]` Tiene el montaje que pedí: la línea se mueve a `act-b` en la
   misma sesión, antes del bloqueo. Se comprueba el resultado exacto y que la línea sigue en la
   papelera.
3. **Portero entero en verde.** `[x]` Lo he ejecutado yo (arriba).

### Checkpoints (cambian respecto a la pasada 1)

- **C1 `[x]`**: lo he ejecutado yo, entero y sin caché.
- **C4 `[x]`**: todos los requisitos tienen test, R34 incluido, y todos en verde.
- **C4 bis**: la mutación, RM1–RM7 y los supervivientes quedan pendientes de la pasada de
  evidencias.
- El resto, como en la pasada 1.

### Observaciones que quedan

- **Cambio de spec tras la aprobación del humano** (`4abee3dc`). Es una frase en R19 y design §5
  que dice lo que el diseño aprobado ya hacía (`max_length` por lista), más el nombre
  `_sql_bloqueo_lineas`. No cambia ningún comportamiento. **Líder:** díselo al humano en la
  PARADA 2.
- **Observación 4 (log R31)**: la deja abierta el líder, con el humano. No bloquea.
- **Observación 1** (`progress/current.md` desfasado; M1 y M2 sin sus pasos): sigue pendiente,
  y le toca al líder.
- **Informe del implementer**: está en 217/220 líneas. En la pasada de campaña puede pasarse
  del tope; que resuma.

## Pasada 1 (`b10ae89d`): CHANGES_REQUESTED, en resumen

Era la revisión completa contra `dev` (merge-base `48ab2374`). El texto entero está en el historial
(`git show 5f642415:progress/review_F-091.md`).

- **Código correcto y seguro.** Lo comprobado:
  - todo va en una sola transacción;
  - el bloqueo va primero a los partes y después a las líneas, por `id` ascendente;
  - la firma se compara como cadena exacta (`deleted_at_utc` es `String(64)`);
  - los filtros se revalidan, después del bloqueo, con las mismas `cumple_*` que el listado;
  - `_borrar_retirados_sin_filas(session, [])` devuelve 0, así que no vuelve el barrido global;
  - `_sql_bloqueo_registros` de F-089 (`:4296`) está intacto y `test_f089_*` pasa en verde;
  - la decisión 8 (`max_length` por lista) es coherente con R19.
- **Rechazado por evidencia:**
  - R34: r11 y `d-sin-filas` de obs1 ya no llegaban al barrido;
  - la decisión 5 no tenía test.
- **C3, C3 quater y C5 `[x]`**:
  - `azure-apps` `c2e7e74`: solo `partes.md`, en un commit aparte, ya en `origin/main`;
  - fase RED con trazas reales;
  - «Evidencias» completas.
- **N/A con su motivo**: C3 bis y C3 ter (no entra ningún documento de fuera ni ninguna
  conversación); C4 ter (no hay `harness/rutas_sensibles.json`).

### Cobertura (requisito → test)

| R | Tests |
|---|---|
| R1–R6 | `test_f091_filtros.py`, `test_f091_vaciar.py` (listado), `test_f091_pagina.py` (r1, r5) |
| R7–R13 | `test_f091_pagina.py` (r7–r13), `test_f091_filtros.py` (r7, `describir`) |
| R10, R14–R18 | `test_f091_papelera_js.py` (19 tests, node) |
| R19, R29 | `test_f091_pagina.py`: r19 ×8 (un espía comprueba que no se llama al repositorio), r29 ×3 |
| R20–R28, R30–R32 | `test_f091_vaciar.py`, bloque «vaciado» (31 tests, contando el de la decisión 5) |
| R33 | `test_f091_pagina.py::test_f091_r33_restaurar_y_eliminar_uno_a_uno` |
| R34 | los adaptados de F-004, F-010, F-019 y F-061, con r11 y obs1 reforzados |

## Para la campaña (T15) y la pasada de evidencias

- **`papelera_filtros.py`, entero**: `leer_filtro`, `_es_fecha`, `a_dict`, `tipo_clave`,
  `borrado_clave`, `fecha_iso`, `_cumple_comun`, `cumple_parte`, `cumple_linea`, `opciones`,
  `_ordenadas`, `describir`, `_dia`, `activo` y `solo_lineas`.
- **`parte_repository.py`**:
  - `vaciar_papelera`, lo primero: la firma, `doc is None`, `doc.deleted_at_utc is not None`,
    `tocados`, `desfasados` y `omitidos`;
  - además: `_sql_bloqueo_lineas`, `_bloques`, `BLOQUE_BLOQUEO`, `_texto_filtros_log`,
    `list_papelera` y `_etiqueta_obra`.
- **`app.py`**:
  - `_sin_repetidos` y `api_papelera_vaciar`;
  - `GET /papelera`: `error_filtro`, `hay_filtro` y `visibles`;
  - los `Field` de `ItemPartePapelera`, `ItemLineaPapelera` y `VaciarPapeleraPayload`.
- **RM7** (R21, partes antes que líneas): a mano y en una copia, intercambia los dos bucles de
  bloqueo del paso 2. Tiene que ponerse en rojo un test de F-091
  (`test_f091_r21_bloquea_partes_y_despues_lineas`).
- `app.js` queda fuera del mutador de Python: su evidencia son los 19 tests de node.

## Automejora (propuesta, no aplicada)

- Para `reviewer.md`: si una feature acota un barrido (de global a solo lo tocado), comprobar que
  cada test viejo de ese barrido siga llegando a sus casos, no solo que pase. Un test así se
  vuelve vacuo sin ponerse rojo, como pasó aquí con r11. Candidata a `arnes-base`.

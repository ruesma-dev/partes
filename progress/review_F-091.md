Revisión completa (pasada 1, principal) · rama `feature/F-091-papelera-con-filtros`, HEAD `b10ae89d`, contra `dev` (merge-base `48ab2374`)

# F-091 · Review (reviewer, 2026-12-23)

**Veredicto: CHANGES_REQUESTED.** El código es correcto y seguro: no encuentro ninguna vía que
borre algo que no se ha pedido. Lo que falla es la evidencia, en dos puntos baratos de arreglar:
un test de R34 que ya no comprueba nada y una rama defensiva sin test (cambios 1 y 2).

**Nivel de rigor:** `critico`, declarado (disparador 2: `DELETE` físico en la base `partes` de
producción). Exige fase RED, cobertura ≥ 90 %, mutación sin supervivientes salvo justificación
aceptada por el humano, RM1–RM7 y MANUAL. El diff no toca `harness/rigor.local.json`.

## Qué se ejecutó

- `pytest` desde `services/partes-front` sobre: los cuatro `test_f091_*`, `test_f089_deshacer`,
  `test_f089_invariante_deshacer`, `test_f089_rutas`, los adaptados de F-004, F-010, F-019 y
  F-061, y `test_f047_portal_parte_nuevo`. Resultado: **416 passed (234 s)**.
- **`ARNES_SIN_CACHE=1 bash harness/init.sh` NO se ejecutó**: el líder lo descartó para esta
  pasada (unas 2 h en esta máquina). Me apoyo en el verde del implementer (`impl_F-091.md`).
  **En la próxima pasada se ejecuta entero antes de aprobar** (C1).
- Sondas en mi scratchpad (`git status` limpio): **sonda 1**, la línea cambia de parte entre el
  paso 1 y el bloqueo ⇒ `desfasados: 1`, nada borrado; **sonda 2**, el R11 de F-061 reforzado
  (una línea suelta vaciada en cada parte) ⇒ los cuatro partes no retirados siguen vivos.

## Puntos que pidió mirar el líder

1. **`_sql_bloqueo_lineas`**: OK. La de F-089 (`parte_repository.py:4296`) está intacta y
   `_juntas_ligadas` la sigue usando. Hay una sola definición de cada una (`:4296` y `:6000`), y
   `test_f089_*` y `test_f091_r21_no_pisa_el_bloqueo_de_lineas_de_f089` pasan en verde.
2. **Decisión 8**: es coherente con R19. La ruta quita los repetidos y después suma contra el
   tope. El `max_length` de cada lista lo pide el diseño (§5): solo puede rechazar de más, y
   rechazar no borra nada. La pantalla nunca manda repetidos. Observación 2.
3. **Decisión 5**: el comportamiento es bueno (sonda 1), pero no tiene test, y el mutante no es
   equivalente. Si se quita `doc is None` (`parte_repository.py:6105`), sale un `AttributeError`:
   el vaciado responde 500 en vez de contar el desfasado. Es el **cambio 2**.
4. **R34**: F-004 (r9, r12 ×2, r18), F-010 (×3), F-019 r16, F-061 (r9 ×2,
   `r11_la_papelera_de_partes_sigue_como_hoy`) comprueban lo mismo que antes: «todo lo visible
   sin filtros» es lo que vaciaba la llamada sin argumentos, y `desfasados: 0` solo amplía la
   igualdad. **Dos tests ya no comprueban nada:**
   - `test_f061_r11_vaciar_no_borra_lo_que_no_esta_retirado` (`test_f061_papelera.py:240`):
     ninguno de sus cuatro partes tiene una línea en la papelera, así que se vacían listas
     vacías y el barrido acotado no los visita nunca. Seguiría en verde aunque
     `_borrar_retirados_sin_filas` borrara cualquier cosa. Y ese es justo el riesgo nuevo: un
     parte activo, uno desactivado por sv3 o uno con otra marca que se queda sin filas al vaciar.
   - `d-sin-filas` de `test_f061_obs1_vaciar_no_borra_un_retirado_aprobado` (`:307`), por lo
     mismo. El primer parte de ese test sí entra en el barrido.
   Es el **cambio 1**.
5. **Transacción, orden, firma, filtros y alcance**: OK.
   - Todo va en una sola sesión con un único `commit`, y el log sale después
     (`test_f091_r28_*`).
   - Se bloquean primero los partes (`sorted(set(pedidos) | partes de las líneas)`, en bloques
     de 1000) y después las líneas, en orden ascendente. Es el orden de `restore_*` y
     `borrar_linea`, y el espía de `test_f091_r21_bloquea_partes_y_despues_lineas` lo vigila.
   - La firma se compara como cadena exacta: `deleted_at_utc` es `String(64)`
     (`orm_models.py:183` y `:239`).
   - La revalidación se hace con lo leído tras el bloqueo y usa las mismas `cumple_*` y claves
     de obra que el listado.
   - `_borrar_retirados_sin_filas(session, [])` devuelve 0 (`:5741-5744`): no vuelve el barrido
     global (lo cubren los tres r27).
   - El diff no toca `restore_*`, `hard_delete_*`, `congelacion.py` ni `orm_models.py`.

## Checkpoints

- **C1** `[ ]` pendiente: no ejecuté el portero (ver arriba). El implementer lo da en verde
  (cobertura 100 %, 248/248; tamaño OK; e2e N/A).
- **C2** `[x]` una feature activa y la rama correcta. `current.md` está desfasado
  (observación 1, para el líder).
- **C3** `[x]`: hexagonal (`papelera_filtros.py` puro, en `application/services`); primera línea
  con la ruta; sin prints, TODOs ni secretos (los `console.log` solo están en el arnés de node de
  los tests); ARCHITECTURE (semántica 8) al día; solo sv4, la lista de gemelos no crece.
- **C3 bis / ter**: N/A (ni documentos de fuera ni conversaciones). **C3 quater** `[x]`: `azure-apps` `c2e7e74` toca solo `partes.md`, en un commit aparte, y ya
  está en `origin/main` (lo subió el humano). El contenido (§ «Papelera filtrada» y fila
  «Papelera») cuadra con design §1.
- **C4** `[ ]` por R34 (cambio 1). R1–R33 tienen tests `test_f091_rN_*` en verde. `[x]` sin red
  ni PostgreSQL. `[x]` `dobles.py` solo añade ayudantes; no imita ninguna clase.
- **C4 bis**: `[x]` rigor declarado; `[x]` fase RED con trazas reales (T1, T3, T5, T8, T10);
  `[x]` cobertura 100 %; `[x]` «Evidencias» completas y e2e N/A con su motivo. Mutación, RM1–RM7
  y supervivientes: **pendientes de la pasada de evidencias** (T15 va después del APPROVED).
- **C4 ter**: N/A (no hay `harness/rutas_sensibles.json`). **C5** `[x]` T1–T14 y T18 hechas, con un commit `F-091 Tn:` por tarea (T15–T17 van después,
  por diseño). Árbol limpio. `features.json` sigue en `in_progress`: lo pasa el líder.

## Cobertura (requisito → test)

| R | Tests |
|---|---|
| R1–R6 | `test_f091_filtros.py` (r1–r6), `test_f091_vaciar.py` (listado), `test_f091_pagina.py` (r1, r5) |
| R7–R13 | `test_f091_pagina.py` r7 ×3, r8 ×3, r9, r11 ×2, r12 ×2, r13; `test_f091_filtros.py` r7 ×4, `describir` ×3 |
| R10, R14–R18 | `test_f091_papelera_js.py` (19, node) |
| R19, R29 | `test_f091_pagina.py` r19 ×8 (el espía comprueba que el repositorio no se llama), r29 ×3 |
| R20–R28, R30–R32 | `test_f091_vaciar.py`, bloque «vaciado» (30); R24 también por HTTP (`test_f091_pagina.py`) |
| R33 | `test_f091_pagina.py::test_f091_r33_restaurar_y_eliminar_uno_a_uno` |
| R34 | los adaptados; **dos sin efecto** (cambio 1) |

## Cambios requeridos

1. **R34 · `tests/test_f061_papelera.py:240`.** En `test_f061_r11_vaciar_no_borra_lo_que_no_esta_retirado`:
   dale a `d-activo-vacio`, `d-sv3`, `d-otro` y `d-con-fila` una línea `{"borrada": True}` más
   (el vaciado la borra y el parte entra en `tocados`); comprueba `res["registros"] == 4` (el
   barrido llega), `partes_borrados == 0` y que los cuatro siguen. Igual con `d-sin-filas` en
   `test_f061_obs1_…` (`:307`). La sonda 2 confirma que pasa con el código actual.
2. **Decisión 5 · `parte_repository.py:6102-6105`.** Añade
   `test_f091_r21_linea_que_cambio_de_parte_antes_del_bloqueo` en `test_f091_vaciar.py`:
   parchea `ParteReviewRepository._bloquear_documentos` para que, antes del original, haga en
   la misma sesión `UPDATE parte_registros SET document_id=<otro parte activo>` sobre la línea
   pedida, y comprueba `desfasados == 1`, `registros == 0` y que la línea sigue (sonda 1).
3. Vuelve a pasar `ARNES_SIN_CACHE=1 bash harness/init.sh` entero, en verde.

## Observaciones (no bloquean)

1. **Para el líder, `progress/current.md`:** la cabecera dice «Feature activa: ninguna»; el
   bloque del spec-author dice «sigue en `todo`» y «M0 pendiente», pero M0 está hecha
   (`97cb75fc`); faltan M1 y M2 con sus pasos y la `SELECT` de design §9 (C4).
2. **Decisión 8:** conviene que R19 o design §5 digan que «una lista de más de 5000 entradas en
   bruto se rechaza al validar». Es solo de spec.
3. **Nombre en el diseño:** design §4 paso 3, §7, T5, T6 y T15 siguen diciendo
   `_sql_bloqueo_registros`. Hay que cambiarlo a `_sql_bloqueo_lineas`, para que T15 no apunte a
   la función de F-089.
4. **Log R31:** la clave `obra` del cuerpo va tal cual, sin quitar los caracteres de control.
   Riesgo bajo (mismo usuario autenticado); `leer_filtro` podría rechazarlos.

## Para la campaña (T15) y la pasada de evidencias

- **`papelera_filtros.py`, entero**: `leer_filtro`, `_es_fecha`, `a_dict`, `tipo_clave`,
  `borrado_clave`, `fecha_iso`, `_cumple_comun`, `cumple_parte`, `cumple_linea`, `opciones`,
  `_ordenadas`, `describir`, `_dia`, `activo` y `solo_lineas`.
- **`parte_repository.py`**: `vaciar_papelera` lo primero (la firma, `doc is None`,
  `doc.deleted_at_utc is not None`, `tocados`, `desfasados`, `omitidos`), `_sql_bloqueo_lineas`,
  `_bloques`, `BLOQUE_BLOQUEO`, `_texto_filtros_log`, `list_papelera` y `_etiqueta_obra`.
- **`app.py`**: `_sin_repetidos`, `api_papelera_vaciar`, `GET /papelera` (`error_filtro`,
  `hay_filtro`, `visibles`) y los `Field` de `ItemPartePapelera`, `ItemLineaPapelera` y
  `VaciarPapeleraPayload`.
- **RM7** (R21, partes antes que líneas): a mano y en una copia, intercambiar los dos bucles de
  bloqueo del paso 2 tiene que poner en rojo un test de F-091
  (`test_f091_r21_bloquea_partes_y_despues_lineas`).

## Automejora (propuesta, no aplicada)

- Para `reviewer.md`: si una feature acota un barrido (de global a lo tocado), comprobar que cada
  test viejo del barrido siga llegando a sus casos; se vuelve vacuo sin ponerse rojo. Candidata a
  `arnes-base`.

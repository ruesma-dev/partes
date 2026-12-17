<!-- progress/review_F-095.md -->
Revisión completa (pasada 1), sobre `c66bf24e` contra `dev` (merge-base `fbd54a6f`). Pasada única: sin capa e2e y con la campaña ya hecha, revisa también las evidencias.

# F-095 · Review

**Veredicto: CHANGES_REQUESTED** (2 cambios, pequeños: un test en las dos copias y la verificación MANUAL).

**Nivel de rigor:** `critico`, declarado en `harness/features.json`. Exige fase RED, cobertura de las líneas cambiadas, la campaña de mutación con la regla del nivel (uno por línea y tope 100), cero supervivientes sin justificación aceptada por el humano y las verificaciones MANUAL con su comando. `rigor.local.json` no se toca en el diff.

## Lo que se ha comprobado

- `ARNES_SIN_CACHE=1 bash harness/init.sh`: **ENTORNO LISTO, exit 0**, sin ninguna suite por caché: raíz 2.638 passed (50 skipped); sv1 81; sv2 622; sv3 3.368; sv4 4.606; sv5 2.024; 0 fallos. Puertas: `PUERTA COBERTURA` 100 % (18/18), `PUERTA TAMAÑO` impl 215/220, carril y `CAPA E2E` N/A.
- **Diff**: 3 ficheros de producción (`partida_matcher.py` de sv3 y sv4, `partida_conciliador.py` de sv3), tests, `CLAUDE.md`, `ARCHITECTURE.md` (semántica 26) y papeleo. Es lo que describe el informe. Hexagonal respetada (todo en `application/services`). No cruza la frontera del proyecto.
- **Gemelo (D2 a)**: las dos copias de `partida_matcher.py` son iguales (mismo blob `1d177b02` en el diff). `tests/test_f095_partida_matcher_gemelos.py` compara los bytes sin contar el CRLF. Además carga cada copia con su propio `application.services` (y restaura `sys.modules`) y comprueba que las dos desempatan igual. Un último test mira que `CLAUDE.md` lo nombre. La entrada de la lista cerrada está bien redactada y en su sitio. Fase RED del gemelo pegada (2 failed antes de copiar). La propuesta de vigilar también `text_match.py` y `partida_catalog.py` me parece acertada: queda para el humano.
- **D3 a, congeladas** (`partida_conciliador.py:219`):
  - **Juntar (F-080/F-089)**: `_juntar_lineas_safely` (`persist_parte_pipeline.py:332`) construye registros sin `congelada`, así que no cambia. La pasada F-089 (`juntar_lineas.py:89-96`) ya excluía las congeladas y usa la partida guardada. Las suites F-080 y F-089 pasan sin tocarlas.
  - **Tests F-092 R9 adaptados**: pasan de `[u] = casar(...)` a `== []`, que es más estricto (ningún update). El efecto en la base es el mismo: la partida se queda como está. La rama `congelada` de `_match_codigo_leido` sigue probada directamente (`test_f092_partida_normalizada.py:231-245`) y el de punta a punta sigue sin cambios. No oculta ninguna regresión.
  - **Casos perdidos**: lo que cuenta como congelada no cambia (`esta_congelado`: parte aprobado, `encolado`, `registrado`, `dedicacion`). `borrado_sigrid`, `omitido` y `error` siguen libres y se recasan. Una congelada no cambia de categoría: el recurso no se re-resuelve (R30 de `recurso_conciliador`). Por eso no veo ningún caso en que debiera recasarse. El único efecto nuevo es un parte **aprobado** que aún no se ha registrado: ya no recibe un casado automático nuevo. Es lo que dice el criterio («registradas o aprobadas»).
  - **Extras y reparto**: `recurso_conciliador.py`, `reparto_ponderado.py` y `reajuste_reparto.py` no llaman a `casar` ni leen su salida. La clave de pareja F-037 no lleva partida. No dependía nada de ello.
  - Observación, no bloquea: una base congelada (OFICIAL) y su extra libre (que pasa a GRUISTA) pueden quedar con partidas distintas. Es coherente con D3 a.
- **Lista de equivalentes**: la medida justifica no añadir ninguna. Cubre las 7 categorías vivas, las 1.986 `auto_categoria`, las 903 `sin` (en obras sin hojas CI), las 71 `manual` y la búsqueda de GRUERO, con fuente y fecha. No la he reproducido: no tengo acceso a la base `partes`. Observación: las 903 líneas de obras sin hojas CI se casarán contra la obra gemela cuando entre F-094. Conviene repetir la búsqueda de sinónimos entonces.
- **Dobles**: `_Agrupada.tipo_de` existe en `obras_agrupadas.Ajustes` con la misma firma. Los tests no usan red: SQLite en memoria.

## Mutación (verificación independiente)

- **Recálculo puro** con `harness.alcance` y `harness.mutacion.generar_mutantes`: 3 ficheros, 75 líneas, 29 mutantes (14, 1 y 14) y 9 candidatos (líneas 125, 146, 173 y 177 en cada copia, y 219). Coincide con el informe. Los 5 supervivientes existen con el mismo operador y el mismo texto. Prueba de control sin exclusión de alcance: 89, 68 y 89 mutantes, así que el generador funciona.
- **Campaña no reejecutada**: el informe declara 5.261,6 s (88 min). Vale el recálculo más RM1–RM6.
- **RM1**: midió sobre `384645f6`. Desde entonces solo han cambiado tests y papeleo, ningún fichero de producción, así que el alcance es el mismo.
- **RM2**: la media (584,6 s) × 3 workers da 1.754 s por mutante, frente a líneas base de 1.390 s (sv4) y unos 97 s (sv3). Es coherente: no hay salto de orden de magnitud. Coste por mutante mayor de 1 s. Sin cabecera de campaña no válida y con «Sin veredicto (base rota)» a 0.
- **RM3**: los cuatro muertos (`:125`, `:173` y `:177` de sv3, y `:219`) no son equivalentes.
- **RM4 y reproducción de los huecos** (copia `git archive HEAD` en el scratchpad, con `sys.executable -m pytest`; sin mutante, `28 passed`, exit 0): sv4 `:125` da 8 failed, `:173 2 if especifico` 1 failed y `:177 2 if mejor_exacto` 1 failed. Son exactamente los números del informe.
- **RM5** (equivalentes `:146`): el análisis es **correcto**. La primera hoja que pasa el filtro entra por `mejor is None`, sin evaluar `clave_mejor`, y sobrescribe `mejor_especifico`. Reproducido en las dos copias: `28 passed` con el mutante. Además lo he comparado con la copia original en 20.000 casos aleatorios (categorías vivas, roles del datamart y nombres): 0 diferencias. **Su aceptación es del humano** y aún no consta.
- **RM6**: no se ha quitado ninguna guarda; `congelada` se conserva en `_match_codigo_leido`. **RM7**: N/A, porque el requisito central no es un orden entre colaboradores.
- **Hallazgo fuera de la muestra (motivo del rechazo)**: he probado los 14 mutantes de cada copia, no solo el que sorteó la campaña. Sobrevive uno que no es equivalente, en la línea 173 de las dos copias: `1 if especifico else 0` → `1 if especifico else 1`.
  - Sobrevive a la suite entera de sv3 (`3368 passed, 2 skipped`) y a las de sv4 que tocan el casado (`test_f050_alta_manual`, `test_f050_portal`, `test_f072_endpoints`, `test_f072_repositorio`, `test_f086_anadir_linea` y `test_f095_desempate_oficio`: `102 passed`).
  - Cambia el comportamiento. Con «OFIC. 1ª ALBAÑIL» y dos hojas genéricas empatadas, «OFICIAL (REMATES)» `CI.01.08` y «OFICIAL (ESTRUCTURA)» `CI.01.09`, el original elige la 8 y el mutante la 9. Igual con «OFIC.1ª GRUISTA» sin hoja GRUISTA.
  - Es decir: el término nuevo puede romper el criterio «ALBAÑIL y OFICIAL no cambian» en la categoría más numerosa sin que ningún test lo vea. `test_f095_r1_otras_categorias_no_cambian` solo tiene una hoja OFICIAL, y el de CAPATAZ empata entre dos hojas específicas.

## Checkpoints

- C1 [x] init en verde y sin caché (ver arriba). [x] Ficheros del arnés presentes.
- C2 [x] Una sola activa (F-095). [x] Cogida con el OK del humano (PARADA 1 en `current.md`). [x] Rama `feature/F-095-desempate-gruista`. [x] `current.md` de la sesión. [x] Las `done`, con su historia (no cambia).
- C3 [x] Hexagonal. [x] Primera línea con la ruta en los ficheros nuevos. [x] Sin prints, secretos ni dependencias nuevas. [x] Trampas del monorepo: no toca empleado/recurso, incidencias ni `orm_models.py`.
- C3 bis N/A: no toca `docs/referencia/`. C3 ter N/A: las decisiones del humano se citan con su fecha (2026-12-14) y su frase literal en `current.md`; no se atribuye nada nuevo. C3 quater N/A: no cruza la frontera (`azure-apps/partes.md` no cambia). C4 ter N/A: no hay `harness/rutas_sensibles.json`.
- C4:
  - [ ] **Cada criterio con test.** El 1 tiene un hueco: el «no cambian» de ALBAÑIL/OFICIAL no resiste el mutante de la línea 173 (cambio requerido 1). Los criterios 2–6 sí lo tienen (ver la tabla).
  - [x] Sin red ni base.
  - [ ] **MANUAL en `current.md` con su comando exacto.** El informe describe la comprobación tras desplegar («un SELECT de esos ids») sin el SQL, y `current.md` no la lista (cambio requerido 2).
  - [x] Dobles comparados con el original.
- C4 bis:
  - [x] Rigor declarado. [x] Fase RED pegada (T1 7 failed, T2 7 failed, T3 2 failed). [x] Cobertura: `[OK] PUERTA COBERTURA: 100.0% de 18 líneas cambiadas cubiertas (18/18, umbral 90%)`.
  - [x] Mutación con totales verificados. [x] Supervivientes reproducidos. [x] Muertos: campaña de más de 60 s, recálculo más las RM (dicho arriba). [x] Coste por mutante. [x] Informe válido. [x] RM1. [x] RM2. [x] RM5. [x] RM6. N/A campaña manual: no la hubo.
  - [ ] **Cero supervivientes salvo justificación aceptada por el humano.** En la muestra se cumple, pero los dos `:146` aún no tienen la aceptación del humano, que es suya. Además, el superviviente no equivalente de la línea 173 que he encontrado fuera de la muestra hay que cerrarlo.
  - N/A podados: la selección está apagada.
  - [x] «Evidencias», con 3 workers. Capa e2e N/A: `CAPA E2E: N/A (ningún servicio declara el bloque e2e)`.
- C5 N/A `tasks.md` (`sdd=false`): commits `F-095 T1..T5`. [x] Sin artefactos (`git status` limpio). [x] `features.json` en `in_review`.

## Trazabilidad (criterio → test)

| Criterio | Tests |
|---|---|
| 1 Desempate general, dos órdenes, el nombre gana, el resto no cambia | `test_f095_r1_*` en sv3 y sv4 (28 en cada copia). **Falta el empate entre dos genéricas** |
| 2 Equivalentes solo medidos | ninguno añadido; medida en `impl_F-095.md` §Equivalentes (no hay código que probar) |
| 3 Copias idénticas, test raíz y `CLAUDE.md` | `tests/test_f095_partida_matcher_gemelos.py` (7) |
| 4 Congeladas en ningún paso; juntar igual | `test_f095_r4_*` (11, con el de punta a punta en SQLite); F-080 y F-089 sin cambios; F-092 R9 adaptados |
| 5 Medida, solo lectura | `impl_F-095.md` §Medida final (26 = 13 + 13, con ids; no reproducida por el reviewer) |
| 6 init verde, mutación, review | este informe |

## Cambios requeridos

1. **Test del empate entre dos hojas genéricas, en las dos copias** (`services/partes-persistencia/tests/test_f095_desempate_oficio.py` y su gemela de `services/partes-front/tests/`). Caso: «OFIC. 1ª ALBAÑIL» (y «OFIC.1ª GRUISTA» sin hoja GRUISTA) con «OFICIAL (REMATES)» `CI.01.08` y «OFICIAL (ESTRUCTURA)» `CI.01.09`; debe ganar la primera, 8. Después, reproducir a mano en una copia que el mutante de `partida_matcher.py:173` (`1 if especifico else 0` → `1 if especifico else 1`) muere en las dos copias, con su número de fallos, y anotarlo en `progress/mutacion_F-095.md` como hueco cerrado fuera de la muestra. No hace falta repetir la campaña: el código de producción no cambia.
2. **MANUAL en `progress/current.md`**: el SELECT exacto, de solo lectura, sobre los 26 ids de la 0730 (los de `impl_F-095.md` §Medida final) con el resultado esperado tras desplegar sv3 y pasar una ingesta: las 13 libres en `CI.01.10` y las 13 registradas en `CI.01.09`.

Pendiente del humano, no del implementer: aceptar por escrito los dos equivalentes de `:146` (mi análisis: correctos).

## Propuesta de automejora (para el humano)

La muestra de uno por línea dejó fuera el único mutante no equivalente que sobrevivía en la línea 173. Propongo añadir a `reviewer.md` (RM4) que, en `critico`, cuando las líneas mutables del alcance son pocas (por ejemplo, ≤ 10), el reviewer pase **todos** los mutantes de esas líneas por los tests de la feature en una copia. Cuesta segundos y aquí ha encontrado el hueco.

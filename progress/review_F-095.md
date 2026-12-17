<!-- progress/review_F-095.md -->
Revisión incremental desde c66bf24e (pasada 2), sobre `2bf6225a`. Pasada única de evidencias: sin capa e2e y con la campaña ya hecha.

# F-095 · Review

**Veredicto: APPROVED.** Queda pendiente del humano, no del implementer, aceptar por escrito los dos equivalentes de `:146`, porque el rigor es `critico`. Mi análisis dice que son correctos.

Pasada 1 (`c66bf24e`): CHANGES_REQUESTED, con dos cambios. (1) Faltaba el test del empate entre dos hojas genéricas: el mutante `partida_matcher.py:173` `1 if especifico else 0` → `else 1`, fuera de la muestra, sobrevivía en las dos copias. (2) Faltaba la MANUAL con su SELECT. Lo demás se aprobó: el código, D3 a, el gemelo, la lista de equivalentes y la verificación de la campaña. Ese detalle está en la historia de este fichero (commit `04885487`).

**Nivel de rigor:** `critico`, declarado. Exige fase RED, cobertura, la campaña con la regla del nivel, cero supervivientes sin justificación aceptada por el humano y las MANUAL con su comando. `rigor.local.json` no se toca.

## Delta revisado (`c66bf24e..2bf6225a`)

- **Ningún fichero de producción cambia.** Solo cambian `test_f095_desempate_oficio.py` en sv3 y sv4 (+15 líneas cada uno) y el papeleo: `current.md`, `impl_F-095.md`, `mutacion_F-095.md` y `features.json`. Nada invalida lo aprobado en la pasada 1: ni firmas, ni ficheros movidos, ni el alcance de la campaña.
- **Cambio 1, hecho.** `test_f095_r1_empate_entre_dos_genericas_gana_la_primera` está en las dos copias y es idéntico. Lleva «OFIC. 1ª ALBAÑIL» y «OFIC.1ª GRUISTA» con «OFICIAL (REMATES)» `CI.01.08` y «OFICIAL (ESTRUCTURA)» `CI.01.09`, y espera `(8, auto_categoria, 0.9)`. Es el caso que pedí.
  - **Reproducido por el reviewer** (copia `git archive HEAD` en el scratchpad, `sys.executable -m pytest`). Sin el mutante, `30 passed` y exit 0. Con `:173 else 1`, **sv3 `2 failed, 28 passed`** y **sv4 `2 failed, 28 passed`**, los mismos números que anota `mutacion_F-095.md` §«Hueco cerrado fuera de la muestra».
  - **Todos los mutantes de las líneas mutables del matcher** (14 por copia, no solo los sorteados) contra `test_f095_desempate_oficio.py`: mueren 26 de 28. Sobreviven solo los dos equivalentes de `:146`.
- **Cambio 2, hecho.** La MANUAL M1 está en `progress/current.md`, con un SELECT de solo lectura sobre los 26 ids y el resultado esperado. He cotejado los ids con `impl_F-095.md` §Medida final: las 13 registradas (24454, 24455, 24458, 24459, 25086–25092, 25732, 26241) siguen en `CI.01.09`. Las 13 libres (25528–25530, 25730, 25731, 26106–26109, 26237–26239, 26242) pasan a `CI.01.10`. Cuadra 13 + 13.
- `ARNES_SIN_CACHE=1 bash harness/init.sh`, completo y sin caché: **ENTORNO LISTO, exit 0**, sin ninguna suite por caché: raíz 2.638 passed (50 skipped); sv1 81; sv2 622; sv3 3.370; sv4 4.608; sv5 2.024; 0 fallos. `PUERTA COBERTURA` 100 % (18/18), `PUERTA TAMAÑO` impl 219/220, carril y `CAPA E2E` N/A.

## Mutación (resumen; detalle en la pasada 1)

- Recálculo puro: 3 ficheros, 75 líneas, 29 mutantes y 9 candidatos, uno por línea. Coincide con el informe, y los supervivientes son mutantes reales. Prueba de control sin exclusión de alcance: 89, 68 y 89 mutantes.
- **Campaña no reejecutada**: 5.261,6 s según el informe (más de 60 s). Valen el recálculo, RM1–RM6 y las reproducciones a mano.
- **RM1**: midió sobre `384645f6`. Desde entonces no ha cambiado producción. **RM2**: la media de 584,6 s × 3 workers frente a líneas base de 1.390 s y unos 97 s es coherente. Informe válido y base sana.
- **RM3**: ningún equivalente salió muerto. **RM4**: los huecos `:125`, `:173 (2 if)`, `:177` y `:173 (else 1)` están reproducidos con los mismos fallos que se declaran.
- **RM5**: los dos `:146` son equivalentes. La primera hoja entra por `mejor is None` y sobrescribe el valor inicial. Con el mutante, 30 passed. La comparación diferencial con la copia original en 20.000 casos aleatorios da 0 diferencias. **Falta la aceptación escrita del humano.**
- **RM6**: no se ha quitado ninguna guarda. **RM7**: N/A, porque el requisito central no es un orden entre colaboradores.

## Checkpoints

- C1 [x] init en verde y sin caché. [x] Ficheros del arnés presentes.
- C2 [x] Una sola activa. [x] Con el OK del humano (PARADA 1). [x] Rama `feature/F-095-desempate-gruista`. [x] `current.md` de la sesión. [x] Las `done`, con su historia.
- C3 [x] Hexagonal. [x] Ruta en la primera línea. [x] Sin prints, secretos ni dependencias. [x] Trampas del monorepo: no toca empleado/recurso, incidencias ni `orm_models.py`.
- C3 bis N/A: no toca `docs/referencia/`. C3 ter N/A: no atribuye nada nuevo (las decisiones del humano llevan fecha y frase en `current.md`). C3 quater N/A: no cruza la frontera. C4 ter N/A: no hay `rutas_sensibles.json`.
- C4 [x] Cada criterio con su test (ver la tabla). [x] Sin red ni base. [x] MANUAL M1 con su comando exacto. [x] Dobles comparados (`_Agrupada.tipo_de` contra `Ajustes.tipo_de`).
- C4 bis:
  - [x] Rigor declarado. [x] Fase RED pegada (T1 7, T2 7 y T3 2 fallos). [x] Cobertura: `[OK] PUERTA COBERTURA: 100.0% de 18 líneas cambiadas cubiertas (18/18, umbral 90%)`.
  - [x] Mutación con totales verificados. [x] Supervivientes reproducidos. [x] Muertos: campaña de más de 60 s, recálculo más las RM (dicho arriba). [x] Coste por mutante. [x] Informe válido. [x] RM1. [x] RM2. [x] RM5. [x] RM6.
  - [x] Análisis de supervivientes completos, sin `PENDIENTE`: 3 huecos cerrados más el de fuera de la muestra, y 2 equivalentes con justificación escrita. Su aceptación es la del humano, que consta abajo como pendiente.
  - N/A campaña manual y podados: no hubo campaña manual y la selección está apagada.
  - [x] «Evidencias», con 3 workers. Capa e2e N/A: `CAPA E2E: N/A (ningún servicio declara el bloque e2e)`.
- C5 N/A `tasks.md` (`sdd=false`): commits `F-095 T1..T5` más los de la review 1. [x] Sin artefactos: `git status` limpio y mis copias solo en el scratchpad. [x] `features.json` en `in_review`.

## Trazabilidad (criterio → test)

| Criterio | Tests |
|---|---|
| 1 Desempate general, dos órdenes, el nombre gana, el resto no cambia | `test_f095_r1_*` en sv3 y sv4 (30 por copia), con el empate entre dos genéricas |
| 2 Equivalentes solo medidos | ninguno añadido; medida en `impl_F-095.md` §Equivalentes |
| 3 Copias idénticas, test raíz y `CLAUDE.md` | `tests/test_f095_partida_matcher_gemelos.py` (7) |
| 4 Congeladas en ningún paso; juntar igual | `test_f095_r4_*` (11); F-080 y F-089 sin cambios; F-092 R9 adaptados (más estrictos) |
| 5 Medida, solo lectura | `impl_F-095.md` §Medida final; MANUAL M1 para confirmarla tras desplegar |
| 6 init verde, mutación, review | este informe |

## Pendiente del humano (PARADA 2)

1. Aceptar por escrito los dos equivalentes `partida_matcher.py:146`, de sv3 y sv4.
2. Ejecutar la MANUAL M1 tras desplegar sv3 (el SELECT está en `progress/current.md`).
3. Decidir si se vigilan también `text_match.py` y `partida_catalog.py` como gemelos, a propuesta del implementer.

Observaciones, no bloquean: una base congelada y su extra libre pueden quedar con partidas distintas, lo que es coherente con D3 a. Además, conviene repetir la búsqueda de sinónimos de oficio cuando F-094 case las 903 líneas contra la obra gemela.

## Propuesta de automejora (para el humano)

Igual que en la pasada 1. En `critico`, cuando las líneas mutables del alcance son pocas (por ejemplo, ≤ 10), el reviewer pasa **todos** sus mutantes por los tests de la feature en una copia (RM4). Aquí costó segundos y encontró el único hueco que la muestra de uno por línea había dejado fuera.

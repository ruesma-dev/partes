<!-- progress/review_F-092.md -->
Revisión incremental desde f48a7972 (pasada 3: código y evidencias juntos), delta `f48a7972..2f0bff0a`.

# F-092 · Review del reviewer

- **Veredicto: APPROVED.** La corrección de la D1 pedida en la PARADA 2 está bien hecha: «C1.8» vale
  `CI.8`/`CI.08`, nunca `CI.1.8`, y sin esa hoja la línea queda en blanco. Tres observaciones
  documentales (O1 a O3), de una línea cada una; conviene arreglarlas antes de integrar.
- **Nivel de rigor:** `critico`, declarado en `harness/features.json`: fase RED, cobertura ≥ 90 %,
  mutación con cero supervivientes salvo justificación escrita aceptada por el humano, RM1–RM7.
  `rigor.local.json` no cambia en la rama.
- **Pasadas anteriores** (dadas por buenas): principal APPROVED en fab5e0cd; evidencias
  APPROVED en 6f67e034 (review en f48a7972). Detalle: `git show f48a7972:progress/review_F-092.md`.
- F-092 pasa a **`human_review`** con este commit.

## El código

Único fichero de producción del delta: `partida_conciliador.py` de sv3. Sale `_capitulo_uno` y el
tercer paso; quedan literal → forma. `norm_cod`, `forma_partida` (solo su docstring), `_buscar` y
`casar` no cambian.

- **Comparación con f48a7972**, ejecutando las dos versiones de `_match_codigo_leido` sobre 28.080
  casos (todos los textos de hasta 4 símbolos de `C I l 1 8 . 0 A`, 13 y 4 hojas, sin congelar,
  congelada con partida y congelada sin ella): la **única** lectura que cambia es «C1.8», de
  `capitulo` a `(None, None)`. Es una muestra, no una demostración, pero el diff dice lo mismo: solo
  se quita la rama que se alcanzaba sin candidatos en los dos primeros pasos.
- **La regla del humano**, reproducida con las hojas `CI.1.3`, `CI.1.8`, `CI.1.9` y `CI.2.8`:

| Leído | Sin hoja CI.8 | Con `CI.08` o `CI.8` | Con las dos |
|---|---|---|---|
| C1.8, C1 08, c1-8, C1.08, Cl.8, CT.8, C18 | en blanco | casa, `forma` | en blanco (ambiguo) |
| CI.8 | en blanco | casa, `literal` | en blanco (ambiguo) |
| C1.1.8, Cl.01.08, C1.01.08 | `CI.1.8` | `CI.1.8` | `CI.1.8` |
| CT 0 10, CJ28, C.1.2.8 | en blanco | en blanco | en blanco |

  Además: «C1.2A» y «CI.2A» casan con `CI.02A`; «C1.8» no casa con `CI.80` ni con `CI.08A`; una hoja
  literal `C1.8` sigue ganando (R1).

## Requisito → test (delta; los demás, sin cambios)

| Requisito | Test de `test_f092_partida_normalizada.py` |
|---|---|
| R5 | `r5_c1_es_ci`, `r5_c1_8_nunca_es_ci_1_8`, `r5_c1_8_por_prefijo_unico`, `r5_grupo_con_letra_y_cero_omitido`, `r5_c1_8_sin_hoja_ci_8_sigue_sin` |
| R6 | `r6_sin_hoja_ci_8_queda_sin`, `r6_con_hoja_ci_08_casa` |
| R4 | `r4_c1_8_ambiguo_queda_sin` (sustituye al que espiaba `_capitulo_uno`) |
| R9 | los dos de congelada, con «C1.1.8» en vez de «C1.8»: siguen ejercitando el paso `forma` |
| R43 | `tests/test_f092_documentacion.py`: exige «`CI.08`, nunca» y que no salga `capitulo` |

R1–R4, R7, R8 y R10: texto sin cambios en `requirements.md`, y sus tests iguales salvo lo indicado.
R9 solo pierde la mención a R5.

## Campaña de mutación (repetida)

- **Recalculada** con `generar_mutantes` sobre `28d8d13a..HEAD`: 28/76/13/30 líneas, 3/34/0/3
  mutantes, **40 generados, 24 candidatos uno por línea**. Coincide. Log y JSON: 22 muertos, 2
  supervivientes, 0 timeouts, 0 sin veredicto, 857,2 s; las tres líneas base en verde.
- **Campaña no reejecutada**: 857,2 s (14 min) según el informe, por encima del umbral de 60 s.
- **RM1** [x] SHA medido 47c17acf; `git diff 47c17acf..HEAD -- services` sale vacío.
- **RM2** [x] 35,7 s × 24 = 857 s con 3 workers; 70,8 s por mutante frente a una base de 81–82 s.
- **RM3** [x] los 22 muertos del log cambian el comportamiento; ninguno es equivalente.
- **Superviviente `:101`** (antes `:99`): mismo mutante y mismo análisis, comprobado en la pasada
  anterior. No equivalente, aceptado por riesgo por el humano el 2026-12-12.
- **RM5 · Superviviente `:129`** (`nodo is None` → `not nodo`): **equivalente, confirmado.**
  `PartidaNodo` es un `@dataclass` sin `__bool__` ni `__len__`, ni en la clase ni en su única base,
  `object`; `PartidaNodo(ide=0, cod="")` es verdadero. `_buscar` solo devuelve `None` o un elemento
  de `hojas`. Ninguna entrada los distingue. Falta la **aceptación del humano**, que pide el líder.
- **RM6** N/A: no se quita ninguna guarda; se retira una regla por decisión del humano.
- **RM7** N/A en el delta: no toca ninguna puerta de orden entre colaboradores.
- El otro fichero, sin mutantes (repositorio, 13 líneas), no cambia: vale la declaración ya revisada.

## Documentos

- `requirements.md`, `design.md`, `tasks.md`, `ARCHITECTURE.md`, `azure-apps/partes.md`,
  `impl_F-092.md` y el bloque de la PARADA 2 de `current.md` dicen lo mismo: `CI.8`/`CI.08`, nunca
  `CI.1.8`. Las menciones que quedan a `_capitulo_uno` o `'capitulo'` son para decir que se retira.
- **C3 quater** [x] `azure-apps` 8fbca1f: solo `partes.md` (+3 −1), sin push (`main` va por delante).
- **C3 ter** [x] la cita del humano está atribuida y fechada en spec, design y `current.md`.
- «35 de 43»: `design.md:45` e `impl_F-092.md:31` avisan de que se midió con el paso retirado. Falta
  en un sitio (O1).

## Checkpoints

- **C1** [x] `bash harness/init.sh` (sin `ARNES_SIN_CACHE`, a petición del líder) → código 0, `ENTORNO LISTO`:
  raíz 2631 passed / 50 skipped, ejecutada; sv1–sv5 en verde por caché (sv3 se lanzó aparte, ver C4);
  `PUERTA COBERTURA` [OK] 100,0 % (54/54); `PUERTA TAMAÑO` [OK].
- **C2** [x] una sola feature activa; `features.json` válido; `current.md` al día.
- **C3** [x] solo lo previsto, en sv3; hexagonal intacta; sin secretos ni prints · C3 bis N/A (no entra
  ningún documento de fuera).
- **C4** [x] cada requisito cambiado con su test; sv3 entera lanzada aparte sin caché: 3329 passed, 2
  skipped.
- **C4 bis** [x] RED reproducida sobre `5f4e9515` en una copia del scratchpad: 17 failed, 100 passed,
  como dice el informe · [x] cobertura · [x] mutación (arriba) · [x] «Evidencias» coherente ·
  capa e2e N/A (`CAPA E2E: N/A`, ningún requisito `(capa: e2e)`).
- **C5** [x] `tasks.md` al día, con T21 y T24–T27 MANUAL abiertas a propósito · [x] árbol limpio.

## Observaciones (no bloquean)

- **O1 · `progress/spec_F-092.md:172`**: «la regla da la misma partida que eligió la persona en 35» va
  fechado el 2026-12-11, pero no avisa de que se midió con el paso ya retirado. Añadir la coletilla de
  `design.md:45`. Que nadie cite el 35 como acierto de la regla actual.
- **O2 · `progress/current.md:73`**: el bloque histórico «spec escrita, sin aprobar» aún lista D1
  («C1.8» como `CI.1.8`) «para validar con el humano». Lo corrige el bloque de la PARADA 2, más arriba;
  mejor marcarlo como superado. `current.md:13` cita solo el commit `5c29945` y falta `8fbca1f`.
- **O3 · `harness/features.json`**, campo `spec` de F-092 (y `BACKLOG.md`, que sale de él): sigue diciendo
  «D1 a». Desde el 2026-12-12 es la (c).
- Siguen en pie las de la pasada principal (permiso de lectura del Key Vault en el README, `Trim` de
  `GRAPH-KEY`, `-Quitar` no idempotente).

## Para el humano

1. Aceptar o no el superviviente `:129` como equivalente.
2. MANUAL abiertas: T21 (M0 repetida) y T24–T27.

Las propuestas de automejora de la pasada anterior siguen vigentes (`git show f48a7972:progress/review_F-092.md`).

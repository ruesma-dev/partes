Revisión incremental desde 2976d41 (pasada 3), sobre HEAD b8afdee; delta `2976d41..b8afdee`.

# F-080 · Review

**Veredicto: APPROVED.** El cambio requerido de la pasada 2 está cumplido con números reales,
y la línea nueva de `docs/ARCHITECTURE.md` describe bien el paso. El delta no toca código.

- Pasada 1 (`express`, 5b660a8): CHANGES_REQUESTED solo por la PUERTA TAMAÑO (impl 86 > 40).
- Pasada 2 (`estandar`, revisión completa sobre 2976d41): CHANGES_REQUESTED solo por
  documentación: faltaba «Evidencias» en `impl_F-080.md` y había una etiqueta sv3/sv4 cambiada. Código
  dado por bueno: `casar` sin escribir, `_juntar_lineas_safely` entre `_match` y
  `_compute_review_required`, y `juntar` que calcula todo antes de mutar (O1).

## Delta revisado (2976d41..b8afdee)
`git diff --stat`: `docs/ARCHITECTURE.md` (+6), `progress/current.md`, `progress/impl_F-080.md` y
`progress/review_F-080.md`. Sin cambios en `services/` ni en `harness/`: `features.json` vuelve al
mismo estado (`in_review`, `estandar`). Nada invalida lo aprobado en la pasada 2.
- 8bb4df3: O7, `ARCHITECTURE.md`.
- f7e5d70: «Evidencias» y etiquetas.
- 11cd94b (líder): O6, cabecera de `current.md`, y vuelta a `in_progress`.
- b8afdee (líder): vuelta a `in_review`.

## Nivel de rigor
`estandar`, declarado en `harness/features.json`. Exige fase RED y cobertura; la mutación y la capa
e2e son informativas. El diff no toca `harness/rigor.local.json`, cuya capa local solo trae
`mutacion.timeout_por_mutante_s`. Tope: 140 líneas.

## C1 · Portero
`ARNES_SIN_CACHE=1 bash harness/init.sh` en la copia: **exit 0, `ENTORNO LISTO`, 0 `[KO]`**.
- Raíz: 2555 passed, 50 skipped (647,4 s).
- sv1: 74 passed. sv2: 579 passed, 1 skipped.
- **sv3: 3008 passed, 2 skipped (37,2 s).**
- sv4: 4462 passed, 1 skipped (781,2 s). sv5: 2024 passed, 1 skipped.
- `[OK] PUERTA COBERTURA: 96.6% de 59 líneas cambiadas cubiertas (57/59, umbral 80% (global), nivel estandar)`.
- `[OK] PUERTA TAMAÑO: impl 118/220, review 133/140` (la 133 es la review de la pasada 2; esta queda por debajo).
- `PUERTA CARRIL: N/A (estandar)`. `CAPA E2E: N/A`.
- Avisos que no bloquean: ruff 1296 (deuda previa) e `infra` sin `comando_tests`.
- `git status` vacío después.

## Cambio requerido 1 de la pasada 2: cumplido
Cotejo de la sección `## Evidencias` de `impl_F-080.md` con mi ejecución:

| Fila | Informe | Mi ejecución | |
|---|---|---|---|
| Tests | F-080 `19 passed`; sv3 `3008 passed, 2 skipped` | sv3 `3008 passed, 2 skipped` | [x] |
| Cobertura | `96.6% … (57/59 …)` | idéntica | [x] |
| Mutación | «pendiente: campaña informativa del líder tras el APPROVED» | lo pedido | [x] |
| Tiempo sv3 | `39.51s` (pytest directo, ciclo 2) | 37,16 s | [x] mismo orden |
| Capa e2e | N/A, con la línea literal | `CAPA E2E: N/A` | [x] |

- Etiquetas de «Salida de `init.sh`» corregidas: sv3 3008, sv4 4462 (10:35), sv5 2024. Además se
  aclara que es la pasada `express`.
- El informe anota la línea `PUERTA TAMAÑO` tras el ciclo 2 (impl 118/220), que coincide con la mía.
- El título del informe pasa a `estandar; empezó en express`.

## O7 · línea de `docs/ARCHITECTURE.md`: correcta
Va en el punto 3 de «Semántica de dominio», junto a F-048, que es la otra regla de la ingesta de
sv3 sobre filas y horas. La he cotejado con el código:
- «mismo recurso, tipo, código de hora y misma partida»: es la clave de `juntar_lineas._clave`
  (`empleado.reside`, `tipo_hora`, `hora.ide`, partida).
- «casada a la misma, o `sin` con la misma leída o sin ninguna»: es lo que `partida_de` lleva por
  línea, ya revisado en la pasada 2.
- «sumando `horas` y `horas_extra_leidas`»: `juntar`, líneas 41-49.
- «dos partidas distintas siguen siendo dos líneas»: la partida forma parte de la clave.
- «en memoria, tras casar y antes de guardar, best-effort»: `persist_parte_pipeline.py:211-218`,
  con `_match`, después `_juntar_lineas_safely` y luego `_compute_review_required` y `save_parte`
  (233).
- «Solo ingestas nuevas»: el paso solo corre en la ingesta.

Omite los descartes (incidencias, sin recurso u hora casados, `horas` None, suma 0). Es un detalle
que está en el docstring del módulo y no hace falta en una línea de arquitectura.

## Checkpoints (pasada 2 dada por buena; se marca lo que toca el delta)
- **C1** [x] `init.sh` verde sin caché (arriba).
- **C2**
  - [x] Una feature activa.
  - [x] Rama `feature/F-080-juntar-lineas-sin-partida`.
  - [x] `current.md`: la cabecera ya dice «Feature activa: **F-080**» (O6 cerrado, 11cd94b).
  - [x] `history.md` intacto.
- **C3**
  - [x] Hexagonal, límite de servicio (solo sv3), sin `print` ni secretos. Sin cambios desde la pasada 2.
  - [x] `ARCHITECTURE.md` al día (O7 cerrado).
- **C3 bis** N/A: no entra ningún documento de fuera.
- **C3 ter** N/A: no se registra ninguna conversación; la decisión de la PARADA 1 va fechada en
  `features.json`.
- **C3 quater** N/A: sv3 no cambia lo que expone ni lo que consume; no se toca `azure-apps`.
- **C4**
  - [x] Cada `acceptance` tiene tests en verde (tabla abajo).
  - [x] Sin red ni BBDD.
  - [x] Dobles cruzados con el original (pasada 2).
  - N/A MANUAL: la feature no declara verificaciones manuales.
- **C4 bis**
  - [x] Nivel `estandar`.
  - [x] Fase RED: real, reproducida en la pasada 2 (`19 failed` en 1593251).
  - [x] Cobertura 96,6 %.
  - [x] **«Evidencias»** completa (arriba).
  - N/A por nivel: **mutación y RM1–RM7**. Son informativas en `estandar`; la campaña la lanza el
    líder tras este APPROVED y sus totales van al resumen.
  - N/A **capa e2e**: `CAPA E2E: N/A (ningún servicio declara el bloque e2e)`.
- **C4 ter** N/A: `init.sh` no señala ninguna ruta sensible.
- **C5**
  - [x] `sdd=false`, sin `tasks.md`; commits `F-080: ...` por paso.
  - [x] Árbol limpio.
  - [x] `features.json`: `in_review`, `estandar`.

## Acceptance → tests (`services/partes-persistencia/tests/test_f080_juntar_lineas.py`, 19 en verde)

| Acceptance | Tests |
|---|---|
| A1 · se juntan (sin partida o con la misma) | `a1_misma_partida_leida_equivalente`, `a1_sin_partida_leida_en_ninguna`, `a1_misma_leida_no_encontrada`, `a1_casadas_a_la_misma_partida_por_prefijo`, `a1_suma_horas_extra_leidas_y_extras_negativas`, `a1_entrada_f072`, `conserva_la_primera_y_el_orden` |
| A2 · no se juntan (Porsan) | `a2_porsan_sin_presupuesto_dos_partidas_dos_lineas`, `a2_partidas_casadas_distintas_no`, `a2_una_con_partida_otra_sin_no`, `a2_distinto_tipo_hora_no`; más `distinto_recurso`, `incidencias`, `sin_obra`, `presupuesto_ilegible`, `sin_conciliador`, `suma_cero`, `horas_none` |
| A3 · `init.sh` verde y APPROVED | `init.sh` en verde (pasada 3); APPROVED |
| Refactor de `casar` | `casar_igual_que_conciliar_todos` y `test_f072_conciliacion` |

## Cambios requeridos
Ninguno.

## Observaciones (no bloquean; para el humano)
- **O2**: si la primera línea casa X por categoría y la segunda casa X por leída, queda la automática.
- **O4**: el `casar` anticipado duplica en el log los WARNING de «NO encontrada».
- **O5**: el portal verá una sola línea; las absorbidas pierden `line_index`, leída y categoría. El
  original sigue en `raw_extraction_json`.
- **O8**: el tiempo de sv3 en «Evidencias» sale de un pytest directo, porque en `init.sh` sv3 se sirvió
  de la caché. Es válido y está dicho, aunque lo más limpio es tomarlo de `ARNES_SIN_CACHE=1`.

## Automejora (propuesta, no aplicada)
`leader.md`, regla del carril: al subir una feature de `express` a otro nivel, el relanzamiento del
implementer debe pedir de forma explícita lo que el nuevo nivel añade al informe («Evidencias» y, si
falta, la fase RED). Aquí eso costó un ciclo entero, el 2, solo por documentación.

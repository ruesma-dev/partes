<!-- progress/review_F-092.md -->
Revisión de evidencias desde eda84d9a (pasada 2 de evidencias), delta `eda84d9a..6f67e034`.

# F-092 · Review del reviewer

- **Veredicto: APPROVED** (pasada 2 de evidencias). El superviviente de `partida_conciliador.py:99`
  queda presentado como **no equivalente aceptado por riesgo**, con un análisis que he comprobado y
  es cierto. Su aceptación es del **humano en la PARADA 2** (rigor `critico`).
- **Pasada principal** (resumen): APPROVED en fab5e0cd tras un CHANGES_REQUESTED (MANUAL fuera de
  `current.md`). Detalle: `git show fab5e0cd:progress/review_F-092.md`.
- **Pasada 1 de evidencias** (resumen): CHANGES_REQUESTED en eda84d9a porque el superviviente se
  declaraba equivalente y no lo era (contraejemplo `'ß'` contra hoja `SS`). Detalle completo, con
  RM1–RM7 y la verificación de la campaña: `git show eda84d9a:progress/review_F-092.md`.
- **Nivel de rigor:** `critico`, declarado en `harness/features.json`: fase RED, cobertura ≥ 90 %,
  mutación exigida con cero supervivientes salvo justificación escrita aceptada por el humano,
  RM1–RM7. `rigor.local.json` no cambia en la rama.
- F-092 pasa a **`human_review`** con este commit.

## El delta

- `git diff --stat eda84d9a..6f67e034`: solo `progress/current.md`, `progress/impl_F-092.md` y
  `progress/mutacion_F-092.md`. **Ningún cambio de producción, tests, `tasks.md` ni del JSON de
  mutación**: los totales de la campaña (28 evaluados, 27 muertos, 1 superviviente, 0 timeouts,
  792,5 s) y lo verificado en la pasada 1 siguen valiendo. RM1 intacto: ningún commit posterior a
  `fab5e0cd` toca el alcance medido.

## Comprobación de lo que dice el nuevo análisis

Reproducido en memoria (funciones puras de sv3, sustituyendo `_buscar` en el proceso, sin tocar el
árbol; `git status` limpio después):

| Afirmación del análisis | Comprobado |
|---|---|
| `norm_cod` vacío y `forma_partida` no, para `ß`, `ı`, `ﬁ`, `ſ` | [x] `()` frente a `('SS',)`, `('I',)`, `('FI',)`, `('S',)` |
| `_match_codigo_leido('ß', [hoja 'SS'])`: original `(hoja, 'forma')`, mutante `(None, None)` | [x] idéntico |
| Causa: `.upper()` antes de partir en `forma_partida`, después en `norm_cod` | [x] coincide con la pasada 1 |
| Ninguna hoja desde la 0672 con forma `SS`/`I`/`FI`/`S` (M0) | [x] consta en `specs/F-092-…/design.md:40` (M0 del 2026-12-11: `CI`, `CP`, `CD`, `CI0`, `C0`, `CD1`, `CD2`, `CO`) |
| El mutante deja la línea en blanco, lo prudente | [x] `(None, None)` = sin partida |
| `equiv_f092.py` deja de ser evidencia | [x] dicho, con el motivo (alfabeto sin esos caracteres) |
| (b) y el cambio de `forma_partida` descartados; salida si el humano no acepta | [x] |

**Ninguna mención a «equivalente» para ese superviviente** salvo para negarlo:
`grep -i equivalen` da `mutacion_F-092.md:72-73` («**No es equivalente** … La primera versión de
este análisis lo declaraba equivalente»), `:90` («no prueban la equivalencia»),
`impl_F-092.md:143,156` y `current.md:12` («no equivalente aceptado por riesgo»). La línea 62 de
`mutacion_F-092.md` es la plantilla genérica de la herramienta; las demás de `current.md` son de
otras features.

## Checkpoints (pasada 2 de evidencias)

- **C1** [x] `bash harness/init.sh` (sin `ARNES_SIN_CACHE`, a petición del líder) → código 0,
  `ENTORNO LISTO`: raíz 2631 passed / 50 skipped ejecutada; sv1–sv5 en verde por caché (ningún
  servicio cambia desde el verde sin caché de la pasada 1: el delta es solo `progress/`);
  `PUERTA COBERTURA` [OK] 100,0 % (65/65); `PUERTA TAMAÑO` [OK].
- **C4 bis**
  - [x] Informe de mutación de `python -m harness.mutacion`, sin `PENDIENTE`, sin
    «⚠ CAMPAÑA NO VÁLIDA», «Sin veredicto (base rota)» = 0 (pasada 1, sin cambios).
  - [x] Totales recalculados y cotejados con el log en la pasada 1; el delta no toca el alcance.
  - [x] **Supervivientes**: el único lleva ahora una justificación escrita cierta (no equivalente,
    aceptado por riesgo; contraejemplo y causa reproducidos). En `critico` queda **pendiente de la
    aceptación expresa del humano en la PARADA 2**: el líder se la pide con el contraejemplo.
  - [x] RM1, RM2, RM3, RM7 (pasada 1) · RM5 [x] ya no hay equivalente declarado; reproducido el
    contraejemplo del no equivalente · N/A RM6 (sin cambios de producción).
  - [x] Fila «Mutantes» de `impl_F-092.md` y `current.md` coherentes con el informe.
  - Capa e2e: N/A (`CAPA E2E: N/A`, ningún requisito `(capa: e2e)`).
- **C5** [x] tareas `[x]` salvo T20–T27 MANUAL abiertas a propósito · [x] árbol limpio.

## Para la PARADA 2 (líder → humano)

1. Aceptar o no el superviviente `partida_conciliador.py:99` como **no equivalente aceptado por
   riesgo** (solo cambia el resultado con partidas leídas hechas solo de `ß`, `ı`, `ﬁ`, `ſ`… y una
   hoja `SS`/`I`/`FI`/`S`). Si no se acepta: cambiar `forma_partida` (propuesta aparte, vuelve a
   la pasada principal).
2. Las MANUAL T21 y T24–T27 siguen abiertas.

## Observaciones (no bloquean)

- Las de la pasada principal siguen en pie (permiso de lectura del Key Vault en el README, `Trim` de
  `GRAPH-KEY`, `-Quitar` no idempotente, `CI0.x` y «CT 0 10»).

## Propuesta de automejora (para el humano; no aplicada)

- **Equivalencias de normalización de texto**: añadir a RM5 (o a `implementer.md`) que, si la
  demostración de un equivalente recorre un universo de caracteres, ese universo incluya los que
  cambian de clase al pasar a mayúsculas o minúsculas (`ß`, `ı`, `İ`, `ﬁ`, `ſ`).
- Las tres de la pasada principal (MANUAL en `current.md` como aviso de `init.sh`; aviso de `critico`
  en `human_review` sin `mutacion_F-XXX.md`; `infra` en `harness/servicios.json`) siguen vigentes.

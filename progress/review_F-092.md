<!-- progress/review_F-092.md -->
Revisión de evidencias desde fab5e0cd, delta `fab5e0cd..1c92321c` (T19, campaña de mutación).

# F-092 · Review del reviewer

- **Veredicto: CHANGES_REQUESTED** (pasada de evidencias). Un solo motivo: el superviviente de
  `partida_conciliador.py:99` se declara **equivalente y no lo es**; tengo un contraejemplo
  reproducido (abajo). Todo lo demás de la campaña cuadra.
- **Pasada principal** (resumen): APPROVED en fab5e0cd tras un CHANGES_REQUESTED en la pasada 1
  (MANUAL fuera de `current.md`). Detalle: `git show fab5e0cd:progress/review_F-092.md`.
- **Ciclos**: este es el **segundo** CHANGES_REQUESTED de F-092 (cuenta en los 2 ciclos): el líder
  decide con el humano si va otro ciclo.
- **Nivel de rigor:** `critico`, declarado en `harness/features.json`. Exige fase RED, cobertura ≥ 90 %,
  mutación exigida (uno por línea, muestreada sobre el tope) con **cero supervivientes salvo
  justificación escrita aceptada por el humano**, RM1–RM7. `rigor.local.json` no cambia en la rama.
- F-092 **sigue en `in_review`**: no la paso a `human_review`.

## El delta

- `git diff --stat fab5e0cd..1c92321c`: `progress/current.md`, `progress/impl_F-092.md`,
  `progress/mutacion_F-092.{md,json}` y `tasks.md` (T19 `[x]`). **Ningún cambio de producción ni de
  tests**: nada de lo aprobado queda invalidado.
- `ARNES_SIN_CACHE=1 bash harness/init.sh` → **código 0**, `ENTORNO LISTO`: raíz 2631 passed / 50 skipped; sv1 81; sv2 622; sv3 3304; sv4 4578; sv5 2024; `PUERTA COBERTURA` [OK] 100,0 % (65/65); `PUERTA TAMAÑO` [OK].

## Verificación de la campaña

- **Totales contra el log** (`mut_f092.log` del scratchpad de la sesión): 28 evaluados, 27 muertos,
  1 superviviente, 0 timeouts, 0 sin veredicto, 792,5 s; las 28 líneas del log coinciden con el
  informe (operador, original → mutado). Líneas base en verde en los tres workers (sv2 ~34 s, sv3 ~61 s).
- **Recálculo independiente** (`harness.alcance.alcance_de_feature` + `generar_mutantes`, cálculo
  puro, árbol limpio después): base `28d8d13a`; 161 líneas en alcance (28/90/13/30) y 52 mutantes
  (3/46/0/3) en 28 líneas distintas. Coincide fichero a fichero con el informe.
- **Ámbito de T19**: `partida_conciliador.py`, `fetch_registros_para_partida`
  (`sqlalchemy_parte_repository.py`), `sharepoint_parte_storage.py` y `extract_parte_pipeline.py`:
  exactamente los cuatro ficheros del alcance.
- **Fichero sin mutantes** (`sqlalchemy_parte_repository.py`, 13 líneas): prueba de control,
  `generar_mutantes` sobre el fichero entero sin exclusión de alcance → 339 mutantes. El generador
  funciona; el cero es del alcance (docstring, columnas del `select`, desempaquetado), como declara
  el implementer. Aceptado.
- **Campaña no reejecutada: 792,5 s según el informe** (> 60 s). Recálculo puro + RM1–RM7.

## Reglas RM1–RM7

- **RM1** [x] SHA medido `fab5e0cd…` = el aprobado; desde ahí solo cambian `progress/` y `tasks.md`:
  el alcance medido es el que reviso.
- **RM2** [x] Media 28,3 s por mutante con 3 workers; 28 × 28,3 ≈ 792 s = tiempo total. Media por
  mutante con suite entera 58,7 s frente a bases de 34 y 61 s: coherente (con `-x` los muertos abortan
  antes). Sin saltos de orden de magnitud.
- **RM3** [x] Ninguno de los 27 muertos es equivalente: los de índice (`grupos[2]`, `prefijo[1]`,
  `m.group(2)`) lanzan `IndexError`, `list - list` lanza `TypeError`, los `or`→`and` dan `None.strip()`
  o cadena vacía, el `congelada=True` por defecto cambia a quien no la pasa.
- **RM4** — no hizo falta para los muertos. Para el superviviente, ver RM5.
- **RM5** [ ] **Reproduje el equivalente declarado y falla.** La justificación dice que
  `forma_partida` «parte en los mismos grupos que `norm_cod`», así que con `norm_cod(leida)` vacío
  la forma también sale vacía. Es falso para letras no ASCII cuya **mayúscula sí es ASCII**:
  `norm_cod` parte por `[^0-9A-Za-z]` **antes** de poner mayúsculas, `forma_partida` hace `.upper()`
  **antes** de partir por `[^0-9A-Z]`:

  | leida | `norm_cod` | `forma_partida` |
  |---|---|---|
  | `'ß'` | `()` | `('SS',)` |
  | `'ı'` (i sin punto) | `()` | `('I',)` |
  | `'ﬁ'` (ligadura) | `()` | `('FI',)` |
  | `'ſ'` (s larga) | `()` | `('S',)` |

  Con una hoja de `cod` que case esa forma, el comportamiento observable cambia (sustituyendo
  `_buscar` en memoria, sin tocar el árbol):
  `_match_codigo_leido('ß', [hoja 'SS'])` → original `(hoja 7, 'forma')`, mutante `(None, None)`;
  igual con `'ı'`/`'I.01'` y `'ﬁ'`/`'FI'`. El universo del script (`0123C1ILJT|.- aAxñ` + aleatorias)
  no incluía ninguno de esos caracteres; la `ñ` no los delata porque su mayúscula `Ñ` tampoco es ASCII.
- **RM6** N/A: no se quitó ninguna guarda; el delta no toca producción.
- **RM7** [x] hecho en la pasada 1 (cinco mutaciones de orden en `infra/`, todas en rojo).

Valoración del riesgo real (para el humano, no cambia el veredicto): la diferencia exige una partida
leída **sin ningún alfanumérico ASCII** y con `ß`, `ı`, `ﬁ`, `ſ` o similares, y además una hoja cuyo
código case esa forma. Con códigos de Sigrid tipo `03.09.01` / `CI.1.8` el riesgo es prácticamente
nulo, y el mutante (parar con objetivo vacío) es incluso más prudente que el original. Pero en
`critico` la PARADA 2 no puede aceptar una equivalencia que no lo es: lo que se le pide al humano
tiene que ser cierto.

## Checkpoints (pasada de evidencias)

- **C1** [x] `init.sh` sin caché, código 0 (todas las suites en verde).
- **C4 bis**
  - [x] Rigor declarado (`critico`); fase RED, cobertura 100,0 % (65/65) y «Evidencias»: aprobados en
    la principal; la fila «Mutantes» de `impl_F-092.md` ya trae los totales reales.
  - [x] Informe de mutación generado por `python -m harness.mutacion`, sin `PENDIENTE`, sin
    «⚠ CAMPAÑA NO VÁLIDA», «Sin veredicto (base rota)» = 0 y línea base corrida.
  - [x] Totales recalculados y cotejados con el log (arriba). Campaña completa: 28 ≤ tope 100.
  - [x] Fichero sin mutantes con declaración y prueba de control.
  - [ ] **Supervivientes**: el único lleva una justificación de equivalencia **falsa** (RM5).
  - [x] RM1, RM2, RM3, RM7 · N/A RM6 (sin cambios de producción).
  - Capa e2e: N/A (`CAPA E2E: N/A`, ningún requisito `(capa: e2e)`).
- **C5** [x] T19 `[x]` con commit `F-092 T19:`; T21 y T24–T27 MANUAL abiertas a propósito · [x]
  árbol limpio.

## Cambios requeridos

1. `progress/mutacion_F-092.md`, superviviente 1 (`partida_conciliador.py:99`): el análisis afirma
   una equivalencia que no se sostiene. Elegir **una** salida y reflejarla también en la fila
   «Mutantes» de `progress/impl_F-092.md` y en `progress/current.md`:
   - **(a) Recomendada, sin tocar producción:** reescribir el análisis como **superviviente no
     equivalente aceptado por riesgo**: citar el contraejemplo (`'ß'` contra una hoja `SS`, original
     `forma`, mutante `sin`), la causa (`.upper()` antes de partir en `forma_partida`, después en
     `norm_cod`) y por qué el riesgo es nulo en la práctica. La acepta o no el humano en la PARADA 2.
   - **(b)** Matarlo con un test que fije el comportamiento actual (`'ß'` casa por `forma` con `SS`).
     Desaconsejado: fija como requisito un efecto colateral que nadie ha pedido.
   - Cambiar `forma_partida` (mayúsculas solo ASCII o partir antes de `.upper()`) es un cambio de
     producción y de diseño: si se quiere, se propone al humano y vuelve a pasar por la principal.
   - En cualquier caso, ampliar el script de equivalencia (o retirarlo como evidencia) con
     caracteres cuya mayúscula cambia de clase: `ß ı ﬁ ſ`.

La aceptación de cualquier superviviente en `critico`, sea equivalente o no, es del **humano en la
PARADA 2**: el reviewer solo comprueba que lo que se le presenta es cierto.

## Observaciones (no bloquean)

- Las de la pasada principal siguen en pie (permiso de lectura del Key Vault en el README, `Trim` de
  `GRAPH-KEY`, `-Quitar` no idempotente, `CI0.x` y «CT 0 10»).

## Propuesta de automejora (para el humano; no aplicada)

- **Equivalencias de normalización de texto**: añadir a RM5 (o a `implementer.md`) que, si la
  demostración de un equivalente recorre un universo de caracteres, ese universo incluya los que
  cambian de clase al pasar a mayúsculas o minúsculas (`ß`, `ı`, `İ`, `ﬁ`, `ſ`). Un `.upper()` o
  `.lower()` a un lado y no al otro de una comparación es justo lo que un muestreo ASCII no ve.
- Las tres de la pasada principal (MANUAL en `current.md` como aviso de `init.sh`; aviso de `critico`
  en `human_review` sin `mutacion_F-XXX.md`; `infra` en `harness/servicios.json`) siguen vigentes.

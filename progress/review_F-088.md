<!-- progress/review_F-088.md -->
Revisión incremental desde 67d8349 (pasada 2, principal) · HEAD 0cb2bbd · commits 6f86d47..0cb2bbd

# F-088 · Review (reviewer, 2026-12-03)

**Veredicto: APPROVED** (pasada principal; SHA aprobado **0cb2bbd**). Los dos cambios de la pasada 1
están resueltos y probados. f6a92ca (posterior, del líder) solo añade `progress/mutacion_F-088.*`.

Pasada 1 (c839564, 2026-12-02): CHANGES_REQUESTED por (1) la suma de R22 sin las horas nuevas con
el conflicto real de sv5 y (2) sin test de «Añadir» en el modal de resultado; sv5 aprobado entonces.
Lo aprobado hasta 67d8349 queda dado por bueno: aquí solo el delta (app.js, tres ficheros de test
de sv4/sv5, un test raíz nuevo, design §5/§7 y R4). El delta no toca firmas públicas, ficheros de
producción de sv5 ni el alcance de la campaña fuera de `app.js`.

**Nivel de rigor: `critico`** (declarado). Mutación, RM1–RM7 y capa e2e: **pendiente: pasada de
evidencias** (campaña incremental del líder sobre 0cb2bbd en marcha).

## Lo que ejecuté yo (resultado real)

| Qué | Resultado |
|---|---|
| `ARNES_SIN_CACHE=1 bash harness/init.sh` en `partes-wt-f088` (HEAD 0cb2bbd) | **EXIT=0**. Raíz 2555 passed/50 skip (1339 s), sv1 74, sv2 579/1 skip, sv3 2989/2 skip, sv4 4334/1 skip (1081 s), sv5 2024/1 skip; COBERTURA 100 % (46/46); TAMAÑO, CARRIL y CAPA E2E OK; ruff 1262 (aviso). Sin inestables |
| Test raíz `tests/test_f088_conflicto_real_js.py` con el `app.js` de 67d8349 (copia `git archive`) | 1 failed («quedarán 6 h», debía 14 h), 1 passed (la premisa): **falla sin el arreglo** |
| El mismo con el `app.js` de HEAD | 2 passed |
| Mutación Y repetida a mano (`var claves = dec2.pisar;`) | **MATA**: cae `test_f088_r25_resultado_anadir_va_a_confirmar_por_ejecutar` |
| Otras 6 mutaciones de `app.js` (copia, `test_f088_modal_js.py`, base 20 passed) | 6 MATAN: `dec` sin `anadir` (Y2), `nuevas[]` ignoradas (N1), `nueva_can` ignorada (N2), sin `esc` en nombre (E1), `ide` de contexto (E2) y `hmores_ide` de resultado (E3) |
| 2 mutaciones de R4 en sv5 contra el test nuevo **solo** | 2 MATAN: WARNING para toda ambigua (R4a), ambigua sin conflicto retenida (R4b) |
| `ruff check .` sobre `git archive` de 9467c81, 5d73a57, c839564 y HEAD | 1262 / 1223 / 1262 / 1262; mismo conjunto en base y en HEAD (ver punto 6) |
| Mutante `app.py:2682` (`if not any(…)`) a mano, mismo entorno que la campaña | 46 failed / 90 passed en `test_f022_aprobar_seleccion` + `test_f088_envio` (punto 7) |

## Juicio sobre lo pedido

1. **Cambio 1 (R22): resuelto.** `conflictosHtml` calcula `nueva[can, tot]`: si viene `nueva_can`
   (o `nueva_tot`) no nulo, manda (`Number(v) || 0`); si no, Σ `Number(n[k]) || 0` de `nuevas[]`,
   redondeada a 2 decimales. La suma «Si añades» parte de `nueva[0]`. El test raíz genera el
   conflicto en un subproceso con `cwd` en sv5 desde `Conflicto`/`LineaSigrid` y `asdict` (no a mano),
   afirma que no trae `nueva_can`, lo pinta bajo node y exige «14 h» y «nueva: 8 h · 120 €»; con el
   `app.js` anterior cae. Bordes: las dos a la vez ⇒ manda `nueva_can` (test r22_si_viene…);
   `can` nulo ⇒ 0 (test r22_la_suma_sin…); `can` en texto numérico («8») suma bien; un texto no
   numérico («8,5») cuenta 0 sin avisar (sv5 manda siempre `float`: observación 2).
2. **Cambio 2 (R23/R25): resuelto.** Y muere con el test nuevo, que además afirma `dec.anadir` con
   las dos claves y `plan.sincronos == ["obr-10"]` (Y2 también muere).
3. **Escapado: correcto y sin relajar nada.** Solo cambia la cabecera, el contexto y la lista de
   escritas; `esc` deja igual texto normal y números (códigos `PT26/…`, `HL01`, ides). Los atributos
   `value`/`name`/`data-op` de los radios no cambian en el delta. Tests existentes: el único tocado
   fuera de lo nuevo es el fixture `CONFLICTO` de `test_f088_modal_js.py`, que pierde `nueva_can`
   (ahora r22 saca el 8 de `nuevas[]`: más exigente, no menos); r22_la_suma_sin… cambia su entrada
   nula de `nueva_can` a `nuevas[].can` y gana una aserción. f053, f022, f034 y f002 no se tocan.
4. **Spec y test de R4: aceptados.** design §5 ya no promete el motivo en el badge; §7 quita la
   comprobación de «Sincronizar» de M1 con su motivo; R4 dice ahora que una ambigua sin conflicto se
   escribe sin WARNING, que es lo que el código hacía desde la pasada 1 (desviación 4 aceptada
   entonces). Sin RED posible: es caracterización de un comportamiento existente, lo acepto; y
   discrimina: R4a y R4b mueren contra ese test solo.
5. **C1-4: correcto.** El test raíz usa `escalar_timeout(60)` y `escalar_timeout(30)` en sus dos
   `subprocess.run`; `tests/test_f019_tiempos.py` y `harness/tiempos.py` no aparecen en el diff de
   la rama, y el barrido de `test_f019_r22` pasa en mi init.sh.
6. **ruff: los 39 avisos no son de F-088.** Salen todos de
   `services/partes-front/tests/test_f057_pedido_celda.py`, que llegó con la integración de `dev`
   (F-057, 7778035). El 1223 del implementer se midió antes de integrar (5d73a57); `dev` 9467c81 ya
   da 1262, y HEAD da exactamente el mismo conjunto que `dev`: F-088 añade 0 avisos (ninguno en
   ficheros `f088`).
7. **Superviviente `app.py:2682` de la campaña (no bloquea).** Lo confirmo como falso superviviente:
   `generar_mutantes` produce exactamente `if not any(…)` (col 11, CRLF del worktree no desplaza la
   columna) y, aplicado a mano con `PYTHONDONTWRITEBYTECODE=1` y `PYTHONPYCACHEPREFIX` vacío (lo que
   pone `EjecutorPytest.entorno`), tumba 46 tests: hasta `encolar` con lista vacía da 422. Con la
   selección de tests desactivada, la suite entera no puede salir con 0. Descartado: bytecode y
   aplicación del mutante. No lo reproduzco sin la salida de pytest de ese mutante, que el informe
   no guarda (propuesta abajo). Los otros tres (`"ok": False → True`) eran reales y el ciclo 1 los
   mata (`ok is False` en los tres 422).

## Checkpoints (delta; el resto, como en la pasada 1)

- C1 [x] init.sh sin caché: exit 0, todas las suites en verde a la primera.
- C2 [x] Una sola activa (F-088 `in_review`), rama correcta.
- C3 [x] Primera línea con ruta en el test raíz nuevo; sin prints ni secretos; datos sintéticos.
- C3 quater [x] Sin cambios en `azure-apps` en este ciclo (el contrato no cambia: el arreglo es de sv4).
- C4 [x] Cada R con test que pasa; R22 probado con el conflicto real de sv5; R25 con «Añadir» en el
  modal de resultado. Sin red ni BBDD (node y subproceso local). MANUAL: M1–M3 (T12–T13).
- C4 bis: RED [x] del ciclo (salida real en el informe; la del test raíz la reproduje). R4 sin RED,
  justificado (punto 4). Cobertura [x] 100 % (46/46). Mutación, RM1–RM7: pendiente: pasada de evidencias.
- C3 bis, C3 ter, C4 ter: N/A (sin documentos externos, sin conversación, sin `rutas_sensibles.json`).
- C5 [x] Commits `F-088 C1-n`; T11–T13 abiertas a propósito (líder y humano); árbol limpio (los
  `progress/mutacion_F-088.*` de la primera campaña los commiteó el líder en f6a92ca).

## Cobertura requisito → test (cambios del ciclo en negrita)

| R | Test(s) | R | Test(s) |
|---|---|---|---|
| R1 | `pipeline_anadir` r1_inserta…, r1_todo_bajo_el_lock | R16 | `envio` r16 ×3 (**+ `ok is False`**) |
| R2 | r2 ×2 | R17 | r17 ×3 (**+ `ok is False`**) |
| R3 | r3 ×6 | R18 | r18 |
| R4 | r4 ×2, **r4_ambigua_sin_conflicto…** | R19 | r19 ×2, r15_la_traza… |
| R5 | r5 ×2 | R20 | r20 ×2 (+ f022 r24, f002 r12) |
| R6 | r6 ×4 | R21 | `modal_js` r21 ×2 |
| R7 | r7 ×2 | R22 | r22 ×4, **`tests/test_f088_conflicto_real_js.py` ×2** |
| R8 | r8 | R23 | r23 ×3 |
| R9 | r9 ×3; f053 intacto | R24 | r24 |
| R10 | r10 | R25 | r25 ×3, **r25_resultado_anadir_va_a_confirmar…** |
| R11 | r11 | R26 | r26 |
| R12 | r12 | R27 | r27 ×2 |
| R13 | `contrato` r13 ×5 | R28 | r28 (+ f022 r28) |
| R14 | r14 | R29 | `envio` r29; `azure-apps` revisado en la pasada 1 |
| R15 | `envio` r15 ×5 (**+ `ok is False`**) | obs. 1 | **obs1 ×2** (escapado) |

## Cambios requeridos

Ninguno en esta pasada. Para la pasada de evidencias: la campaña sobre 0cb2bbd tiene que dar por
muertos 2678, 2684 y 3529, y el análisis del 2682 tiene que quedar escrito (punto 7).

## Observaciones (no bloquean)

1. Sigue abierta la obs. 3 de la pasada 1 (`junto_a` de varios registros de una clave sale de los
   choques del primero; en obra agrupada con partidas distintas podría nombrar una de otra partida).
   Limitación conocida, igual que «pisar».
2. `nuevas[].can` en texto no numérico cuenta 0 en silencio. Hoy no ocurre (sv5 manda `float`).
3. Formato: el «nueva: X h · Y €» sale con punto decimal (`num` devuelve el número tal cual) y la
   suma «Si añades» con coma. Es cosmético y el estilo de `num` es previo.

## Automejora (propuesta, no aplicada)

- `harness/mutacion.py`: guardar en el JSON, por cada superviviente, el código y la cola de la
  salida de pytest (y el worktree donde corrió). Con eso el 2682 se habría diagnosticado leyendo, sin
  repetir 40 min de suite; hoy un falso superviviente solo se ve repitiéndolo a mano.
- Se mantiene la de la pasada 1 para C4 (fixtures de otro servicio generados desde su modelo): el
  test raíz de este ciclo es justo ese patrón.

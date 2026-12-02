<!-- progress/review_F-088.md -->
Revisión completa (pasada 1, principal) · rama `feature/F-088-anadir-linea-en-conflicto`, HEAD c839564, base `dev` 9467c81

# F-088 · Review (reviewer, 2026-12-02)

**Veredicto: CHANGES_REQUESTED** (2 cambios: un fallo real de R22 en producción y un hueco de test en
el modal de resultado). sv5 —lo que se escribe en Sigrid— está bien y bien probado.

**Nivel de rigor: `critico`** (declarado). Exige RED, cobertura ≥ 90 %, mutación sin supervivientes
injustificados y RM1–RM7; el diff no toca `rigor.local.json`. Mutación, RM1–RM7 y capa e2e:
**pendiente: pasada de evidencias** (T11 la lanza el líder).

## Lo que ejecuté yo (resultado real)

| Qué | Resultado |
|---|---|
| `ARNES_SIN_CACHE=1 bash harness/init.sh` en `partes-wt-f088` | Suites en verde: raíz 2553 passed/50 skip (1840 s), sv1 74, sv2 579, sv3 2989, sv4 4329/1 skip (2347 s), sv5 2023/1 skip; COBERTURA 100 % (46/46). Único KO: PUERTA TAMAÑO de **este** informe en borrador (146 > 140); recortado y comprobado con `python -m harness.tamano --feature F-088` |
| RED de T1: sv5 de db794f4 en copia (`git archive`), `pytest test_f088_*` | `ERROR` de colección (`MOTIVO_ANADIDA` no existe): coincide con el informe |
| 12 mutaciones a mano en sv5 (copia en scratchpad, `sys.executable -m pytest -x`, base 34 passed) | 11 MATAN; la 12.ª es un control equivalente (variable muerta) y SOBREVIVE, como debe (RM3) |
| 15 mutaciones a mano en sv4 (copia, base 32 passed) | 14 MATAN; **1 SOBREVIVE** (cambio requerido 2) |
| Conflicto serializado como lo hace sv5 (`asdict(Conflicto)`) pintado con `conflictosHtml` | «Si añades: quedarán **6 h**» con 6 h en Sigrid y 8 h nuevas: debería decir 14 h (cambio 1) |

Matan, entre otras: añadir también anula (A), clave ambigua se pisa o se añade (B, C), **la cola
añade** (F), sobre con la lista (P), `encolar` acepta (O), defecto «Añadir» (U), R26 olvidado (V),
suma sin la nueva (Z). Sobrevive: «Aplicar lo elegido» solo con pisar (Y).

## Juicio propio sobre lo pedido

1. **Lo que se escribe en Sigrid (sv5): correcto.** Una clave en `anadir` solo entra en `res.anadidas`
   y en `anadida_de`; el bucle de `stmt_anular_linea` (`registro_pipeline.py:969-978`) sigue filtrando
   por `pisar`, y el `INSERT` lleva `pisadas_de.get(...)`, vacío para la añadida: ninguna sentencia
   toca la línea que choca (mutación A lo demuestra). Clave en las dos listas: sale de las dos antes de
   evaluar y cae en `pendientes_confirmacion` + `bloqueadas`. Clave que ya no es conflicto bajo el
   lock: el bucle recorre `pf.conflictos`, así que no tiene efecto (R5). Omisiones (`parte_cerrado`,
   `incidencia_en_sigrid`, `linea_enlazada`, CIZ ajeno, franquicia, misma partida en agrupada) ocurren
   en `_evaluar` paso 7, antes de que exista el conflicto: «añadir» no las alcanza. **R9 en el diff**:
   con `anadir` vacía, `ambiguas` es vacía, `pisar` no cambia, la rama `elif` no se ejecuta y
   `anadida_de` queda vacío; las sentencias, el resultado (salvo la clave nueva `anadidas: []`) y los
   logs son los de antes. `test_f053_pipeline_pisado.py` no se ha tocado y pasa.
2. **Las seis desviaciones: aceptables.** (1) `value` = clave: lo pide R21 literal; requirements manda.
   (2) `anadir_claves` solo si hay alguna: `PeticionIn` la pone `[]` por defecto y `ejecutar` pasa
   `set()`, idéntico a `None` (r9 lo compara); por la cola el publicador escribe siempre `[]` y el
   consumidor no la lee (`transfer_consumer.py:94`; mutación F). (3) Texto propio del 422: R15 no fija
   texto. (4) WARNING solo si es conflicto: sin conflicto no hay «sus líneas» que retener; coherente
   con R5, y sv4 ya corta con 422. (5) N = escritas con `junto_a`: es lo que R27 cuenta. (6) Sin efecto.
3. **Tests enmendados: ninguno relajado.** f002 r12 cambia la palabra buscada por la del texto nuevo;
   f022 r22 añade `anadidas: []` al plano exacto (sigue siendo igualdad exacta); f022 r28 **gana** una
   aserción; f047 r23 mantiene el 301 y descuenta una función nombrada por R23; el espía de f060 solo
   acepta el kwarg nuevo que el endpoint pasa siempre. f053 r19 conserva «(no se borra)» y «OTRO codigo».
4. **Los tests nuevos discriminan**, incluidas las ausencias (no se pisa: A; no por la cola: F, P, O;
   no en lo omitido: r6 ×4 con «escribir» ausente). Salvo el hueco del cambio 2.
5. **El modal**: «Pisar» por defecto en los dos (U). R26 bien: lo dejado vuelve «No registrar» (V),
   con las mismas claves con prefijo en los dos modales (`grupoHtml` y `mostrarResultadoGrupos` usan
   `g.clave`). **La suma de R22 está mal en producción** (cambio 1). Escapado: todo lo que F-088 añade
   va con `esc` o es constante/número; lo no escapado es previo (observación 1).
6. **Logs y motivos de sv5**: ASCII, sin nombres, DNIs ni `tex`; `motivo_anadida` recorta a 255 (test).
7. **Gemelos**: ninguno de la lista cerrada en el diff; sv4 guarda el motivo de sv5 tal cual.

## Checkpoints

- C1 [x] init.sh sin caché: todo en verde salvo el tamaño de mi borrador (ya corregido; no es de la
  feature). Sin inestables. Ficheros del arnés presentes.
- C2 [x] Una sola activa (F-088 `in_review`), rama correcta. `current.md` arrastra F-085: del líder.
- C3 [x] Hexagonal: regla pura en `application/services/pisado.py`, modelo en `domain`, contrato en
  `interface_adapters`. Primera línea con ruta en los ficheros nuevos; sin prints ni secretos; tildes
  solo en textos de sv4 (portal), no en sv5.
- C3 quater [x] azure-apps 608e799: solo `partes.md`, commit aparte, en `main` sin push (`ahead 7`,
  ninguno empujado por agentes). Cubre lo que pide `design.md` §9: nota F-022 (≈142), §3.4 (≈553),
  §3.5 punto 5 y punto 6, y la nota (4) a `porcentajes`.
- C4 [ ] Cada R tiene test y pasan, pero **R22 no se cumple con los datos reales** (el fixture trae
  `nueva_can`, que sv5 no envía) y el modal de resultado con «Añadir» no tiene test (mutación Y). Sin
  red ni BBDD (SQLite, `SigridFake`). MANUAL: M1–M3 en `tasks.md` T12–T13 → `design.md` §7.
- C4 bis: RED [x] (salida real pegada; la de T1 la reproduje). Cobertura [x] según el informe
  (46/46, umbral 90 %; mi init.sh da lo mismo). Mutación, RM1–RM7, supervivientes: pendiente:
  pasada de evidencias. «Evidencias» [x] con los cuatro números y la fila de capa e2e (N/A: ningún
  servicio declara e2e).
- C3 bis / C3 ter: N/A, no entra documento externo ni se registra conversación. C4 ter: N/A, no
  existe `harness/rutas_sensibles.json`.
- C5 [x] `tasks.md`: T0–T10 y T14 `[x]` con sus commits `F-088 Tn`; T11–T13 abiertas a propósito
  (líder y humano). Árbol limpio; `features.json` en `in_review`.

## Cobertura requisito → test

| R | Test(s) | R | Test(s) |
|---|---|---|---|
| R1 | `pipeline_anadir` r1_inserta…, r1_todo_bajo_el_lock | R16 | `envio` r16 ×3 |
| R2 | r2_la_que_choca…, r2_anadir_no_relee | R17 | r17 ×3 |
| R3 | r3 ×6 (motivo, junto_a, plural, dos registros) | R18 | r18 |
| R4 | r4 ×2 | R19 | r19 ×2, r15_la_traza… |
| R5 | r5 ×2 | R20 | r20 ×2 (+ f022 r24, f002 r12) |
| R6 | r6 ×4 (cerrado, imputado, incidencia, enlazada) | R21 | `modal_js` r21 ×2 |
| R7 | r7 ×2 | R22 | r22 ×2 — **fixture irreal** (cambio 1) |
| R8 | r8 | R23 | r23 ×3 |
| R9 | r9 [pisar, no-registrar], r9_pisar_una_y_anadir_otra; f053 intacto | R24 | r24 |
| R10 | r10 | R25 | r25 ×3 — **falta «Añadir» en resultado** (cambio 2) |
| R11 | r11 | R26 | r26 |
| R12 | r12 | R27 | r27 ×2 |
| R13 | `contrato` r13 ×5 | R28 | r28 (+ f022 r28) |
| R14 | r14 | R29 | `envio` r29; `azure-apps` revisado a mano |
| R15 | `envio` r15 ×5 | | |

## Cambios requeridos

1. **R22: la suma «Si añades» omite las horas nuevas en producción.** `static/app.js:4280-4282` suma
   `c.nueva_can`, pero `nueva_can`/`nueva_tot` son `@property` de `Conflicto`
   (`registro_models.py:317-323`) y `asdict` no las serializa: ni el preflight
   (`api/app.py:372`) ni `resultado_json.py:31` las envían. Reproducido: con 6 h en Sigrid y 8 h
   nuevas el modal dice «quedarán 6 h». Es justo la mitigación de §10 («la suma resultante a la
   vista»). Arreglo propuesto (solo sv4, sin tocar el contrato): sumar `c.nuevas[].can` cuando
   `nueva_can` no venga. Test: un conflicto **con la forma de `asdict(Conflicto)`** (sin
   `nueva_can`), mejor generado desde el modelo de sv5 en un test raíz que fijado a mano. El mismo
   arreglo corrige el «nueva:  h ·  €» vacío de `app.js:4252` (previo, desde F-053; misma causa).
2. **R23/R25: el modal de resultado con «Añadir» no tiene test.** Cambiar `app.js:4548` a
   `var claves = dec2.pisar;` deja verde `test_f088_modal_js.py` y también f053, f022 vistas, f034 y
   f002 resultado (83 tests): elegir «Añadir» en el segundo modal cerraría y recargaría sin enviar
   nada. Añadir en `test_f088_modal_js.py` un caso con `ELEGIR` que marque `data-op='anadir'` y afirme
   que `confirmar` recibe `dec.anadir` con la clave y que la obra va en `plan.sincronos`.

## Observaciones (no bloquean)

1. Sin escapar, previo a F-088: `c.nombre`, `c.parte_cod` y `c.hora_codigo` de la cabecera del
   conflicto y `l.ide`/`l.hora_codigo` del contexto (`app.js:4292-4295`, `4274-4276`), y `e.parte_cod`/
   `e.hora_codigo` en `resultadoHtml`. F-088 reescribe ese bloque: es barato pasarlos por `esc` ahora.
2. `design.md` §5 dice que el motivo «anadida…» se ve en el `title` del badge `registrado`; los
   templates (`obra_detail.html:294`, `trabajador_detail.html`) no muestran `sigrid_motivo` en ese
   badge. R19 (guardarlo) se cumple; la visibilidad, no. O se corrige §5 o se añade al `title`.
3. `junto_a` de varios registros de la misma clave sale de `c.lineas`, que son los choques del
   primero (`_conflictos`, `registro_pipeline.py:851-858`). En obra agrupada con partidas distintas
   bajo la misma clave podría nombrar una línea de otra partida. Igual que «pisar» hoy (§10).
4. M1–M3 (`design.md` §7) son ejecutables salvo un punto: «Sincronizar con Sigrid de la 0404»; con
   `OBRA_PRUEBAS_FORZAR` la obra del portal no es la 0404. Precisar qué ámbito se sincroniza o quitar
   esa comprobación de M1.
5. R4 literal habla de «sus líneas»; una clave ambigua que no es conflicto se escribe como si no
   viniera (desviación 4). Aceptable, pero conviene enmendar R4 para que lo diga.

## Automejora (propuesta, no aplicada)

`CHECKPOINTS.md` C4: «un fixture que imita la respuesta de otro servicio se genera desde su modelo
(p. ej. `asdict` del dataclass de sv5) o se contrasta con él». Un `nueva_can` inventado tapó aquí que
el campo nunca viaja: el verde falso que C4 describe para los dobles.

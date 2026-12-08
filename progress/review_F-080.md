Revisión completa (pasada 1, única del carril `express`), sobre HEAD 5b660a8 (código hasta 799faa2), diff `dev...HEAD`.

# F-080 · Review

**Veredicto: CHANGES_REQUESTED**. El único motivo es una puerta del portero en rojo (C1). El código es correcto.

**Nivel de rigor:** `express`, declarado en `features.json`. No exige fase RED ni mutación. La cobertura es informativa. Exige el carril (3 ficheros y 150 líneas) y los topes de papeleo del nivel: impl 40 y review 60.

## C1 · Portero
`ARNES_SIN_CACHE=1 bash harness/init.sh` termina en **ROJO** con «1 comprobaciones fallidas».

- `[KO] PUERTA TAMAÑO: F-080 (nivel express) se pasa de los topes: progress/impl_F-080.md: 86 líneas > tope 40`.
- Todo lo demás sale en verde: 2555, 74, 579, 3008, 4462 (sv3) y 2024 passed, con sv5 en verde.
  - `PUERTA COBERTURA` 96,2 % (51/53).
  - `PUERTA CARRIL` 3/3 ficheros y 115/150 líneas.
  - `CAPA E2E` N/A.

El informe del implementer dice que `init.sh` acabó en `ENTORNO LISTO`. Con su tamaño actual de 86 líneas no puede haber sido así: o lo midió antes de escribirlo, o no lo volvió a medir.

## Checkpoints (express)
- [ ] C1 · init.sh en verde: no. Falla la PUERTA TAMAÑO (ver arriba).
- [x] C2 · Trazabilidad. Cada `acceptance` tiene tests y la suite pasa (tabla abajo).
- [x] C3 · Diseño y capas:
  - `juntar` es una función pura en `application/services`;
  - el pipeline orquesta;
  - no se toca dominio, infraestructura ni esquema;
  - no se toca `obras_agrupadas.py` (gemelo F-072) ni ningún otro gemelo.
- [x] C3 bis · Límite de servicio: solo sv3 y no se copia lógica. Se reutiliza `casar` del conciliador en lugar de duplicarlo.
- N/A C3 ter: no hay UI ni e2e (ninguna línea `e2e` declarada).
- N/A C3 quater: no cambia lo que sv3 expone ni consume (ni cola, ni API, ni columnas), así que `azure-apps` no cambia.
- N/A C4 bis: el nivel `express` no la exige.
- [x] C5 · Convenciones:
  - primera línea con la ruta;
  - todo en español;
  - sin secretos ni prints;
  - commits `F-080: ...`.

## Cobertura acceptance → tests (`tests/test_f080_juntar_lineas.py`, 19 tests en verde)
| Acceptance | Tests |
|---|---|
| A1 · se juntan sin partida o con la misma partida | `a1_misma_partida_leida_equivalente`, `a1_sin_partida_leida_en_ninguna`, `a1_misma_leida_no_encontrada`, `a1_casadas_a_la_misma_partida_por_prefijo`, `a1_suma_horas_extra_leidas_y_extras_negativas`, `a1_entrada_f072`, `conserva_la_primera_y_el_orden` |
| A2 · partidas distintas o una sin: no se juntan (Porsan) | `a2_porsan_sin_presupuesto_dos_partidas_dos_lineas`, `a2_partidas_casadas_distintas_no`, `a2_una_con_partida_otra_sin_no`, `a2_distinto_tipo_hora_no`, más recurso, incidencias, sin obra, presupuesto ilegible, sin conciliador, suma 0 y horas None |
| A3 · init.sh verde + APPROVED | **No se cumple**: C1 en rojo |

## Puntos que pidió el líder
1. **El refactor de `casar` no cambia la conciliación.** El cuerpo se movió tal cual.
   - El conteo `casados` antes sumaba uno en cada rama que añadía un `partida_ide` de nodo o de match. Ahora cuenta `partida_ide is not None`. Es equivalente, porque `_sin` y R20 ponen None y las ramas casadas llevan el `ide` del nodo.
   - Lo vigila `test_f080_casar_igual_que_conciliar_todos`, que cubre auto, leída, manual, R20 VAR, sin obra y no encontrada.
   - `test_f072_conciliacion` sigue en verde.
2. **Conciliador y extras.** El paso corre en memoria, antes de `save_parte`. No existe todavía ninguna `extra_auto` ni ninguna `clave_pareja`, y la línea que queda conserva su `line_index` y su `empleado_line_no`, que son únicos.
   - `repartir_dia` pesa por obra la suma de horas, así que el peso no cambia.
   - Dentro de la obra, la cuota va a una línea en vez de a dos. El total del día es el mismo.
   - Las extras explícitas se juntan en otra clave (−1 −1 ⇒ −2) y no son miembros de la pareja.
   - `_compute_review_required` corre después del paso, pero las líneas que se juntan ya tienen recurso y código de hora casados, así que no se pierde ningún motivo de revisión.
3. **F-072.** Con entrada, todas las líneas llevan la partida de la entrada, la misma que escribe `save_parte`. En una obra agrupada sin entrada, `casar` da `_sin` (R20) y la clave queda en la leída. Hay test.
4. **Ante un fallo, las líneas se quedan como venían.**
   - Una excepción en `casar` o al construir `partida_de` ocurre antes de mutar nada: correcto.
   - Si Sigrid cae, `casar` omite la obra y no se junta nada (`presupuesto_ilegible_no`).
   - Ver la observación O1.

## Cambios requeridos
1. `progress/impl_F-080.md` tiene 86 líneas y el tope de `express` es 40. Hay que resumirlo: el detalle ya vive en `progress/explore_F-080.md` y en los tests. Después, volver a ejecutar `bash harness/init.sh` hasta `ENTORNO LISTO` y anotar el resultado real.
   - No hace falta tocar código.
   - Para no repetir la discrepancia de C1, el informe debe dar la salida de `init.sh` medida con el informe ya escrito.

## Observaciones (no bloquean)
- **O1.** En `juntar_lineas.py:41-44` la mutación de `regs[0]` es incremental. Si fallara un grupo posterior al primero, el primero quedaría con la suma y sin quitar las absorbidas, y la promesa «se quedan como venían» no se cumpliría del todo. Con tipos `float` no es alcanzable en la práctica. Se arreglaría calculando todos los totales antes de mutar.
- **O2.** Caso raro de partida automática. Si la primera línea casa X por categoría, sin leída, y la segunda casa X por leída, se juntan y queda la automática. Cuando `recurso_conciliador` pise la categoría, el siguiente `conciliar_todos` podría llevar las horas de las dos a otra partida Y, y la leída se perdería. Se mitiga conservando, a igualdad de clave, la línea con partida leída. Lo decide el humano.
- **O3.** `persist_parte_pipeline.py` importa `_norm_cod`, que es privado del conciliador. Funciona, pero lo mejor sería hacerlo público si se toca.
- **O4.** El `casar` anticipado repite en el log los WARNING de «partida leída NO encontrada» de la conciliación posterior. Es cosmético.
- **O5.** Avisos para el humano, ya dichos por el implementer:
  - el portal enseñará una sola línea;
  - de las absorbidas se pierden `line_index`, la partida leída y la categoría;
  - el original sigue en `raw_extraction_json`.

## Automejora (propuesta, no aplicada)
`implementer.md` debería exigir que `bash harness/init.sh` se ejecute **después** de escribir `progress/impl_F-XXX.md`, porque la PUERTA TAMAÑO mide ese informe. Si se ejecuta antes, el informe declara un verde que ya no es cierto, como pasó en F-080.

Revisión completa (pasada 1, única del carril `express`), sobre HEAD 5b660a8 (código hasta 799faa2), diff `dev...HEAD`.

# F-080 · Review

**Veredicto: CHANGES_REQUESTED**. El único motivo es una puerta del portero en rojo (C1). El código es correcto.

**Rigor:** `express`, declarado. No exige RED ni mutación; la cobertura es informativa. Topes: carril de 3 ficheros y 150 líneas; papeleo de 40 (impl) y 60 (review).

## C1 · Portero
`ARNES_SIN_CACHE=1 bash harness/init.sh` termina en **ROJO** con «1 comprobaciones fallidas»:
`[KO] PUERTA TAMAÑO: progress/impl_F-080.md: 86 líneas > tope 40`.

Todo lo demás sale en verde:
- suites: 2555, 74, 579, 3008, 4462 (sv3) y 2024 passed, con sv5 en verde;
- PUERTA COBERTURA 96,2 % (51/53);
- CARRIL 3/3 ficheros y 115/150 líneas;
- CAPA E2E N/A.

El informe del implementer dice que acabó en `ENTORNO LISTO`. Con sus 86 líneas actuales no puede ser.

## Checkpoints (express)
- [ ] C1 init.sh en verde: no, falla la PUERTA TAMAÑO.
- [x] C2 trazabilidad: cada `acceptance` tiene tests y pasan (tabla abajo).
- [x] C3 capas:
  - `juntar` es una función pura en `application/services` y el pipeline orquesta;
  - no se toca dominio, infraestructura ni esquema;
  - no se toca ningún gemelo, `obras_agrupadas.py` incluido.
- [x] C3 bis límite de servicio: solo sv3. Reutiliza `casar` en lugar de duplicarlo.
- N/A C3 ter: no hay UI ni capa e2e declarada.
- N/A C3 quater: no cambian cola, API ni columnas, así que `azure-apps` no cambia.
- N/A C4 bis: el nivel `express` no la exige.
- [x] C5 convenciones:
  - primera línea con la ruta;
  - en español;
  - sin secretos ni prints;
  - commits `F-080: ...`.

## Acceptance → tests (`tests/test_f080_juntar_lineas.py`, 19 en verde)
| Acceptance | Tests |
|---|---|
| A1 · se juntan (misma partida o sin) | `a1_misma_partida_leida_equivalente`, `a1_sin_partida_leida_en_ninguna`, `a1_misma_leida_no_encontrada`, `a1_casadas_..._por_prefijo`, `a1_suma_horas_extra_leidas...`, `a1_entrada_f072`, `conserva_la_primera_y_el_orden` |
| A2 · no se juntan (Porsan) | `a2_porsan_...dos_lineas`, `a2_partidas_casadas_distintas_no`, `a2_una_con_partida_otra_sin_no`, `a2_distinto_tipo_hora_no`; además recurso, incidencias, sin obra, presupuesto ilegible, sin conciliador, suma 0 y horas None |
| A3 · init verde + APPROVED | **No se cumple** (C1) |

## Puntos pedidos
1. **Refactor de `casar`.** El cuerpo se movió tal cual.
   - `casados` pasa a contarse como `partida_ide is not None`. Es equivalente: `_sin` y R20 ponen None, y las ramas casadas llevan el `ide` del nodo.
   - Lo vigilan `test_f080_casar_igual_que_conciliar_todos` (auto, leída, manual, VAR R20, sin obra y no encontrada) y `test_f072_conciliacion`, en verde.
2. **Extras y conciliador.** Se junta en memoria, antes de `save_parte`: todavía no existe ninguna `extra_auto` ni ninguna `clave_pareja`, y la línea que queda conserva su `line_index` y su `empleado_line_no`, que son únicos.
   - `repartir_dia` pesa por obra, así que el total y el peso no cambian.
   - Las extras explícitas, −1 y −1, se juntan en −2 y no son de la pareja.
   - `_compute_review_required` no pierde motivos: las líneas que se juntan ya tienen recurso y código de hora casados.
3. **F-072.**
   - Con entrada, todas las líneas llevan la partida de la entrada, igual que en `save_parte`.
   - En una obra agrupada sin entrada, `casar` da `_sin` (R20).
   - Hay test.
4. **Ante un fallo.**
   - Una excepción en `casar` o en `partida_de` salta antes de mutar nada.
   - Si Sigrid cae, la obra se omite y no se junta nada.
   - Ver O1.

## Cambios requeridos
1. Resumir `progress/impl_F-080.md` a 40 líneas como máximo. Lo que no quepa se enlaza a `progress/explore_F-080.md` y a los tests.
2. Después, ejecutar `bash harness/init.sh` hasta `ENTORNO LISTO` y anotar en el informe la salida real.

No hace falta tocar código.

## Observaciones (no bloquean)
- **O1** (`juntar_lineas.py:41-44`): `regs[0]` se muta grupo a grupo. Si fallara un grupo posterior, el anterior ya quedaría sumado sin quitar sus absorbidas. Con `float` no es alcanzable; se evita calculando todos los grupos antes de mutar.
- **O2**: si la primera línea casa X por categoría y la segunda casa X por leída, queda la automática. Cuando `recurso_conciliador` pise la categoría, la siguiente conciliación podría mover las horas de las dos a otra partida Y. Se mitiga conservando la que tiene leída. Lo decide el humano.
- **O3**: el pipeline importa `_norm_cod`, privado del conciliador. **O4**: el `casar` anticipado duplica en el log los WARNING de «NO encontrada».
- **O5**: el portal verá una sola línea. Las absorbidas pierden `line_index`, la partida leída y la categoría; el original sigue en `raw_extraction_json`.

## Automejora (propuesta)
`implementer.md`: ejecutar `init.sh` **después** de escribir `impl_F-XXX.md`, porque la PUERTA TAMAÑO lo mide.

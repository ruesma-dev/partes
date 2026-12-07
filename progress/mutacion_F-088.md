<!-- progress/mutacion_F-088.md -->
# F-088 · Campaña de mutación

Generado por `python -m harness.mutacion --feature F-088 --workers 3` el 2026-12-03 01:21.

## Alcance

Origen del diff: **rama** (`9467c81bb84f191dfe7fd0f50481275880cd75f2` .. `feature/F-088-anadir-linea-en-conflicto`).

| Fichero | Líneas en alcance | Mutantes generados |
|---|---|---|
| `services/partes-front/application/services/reparto_obras.py` | 4 | 1 |
| `services/partes-front/infrastructure/database/parte_repository.py` | 6 | 5 |
| `services/partes-front/infrastructure/transfer/transfer_queue_publisher.py` | 3 | 0 — sin mutantes |
| `services/partes-front/interface_adapters/web/app.py` | 42 | 12 |
| `services/partes-transfer/application/pipelines/registro_pipeline.py` | 62 | 7 |
| `services/partes-transfer/application/services/pisado.py` | 15 | 2 |
| `services/partes-transfer/domain/models/registro_models.py` | 3 | 0 — sin mutantes |
| `services/partes-transfer/interface_adapters/api/app.py` | 7 | 0 — sin mutantes |
| `services/partes-transfer/interface_adapters/queue/transfer_consumer.py` | 4 | 0 — sin mutantes |
| `services/partes-transfer/interface_adapters/resultado_json.py` | 3 | 0 — sin mutantes |
| **Total** | **149** | **27** |

## Totales

| Métrica | Valor |
|---|---|
| Mutantes generados | 27 |
| Mutantes evaluados | 23 |
| Muertos | 22 |
| Supervivientes | 1 (todos medidos: sin mapa no se poda) |
| Timeouts | 0 |
| Indeterminados | 0 |
| Timeouts repasados en serie | 0: ningún mutante agotó el reloj |
| Sin veredicto (base rota) | 0 |
| Tiempo total | 4345.8 s |
| SHA de HEAD medido | `f6a92ca24e1c52dc48f0bfeb5575feaf53fce818` |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-088_dtvx7tec/wk_0/services/partes-front` | 836.3 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-088_dtvx7tec/wk_0/services/partes-transfer` | 41.1 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-088_dtvx7tec/wk_1/services/partes-front` | 852.3 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-088_dtvx7tec/wk_1/services/partes-transfer` | 38.3 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-088_dtvx7tec/wk_2/services/partes-front` | 860.3 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-088_dtvx7tec/wk_2/services/partes-transfer` | 37.0 |
| Media por mutante evaluado (s) | 188.9 |
| Timeout efectivo por mutante (s) | 1721 — derivado de la línea base × 2.0 |
| Suelo configurado (s) | 600 |
| Workers | 3 |
| Un mutante por línea | sí — 27 generados → 23 candidatos, uno por línea |
| Muestreo | no: campaña completa (23 candidatos ≤ tope 100 del nivel `critico`) |
| Selección de tests | desactivada (por defecto): todo con la suite entera, como la 1.9.0 |
| SHA del mapa | n/d |
| Medición del mapa (s) | n/d |
| Tests en la suite | n/d |
| Tamaño medio del subconjunto | n/d |
| Revalidados con la suite entera | n/d |
| Subconjuntos descartados | n/d |
| Podados (sin ejecutar) | n/d |
| Tiempo ahorrado por la poda (s) — derivado: podados × línea base | n/d |
| Media por mutante juzgado con la suite entera (s) | 287.8 (23 mutantes) |

## Cómo se juzgó

- Cada mutante con la **suite entera**, como en la 1.9.0: la selección de tests está apagada por defecto (en la suite del propio arnés costó más de lo que ahorró). Se enciende con `--con-seleccion` en la orden o con `mutacion.seleccion_de_tests: true` en `harness/rigor.local.json`; la orden manda sobre la clave.


## Supervivientes

Cada superviviente es una línea que ningún test comprueba de verdad, o una mutación equivalente. Distinguirlo es trabajo del implementer: ningún análisis puede quedarse sin completar al cerrar la feature.

### 1. `services/partes-front/interface_adapters/web/app.py:2701` [negacion]

- Original: `if anadir:`
- Mutado:   `if not anadir:`
- Juicio: MEDIDO

#### Análisis (implementer, 2026-12-03)

> **No es un hueco de tests.** `_payload_grupo` mete `anadir_claves` en el payload a sv5 solo si hay
> alguna (R15, F-022 R33). Con `if not anadir:` las peticiones con «añadir» llegan a sv5 sin la lista
> y las que no lo llevan cambian de forma; varios tests lo comprueban.
> Reproducción a mano, en una copia aislada de HEAD f01b103 (`git archive HEAD` completo a una carpeta
> del scratchpad; `sed -i '2701s/if anadir:/if not anadir:/'` en
> `services/partes-front/interface_adapters/web/app.py`; desde `services/partes-front`,
> `python -m pytest tests/test_f088_envio.py -q -p no:cacheprovider`): **5 failed, 12 passed**:
> `test_f088_r15_una_obra_sin_prefijo_va_a_ella`, `test_f088_r15_varias_obras_cada_una_las_suyas`,
> `test_f088_r15_sin_anadir_el_payload_es_el_de_siempre` (`{'anadir_clav…'} == {'lineas', …}`),
> `test_f088_r15_la_traza_guarda_el_motivo_de_sv5` y `test_f088_r16_claves_distintas_si_viajan`
> (`[] == ['501|20260302|1']`). Sin el mutante, el fichero da 17 passed en la copia de trabajo. La
> campaña 1 (sobre c839564, f6a92ca) lo dio por **muerto**, y esa línea no ha cambiado desde entonces.
> Caso espejo: el 2682 (`if any(` → `if not any(`) sobrevivió en la campaña 1 y murió en esta; a mano,
> en la misma copia, tumba 7 tests de `test_f088_envio.py` (7 failed, 10 passed).
> **Decisión: ni test nuevo ni mutante equivalente.** Es un falso superviviente de la herramienta
> (cada campaña paralela dio por vivo un mutante distinto que la otra mató; el código de salida 0 no
> lo explica el informe, que no guarda la salida de pytest). Aceptado por el humano en la PARADA 2 (2026-12-03: «ok a la feature»).

## No muertos: código de salida

| Fichero:línea | Operador | Veredicto | Código |
|---|---|---|---|
| `services/partes-front/interface_adapters/web/app.py:2701` | negacion | superviviente | 0 |

## Ficheros sin mutantes

Cada uno tiene líneas en alcance y el generador no ha sacado de ellas ni un mutante: la campaña no las ha juzgado. Declara por qué no hay nada que mutar (solo declaraciones, cadenas, imports) o qué test de la fase RED cubre el cambio. El reviewer hace la prueba de control (`generar_mutantes` sin exclusión de alcance) y ninguna declaración puede quedarse en `PENDIENTE` al cerrar la feature.

### `services/partes-front/infrastructure/transfer/transfer_queue_publisher.py` — 3 líneas en alcance, 0 mutantes

#### Declaración (implementer, 2026-12-03)

> Las 3 líneas: una del docstring del módulo (línea 16), un comentario y la entrada
> `"anadir_claves": [],` del sobre. Docstring y comentario no se mutan; la entrada es una lista vacía
> literal sin operador que el generador sepa cambiar. El cambio lo cubre
> `test_f088_r17_el_sobre_lleva_siempre_anadir_vacia` (`test_f088_envio.py`): el sobre lleva `[]`
> aunque el payload traiga claves.

### `services/partes-transfer/domain/models/registro_models.py` — 3 líneas en alcance, 0 mutantes

#### Declaración (implementer, 2026-12-03)

> Las 3 líneas: dos de comentario y la declaración
> `anadidas: list[str] = field(default_factory=list)` de `ResultadoRegistro`. Es una declaración de
> campo, sin operador ni condición. La cubren `test_f088_r3_escrita_con_junto_a_y_clave_en_anadidas`
> (`r.anadidas == [CLAVE]`) y `test_f088_r13_resultado_a_dict_lleva_anadidas` (vacía por defecto).

### `services/partes-transfer/interface_adapters/api/app.py` — 7 líneas en alcance, 0 mutantes

#### Declaración (implementer, 2026-12-03)

> Las 7 líneas: dos del docstring del módulo, dos de comentario, la declaración
> `anadir_claves: list[str] = Field(default_factory=list)` de `PeticionIn` y el argumento
> `anadir_claves=set(p.anadir_claves)` de la llamada a `pipeline.ejecutar` (más la línea `usuario=`,
> que solo gana la coma). No hay operador ni condición que mutar. Las cubren
> `test_f088_r13_peticion_sin_el_campo_lo_deja_vacio` (el defecto `[]`),
> `test_f088_r13_ejecutar_con_anadir_claves_por_http` (llega al pipeline: `anadidas`, `junto_a` y la
> línea de 5 h intacta) y `test_f088_r13_ejecutar_sin_el_campo_como_hoy` (`test_f088_contrato.py`).

### `services/partes-transfer/interface_adapters/queue/transfer_consumer.py` — 4 líneas en alcance, 0 mutantes

#### Declaración (implementer, 2026-12-03)

> Las 4 líneas son del docstring del módulo: F-088 no cambia código del consumidor, que ya ignoraba
> todo lo que no lee del sobre. Nada que mutar. Aun así, el comportamiento que describe lo comprueba
> `test_f088_r14_la_cola_no_anade` (`test_f088_contrato.py`): un sobre con `anadir_claves` no añade
> ni escribe, y el conflicto queda en `pendientes_confirmacion`.

### `services/partes-transfer/interface_adapters/resultado_json.py` — 3 líneas en alcance, 0 mutantes

#### Declaración (implementer, 2026-12-03)

> Las 3 líneas: dos de comentario y la entrada `"anadidas": r.anadidas,` del diccionario. Es una
> clave con su valor, sin operador que mutar. La cubren `test_f088_r13_resultado_a_dict_lleva_anadidas`,
> `test_f088_r3_escrita_con_junto_a_y_clave_en_anadidas` (`d["anadidas"] == [CLAVE]`) y
> `test_f088_r13_ejecutar_con_anadir_claves_por_http` (la respuesta HTTP la lleva).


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

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

## No muertos: código de salida

| Fichero:línea | Operador | Veredicto | Código |
|---|---|---|---|
| `services/partes-front/interface_adapters/web/app.py:2701` | negacion | superviviente | 0 |

## Ficheros sin mutantes

Cada uno tiene líneas en alcance y el generador no ha sacado de ellas ni un mutante: la campaña no las ha juzgado. Declara por qué no hay nada que mutar (solo declaraciones, cadenas, imports) o qué test de la fase RED cubre el cambio. El reviewer hace la prueba de control (`generar_mutantes` sin exclusión de alcance) y ninguna declaración puede quedarse en `PENDIENTE` al cerrar la feature.

### `services/partes-front/infrastructure/transfer/transfer_queue_publisher.py` — 3 líneas en alcance, 0 mutantes

#### Declaración (PENDIENTE del implementer)

> Por qué no hay nada que mutar, o qué test lo cubre: PENDIENTE.

### `services/partes-transfer/domain/models/registro_models.py` — 3 líneas en alcance, 0 mutantes

#### Declaración (PENDIENTE del implementer)

> Por qué no hay nada que mutar, o qué test lo cubre: PENDIENTE.

### `services/partes-transfer/interface_adapters/api/app.py` — 7 líneas en alcance, 0 mutantes

#### Declaración (PENDIENTE del implementer)

> Por qué no hay nada que mutar, o qué test lo cubre: PENDIENTE.

### `services/partes-transfer/interface_adapters/queue/transfer_consumer.py` — 4 líneas en alcance, 0 mutantes

#### Declaración (PENDIENTE del implementer)

> Por qué no hay nada que mutar, o qué test lo cubre: PENDIENTE.

### `services/partes-transfer/interface_adapters/resultado_json.py` — 3 líneas en alcance, 0 mutantes

#### Declaración (PENDIENTE del implementer)

> Por qué no hay nada que mutar, o qué test lo cubre: PENDIENTE.


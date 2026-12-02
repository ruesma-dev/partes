<!-- progress/mutacion_F-057.md -->
# F-057 · Campaña de mutación

Generado por `python -m harness.mutacion --feature F-057 --workers 3` el 2026-11-30 15:51.

## Alcance

Origen del diff: **rama** (`29e8a3faf89a9c15dfee79492fab7ed6cb173235` .. `feature/F-057-pedido-celda-todos-los-partes`).

| Fichero | Líneas en alcance | Mutantes generados |
|---|---|---|
| `services/partes-front/application/services/edicion_celda.py` | 12 | 2 |
| `services/partes-front/infrastructure/database/parte_repository.py` | 17 | 0 — sin mutantes |
| `services/partes-front/interface_adapters/web/app.py` | 12 | 4 |
| **Total** | **41** | **6** |

## Totales

| Métrica | Valor |
|---|---|
| Mutantes generados | 6 |
| Mutantes evaluados | 3 |
| Muertos | 3 |
| Supervivientes | 0 (todos medidos: sin mapa no se poda) |
| Timeouts | 0 |
| Indeterminados | 0 |
| Timeouts repasados en serie | 0: ningún mutante agotó el reloj |
| Sin veredicto (base rota) | 0 |
| Tiempo total | 3943.0 s |
| SHA de HEAD medido | `8f16f42f522d3ccdb55f51738e6da5aa319b1570` |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-057_xmwlyyr_/wk_0/services/partes-front` | 1271.5 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-057_xmwlyyr_/wk_1/services/partes-front` | 1272.5 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-057_xmwlyyr_/wk_2/services/partes-front` | 1274.1 |
| Media por mutante evaluado (s) | 1314.3 |
| Timeout efectivo por mutante (s) | 2549 — derivado de la línea base × 2.0 |
| Suelo configurado (s) | 600 |
| Workers | 3 |
| Un mutante por línea | sí — 6 generados → 3 candidatos, uno por línea |
| Muestreo | no: campaña completa (3 candidatos ≤ tope 20 del nivel `estandar`) |
| Selección de tests | desactivada (por defecto): todo con la suite entera, como la 1.9.0 |
| SHA del mapa | n/d |
| Medición del mapa (s) | n/d |
| Tests en la suite | n/d |
| Tamaño medio del subconjunto | n/d |
| Revalidados con la suite entera | n/d |
| Subconjuntos descartados | n/d |
| Podados (sin ejecutar) | n/d |
| Tiempo ahorrado por la poda (s) — derivado: podados × línea base | n/d |
| Media por mutante juzgado con la suite entera (s) | 1013.9 (3 mutantes) |

## Cómo se juzgó

- Cada mutante con la **suite entera**, como en la 1.9.0: la selección de tests está apagada por defecto (en la suite del propio arnés costó más de lo que ahorró). Se enciende con `--con-seleccion` en la orden o con `mutacion.seleccion_de_tests: true` en `harness/rigor.local.json`; la orden manda sobre la clave.


## Supervivientes

Ninguno: cada mutación aplicada la cazó al menos un test.

## Ficheros sin mutantes

Cada uno tiene líneas en alcance y el generador no ha sacado de ellas ni un mutante: la campaña no las ha juzgado. Declara por qué no hay nada que mutar (solo declaraciones, cadenas, imports) o qué test de la fase RED cubre el cambio. El reviewer hace la prueba de control (`generar_mutantes` sin exclusión de alcance) y ninguna declaración puede quedarse en `PENDIENTE` al cerrar la feature.

### `services/partes-front/infrastructure/database/parte_repository.py` — 17 líneas en alcance, 0 mutantes

#### Declaración (PENDIENTE del implementer)

> Por qué no hay nada que mutar, o qué test lo cubre: PENDIENTE.


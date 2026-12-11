<!-- progress/mutacion_F-090.md -->
# F-090 · Campaña de mutación

Generado por `python -m harness.mutacion --feature F-090 --workers 2` el 2026-12-11 12:28.

## Alcance

Origen del diff: **rama** (`740f2ef9d661844786245c7fa5d25b4fa3e68f0c` .. `feature/F-090-respaldo-festivos-comunes`).

| Fichero | Líneas en alcance | Mutantes generados |
|---|---|---|
| `services/partes-persistencia/contrastar_festivos_sesame.py` | 15 | 1 |
| `services/partes-persistencia/infrastructure/calendario/json_calendario_laboral.py` | 5 | 2 |
| **Total** | **20** | **3** |

## Totales

| Métrica | Valor |
|---|---|
| Mutantes generados | 3 |
| Mutantes evaluados | 2 |
| Muertos | 2 |
| Supervivientes | 0 (todos medidos: sin mapa no se poda) |
| Timeouts | 0 |
| Indeterminados | 0 |
| Timeouts repasados en serie | 0: ningún mutante agotó el reloj |
| Sin veredicto (base rota) | 0 |
| Tiempo total | 189.9 s |
| SHA de HEAD medido | `cc63b4284bf7628f7bd6826ccfca96f865414be2` |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-090_rdyz7zsz/wk_0/services/partes-persistencia` | 72.5 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-090_rdyz7zsz/wk_1/services/partes-persistencia` | 72.7 |
| Media por mutante evaluado (s) | 94.9 |
| Timeout efectivo por mutante (s) | 600 — derivado de la línea base × 2.0 |
| Suelo configurado (s) | 600 |
| Workers | 2 |
| Un mutante por línea | sí — 3 generados → 2 candidatos, uno por línea |
| Muestreo | no: campaña completa (2 candidatos ≤ tope 100 del nivel `critico`) |
| Selección de tests | desactivada (por defecto): todo con la suite entera, como la 1.9.0 |
| SHA del mapa | n/d |
| Medición del mapa (s) | n/d |
| Tests en la suite | n/d |
| Tamaño medio del subconjunto | n/d |
| Revalidados con la suite entera | n/d |
| Subconjuntos descartados | n/d |
| Podados (sin ejecutar) | n/d |
| Tiempo ahorrado por la poda (s) — derivado: podados × línea base | n/d |
| Media por mutante juzgado con la suite entera (s) | 32.2 (2 mutantes) |

## Cómo se juzgó

- Cada mutante con la **suite entera**, como en la 1.9.0: la selección de tests está apagada por defecto (en la suite del propio arnés costó más de lo que ahorró). Se enciende con `--con-seleccion` en la orden o con `mutacion.seleccion_de_tests: true` en `harness/rigor.local.json`; la orden manda sobre la clave.


## Supervivientes

Ninguno: cada mutación aplicada la cazó al menos un test.


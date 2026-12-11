<!-- progress/mutacion_F-092.md -->
# F-092 · Campaña de mutación

Generado por `python -m harness.mutacion --feature F-092 --workers 3` el 2026-12-11 23:09.

## Alcance

Origen del diff: **rama** (`28d8d13a6dd6871db92d0ba462af1f3f9fca23a2` .. `feature/F-092-entrada-de-partes-robusta`).

| Fichero | Líneas en alcance | Mutantes generados |
|---|---|---|
| `services/partes-api/application/pipelines/extract_parte_pipeline.py` | 28 | 3 |
| `services/partes-persistencia/application/services/partida_conciliador.py` | 90 | 46 |
| `services/partes-persistencia/infrastructure/database/sqlalchemy_parte_repository.py` | 13 | 0 — sin mutantes |
| `services/partes-persistencia/infrastructure/storage/sharepoint_parte_storage.py` | 30 | 3 |
| **Total** | **161** | **52** |

## Totales

| Métrica | Valor |
|---|---|
| Mutantes generados | 52 |
| Mutantes evaluados | 28 |
| Muertos | 27 |
| Supervivientes | 1 (todos medidos: sin mapa no se poda) |
| Timeouts | 0 |
| Indeterminados | 0 |
| Timeouts repasados en serie | 0: ningún mutante agotó el reloj |
| Sin veredicto (base rota) | 0 |
| Tiempo total | 792.5 s |
| SHA de HEAD medido | `fab5e0cd3a3fa3c523340b41511ad6f4580e3069` |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-092_ocl9jk88/wk_0/services/partes-api` | 34.0 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-092_ocl9jk88/wk_0/services/partes-persistencia` | 61.2 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-092_ocl9jk88/wk_1/services/partes-api` | 34.0 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-092_ocl9jk88/wk_1/services/partes-persistencia` | 61.1 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-092_ocl9jk88/wk_2/services/partes-api` | 33.8 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-092_ocl9jk88/wk_2/services/partes-persistencia` | 61.5 |
| Media por mutante evaluado (s) | 28.3 |
| Timeout efectivo por mutante (s) | 600 — derivado de la línea base × 2.0 |
| Suelo configurado (s) | 600 |
| Workers | 3 |
| Un mutante por línea | sí — 52 generados → 28 candidatos, uno por línea |
| Muestreo | no: campaña completa (28 candidatos ≤ tope 100 del nivel `critico`) |
| Selección de tests | desactivada (por defecto): todo con la suite entera, como la 1.9.0 |
| SHA del mapa | n/d |
| Medición del mapa (s) | n/d |
| Tests en la suite | n/d |
| Tamaño medio del subconjunto | n/d |
| Revalidados con la suite entera | n/d |
| Subconjuntos descartados | n/d |
| Podados (sin ejecutar) | n/d |
| Tiempo ahorrado por la poda (s) — derivado: podados × línea base | n/d |
| Media por mutante juzgado con la suite entera (s) | 58.7 (28 mutantes) |

## Cómo se juzgó

- Cada mutante con la **suite entera**, como en la 1.9.0: la selección de tests está apagada por defecto (en la suite del propio arnés costó más de lo que ahorró). Se enciende con `--con-seleccion` en la orden o con `mutacion.seleccion_de_tests: true` en `harness/rigor.local.json`; la orden manda sobre la clave.


## Supervivientes

Cada superviviente es una línea que ningún test comprueba de verdad, o una mutación equivalente. Distinguirlo es trabajo del implementer: ningún análisis puede quedarse sin completar al cerrar la feature.

### 1. `services/partes-persistencia/application/services/partida_conciliador.py:99` [entero]

- Original: `return None, 0`
- Mutado:   `return None, 1`
- Juicio: MEDIDO

#### Análisis del implementer (corregido por el líder tras la pasada de evidencias)

> **No es equivalente: superviviente aceptado por riesgo, pendiente de que lo acepte el humano en
> la PARADA 2.** La primera versión de este análisis lo declaraba equivalente; el reviewer de
> evidencias encontró un contraejemplo.
>
> Contraejemplo: un código leído sin ningún carácter alfanumérico ASCII pero con uno no ASCII cuya
> mayúscula sí es ASCII (`ß`, `ı`, `ﬁ`, `ſ`). `norm_cod` parte en grupos antes de pasar a
> mayúsculas y da vacío; `forma_partida` pasa a mayúsculas antes de partir (`ß` → `SS`) y no.
> Con objetivo vacío, el original (`vistos` 0) sigue al paso `forma`; el mutante (`vistos` 1) se
> para. `_match_codigo_leido('ß', [hoja 'SS'])` da `(hoja, 'forma')` en el original y
> `(None, None)` en el mutante. Comprobado por el líder: `forma_partida` de `ß`, `ı`, `ﬁ` y `ſ`
> no es vacía y su `norm_cod` sí.
>
> Por qué el riesgo es nulo en la práctica: haría falta que la IA leyera como partida un texto
> hecho solo de esos caracteres y que la obra tuviera una hoja con ese código (`SS`, `I`, `FI`,
> `S`). Ninguna hoja de las obras desde la 0672 tiene esa forma (M0: empiezan por `CI`, `CP`,
> `CD`, `CI0`, `C0` o `CO`). Y el mutante deja la línea en blanco, lo prudente.
>
> El script de comparación (`equiv_f092.py`) no incluía esos caracteres en su alfabeto, así que
> sus 0 diferencias no prueban la equivalencia; deja de ser evidencia.
>
> Opciones descartadas: (b) un test que fije que `ß` case con `SS`, que convertiría en requisito
> un efecto que nadie ha pedido; y cambiar `forma_partida`, que es un cambio de producción y de
> diseño. Si el humano no acepta el riesgo, la salida es esa última, propuesta aparte.

## No muertos: código de salida

| Fichero:línea | Operador | Veredicto | Código |
|---|---|---|---|
| `services/partes-persistencia/application/services/partida_conciliador.py:99` | entero | superviviente | 0 |

## Ficheros sin mutantes

Cada uno tiene líneas en alcance y el generador no ha sacado de ellas ni un mutante: la campaña no las ha juzgado. Declara por qué no hay nada que mutar (solo declaraciones, cadenas, imports) o qué test de la fase RED cubre el cambio. El reviewer hace la prueba de control (`generar_mutantes` sin exclusión de alcance) y ninguna declaración puede quedarse en `PENDIENTE` al cerrar la feature.

### `services/partes-persistencia/infrastructure/database/sqlalchemy_parte_repository.py` — 13 líneas en alcance, 0 mutantes

#### Declaración del implementer

> Por qué no hay nada que mutar: las 13 líneas son docstring, tres columnas
> más en el `select`, el desempaquetado de la fila y dos claves del dict; no
> hay operador, comparación ni literal mutable (la llamada a `esta_congelado`
> no la muta el generador). Qué test lo cubre:
> `test_f092_r9_repositorio_devuelve_congelada_y_partida` (sobre SQLite:
> `congelada` por cada `sigrid_estado` y por parte aprobado, y `partida_ide`)
> y `test_f092_r9_r10_repositorio_y_conciliador_de_punta_a_punta`, en
> `services/partes-persistencia/tests/test_f092_partida_normalizada.py`.


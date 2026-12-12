<!-- progress/mutacion_F-092.md -->
# F-092 · Campaña de mutación

Generado por `python -m harness.mutacion --feature F-092 --workers 3` el 2026-12-12 10:29.

## Alcance

Origen del diff: **rama** (`28d8d13a6dd6871db92d0ba462af1f3f9fca23a2` .. `feature/F-092-entrada-de-partes-robusta`).

| Fichero | Líneas en alcance | Mutantes generados |
|---|---|---|
| `services/partes-api/application/pipelines/extract_parte_pipeline.py` | 28 | 3 |
| `services/partes-persistencia/application/services/partida_conciliador.py` | 76 | 34 |
| `services/partes-persistencia/infrastructure/database/sqlalchemy_parte_repository.py` | 13 | 0 — sin mutantes |
| `services/partes-persistencia/infrastructure/storage/sharepoint_parte_storage.py` | 30 | 3 |
| **Total** | **147** | **40** |

## Totales

| Métrica | Valor |
|---|---|
| Mutantes generados | 40 |
| Mutantes evaluados | 24 |
| Muertos | 22 |
| Supervivientes | 2 (todos medidos: sin mapa no se poda) |
| Timeouts | 0 |
| Indeterminados | 0 |
| Timeouts repasados en serie | 0: ningún mutante agotó el reloj |
| Sin veredicto (base rota) | 0 |
| Tiempo total | 857.2 s |
| SHA de HEAD medido | `47c17acfbb7e211e9cb21ae307b7abee5bc21d57` |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-092_vqstalnl/wk_0/services/partes-api` | 47.0 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-092_vqstalnl/wk_0/services/partes-persistencia` | 81.4 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-092_vqstalnl/wk_1/services/partes-api` | 46.3 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-092_vqstalnl/wk_1/services/partes-persistencia` | 82.3 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-092_vqstalnl/wk_2/services/partes-api` | 46.4 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-092_vqstalnl/wk_2/services/partes-persistencia` | 82.3 |
| Media por mutante evaluado (s) | 35.7 |
| Timeout efectivo por mutante (s) | 600 — derivado de la línea base × 2.0 |
| Suelo configurado (s) | 600 |
| Workers | 3 |
| Un mutante por línea | sí — 40 generados → 24 candidatos, uno por línea |
| Muestreo | no: campaña completa (24 candidatos ≤ tope 100 del nivel `critico`) |
| Selección de tests | desactivada (por defecto): todo con la suite entera, como la 1.9.0 |
| SHA del mapa | n/d |
| Medición del mapa (s) | n/d |
| Tests en la suite | n/d |
| Tamaño medio del subconjunto | n/d |
| Revalidados con la suite entera | n/d |
| Subconjuntos descartados | n/d |
| Podados (sin ejecutar) | n/d |
| Tiempo ahorrado por la poda (s) — derivado: podados × línea base | n/d |
| Media por mutante juzgado con la suite entera (s) | 70.8 (24 mutantes) |

## Cómo se juzgó

- Cada mutante con la **suite entera**, como en la 1.9.0: la selección de tests está apagada por defecto (en la suite del propio arnés costó más de lo que ahorró). Se enciende con `--con-seleccion` en la orden o con `mutacion.seleccion_de_tests: true` en `harness/rigor.local.json`; la orden manda sobre la clave.


## Supervivientes

Cada superviviente es una línea que ningún test comprueba de verdad, o una mutación equivalente. Distinguirlo es trabajo del implementer: ningún análisis puede quedarse sin completar al cerrar la feature.

### 1. `services/partes-persistencia/application/services/partida_conciliador.py:101` [entero]

- Original: `return None, 0`
- Mutado:   `return None, 1`
- Juicio: MEDIDO

#### Análisis del implementer (corregido por el líder tras la pasada de evidencias)

> **No es equivalente: superviviente aceptado por riesgo por el humano el 2026-12-12, en la
> PARADA 2.** (Sigue vivo en la campaña del 2026-12-12; el contraejemplo, vuelto a comprobar.) La primera versión de este análisis lo declaraba equivalente; el reviewer de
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
> diseño. El humano aceptó el riesgo el 2026-12-12.

> _Análisis traído de la campaña anterior de esta feature: el mutante volvió a sobrevivir con el mismo operador y el mismo texto. Reléelo si el código de alrededor ha cambiado._

### 2. `services/partes-persistencia/application/services/partida_conciliador.py:129` [veracidad]

- Original: `if nodo is None:`
- Mutado:   `if not nodo:`
- Juicio: MEDIDO

#### Análisis del implementer

> **Equivalente; aceptado por el humano el 2026-12-12.** `nodo` sale de `_buscar`: o es `None` o es un elemento de `hojas`, un
> `PartidaNodo`. Esa clase es un `@dataclass` que no define `__bool__` ni `__len__` (comprobado),
> así que toda instancia es verdadera, también con `ide=0` y `cod=""`, y `not nodo` vale lo mismo
> que `nodo is None` sea cual sea el texto leído. Ninguna entrada los distingue.
>
> Por qué ningún test lo caza: no puede haberlo sin inventar una hoja falsa en booleano.
> Comprobado además ejecutando original y mutante: 860.832 comparaciones (leídas de hasta 3
> símbolos de `C 1 8 . | ß ı ﬁ ſ é ٣`, parejas de 14 hojas, entre ellas `""`, `SS`, `ß` y `٣`, con
> y sin congelar), 0 diferencias. Ya existía antes: la campaña anterior evaluó otro mutante de
> esa línea (uno por línea).
> Decisión: equivalente justificado, sin test nuevo.

## No muertos: código de salida

| Fichero:línea | Operador | Veredicto | Código |
|---|---|---|---|
| `services/partes-persistencia/application/services/partida_conciliador.py:101` | entero | superviviente | 0 |
| `services/partes-persistencia/application/services/partida_conciliador.py:129` | veracidad | superviviente | 0 |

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


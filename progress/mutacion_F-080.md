<!-- progress/mutacion_F-080.md -->
# F-080 · Campaña de mutación

Generado por `python -m harness.mutacion --feature F-080 --workers 3` el 2026-12-08 13:39.

## Alcance

Origen del diff: **rama** (`8c7c98d1975cdf05ef4c69d2ed551bfb7f7a1f4f` .. `feature/F-080-juntar-lineas-sin-partida`).

| Fichero | Líneas en alcance | Mutantes generados |
|---|---|---|
| `services/partes-persistencia/application/pipelines/persist_parte_pipeline.py` | 40 | 12 |
| `services/partes-persistencia/application/services/juntar_lineas.py` | 50 | 27 |
| `services/partes-persistencia/application/services/partida_conciliador.py` | 21 | 4 |
| **Total** | **111** | **43** |

## Totales

| Métrica | Valor |
|---|---|
| Mutantes generados | 43 |
| Mutantes evaluados | 19 |
| Muertos | 11 |
| Supervivientes | 8 (todos medidos: sin mapa no se poda) |
| Timeouts | 0 |
| Indeterminados | 0 |
| Timeouts repasados en serie | 0: ningún mutante agotó el reloj |
| Sin veredicto (base rota) | 0 |
| Tiempo total | 305.1 s |
| SHA de HEAD medido | `b19f4fd6bd82983d9862b28acc583ff976a44c45` |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-080_jk3uuf7c/wk_0/services/partes-persistencia` | 32.1 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-080_jk3uuf7c/wk_1/services/partes-persistencia` | 31.4 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-080_jk3uuf7c/wk_2/services/partes-persistencia` | 31.4 |
| Media por mutante evaluado (s) | 16.1 |
| Timeout efectivo por mutante (s) | 600 — derivado de la línea base × 2.0 |
| Suelo configurado (s) | 600 |
| Workers | 3 |
| Un mutante por línea | sí — 43 generados → 19 candidatos, uno por línea |
| Muestreo | no: campaña completa (19 candidatos ≤ tope 20 del nivel `estandar`) |
| Selección de tests | desactivada (por defecto): todo con la suite entera, como la 1.9.0 |
| SHA del mapa | n/d |
| Medición del mapa (s) | n/d |
| Tests en la suite | n/d |
| Tamaño medio del subconjunto | n/d |
| Revalidados con la suite entera | n/d |
| Subconjuntos descartados | n/d |
| Podados (sin ejecutar) | n/d |
| Tiempo ahorrado por la poda (s) — derivado: podados × línea base | n/d |
| Media por mutante juzgado con la suite entera (s) | 34.4 (19 mutantes) |

## Cómo se juzgó

- Cada mutante con la **suite entera**, como en la 1.9.0: la selección de tests está apagada por defecto (en la suite del propio arnés costó más de lo que ahorró). Se enciende con `--con-seleccion` en la orden o con `mutacion.seleccion_de_tests: true` en `harness/rigor.local.json`; la orden manda sobre la clave.


## Supervivientes

Cada superviviente es una línea que ningún test comprueba de verdad, o una mutación equivalente. Distinguirlo es trabajo del implementer: ningún análisis puede quedarse sin completar al cerrar la feature.

### 1. `services/partes-persistencia/application/pipelines/persist_parte_pipeline.py:328` [veracidad]

- Original: `if parte.entrada is not None:`
- Mutado:   `if parte.entrada:`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

### 2. `services/partes-persistencia/application/pipelines/persist_parte_pipeline.py:337` [logico]

- Original: `"nombre": r.empleado.nombre or r.trabajador_nombre_leido,`
- Mutado:   `"nombre": r.empleado.nombre and r.trabajador_nombre_leido,`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

### 3. `services/partes-persistencia/application/pipelines/persist_parte_pipeline.py:347` [comparacion]

- Original: `if len(parte.registros) < antes:`
- Mutado:   `if len(parte.registros) <= antes:`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

### 4. `services/partes-persistencia/application/services/juntar_lineas.py:20` [veracidad]

- Original: `if (r.es_incidencia or r.horas is None or partida is None`
- Mutado:   `if (r.es_incidencia or r.horas is None or not partida`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

### 5. `services/partes-persistencia/application/services/juntar_lineas.py:21` [veracidad]

- Original: `or r.empleado.reside is None or r.hora.ide is None):`
- Mutado:   `or r.empleado.reside is None or not r.hora.ide):`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

### 6. `services/partes-persistencia/application/services/juntar_lineas.py:32` [veracidad]

- Original: `if k is not None:`
- Mutado:   `if k:`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

### 7. `services/partes-persistencia/application/services/juntar_lineas.py:41` [entero]

- Original: `total = round(sum(r.horas for r in regs), 2)`
- Mutado:   `total = round(sum(r.horas for r in regs), 3)`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

### 8. `services/partes-persistencia/application/services/juntar_lineas.py:44` [entero]

- Original: `extra = round(sum(r.horas_extra_leidas or 0 for r in regs), 2)`
- Mutado:   `extra = round(sum(r.horas_extra_leidas or 0 for r in regs), 3)`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

## No muertos: código de salida

| Fichero:línea | Operador | Veredicto | Código |
|---|---|---|---|
| `services/partes-persistencia/application/pipelines/persist_parte_pipeline.py:328` | veracidad | superviviente | 0 |
| `services/partes-persistencia/application/pipelines/persist_parte_pipeline.py:337` | logico | superviviente | 0 |
| `services/partes-persistencia/application/pipelines/persist_parte_pipeline.py:347` | comparacion | superviviente | 0 |
| `services/partes-persistencia/application/services/juntar_lineas.py:20` | veracidad | superviviente | 0 |
| `services/partes-persistencia/application/services/juntar_lineas.py:21` | veracidad | superviviente | 0 |
| `services/partes-persistencia/application/services/juntar_lineas.py:32` | veracidad | superviviente | 0 |
| `services/partes-persistencia/application/services/juntar_lineas.py:41` | entero | superviviente | 0 |
| `services/partes-persistencia/application/services/juntar_lineas.py:44` | entero | superviviente | 0 |


## Análisis de supervivientes (líder e implementer, 2026-12-08)

| # | Fichero:línea | Mutación | Veredicto | Motivo |
|---|---|---|---|---|
| 1 | `persist_parte_pipeline.py:328` | `parte.entrada is not None` → veracidad | Equivalente | `entrada` es un objeto (sin `__bool__`/`__len__`): o es `None` o es verdadero. |
| 2 | `persist_parte_pipeline.py:337` | `nombre or leido` → `and` | **Hueco real, cerrado** | `casar` elige partida por categoría o nombre; el dict debe llevar el mismo nombre que `fetch_registros_para_partida` (`emp_nom or leido`). Test nuevo `test_f080_casar_recibe_nombre_de_sigrid_o_el_leido`. |
| 3 | `persist_parte_pipeline.py:347` | `<` → `<=` | Inocuo | Solo decide si se escribe una línea de log; `juntar` nunca devuelve más líneas de las que recibe. |
| 4 | `juntar_lineas.py:20` | `partida is None` → `not partida` | Equivalente | Los valores de `partida_de` son tuplas de 2 (`("entrada"\|"ide"\|"sin", x)`), siempre verdaderas. |
| 5 | `juntar_lineas.py:21` | `hora.ide is None` → `not hora.ide` | Equivalente | Un `ide` de Sigrid nunca es 0. |
| 6 | `juntar_lineas.py:32` | `k is not None` → `if k` | Equivalente | `_clave` devuelve `None` o una tupla de 4, siempre verdadera. |
| 7 | `juntar_lineas.py:41` | `round(…, 2)` → `round(…, 3)` | Equivalente (condicionado) | Las horas llegan con 2 decimales como mucho; la suma redondeada a 2 o a 3 coincide. Matiz del implementer: el normalizador no fuerza los 2 decimales en `horas` (`p_horas` pasa tal cual); con una hora leída de 3 decimales (p. ej. 4,125) sí divergirían. No se tapa: no hay partes con esa precisión y fijar el 2 sería fijar un detalle sin requisito. |
| 8 | `juntar_lineas.py:44` | `round(…, 2)` → `round(…, 3)` | Equivalente (condicionado) | Igual que el 7, sobre `horas_extra_leidas`. |

### Prueba de que el test nuevo mata al de :337

Mutante aplicado a mano en `services/partes-persistencia/application/pipelines/persist_parte_pipeline.py:337`
(`"nombre": r.empleado.nombre and r.trabajador_nombre_leido,`):

```
$ python -m pytest tests/test_f080_juntar_lineas.py -q -k nombre
E         At index 0 diff: 'ANA U.' != 'ANA UNO'
tests\test_f080_juntar_lineas.py:223: AssertionError
FAILED tests/test_f080_juntar_lineas.py::test_f080_casar_recibe_nombre_de_sigrid_o_el_leido
1 failed, 19 deselected in 0.41s
```

Revertido con `git checkout --` (diff vacío) y de nuevo en verde:

```
$ python -m pytest tests/test_f080_juntar_lineas.py -q
20 passed in 0.26s
```

El test usa un espía de `casar` y fija los dos casos: con empleado casado
recibe el nombre de Sigrid (`ANA UNO`, aunque se leyó `ANA U.`); sin
empleado, el nombre leído (`PEPE SIN FICHA`). Sin cambios en producción.

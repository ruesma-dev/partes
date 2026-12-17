<!-- progress/mutacion_F-095.md -->
# F-095 · Campaña de mutación

Generado por `python -m harness.mutacion --feature F-095 --workers 3` el 2026-12-14 13:57.

## Alcance

Origen del diff: **rama** (`fbd54a6f170bc6c6e6f815d14b0082cfcbf3f4ae` .. `feature/F-095-desempate-gruista`).

| Fichero | Líneas en alcance | Mutantes generados |
|---|---|---|
| `services/partes-front/application/services/partida_matcher.py` | 33 | 14 |
| `services/partes-persistencia/application/services/partida_conciliador.py` | 9 | 1 |
| `services/partes-persistencia/application/services/partida_matcher.py` | 33 | 14 |
| **Total** | **75** | **29** |

## Totales

| Métrica | Valor |
|---|---|
| Mutantes generados | 29 |
| Mutantes evaluados | 9 |
| Muertos | 4 |
| Supervivientes | 5 (todos medidos: sin mapa no se poda) |
| Timeouts | 0 |
| Indeterminados | 0 |
| Timeouts repasados en serie | 0: ningún mutante agotó el reloj |
| Sin veredicto (base rota) | 0 |
| Tiempo total | 5261.6 s |
| SHA de HEAD medido | `384645f62f1c18c95fe7998f8bb34bbec16d8fcc` |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-095_5lejfsn4/wk_0/services/partes-front` | 1397.4 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-095_5lejfsn4/wk_0/services/partes-persistencia` | 92.8 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-095_5lejfsn4/wk_1/services/partes-front` | 1389.5 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-095_5lejfsn4/wk_1/services/partes-persistencia` | 97.9 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-095_5lejfsn4/wk_2/services/partes-front` | 1389.7 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-095_5lejfsn4/wk_2/services/partes-persistencia` | 100.5 |
| Media por mutante evaluado (s) | 584.6 |
| Timeout efectivo por mutante (s) | 2795 — derivado de la línea base × 2.0 |
| Suelo configurado (s) | 600 |
| Workers | 3 |
| Un mutante por línea | sí — 29 generados → 9 candidatos, uno por línea |
| Muestreo | no: campaña completa (9 candidatos ≤ tope 100 del nivel `critico`) |
| Selección de tests | desactivada (por defecto): todo con la suite entera, como la 1.9.0 |
| SHA del mapa | n/d |
| Medición del mapa (s) | n/d |
| Tests en la suite | n/d |
| Tamaño medio del subconjunto | n/d |
| Revalidados con la suite entera | n/d |
| Subconjuntos descartados | n/d |
| Podados (sin ejecutar) | n/d |
| Tiempo ahorrado por la poda (s) — derivado: podados × línea base | n/d |
| Media por mutante juzgado con la suite entera (s) | 756.9 (9 mutantes) |

## Cómo se juzgó

- Cada mutante con la **suite entera**, como en la 1.9.0: la selección de tests está apagada por defecto (en la suite del propio arnés costó más de lo que ahorró). Se enciende con `--con-seleccion` en la orden o con `mutacion.seleccion_de_tests: true` en `harness/rigor.local.json`; la orden manda sobre la clave.


> **2026-12-17: el humano acepta («ok») como equivalentes los dos supervivientes de `partida_matcher.py:146` (sv3 y sv4).**

## Supervivientes

Cada superviviente es una línea que ningún test comprueba de verdad, o una mutación equivalente. Distinguirlo es trabajo del implementer: ningún análisis puede quedarse sin completar al cerrar la feature.

### 1. `services/partes-front/application/services/partida_matcher.py:125` [not]

- Original: `if not _token_en(t, genericos)`
- Mutado:   `if _token_en(t, genericos)`
- Juicio: MEDIDO

#### Análisis (implementer, 2026-12-14)

> Por qué ningún test lo caza: **hueco real**. La campaña juzga cada fichero con la suite de SU servicio, y sv4 no tenía ningún test del desempate: los de F-095 vivían en sv3 y en la raíz (el gemelo byte a byte, que la suite de sv4 no corre). Con la mutación, solo los genéricos hacen específica a una hoja y «OFIC.1ª GRUISTA» volvería a OFICIAL en el alta manual del portal.
> Decisión: **test nuevo**. `services/partes-front/tests/test_f095_desempate_oficio.py`, copia de la tabla de sv3. Reproducido a mano el 2026-12-14 tras la campaña (mutación aplicada a la copia de sv4, `python -m pytest tests/test_f095_desempate_oficio.py -q` desde `services/partes-front`, fichero restaurado y comprobado con `cmp`): `8 failed, 20 passed`; sin mutación, `28 passed`.

### 2. `services/partes-front/application/services/partida_matcher.py:146` [booleano]

- Original: `mejor_especifico = False`
- Mutado:   `mejor_especifico = True`
- Juicio: MEDIDO

#### Análisis (implementer, 2026-12-14)

> Por qué ningún test lo caza: **mutante equivalente**. `mejor_especifico` solo se lee en `clave_mejor`, y la primera hoja que pasa el filtro siempre entra por `mejor is None` (sin mirar `clave_mejor`) y en esa misma rama sobrescribe `mejor_especifico` con su `especifico`. A partir de ahí el valor inicial ya no existe. Pasa lo mismo con `mejor_exacto`, `mejor_rol` y `mejor_nombre`, de antes de F-095. Comprobado a mano: con la mutación, `28 passed` en sv4.
> Decisión: equivalente justificado; sin test (no hay comportamiento observable que distinga los dos valores). Quitarlo exigiría reescribir el bucle guardando la clave entera, un cambio fuera del alcance.

### 3. `services/partes-front/application/services/partida_matcher.py:173` [entero]

- Original: `clave = (score, 1 if exacto else 0, 1 if especifico else 0,`
- Mutado:   `clave = (score, 1 if exacto else 0, 2 if especifico else 0,`
- Juicio: MEDIDO

#### Análisis (implementer, 2026-12-14)

> Por qué ningún test lo caza: **hueco real**, el mismo que el nº 1 (sin tests del desempate en la suite de sv4). Con `2 if especifico`, entre dos hojas específicas empatadas gana la ÚLTIMA (la candidata vale 2 contra el 1 de la mejor): dos CAPATAZ que solo distingue el nombre dejarían de resolverse por la primera.
> Decisión: **test nuevo** (la copia de sv4). Reproducido a mano el 2026-12-14 tras la campaña (mutación aplicada a la copia de sv4, `python -m pytest tests/test_f095_desempate_oficio.py -q` desde `services/partes-front`, fichero restaurado y comprobado con `cmp`): `1 failed, 27 passed`, lo caza `test_f095_r1_capataz_entre_dos_hojas_sigue_la_primera`.

### 4. `services/partes-front/application/services/partida_matcher.py:177` [entero]

- Original: `1 if mejor_exacto else 0, 1 if mejor_especifico else 0,`
- Mutado:   `2 if mejor_exacto else 0, 1 if mejor_especifico else 0,`
- Juicio: MEDIDO

#### Análisis (implementer, 2026-12-14)

> Por qué ningún test lo caza: **hueco real**, y anterior a F-095 en el término que muta (`exacto`): ningún test, ni en sv3 ni en sv4, tenía dos hojas con el rol exacto empatadas en puntuación. Con `2 if mejor_exacto`, la primera hoja exacta ya no la desplaza otra exacta con más aciertos de nombre («CAPATAZ (ANTONIA)» ganaría a «CAPATAZ (ANTONIA PRUEBAS)» para ese trabajador).
> Decisión: **test nuevo** en las dos copias, `test_f095_r1_a_igual_rol_exacto_gana_mas_nombre`. Reproducido a mano el 2026-12-14 tras la campaña (mutación aplicada a la copia de sv4, `python -m pytest tests/test_f095_desempate_oficio.py -q` desde `services/partes-front`, fichero restaurado y comprobado con `cmp`): `1 failed, 27 passed`, lo caza ese test.

### 5. `services/partes-persistencia/application/services/partida_matcher.py:146` [booleano]

- Original: `mejor_especifico = False`
- Mutado:   `mejor_especifico = True`
- Juicio: MEDIDO

#### Análisis (implementer, 2026-12-14)

> Por qué ningún test lo caza: **mutante equivalente**, el mismo razonamiento que el nº 2 sobre la copia de sv3 (la primera hoja entra siempre por `mejor is None` y sobrescribe el valor inicial). Comprobado a mano: con la mutación, `python -m pytest tests/test_f095_desempate_oficio.py -q` desde `services/partes-persistencia` da `28 passed`.
> Decisión: equivalente justificado; sin test.

## Hueco cerrado fuera de la muestra (review 1)

El reviewer señaló que el mutante `partida_matcher.py:173` `1 if especifico else 0` → `1 if especifico else 1` (no sorteado: uno por línea) sobreviviría: ningún test tenía dos hojas genéricas empatadas. Test nuevo en las dos copias, `test_f095_r1_empate_entre_dos_genericas_gana_la_primera` («OFIC. 1ª ALBAÑIL» y «OFIC.1ª GRUISTA» con «OFICIAL (REMATES)» `CI.01.08` y «OFICIAL (ESTRUCTURA)» `CI.01.09`: gana `CI.01.08`). Reproducido a mano el 2026-12-17 (mutación aplicada, `python -m pytest tests/test_f095_desempate_oficio.py -q -rf`, fichero restaurado): **sv3 `2 failed, 28 passed`; sv4 `2 failed, 28 passed`**, los dos parámetros del test nuevo. Sin mutación, `30 passed` en cada copia. La campaña no se repite: el código de producción no cambia.

## No muertos: código de salida

| Fichero:línea | Operador | Veredicto | Código |
|---|---|---|---|
| `services/partes-front/application/services/partida_matcher.py:125` | not | superviviente | 0 |
| `services/partes-front/application/services/partida_matcher.py:146` | booleano | superviviente | 0 |
| `services/partes-front/application/services/partida_matcher.py:173` | entero | superviviente | 0 |
| `services/partes-front/application/services/partida_matcher.py:177` | entero | superviviente | 0 |
| `services/partes-persistencia/application/services/partida_matcher.py:146` | booleano | superviviente | 0 |


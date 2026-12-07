<!-- progress/mutacion_F-086.md -->
# F-086 · Campaña de mutación

Generado por `python -m harness.mutacion --feature F-086 --workers 3` el 2026-12-07 17:56.

## Alcance

Origen del diff: **rama** (`3e90fcfa2dd61ae74348b108e08f603b382180d5` .. `feature/F-086-tipo-coherente-con-el-codigo`).

| Fichero | Líneas en alcance | Mutantes generados |
|---|---|---|
| `services/partes-front/application/services/conversion_clase.py` | 73 | 16 |
| `services/partes-front/infrastructure/database/parte_repository.py` | 114 | 25 |
| `services/partes-front/interface_adapters/web/app.py` | 70 | 19 |
| **Total** | **257** | **60** |

## Totales

| Métrica | Valor |
|---|---|
| Mutantes generados | 60 |
| Mutantes evaluados | 20 |
| Muertos | 17 |
| Supervivientes | 3 (todos medidos: sin mapa no se poda) |
| Timeouts | 0 |
| Indeterminados | 0 |
| Timeouts repasados en serie | 0: ningún mutante agotó el reloj |
| Sin veredicto (base rota) | 0 |
| Tiempo total | 5395.2 s |
| SHA de HEAD medido | `2792f9116cf276348dd733711b43d5f49aa75ba3` |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-086_i5evsboa/wk_0/services/partes-front` | 492.2 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-086_i5evsboa/wk_1/services/partes-front` | 491.7 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-086_i5evsboa/wk_2/services/partes-front` | 492.8 |
| Media por mutante evaluado (s) | 269.8 |
| Timeout efectivo por mutante (s) | 986 — derivado de la línea base × 2.0 |
| Suelo configurado (s) | 600 |
| Workers | 3 |
| Un mutante por línea | sí — 60 generados → 38 candidatos, uno por línea |
| Muestreo | sí — 20 de 38 candidatos, semilla `20260820`, nivel `estandar`; tope: tope fijo del nivel `estandar` |
| Selección de tests | desactivada (por defecto): todo con la suite entera, como la 1.9.0 |
| SHA del mapa | n/d |
| Medición del mapa (s) | n/d |
| Tests en la suite | n/d |
| Tamaño medio del subconjunto | n/d |
| Revalidados con la suite entera | n/d |
| Subconjuntos descartados | n/d |
| Podados (sin ejecutar) | n/d |
| Tiempo ahorrado por la poda (s) — derivado: podados × línea base | n/d |
| Media por mutante juzgado con la suite entera (s) | 619.9 (20 mutantes) |

## Cómo se juzgó

- Cada mutante con la **suite entera**, como en la 1.9.0: la selección de tests está apagada por defecto (en la suite del propio arnés costó más de lo que ahorró). Se enciende con `--con-seleccion` en la orden o con `mutacion.seleccion_de_tests: true` en `harness/rigor.local.json`; la orden manda sobre la clave.


## Supervivientes

Cada superviviente es una línea que ningún test comprueba de verdad, o una mutación equivalente. Distinguirlo es trabajo del implementer: ningún análisis puede quedarse sin completar al cerrar la feature.

### 1. `services/partes-front/infrastructure/database/parte_repository.py:3507` [logico]

- Original: `if recurso and reg.fecha_int:`
- Mutado:   `if recurso or reg.fecha_int:`
- Juicio: MEDIDO

#### Análisis

> Hueco real, cerrado con un test nuevo: ver «Análisis de supervivientes» al final.

### 2. `services/partes-front/interface_adapters/web/app.py:760` [veracidad]

- Original: `if inc is not None:`
- Mutado:   `if inc:`
- Juicio: MEDIDO

#### Análisis

> Mutante equivalente: ver «Análisis de supervivientes» al final.

### 3. `services/partes-front/interface_adapters/web/app.py:4130` [booleano]

- Original: `@app.post("/api/registros/corregir-clase", include_in_schema=False)`
- Mutado:   `@app.post("/api/registros/corregir-clase", include_in_schema=True)`
- Juicio: MEDIDO

#### Análisis

> Inocuo, no se tapa: ver «Análisis de supervivientes» al final.

## No muertos: código de salida

| Fichero:línea | Operador | Veredicto | Código |
|---|---|---|---|
| `services/partes-front/infrastructure/database/parte_repository.py:3507` | logico | superviviente | 0 |
| `services/partes-front/interface_adapters/web/app.py:760` | veracidad | superviviente | 0 |
| `services/partes-front/interface_adapters/web/app.py:4130` | booleano | superviviente | 0 |

## Análisis de supervivientes (líder e implementer, 2026-12-07)

| Nº | Fichero:línea | Mutación | Clasificación | Acción |
|---|---|---|---|---|
| 9 | `parte_repository.py:3507` | `and` → `or` | Hueco real | Test nuevo |
| 15 | `app.py:760` | `is not None` → veracidad | Equivalente | No se tapa |
| 13 | `app.py:4130` | `include_in_schema` `False` → `True` | Inocuo | No se tapa |

**9 · `if recurso and reg.fecha_int:` → `or` (hueco real).** Ningún test tenía
una línea convertible sin recurso (ni `recurso_ide` ni `empleado_reside`) o
sin `fecha_int`: todas las sembradas traían ambos, y con ambos `and` y `or`
coinciden. Con el mutante, esa línea haría `int(None)` y reventaría la
corrección entera. Es el respaldo de la desviación 1 del implementer. Lo
mata `test_f086_r9_convertible_sin_recurso_no_anade_par`
(`services/partes-front/tests/test_f086_coherencia.py`): `corregir_clase`
sobre una línea CIA sin recurso la convierte, devuelve `pares == []` y su
documento en `documentos`. Sin cambios en producción.

Prueba de que muere (mutante aplicado a mano en la línea 3507, revertido
con `git checkout` y comprobado después):

```
$ python -m pytest tests/test_f086_coherencia.py -q -k sin_recurso   # original
1 passed, 65 deselected, 1 warning in 1.88s
$ python -m pytest tests/test_f086_coherencia.py -q -k sin_recurso   # con `or`
E   TypeError: int() argument must be a string, a bytes-like object or a real number, not 'NoneType'
infrastructure\database\parte_repository.py:3508: TypeError
1 failed, 65 deselected, 1 warning in 2.07s
```

**15 · `if inc is not None:` → `if inc:` (equivalente).** `incoherencia()`
devuelve `None` o una `Incoherencia`, una dataclass sin `__bool__` ni
`__len__`: toda instancia es verdadera, así que las dos condiciones dan lo
mismo para cualquier valor posible. Ningún test puede distinguirlas.

**13 · `include_in_schema=False` → `True` (inocuo).** Solo cambia si el
endpoint aparece en el esquema OpenAPI; el comportamiento del endpoint no
varía. Sigue la misma convención que los otros 47 endpoints del portal con
`False`, y no se vigila en ninguno. No se tapa.

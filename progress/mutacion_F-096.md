<!-- progress/mutacion_F-096.md -->
# F-096 · Campaña de mutación

Generado por `python -m harness.mutacion --feature F-096 --workers 5` el 2026-12-28 06:05.

## Alcance

Origen del diff: **rama** (`f1879470769c34979c9f657ed9cdd3587d3fb8ec` .. `feature/F-096-papelera-anula-reparto`).

| Fichero | Líneas en alcance | Mutantes generados |
|---|---|---|
| `services/partes-front/application/services/reparto_aviso.py` | 82 | 19 |
| `services/partes-front/infrastructure/database/orm_models.py` | 5 | 0 — sin mutantes |
| `services/partes-front/infrastructure/database/parte_repository.py` | 365 | 84 |
| `services/partes-front/infrastructure/persistencia/recalculo_publisher.py` | 3 | 0 — sin mutantes |
| `services/partes-front/interface_adapters/web/app.py` | 84 | 16 |
| `services/partes-persistencia/application/services/recurso_conciliador.py` | 25 | 2 |
| `services/partes-persistencia/infrastructure/database/orm_models.py` | 5 | 0 — sin mutantes |
| `services/partes-persistencia/infrastructure/database/sqlalchemy_parte_repository.py` | 39 | 12 |
| **Total** | **608** | **133** |

## Totales

| Métrica | Valor |
|---|---|
| Mutantes generados | 133 |
| Mutantes evaluados | 100 |
| Muertos | 88 |
| Supervivientes | 12 (todos medidos: sin mapa no se poda) |
| Timeouts | 0 |
| Indeterminados | 0 |
| Timeouts repasados en serie | 0: ningún mutante agotó el reloj |
| Sin veredicto (base rota) | 0 |
| Tiempo total | 26432.0 s |
| SHA de HEAD medido | `34723570631208bf6a5f22aa65c985c7044f8ebf` |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-096_gm55rjl5/wk_0/services/partes-front` | 2387.3 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-096_gm55rjl5/wk_0/services/partes-persistencia` | 113.9 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-096_gm55rjl5/wk_1/services/partes-front` | 2192.5 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-096_gm55rjl5/wk_1/services/partes-persistencia` | 109.0 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-096_gm55rjl5/wk_2/services/partes-front` | 2387.4 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-096_gm55rjl5/wk_2/services/partes-persistencia` | 110.3 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-096_gm55rjl5/wk_3/services/partes-front` | 2385.2 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-096_gm55rjl5/wk_3/services/partes-persistencia` | 113.1 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-096_gm55rjl5/wk_4/services/partes-front` | 2192.2 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-096_gm55rjl5/wk_4/services/partes-persistencia` | 108.7 |
| Media por mutante evaluado (s) | 264.3 |
| Timeout efectivo por mutante (s) | 4775 — derivado de la línea base × 2.0 |
| Suelo configurado (s) | 600 |
| Workers | 5 |
| Un mutante por línea | sí — 133 generados → 103 candidatos, uno por línea |
| Muestreo | sí — 100 de 103 candidatos, semilla `20261030`, nivel `critico`; tope: 60 % de 103 candidatos, acotado a [100, 300] |
| Selección de tests | desactivada (por defecto): todo con la suite entera, como la 1.9.0 |
| SHA del mapa | n/d |
| Medición del mapa (s) | n/d |
| Tests en la suite | n/d |
| Tamaño medio del subconjunto | n/d |
| Revalidados con la suite entera | n/d |
| Subconjuntos descartados | n/d |
| Podados (sin ejecutar) | n/d |
| Tiempo ahorrado por la poda (s) — derivado: podados × línea base | n/d |
| Media por mutante juzgado con la suite entera (s) | 1054.8 (100 mutantes) |

## Cómo se juzgó

- Cada mutante con la **suite entera**, como en la 1.9.0: la selección de tests está apagada por defecto (en la suite del propio arnés costó más de lo que ahorró). Se enciende con `--con-seleccion` en la orden o con `mutacion.seleccion_de_tests: true` en `harness/rigor.local.json`; la orden manda sobre la clave.


## Supervivientes

Cada superviviente es una línea que ningún test comprueba de verdad, o una mutación equivalente. Distinguirlo es trabajo del implementer: ningún análisis puede quedarse sin completar al cerrar la feature.

### 1. `services/partes-front/application/services/reparto_aviso.py:130` [logico]

- Original: `f = foto.get(str(rid)) or foto.get(rid) or {}`
- Mutado:   `f = foto.get(str(rid)) or foto.get(rid) and {}`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

### 2. `services/partes-front/application/services/reparto_aviso.py:136` [logico]

- Original: `motivo = (f"horas {float(f.get('horas') or 0.0):g} -> "`
- Mutado:   `motivo = (f"horas {float(f.get('horas') and 0.0):g} -> "`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

### 3. `services/partes-front/application/services/reparto_aviso.py:137` [logico]

- Original: `f"{float(a.get('horas') or 0.0):g}")`
- Mutado:   `f"{float(a.get('horas') and 0.0):g}")`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

### 4. `services/partes-front/infrastructure/database/parte_repository.py:1286` [booleano]

- Original: `@dataclass(frozen=True)`
- Mutado:   `@dataclass(frozen=False)`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

### 5. `services/partes-front/infrastructure/database/parte_repository.py:5144` [veracidad]

- Original: `{r.document for r in actuales if r.document is not None}):`
- Mutado:   `{r.document for r in actuales if r.document}):`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

### 6. `services/partes-front/infrastructure/database/parte_repository.py:5190` [booleano]

- Original: `.where(ParteDocumentOrm.is_active.is_(True))`
- Mutado:   `.where(ParteDocumentOrm.is_active.is_(False))`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

### 7. `services/partes-front/infrastructure/database/parte_repository.py:5192` [comparacion]

- Original: `.where(ParteRegistroOrm.recurso_ide == recurso_ide)`
- Mutado:   `.where(ParteRegistroOrm.recurso_ide != recurso_ide)`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

### 8. `services/partes-front/infrastructure/database/parte_repository.py:5193` [comparacion]

- Original: `.where(ParteRegistroOrm.fecha_int == fecha_int)).all()`
- Mutado:   `.where(ParteRegistroOrm.fecha_int != fecha_int)).all()`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

### 9. `services/partes-front/infrastructure/database/parte_repository.py:5196` [entero]

- Original: `for i in range(0, len(ids), LOTE_IDS_CONSULTA):`
- Mutado:   `for i in range(1, len(ids), LOTE_IDS_CONSULTA):`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

### 10. `services/partes-front/infrastructure/database/parte_repository.py:5603` [booleano]

- Original: `return False, AnulacionReparto()`
- Mutado:   `return True, AnulacionReparto()`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

### 11. `services/partes-front/infrastructure/database/parte_repository.py:6071` [negacion]

- Original: `if avisar:`
- Mutado:   `if not avisar:`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

### 12. `services/partes-front/infrastructure/database/parte_repository.py:6085` [booleano]

- Original: `mover, _congelados = _elegir(avisar=False)`
- Mutado:   `mover, _congelados = _elegir(avisar=True)`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

## No muertos: código de salida

| Fichero:línea | Operador | Veredicto | Código |
|---|---|---|---|
| `services/partes-front/application/services/reparto_aviso.py:130` | logico | superviviente | 0 |
| `services/partes-front/application/services/reparto_aviso.py:136` | logico | superviviente | 0 |
| `services/partes-front/application/services/reparto_aviso.py:137` | logico | superviviente | 0 |
| `services/partes-front/infrastructure/database/parte_repository.py:1286` | booleano | superviviente | 0 |
| `services/partes-front/infrastructure/database/parte_repository.py:5144` | veracidad | superviviente | 0 |
| `services/partes-front/infrastructure/database/parte_repository.py:5190` | booleano | superviviente | 0 |
| `services/partes-front/infrastructure/database/parte_repository.py:5192` | comparacion | superviviente | 0 |
| `services/partes-front/infrastructure/database/parte_repository.py:5193` | comparacion | superviviente | 0 |
| `services/partes-front/infrastructure/database/parte_repository.py:5196` | entero | superviviente | 0 |
| `services/partes-front/infrastructure/database/parte_repository.py:5603` | booleano | superviviente | 0 |
| `services/partes-front/infrastructure/database/parte_repository.py:6071` | negacion | superviviente | 0 |
| `services/partes-front/infrastructure/database/parte_repository.py:6085` | booleano | superviviente | 0 |

## Ficheros sin mutantes

Cada uno tiene líneas en alcance y el generador no ha sacado de ellas ni un mutante: la campaña no las ha juzgado. Declara por qué no hay nada que mutar (solo declaraciones, cadenas, imports) o qué test de la fase RED cubre el cambio. El reviewer hace la prueba de control (`generar_mutantes` sin exclusión de alcance) y ninguna declaración puede quedarse en `PENDIENTE` al cerrar la feature.

### `services/partes-front/infrastructure/database/orm_models.py` — 5 líneas en alcance, 0 mutantes

#### Declaración (PENDIENTE del implementer)

> Por qué no hay nada que mutar, o qué test lo cubre: PENDIENTE.

### `services/partes-front/infrastructure/persistencia/recalculo_publisher.py` — 3 líneas en alcance, 0 mutantes

#### Declaración (PENDIENTE del implementer)

> Por qué no hay nada que mutar, o qué test lo cubre: PENDIENTE.

### `services/partes-persistencia/infrastructure/database/orm_models.py` — 5 líneas en alcance, 0 mutantes

#### Declaración (PENDIENTE del implementer)

> Por qué no hay nada que mutar, o qué test lo cubre: PENDIENTE.


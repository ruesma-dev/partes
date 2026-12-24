<!-- progress/mutacion_F-091.md -->
# F-091 · Campaña de mutación

Generado por `python -m harness.mutacion --feature F-091 --workers 3` el 2026-12-24 13:03.

## Alcance

Origen del diff: **rama** (`48ab237415ba6b5d174b99fa391b2b7b595566f2` .. `feature/F-091-papelera-con-filtros`).

| Fichero | Líneas en alcance | Mutantes generados |
|---|---|---|
| `services/partes-front/application/services/papelera_filtros.py` | 233 | 83 |
| `services/partes-front/infrastructure/database/parte_repository.py` | 200 | 49 |
| `services/partes-front/interface_adapters/web/app.py` | 80 | 18 |
| **Total** | **513** | **150** |

## Totales

| Métrica | Valor |
|---|---|
| Mutantes generados | 150 |
| Mutantes evaluados | 89 |
| Muertos | 82 |
| Supervivientes | 7 (todos medidos: sin mapa no se poda) |
| Timeouts | 0 |
| Indeterminados | 0 |
| Timeouts repasados en serie | 0: ningún mutante agotó el reloj |
| Sin veredicto (base rota) | 0 |
| Tiempo total | 64087.1 s |
| SHA de HEAD medido | `699ab83bbcf236ed0de23cec03641cc190e6ba1c` |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-091_wm21p3l3/wk_0/services/partes-front` | 2547.5 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-091_wm21p3l3/wk_1/services/partes-front` | 2620.6 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-091_wm21p3l3/wk_2/services/partes-front` | 2542.6 |
| Media por mutante evaluado (s) | 720.1 |
| Timeout efectivo por mutante (s) | 5242 — derivado de la línea base × 2.0 |
| Suelo configurado (s) | 600 |
| Workers | 3 |
| Un mutante por línea | sí — 150 generados → 89 candidatos, uno por línea |
| Muestreo | no: campaña completa (89 candidatos ≤ tope 100 del nivel `critico`) |
| Selección de tests | desactivada (por defecto): todo con la suite entera, como la 1.9.0 |
| SHA del mapa | n/d |
| Medición del mapa (s) | n/d |
| Tests en la suite | n/d |
| Tamaño medio del subconjunto | n/d |
| Revalidados con la suite entera | n/d |
| Subconjuntos descartados | n/d |
| Podados (sin ejecutar) | n/d |
| Tiempo ahorrado por la poda (s) — derivado: podados × línea base | n/d |
| Media por mutante juzgado con la suite entera (s) | 1895.1 (89 mutantes) |

## Cómo se juzgó

- Cada mutante con la **suite entera**, como en la 1.9.0: la selección de tests está apagada por defecto (en la suite del propio arnés costó más de lo que ahorró). Se enciende con `--con-seleccion` en la orden o con `mutacion.seleccion_de_tests: true` en `harness/rigor.local.json`; la orden manda sobre la clave.


## Supervivientes

Cada superviviente es una línea que ningún test comprueba de verdad, o una mutación equivalente. Distinguirlo es trabajo del implementer: ningún análisis puede quedarse sin completar al cerrar la feature.

### 1. `services/partes-front/application/services/papelera_filtros.py:53` [booleano]

- Original: `@dataclass(frozen=True)`
- Mutado:   `@dataclass(frozen=False)`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

### 2. `services/partes-front/infrastructure/database/parte_repository.py:5919` [logico]

- Original: `or r.trabajador_nombre_leido),`
- Mutado:   `and r.trabajador_nombre_leido),`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

### 3. `services/partes-front/infrastructure/database/parte_repository.py:6104` [veracidad]

- Original: `doc = docs.get(reg.document_id) if reg is not None else None`
- Mutado:   `doc = docs.get(reg.document_id) if reg else None`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

### 4. `services/partes-front/infrastructure/database/parte_repository.py:6108` [veracidad]

- Original: `or doc.deleted_at_utc is not None`
- Mutado:   `or doc.deleted_at_utc`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

### 5. `services/partes-front/interface_adapters/web/app.py:367` [entero]

- Original: `id: str = Field(min_length=1, max_length=36)`
- Mutado:   `id: str = Field(min_length=2, max_length=36)`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

### 6. `services/partes-front/interface_adapters/web/app.py:374` [entero]

- Original: `borrado: str = Field(min_length=1, max_length=64)`
- Mutado:   `borrado: str = Field(min_length=1, max_length=65)`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

### 7. `services/partes-front/interface_adapters/web/app.py:4496` [veracidad]

- Original: `"hay_filtro": filtro.activo or error_filtro is not None,`
- Mutado:   `"hay_filtro": filtro.activo or error_filtro,`
- Juicio: MEDIDO

#### Análisis (PENDIENTE del implementer)

> Por qué ningún test lo caza: PENDIENTE.
> Decisión: ¿test nuevo o mutante equivalente justificado?

## No muertos: código de salida

| Fichero:línea | Operador | Veredicto | Código |
|---|---|---|---|
| `services/partes-front/application/services/papelera_filtros.py:53` | booleano | superviviente | 0 |
| `services/partes-front/infrastructure/database/parte_repository.py:5919` | logico | superviviente | 0 |
| `services/partes-front/infrastructure/database/parte_repository.py:6104` | veracidad | superviviente | 0 |
| `services/partes-front/infrastructure/database/parte_repository.py:6108` | veracidad | superviviente | 0 |
| `services/partes-front/interface_adapters/web/app.py:367` | entero | superviviente | 0 |
| `services/partes-front/interface_adapters/web/app.py:374` | entero | superviviente | 0 |
| `services/partes-front/interface_adapters/web/app.py:4496` | veracidad | superviviente | 0 |


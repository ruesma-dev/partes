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

#### Análisis

> Por qué ningún test lo caza: Hueco real. Ningún test pasaba a `diferencia_foto` una foto con claves enteras: con `str(rid)` ausente, `foto.get(rid) and {}` deja `{}` y compara contra 0 h.
> Decisión: test nuevo `tests/test_f096_huecos_campana.py::test_f096_r16_foto_con_claves_enteras_vale_igual`. Muere a mano.

### 2. `services/partes-front/application/services/reparto_aviso.py:136` [logico]

- Original: `motivo = (f"horas {float(f.get('horas') or 0.0):g} -> "`
- Mutado:   `motivo = (f"horas {float(f.get('horas') and 0.0):g} -> "`
- Juicio: MEDIDO

#### Análisis

> Por qué ningún test lo caza: Hueco real. Los tests miraban el principio y el final del motivo, no las horas que cita: el mutante escribe `horas 0 -> …`.
> Decisión: test nuevo `tests/test_f096_huecos_campana.py::test_f096_r16_el_motivo_dice_las_horas_de_la_foto_y_las_de_ahora` (texto exacto). Muere a mano.

### 3. `services/partes-front/application/services/reparto_aviso.py:137` [logico]

- Original: `f"{float(a.get('horas') or 0.0):g}")`
- Mutado:   `f"{float(a.get('horas') and 0.0):g}")`
- Juicio: MEDIDO

#### Análisis

> Por qué ningún test lo caza: Hueco real, el mismo que el 2, en las horas actuales (`… -> 0`).
> Decisión: lo mata el mismo test (texto exacto). Muere a mano.

### 4. `services/partes-front/infrastructure/database/parte_repository.py:1286` [booleano]

- Original: `@dataclass(frozen=True)`
- Mutado:   `@dataclass(frozen=False)`
- Juicio: MEDIDO

#### Análisis

> Por qué ningún test lo caza: Hueco real. Nada comprobaba que `AnulacionReparto` fuera inmutable: el resultado de la anulación es un valor que se pasa entre capas.
> Decisión: test nuevo `tests/test_f096_huecos_campana.py::test_f096_r10_la_anulacion_es_inmutable` (`FrozenInstanceError`). Muere a mano.

### 5. `services/partes-front/infrastructure/database/parte_repository.py:5144` [veracidad]

- Original: `{r.document for r in actuales if r.document is not None}):`
- Mutado:   `{r.document for r in actuales if r.document}):`
- Juicio: MEDIDO

#### Análisis

> Por qué ningún test lo caza: Equivalente. `actuales` sale de un `join` con `ParteDocumentOrm`, así que `r.document` nunca es `None`. Además una instancia del ORM siempre es verdadera: ni `Base` (`DeclarativeBase`) ni `ParteDocumentOrm` definen `__bool__` ni `__len__`. `if r.document` e `if r.document is not None` filtran lo mismo para todo valor posible.
> Decisión: **mutante equivalente, pendiente del OK escrito del humano** (nivel crítico). Ningún test puede distinguirlo sin cambiar el código de producción.

### 6. `services/partes-front/infrastructure/database/parte_repository.py:5190` [booleano]

- Original: `.where(ParteDocumentOrm.is_active.is_(True))`
- Mutado:   `.where(ParteDocumentOrm.is_active.is_(False))`
- Juicio: MEDIDO

#### Análisis

> Por qué ningún test lo caza: Hueco real. En todos los tests, las líneas activas del día estaban también en `ids_grupo`, así que la segunda consulta tapaba la primera. Faltaba un parte con una línea activa del día FUERA de `ids_grupo`, y distractores: parte inactivo, otro recurso y otro día.
> Decisión: test nuevo `tests/test_f096_huecos_campana.py::test_f096_r15_bloquea_los_partes_activos_del_dia_y_solo_esos` (conjunto exacto). Muere a mano.

### 7. `services/partes-front/infrastructure/database/parte_repository.py:5192` [comparacion]

- Original: `.where(ParteRegistroOrm.recurso_ide == recurso_ide)`
- Mutado:   `.where(ParteRegistroOrm.recurso_ide != recurso_ide)`
- Juicio: MEDIDO

#### Análisis

> Por qué ningún test lo caza: Hueco real, el mismo que el 6: con `!=` entra el parte del otro recurso.
> Decisión: lo mata el mismo test. Muere a mano.

### 8. `services/partes-front/infrastructure/database/parte_repository.py:5193` [comparacion]

- Original: `.where(ParteRegistroOrm.fecha_int == fecha_int)).all()`
- Mutado:   `.where(ParteRegistroOrm.fecha_int != fecha_int)).all()`
- Juicio: MEDIDO

#### Análisis

> Por qué ningún test lo caza: Hueco real, el mismo que el 6: con `!=` entra el parte del otro día.
> Decisión: lo mata el mismo test. Muere a mano.

### 9. `services/partes-front/infrastructure/database/parte_repository.py:5196` [entero]

- Original: `for i in range(0, len(ids), LOTE_IDS_CONSULTA):`
- Mutado:   `for i in range(1, len(ids), LOTE_IDS_CONSULTA):`
- Juicio: MEDIDO

#### Análisis

> Por qué ningún test lo caza: Hueco real. `range(1, …)` pierde el primer id ordenado de `ids_grupo` (y con lotes de 1, el primero de cada lote). En los tests, el parte de ese id también salía por las líneas activas.
> Decisión: test nuevo `tests/test_f096_huecos_campana.py::test_f096_r15_el_troceo_de_ids_grupo_no_pierde_ninguno` (los tres en partes de la papelera, con `LOTE_IDS_CONSULTA` 1000 y 1). Muere a mano.

### 10. `services/partes-front/infrastructure/database/parte_repository.py:5603` [booleano]

- Original: `return False, AnulacionReparto()`
- Mutado:   `return True, AnulacionReparto()`
- Juicio: MEDIDO

#### Análisis

> Por qué ningún test lo caza: Hueco real. Ningún test borraba un parte inexistente por `delete_document_con_anulacion`.
> Decisión: test nuevo `tests/test_f096_huecos_campana.py::test_f096_r1_borrar_un_parte_que_no_existe`. Muere a mano.

### 11. `services/partes-front/infrastructure/database/parte_repository.py:6071` [negacion]

- Original: `if avisar:`
- Mutado:   `if not avisar:`
- Juicio: MEDIDO

#### Análisis

> Por qué ningún test lo caza: Hueco real. El código avisa UNA vez, con lo releído tras el bloqueo; el mutante también avisa una vez, pero antes del bloqueo y con lo leído entonces. No hay fallo de producción.
> Decisión: test nuevo `tests/test_f096_huecos_campana.py::test_f096_r8_el_aviso_del_mixto_sale_de_lo_leido_tras_el_bloqueo`: el mixto se retira durante el bloqueo y no debe avisarse. Muere a mano.

### 12. `services/partes-front/infrastructure/database/parte_repository.py:6085` [booleano]

- Original: `mover, _congelados = _elegir(avisar=False)`
- Mutado:   `mover, _congelados = _elegir(avisar=True)`
- Juicio: MEDIDO

#### Análisis

> Por qué ningún test lo caza: Hueco real. El mutante avisa DOS veces (en las dos pasadas). El test de F-072 solo comprobaba que hubiera algún aviso.
> Decisión: test nuevo `tests/test_f096_huecos_campana.py::test_f096_r8_el_parte_mixto_se_avisa_una_sola_vez` (exactamente uno). Muere a mano.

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

#### Declaración

> Sin mutantes: las 5 líneas son el comentario `#:` de los estados de `reparto_pendiente` (R26), sin código. Lo vigila el gemelo `tests/test_f010_orm_models_gemelos.py`.

### `services/partes-front/infrastructure/persistencia/recalculo_publisher.py` — 3 líneas en alcance, 0 mutantes

#### Declaración

> Sin mutantes: es la constante de cadena `MOTIVO_ANULA_REPARTO = "anula_reparto"` y su comentario. El valor lo comprueban `tests/test_f096_anular.py` (R10: el recálculo con ese motivo) y `tests/test_f096_caso_real.py`.

### `services/partes-persistencia/infrastructure/database/orm_models.py` — 5 líneas en alcance, 0 mutantes

#### Declaración

> Sin mutantes: el mismo comentario `#:` que en sv4 (copia byte-idéntica, F-010), sin código.

## Candidatos que el muestreo no evaluó (3 de 103), probados a mano

Se reprodujo el sorteo (`reducir_por_linea` con la semilla `20261030`: 133 → 103, iguales a los de la campaña) y se restaron los 100 evaluados. Cada uno se aplicó en una copia del scratchpad, nunca en la rama, con `test_f096_*`, `test_f046_aplicar` y `test_f072_repositorio`:

| Fichero:línea | Mutación | Resultado |
|---|---|---|
| `parte_repository.py:4909` | `synchronize_session=False` → `True` (CAS de `_anular_por_salida`) | MUERE: `test_f096_aplicar::test_f096_r18_borrar_primero_aplicar_da_409_sin_sv5` |
| `parte_repository.py:5164` | `datos.get("cambios") or []` → `and []` (reservas) | MUERE: `test_f046_aplicar::test_f046_r34_repositorio_reintento_desde_aplicando_conserva_reservas` |
| `parte_repository.py:6062` | `populate_existing=True` → `False` (segunda elección de «borrar obra») | MUERE con el test nuevo `test_f096_r8_no_mueve_el_parte_que_se_aprobo_mientras_esperaba` (antes, superviviente) |

## Comprobación a mano de los supervivientes

Con los tests nuevos, los mismos 12 mutantes aplicados uno a uno en la copia: **11 MUEREN**, cada uno con el test nombrado arriba; **1 SOBREVIVE**, el 5 (`:5144`), equivalente y pendiente del OK del humano. Con el 5 aplicado, la selección entera pasa (218 passed), así que la copia estaba en verde. No se relanzó la campaña.

## Aceptación del humano

La PARADA 2 pedía el OK a F-096, incluido el equivalente `parte_repository.py:5144`. Respuesta del humano a la PARADA 2 el 2026-12-28, literal: «Haz tu el push y despliegues». El líder lo toma como OK a todo lo preguntado.

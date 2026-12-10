<!-- progress/mutacion_F-089.md -->
# F-089 · Campaña de mutación

Generado por `python -m harness.mutacion --feature F-089 --workers 3` el 2026-12-10 08:53.

## Alcance

Origen del diff: **rama** (`3e56e3dee9b7ffbdc33b37dce31401bda12b9976` .. `feature/F-089-juntar-lineas-tras-editar`).

| Fichero | Líneas en alcance | Mutantes generados |
|---|---|---|
| `services/partes-front/infrastructure/database/orm_models.py` | 7 | 0 — sin mutantes |
| `services/partes-front/infrastructure/database/parte_repository.py` | 270 | 82 |
| `services/partes-front/infrastructure/persistencia/recalculo_publisher.py` | 13 | 0 — sin mutantes |
| `services/partes-front/interface_adapters/web/app.py` | 107 | 31 |
| `services/partes-persistencia/application/pipelines/persist_parte_pipeline.py` | 4 | 0 — sin mutantes |
| `services/partes-persistencia/application/services/juntar_lineas.py` | 192 | 67 |
| `services/partes-persistencia/application/services/pareja_extra.py` | 4 | 0 — sin mutantes |
| `services/partes-persistencia/application/services/recurso_conciliador.py` | 138 | 23 |
| `services/partes-persistencia/config/settings.py` | 7 | 1 |
| `services/partes-persistencia/infrastructure/database/entrada_junta.py` | 77 | 3 |
| `services/partes-persistencia/infrastructure/database/orm_models.py` | 7 | 0 — sin mutantes |
| `services/partes-persistencia/infrastructure/database/recalculo_seguimiento.py` | 17 | 2 |
| `services/partes-persistencia/infrastructure/database/sqlalchemy_parte_repository.py` | 197 | 27 |
| `services/partes-persistencia/interface_adapters/api/app.py` | 2 | 0 — sin mutantes |
| `services/partes-persistencia/interface_adapters/workers/despacho.py` | 45 | 19 |
| **Total** | **1087** | **255** |

## Totales

| Métrica | Valor |
|---|---|
| Mutantes generados | 255 |
| Mutantes evaluados | 100 |
| Muertos | 82 |
| Supervivientes | 16 (todos medidos: sin mapa no se poda) |
| Timeouts | 2 |
| Indeterminados | 0 |
| Timeouts repasados en serie | 2 — 0 con veredicto tras el repaso, 2 en timeout todavía |
| Sin veredicto (base rota) | 0 |
| Tiempo total | 25795.3 s |
| SHA de HEAD medido | `a4a8d2f656db76ae30b1b483a361ac5474937c08` |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-089_ncvzlvqx/wk_0/services/partes-front` | 1201.2 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-089_ncvzlvqx/wk_0/services/partes-persistencia` | 68.8 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-089_ncvzlvqx/wk_1/services/partes-front` | 1199.7 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-089_ncvzlvqx/wk_1/services/partes-persistencia` | 67.9 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-089_ncvzlvqx/wk_2/services/partes-front` | 1199.2 |
| Línea base (s) — `C:/Users/pgris/AppData/Local/Temp/mutacion_F-089_ncvzlvqx/wk_2/services/partes-persistencia` | 68.5 |
| Media por mutante evaluado (s) | 258.0 |
| Timeout efectivo por mutante (s) | 2403 — derivado de la línea base × 2.0 |
| Suelo configurado (s) | 600 |
| Workers | 3 |
| Un mutante por línea | sí — 255 generados → 165 candidatos, uno por línea |
| Muestreo | sí — 100 de 165 candidatos, semilla `20261030`, nivel `critico`; tope: 60 % de 165 candidatos, acotado a [100, 300] |
| Selección de tests | desactivada (por defecto): todo con la suite entera, como la 1.9.0 |
| SHA del mapa | n/d |
| Medición del mapa (s) | n/d |
| Tests en la suite | n/d |
| Tamaño medio del subconjunto | n/d |
| Revalidados con la suite entera | n/d |
| Subconjuntos descartados | n/d |
| Podados (sin ejecutar) | n/d |
| Tiempo ahorrado por la poda (s) — derivado: podados × línea base | n/d |
| Media por mutante juzgado con la suite entera (s) | 548.7 (102 mutantes) |

## Resultado del análisis (implementer, 2026-12-10)

- **16 supervivientes**: 9 eran **huecos** y quedan cerrados con tests nuevos o reforzados (797, 4315,
  4412, `app.py:4282`, `entrada_junta.py:44`, `recurso_conciliador.py:598` y `:599`,
  `sqlalchemy_parte_repository.py:751`, `despacho.py:62`; commit `258c8ee`). Los otros 7 son
  **equivalentes**, con demostración ejecutable: 4449, 4478, `juntar_lineas.py:213`,
  `recurso_conciliador.py:596` y `:698`, `sqlalchemy_parte_repository.py:171` y `despacho.py:139`.
- **2 timeouts**: bucles infinitos (mutantes detectados), comprobados a mano.
- Cada uno se reprodujo a mano, sin relanzar la campaña. Reproducción a mano en una copia aislada de HEAD `258c8ee` (`git archive HEAD` a una carpeta del scratchpad; mismo código que el `a4a8d2f` medido, solo cambian tests), con `scratchpad/mutar_a_mano.py`: aplica el mutante, corre los ficheros indicados con `sys.executable -m pytest -q -p no:cacheprovider` desde el servicio y restaura. Sin mutante, esos ficheros dan 107 passed (sv4) y 134 passed (sv3) en la copia.
- Ninguna guarda se ha quitado (RM6 no aplica). Los equivalentes no tocan el código.

## Cómo se juzgó

- Cada mutante con la **suite entera**, como en la 1.9.0: la selección de tests está apagada por defecto (en la suite del propio arnés costó más de lo que ahorró). Se enciende con `--con-seleccion` en la orden o con `mutacion.seleccion_de_tests: true` en `harness/rigor.local.json`; la orden manda sobre la clave.


## Supervivientes

Cada superviviente es una línea que ningún test comprueba de verdad, o una mutación equivalente. Distinguirlo es trabajo del implementer: ningún análisis puede quedarse sin completar al cerrar la feature.

### 1. `services/partes-front/infrastructure/database/parte_repository.py:797` [logico]

- Original: `ids.add((junta.get("superviviente") or {}).get("id"))`
- Mutado:   `ids.add((junta.get("superviviente") and {}).get("id"))`
- Juicio: MEDIDO

#### Análisis (implementer, 2026-12-10)

> **Hueco real (cerrado).** `_ids_de_junta` mete en las líneas de la junta también la superviviente.
> design §7 liga una junta a la acción «si alguno de sus `id` está en los snapshots de U»; ningún test
> probaba ese camino solo con la superviviente: en los montajes, el parte de la superviviente ya ligaba
> por `documento`. Test nuevo `test_f089_t18_liga_por_el_id_de_la_superviviente`
> (`test_f089_deshacer.py`): junta con `documento` ajeno, superviviente borrada y la acción con su id.
> A mano: **1 failed, 75 passed** (`…t18_liga_por_el_id_de_la_superviviente`); sin mutante, verde.
> Decisión: **test nuevo**.

### 2. `services/partes-front/infrastructure/database/parte_repository.py:4315` [logico]

- Original: `docs = {s.get("id") for s in payload.get("documents") or []}`
- Mutado:   `docs = {s.get("id") for s in payload.get("documents") and []}`
- Juicio: MEDIDO

#### Análisis (implementer, 2026-12-10)

> **Hueco real (cerrado).** Los partes de la acción salen de sus snapshots de documento, de
> `reactivados` y de los partes de sus líneas que existen. Las tres acciones con snapshot de documento
> (`parte_fecha`, `parte_obra`, `parte_recuperar`) guardan también TODAS las líneas del parte, así que en
> los tests el parte siempre llegaba por las líneas. Test nuevo
> `test_f089_t18_liga_por_el_snapshot_de_documento`: payload solo con `documents` → la junta del parte se
> liga, la de otro no. A mano: **2 failed, 74 passed**: ese test y el de la superviviente, cuyo payload
> no trae `documents` (el mutante itera `None and []` = `None`: TypeError). Decisión: **test nuevo**.

### 3. `services/partes-front/infrastructure/database/parte_repository.py:4412` [comparacion]

- Original: `(r.tipo_hora or "").strip().lower() in ("", "normal"))]`
- Mutado:   `(r.tipo_hora or "").strip().lower() not in ("", "normal"))]`
- Juicio: MEDIDO

#### Análisis (implementer, 2026-12-10)

> **Hueco real (cerrado).** `miembros` (la pareja de la superviviente, para R21 «congelada por su
> pareja») son las `extra_auto` y las bases ordinarias, como `es_miembro` de F-037 (desviación 8). El
> test de R21 usaba una `extra_auto` congelada, que es miembro con `in` y con `not in`. Dos tests nuevos:
> `test_f089_t18_r21_base_congelada_en_la_pareja_no_se_separa` (base ordinaria congelada en la misma fila
> ⇒ no se separa, `omitidos` 1) y `…_extra_manual_congelada_no_es_de_la_pareja` (extra MANUAL congelada ⇒
> se separa). A mano: **2 failed, 74 passed**, los dos. Decisión: **tests nuevos**.

### 4. `services/partes-front/infrastructure/database/parte_repository.py:4449` [veracidad]

- Original: `if reg is None:`
- Mutado:   `if not reg:`
- Juicio: MEDIDO

#### Análisis (implementer, 2026-12-10)

> **Equivalente.** `reg` sale de `session.get(ParteRegistroOrm, rid)`: o `None` o una instancia del ORM,
> que no define `__bool__` ni `__len__` y por tanto siempre es verdadera; `not reg` ≡ `reg is None`.
> Demostración ejecutable (desde `services/partes-front`):
> `python -c "from infrastructure.database.orm_models import ParteRegistroOrm as R; print(hasattr(R,'__bool__'), hasattr(R,'__len__'), bool(R()))"`
> → `False False True`. A mano: **76 passed** (`test_f089_deshacer.py`, `…_invariante_deshacer.py`).
> Decisión: **equivalente**; no se toca la guarda (RM6 no aplica: no se quita nada).

### 5. `services/partes-front/infrastructure/database/parte_repository.py:4478` [veracidad]

- Original: `return r.document_id if r is not None else None`
- Mutado:   `return r.document_id if r else None`
- Juicio: MEDIDO

#### Análisis (implementer, 2026-12-10)

> **Equivalente.** Mismo argumento que el 4: `r` es `None` o una instancia de `ParteRegistroOrm`,
> siempre verdadera (`False False True` en la demostración de arriba). A mano: **31 passed**
> (`test_f089_rutas.py`, que pide `get_registro_documento` de líneas que existen y de una que no).
> Decisión: **equivalente**.

### 6. `services/partes-front/interface_adapters/web/app.py:4282` [booleano]

- Original: `return {"ok": True, "registro_id": registro_id,`
- Mutado:   `return {"ok": False, "registro_id": registro_id,`
- Juicio: MEDIDO

#### Análisis (implementer, 2026-12-10)

> **Hueco real (cerrado).** El `PATCH /api/registros/{id}` ya respondía `ok: True` antes de F-089, y
> los tests de F-089 solo miraban `recalculo`. `test_f089_r16_editar_linea_pide_recalculo_suelto` mira
> ahora también `ok is True` y `registro_id`. A mano: **1 failed, 30 passed** (ese test). Decisión:
> **test reforzado**.

### 7. `services/partes-persistencia/application/services/juntar_lineas.py:213` [veracidad]

- Original: `if j is not None:`
- Mutado:   `if j:`
- Juicio: MEDIDO

#### Análisis (implementer, 2026-12-10)

> **Equivalente.** `j` sale de `_junta`, que devuelve `None` o una `Junta` (dataclass congelada sin
> `__bool__` ni `__len__`), siempre verdadera. Demostración (desde `services/partes-persistencia`):
> `hasattr(Junta,'__bool__'), hasattr(Junta,'__len__')` → `False False`. A mano: **105 passed**
> (`test_f089_planificar.py`, `test_f089_pasada.py`). Decisión: **equivalente**.

### 8. `services/partes-persistencia/application/services/recurso_conciliador.py:596` [veracidad]

- Original: `if peticion is not None:`
- Mutado:   `if peticion:`
- Juicio: MEDIDO

#### Análisis (implementer, 2026-12-10)

> **Equivalente.** `peticion` es `None` o una `PeticionJuntar` (dataclass congelada sin `__bool__` ni
> `__len__`): verdadera incluso con `documentos` vacío. Demostración:
> `bool(PeticionJuntar(documentos=frozenset()))` → `True`; `hasattr(PeticionJuntar,'__bool__')`,
> `hasattr(PeticionJuntar,'__len__')` → `False False`. A mano: **74 passed** (`test_f089_pasada.py`,
> `test_f089_despacho.py`). Decisión: **equivalente**.

### 9. `services/partes-persistencia/application/services/recurso_conciliador.py:598` [entero]

- Original: `resultado["juntas"] = int(getattr(escritura, "juntas", 0))`
- Mutado:   `resultado["juntas"] = int(getattr(escritura, "juntas", 1))`
- Juicio: MEDIDO

#### Análisis (implementer, 2026-12-10)

> **Hueco real (cerrado).** El valor por defecto de `getattr` solo se usa con una escritura que no trae
> los contadores de F-089 (la forma de F-069 que devolvían los dobles anteriores). El real y
> `RepositorioFake` devuelven `ResumenEscritura`, con `juntas` y `absorbidas` a 0 por defecto, así que
> ningún test pasaba por ahí. Test nuevo `test_f089_t18_escritura_sin_contadores_de_junta_da_cero`
> (`test_f089_pasada.py`): un doble que devuelve la forma de F-069 y la pasada con petición da 0 y 0.
> A mano: **1 failed, 44 passed**. Decisión: **test nuevo**.

### 10. `services/partes-persistencia/application/services/recurso_conciliador.py:599` [entero]

- Original: `resultado["absorbidas"] = int(getattr(escritura, "absorbidas", 0))`
- Mutado:   `resultado["absorbidas"] = int(getattr(escritura, "absorbidas", 1))`
- Juicio: MEDIDO

#### Análisis (implementer, 2026-12-10)

> **Hueco real (cerrado).** El mismo que el 9, con `absorbidas`; lo mata el mismo test (comprueba el
> par). A mano: **1 failed, 44 passed**. Decisión: **test nuevo** (el del 9).

### 11. `services/partes-persistencia/application/services/recurso_conciliador.py:698` [veracidad]

- Original: `actor=peticion.actor if peticion is not None else None)`
- Mutado:   `actor=peticion.actor if peticion else None)`
- Juicio: MEDIDO

#### Análisis (implementer, 2026-12-10)

> **Equivalente.** Mismo argumento que el 8: en esta rama `peticion` es `None` o una `PeticionJuntar`,
> siempre verdadera. A mano: **45 passed** (`test_f089_pasada.py`, que comprueba el `actor` de la entrada
> con petición y `sv3` sin actor). Decisión: **equivalente**.

### 12. `services/partes-persistencia/infrastructure/database/entrada_junta.py:44` [veracidad]

- Original: `"trabajado": reg.horas_orig if reg.horas_orig is not None`
- Mutado:   `"trabajado": reg.horas_orig if reg.horas_orig`
- Juicio: MEDIDO

#### Análisis (implementer, 2026-12-10)

> **Hueco real (cerrado).** Con `horas_orig = 0` el original da 0 y el mutante, `horas`. Ninguna fila
> real llega así (sv3 solo parte lo que pasa de la jornada), pero el `trabajado` de la entrada tiene que
> ser el MISMO número que sumó la junta (`juntar_lineas.trabajado`, que usa `is not None`). Test nuevo
> `test_f089_t18_entrada_trabajado_cero_es_el_de_la_junta`. A mano: **1 failed, 44 passed**. Decisión:
> **test nuevo**.

### 13. `services/partes-persistencia/infrastructure/database/sqlalchemy_parte_repository.py:171` [booleano]

- Original: `for fila, pareja in zip(vista, quedan, strict=True):`
- Mutado:   `for fila, pareja in zip(vista, quedan, strict=False):`
- Juicio: MEDIDO

#### Análisis (implementer, 2026-12-10)

> **Equivalente.** `vista = vista_revertida(crudas, plan)` y `quedan = [... for f in crudas if
> f["registro_id"] not in borrar]` filtran la MISMA lista con la MISMA condición (`vista_revertida` quita
> las de `plan.borrar` y conserva el orden, `pareja_extra.py:142-161`), así que tienen siempre la misma
> longitud: `strict=True` nunca lanza y `strict=False` empareja igual. A mano: **45 passed**
> (`test_f089_pasada.py`). Decisión: **equivalente** (el `strict=True` queda como aserto de esa
> igualdad).

### 14. `services/partes-persistencia/infrastructure/database/sqlalchemy_parte_repository.py:751` [ternario]

- Original: `for f in (lectura.registros if lectura else [])}`
- Mutado:   `for f in (lectura.registros if not lectura else [])}`
- Juicio: MEDIDO

#### Análisis (implementer, 2026-12-10)

> **Hueco real (cerrado).** R10 (desviación 2): una junta descartada mete en `cambiadas` las parejas
> de todos sus miembros, también la que tenía en la LECTURA un miembro que ya no está. Si el miembro
> sigue, `parejas` da la misma clave y el mutante no se nota. Test nuevo
> `test_f089_t18_r10_pareja_leida_de_un_miembro_que_ya_no_esta`: una extra manual sola en su fila
> desaparece entre leer y escribir (otra pasada la absorbió). No es miembro de pareja, así que su clave
> no cambia de huella y solo la lectura la aporta: `parejas_cambiadas=2` (1 con el mutante). A mano:
> **1 failed, 44 passed**. Decisión: **test nuevo**.

### 15. `services/partes-persistencia/interface_adapters/workers/despacho.py:62` [booleano]

- Original: `return False`
- Mutado:   `return True`
- Juicio: MEDIDO

#### Análisis (implementer, 2026-12-10)

> **Hueco real (cerrado).** El camino de la firma ilegible ya tenía test (`ConciliadorOpaco`), pero
> su doble admitía `**kwargs` y solo contaba llamadas: con `True` recibía `juntar` y seguía en verde.
> `test_f089_r11_firma_ilegible_se_llama_sin_peticion` mira ahora que la llamada va sin argumentos
> (`kwargs == [{}]`). A mano: **1 failed, 28 passed**. Decisión: **test reforzado**.

### 16. `services/partes-persistencia/interface_adapters/workers/despacho.py:139` [veracidad]

- Original: `if pedido is not None and leer is not None:`
- Mutado:   `if pedido is not None and leer:`
- Juicio: MEDIDO

#### Análisis (implementer, 2026-12-10)

> **Equivalente.** `leer = getattr(recalculo_seguimiento, "documentos_del_pedido", None)`: o `None` o
> el método enlazado del seguimiento (real o doble), y un método enlazado siempre es verdadero.
> Demostración: `bool(SqlAlchemyRecalculoSeguimiento.documentos_del_pedido.__get__(obj))` → `True`. A
> mano: **29 passed** (`test_f089_despacho.py`, que cubre el seguimiento sin ese método). Decisión:
> **equivalente**.

## No muertos: código de salida

| Fichero:línea | Operador | Veredicto | Código |
|---|---|---|---|
| `services/partes-front/infrastructure/database/parte_repository.py:797` | logico | superviviente | 0 |
| `services/partes-front/infrastructure/database/parte_repository.py:4315` | logico | superviviente | 0 |
| `services/partes-front/infrastructure/database/parte_repository.py:4344` | booleano | timeout | timeout |
| `services/partes-front/infrastructure/database/parte_repository.py:4412` | comparacion | superviviente | 0 |
| `services/partes-front/infrastructure/database/parte_repository.py:4449` | veracidad | superviviente | 0 |
| `services/partes-front/infrastructure/database/parte_repository.py:4478` | veracidad | superviviente | 0 |
| `services/partes-front/interface_adapters/web/app.py:4282` | booleano | superviviente | 0 |
| `services/partes-persistencia/application/services/juntar_lineas.py:213` | veracidad | superviviente | 0 |
| `services/partes-persistencia/application/services/recurso_conciliador.py:596` | veracidad | superviviente | 0 |
| `services/partes-persistencia/application/services/recurso_conciliador.py:598` | entero | superviviente | 0 |
| `services/partes-persistencia/application/services/recurso_conciliador.py:599` | entero | superviviente | 0 |
| `services/partes-persistencia/application/services/recurso_conciliador.py:698` | veracidad | superviviente | 0 |
| `services/partes-persistencia/infrastructure/database/entrada_junta.py:44` | veracidad | superviviente | 0 |
| `services/partes-persistencia/infrastructure/database/sqlalchemy_parte_repository.py:171` | booleano | superviviente | 0 |
| `services/partes-persistencia/infrastructure/database/sqlalchemy_parte_repository.py:751` | ternario | superviviente | 0 |
| `services/partes-persistencia/infrastructure/database/sqlalchemy_parte_repository.py:766` | not | timeout | timeout |
| `services/partes-persistencia/interface_adapters/workers/despacho.py:62` | booleano | superviviente | 0 |
| `services/partes-persistencia/interface_adapters/workers/despacho.py:139` | veracidad | superviviente | 0 |

## Timeouts

Estos agotaron el reloj **también al repasarlos en serie**, uno a uno y sin nadie compitiendo por la máquina: la contención ya no los explica. Míralos como un cuelgue de verdad, no como ruido.

- `services/partes-front/infrastructure/database/parte_repository.py:4344` [booleano] cambio = False -> cambio = True
- `services/partes-persistencia/infrastructure/database/sqlalchemy_parte_repository.py:766` [not] if not fuera: -> if fuera:

#### Análisis de los timeouts (implementer, 2026-12-10)

> Los dos son **bucles infinitos**, es decir, mutantes detectados (la suite no termina), no huecos:
> - `parte_repository.py:4344`: es la primera línea del cuerpo de `while cambio:` en `_juntas_ligadas`.
>   Con `cambio = True` la condición del `while` ya no puede volverse falsa: cada deshacer gira para
>   siempre, haya juntas o no.
> - `sqlalchemy_parte_repository.py:766`: `while True:` de `_confirmar_juntas` sale solo por ese
>   `return`. Con `if fuera:`, en el caso normal (`fuera` vacío) no retorna, el `for` sobre `fuera` no
>   hace nada y el bucle repite el mismo estado sin fin. Toda pasada con alguna junta se cuelga.
> Comprobado a mano en la copia (`timeout 90` sobre un solo test, que sin mutante tarda menos de un
> segundo): `test_f089_r20_deshacer_la_partida_separa_y_restaura` con el primero y
> `test_f089_r15_una_entrada_por_parte_con_el_estado_previo` con el segundo, los dos con **exit 124**
> (cortados por el reloj). Copia restaurada después.

## Ficheros sin mutantes

Cada uno tiene líneas en alcance y el generador no ha sacado de ellas ni un mutante: la campaña no las ha juzgado. Declara por qué no hay nada que mutar (solo declaraciones, cadenas, imports) o qué test de la fase RED cubre el cambio. El reviewer hace la prueba de control (`generar_mutantes` sin exclusión de alcance) y ninguna declaración puede quedarse en `PENDIENTE` al cerrar la feature.

### `services/partes-front/infrastructure/database/orm_models.py` — 7 líneas en alcance, 0 mutantes

#### Declaración (implementer, 2026-12-10)

> Las 7 líneas son el docstring de `UndoLogOrm` (sv3 también escribe `juntar_lineas`): nada que mutar.
> La copia gemela (sv3) es idéntica byte a byte, y lo vigila `tests/test_f010_orm_models_gemelos.py`
> (`test_f010_r1_las_dos_copias_son_byte_identicas`).

### `services/partes-front/infrastructure/persistencia/recalculo_publisher.py` — 13 líneas en alcance, 0 mutantes

#### Declaración (implementer, 2026-12-10)

> 4 líneas de comentario y 9 constantes de texto (`MOTIVO_*`), sin operador que mutar. Las fija el
> contrato de la raíz `tests/test_f042_contrato_recalculo.py` (`test_f089_r29_motivos_nuevos_y_sv3_los_acepta`,
> `test_f089_r28_ningun_motivo_de_barrido`) y cada ruta de `test_f089_rutas.py` comprueba su motivo.

### `services/partes-persistencia/application/pipelines/persist_parte_pipeline.py` — 4 líneas en alcance, 0 mutantes

#### Declaración (implementer, 2026-12-10)

> Un import y una llamada a `clave_partida(...)` con un comentario: sin operador ni condición. Lo
> cubre `test_f089_r2_la_ingesta_usa_la_misma_clave_partida` (`test_f089_planificar.py`), RED en T1.

### `services/partes-persistencia/application/services/pareja_extra.py` — 4 líneas en alcance, 0 mutantes

#### Declaración (implementer, 2026-12-10)

> Tres líneas de docstring y la declaración `aplicando: frozenset = frozenset()` de `LecturaPasada`:
> nada que mutar. La cubren `test_f089_r7_leer_pasada_trae_lo_que_esta_aplicando` y
> `test_f089_r7_dia_aplicando_no_se_junta_en_la_pasada` (`test_f089_pasada.py`).

### `services/partes-persistencia/infrastructure/database/orm_models.py` — 7 líneas en alcance, 0 mutantes

#### Declaración (implementer, 2026-12-10)

> El mismo docstring de `UndoLogOrm` que la copia de sv4 (gemelas byte a byte,
> `test_f010_orm_models_gemelos.py`): nada que mutar.

### `services/partes-persistencia/interface_adapters/api/app.py` — 2 líneas en alcance, 0 mutantes

#### Declaración (implementer, 2026-12-10)

> Un comentario y el argumento `juntar_guardadas=settings.juntar_guardadas` del cableado: sin
> operador. Lo cubren `test_f089_r13_interruptor_encendido_por_defecto` y
> `test_f089_r13_interruptor_apagado_llega_al_conciliador` (`test_f089_pasada.py`).


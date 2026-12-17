<!-- progress/impl_F-095.md -->
# F-095 · Informe del implementer (`critico`, sin spec)

## Qué cambió

- **Desempate por oficio (D1 b).** `match_partida` gana un término `especifico` en su clave,
  detrás de «rol exacto»: vale 1 si un token de la categoría que NO es un rango genérico casa con
  el rol de la hoja. «OFIC.1ª GRUISTA» casa ahora con GRUISTA, se escriban los códigos `CI.1.9`/
  `CI.1.10` o `CI.01.09`/`CI.01.10`. Los genéricos, en la constante cerrada
  `GENERICOS = ("oficial", "peon", "ayudante", "operario")`, comparados con `_token_en` («ofic»,
  «peón» y «peones» cuentan). Solo decide entre hojas ya empatadas en puntuación y rol exacto: no
  crea casados ni cambia la puntuación ni el método.
- **Las dos copias (D2 a).** `partida_matcher.py` de sv4 es la misma, byte a byte. El test
  `tests/test_f095_partida_matcher_gemelos.py` lo vigila y `CLAUDE.md` añade el fichero a la lista
  cerrada de duplicados.
- **Congeladas (D3 a).** `PartidaConciliador.casar` (sv3) deja fuera las líneas `congelada` en todos
  los pasos (código leído, categoría y obra agrupada), igual que las `manual`.
- **Lista de equivalentes: no se añade.** Ningún caso medido (ver «Equivalentes»).

Servicios: sv3 (matcher y conciliador) y sv4 (solo la copia del matcher, que usa el alta manual de
líneas). Ni sv1, sv2 ni sv5. No cruza la frontera del proyecto: no cambia lo que se expone ni lo que
se consume, así que `azure-apps/partes.md` no se toca.

## Ficheros

- `services/partes-persistencia/application/services/partida_matcher.py`: `GENERICOS`,
  `_especifico` y la clave de cinco términos; docstring con la regla y el aviso de gemelo.
- `services/partes-front/application/services/partida_matcher.py`: copia idéntica.
- `services/partes-persistencia/application/services/partida_conciliador.py`: `if r.get("congelada"):
  continue` en `casar`; docstrings.
- `services/partes-persistencia/tests/test_f095_desempate_oficio.py` (nuevo, 30 tests) y su copia
  `services/partes-front/tests/test_f095_desempate_oficio.py` (sv4, añadida tras la mutación).
- `services/partes-persistencia/tests/test_f095_congeladas.py` (nuevo, 11 tests).
- `tests/test_f095_partida_matcher_gemelos.py` (nuevo, 7 tests).
- `services/partes-persistencia/tests/test_f092_partida_normalizada.py`: dos tests de R9 adaptados.
- `CLAUDE.md` (lista cerrada), `docs/ARCHITECTURE.md` (semántica 26 y una frase en la 25),
  `progress/current.md`.

Commits: `d35f58d0` T1 (desempate sv3), `ebd5cea3` T2 (congeladas), `9fcd9135` T3 (sv4, gemelo y
`CLAUDE.md`), `bc350278` T4 (ARCHITECTURE y progreso), `384645f6` (borrador del informe) y T5 (mutación: tests
nuevos, análisis y este informe).
El orden difiere del encargo (equivalentes antes que la copia): la copia de sv4 se hizo cuando ya
estaba medido que no había equivalentes, para copiar una sola vez.

## Decisiones

- **Dónde va `especifico`**: detrás de `exacto` y delante de `rol_score`, como pidió el líder. Así
  «OFICIAL» (exacto con la hoja OFICIAL) no cambia, y entre una hoja con más puntuación de rol y
  otra específica gana la específica solo si ya empatan en puntuación.
- **Qué rol mira**: el de la hoja hasta el paréntesis (`_rol_texto`), el mismo que `_score_rol`. El
  nombre entre paréntesis no hace específica a una hoja.
- **Empate en 1,00 (rol + nombre en las dos hojas)**: también decide el oficio. El método sigue
  siendo `auto_nombre` (test `test_f095_r1_con_nombre_en_las_dos_gana_el_oficio`).
- **Congeladas antes que obra agrupada**: el salto va delante de la regla R20 de F-072. Una
  congelada de una obra agrupada tampoco se pone en blanco: «en ningún paso».
- **`_match_codigo_leido` conserva `congelada`** (F-092 R9) y `casar` se lo sigue pasando, aunque ya
  nunca llega `True` desde `casar`. Se deja como salvaguarda de la función, que F-092 prueba por
  separado; quitarlo era tocar F-092 sin necesidad. Lo anota un comentario.
- **Qué cuenta como congelada no cambia**: `fetch_registros_para_partida` sigue con
  `esta_congelado(sigrid_estado, approved)`. El gemelo de congelación (`recurso_conciliador.py` y
  `tests/test_f024_borrado_no_congela_gemelos.py`) no se toca y sigue en verde.

## F-092 R9 y los dos tests adaptados

R9 dice: «una congelada solo acepta del paso 2 la partida que ya tiene; una registrada y `sin` sigue
`sin`». D3 a es más estricto: `casar` ya no devuelve update para la congelada, y la línea se queda
con lo que tiene. El resultado que piden los tests es el mismo; cambia la forma de comprobarlo:

- `test_f092_r9_registrada_y_sin_sigue_sin` y `test_f092_r9_congelada_casada_por_forma_conserva`
  esperaban `[u] = casar(...)`; ahora esperan `casar(...) == []`.
- El de punta a punta (`test_f092_r9_r10_repositorio_y_conciliador_de_punta_a_punta`) pasa sin
  cambios: lee la base tras `conciliar_todos`.
- La frase de R9 «si no, queda como la deja la búsqueda de hoy» (que podía dejar en blanco una
  congelada con partida) ya no aplica: es lo que D3 a pide quitar. **No lo trato como conflicto**,
  porque lo decidió el humano en la PARADA 1, pero lo dejo escrito por si el líder quiere anotarlo en
  la spec de F-092.

## Juntar líneas (F-080, F-089)

`_juntar_lineas_safely` llama a `casar` con registros sin la clave `congelada`, así que siguen
casándose como antes (test `test_f095_r4_sin_clave_congelada_se_casa_como_siempre`). Las suites de
F-080 (`test_f080_juntar_lineas.py`) y F-089 (`test_f089_despacho.py`, `test_f089_pasada.py`,
`test_f089_planificar.py`) pasan sin cambios: 134 tests de F-089 y los de F-080 dentro de los 157
de la tanda de conciliación.

## Equivalentes de oficio: ninguno medido

Medido el 2026-12-14 sobre la base `partes` (solo SELECT, partes activos, fuera de la papelera:
3.922 líneas) y las hojas CI activas y sin hijas del datamart (`stg.partidas`, carga 2026-12-14
00:38 UTC, 1.663 hojas de 22 obras):

- **Categorías vivas**: solo siete: CAPATAZ, ENCARGADO DE OBRA, OFIC.1ª GRUISTA, OFIC. 1ª ALBAÑIL,
  OFIC.2ª ALBAÑIL, AYTE. ALBAÑIL y OFICIAL (más «OF. ALBAÑIL» en 2 líneas y 3 vacías).
- **Líneas `sin` sin código leído** (903): todas son de albañil o vacías, y **todas están en obras
  sin ninguna hoja CI** en el datamart (0678, 0692, 0697, 0704, 0713, 0720, 0721, 0724 y 0730 con
  otro `obra_ide`: la obra gemela de otra empresa, F-094). La única con hojas (0721) es una línea
  con la categoría vacía. Ningún sinónimo la casaría.
- **Líneas `auto_categoria`** (1.986): cada categoría casa con la hoja de su misma palabra (CAPATAZ,
  ENCARGADO, GRUISTA) o, la de albañil, con OFICIAL porque ninguna obra tiene una hoja de albañil
  (la 0699 tiene «AYUDAS ALBAÑILERIA», que es un concepto de coste distinto, no el oficio). Las
  únicas mal casadas son las 26 «OFIC.1ª GRUISTA» de la 0730, que resuelve el desempate.
- **GRUERO**: no aparece ni en categorías ni en roles de hojas.
- **Correcciones manuales** (71 `manual`): todas a la hoja de la misma palabra que la categoría o
  fuera de CI; ninguna revela un sinónimo.

Por eso no se añade la estructura: una lista vacía sería código sin uso y sin test con sentido. Si
aparece un caso, se añade con su medida (es un diccionario de una línea antes de `_content_tokens`).

## Medida final (D4 a, solo lectura)

Mismo volcado. El casado viejo (copia del `partida_matcher.py` de `dev`) reproduce lo guardado en
**2.556 de 2.556** líneas `auto_*`/`sin` sin código leído, así que las hojas del datamart sirven. El
nuevo cambia **26 líneas y ninguna más**, todas de la 0730 (obra_ide 2872024), «OFIC.1ª GRUISTA»,
`auto_categoria`, de CI.01.09 (OFICIAL) a CI.01.10 (GRUISTA):

- **13 congeladas (`registrado`), que NO cambian** por D3 a: 24454, 24455, 24458, 24459,
  25086–25092, 25732 y 26241.
- **13 libres, que sí cambian** en la siguiente conciliación: 11 `omitido` (25528–25530,
  25730, 25731, 26106–26108, 26237–26239), 1 `borrado_sigrid` (26109) y 1 sin estado (26242).
- Equivalentes: 0 líneas (no hay lista).

D3 a no cambia nada más hoy: la conciliación corre en cada ingesta, así que lo guardado ya es lo que
`casar` da (lo confirma el 2.556/2.556 en el paso por categoría). El paso de código leído no se ha
medido línea a línea (haría falta volcar también las hojas CD); por la misma razón no debería cambiar
nada guardado, solo evitar cambios futuros. Ninguna operación sobre datos.

## Propuestas para el humano (fuera de F-095)

- `text_match.py` y `partida_catalog.py` también son byte-idénticos en sv3 y sv4 y tampoco están en
  la lista cerrada ni vigilados. `partida_matcher.py` depende de los dos: si divergieran, el gemelo
  de F-095 seguiría verde y el casado podría dar distinto. Propuesta: añadirlos a la lista con su
  test, por decisión expresa.

## Pendiente

- Verificación MANUAL M1 (review 1): tras desplegar sv3 y una ingesta, las 13 libres de la 0730 en
  CI.01.10 y las 13 registradas en CI.01.09. El SELECT exacto, en `progress/current.md`. sv4 no necesita prueba manual (el alta manual usa el mismo matcher, cubierto por el
  gemelo).
- Nada en `azure-apps` ni en `arnes-base` (cambio propio del proyecto).

## Review 1 (CHANGES_REQUESTED, 2026-12-17)

- Test nuevo en las dos copias, `test_f095_r1_empate_entre_dos_genericas_gana_la_primera`: dos hojas
  OFICIAL empatadas siguen resolviéndose por la primera. Cierra el mutante `:173` `else 0` → `else 1`
  (fuera de la muestra): con él, 2 fallos en sv3 y 2 en sv4; sin él, 30 passed. En
  `progress/mutacion_F-095.md`. Producción sin cambios.
- MANUAL M1 con su SELECT en `progress/current.md`.

## Fase RED

Comandos lanzados ANTES del código de cada tarea, desde `services/partes-persistencia` (T1, T2) y
desde la raíz (T3). Salida real filtrada a las líneas `E` y el resumen (`grep -E "^E  +|^FAILED|passed|failed"`); por el tope se quitan de T1 y T2 las líneas `FAILED` y las de detalle del diff (cada `E` es un fallo).

**T1 · desempate** — `python -m pytest tests/test_f095_desempate_oficio.py -q -p no:cacheprovider`

```
E       AssertionError: assert ('OFICIAL', '...tegoria', 0.9) == ('GRUISTA', '...tegoria', 0.9)
E       AssertionError: assert (9, 'auto_nombre', 1.0) == (10, 'auto_nombre', 1.0)
E       AssertionError: assert ('AYUDANTE', 'auto_categoria') == ('ENCOFRADOR'...to_categoria')
E       AssertionError: assert ('PEON', 'auto_categoria') == ('GRUISTA', 'auto_categoria')
E       AssertionError: assert ('PEONES', 'auto_categoria') == ('ENCOFRADOR'...to_categoria')
E       AssertionError: assert ('OPERARIO', 'auto_categoria') == ('GRUISTA', 'auto_categoria')
E       ImportError: cannot import name 'GENERICOS' from 'application.services.partida_matcher' (C:\Users\pgris\PycharmProjects\partes-wt-f095\services\partes-persistencia\application\services\partida_matcher.py)
7 failed, 20 passed in 0.54s
```

Una primera pasada daba además rojo «el nombre sigue ganando» por un fallo del test (nombres
ficticios de 3 letras, que `_hits_nombre` no cuenta); se corrigió el test antes de escribir código y
esta es la segunda pasada. Pasaban ya, como deben (no cambian): el orden `CI.1.x` (GRUISTA salía antes por casualidad), ALBAÑIL,
OFICIAL, CAPATAZ, ENCARGADO, PEON y «el nombre sigue ganando». Tras T1: `27 passed` (28 con el test añadido tras la mutación).

**T2 · congeladas** — `python -m pytest tests/test_f095_congeladas.py -q -p no:cacheprovider`

```
E       AssertionError: assert [{'registro_i...RUISTA', ...}] == []
E       AssertionError: assert [{'registro_i...RUISTA', ...}] == []
E       AssertionError: assert [{'registro_i...': None, ...}] == []
E       AssertionError: assert [{'registro_i...RUISTA', ...}] == []
E       AssertionError: assert [{'registro_i...': None, ...}] == []
E       AssertionError: assert [{'registro_i...': None, ...}] == []
E       AssertionError: assert ['CI.01.10', ...', 'CI.01.10'] == ['CI.01.10', ...', 'CI.01.10']
7 failed, 4 passed in 3.13s
```

El último es el de punta a punta: la línea `registrado` pasaba de CI.01.09 a CI.01.10 (el hallazgo de
la exploración). Tras T2: `11 passed`.

**T3 · gemelo** (con sv3 ya cambiado y sv4 sin copiar) —
`python -m pytest tests/test_f095_partida_matcher_gemelos.py -q -p no:cacheprovider`

```
E       AssertionError: partida_matcher.py de sv3 y sv4 han divergido: quien toque una copia cambia las dos en la misma feature (CLAUDE.md, F-095 D2)
E       AssertionError: assert (PartidaMatch(partida=PartidaNodo(ide=9, padide=None, cod='CI.01.09', res='OFICIAL', tex=None, tipdes=0, cosindide=None..., capitulo_cod=None, categoria='CI', es_hoja=Tr
FAILED tests/test_f095_partida_matcher_gemelos.py::test_f095_r3_las_dos_copias_son_byte_identicas
FAILED tests/test_f095_partida_matcher_gemelos.py::test_f095_r3_las_dos_copias_desempatan_igual[CI.01.09-CI.01.10-partes-front]
2 failed, 4 passed in 0.55s
```

Tras copiar: `6 passed` (7 con el de `CLAUDE.md`, añadido después).

## Evidencias

Números medidos el 2026-12-14 en esta copia, con la máquina compartida y muy cargada (otras
campañas y suites de otros proyectos a la vez: los tiempos no son comparables con otras features).

| Evidencia | Valor |
|---|---|
| Tests (`bash harness/init.sh`, sobre `384645f6` + la copia de sv4 aún sin commit) | raíz 2.638 passed, 50 skipped; sv1 81; sv2 622 (1 skipped); sv3 3.367 (2 skipped); sv4 4.605 (1 skipped); sv5 2.024 (1 skipped). 0 fallos |
| Tiempo de las suites | raíz 2.432 s (con cobertura), sv1 39 s, sv2 77 s, sv3 68 s, sv4 1.074 s, sv5 32 s |
| Cobertura de líneas cambiadas | `PUERTA COBERTURA: 100.0% de 18 líneas cambiadas cubiertas (18/18, umbral 90%)` |
| Mutación (`python -m harness.mutacion --feature F-095 --workers 3`) | 29 generados, 9 candidatos (uno por línea, campaña completa), **4 muertos, 5 supervivientes**, 0 timeouts, 5.262 s. Detalle en `progress/mutacion_F-095.md` |
| Supervivientes | 3 huecos reales en la copia de sv4 (`:125`, `:173`, `:177`): la suite de sv4 no tenía tests del desempate. Cerrados con la copia del test en sv4 y un test nuevo en las dos copias; **reproducidos a mano**: con cada mutación, 8, 1 y 1 fallos; sin ella, 28 passed. 2 **equivalentes** (`:146` en sv3 y sv4, valor inicial de `mejor_especifico` que la primera hoja siempre sobrescribe): **necesitan la aceptación del humano** (rigor `critico`) |
| Capa e2e | `CAPA E2E: N/A (ningún servicio declara el bloque e2e)` |

La campaña no se ha repetido con `--incremental` tras los tests nuevos: el de sv4 tarda ~1.400 s de
línea base por worker con la máquina así, y la reproducción a mano ya demuestra que los tres mueren.
Si el líder quiere el número de la campaña, `python -m harness.mutacion --feature F-095 --incremental`.

`bash harness/init.sh` final sobre `12256b1f` (2026-12-17): **ENTORNO LISTO**, código 0. Raíz
2.638 passed, 50 skipped (3.658 s); sv1–sv5 en verde (caché: verde del 2026-12-14 sobre el mismo
código); `PUERTA COBERTURA` 100 % (18/18), `PUERTA TAMAÑO` 212/220, carril y e2e N/A. Este párrafo
es el único cambio posterior (solo el informe).

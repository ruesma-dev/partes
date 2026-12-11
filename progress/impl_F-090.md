<!-- progress/impl_F-090.md -->
# F-090 · Informe del implementer (`critico`, sin spec)

## Qué cambió

Un trabajador sin fila de Sesame tiene ahora como no laborables 2026-01-02, 2026-01-05,
2026-04-02, 2026-11-02 y 2026-12-07: sus horas ordinarias de esos días pasan a extra. El 24 y el 31
de diciembre siguen laborables. Quien tiene fila de Sesame sigue con la suya. En el contraste,
`FALTAN DEL RESPALDO` solo salta si a un calendario le falta un festivo nacional.

Solo se toca sv3 (`services/partes-persistencia`): es quien reparte ordinaria/extra con el respaldo.

## Hallazgo: el JSON no estaba en git

`config/calendario_laboral.json` estaba ignorado por la regla `*.json` del `.gitignore` de sv3. Nunca
tuvo commit y solo existía en la copia principal. Consecuencias:

- La imagen de sv3 se construye con los ficheros de la carpeta (`build_images_partes.ps1`, robocopy).
  Desde otra copia salía sin el JSON, solo con los nacionales y un WARNING.
- El cambio no se podía entregar en la rama. Por eso entra en git con una excepción de una línea
  (`!config/calendario_laboral.json`), que los `acceptance` («el JSON versionado») ya daban por hecha.
  T1 lo mete tal cual estaba y T2 lo cambia, para que el diff se lea.
- **Al fusionar en `dev` desde la copia principal**, el fichero viejo sigue allí sin seguimiento. Git
  sobrescribe los ficheros ignorados, pero hay que comprobar tras el merge que el JSON trae el
  2026-12-07, y antes de desplegar también.

## Ficheros

- `.gitignore` de sv3: la excepción.
- `config/calendario_laboral.json`: los cinco días, fuera el 2026-02-28 y `_comentario` nuevo
  (respaldo de quien no está en Sesame, criterio de los tres calendarios, ponerlo al día para 2027).
- `infrastructure/calendario/json_calendario_laboral.py`: método `es_nacional(fecha_iso)`.
- `contrastar_festivos_sesame.py`: la puerta usa `es_nacional`; docstrings y pie del informe.
- `tests/test_f090_respaldo_festivos.py`: nuevo, 21 tests.
- `tests/test_f032_campana.py`: una expectativa (ver «Decisiones»).
- `progress/current.md`.

## Decisiones

- **Puerta**: `any(respaldo.es_nacional(f) for f in solo_respaldo)`. Se pregunta «¿es nacional?» y no
  «¿está en el JSON?» porque es igual de pequeño y un nacional repetido en `festivos` no se salta la
  puerta (hay test). Las columnas no cambian. Coste aceptado: si un día a Madrid, Sevilla o Tomares
  le falta uno de los cinco, se ve en «Solo respaldo» pero no bloquea.
- **Documentos sin tocar**: `docs/ARCHITECTURE.md` (semántica 23) e `infra/README_partes.md` siguen
  siendo ciertos. `azure-apps/partes.md` tampoco cambia: no cambia lo que se expone o consume.
- **Tests existentes**: ninguno dependía del 2026-02-28 (además es sábado). Se ajusta uno por la puerta
  nueva: `test_f032_r30_la_consola_resume_cada_calendario` (`test_f032_campana.py`). Su calendario
  «cal-sin» solo carece del 2026-03-19, un día añadido en el JSON de prueba, y esperaba la marca; ya
  no la lleva. Lo cazó la primera pasada de `init.sh` (en rojo, 1 fallo); era el único de sv3.

## Efecto que conviene conocer

La regla del último laborable de la semana también usa el calendario. Para un trabajador **sin fila**
y con candef 9 (42 h semanales), el 2025-12-31 y el 2026-04-01 pasan a ser el último laborable de su
semana y su jornada baja de 9 h a 6 h: lo que pase de 6 h va a extra. Con candef 8 no cambia. Es la
regla de F-015 funcionando, la misma que con un calendario de Sesame. Comprobado con `jornada_dia`
sobre todo 2026: no cambia ningún otro día aparte de los cinco. Los datos de producción que se
midieron el 2026-12-11 (dos líneas) cubrían los cinco días, no estos dos.

## Tests por `acceptance`

| `acceptance` | Tests (`test_f090_…`) |
|---|---|
| 1 · los cinco no laborables; 24 y 31-dic laborables | `a1_los_dias_comunes_no_son_laborables` (×5), `a1_nochebuena_y_nochevieja_siguen_laborables` (×2), `a1_el_json_solo_anade_los_dias_comunes` |
| 2 · manda la fila de Sesame | `a2_la_fila_de_sesame_manda_sobre_el_respaldo`, `a2_la_fila_de_sesame_marca_lo_que_el_respaldo_no` |
| 3 · 8 h del 7-dic sin fila, enteras a extra | `a3_sin_fila_las_8_h_del_puente_pasan_a_extra` (`RecursoConciliador` + repositorio real en SQLite) |
| 4 · la puerta | `a4_un_dia_anadido_del_json_no_bloquea`, `a4_un_nacional_que_falta_sigue_bloqueando` (×7), `a4_un_nacional_repetido_en_el_json_sigue_bloqueando`, `a4_el_informe_solo_marca_el_calendario_sin_nacional` |

## Fase RED

Desde `services/partes-persistencia`:
`python -m pytest tests/test_f090_respaldo_festivos.py -q --tb=line -p no:cacheprovider`

**RED 1**, con el JSON antiguo (el de T1) y el código sin tocar (recortada a lo esencial):

```
FFFFF..F..FF........F                                                    [100%]
E   AssertionError: assert False is True
     +  where False = es_no_laborable('2026-12-07')
E   AssertionError: assert ['2026-02-28'] == ['2026-01-02'... '2026-12-07']
E   AssertionError: assert [('normal', 8.0)] == [('normal', 0...'extra', 8.0)]
      At index 0 diff: ('normal', 8.0) != ('normal', 0.0)
      Right contains one more item: ('extra', 8.0)
FAILED ...::test_f090_a1_los_dias_comunes_no_son_laborables[2026-01-02]  (y los otros cuatro días)
FAILED ...::test_f090_a1_el_json_solo_anade_los_dias_comunes
FAILED ...::test_f090_a3_sin_fila_las_8_h_del_puente_pasan_a_extra
FAILED ...::test_f090_a4_un_dia_anadido_del_json_no_bloquea
FAILED ...::test_f090_a4_el_informe_solo_marca_el_calendario_sin_nacional
9 failed, 12 passed in 46.19s
```

**RED 2**, con el JSON nuevo y la puerta sin tocar: el bloqueo falso que se quería evitar.

```
...........F........F                                                    [100%]
E   assert True is False
E   assert [True, True] == [False, True]
FAILED ...::test_f090_a4_un_dia_anadido_del_json_no_bloquea
FAILED ...::test_f090_a4_el_informe_solo_marca_el_calendario_sin_nacional
2 failed, 19 passed in 3.08s
```

Los de `a2`, 24/31-dic y «un nacional que falta» pasan desde el principio: fijan lo que NO cambia.

**GREEN**, con `test_f032_contraste.py` y `test_f077_contraste.py`: `64 passed in 6.36s`.


## Resultado de `bash harness/init.sh`

Primera pasada, en rojo: 1 fallo en sv3, el test de F-032 descrito en «Decisiones». Segunda, tras
ajustarlo: **verde**, código 0, con este informe presente:

```
[OK] pytest en verde (con medición de cobertura)          2565 passed, 50 skipped in 1910.21s
[OK] servicio sv3-persistencia: pytest en verde           3164 passed, 2 skipped in 83.75s
[OK] sv1, sv2, sv4 y sv5: en verde (caché de la primera pasada; no han cambiado)
[OK] PUERTA COBERTURA: 100.0% de 3 líneas cambiadas cubiertas (3/3, umbral 90%, nivel critico)
[OK] PUERTA TAMAÑO: F-090 dentro de los topes (impl 106/220)
[OK] CAPA E2E: N/A (ningún servicio declara el bloque e2e)
ENTORNO LISTO. Puedes trabajar.
```

Después de esa pasada solo se han añadido a este informe las secciones que siguen a «Fase RED».

## Evidencias

| Evidencia | Valor |
|---|---|
| Tests ejecutados | sv3: 3164 en verde, 2 omitidos; raíz: 2565 en verde, 50 omitidos; nuevos de F-090: 21 |
| Cobertura de las líneas cambiadas | 100 % (3/3) |
| Mutantes generados y supervivientes | sin medir: la campaña la lanza el líder tras el APPROVED |
| Tiempo de la suite | sv3: 83,75 s; raíz: 1910 s |
| Capa e2e | N/A (ningún servicio la declara) |

## Pendiente

- Campaña de mutación y su análisis (líder). Las líneas cambiadas son tres: el JSON no se muta.
- Review.
- MANUAL (humano), tras fusionar y antes de desplegar, en la carpeta desde la que se despliega:
  `git ls-files --error-unmatch services/partes-persistencia/config/calendario_laboral.json` y
  `git grep -n 2026-12-07 -- services/partes-persistencia/config/calendario_laboral.json`.
- MANUAL (humano): desplegar sv3 (`infra/redeploy_partes.ps1 -Solo sv3`). Las líneas 26811 y 26812
  no cambian al desplegar, sino en la siguiente pasada de conciliación (al entrar un parte), y solo
  si siguen sin registrar ni aprobar. Comprobar entonces en el portal que sus 16 h son extra.
- Fuera de alcance, sin tocar: sv4, sv5, días de 2027 y lo ya registrado en Sigrid. El R30 de la spec
  de F-032 sigue describiendo la puerta antigua («algún festivo del JSON»); no se ha enmendado.

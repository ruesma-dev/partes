# F-080 · Informe del implementer (`estandar`; empezó en `express`)

## Hecho
En la ingesta, sv3 junta ahora en una sola línea las del mismo recurso, tipo de hora, código de hora y
**misma partida**. Fecha y obra ya son comunes porque pertenecen al mismo documento. El paso corre en memoria
justo después de `_match` y antes de guardar (diseño A del estudio). Cuentan como misma partida:
- las casadas a la misma (`ide`);
- las que quedan `sin` con la misma partida leída según `norm_cod`, incluido el caso de que ninguna tenga
  partida leída;
- con entrada F-072, todas las del parte (llevan la partida de la entrada).

Dos partidas distintas siguen siendo dos líneas, también en una obra sin presupuesto: el caso Porsan queda en
dos líneas. Del grupo se conserva la primera línea (menor `line_index`, en su sitio), con `horas` y
`horas_extra_leidas` sumadas. Esta última pasa a None si la suma da 0.

No se junta en estos casos:
- incidencias;
- línea sin recurso o sin código de hora casados;
- horas None;
- parte sin obra casada;
- parte sin conciliador (o sin `casar`);
- presupuesto ilegible (Sigrid falla y `casar` no devuelve la línea);
- suma 0.

Cualquier excepción se registra con un WARNING y las líneas quedan como venían.

## Ficheros
- `services/partes-persistencia/application/services/partida_conciliador.py`: se extrae `casar(registros)`
  de `conciliar_todos` sin cambiar su comportamiento. `casados` se cuenta ahora por `partida_ide` no nulo, que
  es equivalente.
- `services/partes-persistencia/application/services/juntar_lineas.py` (nuevo): función pura `juntar`.
- `services/partes-persistencia/application/pipelines/persist_parte_pipeline.py`: `_juntar_lineas_safely` y
  su llamada tras `_match`.
- `services/partes-persistencia/tests/test_f080_juntar_lineas.py` (nuevo, 19 tests).

Commits: 1593251 (tests en RED), bdf91de (`casar`), df0575c (juntar).

## Tests por `acceptance`
- A1, se juntan:
  - `test_f080_a1_misma_partida_leida_equivalente_se_juntan` (01.01 / 1-1);
  - `..._sin_partida_leida_en_ninguna_se_juntan`;
  - `..._misma_leida_no_encontrada_se_juntan`;
  - `..._casadas_a_la_misma_partida_por_prefijo`;
  - `..._suma_horas_extra_leidas_y_extras_negativas` (−1 −1 ⇒ −2);
  - `..._entrada_f072_se_juntan`;
  - `test_f080_conserva_la_primera_y_el_orden`.
- A2, no se juntan:
  - `test_f080_a2_porsan_sin_presupuesto_dos_partidas_dos_lineas` (01-01/01-02, normales y extras: 4 líneas);
  - `..._partidas_casadas_distintas_no`;
  - `..._una_con_partida_otra_sin_no`;
  - `..._distinto_tipo_hora_no`;
  - recurso distinto, incidencias, sin obra, presupuesto ilegible, sin conciliador, suma 0 y horas None.
- Guarda del refactor: `test_f080_casar_igual_que_conciliar_todos`. `test_f072_conciliacion.py` sigue en
  verde.

## Fase RED
Comando: `python -m pytest tests/test_f080_juntar_lineas.py -q`, lanzado en `services/partes-persistencia`
antes de escribir el código.
```
19 failed in 1.05s
      1 E       AttributeError: 'PartidaConciliador' object has no attribute 'casar'
     18 E       AttributeError: 'PersistPartePipeline' object has no attribute '_juntar_lineas_safely'
```
Después del código: `19 passed in 0.31s`.

## Salida de `init.sh`
Pasada `express` (antes del ciclo 1). Termina con `ENTORNO LISTO. Puedes trabajar.` Resultados de las suites:
- sv3: 3008 passed, 2 skipped;
- sv4: 4462 passed, 1 skipped (10:35);
- sv5: 2024 passed, 1 skipped.

Líneas de puerta:
- `PUERTA CARRIL: F-080 dentro de los límites (3/3 ficheros, 115/150 líneas; sin rutas sensibles declaradas)`
- `PUERTA COBERTURA: 96.2% de 53 líneas cambiadas cubiertas (51/53, umbral 80% (global), nivel express)`
- `CAPA E2E: N/A`

## Pendiente
- `docs/ARCHITECTURE.md`: documentado en el ciclo 2 (O7, ver abajo).
- Efectos visibles:
  - el portal enseñará una línea donde antes salían dos en los partes nuevos con la misma partida;
  - las líneas absorbidas pierden su `line_index`, su leída y su categoría, aunque el original sigue en
    `raw_extraction_json`.
- Recurso distinto: el test usa a BEA (empresa 28) en una obra de la empresa 1, así que puede no casar recurso.
  Cubre el «no» igualmente, pero ese caso lo cubre mejor la clave `reside`.
- `azure-apps`: N/A, no cruza la frontera del proyecto.

## Ciclo 1 (estandar)
El líder sube F-080 a `estandar` tras el CHANGES_REQUESTED de la pasada `express` (solo PUERTA TAMAÑO). Commit `734cf68`.
- **O1** (`juntar_lineas.py`): `juntar` calcula primero todos los grupos (total y extra de cada uno) en una lista
  `cambios` y solo después muta las líneas que quedan. Un fallo a medias ya no deja una línea sumada sin quitar sus
  absorbidas. El comportamiento no cambia: los 28 tests de `-k "f080 or f072_conciliacion"` en sv3 pasan.
- **O3** (`partida_conciliador.py`): `_norm_cod` pasa a llamarse `norm_cod` (público). Es la misma función, renombrada,
  sin duplicar lógica; el conciliador y `persist_parte_pipeline.py` usan ese nombre. Ningún test importaba el privado.
- **O2**: no se toca; lo decide el humano.

Salida real de `bash harness/init.sh` (tras el commit del código, antes de este apartado):
- sv3: `3008 passed, 2 skipped in 36.09s`; raíz: `2555 passed, 50 skipped`; sv1, sv2, sv4 y sv5 en verde por caché.
- `[OK] PUERTA COBERTURA: 96.6% de 59 líneas cambiadas cubiertas (57/59, umbral 80% (global), nivel estandar)`
- `[OK] PUERTA TAMAÑO: F-080 dentro de los topes (impl 86/220, review 57/140)`
- `[OK] PUERTA CARRIL: N/A (F-080 es de nivel estandar: no declara límites)`; `[OK] CAPA E2E: N/A`
- `ENTORNO LISTO. Puedes trabajar.`, sin ningún `[KO]`.
Tras escribir este apartado se repitió `init.sh` (solo cambia este informe, 103 líneas): `ENTORNO LISTO`, sin `[KO]`, con `PUERTA TAMAÑO` impl 103/220.

## Ciclo 2 (estandar, solo documentación)
- Informe: título a `estandar`, sección «Evidencias» y etiquetas de «Salida de `init.sh`» corregidas (4462 es sv4).
- **O7**: `docs/ARCHITECTURE.md` describe el paso nuevo en el flujo de ingesta de sv3 (commit 8bb4df3).
- Sin cambios de código de producción ni de tests.
- `bash harness/init.sh` tras escribir el informe: `ENTORNO LISTO. Puedes trabajar.`, sin `[KO]`;
  `[OK] PUERTA TAMAÑO: F-080 dentro de los topes (impl 118/220, review 133/140)`.

## Evidencias
| Evidencia | Valor real |
|---|---|
| Tests ejecutados | F-080: `19 passed in 0.37s`; sv3 completa: `3008 passed, 2 skipped` |
| Cobertura de líneas cambiadas | `96.6% de 59 líneas cambiadas cubiertas (57/59, umbral 80%, nivel estandar)` |
| Mutantes generados / supervivientes | Pendiente: campaña informativa del líder tras el APPROVED |
| Tiempo de la suite de sv3 | `39.51s` (pytest directo en `services/partes-persistencia`, ciclo 2; en `init.sh` sv3 salió por caché) |
| Capa e2e | N/A (`CAPA E2E: N/A (ningún servicio declara el bloque e2e)`) |

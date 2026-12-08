# F-080 · Informe del implementer (`express`)

## Hecho
En la ingesta, sv3 junta ahora en una sola línea las del mismo recurso, tipo de hora, código de hora y
**misma partida**. Fecha y obra ya son comunes porque pertenecen al mismo documento. El paso corre en memoria
justo después de `_match` y antes de guardar (diseño A del estudio). Cuentan como misma partida:
- las casadas a la misma (`ide`);
- las que quedan `sin` con la misma partida leída según `_norm_cod`, incluido el caso de que ninguna tenga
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
Termina con `ENTORNO LISTO. Puedes trabajar.` Resultados de las suites:
- 3008 passed, 2 skipped;
- sv3: 4462 passed, 1 skipped (10:35);
- 2024 passed, 1 skipped;
- sv5 en verde.

Líneas de puerta:
- `PUERTA CARRIL: F-080 dentro de los límites (3/3 ficheros, 115/150 líneas; sin rutas sensibles declaradas)`
- `PUERTA COBERTURA: 96.2% de 53 líneas cambiadas cubiertas (51/53, umbral 80% (global), nivel express)`
- `CAPA E2E: N/A`

## Pendiente
- `docs/ARCHITECTURE.md` no se documenta: sería el 4.º fichero del carril.
- Efectos visibles:
  - el portal enseñará una línea donde antes salían dos en los partes nuevos con la misma partida;
  - las líneas absorbidas pierden su `line_index`, su leída y su categoría, aunque el original sigue en
    `raw_extraction_json`.
- Recurso distinto: el test usa a BEA (empresa 28) en una obra de la empresa 1, así que puede no casar recurso.
  Cubre el «no» igualmente, pero ese caso lo cubre mejor la clave `reside`.
- `azure-apps`: N/A, no cruza la frontera del proyecto.

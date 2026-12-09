<!-- progress/impl_F-089.md -->
# F-089 · Informe del implementer (`critico`)

Rama `feature/F-089-juntar-lineas-tras-editar`, copia `partes-wt-f089`. Spec aprobada por el
humano el 2026-12-09 (DA1–DA7 «1ok», barrido quitado). Tareas T1–T17 y T21 hechas, un commit por
tarea (`F-089 Tn: …`); T18 (mutación) va en la pasada de campaña; T19–T20 (M1, M0) son MANUAL
del humano/líder y quedan abiertas.

## Qué cambió

**sv3 (`partes-persistencia`)**
- `application/services/juntar_lineas.py`: núcleo puro nuevo junto al `juntar` de F-080
  (`clave_partida`, `pendiente`, `trabajado`, `clave_guardada`, `PeticionJuntar`, `Junta`,
  `planificar_juntas`, `vista_juntada`). La ingesta de F-080 usa ahora `clave_partida` (R2).
- `infrastructure/database/entrada_junta.py` (nuevo): la fila `juntar_lineas` de `undo_log`, con
  el formato que fija `tests/fixtures/f089_entrada_junta.json` (raíz).
- `sqlalchemy_parte_repository.py`: `leer_pasada` trae los días `aplicando` (R7); `escribir_pasada`
  gana `juntas`/`actor`: paso 3 bis (replanifica sobre las filas bloqueadas y descarta la junta
  que no es idéntica, con WARNING, R10) y paso 5 bis (aplica, borra absorbidas, escribe la entrada,
  INFO por junta, R14, R15), todo en la transacción única de F-069. `ResumenEscritura` gana
  `juntas` y `absorbidas`.
- `recurso_conciliador.py`: `conciliar_todos(juntar=None)`; la junta va antes del casado y del
  reparto, sobre la vista juntada; si planificar o aplicar falla, WARNING y la pasada se repite sin
  juntar (R12). Interruptor `JUNTAR_GUARDADAS` (`settings.py`, `true` por defecto; R13), cableado
  en `api/app.py`.
- `recalculo_seguimiento.py`: `documentos_del_pedido(pedido)`. `workers/despacho.py`: la petición
  = parte del mensaje + partes del pedido sin terminar; fallo al leer ⇒ solo el del mensaje; sin
  `document_id` de texto ⇒ sin petición; la ingesta nunca junta lo guardado (R11, R28).
  `mensajes.py` no cambia.
- `orm_models.py` (gemelo): solo el docstring de `UndoLogOrm` (sv3 también escribe `undo_log`).

**sv4 (`partes-front`)**
- `recalculo_publisher.py`: nueve motivos nuevos (R29).
- `app.py`: `_pedir_recalculo_suelto` (DA3) y las peticiones de design §6 — suelto en partida,
  código de hora sin cambio de clase y `PATCH` de línea; seguido en obra, extra de la matriz y
  las dos de restaurar; compartido en «+ Nuevo». Todas responden `recalculo` (R16–R18).
  `undo_apply` suma `documentos_separados` al recálculo de la acción, pide `deshacer_edicion`
  en las ediciones que restauran líneas (R24) y `deshacer_junta` si solo hay separados (R23).
- `parte_repository.py`: `get_registro_documento`; `document_ids` en `crear_parte_manual`;
  `undo_last` toma la última entrada que no es junta, separa antes las juntas ligadas de la más
  nueva a la más vieja (R20), omite las no separables (R21) y devuelve `lineas_separadas` y
  `documentos_separados`; `list_undo`/`count_undo`/`remaining` sin juntas (R22).
- `static/app.js`: `avisoDeshacer(res)` (R25); `wireUndo` la usa. `node --check` OK.
- `orm_models.py` (gemelo): el mismo docstring; los dos siguen idénticos (R30).

**Raíz y documentación**: fixture `tests/fixtures/f089_entrada_junta.json`, contrato de motivos en
`tests/test_f042_contrato_recalculo.py`, sección F-089 en `docs/ARCHITECTURE.md`.

**Frontera (ecosistema)**: `azure-apps/partes.md` actualizado tras `git pull --rebase` (ya al día),
commit aparte **`838c2e1`** en `azure-apps`; ciclos 1 y 2: `f0bd9a8` y `555ef44`. **Sin push**.

## Decisiones y desviaciones (justificadas)

1. **`Junta.clave`**: campo extra en la `Junta` del diseño, para comprobar en el paso 3 bis que la
   junta replanificada es la misma (R10) sin recalcular la clave.
2. **R10 conservador**: además de «no idéntica», se descarta la junta si la pareja de algún
   miembro está en `cambiadas` (punto fijo); evita contar dos veces una extra reutilizada.
3. **R12** se implementa repitiendo el cálculo entero sin juntas tras `_reiniciar_pasada()`.
4. **Logs de R14**: el INFO por junta lo escribe el repositorio (solo juntas confirmadas); el
   resumen de la pasada, el conciliador (solo con petición).
5. **`get_registro_documento`** en vez de cambiar el retorno de `set_registro_partida` /
   `update_registro` (design §6 decía «el repositorio lo devuelve»): `test_f024_borrado_sigrid.py`
   fija `update_registro(...) is True`. Una lectura más por petición, sin tocar contratos.
6. **Juntas ligadas cerradas transitivamente** (R20): una junta ligada aporta su parte y sus líneas.
   Sin eso, la junta que absorbió a la superviviente de otra junta ligada no se separaba y la
   primera se omitía (test `dos_juntas_de_la_mas_nueva_a_la_mas_vieja`).
7. **«Sin partir» después del snapshot** (corregida en el ciclo 1, C-1): absorbidas Y
   supervivientes se normalizan (`horas` = `horas_orig` si lo hay, `horas_orig` = None,
   `extra_auto` = False) DESPUÉS de los snapshots de la acción. La superviviente vuelve antes a
   sus `horas`/`horas_orig` de la entrada, que ahora los guarda. El «límite conocido» que había
   aquí era falso: poner `horas_orig = None` antes del snapshot SÍ perdía las extras (en `dev` la
   base seguía partida y la pasada siguiente lo arreglaba). Ciclo 2 (C-3): salvo las que restaura
   un snapshot con marcas, que ya vienen como antes de la acción.
8. **R21 «congelada por su pareja»** en sv4 = algún miembro (extra automática o base ordinaria) con
   la clave de pareja `(document_id, line_index, empleado_line_no, fecha_int)` congelado por sí
   mismo; es la clave que sv4 ya usa en `_linea_celda`. Solo se borran sus `extra_auto`.
9. **Restaurar** pide recálculo solo si el repositorio devuelve `ok` (restaurar algo ya activo
   sigue dando `ok` como hoy y también pide). **`PATCH /api/partes/{id}/obra`** de un parte que
   no existe responde 200 hoy (el repositorio devuelve `False` y la ruta mira `None`): F-089 no
   lo cambia (fuera de alcance), solo no pide recálculo. Se anota como observación.
10. **R25**: no había aviso de éxito al deshacer. `avisoDeshacer` devuelve el de F-004 (R9) con
    « (se separan N líneas juntadas)» añadido, o «Deshecho (se separan N líneas juntadas).» si no
    hubo omitidas; vacío si no hay nada que avisar.
11. **Guardianes ajenos ajustados** (fijaban lo que F-089 cambia a propósito; revisados uno a
    uno en la pasada 1): f037 (5 claves de la fila), f069 (`ResumenEscritura` de 8 campos), f017
    (26 → 33 `_actor(request)`), f042 r8/r9 (R16/R24 y `avisoDeshacer`), f043 (R24, R23), f047
    (huella de `wireUndo`), f049 y f085 (motivos de F-089), f061 (R18) y f068 (R24). Cada uno
    conserva lo que guardaba y anota «Adaptado por F-089» con su requisito.
12. **Orden de commits**: T13 antes que T12 (esperaba su verificación); cada uno, su tarea.

## Fase RED (trazas reales, salida recortada)

Cada línea: comando (desde el servicio) → línea de error real → resumen real de pytest.
- T1 `python -m pytest tests/test_f089_planificar.py -q` (sv3) → `E   ImportError: cannot import
  name 'Junta' from 'application.services.juntar_lineas'` → `1 error in 0.37s`.
- T3 `python -m pytest tests/test_f089_pasada.py -q -k entrada` → `E   ImportError: cannot import
  name 'entrada_junta' from 'infrastructure.database' (unknown location)` → `1 error in 1.06s`.
- T5 `python -m pytest tests/test_f089_pasada.py -q` → `E       TypeError: RecursoConciliador.__init__()
  got an unexpected keyword argument 'juntar_guardadas'` → `28 failed, 11 passed in 6.78s`.
- T7 `python -m pytest tests/test_f089_despacho.py -q` → `E       AttributeError: 'SqlAlchemyRecalculoSeguimiento'
  object has no attribute 'documentos_del_pedido'` → `21 failed, 6 passed in 2.70s`.
- T9 `python -m pytest tests/test_f042_contrato_recalculo.py -q` (raíz) → `E       AttributeError: module
  'f042_contrato_sv4_recalculo_publisher' has no attribute 'MOTIVO_RESTAURAR_PAPELERA'` → `9 failed, 21 passed in 0.43s`.
- T9 `python -m pytest tests/test_f089_rutas.py -q` (sv4) → `FAILED tests/test_f089_rutas.py::test_f089_r16_partida_a_mano_pide_recalculo_suelto
  - KeyError: 'recalculo'` → `21 failed, 8 passed, 1 warning in 21.93s`.
- T11 `python -m pytest tests/test_f089_deshacer.py -q` → `E       AssertionError: assert (True and
  'juntar_lineas' == 'registro_partida'` → `22 failed, 1 passed, 1 warning in 9.20s`.
- T13 `python -m pytest tests/test_f089_deshacer_js.py -q` → `E       AssertionError: app.js no define
  avisoDeshacer` → `9 failed, 1 warning in 4.75s`.

Pasaban en RED a propósito (caracterización): sin petición, ingesta, `doc` no texto (T7); 404 y R19 (T9); R27 (T11).

## Ciclo 1 (review pasada 1: C-1, C-2, O3, O5)

- **C-1**: la entrada de junta guarda además `horas` y `horas_orig` de la superviviente (fixture,
  design §4/§7 con enmienda fechada, azure-apps **`f0bd9a8`**). `_separar_una` se los devuelve y
  `_sin_partir` la normaliza DESPUÉS de los snapshots. **C-2**: el INFO de separar lleva
  `accion=<action>`, sin `description` (test con caplog). **O3**: `RepositorioFake.escribir_pasada`
  admite `juntas` y `actor`. **O5**: `FOR UPDATE` de las líneas de los partes de la acción antes de
  leer las juntas. Commits `e2ab9c3` (RED), `3303c66` (C-1, C-2 y O5: mismo fichero), `e9d7340`
  (O3), `b7098df`, `81bdb86`.
- RED (`test_f089_deshacer.py -k "c1 or c2 or o5 or fixture"`): `assert 8.0 == 10.0` ×4, el nombre en
  el log, `no attribute '_sql_bloqueo_registros'`, `StopIteration` → `7 failed, 2 passed`. sv3
  (`-k "r15 or c1"`): `KeyError: 'horas'` → `5 failed, 10 passed`; O3: `TypeError: … unexpected
  keyword argument 'juntas'` → `1 failed`.

## Ciclo 2 (review pasada 2: C-3, C-4, C-5, O7)

- **C-3**: `undo_last` apunta las líneas restauradas por un snapshot CON marcas (`celda_edit`,
  `registro_clase`: `horas_orig`/`extra_auto`) y `_sin_partir` ya no las toca: ese snapshot es el
  estado de antes de la acción, coherente con su pareja. Así la extra automática que la celda
  materializó y sv3 juntó después vuelve automática (antes quedaba manual y sv3 la volvía a crear:
  extra duplicada). Design §7, enmienda fechada «ciclo 2, C-3» (`dd50522`).
- **Invariante en las nueve acciones** (`tests/test_f089_invariante_deshacer.py`, 39 tests):
  `registro_edit`, `registro_partida`, `registro_hora`, `registro_clase`, `celda_edit`, `empleado`,
  `parte_fecha`, `parte_obra` y `parte_recuperar`, cada una con la línea tocada de superviviente y
  de absorbida, con y sin extra automática en su pareja (36), más `celda_edit` sobre la extra
  automática materializada, de superviviente y de absorbida (2), y la reproducción del reviewer.
  `_juntar_como_sv3` simula la pasada de sv3: todos los grupos de la misma clave del parte en una
  entrada, las absorbidas pierden sus `extra_auto` y la superviviente reutiliza las suyas.
  Comprueba que, tras acción + junta + deshacer, cada línea viva no automática vuelve con su tipo,
  su incidencia y lo trabajado de antes (y con ello el reparto ordinaria / extra manual del parte),
  que ninguna automática vuelve manual (la duplicada) y que no aparece ninguna automática nueva.
  **Imposible**: en `registro_clase` la línea tocada no puede juntarse, porque se vacía de horas o
  pasa a incidencia y sv3 no la junta (R4). Se prueba con la tocada fuera de la junta (la extra
  automática de la base o la Y) y la junta ligada por el parte, en las cuatro combinaciones.
- **C-4**: `_juntas_ligadas` bloquea primero los partes (`_sql_bloqueo_documentos`, el orden de
  F-061) y después sus líneas. sv3 solo bloquea `parte_registros`: el deshacer toma los partes sin
  esperar y sigue esperando a sv3 en las líneas, así que la ventana de O5 sigue cerrada y no hay
  ciclo. Test de orden de sentencias `test_f089_c4_bloquea_el_parte_antes_que_sus_lineas`.
  azure-apps **`555ef44`** (§4.5, el orden; `pull --rebase` sin conflicto).
- **O7**: comentario en la rama sin `horas` de `_separar_una`: solo entradas anteriores al ciclo 1,
  que no existen en producción porque F-089 no se ha desplegado.
- Commits: `1a16f76` (RED C-3), `f3b40d7` (RED C-4), `6e56b85` (C-3, C-4 y O7: mismo fichero),
  `dd50522` (design).

RED, `cd services/partes-front && python -m pytest tests/test_f089_invariante_deshacer.py -q`:
```
FAILED ...test_f089_c3_invariante_accion_junta_y_deshacer[celda_edit-sup-True]
FAILED ...test_f089_c3_invariante_accion_junta_y_deshacer[celda_edit-abs-True]
FAILED ...test_f089_c3_invariante_accion_junta_y_deshacer[celda_edit_extra-sup-True]
FAILED ...test_f089_c3_invariante_accion_junta_y_deshacer[celda_edit_extra-abs-True]
FAILED ...test_f089_c3_reproduccion_del_reviewer_extra_materializada
E       AssertionError: extra automatica vuelta manual
E       assert not ({4} & {1, 2, 3, 4})
E           assert (2.0, False) == (2.0, True)
5 failed, 34 passed, 1 warning in 12.25s
```
Fallan justo las de C-3. Las otras 34 ya pasaban: las acciones sin marcas las cubrió C-1, y en
`registro_clase` la línea con marcas no está en la junta. Tras el RED, la reproducción se ajustó
a este montaje (10 h, no 7: aquí también está B). `python -m pytest tests/test_f089_deshacer.py -q -k "o5 or c4"`:
```
E       assert 4 < 2
1 failed, 2 passed, 30 deselected, 1 warning in 7.43s
```

## Verificación

`bash harness/init.sh` (tal cual) sobre el código final (`dd50522`; después solo cambian este
informe y `current.md`): **exit 0, «ENTORNO LISTO. Puedes trabajar.»** Líneas reales:
- `2565 passed, 50 skipped in 2430.94s` (raíz); sv4 `4574 passed, 1 skipped, 2 warnings in 2101.29s`;
  sv1, sv2, sv3 y sv5 `pytest en verde (caché: ni el servicio ni sus dependencias han cambiado …)`.
- `[OK] PUERTA COBERTURA: 99.1% de 441 líneas cambiadas cubiertas (437/441, umbral 90% (del nivel critico), …)`
- `[OK] PUERTA TAMAÑO: F-089 dentro de los topes (requirements 124/150, design 250/250, impl 219/220, review 139/140)`
- `[OK] PUERTA CARRIL: N/A (F-089 es de nivel critico: no declara límites)` y
  `[OK] CAPA E2E: N/A (ningún servicio declara el bloque e2e)`.

Las 4 líneas sin cubrir son defensivas: `_payload_de` con JSON ilegible (2), `_sin_partir` de un id
que ya no existe (1) y `_recalculo_suelto_de_linea` sin parte (1). Además: sv4
`-k "undo or deshacer or f089 or f049 or f061 or f084 or f085 or f068 or f004"`, 898 passed;
guardianes de gemelos de la raíz en verde; `node --check static/app.js`, OK. El `test_f059_r9` del
arnés (timeout de 3 s) falló una vez en el ciclo 1 por la carga de la máquina; aquí pasa.

## Pendiente

- **T18** (pasada de campaña, tras el APPROVED): mutación de rigor crítico sobre `juntar_lineas.py`,
  `entrada_junta.py`, pasos 3 bis/5 bis, despacho y `undo_last`, con el análisis de cada
  superviviente en `progress/mutacion_F-089.md`.
- **T19 = M1** (humano, tras desplegar sv3 y luego sv4, obra 0404, sin aprobar) y **T20 = M0**
  (líder, solo lectura): MANUAL, abiertas.
- **Push** (humano): la rama de la feature y, en `azure-apps`, `838c2e1`, `f0bd9a8` y `555ef44`
  (`git -C C:\Users\pgris\PycharmProjects\azure-apps pull` y después `push`). Ojo: en `main` de
  azure-apps hay además `0acccac` (F-026, de otro proyecto), que no es de esta feature.
- Fuera de alcance: `PATCH /api/partes/{id}/obra` de un parte inexistente da 200.

## Evidencias

| Evidencia | Valor real (`init.sh` sobre `dd50522`) |
|---|---|
| Tests ejecutados | raíz 2565 passed / 50 skipped; sv4 4574 passed / 1 skipped; sv3 3140 passed / 2 skipped (verde en caché del mismo código); sv1, sv2 y sv5 en verde por caché |
| Tests nuevos de F-089 | sv3 131 (`test_f089_planificar`, `_pasada`, `_despacho`); sv4 112 (`test_f089_rutas`, `_deshacer`, `_deshacer_js`, `_invariante_deshacer`); raíz 10 (contrato de motivos) |
| Cobertura de líneas cambiadas | 99,1 % (437/441), umbral 90 % del nivel `critico` |
| Mutación | **no lanzada**: va en la pasada de campaña, tras el APPROVED (T18 abierta) |
| Tiempo de la suite | raíz 2431 s y sv4 2101 s, en una máquina compartida con otras suites |
| Capa e2e | N/A (`CAPA E2E: N/A`, ningún servicio declara el bloque e2e) |

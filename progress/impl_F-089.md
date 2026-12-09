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
commit aparte **`838c2e1`** en `azure-apps` (`F-089: partes.md, …`). **Sin push**: lo hace el humano.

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
   base seguía partida y la pasada siguiente lo arreglaba).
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

`cd services/partes-persistencia && python -m pytest tests/test_f089_planificar.py -q` (T1):
```
E   ImportError: cannot import name 'Junta' from 'application.services.juntar_lineas'
1 error in 0.37s
```
`python -m pytest tests/test_f089_pasada.py -q -k entrada` (T3):
```
E   ImportError: cannot import name 'entrada_junta' from 'infrastructure.database' (unknown location)
1 error in 1.06s
```
`python -m pytest tests/test_f089_pasada.py -q` (T5):
```
E       TypeError: RecursoConciliador.__init__() got an unexpected keyword argument 'juntar_guardadas'
28 failed, 11 passed in 6.78s
```
`python -m pytest tests/test_f089_despacho.py -q` (T7):
```
E       AttributeError: 'SqlAlchemyRecalculoSeguimiento' object has no attribute 'documentos_del_pedido'
21 failed, 6 passed in 2.70s
```
`python -m pytest tests/test_f042_contrato_recalculo.py -q` (raíz, T9):
```
E       AttributeError: module 'f042_contrato_sv4_recalculo_publisher' has no attribute 'MOTIVO_RESTAURAR_PAPELERA'
9 failed, 21 passed in 0.43s
```
`cd services/partes-front && python -m pytest tests/test_f089_rutas.py -q` (T9):
```
FAILED tests/test_f089_rutas.py::test_f089_r16_partida_a_mano_pide_recalculo_suelto - KeyError: 'recalculo'
21 failed, 8 passed, 1 warning in 21.93s
```
`python -m pytest tests/test_f089_deshacer.py -q` (T11):
```
E       AssertionError: assert (True and 'juntar_lineas' == 'registro_partida'
22 failed, 1 passed, 1 warning in 9.20s
```
`python -m pytest tests/test_f089_deshacer_js.py -q` (T13):
```
E       AssertionError: app.js no define avisoDeshacer
9 failed, 1 warning in 4.75s
```
Pasaban en RED a propósito (caracterización): sin petición, ingesta, `doc` no texto (T7); 404 y R19 (T9); R27 (T11).

## Ciclo 1 (review pasada 1: C-1, C-2, O3, O5)

- **C-1**: `entrada_junta.estado_superviviente` guarda además `horas` y `horas_orig` (fixture,
  design §4/§7 con enmienda fechada «ciclo 1, C-1», `azure-apps/partes.md` §4.5 en commit aparte
  **`f0bd9a8`**, tras `pull --rebase` sin conflicto). `_separar_una` devuelve a la superviviente
  esos valores (una entrada vieja sin ellos: lo de antes) y la añade a los ids que `_sin_partir`
  normaliza DESPUÉS de los snapshots; `lineas_separadas` sigue contando solo absorbidas.
  Invariante `test_f089_c1_lo_trabajado_no_cambia_tras_accion_junta_y_deshacer`: partida (snapshot
  de línea), fecha y obra (snapshot de parte) sobre la superviviente partida 4+2, y `registro_edit`
  sobre una superviviente entera (su snapshot sigue mandando: vuelve a 4 h). Más la reproducción
  del reviewer (10 h, no 8).
- **C-2**: el INFO `[undo] F-089 juntas separadas` lleva `accion=<action>` en vez de la
  `description`; `test_f089_c2_log_de_separar_sin_nombres` (caplog).
- **O3**: `RepositorioFake.escribir_pasada(..., *, juntas=(), actor=None)` apunta `juntas` y
  `actores`; `test_f089_o3_repositorio_fake_admite_juntas_y_actor`.
- **O5**: `_juntas_ligadas` saca los partes de las líneas con una consulta de solo columnas y, antes
  de leer las juntas, `SELECT id … FOR UPDATE` de las líneas de esos partes por `id` (el orden del
  paso 1 de sv3: sin abrazo mortal). Tests: el SQL compilado en PostgreSQL lleva `FOR UPDATE`, y el
  bloqueo va antes de la lectura de juntas (orden de sentencias). Límite: si la acción solo apunta a
  líneas que sv3 ya borró y confirmó, no hay parte que bloquear, pero la junta ya está confirmada y
  se ve. El test de orden actúa sobre la superviviente por eso (cambiado tras su RED).
- Commits: `e2ab9c3` (RED), `3303c66` (C-1; lleva también C-2 y O5, mismo fichero), `e9d7340`
  (O3), `b7098df` (design).

RED, `cd services/partes-front && python -m pytest tests/test_f089_deshacer.py -q -k "c1 or c2 or o5 or fixture"`:
```
E       AssertionError: assert 8.0 == 10.0   (x4: partida, fecha, obra y reproducción del reviewer)
E       AssertionError: assert (<nombre> and <nombre> not in '[undo] F-08...2026-03-02))'
E       AttributeError: type object 'ParteReviewRepository' has no attribute '_sql_bloqueo_registros'
E       StopIteration
7 failed, 2 passed, 22 deselected, 1 warning in 5.76s
```
`cd services/partes-persistencia && python -m pytest tests/test_f089_pasada.py -q -k "r15 or c1"`:
```
E         Right contains 2 more items: {'horas': 3.0, 'horas_orig': 4.0}
E       KeyError: 'horas'
5 failed, 10 passed, 26 deselected in 3.37s
```
`python -m pytest tests/test_f089_pasada.py -q -k o3`:
```
E       TypeError: RepositorioFake.escribir_pasada() got an unexpected keyword argument 'juntas'
1 failed, 41 deselected in 2.76s
```
En verde tras el arreglo: F-089 de sv4 71 passed; sv4 `-k "undo or deshacer or f089 or f049 or
f061"` 442 passed; sv3 completa 3140 passed / 2 skipped. `init.sh` del ciclo 1: todas las suites en
verde (raíz 2565/50 skip, sv3 3140/2, sv4 4533/1), `PUERTA COBERTURA` 98,6 % (431/437); único
`[KO]`: `PUERTA TAMAÑO`, `design.md` 252 > 250 por la enmienda. Recortada (249) y añadido
`test_f089_c1_entrada_sin_horas_vuelve_a_lo_trabajado` (entrada anterior al ciclo 1), `81bdb86`. 2.ª: 99,1 % (433/437), tamaños OK; raíz con 1 KO ajeno (`test_f059_r9` del arnés, timeout de 3 s bajo carga; solo, 98 passed).

## Verificación

- `bash harness/init.sh` (tal cual), tras el último commit de código: **exit 0, «ENTORNO LISTO»**.
  Primera pasada en rojo: siete guardianes de sv4 que fijaban lo que F-089 cambia (desviación 11)
  y la cobertura medida sobre una suite de sv4 cortada por `-x` (82,8 %); arreglados, segunda
  pasada en verde. Líneas reales:
  `[OK] PUERTA COBERTURA: 99.1% de 431 líneas cambiadas cubiertas (427/431, umbral 90% (del nivel critico)…)`,
  `[OK] PUERTA TAMAÑO: … impl 161/220`, `[OK] PUERTA CARRIL: N/A (F-089 es de nivel critico…)`,
  `[OK] CAPA E2E: N/A (ningún servicio declara el bloque e2e)`.
- Las 4 líneas sin cubrir son defensivas: `_payload_de` con JSON ilegible (2), `_sin_partir` de un
  id que ya no existe (1) y `_recalculo_suelto_de_linea` sin parte (1, la línea se borró entre el
  guardado y la lectura).
- Guardianes de gemelos (raíz): `test_f010_orm_models_gemelos`, `f024`, `f023`, `f036`, `f072` y el
  contrato `f042`: 94 passed. `git diff dev --stat` sin `congelacion.py`, `obras_agrupadas.py`,
  `mensajes.py` de sv3, sv1, sv2, sv5 ni `infra/` (R30, T15). `node --check static/app.js`: OK.

## Pendiente

- **T18** (pasada de campaña, tras el APPROVED): campaña de mutación de rigor crítico sobre
  `juntar_lineas.py`, `entrada_junta.py`, pasos 3 bis/5 bis, despacho y `undo_last`, con el
  análisis de cada superviviente en `progress/mutacion_F-089.md`.
- **T19 = M1** (humano, tras desplegar sv3 y luego sv4, obra 0404, sin aprobar) y **T20 = M0**
  (líder, solo lectura) — MANUAL, abiertas.
- **Push** (humano): la rama de la feature y los commits `838c2e1` y `f0bd9a8` de `azure-apps`
  (`git -C C:\Users\pgris\PycharmProjects\azure-apps pull` y después `push`).
- Observación fuera de alcance: `PATCH /api/partes/{id}/obra` de un parte inexistente da 200.

## Evidencias

| Evidencia | Valor real |
|---|---|
| Tests ejecutados (init.sh, ciclo 1) | raíz 2565 passed / 50 skipped (2554 s); sv3 3140 passed / 2 skipped (94,6 s); sv4 4533 passed / 1 skipped (1745 s); sv1, sv2, sv5 en verde por caché (sin cambios) |
| Tests nuevos de F-089 | sv3 131 (`test_f089_planificar`, `_pasada`, `_despacho`); sv4 72 (`test_f089_rutas`, `_deshacer`, `_deshacer_js`); raíz 10 (contrato de motivos) |
| Cobertura de líneas cambiadas | 98,6 % (431/437) en el `init.sh` del ciclo 1, umbral 90 % del nivel `critico`; pasada 1: 99,1 % (427/431) |
| Mutación | **no lanzada** (va en la pasada de campaña, tras el APPROVED; T18 queda abierta) |
| Tiempo de la suite | el de cada servicio arriba (máquina compartida: la raíz pasó de 733 s a 2554 s por carga ajena) |
| Capa e2e | N/A (`CAPA E2E: N/A`, ningún servicio declara el bloque e2e) |

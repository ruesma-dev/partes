# F-096 · Informe del implementer (rigor `critico`)

Rama `feature/F-096-papelera-anula-reparto` (copia `partes-wt-f096`), desde
`446903eb` (ya con F-091). Spec aprobada el 2026-12-23 (D1 a, D2 a, D3 b,
D4 a, D5 a, D6 a, D7 a). Tareas T1–T17 y T20 hechas, un commit cada una;
T18 y T19 son MANUAL; T17 en «Pasada de campaña».

## Qué cambió

- **sv4 anula al momento.** Hay ocho rutas que pueden sacar una línea de
  `ids_grupo`: línea, parte, obra y trabajador a la papelera, deshacer una
  celda, deshacer «Recuperar parte» y los dos borrados definitivos de algo aún
  activo. Todas pasan el reparto `pendiente`/`rechazado` a `obsoleto` por CAS.
  Lo hacen dentro de su propia transacción, con los partes ya bloqueados
  (`FOR UPDATE`) y antes de escribir nada.
  - Queda traza en `resultado.anulado` (`por`, `at_utc`, `accion`,
    `registro_ids`) y un INFO sin nombres; ni reservas ni la respuesta de sv5
    se pierden.
  - Con un reparto `aplicando`, `RepartoEnCursoError`: la acción da 409 y no
    escribe nada. En el formulario del parte, redirección con el motivo.
  - Vaciar la papelera o borrar lo que ya estaba en ella no toca repartos.
- **Recálculo y respuestas (R10, R11).** Motivo `anula_reparto`. Se pide con
  seguimiento compartido para los partes no tocados que quedan en el grupo.
  Si no hay ninguno, va sin seguimiento con el parte tocado. Si no queda
  ninguna línea, no se pide. Los dos deshacer no piden otro recálculo.
  - Las rutas JSON añaden `repartos_anulados` (lista vacía si no hubo) y
    `recalculo` cuando se pidió.
  - `/api/undo` deja pasar el 409 de `RepartoEnCursoError`; antes era un 500.
- **«Aplicar» (R15–R17).** `iniciar_aplicacion` usa una sola sesión y un solo
  `commit`. Primero bloquea los partes de las líneas activas del grupo y los de
  `ids_grupo`. Después, en este orden: relee el reparto, hace las
  comprobaciones de F-046, compara con `foto` y mira la espera (F-043, ya con
  los partes bloqueados). Por último, CAS y reservas. sv5 sigue fuera.
  - Sin `foto`, WARNING y solo lo de F-046, cuyos mensajes de 409 no cambian.
- **sv3 (R20–R23).** `_cambios_reparto` añade `foto`. Por cada id: las
  `horas_norm` del ajuste en las ordinarias libres ajustadas y las horas
  leídas en el resto, más el tipo de hora y el estado en Sigrid leídos.
  - `_enriquecer` conserva la foto.
  - `guardar_repartos`, tanto el real como `RepositorioFake`, no crea el
    pendiente si algún id ya está fuera del grupo: no existe, está en la
    papelera o su parte está inactivo. Deja WARNING con recurso, fecha e ids,
    y `repartos_descartados` en `conciliar_todos`.
- Docstring de estados en los dos `orm_models.py` (siguen byte-idénticos),
  `docs/ARCHITECTURE.md`, `partes-proyecto.md` §5.5 ter y `azure-apps/partes.md`.

## Ficheros

- sv4: `application/services/reparto_aviso.py` (`ESTADOS_ANULABLES`,
  `MOTIVO_BORRAR_APLICANDO`, `RepartoEnCursoError`, `repartos_afectados`,
  `diferencia_foto`);
  `infrastructure/database/parte_repository.py` (`AnulacionReparto`,
  `ANULA_*`, `_anular_por_salida`, `_documentos_del_grupo`, variantes
  `*_con_anulacion`, `_deshacer_*`, `undo_last`, `iniciar_aplicacion`,
  `_documentos_a_bloquear`, `_comprobar_foto`, `_alguno_en_espera`);
  `infrastructure/persistencia/recalculo_publisher.py` (`MOTIVO_ANULA_REPARTO`);
  `interface_adapters/web/app.py` (seis rutas de borrado, `/api/undo` y los
  ayudantes `_recalculo_anulacion` y `_con_anulacion`);
  `infrastructure/database/orm_models.py`.
- sv3: `application/services/recurso_conciliador.py` (`_foto_reparto`,
  contador); `infrastructure/database/sqlalchemy_parte_repository.py`
  (`_enriquecer`, guarda, `_ids_fuera_del_grupo`); `orm_models.py`;
  `tests/dobles.py` (la guarda del doble).
- Tests nuevos: sv3 `test_f096_foto.py` (13) y `test_f096_guardar.py` (10).
  sv4 `test_f096_reparto_aviso.py` (27), `test_f096_anular.py` (106),
  `test_f096_aplicar.py` (16), `test_f096_caso_real.py` (2) y
  `test_f096_carrera_pg.py` (40, se saltan sin `PG_TEST_URL`).
- Tests de otras features retocados. Por lo que R11 añade a las
  respuestas (la excepción de R25): `test_f061_borrado.py` (dos `==`),
  `test_f091_pagina.py` (dos `==` de hard-delete) y
  `test_f043_alcance_y_seguimiento.py` (claves de `/api/undo`). Por la
  desviación 1 (los encontró `init.sh`, que el reviewer lo valore):
  `test_f017_endpoints_firmados.py` (el espía anota las variantes
  `*_con_anulacion`, que son las que llaman las rutas),
  `test_f017_punto_unico.py` (33 → 35 `_actor(request)`: las dos rutas de
  borrado definitivo ya firman `anulado.por` y `solicitado_por`, con su
  párrafo en el docstring) y `test_f050_vistas.py` (R13 de F-050 inspecciona
  `soft_delete_worker_con_anulacion`, donde vive ahora la comparación de
  clave). Ninguno pierde la propiedad que vigila.
- Docs: `docs/ARCHITECTURE.md`, `docs/referencia/partes-proyecto.md`.

## Desviaciones y decisiones, justificadas

1. **Firmas públicas intactas.** El design §4 pedía «tupla ampliada» en los
   borrados de parte, obra, trabajador y definitivos. Cada uno conserva su
   retorno y delega en `*_con_anulacion`, que es la que usa el portal: los
   tests de F-010, F-024, F-061 y F-091 comparan esos retornos y R25 pide no
   tocarlos. Coste: los tres retoques de F-017/F-050 de «Ficheros».
2. **`borrar_linea` sin anulación** devuelve el dict de F-061 tal cual; las
   claves `repartos_anulados` y `recalcular` solo salen si anuló algo. La
   ruta siempre responde `repartos_anulados` y retira `recalcular`.
3. **`guardar_repartos` (sv3)** añade `descartados` solo si hubo alguno (F-046
   compara el dict entero); `conciliar_todos` siempre da `repartos_descartados`.
4. **Orden en «Aplicar».** La foto va tras «líneas nuevas» y «faltan líneas» y
   antes de la espera: los 409 de F-046 salen igual que siempre.
5. **R13 (editar no anula)**: probado con `update_registro`, `update_parte_fecha` y
   `update_parte_obra`; `set_registro_hora` y reasignar no tocan el código nuevo.
6. **Lo que no cambió tras F-091**: `vaciar_papelera` y `list_papelera` siguen
   intactos (R3 encaja: sus líneas ya están fuera). `_sql_bloqueo_registros`
   y `_sql_bloqueo_lineas` no se tocan. No apareció ningún choque con la spec.
7. **Límite de servicio.** No hay lógica nueva duplicada entre sv3 y sv4: sv4
   solo compara columnas con la foto (R19, test por AST). La congelación
   gemela y `partida_matcher` no se tocan.

## Fase RED (trazas reales, con los comandos de `tasks.md`)

`cd services/partes-persistencia && python -m pytest tests/test_f096_foto.py -q` (T1; R21 incluido, T3):
```
9 failed, 4 passed in 9.87s
E       KeyError: 'foto'   (x9: R20 x5, R21 x2, R22 x2)
```
`... tests/test_f096_guardar.py -q` (T4):
```
7 failed, 3 passed in 11.33s
E       AssertionError: assert [('pendiente', 'a')] == []
E       KeyError: 'descartados'
E       KeyError: 'repartos_descartados'
```
`cd services/partes-front && python -m pytest tests/test_f096_reparto_aviso.py -q` (T6) y
`... tests/test_f096_anular.py -q` (T8). Son RED de colección; el comportamiento lo prueban T10 y T14:
```
E   ImportError: cannot import name 'ESTADOS_ANULABLES' from 'application.services.reparto_aviso'
E   ImportError: cannot import name 'AnulacionReparto' from 'infrastructure.database.parte_repository'
```
`... tests/test_f096_anular.py -q` (T10, con T9 ya hecho; fallan las rutas):
```
9 failed, 97 passed in 79.99s
E       KeyError: 'repartos_anulados'           (x5, rutas JSON)
E       KeyError: 'recalculo'
E       AssertionError: assert ('papelera' in '/partes?message=Parte+movido+a+la+papelera' and 'reajuste' in ...)
E       assert 500 == 409                        (/api/undo con aplicando)
```
`... tests/test_f096_aplicar.py -q` (T12):
```
9 failed, 6 passed in 36.06s
E       assert (3, 1) == (1, 1)                  (sesiones, commits)
E       AssertionError: assert [] == [['doc-678', 'doc-704']]   (sin bloqueo)
E       Failed: DID NOT RAISE RepartoCambiadoError (x4: foto y escrito tras el bloqueo)
E       assert 200 == 409                        (ruta con foto distinta)
```
`... tests/test_f096_caso_real.py -q` (T14), corrido contra el código de
`8f977f04` (antes de F-096) y restaurado después:
```
2 failed in 18.27s
E       KeyError: 'repartos_anulados'
E         Expected regex: 'obsoleto'
E         Actual message: 'faltan lineas del dia (3): recarga la pagina'
```
Ya en verde: T2/T3 13; T5 23; T7 27; T9 82; T11 (con F-061, F-089, F-043, F-091) 341; T13 82; T14 2 (+40 skipped).

## Verificaciones MANUAL pendientes

- **T18 / M2** (humano, PostgreSQL local, nunca producción): `cd services/partes-front; $env:PG_TEST_URL = "postgresql://<usuario>@localhost:5432/<base_de_pruebas>"; python -m pytest tests/test_f096_carrera_pg.py -q`. Crea las tablas si faltan y solo borra sus filas (`f096-pg-*`, recurso 990096).
- **T19 / M1, M4** (líder, solo lectura, tras desplegar sv3 y sv4) y **M3** opcional (humano): `design.md` §10.

## Documento del ecosistema

`C:/Users/pgris/PycharmProjects/azure-apps/partes.md`: `git pull --rebase` (al día) y commit aparte
`1154ea57024a36544a90d20aa900016399b531c0` (solo `partes.md`, +21 −2). **Sin push.**

## Salida de `bash harness/init.sh` (T20)

Primera pasada, 2026-12-27 16:05: **rojo** en sv4 por `test_f017_endpoints_firmados` y, sin `-x`,
por `test_f017_punto_unico` y `test_f050_vistas`. Los arreglé como cuento en «Ficheros» (commits
`F-096 T16`). Ese rojo cortó la cobertura de sv4: 55.4 %. Segunda pasada, ~19:10: **ENTORNO LISTO**,
con raíz 2638/50 en 2276.75 s, sv4 4889/41 en 2591.18 s y sv3 3393/2 en 146.52 s. Cobertura 98.6 %
(272/276); tamaño, carril y e2e en OK/N/A. Avisos previos: ruff 1379, `infra` sin tests.
Intermitente ajeno: `test_f046_t22_equivalentes::…no_lee_ok_de_la_respuesta` falló una vez con la
máquina cargada; aislado y en las dos suites completas de sv4, pasa. Las pasadas posteriores están
en «Ciclo 1» y en «Pasada de campaña».

## Evidencias

| Evidencia | Valor medido |
|---|---|
| Tests ejecutados | sin caché: raíz 2638 passed / 50 skipped; sv1 81; sv2 622 / 1; sv3 3393 / 2; sv4 4899 / 41; sv5 2024 / 1 |
| Tests nuevos de F-096 | 223: sv3 23; sv4 200 (16 de `_aplicar` y 9 de `_huecos_campana`; los 40 de PostgreSQL se saltan sin `PG_TEST_URL`) |
| Cobertura de líneas cambiadas | 98.9 % (273/276), umbral 90 % del nivel crítico |
| Mutación | 133 generados, 103 candidatos, 100 evaluados (5 workers, semilla 20261030): 88 muertos, 12 supervivientes, 0 timeouts. Tras los tests nuevos, a mano: 11 mueren y 1 es equivalente (`:5144`), pendiente del OK del humano. Los 3 sin evaluar mueren |
| Tiempo de la suite | raíz 1686.16 s; sv4 1886.07 s; sv3 95.21 s (con la máquina cargada por otras sesiones) |
| Capa e2e | `CAPA E2E: N/A (ningún servicio declara el bloque e2e)` |

## Ciclo 1 (review CHANGES_REQUESTED, RM7 m5)

Solo tests: el código de producción no cambia (commit `4a17979b`).
- `test_f096_aplicar.py`: los dos `update` del espía `borrado_concurrente` van con
  `synchronize_session=False`. Test nuevo, `r15_aplicar_doble_reutiliza_las_reservas_del_primero`:
  el espía deja el reparto `aplicando` con `reservas` previas, sin sincronizar, y el segundo
  «Aplicar» las reutiliza. Repasé los demás espías de `test_f096_*.py` y ninguno escribe en la
  misma sesión (el de R8 de `_anular` solo anota el orden).
- RED: m5 (sin la relectura de `iniciar_aplicacion`), aplicada en una copia del scratchpad que
  después borré, con `python -m pytest tests/test_f096_aplicar.py -q`:
```
E         Expected regex: 'ya no esta pendiente'
E         Actual message: 'faltan lineas del dia (3): recarga la pagina'
E       AssertionError: assert {'1': 5} == {'1': 9001}
FAILED tests/test_f096_aplicar.py::test_f096_r15_lo_escrito_mientras_se_esperaba_el_bloqueo_cuenta
FAILED tests/test_f096_aplicar.py::test_f096_r15_aplicar_doble_reutiliza_las_reservas_del_primero
2 failed, 14 passed, 1 warning in 9.98s
```
- Rama: 16 passed. `init.sh` **ENTORNO LISTO**: raíz 2638/50, sv4 4890/41 (4170.28 s), cobertura 98.6 % (272/276).

## Pasada de campaña (T17)

Campaña del líder: `python -m harness.mutacion --feature F-096 --workers 5` sobre `34723570`, en
`progress/mutacion_F-096.md` y `.json` (commit `F-096 T17`). El análisis está allí, sin ningún
`PENDIENTE`:
- **11 huecos reales**, tapados con `tests/test_f096_huecos_campana.py` (9 tests). Son la foto con
  claves enteras y el texto de las horas (`reparto_aviso.py:130,136,137`); `AnulacionReparto`
  inmutable (`:1286`); `_documentos_a_bloquear`, con líneas activas del día fuera de `ids_grupo`
  y el troceo (`:5190,5192,5193,5196`); un parte inexistente (`:5603`); y el aviso del mixto en
  «borrar obra» (`:6071` avisaba una vez, pero antes del bloqueo; `:6085` avisaba dos). Ningún
  fallo de producción.
- **1 equivalente**, `:5144` (`r.document is not None` → `r.document`): viene de un `join` y una
  instancia del ORM siempre es verdadera. **Necesita el OK escrito del humano.**
- Los **3 candidatos sin evaluar**, del sorteo reproducido: `:4909`, `:5164` y `:6062`. Mueren a
  mano; `:6062`, con el test nuevo del parte aprobado mientras esperaba.
- Cada mutante lo apliqué a mano en una copia del scratchpad, ya borrada, y no relancé la
  campaña. Docstrings de `orm_models.py` y `MOTIVO_ANULA_REPARTO`: declarados «sin mutantes».
- `ARNES_SIN_CACHE=1 bash harness/init.sh`: **ENTORNO LISTO**, sin fallos ni intermitentes. Raíz 2638/50, sv1 81, sv2 622/1,
  sv3 3393/2, sv4 4899/41 (1886.07 s), sv5 2024/1; cobertura 98.9 % (273/276); tamaño, carril y e2e en OK/N/A.

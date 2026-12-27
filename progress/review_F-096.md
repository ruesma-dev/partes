<!-- progress/review_F-096.md -->
Revisión incremental desde 71c94886 (pasada 2), en `399c92bf`. Pasada 1: revisión completa en `71c94886` contra `dev` `f1879470`.

# F-096 · Revisión (reviewer, 2026-12-27)

**Veredicto vigente: APPROVED en `399c92bf`** (pasada 2, sección «Revisión 2»). Pasada 1: CHANGES_REQUESTED
(ciclo 1 de 2), por un test que no vigilaba lo que decía (RM7) y por `progress/current.md`.

**Rigor:** `critico`, declarado. Exige fase RED, cobertura ≥ 90 %, mutación con 0 supervivientes
sin justificar y RM1–RM7. e2e informativa, N/A. El diff no toca `harness/rigor.local.json`.

**Puerta:** `ARNES_SIN_CACHE=1 bash harness/init.sh` → **ENTORNO LISTO, exit 0** (18:50, `71c94886`).
Raíz 2638/50 skipped; sv1 81; sv2 622/1; sv3 3393/2; sv4 4889/41; sv5 2024/1; sin fallos ni
intermitentes. Cobertura `[OK] 98.6 %` (272/276); tamaño, carril y e2e en OK/N/A; avisos previos
(ruff 1379, `infra` sin tests) no bloquean.

## Checkpoints

- **C1** [x] init en verde sin caché y el arnés completo.
- **C2** [x] una sola activa, [x] orden de prioridad y [x] rama correcta.
  **[ ] `progress/current.md`** (`:25-39` en la rama) sigue diciendo «spec escrita… sin aprobar…
  sigue en `todo`»: ni `in_review` ni las MANUAL. Es el cambio 2. `history.md`: N/A hasta `done`.
- **C3** [x] hexagonal: `reparto_aviso.py` es puro (el test AST de R19 lo vigila) y las rutas solo
  orquestan. [x] Ruta en la primera línea de los 7 nuevos. [x] Sin `print`, TODO ni secretos.
  [x] Reglas de dominio: CAS en los dos lados, sv5 fuera de la transacción y la firma solo en sv3.
  [x] Límite de servicio: sv4 compara columnas, la lista cerrada no crece y los `orm_models.py`
  siguen gemelos (F-010 en verde).
- **C3 bis / ter / C4 ter**: N/A (ningún documento ni conversación; sin `rutas_sensibles.json`).
- **C3 quater** [x] `azure-apps` `1154ea5`: solo `partes.md` (+21 −2), en un commit aparte, con
  su SHA en el informe y sin push (`ahead 1`). El texto cuadra con design §1. No toqué el repo.
- **C4** [x] Trazabilidad (tabla). [x] Unit sin red ni BBDD. [x] Dobles: el `RepositorioFake`
  replica la guarda real, con un test que los cruza, y pasa la puerta de dobles.
  **[ ] MANUAL en `current.md`**: M2 solo está en `impl_F-096.md` y en design §10 (cambio 2).
- **C4 bis** [x] RED real por tarea (T1, T4, T6, T8 de colección, T10, T12; T14 contra
  `8f977f04`). [x] Cobertura. [x] «Evidencias» y fila e2e.
  Mutación, RM1, RM2, RM5, RM6 y supervivientes: **pendientes de la pasada de evidencias** (T17).
  **RM7: [ ]**, ver abajo.
- **C5** [x] T1–T16 y T20 `[x]`, un commit cada una; T17–T19 abiertas, como toca. [x] Árbol
  limpio. [x] `features.json` en `in_review`.

## RM7 · mutaciones de orden en una copia del scratchpad (nunca en el árbol)

Cada mutación se corrió contra `test_f096_aplicar`, `_anular` y `_caso_real`, con `-x` y el
mismo intérprete. La copia sin mutar pasa entera.

| # | Mutación | Resultado |
|---|---|---|
| m1 | «Aplicar»: bloqueo justo antes del CAS, no antes de comprobar | MATA (`r15_bloquea_tambien_…_ya_fuera`) |
| m2 | `borrar_linea`: anular antes del bloqueo | MATA (`r8_…[borrar_linea]`) |
| m3 | «Aplicar»: bloquea solo los partes activos, no los de `ids_grupo` | MATA (r15) |
| m4 | `delete_document`: anular antes del bloqueo | MATA (`r8_…[borrar_parte]`) |
| **m5** | **«Aplicar»: sin la relectura del reparto tras el bloqueo** (`parte_repository.py:5094-5095`) | **SOBREVIVE: 123 passed** |
| m6 | «Aplicar»: la espera de F-043 antes del bloqueo | MATA de rebote: cae por el texto del 409 (r12) |

**m5 importa.** Sin la relectura vale el reparto leído ANTES del bloqueo. Con dos «Aplicar» a
la vez (doble clic; R34 admite `aplicando`), el segundo pasa el CAS, reserva con el `resultado`
viejo ids nuevos que pisan los del primero, y sv5 recibe dos llamadas con ids distintos para la
misma extra. Antes de F-096 no pasaba. El código está bien; el que falla es el test que dice vigilarlo,
`test_f096_r15_lo_escrito_mientras_se_esperaba_el_bloqueo_cuenta` (`tests/test_f096_aplicar.py:211-216`).
Su espía escribe con `update()` en la MISMA sesión y sincroniza el mapa de identidad, así que
pasa con relectura y sin ella. Con `.execution_options(synchronize_session=False)` en esos dos
`update`, el test sigue en verde sobre el código actual y en rojo con m5 (comprobado).

## Lo que se pidió mirar y cobertura requisito → test

Están en la pasada 1 (`git show 38ccdc21:progress/review_F-096.md`, líneas 64-103). Resumen: los
bloqueos no tienen ciclos nuevos y la carrera queda cerrada; ninguna ruta usa la versión sin
anulación; los tests ajenos no pierden nada; la foto cuadra con lo escrito (3 sondas de 3);
`aplicando` da 409 sin escribir; las 4 líneas sin cubrir son defensivas. R1-R28 tienen test, y
R27 se comprueba por lectura.

## Cambios requeridos

1. **`services/partes-front/tests/test_f096_aplicar.py:211-216`**: los dos `update` del espía
   `borrado_concurrente` llevan `.execution_options(synchronize_session=False)`, o escriben desde
   otra sesión con commit. Así el test depende de la relectura de `parte_repository.py:5094-5095`
   y muere con m5. Añade un test de «Aplicar» doble: el espía deja el reparto `aplicando` con
   unas `reservas` previas (sin sincronizar) y el segundo «Aplicar» debe reutilizarlas, sin
   reservar ids nuevos. RED: la salida en rojo con m5 aplicada en una copia.
2. **`progress/current.md`** (lo cambia el líder): la sección F-096 dice su estado real y lista las
   MANUAL con su comando exacto. M2 lleva `PG_TEST_URL` (design §10); M1 y M4 van tras desplegar;
   M3 es opcional.

## Observaciones (no bloquean)

1. `undo_last` toma dos tandas de bloqueo (F-089): con un «Aplicar» cruzado, PostgreSQL aborta
   uno antes del commit y sin sv5. 2. La sincronización (`sincronizar_ambito.py:483`) anula sin
   recálculo `anula_reparto`: feature aparte, si se quiere.
3. El design R-b dice que «el recálculo de R10 ya está en la cola». No siempre es así: si sv3
   obsoleta el viejo y crea otro entre la lectura y el CAS de sv4 (R7), sv4 no pide nada. Es
   seguro («faltan líneas»), pero el aviso dura hasta la siguiente ingesta. Idea barata: pedir el
   recálculo también cuando haya `anulables` aunque el CAS pierda.
4. `_anular_por_salida` busca por la clave ACTUAL: editar fecha o trabajador de una línea de un
   `aplicando` (R13) y borrarla después no da 409 (esquina). 5. m6 la caza un texto, no el orden.

## Para T17 (tras el APPROVED)

Alcance: 8 ficheros, 608 líneas. Deben entrar `repartos_afectados`, `diferencia_foto`, `_ids`,
`_norm`; `AnulacionReparto.recalcular`, `_anular_por_salida`, `_documentos_del_grupo`, el tramo
nuevo de `iniciar_aplicacion`, `_documentos_a_bloquear`, `_comprobar_foto`, `_alguno_en_espera`,
`_deshacer_*`, `undo_last`, `borrar_linea`, los 5 `*_con_anulacion`; en `app.py`,
`_recalculo_anulacion`, `_con_anulacion`, las 6 rutas y el `except` de `/api/undo`; en sv3,
`_foto_reparto`, la guarda de `guardar_repartos`, `_ids_fuera_del_grupo`, `_enriquecer` y el
contador. Los docstrings y `MOTIVO_ANULA_REPARTO`, a «sin mutantes» con su declaración.

**Automejora (propuesta):** RM7/C4 bis: un espía que simula una escritura concurrente en la misma
sesión usa `synchronize_session=False` (u otra sesión), o no prueba la relectura (`arnes-base`).

## Revisión 2 (incremental desde `71c94886`, en `399c92bf`) · **APPROVED**

- **Delta** (`git diff --stat 71c94886..399c92bf`): cambian solo `tests/test_f096_aplicar.py`
  (+46 −2), `progress/current.md`, `impl_F-096.md` y este informe. No hay código de producción:
  la relectura de `parte_repository.py:5094-5095`, ya aprobada, sigue igual.
- **Cambio 1 [x]**. El espía `borrado_concurrente` lleva `synchronize_session=False` en sus dos
  `update`. El test nuevo `r15_aplicar_doble_reutiliza_las_reservas_del_primero` deja el reparto
  `aplicando` con sus reservas (sin sincronizar) y exige que se reutilicen.
  m5, repetida en la copia del scratchpad (la de producción, idéntica byte a byte), los mata a
  los dos: `2 failed, 122 passed`. Sin mutar: `16 passed`. Coincide con el RED del informe.
- **Cambio 2 [x]**. `current.md` dice `in_review` y lista M2 con su comando exacto, más M1, M4 y
  M3. C2 y C4 quedan `[x]`.
- **`bash harness/init.sh`** (con caché; el delta es de tests y papeleo): **ENTORNO LISTO, exit 0**.
  - Raíz: 2638 passed / 50 skipped. sv1–sv5: verde por caché; sv4 lo dio el 21:15, ya con el test
    nuevo.
  - Cobertura 98.6 %; tamaño 220/220 y 140/140.
  - Una primera pasada dio ERROR en un test de la raíz, ajeno al delta:
    `tests/test_cache_suites_init_sh.py::test_r24` (`TimeoutExpired` de 60 s de un `bash`, con la
    máquina cargada por otras sesiones). Aislado, el fichero también falla de forma intermitente
    (6 errores, luego 1 fallo distinto). En la segunda pasada completa, todo en verde. Ni F-096 ni
    el delta tocan `harness/` ni `tests/` de la raíz.
- **RM7 [x]**: m1–m5 mueren con los tests de F-096. m6 sigue cazándose de rebote (observación 5).
- **Pendiente para la pasada de evidencias**: T17 con el alcance indicado y luego RM1, RM2, RM5,
  RM6 y los supervivientes. T18–T19 son MANUAL. Las observaciones 2 y 3, para el humano.

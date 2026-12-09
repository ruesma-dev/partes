Revisión completa (pasada 1), sobre HEAD 61129cd (código hasta 8fac68e); diff `dev...HEAD`, base b426c2b.

# F-089 · Review (pasada principal)

**Veredicto: CHANGES_REQUESTED.** Hay un hallazgo bloqueante, C-1: deshacer pierde horas si la superviviente
estaba partida, y está reproducido con tests. Hay uno menor, C-2: un log nuevo lleva el nombre del trabajador.
El resto lo doy por bueno: la regla y la transacción de sv3, el alcance por pedido, las rutas de sv4, los 409 y
los guardianes adaptados. La pasada 2 puede ser incremental desde 61129cd, salvo `undo_last` y `_separar_una`,
que se miran enteros.

## Nivel de rigor
`critico`, declarado en `features.json`: la feature borra y suma filas de `parte_registros` en producción. Exige
fase RED, cobertura ≥ 90 % y mutación: 60 % de los candidatos, uno por línea, en [100, 300], semilla 20261030
y 0 supervivientes sin justificar. La e2e es informativa. El diff no toca `harness/rigor.local.json`. Tope: 140.

## C1 · Portero: `ARNES_SIN_CACHE=1 bash harness/init.sh`, tal cual
- Suites sin caché, en verde: raíz 2565 passed, 50 skipped (835 s); sv1 74; sv2 579/1 skip; **sv3 3138 passed,
  2 skipped (44 s)**; **sv4 4525 passed, 1 skipped (1127 s)**; sv5 2024/1 skip.
- Puertas: `[OK] PUERTA COBERTURA: 99.1% de 431 líneas cambiadas cubiertas (427/431, umbral 90% (del nivel
  critico)…)`. `PUERTA CARRIL: N/A`, `CAPA E2E: N/A`, rama `feature/F-089-…`.
- La única `[KO]` fue `PUERTA TAMAÑO: progress/review_F-089.md: 162 líneas > tope 140`. Ese fichero era un
  borrador de **este** informe que escribí mientras corría el portero; `impl_F-089.md` mide 180/220. Por eso
  salió con exit 1. Recortado, `bash harness/init.sh`: **exit 0, `ENTORNO LISTO`**, raíz 2565 passed y review 138/140.
- Avisos que no bloquean: ruff con 1329 avisos (O2) e `infra` sin `comando_tests`.

## C-1 (bloqueante) · Deshacer pierde horas cuando la superviviente estaba partida
- **Qué pasa.** `_separar_una` deja la superviviente con `horas` = trabajado y `horas_orig = None`
  (`parte_repository.py:4382-4383`). Después, `undo_last` aplica los snapshots de la acción (4163-4171):
  `_apply_reg_snapshot` restaura `horas` (está en `_REG_UNDO_FIELDS`, l. 829), pero no `horas_orig`, que solo
  viaja en `celda_edit` y `registro_clase`. Si la acción guardó la superviviente cuando estaba partida, su
  `horas` era la pieza ordinaria, y esa pieza pasa a ser lo trabajado. `_sin_partir` (4181) normaliza solo las
  absorbidas, así que las extras de la superviviente se pierden y el recálculo `deshacer_edicion` ya parte de ahí.
- **Cuándo.** En un día con extras (F-045): al cambiar partida, código u horas de la línea de MENOR `line_index`
  para igualarla a otra (el paso 3 de M1, tocando la primera), y con `parte_fecha`/`parte_obra`, cuyo snapshot
  lleva todas las líneas del parte, así que pierde horas toda superviviente partida.
- **Reproducido** en mi scratchpad (árbol intacto, helper `_juntar` de `test_f089_deshacer.py`). A: 6 h
  trabajadas partidas en 4 + 2 de extra; B: 4 h. `set_registro_partida(A)`, junta A+B y `undo_last`: A = 4.0 con
  `horas_orig` None, y el parte suma **8 h en vez de 10**. Con `update_parte_fecha`, también 8 h. Sin junta,
  como en `dev`, 10 h.
- **No es «el mismo comportamiento que hoy»**, como dice la desviación 7. En `dev` el snapshot tampoco restaura
  `horas_orig`, pero nadie lo pone a None: la base sigue partida y la pasada siguiente la devuelve a lo
  trabajado. La pérdida la introduce el `horas_orig = None` que se aplica antes del snapshot.
- **Qué hace falta.**
  1. Tests RED en `test_f089_deshacer.py`: uno con `registro_partida` sobre la superviviente partida y otro con
     `parte_fecha` o `parte_obra`. Tras deshacer, el parte suma lo trabajado de antes de la acción.
  2. Arreglo a elección del implementer. Una vía es normalizar la superviviente como la absorbida, DESPUÉS de
     los snapshots; para eso la entrada tiene que decir si estaba partida (por ejemplo, con su `horas_orig`).
     Eso cambia el fixture `f089_entrada_junta.json`, el design §4 y `azure-apps/partes.md`; si el líder lo ve
     como cambio de diseño, se consulta al humano. Un `registro_edit` sobre una superviviente sin partir tiene
     que seguir mandando su snapshot.
  3. Corregir la desviación 7 del informe.

## C-2 (menor) · Log nuevo con el nombre del trabajador
`parte_repository.py:4190-4193`: el INFO `[undo] F-089 juntas separadas … (%s)` imprime la `description` de la
entrada deshecha. En `registro_partida`, `registro_edit` y `registro_hora` lleva `_reg_label`, que es
`empleado_nombre (fecha)` (l. 894-897); en `empleado`, el nombre leído. Hay que quitarla (con `action` basta) y
fijarlo con un test con `caplog`.

## Revisado y dado por bueno
- **Congeladas (D2, DA1).** `pendiente` y `clave_guardada` dejan fuera lo aprobado, `sigrid_estado`, la papelera,
  `extra_auto` y `congelada_por_pareja`. Esta última se calcula sobre lo que queda tras el plan, y `plan_revert`
  nunca pone una congelada en `borrar`. El paso 3 bis replanifica con las filas bloqueadas y el `approved` de ese
  momento. sv4 no separa si la superviviente o un miembro de su pareja están congelados (`_motivo_congelado_reg`,
  que incluye el parte aprobado).
- **Transacción (R8-R10, R12).** El 3 bis compara la `Junta` entera (clave, horas y marcas). Si difiere, la
  descarta y mete en `cambiadas` las parejas de todos sus miembros, hasta que no cambia nada (desviación 2,
  razonable). El 5 bis va entre el revert y los splits: las `extra_auto` de la absorbida caen en `sobran` y las
  de la superviviente se reutilizan. La entrada se toma ANTES del revert y todo va en un solo commit. R12:
  rollback, y el reintento usa la `lectura` intacta (la vista juntada son copias).
- **Alcance (R11, R28).** Solo el despacho construye `PeticionJuntar`. La ingesta
  (`persist_parte_pipeline.py:361,381`) y `api/app.py:391` llaman sin ella, y nada junta al arrancar.
- **Deshacer (R20-R24).** De la más nueva a la más vieja, con cierre transitivo (desviación 6, necesaria). Las
  juntas no cuentan en la lista, el contador ni `remaining`. `ACCIONES_DESHACER_EDICION` cubre las 4 de las 9
  acciones de `undo_log` que restauraban sin recálculo. Si la absorbida ya existe, se omite: no duplica horas.
- **Rutas de sv4 (R16-R19, R26, R27):** como la tabla de design §6. **Desviaciones** 1-6 y 8-12, aceptadas; la 7
  es C-1.
- **Guardianes ajenos de la desviación 11, uno a uno.** f037 (las cinco claves de R1-R6 y ninguna otra), f069
  (ocho ceros), f017 (siete `_actor(request)` nuevos, contados en el diff), f042 r8/r9 y f043 r12/r16 (R16,
  R24, R23), f047 (huella de `wireUndo`), f049 r28 (las marcas siguen sin restaurarse), f061 (R18), f068 (R24) y
  f085 r9/r11 (R16, R24). Todos conservan lo que guardaban y citan su requisito.
- **Frontera.** azure-apps 838c2e1: solo `partes.md`, commit aparte y sin push (`main` va uno por delante).
  Coincide con design §1.

## Checkpoints
- **C1** [x] Las suites, en verde sin caché. El único KO lo provocó mi borrador; la repetición termina con exit 0
  (ver arriba).
- **C2** [x] Una sola feature activa. [x] Su rama. [x] `current.md` encabezado por F-089. [x] `history.md` intacto.
- **C3** [x] Hexagonal: el núcleo puro en `application/services` y `entrada_junta` en infra. [x] Primera línea
  con la ruta. [x] Sin `print`, TODO ni secretos (el `console.log` es el canal del test de node). [x] Las tres
  trampas: se junta por recurso, sin incidencias y con los dos ORM idénticos. [x] Límite: la regla solo está en
  sv3 y no cambia ningún gemelo.
- **C3 bis / C3 ter** N/A: no entra ningún documento de fuera ni se registra ninguna conversación.
- **C3 quater** [x] Solo `partes.md`, en commit aparte (838c2e1), citado, sin push y coherente con la frontera.
  Si C-1 cambia el formato, se vuelve a tocar.
- **C4** [ ] Todos los requisitos tienen test trazable y en verde (tabla abajo), pero los de R20 no prueban una
  superviviente partida tocada por la acción, y ahí R20 no se cumple (C-1). [x] Sin red ni base real. [x] M0 y
  M1 están en T19-T20, con los comandos de design §9. [x] Los dobles nuevos solo imitan `conciliar_todos` (O3).
- **C4 bis** [x] `critico`. [x] Fase RED con salida real en 8 tramos (T1-T13); los que ya pasaban en RED, con su
  explicación. [x] Cobertura del 99,1 %. [x] «Evidencias» completas.
  - **Pendiente de la pasada de evidencias:** mutación, RM1-RM7 y supervivientes. Para RM7, los tres órdenes
    ya los fijan `r8_junta_y_reparte`, `r20_deshacer_la_partida` y `r20_dos_juntas`.
  - N/A e2e: `CAPA E2E: N/A`.
- **C4 ter** N/A: `init.sh` no señala rutas sensibles.
- **C5** [x] T1-T17 y T21, con su commit. T18 va en la pasada de evidencias; T19-T20 son MANUAL tras desplegar.
  [x] Árbol limpio. [x] `in_review`, `critico`.

## Requisitos → tests (`test_f089_rN_*`)
sv3 `test_f089_planificar`/`_pasada`/`_despacho`; sv4 `test_f089_rutas`/`_deshacer`/`_deshacer_js`; raíz
`test_f042_contrato_recalculo`. Cada R1-R29 tiene sus `test_f089_rN_*`: R1 (11), R2 (3, uno de ingesta), R3-R7
(R7 en núcleo y base), R8-R10 (R10: 4), R11 (despacho y seguimiento), R12 (3), R13 (5), R14, R15 (fixture y
pasada), R16 (4), R17 (7), R18 (cola caída, sin cola, 404), R19, R20 (8), R21 (5 casos), R22-R24, R25 (node),
R26-R29 (R28 y R29 también en raíz). R30: guardianes de gemelos f010, f023, f024, f036 y f072.

## Cambios requeridos
1. **C-1.** Tests RED y arreglo para que deshacer no pierda horas de una superviviente partida
   (`parte_repository.py:4382-4383`, junto con 4163-4171 y 4181), y corregir la desviación 7.
2. **C-2.** Quitar la `description` del INFO de `parte_repository.py:4190-4193`, con test.

## Observaciones (no bloquean)
- **O1.** El INFO «omitidas por congelación» (4194-4198) ya imprimía la `description` antes de F-089; ahora salta
  más, porque las juntas omitidas suman a `omitidos`.
- **O2.** ruff pasa de 1296 a 1329 avisos; los 33 nuevos son de ficheros de F-089, casi todos tests (RUF059,
  RUF100, I001).
- **O3.** `RepositorioFake.escribir_pasada` (`tests/dobles.py:154`) no admite `juntas` ni `actor`. Si un test
  juntara con él, R12 se tragaría el `TypeError` como «sin juntar» y el verde sería falso.
- **O4.** Carga (DA3): cada partida, código o edición dispara una pasada global de ~30 s, en serie y sin agrupar.
  Es un riesgo ya anotado en design §11; mirarlo en M1.
- **O5.** sv4 bloquea `parte_documents` y sv3 `parte_registros`. Un deshacer que empiece durante la escritura de
  sv3 (milisegundos) no ve la junta nueva. Se cierra bloqueando esas filas en `_separar_juntas`.
- **O6.** Los nombres de f042_r8 `…_no_publica`, f043_r12 `…_no_marca` y f085_r9/r11 `…_no_pide` ya no dicen lo
  que fijan; el docstring sí. La desviación 9 (la obra de un parte inexistente da 200) ya estaba antes de F-089.

## Automejora (propuesta, no aplicada)
- `reviewer.md`: escribir el informe en el árbol solo DESPUÉS de que termine el portero, porque la PUERTA TAMAÑO
  mide `review_F-XXX.md` y un borrador la tumba.
- Plantilla de design (`SPECS.md`): si una feature junta, borra o reinserta filas con horas, que pida un test de
  invariante: «lo trabajado del parte no cambia tras cada acción deshacible y su deshacer», tanto con el snapshot
  de una línea como con el del parte.

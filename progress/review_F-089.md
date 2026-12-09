Revisión incremental desde 61129cd (pasada 2), sobre HEAD 92fe70b (código hasta 2c9e74b); `undo_last`, `_separar_una`, `_sin_partir` y `_juntas_ligadas`, enteros.

# F-089 · Review (pasada principal, 2)

**Veredicto: CHANGES_REQUESTED.**
- Cerrados: C-1 (mi reproducción de la pasada 1 ya da 10 h), C-2, O3 y la ventana de O5 con sv3.
- Bloqueante, C-3: deshacer una edición de celda duplica horas extra si la extra que materializó se juntó
  después. Reproducido: el parte queda en 9 h, y antes de la acción tenía 7.
- Menores: C-4, el bloqueo de O5 invierte el orden de F-061; C-5, el informe se contradice.
- Pasada 1: CHANGES_REQUESTED (C-1 pérdida de horas, C-2 log con nombre). Lo aprobado allí queda dado por bueno,
  salvo lo que corrige C-3.

## Nivel de rigor
`critico`, declarado: fase RED, cobertura ≥ 90 %, mutación 60 % en [100, 300] con semilla 20261030 y e2e
informativa. El diff no toca `harness/rigor.local.json`. Tope del informe: 140 líneas.

## C1 · Portero: `ARNES_SIN_CACHE=1 bash harness/init.sh`, tal cual (lanzado antes de escribir nada)
- **exit 0, `ENTORNO LISTO`.** Suites:
  - raíz: 2565 passed, 50 skipped (2472 s). El `test_f059_r9` que falló al implementer pasa aquí.
  - sv1 74; sv2 579/1 skip; sv3 3140/2 skip (102 s); sv4 4534/1 skip (2740 s); sv5 2024/1 skip.
- `[OK] PUERTA COBERTURA: 99.1% de 437 líneas cambiadas cubiertas (433/437, umbral 90% (del nivel critico)…)`.
- `[OK] PUERTA TAMAÑO: … (requirements 124/150, design 249/250, impl 219/220, review 138/140)` (el de la pasada 1).
- `PUERTA CARRIL: N/A`, `CAPA E2E: N/A`. Avisos: ruff con 1329 (como en la pasada 1) e `infra` sin tests.

## El ciclo 1, punto por punto
- **C-1, cerrado.**
  - En sv3, `estado_superviviente` añade `horas` y `horas_orig`. Se toman en el 3 bis, ANTES del revert
    (paso 5), así que son los de antes de juntar.
  - En sv4, `_separar_una` los repone y `_sin_partir` normaliza también la superviviente después de los
    snapshots. `lineas += len(ids) - 1` sigue contando solo absorbidas.
  - Releídas las 9 acciones: con snapshot sin marcas (partida, edición, código, fecha, obra, empleado,
    recuperar), lo trabajado se conserva; en una edición sobre una superviviente entera, manda el snapshot.
  - Mis tres tests de la pasada 1, sobre este código: 3 PASS (10 h).
- **Entradas sin `horas`** (anteriores al ciclo 1): caen en lo de la pasada 1, que pierde extras si la acción
  guardó partida la superviviente. Es inocuo solo porque F-089 nunca se ha desplegado y no hay entradas así
  fuera de los tests (O7).
- **C-2, cerrado:** `accion=%s` y test con `caplog` (O1 sigue: anterior a F-089). **O3, cerrado:** el doble
  admite `juntas` y `actor`, con su test.
- **O5 frente a sv3: no hay abrazo mortal nuevo.**
  - sv3 bloquea solo `parte_registros` (`FOR UPDATE OF`, `sqlalchemy_parte_repository.py:844`), por id dentro
    de cada lote, y no bloquea ni escribe `parte_documents`.
  - sv4 bloquea esas mismas filas por id en una sola sentencia.
  - El residuo es anterior: sv3 bloquea en lotes de 1000 partes (O8).
  - Frente al propio sv4 sí hay una inversión: C-4.
- **Frontera.** azure-apps `f0bd9a8`: solo `partes.md` §4.5 (formato y bloqueo), commit aparte, sin push
  (`main` va 2 por delante). Las enmiendas de design §4 y §7 están fechadas.

## C-3 (bloqueante) · Deshacer una `celda_edit` deja manual una extra automática juntada → horas duplicadas
- **Qué pasa.**
  - `_sin_partir` (`parte_repository.py:4432-4439`) pone `extra_auto = False` y `horas_orig = None` DESPUÉS de
    los snapshots.
  - En `celda_edit` (y en `registro_clase`) el snapshot lleva las marcas (`_REG_UNDO_MARCAS`, l. 1129;
    `_snapshot_celda`, l. 1183-1189). Con ellas devuelve `extra_auto = True` a la extra que F-049 materializó
    (l. 2325-2329).
  - Si después sv3 juntó esa extra con otra manual del mismo parte, código y partida, `_sin_partir` la deja
    MANUAL. Pasa siendo superviviente (nuevo en el ciclo 1) y siendo absorbida (ya en 61129cd; se me pasó en
    la pasada 1).
  - El mismo snapshot devuelve la base partida (4/6). El recálculo R24 la restaura y la vuelve a partir con
    una `extra_auto` nueva, y no borra la manual (`plan_revert` solo borra `extra_auto`,
    `pareja_extra.py:110-111`). Resultado: 2 h extra de más camino de Sigrid.
- **Cuándo.** Día con extra por exceso (F-045) y otra extra manual del mismo parte, código y partida. El
  usuario edita la celda tocando la pareja, el recálculo junta las dos extras y el usuario deshace.
- **Reproducido** en mi scratchpad, sin tocar el árbol:
  `C:\Users\pgris\AppData\Local\Temp\claude\df60977b71b41004\e7e805c0-0ecb-4470-8b9f-c7a943e77b59\scratchpad\repro_f089\test_repro_celda_extra_auto.py`.
  - Montaje: A 4/6, X `extra_auto` de 2 h e Y manual de 1 h. `guardar_celda` pasa X de 2 a 3, luego se junta
    X+Y (en los dos órdenes) y se llama a `undo_last`.
  - Con junta: X queda con 2 h y `extra_auto` False, y `_trabajado_parte` (el helper del implementer) da
    **9.0 en vez de 7.0**.
  - Sin junta: X vuelve a `extra_auto` True y da 7.0.
- **Qué hace falta.**
  1. RED: parametrizar el test de invariante `test_f089_c1_lo_trabajado_no_cambia_…` con una `celda_edit` que
     materialice la pareja, con la extra materializada como superviviente y como absorbida.
  2. Arreglo a elección del implementer. Por ejemplo, que `_sin_partir` no toque una línea cuyo snapshot de la
     acción lleve las marcas: ese snapshot ya es el estado previo, coherente con su pareja. Si cambia la regla
     de design §7, va con enmienda fechada.

## C-4 (menor) · El bloqueo de O5 invierte el orden de F-061
- `_juntas_ligadas` (4318-4323) bloquea `parte_registros` de los partes ANTES que `parte_documents`.
  Después vienen `_bloquear_documentos` de `_separar_juntas` (4354), el de `_deshacer_creadas` (4237) o el
  UPDATE implícito de `_apply_doc_snapshot` (4162).
- F-061 fija el orden contrario, el parte primero: `_sql_bloqueo_documentos`, l. 5572-5577, «no hay abrazo
  mortal»; también `borrar_linea` (5639) y restaurar (5687).
- Así, un deshacer y un borrar o restaurar línea del mismo parte a la vez pueden interbloquearse: PostgreSQL
  aborta uno y el usuario ve un error, sin daño en los datos. Además el `FOR UPDATE` corre ahora en TODO
  deshacer, haya juntas o no.
- **Hace falta:** bloquear los partes antes que sus líneas. sv3 no bloquea partes, así que O5 sigue esperando
  a sv3. Y un test de orden de sentencias como el de O5.

## C-5 (menor) · `impl_F-089.md` se contradice
Hace falta una sola versión, la de la última ejecución (o la mía), con sus líneas reales. Hoy dicen cosas
distintas:
- **«Verificación»** (l. 185-194) conserva la pasada 1: «exit 0… tras el último commit de código», 99,1 % con
  427/431, impl 161/220 y sus 4 líneas sin cubrir.
- **«Ciclo 1»** (l. 177-181) dice que las dos ejecuciones del ciclo acabaron en KO (TAMAÑO, y después la raíz)
  con 99,1 % y 433/437.
- **«Evidencias»** (l. 214, 216) da 98,6 % con 431/437 y la raíz con 2565 passed, sin el KO.

## Checkpoints
- **C1** [x] El portero entero sin caché: exit 0 y todas las suites en verde (arriba).
- **C2** [x] Una sola feature activa, `in_review`. [x] Su rama. [x] `current.md` al día. [x] `history.md` intacto.
- **C3**
  - [x] Hexagonal sin cambios de capa. [x] Primera línea con la ruta, sin `print` ni secretos.
  - [x] El log nuevo va sin nombres (C-2). [x] Ningún gemelo tocado.
- **C3 bis / C3 ter** N/A: no entra ningún documento de fuera ni se registra ninguna conversación.
- **C3 quater** [x] azure-apps `f0bd9a8` en commit aparte, solo `partes.md`, sin push y coherente con el formato.
- **C4**
  - [ ] R20 («sin perder ni duplicar horas») falla con `celda_edit` (C-3), y ningún test lo cubre.
  - [x] Sin red ni base real. [x] Los dobles imitan al real (O3).
- **C4 bis**
  - [x] `critico`. [x] RED del ciclo 1 con su salida real (l. 158-175). [x] Cobertura del 99,1 % (433/437).
  - [ ] «Evidencias» contradice «Verificación» (C-5).
  - Pendiente de la pasada de evidencias: mutación, RM1-RM7 y supervivientes; la e2e, N/A.
- **C4 ter** N/A: `init.sh` no señala rutas sensibles.
- **C5** [x] T1-T17 y T21 con su commit, y el ciclo 1 en commits `F-089 ciclo 1: …`. [x] Árbol limpio.

## Requisitos → tests
Como en la pasada 1: cada R1-R29 tiene sus `test_f089_rN_*`, y R30 los guardianes de gemelos. El ciclo 1 añade
`test_f089_c1_*` (invariante ×4, entrada sin `horas` y mi reproducción), `c2_log_de_separar_sin_nombres`,
`o5_*` (×2) en sv4, y `c1_entrada_superviviente_…` y `o3_repositorio_fake_…` en sv3.

## Cambios requeridos
1. **C-3.** Test RED y arreglo para que deshacer una `celda_edit` no deje manual la extra automática juntada
   (`parte_repository.py:4432-4439`, con 4163-4171 y 1183-1189).
2. **C-4.** Bloquear `parte_documents` antes que `parte_registros` en el camino de deshacer
   (`parte_repository.py:4318-4323`), con test de orden.
3. **C-5.** Una sola versión de «Verificación» y «Evidencias» en `impl_F-089.md`, con las líneas reales.

## Observaciones (no bloquean)
- **O1, O4 y O6**, como en la pasada 1. O2: ruff, 1329 avisos, los mismos que entonces.
- **O7.** La rama sin `horas` de `_separar_una` (4410-4412) repite el comportamiento que C-1 corrigió. Antes de
  desplegar, confirmar que ningún sv3 con el código de 61129cd escribió entradas en la base `partes`; si no lo
  hizo, basta un comentario que lo diga.
- **O8.** sv3 bloquea por lotes de 1000 partes (`LOTE_IN`, l. 75; l. 834-845): el orden entre lotes no es
  global por id. Ya pasaba antes de F-089 con cualquier escritura de sv4 de varias filas.

## Automejora (propuesta, no aplicada)
- `CHECKPOINTS.md` C4 / plantilla de design: un test de invariante de deshacer recorre TODAS las acciones de
  `undo_log` (aquí 9), no una muestra. Las que llevan marcas (`celda_edit`, `registro_clase`) son justo las que
  la muestra del ciclo 1 dejó fuera, y yo tampoco las miré en la pasada 1.

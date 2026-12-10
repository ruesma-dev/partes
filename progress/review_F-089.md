Revisión incremental desde 92fe70b (pasada 3), sobre HEAD 662bf5b (código hasta 6e56b85); `undo_last`, `_separar_una`, `_sin_partir` y `_juntas_ligadas`, enteros.

# F-089 · Review (pasada principal, 3)

**Veredicto: APPROVED.** El ciclo 2 cierra C-3, C-4, C-5 y O7. No veo ningún caso nuevo en no normalizar las
líneas restauradas con marcas. El invariante cubre de verdad las 9 acciones de `undo_log`, con un simulador fiel
en lo que importa para las horas. El portero termina en verde sin caché. Pendiente de la pasada de evidencias:
mutación, RM1-RM7 y supervivientes.
- Pasadas anteriores: P1 CHANGES_REQUESTED (C-1 pérdida de horas, C-2 log con nombre) y P2 CHANGES_REQUESTED
  (C-3 extra duplicada al deshacer una celda, C-4 orden de bloqueo, C-5 informe). Todo cerrado.

## Nivel de rigor
`critico`, declarado: fase RED, cobertura ≥ 90 %, mutación 60 % en [100, 300] con semilla 20261030 y e2e
informativa. El diff no toca `harness/rigor.local.json`. Tope del informe: 140 líneas.

## C1 · Portero: `ARNES_SIN_CACHE=1 bash harness/init.sh`, tal cual (lanzado antes de escribir nada)
- **exit 0, `ENTORNO LISTO`.** Suites:
  - raíz: 2565 passed, 50 skipped (1837 s).
  - sv1 74; sv2 579/1 skip; sv3 3140/2 skip (81 s); **sv4 4574/1 skip (1579 s)**; sv5 2024/1 skip.
- `[OK] PUERTA COBERTURA: 99.1% de 441 líneas cambiadas cubiertas (437/441, umbral 90% (del nivel critico)…)`.
- `[OK] PUERTA TAMAÑO: … (requirements 124/150, design 250/250, impl 215/220, review 139/140)` (el de la pasada 2).
- `PUERTA CARRIL: N/A` y `CAPA E2E: N/A`.
- Avisos: ruff con 1335. Son 6 más que en la pasada 2, por los tests nuevos (UP037, I001…). `infra` no tiene tests.

## C-3, cerrado: las líneas con snapshot con marcas no se normalizan
- **Cómo.** `undo_last` apunta en `con_marcas` (l. 4155, 4173-4174) las líneas restauradas por un snapshot que
  lleva `_REG_UNDO_MARCAS`, y `_sin_partir` recibe `reinsertadas - con_marcas` (4187). Ese snapshot es el estado
  previo completo: `horas`, `horas_orig` y `extra_auto`, coherente con su pareja.
- **Mis reproducciones, sobre este código:**
  - La de la pasada 2 (`scratchpad\repro_f089\test_repro_celda_extra_auto.py`): 3 PASS. X vuelve con
    `extra_auto` True y 2 h, y el parte queda en **7.0**, sin junta, con X superviviente y con X absorbida.
  - Las de la pasada 1: 3 PASS (10 h).
- **La pregunta del líder.** ¿Qué pasa con una línea con marcas que era superviviente y absorbió horas, si el
  snapshot no lleva lo absorbido?
  - Lo absorbido vuelve a su dueña: `_separar_una` la reinserta con su `fila_completa`, sus propias horas.
  - La suma de la superviviente se pisa dos veces: primero con la entrada y después con su snapshot (lo de antes
    de U). No hay doble cuenta.
  - Lo fijan `celda_edit-sup-False` y `celda_edit-sup-True` del invariante.
- **Otros casos que miré, sin hallazgo:**
  - Línea con marcas restaurada partida (4/6) cuya `extra_auto` borró la separación o sv3: lo trabajado cuenta
    por `horas_orig` y el recálculo R24 la vuelve a crear.
  - `registro_clase` sobre la `extra_auto`: la extra vuelve automática por el snapshot, y la base, que es de la
    junta y no lleva marcas, se normaliza (`registro_clase-sup/abs-True`).
  - Snapshot omitido por congelación: no entra en `con_marcas`, y su junta ya se omite en `_separar_una`.
  - `celda_edit` con líneas creadas: F-049 solo crea una línea si en la celda no hay ninguna de su tipo
    (`edicion_celda.py:195-198`), así que en el momento de U una creada no tiene con quién juntarse.
- **Design §7**, enmienda fechada «ciclo 2, C-3».

## El invariante nuevo (`tests/test_f089_invariante_deshacer.py`, 39 tests)
- **Cobertura.** Las 9 acciones salen de las 12 llamadas a `self._record_undo` de `parte_repository.py`:
  - `empleado` tiene 4 llamadas, con el mismo `_reg_snapshot`.
  - `registro_hora` y `registro_clase` comparten una.
  - Casos: 9 acciones × {superviviente, absorbida} × {con, sin `extra_auto`} son 36, más 2 de la extra
    materializada y la reproducción.
  - Lo ejecuté con `test_f089_deshacer.py`: 72 passed.
- **Qué comprueba**, línea a línea:
  - cada línea viva no automática vuelve con su tipo, su incidencia y lo trabajado;
  - ninguna automática vuelve manual;
  - no aparece ninguna automática nueva.
  - Es más fuerte que la suma del parte.
  - RED real: fallaron justo los 5 de C-3 (`extra automatica vuelta manual`).
- **Fidelidad de `_juntar_como_sv3`** frente a `planificar_juntas` y al paso 5 bis.
  - La clave es la de `clave_guardada`.
  - Junta todos los grupos del parte en UNA entrada, como `nueva_entrada` por documento.
  - El estado y las filas salen de ANTES del revert, como `previas` en el 3 bis.
  - Las `extra_auto` de la absorbida se borran (los `sobran` del paso 6) y la superviviente reutiliza las suyas.
  - Diferencias, sin efecto en las horas:
    - fuerza el papel de la tocada, que en la realidad es posible con otro `line_index`;
    - no aplica las marcas de R6 ni la suma de `horas_extra_leidas`;
    - no filtra parte aprobado ni `congelada_por_pareja`;
    - la rama «sin» de la partida usa `partida` y no `partida_leida`, aunque todas tienen `partida_ide`.
  - Deshacer pisa la superviviente desde la entrada, así que su reparto tras la junta no cuenta. Las marcas y
    los filtros ya los fijan los tests de sv3 (R3, R5, R6, R15).
- **«Imposible» en `registro_clase`: válido.**
  - Tras la acción, la línea es incidencia o tiene `horas` None (`_aplicar_clase`, l. 861-878; D3), y
    `clave_guardada` excluye las dos (`juntar_lineas.py:115-122`). `corregir_clase` lo hace igual.
  - Una acción posterior que le devuelva horas se deshace antes (la pila es LIFO).
  - Se prueba con la tocada fuera de la junta y la junta ligada por el parte, en las 4 combinaciones.

## C-4, cerrado: el parte antes que sus líneas
- **Orden.** `_juntas_ligadas` bloquea los partes (`_sql_bloqueo_documentos`, l. 4328) antes que sus líneas
  (4334), y después lee las juntas.
  - Es el orden de F-061 (`borrar_linea`, restaurar), así que un deshacer ya no se cruza con ellos.
  - Los partes que añade el cierre transitivo los bloquea después `_separar_juntas`, pero solo cada uno el suyo:
    no forman ciclo.
- **Frente a sv3.** sv3 bloquea solo `parte_registros` (`FOR UPDATE OF`, `sqlalchemy_parte_repository.py:844`) y
  no escribe `parte_documents`. El deshacer toma los partes sin esperar y espera a sv3 en las líneas, así que la
  ventana de O5 sigue cerrada y no hay ciclo.
- **Test con dientes.** `test_f089_c4_bloquea_el_parte_antes_que_sus_lineas` falló en RED con `assert 4 < 2`.
  El de O5 sigue en verde.
- **Frontera.** azure-apps `555ef44`: solo `partes.md` §4.5, commit aparte y sin push. `main` va 6 por delante,
  con commits de otros proyectos (F-026, F-070) que el push del humano también llevará.

## C-5 y O7, cerrados
- **C-5.** «Verificación» y «Evidencias» citan la misma ejecución (sobre `dd50522`, exit 0) y cuadran entre sí y
  con «Ciclo 2»: cobertura 99,1 % (437/441), sv4 4574 passed, los mismos tamaños y 112 tests nuevos en sv4
  (72 + 39 + 1).
- **O7.** El comentario de la rama sin `horas` (l. 4422-4423) dice que esas entradas no existen en producción.

## Checkpoints
- **C1** [x] El portero entero sin caché: exit 0 y todas las suites en verde (arriba).
- **C2** [x] Una sola feature activa, `in_review`. [x] Su rama. [x] `current.md` al día. [x] `history.md` intacto.
- **C3**
  - [x] Hexagonal sin cambios de capa. [x] Primera línea con la ruta. [x] Sin `print` ni secretos.
  - [x] Logs sin nombres. [x] Ningún gemelo tocado.
- **C3 bis / C3 ter** N/A: no entra ningún documento de fuera ni se registra ninguna conversación.
- **C3 quater** [x] azure-apps `838c2e1`, `f0bd9a8` y `555ef44`: solo `partes.md`, en commits aparte y sin push.
- **C4**
  - [x] R1-R30 con tests trazables y en verde; R20 y R21 ya incluyen el invariante de las 9 acciones.
  - [x] Sin red ni base real. [x] Los dobles imitan al real (O3, pasada 2).
- **C4 bis**
  - [x] `critico`. [x] RED con salida real en P1, en el ciclo 1 y en el ciclo 2.
  - [x] Cobertura del 99,1 %. [x] «Evidencias» completas y coherentes.
  - Pendiente de la pasada de evidencias: mutación (T18), RM1-RM7 y supervivientes. Para RM7, el orden de
    bloqueo lo fijan los tests o5 y c4. La e2e es N/A.
- **C4 ter** N/A: `init.sh` no señala rutas sensibles.
- **C5** [x] T1-T17 y T21 con su commit, y los ciclos 1 y 2 en commits `F-089 ciclo N: …`. [x] Árbol limpio.
  - T18 va en la campaña. T19-T20 (M1, M0) son MANUAL, tras desplegar.

## Requisitos → tests
- **De la pasada 1:** cada R1-R29 tiene sus `test_f089_rN_*`, y R30 los guardianes de gemelos.
- **Ciclo 1:** `test_f089_c1_*`, `c2_*` y `o5_*` en sv4; `c1_entrada_superviviente_…` y `o3_*` en sv3.
- **Ciclo 2:** `test_f089_c3_invariante_accion_junta_y_deshacer` (38 casos), `c3_reproduccion_del_reviewer_…`
  y `c4_bloquea_el_parte_antes_que_sus_lineas`.

## Observaciones (no bloquean)
- **O1, O4, O6 y O8**, como en las pasadas 1 y 2: log de omitidas con `description` (anterior a F-089), carga
  de DA3 (a mirar en M1), nombres de los guardianes adaptados y lotes de 1000 partes en sv3.
- **O2.** ruff sube a 1335 avisos: 6 nuevos, de los tests del ciclo 2. Se arreglan solos con `--fix`.
- **O9.** `design.md` está justo en su tope (250/250). Una enmienda más tendrá que recortar algo.

## Automejora (propuesta, no aplicada)
- La de la pasada 2 se confirma: `CHECKPOINTS.md` C4 debería pedir el invariante de deshacer sobre TODAS las
  acciones de `undo_log`. Aquí cerró C-3 y deja fijado el caso para siempre.
- `reviewer.md`: cuando un arreglo se salta un paso para cierto tipo de snapshot o fila, pedir la lista de
  tipos con su caso o con el motivo escrito de «imposible», como hizo aquí el implementer.

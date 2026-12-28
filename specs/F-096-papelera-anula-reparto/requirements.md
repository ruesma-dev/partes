<!-- specs/F-096-papelera-anula-reparto/requirements.md -->
# F-096 · Requisitos

Pedida por el humano el 2026-12-17 («hazlo»). Un reajuste de reparto de F-046 (`reparto_pendiente`)
sigue vivo después de mandar a la papelera una línea de su grupo, y solo caduca en la siguiente
pasada de sv3, que corre cuando entra otro parte. Caso real: reparto 3 (0678, 18-11), línea 25663
de la 0721 a la papelera el 2026-12-17 a las 08:54 UTC; `obsoleto` a las 11:54 UTC, cuando entró
otro parte. Toca **sv4** (anula, bloquea y comprueba) y **sv3** (foto y guarda). Rigor `critico`.
Decisiones D1–D7 en `design.md` §9; los requisitos siguen la opción recomendada de cada una.

**Lo que ya había** (medido en el código, design §2): «Aplicar» ya devolvía 409 en el caso real
(«faltan líneas del día»: 25663 está en `ids_grupo`), pero con la comprobación y el CAS en dos
transacciones distintas; y el aviso seguía bloqueando el día hasta la pasada de sv3.

## Glosario

- **Grupo**: líneas de un recurso en una fecha, de cualquier obra (F-045). **`ids_grupo`**: los
  ids que sv3 guardó en el reparto al proponerlo.
- **Reparto anulable**: `pendiente` o `rechazado`. **En curso**: `aplicando`. **Fuera** de F-096:
  `aplicado`, `materializado`, `mantenido`, `obsoleto`.
- **Salir del grupo**: que una línea de `ids_grupo` pase a la papelera o que su parte deje de
  estar activo, por cualquiera de las acciones de R2.
- **Foto**: por cada id de `ids_grupo`, las horas, el tipo de hora y el estado en Sigrid que la
  pasada de sv3 dejó escritos al proponer (clave `foto` del JSON `cambios`).

## sv4: anular al sacar una línea del grupo

- **R1.** CUANDO una línea cuyo id está en `ids_grupo` de un reparto anulable sale del grupo, sv4
  debe pasar ese reparto a `obsoleto` en la MISMA transacción que la saca. (capa: integración)
- **R2.** R1 debe cumplirse en: línea a la papelera (`borrar_linea`), parte a la papelera
  (`delete_document`), obra a la papelera (`soft_delete_obra`), trabajador a la papelera
  (`soft_delete_worker`), deshacer una celda que manda sus creadas a la papelera
  (`_deshacer_creadas`), deshacer «Recuperar parte» (`_deshacer_reactivados`) y borrado definitivo
  de una línea o un parte que aún estaba activo. (capa: integración)
- **R3.** Vaciar la papelera, y el borrado definitivo de lo que ya estaba en ella, no deben tocar
  ningún reparto (sus líneas ya salieron del grupo al ir a la papelera). (capa: integración)
- **R4.** Una línea que sale y NO está en `ids_grupo` (añadida después de la propuesta, o extra
  automática de lo libre, que sv3 rehace en cada pasada) no debe anular nada. (capa: unit)
- **R5.** Los repartos `aplicado`, `materializado`, `mantenido` y `obsoleto` no deben cambiar por
  ninguna acción de R2. (capa: integración)
- **R6.** SI alguna línea que la acción saca está en `ids_grupo` de un reparto `aplicando`,
  ENTONCES la acción entera debe rechazarse (409 en las rutas JSON; redirección con el motivo en
  el formulario del parte) sin mandar nada a la papelera ni tocar ningún reparto. (capa: integración)
- **R7.** La anulación debe ser CAS (`WHERE estado IN ('pendiente', 'rechazado')`): si sv3 u otro
  usuario ya lo cambió, no se toca y la acción sigue adelante. (capa: integración)
- **R8.** Antes de anular, la acción debe tener bloqueados (`FOR UPDATE`, por id ascendente, el
  `_bloquear_documentos` de F-061) los partes de las líneas que saca; las rutas que hoy no lo
  hacen (`delete_document`, `soft_delete_obra`, `_deshacer_reactivados`, borrado definitivo)
  lo ganan. (capa: integración)
- **R9.** El reparto anulado debe guardar en `resultado.anulado` quién (`_actor`), cuándo, la
  acción y los ids que salieron, sin borrar reservas ni respuesta de sv5; y un INFO en el log con
  reparto, recurso, fecha e ids, sin nombres ni DNIs. No entra en `undo_log`. (capa: integración)
- **R10.** CUANDO la acción anula ≥ 1 reparto, sv4 debe pedir UN recálculo con motivo
  `anula_reparto`: con seguimiento (el compartido de F-049) para los partes que conservan líneas
  activas de esos grupos y que la acción no tocó; si no hay ninguno y quedan líneas del grupo en
  un parte tocado, sin seguimiento con ese parte; si no queda ninguna, ninguno. Los dos deshacer
  de R2 no piden otro: ya piden el suyo. (capa: integración)
- **R11.** La respuesta JSON de la acción debe incluir `repartos_anulados` (ids, lista vacía si
  ninguno) y, si se pidió, `recalculo`; la redirección del parte lo dice en su mensaje. (capa: integración)
- **R12 · Caso real.** Grupo sintético de reparto 3: base 0678 `omitido` 8 h y su extra automática
  `registrado` 2 h (cambios 8 → 4 y 2 → 6) y una línea libre de otra obra con 9 h. Al mandar la
  libre a la papelera: el reparto queda `obsoleto`; el preflight de aprobar la 0678 no trae
  `repartos` ni la excluye por `reparto_pendiente`; aprobar el parte de la 0678 no lo rechaza la
  R36 de F-046; las vistas no la marcan; y un «Aplicar» con el id viejo da 409 sin llamar a sv5.
  Todo sin pasada de sv3. (capa: integración)
- **R13.** Editar horas, tipo o código de hora, fecha, obra o trabajador de una línea del grupo NO
  debe anular el reparto (D4): lo protegen R16 y la pasada de sv3 que esas rutas ya piden. (capa: integración)

## sv4: restaurar

- **R14.** CUANDO se restaura de la papelera una línea o un parte cuyo reparto se anuló, el
  reparto debe seguir `obsoleto` (no se resucita); el recálculo con seguimiento que ya pide la
  restauración (F-089 R17) deja que sv3 proponga otro si procede. (capa: integración)

## sv4: «Aplicar» sin carreras

- **R15.** `iniciar_aplicacion` debe hacer en UNA transacción, con los partes de las líneas
  activas del grupo y de `ids_grupo` bloqueados como en R8, todas sus comprobaciones (las de
  F-046 R33 y R16), la de partes en espera (F-043), el CAS a `aplicando` y la reserva de ids. La
  llamada a sv5 sigue fuera de esa transacción. (capa: integración)
- **R16.** CUANDO el reparto trae `foto`, «Aplicar» debe comprobar que cada línea de la foto
  sigue con las mismas horas (tolerancia 1e-6), el mismo tipo de hora y el mismo estado en
  Sigrid (los dos normalizados como `_estado_norm`); SI alguna difiere, ENTONCES 409 con «la línea
  N cambió desde la propuesta: espera al recálculo» sin tocar nada ni llamar a sv5. (capa: unit)
- **R17.** SI el reparto no trae `foto` (los anteriores a F-096: hoy los ids 1 y 2), ENTONCES
  «Aplicar» debe hacer solo las comprobaciones de F-046 y dejar un WARNING. (capa: integración)
- **R18 · Carrera.** Con borrar y «Aplicar» sobre el mismo grupo en cualquier orden, el resultado
  debe ser uno de dos: línea en la papelera, reparto `obsoleto` y sv5 sin llamar; o reparto
  `aplicando` y borrado rechazado (R6). Nunca sv5 con una línea ya en la papelera. (capa: integración)
- **R19.** sv4 no debe calcular la firma de sv3 ni importar nada de sv3: solo compara columnas
  guardadas con la foto que sv3 escribió. (capa: unit)

## sv3: foto y guarda al proponer

- **R20.** CUANDO sv3 propone un reparto, `cambios` debe incluir `foto`: por cada id de
  `ids_grupo`, `horas` = las `horas_norm` de su ajuste si es una ordinaria libre ajustada por el
  ideal y, si no, las horas leídas; `tipo_hora` y `sigrid_estado` leídos. (capa: unit)
- **R21.** Tras una pasada sin cambios concurrentes, la foto de cada reparto nuevo debe coincidir
  con lo que queda escrito para esos ids (`RepositorioFake`). (capa: integración)
- **R22.** `_enriquecer` y `guardar_repartos` deben conservar `foto` en el JSON guardado. (capa: unit)
- **R23.** SI al guardar un `pendiente` nuevo alguna línea de su `ids_grupo` está en la papelera
  o su parte no está activo, ENTONCES no debe nacer: WARNING con recurso, fecha e ids y el
  contador `repartos_descartados` del resultado de `conciliar_todos`. (capa: integración)
- **R24.** `decidir_grupo`, `firma_grupo`, la máquina de estados de F-046 y la regla «nunca
  `aplicando`/`aplicado` a `obsoleto`» no deben cambiar (sus tests pasan sin tocarlos). (capa: unit)

## Lo que no cambia, esquema y documentación

- **R25.** No cambian: el reparto ponderado (F-045), el reajuste ya aplicado o materializado, sv5,
  las reglas gemelas de congelación (F-024), el formato del mensaje «recalcular» (motivo nuevo
  solo de traza), sv1, sv2 e `infra/`. Los tests de F-045, F-046, F-061 y F-089 pasan sin
  tocarlos salvo lo que R11 añade a las respuestas. (capa: integración)
- **R26.** El docstring de los estados de `reparto_pendiente` debe decir que sv4 también lo pasa a
  `obsoleto` (F-096), igual en las dos copias de `orm_models.py` (gemelo de F-010); sin columnas
  nuevas. (capa: unit)
- **R27.** `docs/ARCHITECTURE.md`, `docs/referencia/partes-proyecto.md` §5.5 ter y
  `azure-apps/partes.md` deben describir la anulación, quién escribe `obsoleto`, la foto y el
  motivo `anula_reparto`. (capa: unit — lo comprueba el reviewer, C3 quater)
- **R28.** Ningún log, JSON ni test de F-096 lleva nombres ni DNIs. (capa: unit)

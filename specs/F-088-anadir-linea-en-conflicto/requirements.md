# F-088 · Al registrar en Sigrid, un conflicto se puede pisar, dejar o añadir como segunda línea — Requisitos

**Servicios**: sv5 (escritura: «añadir» inserta sin tocar la línea que choca) y sv4 (modal, envío y
traza). Sin esquema ni colas nuevas; el contrato sv4 → sv5 gana un campo opcional. **Rigor
crítico** (`design.md`, cabecera). **Petición del humano (2026-12-02, literal)**: «cuando se
registra un parte en sigrid, ahora esta la posibilidad de pisar o cancelar si ya hay una linea para
un item dado. hay que poner la psoibilidad de añadir la linea a mayores y que haya 2 lineas. por
defecto se queda marcada la opcion de pisar».

**Escrito con las recomendaciones de `design.md` §11** (D1–D7 en (a)). Si el humano elige otra
opción, el líder enmienda los R afectados antes de implementar (cada decisión nombra los suyos).

## Glosario

- **Conflicto**: lo que hoy `pisado.choques` ofrece para confirmar (F-053): línea(s) AJENAS de un
  parte En registro, mismo recurso, día y código de hora (en obra agrupada, también la misma
  partida), con horas, ni de esa línea del portal ni el ajuste de una franquicia, que no es
  incidencia ni está enlazada. Su **clave** es `recurso|fecha|horide` (`clave_conflicto`); sv4 la
  manda con el prefijo de su obra (`<obra>::<clave>`, F-022).
- **Pisar** (F-053, sin cambios): las que chocan se ponen a 0 y se escribe la nueva.
- **No registrar**: la nueva no se escribe y queda `conflicto` en el portal (hoy, casilla sin marcar).
- **Añadir** (nuevo): la nueva se escribe con el `INSERT` de siempre y las que chocan no se tocan:
  en Sigrid quedan las dos y el día suma las dos.

## sv5 · registro (`registro_pipeline.py`, `pisado.py`)

R1. CUANDO `ejecutar` recibe una clave en `anadir_claves` y, evaluado bajo el lock, esa clave sigue
siendo un conflicto, el sistema debe insertar las líneas nuevas de esa clave con `stmt_insert_linea`
sin `pisadas` y no emitir ninguna sentencia sobre las líneas que chocan. (capa: unit)

R2. CUANDO se añade, tras escribir y releer, las líneas que chocaban deben conservar su `can` y su
`tot` (doble `SigridFake`) y `anuladas` no debe contarlas. (capa: unit)

R3. CUANDO una línea añadida se confirma al releer, el sistema debe devolverla en `escritas` con
`junto_a` (ides de las líneas con las que convive, ordenados y sin repetir) y `motivo`
`anadida: convive con la linea N del parte P; no se piso` (plural con varias; sin tildes, sin nombres
ni DNIs, 255 caracteres como mucho), y la clave en `ResultadoRegistro.anadidas`. (capa: unit)

R4. SI una clave viene a la vez en `pisar_claves` y en `anadir_claves`, ENTONCES el sistema no debe
escribir sus líneas (salen en `pendientes_confirmacion`, como «no registrar») y debe dejar un WARNING
`[registro] decision_ambigua clave=…`. Si esa clave no es conflicto al evaluar, no hay líneas que
retener: se tratan como si la clave no viniera (R5) y no hay WARNING. (capa: unit)

R5. CUANDO una clave de `anadir_claves` no es conflicto al evaluar (ya no choca o no existe), el
sistema debe tratar sus líneas como si la clave no viniera: se escriben o se omiten por su regla,
sin `junto_a` ni `motivo` de añadida. (capa: unit)

R6. MIENTRAS rija D1 = (a), las omisiones de hoy deben prevalecer sobre `anadir_claves`:
`parte_cerrado`, `incidencia_en_sigrid` y `linea_enlazada` se omiten aunque su clave venga para
añadir. (capa: unit)

R7. Una línea añadida debe pasar la guarda de parte abierto y la relectura de F-034: si no entra,
sale `omitida` con el motivo de siempre (`parte_no_abierto: …` o `no_escrita: …`) y sin `junto_a`.
(capa: unit)

R8. CUANDO una línea añadida se confirma al releer, el sistema debe emitir un INFO `[registro]
anadida registro_id=… hmores_ide=… hmoide=… junto_a=… origen=… usuario=…` (con `origen_linea` de
cada una que convive), sin nombres, DNIs ni `tex`. (capa: unit)

R9. CUANDO ninguna clave viene en `anadir_claves`, las sentencias, el resultado y los logs de
«pisar» y de «no registrar» deben ser idénticos a los de antes de F-088 (caracterización con los
ejemplos de `test_f053_pipeline_pisado.py`). (capa: unit)

R10. En una obra agrupada (F-072), «añadir» debe aplicarse igual, con los choques de la misma
partida. (capa: unit)

R11. CUANDO se reaprueba una línea ya añadida, el sistema debe darla `ya_registrado` por su synckey
y no ofrecer conflicto. (capa: unit)

R12. CUANDO otra línea del portal del mismo recurso, día y código se aprueba después, el conflicto
debe listar la línea que ya había y la añadida (las dos chocan, sin memoria de la decisión anterior,
D3). (capa: unit)

## sv5 · contrato y canal en cola

R13. `PeticionIn` debe admitir `anadir_claves: list[str]` (por defecto vacía); un cuerpo sin el
campo se comporta como hoy, y `resultado_a_dict` debe incluir `anadidas`. (capa: unit)

R14. El consumidor de `q-transfer` debe registrar sin pisar ni añadir aunque el sobre traiga
`anadir_claves`. (capa: unit)

## sv4 · envío (`web/app.py`, `reparto_obras.py`, `transfer_queue_publisher.py`)

R15. CUANDO llega `/api/aprobar/ejecutar` con `anadir_claves`, el sistema debe repartirlas por obra
con `repartir_claves` y mandar a sv5 las de cada obra en `anadir_claves` de su payload; con varias
obras, una clave sin prefijo ⇒ 422 sin llamar a sv5 ni marcar nada. (capa: unit)

R16. SI una misma clave (con su prefijo) viene en `pisar_claves` y en `anadir_claves`, ENTONCES
`/api/aprobar/ejecutar` debe responder 422 sin llamar a sv5 ni marcar nada. (capa: unit)

R17. CUANDO llega `/api/aprobar/encolar` con `anadir_claves` no vacía, el sistema debe responder 422
sin publicar (como con `pisar_claves`), y el publicador debe escribir siempre `anadir_claves: []`
en el sobre. (capa: unit)

R18. `agregar_ejecucion` debe concatenar `anadidas` de las obras como concatena `pisadas`. (capa: unit)

R19. CUANDO sv5 devuelve una escrita con `motivo`, `marcar_registros_sigrid` debe dejarla
`registrado` con ese motivo en `sigrid_motivo` (recortado a 255); sin `motivo`, como hoy. (capa: unit)

R20. El motivo de una línea en `conflicto` debe decir `hay que decidir si se pisan, se anade la
nueva o no se registra` y el estado del listado del modal `decide si se pisa, se anade o no se
registra`. (capa: unit)

## sv4 · modal (`static/app.js`)

R21. `conflictosHtml` debe pintar por conflicto tres opciones excluyentes (radio, un `name` por
conflicto, `value` con su clave con prefijo): «Pisar», «Añadir (quedan las dos)» y «No registrar»,
con «Pisar» elegida por defecto. (capa: unit)

R22. El texto de cada conflicto debe explicar las tres opciones (pisar pone a 0 y no borra; añadir
no toca la de Sigrid y Sigrid sumará las dos; no registrar deja la nueva sin escribir) y mostrar
cuántas horas quedarían ese día con ese código si se añade (suma de `lineas[].can` + `nueva_can`).
(capa: unit)

R23. `decisionesConflictos(caja)` debe devolver `{pisar: [...], anadir: [...], dejar: [...]}` con
las claves (con prefijo) según la opción elegida, y los dos modales (el de aprobar y el de resultado) deben usarla. (capa: unit)

R24. `planEnvio` debe mandar por `ejecutar` toda obra con alguna clave de pisar o de añadir, y por la
cola la que no tiene ninguna; `confirmar` manda `pisar_claves` y `anadir_claves` de esas obras.
(capa: unit)

R25. El botón del modal de aprobar con conflictos debe decir «Registrar con lo elegido» y el del de
resultado «Aplicar lo elegido»; en el de resultado, sin nada que pisar ni añadir, cierra y recarga
como hoy. (capa: unit)

R26. En el modal de resultado, un conflicto que el humano dejó en «No registrar» en el modal anterior
debe salir con «No registrar» elegida; uno que no estaba, con «Pisar». (capa: unit)

R27. `resultadoHtml` debe decir `N linea(s) anadidas junto a las que ya habia en Sigrid` con
`anadidas` y marcar «(añadida junto a la linea N)» en cada escrita con `junto_a`. (capa: unit)

R28. El control de los conflictos debe seguir fuera del pliegue de la obra (F-022). (capa: unit)

## Documentación

R29. `docs/ARCHITECTURE.md` (doble canal y semántica 16) y `azure-apps/partes.md` deben describir
`anadir_claves`, `anadidas`, `escritas[].junto_a`/`motivo` y que «añadir» solo viaja por HTTP
síncrono. (capa: unit: un test busca esos nombres en `ARCHITECTURE.md`; `azure-apps`, el reviewer)

## Fuera de alcance

Ofrecer «añadir» en lo que hoy se omite (D1 b/c); el reajuste por reparto (F-046) sigue rechazando
una extra nueva que choca (`MOTIVO_CHOQUE`); selectores «todas» en el modal; cambiar el valor por
defecto según de quién es la línea que choca (D7 b); guardar la decisión en `partes` (D3 b).

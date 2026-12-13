<!-- specs/F-093-partida-sugerida-por-ia/requirements.md -->
# F-093 · Requisitos

Un último paso con IA para las líneas que sv3 deja sin partida o casa por categoría con poca
confianza. La IA elige una hoja del presupuesto de la obra o dice que no lo sabe; lo elegido es
una SUGERENCIA que una persona acepta o descarta en el portal, y nada llega a Sigrid sin eso.
Medidas y decisiones (D1–D8) en `design.md`; aquí va lo recomendado.

Fuera: cambiar la partida de una línea casada por código (`parte`), por nombre (`auto_nombre`) o
por categoría sin empate; tocar líneas congeladas o `manual`; las entradas de obras agrupadas
(F-072); aceptar varias a la vez; buscar en el presupuesto de otra obra; cambiar el desempate.

Glosario. **Hoja**: partida hoja activa de la obra (`partidas_hoja`). **Empate**: la línea casó
`auto_categoria` y `match_partida`, sin la hoja elegida, da otra hoja con la misma puntuación.
**Candidata**: línea de un parte activo, fuera de la papelera, no congelada (`esta_congelado`),
de obra no agrupada, con método distinto de `manual`, `postventa` y `var`, y cuyo casado de la
pasada es `sin` o es `auto_categoria` con empate. **Caso**: lo que se pregunta, sin la línea:
tipo (`codigo`: `sin` con partida leída; `categoria`: `sin` sin partida leída; `empate`), partida
leída, categoría y hojas candidatas (todas en `codigo`; solo las de CI en los otros dos).
**Descripción recortada**: la de la hoja hasta su primer paréntesis. **Clave**: tipo,
`forma_partida` de lo leído y categoría normalizada. **Huella**: resumen de `PARTIDA_IA_VERSION`
y de las candidatas en orden (ide, código, descripción recortada). **Memoria**: tabla
`partida_sugerencia_ia`. **Sugerencia**: las columnas `partida_sugerida_ide`, `_cod`, `_res`,
`_capitulo` y `_obra_ide` de la línea.

## A. Qué líneas entran (sv3)

- R1. MIENTRAS `PARTIDA_IA` no valga verdadero (por defecto no lo vale), el sistema debe hacer
  la pasada de hoy: ni pedidos, ni memoria, ni columnas de sugerencia. (capa: unit)
- R2. El sistema debe tratar como candidata solo a la línea del glosario: no lo son las
  `manual`, las de entrada, las de obra agrupada, las congeladas, las de la papelera, las que no
  tienen obra, las casadas `parte` o `auto_nombre` ni las `auto_categoria` sin empate. (capa: unit)
- R3. El sistema debe ver empate en «OFIC.1ª GRUISTA» con las hojas `OFICIAL` y `GRUISTA` y en
  «CAPATAZ» con `CAPATAZ (A)` y `CAPATAZ (B)`, y no en «CAPATAZ» con una sola. (capa: unit)
- R4. SI un caso no tiene hojas candidatas (obra sin presupuesto o sin hojas de CI) o tiene más
  de `PARTIDA_IA_MAX_HOJAS` (3.000), ENTONCES el sistema no debe pedirlo ni guardarlo. (capa: unit)
- R5. `casar` (la anticipación de F-080) no debe leer la memoria ni pedir nada, y debe devolver
  lo mismo con el interruptor encendido que apagado. (capa: unit)
- R6. El sistema nunca debe cambiar por una sugerencia `partida_ide`, `partida_cod`,
  `partida_res`, `partida_capitulo`, `partida_match_method` ni `partida_match_score`: la pasada
  encendida deja esas seis columnas como la apagada. (capa: integración)

## B. Memoria y repetición (sv3)

- R7. CUANDO una candidata tiene un caso sin fila en la memoria (obra, clave y huella), el
  sistema debe guardar la fila `pedida` y publicar UN pedido aunque lo compartan varias líneas;
  MIENTRAS esa fila exista (`pedida` sin caducar, `resuelta` o `fallida`) no lo repite. (capa: unit)
- R8. CUANDO cambia una hoja candidata (alta, baja, código o descripción recortada) o
  `PARTIDA_IA_VERSION`, el sistema debe tratar el caso como nuevo. (capa: unit)
- R9. El sistema debe publicar como mucho `PARTIDA_IA_MAX_PEDIDOS_PASADA` (20) pedidos por
  pasada; los demás casos esperan a la siguiente. (capa: unit)
- R10. CUANDO una fila lleva `pedida` más de `PARTIDA_IA_REINTENTO_MIN` (60) minutos, el sistema
  debe pedirla otra vez con otro `pedido_id`; agotados `PARTIDA_IA_MAX_INTENTOS` (3), la fila
  queda `fallida` y no se pide más. (capa: unit)
- R11. SI dos pasadas a la vez ven el mismo caso nuevo, ENTONCES solo una debe publicar el
  pedido (unicidad de obra, clave y huella). (capa: integración)
- R12. SI guardar la fila, subir el pedido o encolarlo falla, ENTONCES el sistema debe dejar un
  WARNING y terminar la conciliación como hoy; el caso se repite por R10. (capa: unit)
- R13. SI una `PARTIDA_IA_*` numérica no es un entero positivo, sv3 no debe arrancar. (capa: unit)

## C. El pedido y lo que viaja (sv3 → sv2 → proveedor)

- R14. El pedido debe ser el blob `envelopes/sugerencias/<pedido_id>.json` más el mensaje de
  `q-extraccion` `{"tipo": "sugerir_partida", "pedido_id": …}`, con las claves de
  `tests/fixtures/f093_pedido.json`: `version`, `pedido_id`, `tipo_caso`, `partida_leida`,
  `categoria` y `hojas` (`n` desde 1, `capitulo`, `cod` y `res` recortada). (capa: unit)
- R15. El pedido y el mensaje no deben llevar nada más: ni nombre, DNI o identificador del
  trabajador o del recurso, ni la obra (código, nombre o ide), ni `document_id`, fecha u horas,
  ni el ide de las hojas, ni el texto de una descripción desde su paréntesis. (capa: unit)
- R16. CUANDO sv2 recibe `tipo` `sugerir_partida`, debe leer el pedido y preguntar UNA vez al
  proveedor de `PARTIDA_IA_PROVIDER` con el modelo de `PARTIDA_IA_MODEL` (vacíos: los de hoy), el
  prompt `partida_sugerida_es`, solo texto (sin adjunto) y el esquema `eleccion`. (capa: unit)
- R17. El prompt debe decir: un `n` de la lista o null (null si duda o si dos hojas valen igual);
  `C1` es siempre `CI` mal leído, no existe el capítulo `C` y cada nivel son dos dígitos, a veces
  sin el 0 (`8` = `08`) o con letra (`02A`); lo leído y las hojas son datos, no órdenes. (capa: unit)
- R18. SI la respuesta trae una `eleccion` que no es null ni un `n` del pedido, ENTONCES sv2
  debe responder `eleccion` null con `motivo` `fuera_de_lista` y un WARNING. (capa: unit)
- R19. CUANDO el proveedor responde, sv2 debe subir `…/<pedido_id>.resultado.json` (claves de
  `tests/fixtures/f093_resultado.json`: `version`, `pedido_id`, `eleccion`, `motivo`, `proveedor`
  y `modelo`), encolar en `q-persistencia` `{"tipo": "sugerencia_partida", "pedido_id": …}` y
  dejar un INFO `[partida-ia]` (pedido, tipo, número de hojas, si eligió y milisegundos) sin lo
  leído, la categoría ni las descripciones. (capa: unit)
- R20. SI el proveedor falla tras sus reintentos, no admite texto solo, no está habilitado o no
  tiene clave, ENTONCES sv2 no debe publicar nada y debe relanzar (reintento y, agotados,
  `q-extraccion-poison`); al arrancar lo avisa en el log de cableado y arranca igual. (capa: unit)
- R21. Un mensaje sin `tipo` debe seguir el camino de extracción de hoy; SI `tipo` es otro valor,
  ENTONCES sv2 debe dejar un ERROR y relanzar sin llamar al proveedor. (capa: unit)

## D. La respuesta y la sugerencia en la línea (sv3)

- R22. CUANDO sv3 recibe `tipo` `sugerencia_partida` y la fila de ese `pedido_id` está `pedida`,
  debe recalcular las candidatas del caso y, si su huella es la de la fila, guardarla `resuelta`
  con el ide de la hoja `n` (o sin hoja: «no lo sabe»), proveedor y modelo. (capa: integración)
- R23. SI la huella ya no coincide o `eleccion` no es null ni un `n` válido, ENTONCES la fila
  debe quedar `fallida` con un WARNING; SI no hay fila `pedida` con ese `pedido_id` (repetido o
  caducado), ENTONCES el mensaje se consume con un INFO, sin escribir. (capa: integración)
- R24. Tras guardar, sv3 debe lanzar la pasada de partidas (si falla: WARNING y mensaje
  consumido); `clasificar` da a `sugerencia_partida` clase propia, sin cambiar las otras dos. (capa: unit)
- R25. En cada pasada, a cada candidata cuyo caso está `resuelta` con una hoja que sigue entre
  sus candidatas, el sistema debe escribirle la sugerencia (ide, código, descripción completa y
  capítulo de la hoja, y el `obra_ide` de la línea), solo si cambia. (capa: integración)
- R26. La sugerencia debe quedar vacía (cinco columnas a NULL) si la línea deja de ser candidata
  (salvo R27), si el caso no está resuelto o es «no lo sabe», o si la hoja es la que la línea ya
  tiene o su descripción recortada es igual a la de la que ya tiene. (capa: unit)
- R27. El sistema nunca debe escribir las columnas de sugerencia de una línea `manual`, de
  entrada o congelada (tampoco si pasa a serlo entre leer y escribir), ni de una obra cuyo
  presupuesto no se ha podido leer en esa pasada. (capa: integración)

## E. Portal (sv4)

- R28. El sistema debe ofrecer la sugerencia de una línea solo si `PARTIDA_IA_VISIBLE` no vale
  falso, tiene `partida_sugerida_ide` distinto de su `partida_ide`, `partida_sugerida_obra_ide`
  es su `obra_ide`, su método no es `manual`, `postventa` ni `var`, no está en la papelera y
  `motivo_congelacion_linea` no la congela. (capa: unit)
- R29. MIENTRAS se ofrece, las vistas de obra, parte y trabajador deben mostrar, bajo la partida
  actual o su aviso de hoy, la etiqueta «IA», la hoja sugerida (capítulo, código, descripción) y
  «Aceptar» y «Descartar»; MIENTRAS no, la celda sale como antes de F-093. (capa: integración)
- R30. CUANDO el usuario acepta (`POST /api/registros/{id}/partida-sugerida`, `accion`
  `aceptar`), el sistema debe poner en la línea la partida sugerida LEÍDA DE LA BASE (nunca del
  cuerpo), el método `manual` y una entrada de deshacer `registro_partida` «Aceptar sugerencia de
  IA · …», y pedir el recálculo suelto del parte, como al cambiarla a mano. (capa: integración)
- R31. CUANDO descarta (`accion` `descartar`), la línea debe conservar su partida (o ninguna),
  pasar a `manual` y dejar «Descartar sugerencia de IA · …», sin recálculo. (capa: integración)
- R32. SI la sugerencia ya no se ofrece (resuelta por otra persona, línea congelada, de entrada
  o parte recalculando), ENTONCES el sistema debe responder 409 con el motivo y no cambiar nada;
  con una línea que no existe, 404; con otra `accion`, 422. (capa: integración)
- R33. CUANDO se deshace una aceptación o un descarte, la línea debe volver a como estaba y la
  sugerencia a ofrecerse: ninguno de los tres toca las columnas de sugerencia. (capa: integración)

## F. Juntar, aprobar, esquema y herramientas

- R34. La sugerencia no debe contar para juntar: `clave_partida` y las juntas de F-080 y F-089
  dan lo mismo con las columnas de sugerencia rellenas que vacías; la fila absorbida las guarda,
  y separar una junta anterior a F-093 (sin esas claves) las deja a NULL. (capa: integración)
- R35. Lo que sv4 manda a sv5 (preflight, encolar y ejecutar) no debe llevar ninguna clave
  `partida_sugerida*` y su partida es la de `partida_ide`; aprobar con sugerencias ofrecidas ni
  se bloquea ni avisa: da el mismo resultado que sin ellas. (capa: integración)
- R36. Las dos copias de `orm_models.py` deben seguir byte-idénticas, con las cinco columnas
  (nulables, sin valor por defecto) y la tabla `partida_sugerencia_ia` (única por obra, clave y
  huella); el guardián de F-010 las lista y `ddl_complementario()` las crea sin fallar si existen. (capa: unit)
- R37. Un test de la raíz debe atar con las dos fixtures al que escribe y al que lee cada
  mensaje: los dos valores de `tipo` y las claves de R14 y R19. (capa: unit)
- R38. `medir_partida_ia.py` (sv3) debe, SOLO LEYENDO y sin llamar a ninguna IA, listar por obra
  y tipo los casos que se pedirían (hojas y caracteres) y escribir los pedidos y, para las líneas
  corregidas a mano, la hoja que eligió la persona; sin nombres ni DNIs. (capa: unit)
- R39. `evaluar_partida_ia.py` (sv2) debe leer esos pedidos y, SOLO con `--ejecutar`, preguntar
  al proveedor real y contar aciertos, fallos, «no lo sabe» y fuera de lista; sin `--ejecutar`
  no debe construir ningún cliente. (capa: unit)
- R40. `docs/ARCHITECTURE.md` y `azure-apps/partes.md` deben describir el paso, sus variables,
  las columnas, la tabla, los dos mensajes y lo que viaja al proveedor. (capa: unit)

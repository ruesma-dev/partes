<!-- specs/F-091-papelera-con-filtros/requirements.md -->
# F-091 · La papelera se filtra y «Vaciar» borra solo lo que se ve — Requisitos

**Servicio tocado: solo sv4** (`services/partes-front`). Rigor **`critico`** (disparador 2:
borrado definitivo en la base `partes` de producción). Diseño en `design.md`.

**Petición del humano** (2026-12-11): «filtrar papelera por obra y borrar solo mi obra» y, tras
la PARADA 1, «d2 vaciar, limpia lo que haya en la vista, si esta filtrado por algo, solo vacia
eso. añade filtros para otras columnas». **Ya decidido** (ficha de `harness/features.json`, no se
reabre): filtros combinables por obra (con «Sin obra»), fecha, trabajador, tipo y quién lo
borró; no hay obra asignada a cada usuario; la pantalla manda los ids visibles y el servidor
borra esos y ninguno más, comprobando que siguen en la papelera; lo que entra después de cargar
la página no se borra; trabajador y tipo vacían la tabla de partes; un parte cuenta en la obra
del parte; se conservan F-004 R12, F-019 R16 y F-061 R9 (este, limitado a los partes de las
líneas vaciadas). Los requisitos suponen la opción **recomendada** de D1–D6 (`design.md` §10).

## Glosario

- **Parte de la papelera**: fila de `parte_documents` con `deleted_at_utc` no nulo.
- **Línea suelta**: fila de `parte_registros` con `deleted_at_utc` no nulo cuyo parte NO está en
  la papelera de partes (la tabla «Líneas sueltas borradas» de hoy).
- **Firma** de un elemento: su `deleted_at_utc` tal como lo pintó la página.
- **Vive fuera**: `sigrid_estado` `registrado` o `dedicacion` (`congelacion.vive_fuera`).
- **Desfasado**: elemento pedido que, ya bloqueado, no existe, no está en la papelera (o la
  línea ya no es suelta), tiene otra firma o no cumple los filtros enviados.
- **Tope**: `MAX_IDS_VACIAR` = 5000 elementos (partes + líneas sueltas) por vaciado (D3).

## A. Filtros de la página (servidor, D1)

- R1. CUANDO se pide `GET /papelera` con `obra`, `desde`, `hasta`, `trabajador`, `tipo` o
  `borrado_por`, el sistema debe pintar en cada tabla solo las filas que cumplen TODOS los
  filtros con valor; uno vacío o ausente no filtra. (capa: integración)
- R2. El sistema debe filtrar por obra un parte con la clave de obra del parte
  (`_obra_key_for_doc`, la de `/obras` y «Borrar obra») y una línea suelta con la suya
  (`obra_key_for_registro`); `obra=sin-obra` («Sin obra») casa con los que no tienen obra.
  (capa: unit)
- R3. El sistema debe filtrar por fecha con `desde` y `hasta` inclusivos sobre la `fecha` del
  parte o de la línea; con algún filtro de fecha, lo que no tiene fecha ISO no lo cumple.
  (capa: unit)
- R4. El sistema debe filtrar por trabajador con la clave del portal
  (`worker_key_for_registro`) y por tipo con `tipo_hora` (`normal` incluye NULL), solo en las
  líneas sueltas. (capa: unit)
- R5. MIENTRAS haya filtro de trabajador o de tipo, el sistema debe dejar vacía la tabla de
  partes y decir en ella «Los partes no tienen trabajador ni tipo: con este filtro no se muestra
  ni se vacía ninguno». (capa: integración)
- R6. El sistema debe filtrar por quién lo borró con el valor exacto de `deleted_by`;
  `borrado_por=sin-dato` casa con NULL o vacío. (capa: unit)
- R7. El sistema debe ofrecer en cada filtro un desplegable con «Todos» y los valores presentes
  en toda la papelera sin filtrar (obra, trabajador, tipo, quién), ordenados por su etiqueta, con
  «Sin obra» / «(sin dato)» si hay alguno, y fecha `desde`/`hasta` con selector de día (D6).
  (capa: integración)
- R8. CUANDO hay algún filtro, el sistema debe titular cada tabla con «(n de N)» (visibles de
  total) y ofrecer «Quitar filtros» (enlace a `/papelera`); sin filtros, la página debe ser la
  de hoy: mismas filas, mismo orden y títulos «(n)». (capa: integración)
- R9. SI un parámetro no es válido (fecha que no es `AAAA-MM-DD`, `desde` posterior a `hasta`,
  valor de más de 200 caracteres), ENTONCES el sistema debe pintar el error, ninguna fila y
  ningún botón «Vaciar». (capa: integración)
- R10. CUANDO se cambia un desplegable o una fecha, la página debe recargarse con los filtros en
  la URL; recargar, restaurar o «Eliminar» uno a uno los conservan. (capa: unit)

## B. El botón y el aviso (pantalla)

- R11. El sistema debe mostrar el botón solo si hay alguna fila visible: «Vaciar papelera» sin
  filtros y «Vaciar lo filtrado» con filtros. (capa: integración)
- R12. SI las filas visibles superan el tope, ENTONCES el botón debe salir deshabilitado con el
  texto «Hay N elementos a la vista; el máximo por vaciado es 5000: filtra para vaciar por
  partes». (capa: integración)
- R13. Cada fila debe llevar su id y su firma (`data-borrado`), y cada parte su número de líneas
  (`data-num-lineas`); la página debe llevar los filtros aplicados (`data-filtros`, JSON) y su
  descripción (`data-filtros-texto`). (capa: integración)
- R14. CUANDO se pulsa el botón, la pantalla debe recoger exactamente las filas pintadas de las
  dos tablas y pedir confirmación con: cuántos partes (con cuántas líneas en total), cuántas
  líneas sueltas, los filtros («Filtros: Obra … · Fecha del dd/mm/aaaa al dd/mm/aaaa · …») o
  «Sin filtros: todo lo que ves en la papelera», «Lo que siga en Sigrid o en dedicación se
  queda», «Lo que entre en la papelera después de cargar esta página no se borra» y «No se puede
  deshacer». (capa: unit)
- R15. SI el usuario no confirma, ENTONCES la pantalla no debe mandar nada. (capa: unit)
- R16. CUANDO confirma, la pantalla debe mandar UNA petición `POST /api/papelera/vaciar` con
  `{partes: [{id, borrado}], lineas: [{id, borrado}], filtros}` y deshabilitar el botón.
  (capa: unit)
- R17. CUANDO responde `ok`, la pantalla debe avisar de lo borrado, de lo omitido por vivir
  fuera y de lo desfasado («N elementos ya no estaban en la papelera o cambiaron desde que
  cargaste la página: no se han tocado») y recargar la misma URL. (capa: unit)
- R18. SI la respuesta es un error (422, 500 o red), ENTONCES la pantalla debe enseñar el motivo
  o «No se pudo vaciar: recarga y vuelve a intentarlo», volver a habilitar el botón y no
  recargar. (capa: unit)

## C. El vaciado (servidor)

- R19. SI el cuerpo falta, no trae ningún elemento, supera el tope (sumando los dos tipos,
  después de quitar repetidos) o trae filtros no válidos (R9), ENTONCES el sistema debe
  responder 422 con el motivo sin borrar nada. Una lista de más de 5000 entradas en bruto
  (repetidos incluidos) se rechaza ya al validar el cuerpo. (capa: integración)
- R20. El sistema debe borrar como máximo los partes y líneas sueltas recibidos —más las líneas
  de cada parte borrado y el parte retirado de R27—, y ninguna otra fila. (capa: unit)
- R21. CUANDO vacía, el sistema debe bloquear (`FOR UPDATE`, por `id` ascendente) los partes
  pedidos y los partes de las líneas pedidas, después las líneas pedidas, y comprobar cada
  elemento con lo leído tras el bloqueo. (capa: unit)
- R22. El sistema debe borrar un parte pedido solo si sigue en la papelera, su
  `deleted_at_utc` es la firma recibida y cumple los filtros recibidos (D4); si no, no lo toca y
  lo cuenta en `desfasados`. (capa: unit)
- R23. El sistema debe borrar una línea pedida solo si sigue en la papelera, su parte no está en
  la papelera de partes, su `deleted_at_utc` es la firma recibida y cumple los filtros recibidos;
  si no, no la toca y la cuenta en `desfasados`. (capa: unit)
- R24. MIENTRAS haya filtro de trabajador o de tipo, el sistema no debe borrar ningún parte,
  aunque se lo pidan: cada uno cuenta en `desfasados`. (capa: unit)
- R25. SI un parte pedido tiene alguna línea que vive fuera, o una línea pedida vive fuera,
  ENTONCES el sistema debe dejarlo en la papelera y contarlo en `omitidos` (F-004 R12, F-019
  R16). (capa: unit)
- R26. CUANDO un elemento entra en la papelera después de cargar la página —no estaba pintado,
  o se restauró y se volvió a borrar con otra firma—, el sistema no debe borrarlo.
  (capa: unit)
- R27. CUANDO borra líneas sueltas, el sistema debe borrar físicamente el parte retirado de esas
  líneas que no conserve ninguna fila (F-061 R9), y ningún otro parte retirado. (capa: unit)
- R28. El sistema debe hacer todo el vaciado en UNA transacción: un fallo a mitad no borra nada.
  (capa: unit)
- R29. El sistema debe responder `{ok: true, documentos, registros, omitidos, desfasados}`, más
  `partes_borrados` solo si es mayor que 0. (capa: integración)
- R30. CUANDO otro usuario restaura un elemento pedido antes del vaciado, el sistema no debe
  borrarlo; CUANDO dos vaciados piden lo mismo a la vez, el segundo debe contar como
  `desfasados` lo que ya borró el primero, sin error. (capa: unit)
- R31. CUANDO termina un vaciado, el sistema debe escribir una línea de log INFO con los
  recuentos y los filtros (obra, fechas, tipo; trabajador y quién solo como «sí»), sin nombres,
  DNIs ni correos. (capa: unit)
- R32. El sistema no debe ofrecer ningún camino que vacíe la papelera sin la lista de
  elementos: `vaciar_papelera` exige las listas (D2). (capa: unit)

## D. Lo que no cambia

- R33. Restaurar y «Eliminar» uno a uno deben seguir como hoy (sus tests de F-004, F-019 y
  F-061 en verde sin cambiar lo que comprueban). (capa: integración)
- R34. Los tests de vaciado de F-004 (R12, R18), F-010 (R11), F-019 (R16) y F-061 (R9, R11, obs.
  1) deben seguir comprobando lo mismo, pasando las listas de ids. (capa: unit)

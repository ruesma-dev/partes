<!-- specs/F-089-juntar-lineas-tras-editar/requirements.md -->
# F-089 · Requisitos

Regla de F-080, ahora también sobre lo ya guardado: mismo parte, recurso, día, obra, tipo
(normal/extra), código de hora y MISMA partida ⇒ una sola línea. Decidido por el humano el
2026-12-09: D1 (a) se junta en sv3, en la pasada de recálculo; D2 (a) solo las pendientes; D3 (b)
barrido único con lectura previa y OK expreso; D4 (b) deshacer también separa; D5 (a) antes que
F-081. Fuera: juntar entre partes distintos. Las decisiones abiertas (DA1–DA7) están en
`design.md` §10; los requisitos marcados con una DA siguen su opción recomendada.

Glosario. **Pendiente**: línea de un parte activo y no aprobado, con `sigrid_estado` vacío
(DA1), fuera de la papelera, que no es `extra_auto` y no está congelada por su pareja (F-037).
**Lo trabajado** de una línea: `horas_orig` si lo tiene; si no, `horas`. **Partida** de una
línea: `partida_ide` si está casada; si no, `norm_cod` de la partida leída (F-080).
**Junta**: un grupo de dos o más líneas que pasan a ser una. **Entrada de junta**: la fila
`juntar_lineas` de `undo_log` que escribe sv3 al juntar.

## A. La regla sobre lo guardado (sv3)

- R1. CUANDO sv3 hace una pasada de recálculo con petición de juntar, el sistema debe juntar en
  una sola línea las líneas pendientes de un mismo parte con el mismo recurso (`recurso_ide` y, si
  es NULL, `empleado_reside`), `fecha_int`, `obra_ide`, tipo (`normal`/`extra`), `hora_ide` y
  partida. (capa: unit)
- R2. El sistema debe sacar la clave de partida de la ingesta (F-080, `juntar`) y la de lo
  guardado de la MISMA función de `application/services/juntar_lineas.py`. (capa: unit)
- R3. SI una línea no es pendiente (aprobada, `sigrid_estado` no vacío, papelera, `extra_auto` o
  congelada por su pareja), ENTONCES el sistema no debe meterla en ninguna junta, ni como
  superviviente ni como absorbida. (capa: unit)
- R4. El sistema nunca debe juntar incidencias, líneas de tipo distinto de `normal`/`extra`, sin
  recurso, sin `hora_ide`, sin `obra_ide`, con `horas` NULL ni líneas de partes distintos; SI la
  suma de lo trabajado da 0, ENTONCES el grupo se deja como está. (capa: unit)
- R5. La superviviente debe ser la de menor (`line_index`, `id`), conservar su `id` y sus campos,
  y quedar con `horas` = suma de lo trabajado del grupo redondeada a 2, sin partir, y
  `horas_extra_leidas` = suma de las no nulas (NULL si da 0). (capa: unit)
- R6. SI algún miembro tiene la partida fija (`partida_match_method` `manual` o marca de entrada
  F-072) o el código de hora `manual`, ENTONCES la superviviente debe quedar con esa marca.
  (capa: unit)
- R7. SI el (recurso, día) del grupo tiene un reparto F-046 en `aplicando`, ENTONCES el sistema no
  debe juntar ese grupo en esa pasada. (capa: unit)

## B. Dentro de la pasada (sv3)

- R8. El sistema debe calcular el reparto de extras de la pasada ya sobre la línea juntada y
  escribir junta, reversión, casados, splits y entradas de junta en UNA transacción (F-069),
  reutilizando las `extra_auto` de la superviviente. (capa: integración)
- R9. Las absorbidas deben desaparecer de `parte_registros` (borrado físico, DA4) junto con sus
  `extra_auto`; ninguna pasa a la papelera. (capa: integración)
- R10. SI, con las filas ya bloqueadas, la junta replanificada no es idéntica a la leída (mismos
  miembros, superviviente, clave y horas), ENTONCES el sistema no debe aplicarla y debe dejar sin
  tocar en esa escritura las parejas de todos sus miembros. (capa: integración)
- R11. CUANDO la pasada viene de un mensaje de sv4, el sistema debe juntar solo en el parte del
  mensaje y en los que llevan su pedido aún no terminado (DA2); la ingesta no junta lo guardado.
  (capa: unit)
- R12. SI planificar o aplicar la junta lanza una excepción, ENTONCES el sistema debe registrar un
  WARNING y hacer la pasada de reparto sin juntar nada. (capa: unit)
- R13. DONDE `JUNTAR_GUARDADAS` es `false`, el sistema no debe juntar nada y la pasada debe dar lo
  mismo que antes de F-089 (defecto: `true`). (capa: unit)
- R14. CUANDO junta, el sistema debe dejar un INFO por pasada (alcance, grupos, absorbidas) y uno
  por junta (documento, superviviente, absorbidas, fecha, tipo, horas), sin nombres, DNIs ni
  textos leídos. (capa: unit)
- R15. Por cada parte con juntas, el sistema debe escribir una entrada de junta con el estado
  previo de la superviviente y las filas completas de las absorbidas, en el formato de
  `tests/fixtures/f089_entrada_junta.json`; `actor` = `solicitado_por` del mensaje o `sv3`.
  (capa: integración)

## C. sv4 pide el recálculo donde hoy no lo pide

- R16. CUANDO se cambia a mano la partida de una línea, su código de hora sin cambio de clase, o
  su tipo u horas, sv4 debe pedir un recálculo del parte de la línea sin seguimiento (DA3).
  (capa: unit)
- R17. CUANDO se cambia la obra de un parte, se crean líneas con «+ Nuevo», se crea una extra
  desde la matriz o se restaura una línea o un parte de la papelera, sv4 debe pedir UN
  recálculo compartido con seguimiento de los partes tocados. (capa: unit)
- R18. Esas rutas deben responder `recalculo` (`pedido`, `fallo` o `sin_cola`) y lo guardado no
  debe deshacerse si la cola falla. (capa: unit)
- R19. Las rutas que ya piden recálculo (fecha, celda, Conciliar, reasignar, clase, sincronizar,
  reajuste, recuperar) no deben cambiar su petición. (capa: unit)

## D. Deshacer separa (sv4, D4)

- R20. CUANDO se deshace una acción, sv4 debe separar antes, en la misma transacción y de la más
  nueva a la más vieja, toda entrada de junta no deshecha posterior a esa acción que comparta con
  ella parte o línea (DA6): reinsertar las absorbidas con su `id`, sin partir; dejar la
  superviviente con su estado previo, sin partir, y borrar sus `extra_auto` no congeladas.
  (capa: integración)
- R21. SI la superviviente ya no existe, está en la papelera o está congelada (también por su
  pareja), o el `id` de una absorbida ya existe, ENTONCES sv4 no debe separar esa junta: cuenta
  en `omitidos` y la entrada se marca deshecha igual. (capa: integración)
- R22. Las entradas de junta no deben salir en la lista de deshacer ni contar en el contador, y
  nunca deben deshacerse solas. (capa: unit)
- R23. CUANDO deshacer separa juntas, la respuesta debe llevar `lineas_separadas` y sv4 debe
  incluir sus partes en UN recálculo compartido con los que ya pedía la acción. (capa: unit)
- R24. CUANDO se deshace una acción que hoy no pide recálculo y restaura líneas, sv4 debe pedir
  un recálculo compartido de sus partes (motivo `deshacer_edicion`). (capa: unit)
- R25. CUANDO deshacer separó líneas, el aviso del portal debe decir cuántas. (capa: unit)

## E. Editor abierto

- R26. MIENTRAS un parte está «recalculando», sus ediciones deben seguir dando 409 (F-043),
  también tras las rutas de R17. (capa: unit)
- R27. SI el portal guarda sobre una línea ya absorbida, ENTONCES debe responder 404 en las rutas
  de línea y 409 «celda cambiada» en el editor de celda, sin escribir nada. (capa: integración)

## F. Barrido único (D3)

- R28. CUANDO llega `recalcular` con `motivo: "barrido_juntar"` y `tope` entero positivo, sv3 debe
  juntar en todos los partes activos, como mucho `tope` juntas (por fecha y parte), con R1–R15.
  (capa: unit)
- R29. CUANDO ese mensaje trae `seco: true` o no trae `seco`, sv3 debe registrar solo el plan
  (juntas, absorbidas, partes, horas, por mes) sin escribir nada. (capa: unit)
- R30. SI el barrido no trae `tope` entero positivo, ENTONCES sv3 no debe juntar nada, debe dejar
  un WARNING y hacer la pasada normal. (capa: unit)
- R31. `lanzar_barrido_f089.py` debe publicar ese mensaje, seco por defecto y real solo con
  `--aplicar --tope N`, sin conectarse a ninguna base. (capa: unit)
- R32. Ni desplegar ni ninguna pasada ordinaria deben juntar fuera de su alcance (R11). (capa:
  unit)

## G. Contrato y guardianes

- R33. Los motivos nuevos deben estar en `recalculo_publisher.py` y en el test de contrato raíz,
  y sv3 debe aceptarlos. (capa: unit)
- R34. Los dos `orm_models.py` deben seguir idénticos; `congelacion.py`, `esta_congelado` y los
  demás gemelos no cambian. (capa: unit)

## Verificaciones MANUAL (humano)

Comandos exactos en `design.md` §9; solo la base `partes`, nada a Sigrid.

- M0 (antes del barrido): consulta de solo lectura con los grupos pendientes por mes.
- M1 (tras desplegar, obra 0404): partida a mano que junta, Deshacer que separa, sin aprobar.
- M2: barrido seco; sus números cuadran con M0.
- M3 (con OK expreso): barrido real con tope; M0 repetida da 0 grupos (o solo los saltados).

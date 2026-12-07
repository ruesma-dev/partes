<!-- progress/manual_F-057.md -->
# F-057 · Verificaciones manuales

## M2 · líder, 2026-12-04, portal DESPLEGADO (sv4 `r20261203175557`), obra de pruebas 0404: EN VERDE

Con permiso del humano en el chat («puedes hacer tu m2»). Escribe solo en la base `partes`, en la obra
de pruebas 0404; nada va a Sigrid (no se aprueba nada). El trabajador se cita por id de recurso
(2717792). Actor: el del humano por Easy Auth (`/whoami`: `entorno` `desplegado`).

### Montaje: dos partes en la misma celda

El alta manual (`POST /api/partes/nuevo`) reutiliza el parte activo del mismo día y obra
(`crear_parte_manual`), así que no da dos partes en una celda. Sin correo (no se envía nada), se hizo así:

1. Alta manual de 8 h ordinarias, recurso 2717792, obra 0404, el **2026-03-18** ⇒ documento
   `7f4e02e9-2924-4360-bc83-312876e0d973` (D1), línea 26113.
2. La misma alta el **2026-03-19** ⇒ documento `88d7ec14-a28d-4b24-953f-762d58a606bb` (D2), línea 26114.
3. `PATCH /api/partes/88d7ec14…/fecha` a 2026-03-18 (lo que hace el editor de fecha del parte) ⇒ D2
   pasa al día 18. Su recálculo (`pedido` 14:35:31, `terminado` 14:36:30 UTC) reparte el día: 16 h
   con jornada de 8 ⇒ 4 ordinarias + 4 extra en cada parte (26113–26116).

Resultado: la celda (obr-828942, `rec-2717792`, 2026-03-18) de la matriz «Abril 2026» (mes nómina,
18/03–15/04) muestra «8+8» con líneas de **dos partes**.

### Paso 1 · cambiar solo la línea de D1 y mirar D2 mientras recalcula

En la matriz, doble clic en la celda; el editor muestra 4 campos (Ord., Ord., Extra, Extra). Se cambia
**solo** el primero (26113, de D1) de 4 a 3 y «Guardar» (14:38:40 UTC).

- `/api/recalculo` justo después: **D1 y D2 `pendiente`, los dos con `pedido_at_utc`
  14:38:40.133484**. En la tabla de líneas, las 4 filas (también 26114 y 26116, de D2, que no se
  tocaron) salen con `data-recalculando="1"` y la marca «recalculando…» (**en espera**).
- Log de sv4 (Log Analytics):
  `[celda] guardada obra=obr-828942 fecha=2026-03-18 editadas=[26113, 26115] materializadas=[26113, 26115] creadas=[] documentos=['7f4e02e9-…'] de_la_celda=['88d7ec14-…'] afectados=[] pedido=47541abe-8b46-41f4-b21f-da41e2fe5a91 recalculo=pedido`
- Lectura P tras la pasada:

  | documento | recalculo_pedido_id | recalculo_terminado_id |
  |---|---|---|
  | 7f4e02e9 (D1) | 47541abe-… | 47541abe-… |
  | 88d7ec14 (D2) | 47541abe-… | 47541abe-… |

  **El mismo pedido en los dos y, tras la pasada, el mismo terminado.** Es lo que pedía design §7.

### Paso 2 · «Deshacer»

`/api/undo` deshace la última acción **de cualquiera**. Antes de pulsarlo se comprobó que la última
entrada de `/api/undo/list` era la propia (464, `celda_edit`, 2026-03-18), y el deshacer se lanzó en la
misma ejecución solo si seguía siéndolo.

- Respuesta: `ok`, `action` `celda_edit`, `omitidos` 0, `document_ids` [D1], **`de_la_celda` [D2]**,
  `recalculo` `pedido`. `/api/recalculo`: D1 y D2 `pendiente` con el mismo `pedido_at_utc` (14:39:15).
- Lectura P tras la pasada: D1 y D2 con `recalculo_pedido_id` = `recalculo_terminado_id` =
  `baa29ade-4c21-4c86-a6d2-33c4787b4001`, y las líneas vuelven a 4/4/4/4 (26113–26116).
- Log de sv4: `[recalculo] pedido a q-persistencia motivo=deshacer_edicion_celda document_id=7f4e02e9-…`.

### Limpieza

- D1 y D2 a la papelera (`POST /documents/<id>/delete`, «Parte movido a la papelera»). Lectura P:
  los dos `is_active = false`; en la 0404 no queda ninguna línea activa; ninguna de 26113–26117 tiene
  `sigrid_hmores_ide`.
- Quedan en `undo_log` las entradas 463 (cambio de fecha) y 464 (celda, ya deshecha), sobre partes
  en la papelera.

### Lo que no se verificó

- Nada de M2 queda sin verificar. Una edición de D2 en el portal mientras D1 recalcula (el 409 de la
  guarda) no se probó a mano: no es parte de §7 y la cubren los tests de F-049.

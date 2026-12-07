<!-- specs/F-057-pedido-celda-todos-los-partes/requirements.md -->
# F-057 · Editor de celda: el pedido de recálculo incluye todos los partes con líneas en la celda — requisitos

> Origen: observación 2 de `progress/review_F-049.md`, dada de alta como feature por el humano el
> 2026-10-23 («si a todo»). **Solo sv4** (`services/partes-front`): es quien escribe el pedido
> compartido. sv3 ya marca terminado todo documento con el pedido (F-049 R41) y no cambia. Sin
> esquema, sv5, Sigrid, JS ni plantillas. Rigor **estándar** (`harness/features.json`).
> Diseño en `design.md`; decisiones DA1–DA5 en su §9, **decididas**.

> **Aprobación del humano (2026-10-24, literal)**: «si» a la pregunta «¿Apruebas F-057 con «a» a todo?» ⇒ DA1–DA5 = A.
> **Revisada el 2026-11-30** contra `dev` 45a96db (de F-060 a F-085): el hueco sigue, los requisitos no
> cambian; solo retoques de rutas, líneas y formato (`progress/spec_F-057.md`).

## El hueco (dev 45a96db, verificado en el código y con un test desechable)

- Desde F-050 una celda de la matriz (obra, clave de trabajador, fecha) puede juntar líneas de
  **varios partes de la misma obra** (dos PDF del mismo día, o el PDF y un alta manual). Desde
  F-072 la obra de una entrada agrupada es `agr-<obra>-<partida>`: dos partes de la misma obra
  con distinta entrada son celdas distintas y ya se cubren como afectadas (R38 de F-049).
- Al guardar (`POST /api/matriz/celda`), el pedido compartido (F-049 R23, R39) va a los
  **tocados** (`PlanCelda.documentos`: partes de las líneas cambiadas, de las materializadas y
  de la plantilla si se crea) y a los **afectados** (R38: partes de **otras** líneas del mismo
  recurso y día que no son de la celda). Un parte D2 de la celda cuyas líneas no cambian no es
  ninguna de las dos cosas: **no recibe el pedido**. Reproducido el 2026-11-30 (celda con `d-y`
  y `d-y2`, se cambia la extra de `d-y`): pedido en `d-y`, ninguno en `d-y2`, `afectadas` = [].
- La pasada de sv3 es completa (`conciliar_todos`) y reparte por (recurso, día): sí puede
  reescribir las `extra_auto` de D2. Mientras dura (~30 s), D2 se puede editar y la edición se
  pisa: es el residual **R-g de F-043** en ese parte. Al deshacer (`celda_edit`, R27) pasa lo
  mismo: `document_ids` son los partes de las líneas de la entrada, no los de toda la celda
  (reproducido: tras deshacer, `d-y2` sigue sin pedido).
- La guarda de espera ya cubre a D2 en un sentido: el popup envía **todas** las líneas no
  congeladas de la celda (R7, R12 de F-049) y `guardar_celda` aplica `_exigir_sin_recalculo` a
  cada una, cambie o no. Si D2 tiene una línea libre y está en espera, el guardado ya da 409.
- Ninguna feature posterior lo ha cerrado. `documentos_de_los_dias` (F-052, usada por F-085)
  cubriría a D2, pero no sirve tal cual: mete también los partes con solo incidencias de ese
  recurso y día, que F-049 deja fuera a propósito (`design.md` §5).

## Glosario

- **Celda**, **tocados**, **afectados**, **pedido compartido**: como en el glosario de F-049.
- **Partes de la celda**: los documentos con al menos una línea de la celda (no incidencia,
  fuera de la papelera, documento activo), con sus líneas congeladas o no (DA1).
- **Resto de la celda**: los partes de la celda que no son tocados, en el orden de la primera
  línea de cada uno por `id`.

## Guardar (`POST /api/matriz/celda`)

- **R1.** CUANDO un guardado escribe algo (editadas o creadas), sv4 debe escribir el pedido
  compartido también en el resto de la celda, en la misma sentencia y con el mismo pedido que
  los tocados y los afectados, y publicar UN solo mensaje (F-049 R39). (capa: integración)
- **R2.** La lista de partes del pedido debe ir en este orden y sin repetir: tocados, resto de
  la celda, afectados. El `document_id` del mensaje sigue siendo el primer tocado. (capa: integración)
- **R3.** Un parte de la celda cuyas líneas de la celda están todas congeladas debe recibir
  el pedido igual que los demás (DA1-A; mismo criterio que las afectadas congeladas, F-049 §8). (capa: integración)
- **R4.** Un parte que solo tiene en esa fecha y clave líneas en la papelera o incidencias, o
  que está en la papelera, no es de la celda y no debe recibir el pedido como resto de la celda. (capa: integración)
- **R5.** SI publicar el mensaje falla, ENTONCES el pedido debe quitarse también del resto de la
  celda donde siga siendo ese (F-049 R39); un pedido posterior se respeta. (capa: integración)
- **R6.** CUANDO el guardado no escribe nada (F-049 R6), ningún parte recibe pedido. (capa: integración)
- **R7.** MIENTRAS sv3 no marque terminado el pedido (o venza, 10 min), editar una línea de un
  parte del resto de la celda debe dar el 409 de `RecalculandoError` (F-043 R38). (capa: integración)
- **R8.** SI un parte del resto de la celda tiene alguna línea de la celda no congelada y está
  en espera, ENTONCES el guardado debe dar 409 de `RecalculandoError` sin escribir nada
  (caracteriza lo que ya hace F-049 R15; no cambia). (capa: integración)
- **R9.** SI un parte del resto de la celda solo tiene líneas congeladas y está en espera con
  otro pedido, ENTONCES el guardado no da 409 y el pedido nuevo sustituye al anterior en ese
  parte, como ya pasa con un afectado (DA4-A). (capa: integración)
- **R10.** La respuesta del POST no cambia (F-049 R22: `{ok, editadas, creadas, recalculo,
  afectadas}`): el resto de la celda no entra en `afectadas` ni en otra clave (DA3-A). (capa: integración)
- **R11.** El INFO `[celda] guardada` debe añadir `de_la_celda=` con los ids del resto de la
  celda; sigue sin nombres, DNIs ni clave de trabajador (F-049 R24). (capa: integración)
- **R12.** El repositorio (`guardar_celda`) debe devolver el resto de la celda en una clave
  nueva `de_la_celda` (lista, vacía si no hay); `documentos` sigue siendo solo los tocados (DA5-A). (capa: integración)

## Deshacer (`/api/undo` de una `celda_edit`)

- **R13.** CUANDO se deshace una `celda_edit`, el pedido compartido (F-049 R27) debe incluir
  también los partes de la celda de esas líneas **en el momento de deshacer** (`_celdas_de`)
  que no estén ya en `document_ids` (DA2-A). Orden: `document_ids`, `de_la_celda`, afectadas. (capa: integración)
- **R14.** La respuesta de deshacer una `celda_edit` debe añadir `de_la_celda` (lista);
  `document_ids` y `afectadas` no cambian. Deshacer cualquier otra acción no la lleva. (capa: integración)

## Núcleo puro

- **R15.** El resto de la celda lo calcula una función pura de `edicion_celda.py` a partir de
  los `document_id` de las líneas y de los partes ya incluidos: sin repetir, sin vacíos, en
  orden de aparición y sin ninguno de los ya incluidos. (capa: unit)

## Lo que no cambia

- **R16.** Siguen igual: sv3 (incluido `marcar_terminado`), sv5, `app.js`, `obra_detail.html`,
  `GET /api/matriz/celda/otras`, `_afectadas`, `planificar_celda` y `PlanCelda`,
  `_pedir_recalculo_compartido`, `marcar_/anular_recalculo_pedido_compartido`,
  `documentos_de_los_dias`, `_exigir_sin_recalculo`, `orm_models.py`, `congelacion.py` y los
  gemelos de `CLAUDE.md`. Ningún test existente se modifica. (capa: integración; la comprueba
  el reviewer con el diff y la suite entera)

## Ejemplos (misma obra Y salvo X; D1 y D2 partes de Y del mismo día y trabajador)

| Caso | Celda antes | Guardado | Pedido P en | Mensaje |
|---|---|---|---|---|
| E1 | D1: 2 extra (libre); D2: 8 ord. (libre) | extra de D1 a 3 | D1, D2 | `document_id` D1 |
| E2 | D1 libre; D2 aprobado (congelado) | extra de D1 a 3 | D1, D2 | D1 |
| E3 | E1 y X (otra obra) con 4 ord. ese día | extra de D1 a 3 | D1, D2, X; `afectadas` = [X] | D1 |
| E4 | D1 libre; la línea de D2 en la papelera | extra de D1 a 3 | D1 | D1 |
| E5 | D1: 10 extra; D2: 1 extra (las dos libres) | Ord. (nueva) 8 (plantilla D1) | D1, D2 | D1 |
| E6 | E1, D2 en espera con Q | extra de D1 a 3 | 409, nada escrito (R8) | — |
| E7 | E2, D2 en espera con Q | extra de D1 a 3 | D1, D2 (P sustituye a Q) | D1 |
| E8 | E1, cola caída | extra de D1 a 3 | ninguno (P quitado de D1 y D2) | `fallo` |
| E9 | E1 guardado y luego «Deshacer» | — | D1, D2 (`de_la_celda` = [D2]) | D1 |
| E10 | E1 y una incidencia V del recurso ese día en D3 (obra Y o X) | extra de D1 a 3 | D1, D2 (D3 sin pedido, R4) | D1 |

**Verificaciones manuales**: M1 (líder, solo lectura, antes de T2) y M2 (humano, tras desplegar
sv4), con el comando exacto en `design.md` §7.

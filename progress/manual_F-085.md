<!-- progress/manual_F-085.md -->
# F-085 · Verificaciones manuales

## M0 · líder, 2026-11-27, solo lectura, antes de T1 (design §8)

Consultas tal cual las da design §8. Sigrid: base `ruesma`, `truncated: False`.

**(1) Líneas heredadas con CI\* sin ser incidencia (D7)**, base `partes`:

| sigrid_estado | código | líneas |
|---|---|---|
| registrado | CIA | 1 |

Es la propia 25012 del caso. No hay más líneas heredadas.

**(2) Líneas del recurso 2777451 del 17 al 30 de noviembre**, base `partes`:

| id | fecha | tipo_hora | es_incidencia | incidencia | código | horas | sigrid_estado | hmores |
|---|---|---|---|---|---|---|---|---|
| 25021 | 20261117 | normal | no | | HLOF | 8 | registrado | 416005 |
| 25026 | 20261117 | extra | no | | HEOF | 2 | registrado | 416010 |
| 25012 | 20261118 | normal | no | | CIA | 8 | registrado | 416574 |
| 25096 | 20261119 | AT | sí | AT | CIA | | borrado_sigrid | 416122 |
| 25413 | 20261120 | AT | sí | AT | CIA | 0 | omitido | |
| 25405 | 20261121 | AT | sí | AT | CIA | | (vacío) | |
| 25397 | 20261123 | AT | sí | AT | CIA | | omitido | |
| 25388 | 20261124 | AT | sí | AT | CIA | | omitido | |
| 25380 | 20261125 | AT | sí | AT | CIA | | registrado | 416563 |

**(3) `hmores` del recurso 2777451 del 17 al 30 de noviembre**, Sigrid:

| ide | fec | código | can | synckey |
|---|---|---|---|---|
| 416005 | 20261117 | HLOF | 8 | `partes:25021` |
| 416010 | 20261117 | HEOF | 2 | `partes:25026` |
| 416574 | 20261118 | HLOF | 8 | `partes:25012` |
| 416563 | 20261125 | CIZ | 0 | `partes:25380` |

**Resultado: coincide con lo esperado.** 416574 (18, HLOF, 8, `partes:25012`); 416563 (25, CIZ) con la
synckey de la línea AT activa del 25 (25380), que es de esa racha; nada de `partes:25016`. No hay
ningún CI\* de inicio en Sigrid para la racha. No se da la condición de PARADA.

## M1 y M2 · implementer, 2026-11-28, LOCAL y modo pruebas (tras desplegar)

Las hace el implementer con la autorización del humano del 2026-11-28 («haz tu las pruebas»).
**No se pasaron antes de desplegar**: F-085 se desplegó hoy (sv3 `r20261128121243`, sv5
`r20261128121503`, sv4 `r20261128121721`, `MOVER_INICIO` apagado en producción). Código: la copia
`partes-wt-f085` en la rama `chore/manuales-F-085` (46c1bd2, el mismo código que producción). El
trabajador de pruebas se cita por id de recurso (2717792).

**Estado: M1: OK en todo lo que el montaje permite; quedan SIN verificar la extra automática tras el
recálculo y el paso D16 (exigen sv3 y la cola). M2: OK, con el orden de los pasos corregido (el de
design §8 no da el escenario, ver M2 · paso 0). Limpieza: OK (Sigrid sin líneas de la prueba y las 7
PRUEBA-IA antiguas intactas; los 9 partes de prueba en la papelera).**

### Montaje

- Lanzadores en el scratchpad de la sesión
  (`C:\Users\pgris\AppData\Local\Temp\claude\df60977b71b41004\e7e805c0-0ecb-4470-8b9f-c7a943e77b59\scratchpad\f085m\`).
  Son copia de los de F-083 (`f083m`), apuntando a `partes-wt-f085`, y les añaden
  **`MOVER_INICIO=true`** junto a `MOVER_CIZ=true` en sv5 y en sv4. Python: `.venv` de `partes`. Credenciales
  del Key Vault, solo en memoria; ningún `.env` (no hay ninguno en la copia, comprobado).
- **sv5 local** `127.0.0.1:8005`: `OBRA_PRUEBAS_FORZAR=true`, 0404, `PRUEBA-IA`, `COLAS_*`/`BLOBS_*`
  vacías. `/health` **antes de cualquier escritura** ⇒
  `{"ok":true,"modo_pruebas":true,"obra_pruebas":"0404","database":"ruesma","franquicia":"apagada"}`.
  Log: `[transfer-cola] DESACTIVADO (faltan COLAS_*): sv5 atiende solo por HTTP`.
- **sv4 local** `127.0.0.1:8014`: base `partes`, `TRANSFER_BASE_URL=http://127.0.0.1:8005`, colas
  vacías (`[transfer-cola][wiring] DESACTIVADO`, `[transfer][wiring] CABLEADO`). Sin cola de
  recálculo: toda respuesta trae `"recalculo": "sin_cola"`.
- Portal operado por su API con los cuerpos de `static/app.js`: `portal.py` (alta y aprobar) y
  `m.py` (`PATCH /api/registros/<id>/hora` con `{"hora_ide": …}`, `POST /api/undo` y la fila de
  `/partes/<doc>`). Ids de `auxhor`: CIA 29, CIV 33, CIH 34, CIZ 35, HLGR 14.
- **Deshacer con guarda**: `/api/undo` deshace la entrada más reciente de TODA la base (compartida
  con producción). `m.py undo` solo lo lanza si la más reciente es la de la prueba (recurso de pruebas
  y ese día), y después comprueba cuál quedó deshecha.

### Comprobaciones previas (solo lectura)

- Sigrid: `MAX(hmores.ide)` = 416616. **7 líneas `PRUEBA-IA` antiguas**, ninguna de esta prueba:
  411030–411033 (PT26/00373, 2026/10), 411586 (PT26/00375, 2026/08), 411591 y 411592 (PT26/00376,
  2026/06). La 0404 tiene parte en 2026/06–11, y **no en 2026/03**. Por eso se usa **marzo de 2026**:
  la limpieza solo toca un parte creado por la prueba.
- Recurso 2717792: `cla` 1, empresa 1, de alta, con CIA…CIZ, HLGR y HEGR en `reshor`. Es un
  trabajador real con líneas en Sigrid en marzo en otra obra (PT26/00082 y PT26/00074, sin
  `synckey`), que la racha de pruebas no lee.
- `partes`: el recurso no tiene ninguna línea del 2026-02-01 al 2026-04-30, ni por recurso ni por DNI.
  `MAX(parte_registros.id)` = 25555. Última entrada de `undo_log`: la 423, de producción, del
  2026-11-27.

### Partes de prueba creados (alta manual, obra 0404, recurso 2717792)

| Prueba | Día | Documento | Registro | Línea |
|---|---|---|---|---|
| M1 | 03-09 | `0cedd703-466d-4e01-a500-9ffedf295d42` | 25556 | 10 h HLGR ⇒ CIA |
| M1 | 03-12 | `f340425d-13fd-49cc-8fee-b836b0e2331f` | 25557 | V ⇒ HLGR (sin aprobar) |
| M2 paso 0 | 03-03 | `f52c4cf3-c57d-4924-bfa1-1e2e75daadac` | 25558 | V (sin aprobar) |
| M2 paso 0 | 03-04 | `f0ae420c-8450-41d1-ad14-201e9d601422` | 25559 | V |
| M2 paso 0 | 03-05 | `651bb211-92ab-4c45-80aa-5e7f4c9bbc79` | 25560 | V (sin aprobar) |
| M2 «día 1» | 03-23 | `12985633-ddcb-4637-b8a6-3c49b9a0cc69` | 25564 | V |
| M2 «día 2» | 03-24 | `7fc930b6-79c5-4a5b-a67f-ded422bb5e59` | 25563 | V |
| M2 «día 3» | 03-25 | `bf743391-d9f3-463b-9144-87279907e14c` | 25561 | V |
| M2 «día 4» | 03-26 | `8c82eff4-84e6-4c02-b4d4-974bc59425ef` | 25562 | V |

Parte de Sigrid creado por sv5: **PT26/00423** (`hmo` 2882718, 2026/03, 0404, «… (PRUEBA-IA)»).

### M1 · parte A (9 y 12 de marzo): **OK** en lo verificable

1. **Línea de horas.** Alta de 10 h ordinarias el 03-09 ⇒ 25556 `normal`, HLGR, `horas` 10,
   `categoria_normal`. Sin sv3 no hay reparto 8 + 2: la línea queda de 10 h y **no hay extra
   automática** (ver «Sin verificar»).
2. **Elegir CIA** ⇒ HTTP 200: `tipo_hora` «AT», `es_incidencia` true, `incidencia_codigo` «AT»,
   `clase_cambiada` true, `recalculo` «sin_cola». Log de sv4: `[hora] cambio de clase
   registro_id=25556 tipo=AT documentos=['0cedd703-…'] recalculo=sin_cola`. Lo que pinta la página
   (`GET /partes/0cedd703-…`): Tipo **«AT · Accidente trabajo»**, código «CIA ·
   Accidente/Enf. Profesional(AT)», «manual». En `partes`: `AT`, `es_incidencia` true, CIA,
   **`horas` vacía**, `hora_match_method` `manual`. En `undo_log`: la 424, `registro_clase`.
3. **Deshacer** (con guarda: la más reciente era la 424, de la prueba) ⇒ HTTP 200,
   `action` `registro_clase`, `document_ids` [`0cedd703-…`], `omitidos` 0, `recalculo`
   «sin_cola». En `partes` la línea queda **como antes**: `normal`, HLGR, `horas` 10,
   `categoria_normal`. La página vuelve a decir «Ordinaria», HLGR. La 424 queda `undone`; la 423 (de
   producción) sigue sin deshacer.
4. **Otra vez CIA y aprobar.** Preflight: `escribir` CIA, `can` 0.0, `tot` 0.0. Log de sv5: `roles …
   {25556: 'inicio'}`. Alta del parte PT26/00423 y ejecutar ⇒ `escritas=1 … filas=2`, más `ciz
   mismo dia ide=416618`: es una incidencia de un solo día, así que su CIZ va el mismo día. **Lectura
   S** (`synckey IN ('partes:25556', 'partes:25556:ciz')`):

   | ide | fec | cod | can | synckey |
   |---|---|---|---|---|
   | 416617 | 20260309 | **CIA** | **0.0** | `partes:25556` |
   | 416618 | 20260309 | CIZ | 0.0 | `partes:25556:ciz` |

   Las dos llevan `PRUEBA-IA`. En `partes`: 25556 `registrado` 416617.
5. **Elegir CIZ** ⇒ **HTTP 400** «El fin de incidencia (CIZ) lo pone el sistema al cerrar la racha:
   elige el código de la incidencia». Da lo mismo sobre una línea V sin aprobar (25557) que sobre la
   registrada (25556). Nada cambia en `partes`.
6. **En otra incidencia, elegir HLxx.** Alta de V el 03-12 (25557, V, CIV) ⇒ HLGR ⇒ HTTP 200:
   `tipo_hora` «normal», `es_incidencia` false, `incidencia_codigo` null, `clase_cambiada` true. La
   página dice «Ordinaria», HLGR, «manual». En `partes`: `normal`, HLGR, **`horas` vacía**, `manual`.

**Sin verificar en este montaje** (exigen sv3 y la cola, y no se ha improvisado ninguna cola ni se ha
usado la de producción). **Quedan para que el humano los mire en el portal de producción:**

- Que **la extra automática desaparezca tras el recálculo** al elegir CIA y **vuelva** al deshacer.
  Sin sv3 no se crea ninguna extra automática, y el recálculo ni se pide (`sin_cola`). Sí se ve
  que el portal intenta pedirlo: hay un log `[hora] cambio de clase … documentos=[…]` por cambio de
  clase y `recalculo` en la respuesta del deshacer.
- **D16**: el aviso «2 de 3 línea(s) no se han guardado: - El parte se está recalculando
  (extras)…» al elegir CIH en 3 líneas de un parte. Necesita un recálculo pedido en curso: con
  `sin_cola` no se marca ninguno, así que el 409 no se puede provocar.

### M2 · parte B (`MOVER_INICIO=true` y `MOVER_CIZ=true`)

**Paso 0 · el orden de design §8 no da el escenario (3, 4 y 5 de marzo).** V los días 2–4
(03-03 = 25558, 03-04 = 25559, 03-05 = 25560) y aprobar el «3» (25559). Lo esperado era CIV y CIZ
hermano. Lo que pasa: sv4 envía `roles … {25559: 'fin'}`, y sv5 escribe solo un **CIZ** el 03-04
(416619, `partes:25559`), sin CIV. Es la regla de F-060 (`decidir`): la línea V del día anterior,
aunque no esté aprobada, ya está en el histórico. Con ella, el «3» es el `fin` de la racha que empieza
el «2». Lo mismo vio F-083 en su M3 (aprobar solo el 27 con V el 25–27 ⇒ `fin`). **No es un fallo del
código de F-085 ni del montaje: es la secuencia del manual**, que para dar «inicio + CIZ hermano»
en el «3» no puede tener el «2» ya en el portal. Esa secuencia se dejó ahí, sin seguir, y entra en la
limpieza. **La corrección del texto de design §8 M2 la decide el líder.**

**M2 con el orden corregido (23–26 de marzo, L–J): OK.** Se dan de alta solo los días que la
secuencia necesita en cada momento.

1. V el «3» (03-25, 25561) y el «4» (03-26, 25562). **Aprobar el «3»** ⇒ `roles … {25561:
   'inicio'}`; escribe **CIV 03-25** (416620, `partes:25561`) y su **CIZ hermano** el mismo día
   (416621, `partes:25561:ciz`, `ciz mismo dia ide=416621`).
2. **Aprobar el «4»** ⇒ `roles … {25562: 'fin'}`; preflight `mover` = 416621. `UPDATE` de la 416621 y
   `ciz movido ide=416621 … fecha=20260325->20260326 synckey=partes:25561:ciz->partes:25562`.
3. V el «2» (03-24, 25563). **Aprobar el «2»** ⇒ `roles … {25563: 'inicio'}`, `ciz_mismo_dia_omitido
   registro_id=25563 motivo=posterior`; preflight `mover` = 416620 (CIV del 25, `partes:25561`).
   `UPDATE` de la 416620 y log de sv5 **`inicio_movido ide=416620 hmoide=2882718->2882718
   fecha=20260325->20260324 registro_id=25561->25563`**; `escritas` con `movida_de` 25561.
   - **Lectura S** (synckeys de 25558–25563): 416620 **CIV 20260324 `partes:25563`**; 416621 **CIZ
     20260326 `partes:25562`**; **nada con `partes:25561`** (ni `:ciz`). La 416619 es la del paso 0.
   - **Portal** (`partes`): 25561 **`omitido`**, `sigrid_hmores_ide` 416620, motivo **«inicio_movido:
     el inicio de la incidencia (CIV, linea 416620) paso al dia 2026-03-24: este dia es
     intermedio»**; 25563 `registrado` 416620; 25562 `registrado` 416621.
4. **V el «1» (03-23, 25564) y aprobarlo** ⇒ `roles … {25564: 'inicio'}`; `inicio_movido
   ide=416620 … fecha=20260324->20260323 registro_id=25563->25564`; `movida_de` 25563.
   - **Lectura S**: 416620 **CIV 20260323 `partes:25564`**, 416621 CIZ 20260326 `partes:25562`.
   - `partes`: 25564 `registrado` 416620; **25563 `omitido`** «inicio_movido: … paso al dia
     2026-03-23: este dia es intermedio»; 25561 sigue `omitido` (paso al 24).

En ningún paso hay `racha_inicio_no_movido` ni avisos de racha, y los preflights salen sin conflictos.

### Limpieza: **OK**

- **Sigrid**, antes de limpiar: 12 líneas `PRUEBA-IA`, las 7 antiguas y 5 de la prueba (416617–416621,
  todas en PT26/00423). Para limpiar se usó una copia de `prueba_escritura_sigrid.py` en el scratchpad
  (`f085m\prueba_marzo.py`), con dos cambios: `ANO, MES = 2026, 3` y la credencial leída del entorno
  (`sigr.ps1`, Key Vault) en lugar del `.env`. El script del repo no se tocó. `estado` ⇒ PT26/00423
  (2882718), 5 líneas. DRY-RUN de 3 sentencias, todas sobre `2882718` ⇒ `limpiar --ejecutar`:
  `affected_rows` 5 + 1 + 1, `committed: true`. Después, `estado` ⇒ «NO existe parte 2026/03 de obra
  0404». Lectura: **0 líneas** con las synckeys `partes:<id>` / `partes:<id>:ciz` de 25556–25564, y
  `PRUEBA-IA` ⇒ **7 líneas: las 7 antiguas, mismos ide, fecha, código, `can` y synckey que antes**.
- **`partes`**: comprobación de F-024 (`/api/sigrid/comprobar`, `forzar`) sobre los 4 registrados
  (25556, 25559, 25562, 25564) ⇒ `borradas: 4`. Después «Mover a la papelera» de los 9 documentos ⇒
  los 9 «Parte movido a la papelera». Estado final (lectura): los 9 documentos `is_active = false`.
  Líneas: `borrado_sigrid` 4, `omitido` 2 (25561, 25563) y sin estado 3 (25557, 25558, 25560).
  `MAX(parte_registros.id)` = 25564. `undo_log`: 424 deshecha; 425 y 426 (las de la prueba) quedan
  sin deshacer, como en F-083; la 423 de producción, intacta. No se tocó ningún parte real ni el caso
  0678.
- **sv4 y sv5 locales parados** (puertos 8014 y 8005 libres).

### Fuera de estas pruebas

M3 (exige editar Sigrid a mano: no autorizada), M4 (D15, la hace el humano) y M5 (producción con la
parte B encendida) no se han hecho. No se ha desplegado nada, no se ha hecho `push` y no se ha
encendido nada en Azure.

Tareas: **T15 `[x]`** (M2 hecha; M3 no autorizada). **T17 sigue sin marcar**: de M1 faltan la extra
automática tras el recálculo y D16, que exigen sv3 y la cola y quedan para el portal de producción.

## M4 · fuera de la feature

La reparación del caso 0678 la hace el humano a mano (D15, 2026-11-27). Ningún agente escribe en
producción ni en Sigrid para ello.

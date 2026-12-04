<!-- progress/manual_F-088.md -->
# F-088 · Verificaciones manuales

## M1, M2 y M3 · implementer, 2026-12-04, LOCAL y modo pruebas (tras desplegar)

Las hace el implementer con la autorización del humano del 2026-12-04 («push hecho haz las pruebas»,
repetida con «hecho,, haz las pruebas»). Cubre solo las escrituras de prueba de M1–M3 en Sigrid
(obra 0404, marca `PRUEBA-IA`) y su limpieza. F-088 ya estaba desplegada (sv5 y sv4
`r20261203175557`). Código: la copia `partes-wt-f088` en la rama `chore/manuales-F-088`, creada desde
`dev` 40d2c1a, que tiene el mismo código que producción. El trabajador de pruebas se cita por id de
recurso (2717792).

Un primer intento se paró sin escribir nada: el firewall de `psql-albaranes-rs9k2` no cubría la IP
del puesto. El humano creó la regla `puesto-pgris-2026-12-04` y se relanzó.

**Estado: M1 OK, con una diferencia en el último paso.** Reaprobar L2 no llega a sv5: el portal lo
para antes con su propio texto, no con «ya estaban registradas» (ver M1 · paso 5). No se duplica nada
y no vuelve el conflicto. **M2: OK. M3 (limpieza): OK.** Sigrid queda sin ninguna línea de la prueba
y las 7 `PRUEBA-IA` antiguas siguen intactas. El parte de prueba está en la papelera. sv4 y sv5
locales, parados.

### Montaje

- **Lanzadores.** Están en el scratchpad de la sesión
  (`C:\Users\pgris\AppData\Local\Temp\claude\df60977b71b41004\e7e805c0-0ecb-4470-8b9f-c7a943e77b59\scratchpad\f088m\`).
  Son copia de los de F-085 (`f085m`), apuntando a `partes-wt-f088`, y **sin** `MOVER_CIZ` ni
  `MOVER_INICIO`: aquí no hay incidencias y quedan con su valor por defecto.
- **Python y credenciales.** Se usa el `.venv` de `partes`. Las credenciales salen del Key Vault y
  solo viven en memoria. No hay ningún `.env` en la copia (comprobado).
- **sv5 local** (`127.0.0.1:8005`): `OBRA_PRUEBAS_FORZAR=true`, 0404, `PRUEBA-IA`, y
  `COLAS_*`/`BLOBS_*` vacías.
  - `/health`, **antes de cualquier escritura**:
    `{"ok":true,"modo_pruebas":true,"obra_pruebas":"0404","database":"ruesma","franquicia":"apagada"}`.
  - Log: `[transfer-cola] DESACTIVADO (faltan COLAS_*): sv5 atiende solo por HTTP`.
  - Cada registro escribe en el log `[registro] MODO PRUEBAS: la obra 0404 se ignora; se escribe en
    0404`.
- **sv4 local** (`127.0.0.1:8014`): base `partes` y `TRANSFER_BASE_URL=http://127.0.0.1:8005`. Log:
  `[transfer-cola][wiring] DESACTIVADO` y `[transfer][wiring] CABLEADO`.
- **Cómo se opera el portal.** Por su API, con los cuerpos de `static/app.js` (`f088m\p88.py`):
  - El alta va por `POST /api/partes/nuevo`. El preflight y la ejecución, por
    `/api/aprobar/preflight` y `/api/aprobar/ejecutar`.
  - Con «Pisar» o «Añadir», la ejecución lleva `pisar_claves` o `anadir_claves` con la clave
    `<grupo>::<clave>`, como `claveConGrupo`.
  - «No registrar» va sin claves. app.js lo mandaría por `encolar`, que sin colas cae al mismo
    registro síncrono.
- **Textos del modal.** Se pintan con las funciones **reales** de `app.js`, ejecutadas con node
  (`conflictosHtml` y `resultadoHtml`, con el patrón de `test_f088_modal_js.py`), y con los datos
  reales del preflight y de la ejecución. No se ha usado un navegador. Los nombres se quitan antes de
  pintar.
- **Lectura S.** Por sigrid-api `/api/sql/read`, base `ruesma` y `truncated: False`
  (`f088m\s88.py`). La **Lectura P**, de solo lectura, con `f088m\run.ps1`.

### Comprobaciones previas (solo lectura)

- **Sigrid:**
  - `MAX(hmores.ide)` = 417406.
  - **7 líneas `PRUEBA-IA` antiguas**, ninguna de esta prueba: 411030–411033 (PT26/00373), 411586
    (PT26/00375), 411591 y 411592 (PT26/00376).
  - La 0404 tiene parte en 2026/06–11 y **no en 2026/03**, así que se usa el **17 de marzo de 2026**.
  - El recurso 2717792 tiene `cla` 1, empresa 1 y está de alta.
  - El 17 de marzo ese recurso tiene líneas reales en **otra** obra (PT26/00074). sv5 busca los
    choques solo en el parte destino (`_lineas_existentes(hmoide, …)` del paso 7), así que no las ve.
- **`partes`:** el recurso no tiene ninguna línea del 2026-02-01 al 2026-04-30, ni por recurso ni por
  DNI. `MAX(parte_registros.id)` = 26109.

### Parte de prueba creado (alta manual, obra 0404, recurso 2717792, día 2026-03-17, 8 h HLGR)

| Línea | Registro | Documento |
|---|---|---|
| L1 | 26110 | `e220dfa1-e175-4565-8d86-6f7e00a326cb` |
| L2 | 26111 | el mismo (el alta añadió la línea al documento del día) |
| L3 | 26112 | el mismo |

sv5 creó en Sigrid el parte **PT26/00430** (`hmo` 2888598, 2026/03, 0404).

### M1 · añadir: **OK** (paso 5 con otro texto)

1. **Aprobar L1.** Preflight: `escribir` HLGR, sin conflictos. Ejecución: `escritas` = 26110 →
   **417410** (8 h, 236 €). El parte PT26/00430 se crea. Resultado: «1 linea(s) registradas en
   Sigrid. / Parte(s) creado(s): PT26/00430 / PT26/00430 · HLGR · 8 h → linea 417410».
2. **Alta de L2 (26111), igual que L1, y preflight.** Sale `conflictos: 1`, con clave
   `2717792|20260317|14` y la línea 417410 (`partes:26110`). **Texto del modal** (`conflictosHtml`):
   > Ya hay lineas en Sigrid con el mismo codigo de hora para ese parte, recurso y fecha. Elige que
   > hacer con cada una. Pisar: la linea actual se pone a 0 en Sigrid (no se borra) y se escribe la
   > nueva. Añadir: la de Sigrid no se toca y se escribe la nueva al lado; Sigrid sumará las dos. No
   > registrar: la nueva no se escribe. Las lineas con OTRO codigo de ese dia no se tocan.
   > recurso 2717792 · 17/03/2026 · parte PT26/00430 · HLGR
   > (●) Pisar ( ) Añadir (quedan las dos) ( ) No registrar
   > linea 417410 · HLGR · 8 h · 236 € → 0 h (escrita por esta app) nueva: 8 h · 236 €
   > Si añades: quedarán 16 h de HLGR ese día en Sigrid.

   **«Pisar» sale marcada por defecto.**
3. **Elegir «Añadir»** (`anadir_claves: ["obr-828942::2717792|20260317|14"]`). Ejecución:
   - `escritas` = 26111 → **417411**, con `junto_a: [417410]`, `motivo: "anadida: convive con la
     linea 417410 del parte PT26/00430; no se piso"` y `anadidas: ["2717792|20260317|14"]`.
   - **Resultado** (`resultadoHtml`): «1 linea(s) registradas en Sigrid. / **1 linea(s) anadidas
     junto a las que ya habia en Sigrid.** / PT26/00430 · HLGR · 8 h → linea 417411 (añadida junto a
     la linea 417410)».
   - **Log de sv5:**
     `[registro] anadida registro_id=26111 hmores_ide=417411 hmoide=2888598 junto_a=417410 origen=partes usuario=local:sin-identidad`
     y después `escritas=1 no_escritas=0 anuladas=0 filas=1`.
4. **Comprobación.**
   - **Lectura S** (`hmores` con `reside = 2717792`, `fec = 20260317` y `tex = 'PRUEBA-IA'`):

     | ide | synckey | can | tot |
     |---|---|---|---|
     | 417410 | `partes:26110` | 8.0 | 236.0 |
     | 417411 | `partes:26111` | 8.0 | 236.0 |

     Están las dos con sus horas.
   - **Lectura P:** 26111 `registrado` 417411, con `sigrid_motivo` «anadida: convive con la linea
     417410 del parte PT26/00430; no se piso» y `sigrid_registrado_by` relleno. 26110 sigue
     `registrado` 417410.
5. **Reaprobar L2.** **No da «ya estaban registradas»: el portal no lo manda a sv5.**
   - Preflight y ejecución responden **HTTP 422** con
     `{"ok": false, "error": "no hay lineas que registrar: 1 ya registrada(s) en Sigrid (no se reenvian)", "excluidas": {"registrado": 1, "borrado_sigrid": 0}}`.
   - El motivo es que sv4 excluye las líneas `registrado` antes de llamar a sv5. Es el
     comportamiento de siempre, anterior a F-088. El texto «N linea(s) ya estaban registradas (no se
     duplican)» de `resultadoHtml` sale de `ya_registradas` de sv5, y a sv5 solo se llega con una
     línea que el portal no tenga ya como `registrado`.
   - **Lo que §7 quería comprobar (R11) sí se cumple:** no se duplica nada y no vuelve el conflicto.
     El camino de sv5 (`ya_registrado` por synckey) lo cubren los tests unitarios de R11.
   - **El texto esperado en design §7 M1 lo decide el líder.**

No se comprueba «Sincronizar con Sigrid», como ya dice §7.

### M2 · no registrar y pisar: **OK**

1. **Alta de L3 (26112), igual que L1 y L2, y preflight.** Sale un solo conflicto, que **lista las
   dos**: 417410 (`partes:26110`) y 417411 (`partes:26111`). Modal: el mismo texto de cabecera que en
   M1 y «recurso 2717792 · 17/03/2026 · parte PT26/00430 · HLGR», con «Pisar» marcada. Debajo:
   > linea 417410 · HLGR · 8 h · 236 € → 0 h (escrita por esta app) nueva: 8 h · 236 €
   > linea 417411 · HLGR · 8 h · 236 € → 0 h (escrita por esta app) nueva: 8 h · 236 €
   > Si añades: quedarán 24 h de HLGR ese día en Sigrid.
2. **«No registrar»** (sin claves).
   - Ejecución: `pendientes_confirmacion` con esa clave y nada escrito. Resultado: «0 linea(s)
     registradas en Sigrid.». Log de sv5: `[registro] nada que escribir (bloqueadas=1)`.
   - **Lectura P:** 26112 queda en **`conflicto`** con el texto nuevo: «ya hay lineas en Sigrid para
     ese dia y codigo de hora (parte PT26/00430): hay que decidir si se pisan, se anade la nueva o no
     se registra».
   - El modal de resultado (`conflictosHtml` con `elegidas` = `dejar` para esa clave, R26) vuelve con
     **«No registrar» marcada**, no con «Pisar».
3. **Reaprobar L3 con «Pisar».**
   - Ejecución: `escritas` = 26112 → **417412**, con `anuladas: 2` y `pisadas: ["2717792|20260317|14"]`.
     Resultado: «1 linea(s) registradas en Sigrid. / 2 linea(s) anteriores puestas a 0 en Sigrid
     (pisadas). / PT26/00430 · HLGR · 8 h → linea 417412».
   - Log de sv5:
     `pisada a 0 ide=417410 … can_antes=8.0 origen=partes registro_id=26112`,
     `pisada a 0 ide=417411 … can_antes=8.0 origen=partes registro_id=26112` y
     `escritas=1 no_escritas=0 anuladas=2 filas=3`.
   - **Lectura S:**

     | ide | synckey | can | tot |
     |---|---|---|---|
     | 417410 | `partes:26110` | **0.0** | **0.0** |
     | 417411 | `partes:26111` | **0.0** | **0.0** |
     | 417412 | `partes:26112` | 8.0 | 236.0 |

   **«Pisar» sigue como antes.** En `partes`, 26110 y 26111 siguen `registrado`. Es el caso conocido
   de design §1: F-052 las daría `anulada_en_sigrid`.

### M3 · limpieza: **OK**

- **Sigrid antes de limpiar:** `COUNT(*) … tex = 'PRUEBA-IA'` = **10**. Son las 7 antiguas más 3 de
  la prueba (417410–417412). El parte 2888598 (PT26/00430, con la marca en su descripción) tiene solo
  esas 3 líneas.
- **Herramienta.** Se usó la copia de `prueba_escritura_sigrid.py` de F-085 (`f088m\prueba_marzo.py`).
  Tiene dos cambios respecto al script del repo: `ANO, MES = 2026, 3` y la credencial leída del entorno
  (`sigr.ps1`, Key Vault) en lugar del `.env`. El script del repo no se tocó. No se lanzó `estado`
  porque imprime el nombre del recurso.
- **`limpiar` en simulación.** DRY-RUN de 3 sentencias, todas sobre `2888598`:
  - `DELETE FROM hmores WHERE hmoide = ? AND CAST(tex AS NVARCHAR(200)) = 'PRUEBA-IA'`;
  - `DELETE FROM hmo …` y `DELETE FROM con …`, solo si el parte queda vacío.

  Ninguna toca otro parte.
- **`limpiar --ejecutar`:** `affected_rows` 3 + 1 + 1 y `committed: true`.
- **Sigrid después:**
  - `PRUEBA-IA`: **7 líneas, las 7 antiguas**, con los mismos ide, parte, fecha, código, `can`, `tot`
    y synckey que antes.
  - Del parte 2888598 no queda nada: ni líneas ni cabecera.
  - La Lectura S de M1 da 0 filas.
  - **El `COUNT(*) = 0` de design §7 M3 no se da: da 7, por las 7 antiguas, que no son de esta
    prueba.** Ya pasaba en F-085.
- **`partes`:**
  - Comprobación de F-024 (`/api/sigrid/comprobar`, `forzar`) sobre 26110–26112: `borradas: 3`. Las 3
    quedan `borrado_sigrid` («el parte PT26/00430 ya no existe»).
  - Después, «Mover a la papelera» del documento `e220dfa1-…`: «Parte movido a la papelera». Lectura
    P: `is_active = false`.
  - No se tocó ningún otro parte.
- **sv4 y sv5 locales parados.** Los puertos 8014 y 8005 están libres.

### Lo que no se pudo verificar, y por qué

- **«ya estaban registradas» al reaprobar L2**: el portal no reenvía a sv5 una línea `registrado`
  (M1 · paso 5).
- **El modal en un navegador**: sus textos se han sacado con las funciones reales de `app.js` en node,
  no en la página.
- **«Sincronizar con Sigrid»** y **la cola**: fuera de M1–M3 por design §7.

No se ha desplegado nada, no se ha hecho `push` y no se ha tocado ningún `.env`.

# F-088 · Diseño

**Nivel de rigor: `critico`.** Disparador 2 de «Niveles de rigor» (`CHECKPOINTS.md`): escribe en
producción, `hmores` de Sigrid (`ruesma`): con «añadir», sv5 inserta una línea con las mismas horas
de recurso, día y código que otra que ya hay y la deja (`registro_pipeline.py`,
`sigrid_write_client.stmt_insert_linea`). No hay sentencia nueva: cambia qué se escribe y cuándo.

## 1. Cómo es hoy (contrastado con `dev` a2ae96b)

- sv5, paso 7 de `RegistroPipeline._evaluar` (≈510–557): primero omite lo que choca con un parte
  CERRADO (`motivo_choque`), luego lo que no se puede pisar (`_motivo_sin_pisado`:
  `incidencia_en_sigrid`, `linea_enlazada`) y lo demás lo ofrece como `Conflicto`
  (`_conflictos`, una por `clave_conflicto` = `recurso|fecha|horide`, con todas sus `registros`
  y todas sus `lineas`). `_registrar_bajo_lock` (≈903–948): clave en `pisar_claves` ⇒
  `stmt_anular_linea` de cada línea y el `INSERT` con `pisadas`; si no ⇒ `pendientes_confirmacion`
  y sus registros no se escriben (`bloqueadas`).
- sv4: `conflictosHtml` (`app.js` ≈4236) pinta una casilla `ap-pisar` marcada por conflicto; la
  recogen el modal de aprobar (≈5398, «Registrar (pisando las marcadas)») y el de resultado
  (≈4488, «Pisar las marcadas» / «Dejarlo asi»). `planEnvio` manda por `ejecutar` (HTTP síncrono)
  la obra con alguna clave y por la cola la que no. El servidor reparte con `repartir_claves`
  (`reparto_obras.py`); `encolar` rechaza `pisar_claves` (`app.py` ≈3490) y el publicador y el
  consumidor de la cola las vacían o ignoran.
- Ya hoy, sin F-088: una línea del portal que choca con OTRA línea del portal ya registrada
  (`partes:<otro id>`) es conflicto, y pisarla la deja a 0 en Sigrid mientras el portal la sigue
  viendo `registrado` (F-052 la da `anulada_en_sigrid`). «Añadir» es la salida limpia de ese caso.

## 2. sv5 (`services/partes-transfer/`)

- **`application/services/pisado.py`** (regla pura): `MOTIVO_ANADIDA = "anadida"` y
  `motivo_anadida(ides: Sequence[int], parte_cod: str | None) -> str`:
  `anadida: convive con la linea 9001 del parte PT26/00314; no se piso` (plural con
  `nombrar_lineas`: «conviven con las lineas …»; `[:LIMITE_MOTIVO]`).
- **`domain/models/registro_models.py`**: `ResultadoRegistro.anadidas: list[str]` (claves, como
  `pisadas`). `Conflicto` no cambia (D1 = (a)): el preflight no cambia de forma.
- **`application/pipelines/registro_pipeline.py`**: `ejecutar`, `registrar` y
  `_registrar_bajo_lock` ganan `anadir_claves: set[str] | None = None`. En el bucle de conflictos:

  ```
  ambas = pisar & anadir            # R4: WARNING decision_ambigua por clave; ni una ni otra
  c.clave in pisar  - ambas  -> pisadas (como hoy)
  c.clave in anadir - ambas  -> res.anadidas.append(c.clave); NO bloqueadas;
                                anadida_de[rid] = (c.lineas, c.parte_cod) por cada rid
  resto                      -> pendientes_confirmacion + bloqueadas (como hoy)
  ```

  Las añadidas siguen el camino de escritura de siempre (`mover`, `fin_mismo_dia` o
  `stmt_insert_linea` sin `pisadas`), con la guarda de parte abierto. Tras `confirmar_escritas`,
  a cada escrita confirmada de `anadida_de` se le pone `junto_a` (ides ordenados) y `motivo`
  (`motivo_anadida` con el `parte_cod` de la línea que choca) y se emite `_log_anadida` (R8):
  `[registro] anadida registro_id=%s hmores_ide=%s hmoide=%s junto_a=%s origen=%s usuario=%s`,
  `origen` = `origen_linea` de cada una, separados por comas. Una añadida que no entra sale por
  `_omitir_no_escritas` sin cambios (R7); como no tiene pisadas, nunca es `pisada_no_anulada`.
  `_evaluar` no cambia: las omisiones de R6 ocurren antes de que exista el conflicto.
- **`interface_adapters/api/app.py`**: `PeticionIn.anadir_claves: list[str] =
  Field(default_factory=list)`; `ejecutar` pasa `anadir_claves=set(p.anadir_claves)`. `preflight`
  lo ignora (consultivo). Docstring de cabecera.
- **`interface_adapters/resultado_json.py`**: `"anadidas": r.anadidas`. Las escritas ya viajan
  como dicts: `junto_a` y `motivo` van dentro, solo en las añadidas.
- **`interface_adapters/queue/transfer_consumer.py`**: solo el docstring («`pisar_claves` y
  `anadir_claves` se ignoran siempre»); ya llama a `registrar(contexto, usuario=…)` sin claves.

## 3. sv4 (`services/partes-front/`)

- **`interface_adapters/web/app.py`**: `Preparado` gana `anadir: dict[str, list[str]]`;
  `_preparar_registro` reparte `anadir_claves` con `repartir_claves` (None ⇒ el mismo 422 que hoy,
  con el texto «cada clave que pisar o añadir…») y, si una clave con prefijo está en las dos listas,
  422 `una clave no puede pisarse y añadirse a la vez` (R16), antes de llamar a sv5.
  `_payload_grupo(grupo, claves, actor, anadir=())` añade `"anadir_claves": list(anadir)`;
  `aprobar_ejecutar` pasa `preparado.anadir[grupo.clave]`; el preflight pasa `()`.
  `aprobar_encolar`: `anadir_claves` no vacía ⇒ 422 `añadir no viaja por la cola: usa
  /api/aprobar/ejecutar`, junto al rechazo de `pisar_claves` (R17).
- **`infrastructure/transfer/transfer_queue_publisher.py`**: `"anadir_claves": []` en el sobre.
- **`application/services/reparto_obras.py`**: `agregar_ejecucion` concatena `anadidas` (R18);
  `_estado` del listado: `… : decide si se pisa, se anade o no se registra` (R20).
- **`infrastructure/database/parte_repository.py`**, `marcar_registros_sigrid`: en una escrita,
  `reg.sigrid_motivo = (e.get("motivo") or motivo_ok or None)` recortado a 255 (R19); el motivo
  de `conflicto` pasa a `…: hay que decidir si se pisan, se anade la nueva o no se registra` (R20).
  Sin columnas nuevas ni migración (D3, D5).
- **`static/app.js`** (sin build; testeable con node como `test_f053_textos_pisado.py`):
  - `conflictosHtml(conflictos, grupo, elegidas)`: el texto de cabecera explica las tres opciones
    (R22, conserva «(no se borra)» y «→ 0 h»); por conflicto, en `div.ap-conf-op`, tres radios
    `class='ap-conf-op'` `name='ap-conf-<grupo>::<clave>'`, `value` = `pisar|anadir|dejar` y
    `data-clave` = `claveConGrupo(grupo, c.clave)`. Elegida: `elegidas[clave]` o `pisar`. Debajo de
    las líneas, `Si añades: quedaran X h de <codigo> ese dia en Sigrid` (Σ `lineas[].can` +
    `nueva_can`). El tercer parámetro es opcional: `grupoHtml` sigue llamando con dos (F-022).
  - `decisionesConflictos(caja)` (nueva, pura sobre el DOM): `{pisar: [...], anadir: [...],
    dejar: [...]}` con los `data-clave` de los radios marcados.
  - Modal de aprobar: con conflictos, título «Confirmar: hay lineas que ya estan en Sigrid» y botón
    «Registrar con lo elegido»; `planEnvio(grupos, pisar.concat(anadir))` (firma de hoy) y
    `confirmar(peticion, plan, dec, …)` con `dec = {pisar, anadir, dejar}`: la llamada síncrona
    manda `pisar_claves: clavesDe(plan.sincronos, dec.pisar)` y `anadir_claves:
    clavesDe(plan.sincronos, dec.anadir)`.
  - `mostrarResultadoGrupos` recibe `dec` y pinta los pendientes con `elegidas` = `dejar` para las
    claves de `dec.dejar` (R26); botón «Aplicar lo elegido»: sin pisar ni añadir, cierra y recarga
    como hoy; «Dejarlo asi» no cambia.
  - `resultadoHtml`: la frase de `anadidas` (R27) y «(añadida junto a la linea N)» en cada escrita
    con `junto_a`.
- **`static/styles.css`**: `.ap-conf-op` (las tres opciones en una fila, que salta de línea en
  móvil).

## 4. Qué pasa después, con dos líneas conviviendo (D3, D4)

| Situación | Qué pasa | ¿Cambia código? |
|---|---|---|
| Reaprobar la línea añadida | Su synckey ya está: `ya_registrado` (paso 6), sin conflicto (R11) | No |
| Otra línea del portal, mismo recurso, día y código | Choca con la de Sigrid Y con la añadida: un conflicto que las lista todas; se decide otra vez (R12). Pisar las pondría a 0 a las dos | No |
| La añadida no entra (parte cerrado entre medias) | `omitido · parte_no_abierto`; al reaprobar vuelve el conflicto con «Pisar» por defecto: hay que volver a elegir «Añadir» | No (D3 b lo recordaría) |
| «Sincronizar con Sigrid» (F-052) | La añadida casa por synckey (`igual`); la otra sigue como estaba (`solo_sigrid_*` o casada con su línea del portal) | No |
| Reajuste por reparto (F-046) | Una añadida es una línea `registrado` más: su `UPDATE` no mira choques. Una extra NUEVA que choca se sigue rechazando (`MOTIVO_CHOQUE`), sin opción de añadir | No |
| Franquicia (F-056) | `extras_del_periodo` suma lo que hay en Sigrid: si se añade una `HE*`, E incluye las dos y el ajuste A compensa sobre esa suma (Sigrid manda) | No |
| Extras y reparto del portal (sv3, F-045) | Se calculan con las líneas del portal; las ajenas de Sigrid nunca entraron | No |

Cómputo del día: Sigrid suma las dos líneas en el parte y en el asiento analítico (Σ `tot`, F-031).
Es el efecto pedido; el modal lo enseña antes (R22) y no se bloquea (D4).

## 5. Rastro (D5)

Quién: `sigrid_registrado_by` de la línea del portal (ya existe) y `usuario=` en el INFO de sv5.
Sobre qué línea: `junto_a` en el INFO y en `sigrid_motivo` («anadida: convive con la linea N del
parte P»). Se **guarda** en `sigrid_motivo` (R19), pero el badge `registrado` de los templates no lo
enseña: queda en la base y en el log, no en pantalla. Sin nombres, DNIs ni `tex`.

## 6. Límite de servicio, gemelos y otras features

- sv5 decide y escribe; sv4 pinta, recoge la decisión y la traza. sv3 no cambia. Nada se copia
  entre servicios: el texto del motivo lo arma sv5 y sv4 lo guarda tal cual.
- **Gemelos de la lista cerrada de `CLAUDE.md`: no se toca ninguno** (`orm_models.py`,
  `congelacion.py`, `recurso_conciliador.py`, `obras_agrupadas.py` y demás quedan igual).
- **F-081** (spec sin aprobar, `partes-wt-f081`): no se pisan en comportamiento. F-081 no toca
  `registro_pipeline.py` ni `pisado.py` y edita una línea ya registrada (una añadida también, sin
  regla nueva). Chocan en texto: `registro_models.py`, `api/app.py`, `web/app.py`,
  `parte_repository.py`, `app.js`, `styles.css`, `ARCHITECTURE.md` y `azure-apps/partes.md`
  (bloques distintos); quien llegue segundo hace el merge. Ninguna de las dos depende de la otra.
- **F-053**: «pisar» no cambia (R9). **F-022**: claves con prefijo y control fuera del pliegue.

## 7. Verificaciones manuales (`MANUAL (humano)`)

Lectura P = `psql -X -v ON_ERROR_STOP=1 -c "<sql>" "host=<servidor> dbname=partes user=<usuario>
sslmode=require"` (solo lectura). Lectura S = la de F-083 §8 (`Invoke-RestMethod … /api/sql/read`,
clave del Key Vault, base `ruesma`).

- **M0 (antes de implementar, solo lectura, la pasa el líder)**: cuánto se usa hoy y qué cubriría
  D1 (b)/(c). Lectura P:
  `SELECT CASE WHEN sigrid_estado = 'conflicto' THEN 'conflicto' ELSE split_part(sigrid_motivo, ':', 1) END AS motivo, COUNT(*) AS lineas, MIN(sigrid_registrado_at_utc) AS desde, MAX(sigrid_registrado_at_utc) AS hasta FROM parte_registros WHERE deleted_at_utc IS NULL AND (sigrid_estado = 'conflicto' OR (sigrid_estado = 'omitido' AND split_part(sigrid_motivo, ':', 1) IN ('parte_cerrado', 'linea_enlazada', 'incidencia_en_sigrid'))) GROUP BY 1 ORDER BY 1;`
  Sin datos personales en la salida. Si `linea_enlazada` o `parte_cerrado` son muchas, D1 (b)/(c)
  pesa más.
- **M1 (local, modo pruebas: sv5 con `OBRA_PRUEBAS_FORZAR=true`, obra 0404, marca `PRUEBA-IA`)**:
  aprobar una línea L1 (recurso R, día D, código ordinario); dar de alta en el portal una L2 con
  el mismo R, D y código y aprobarla: el modal ofrece el conflicto con «Pisar» marcada; elegir
  «Añadir». Comprobar: el resultado dice «1 linea(s) anadidas…»; L2 `registrado` con el motivo
  `anadida: convive con la linea <ide de L1>…`; Lectura S `SELECT ide, synckey, can, tot FROM hmores
  WHERE reside = <R> AND fec = <D> AND tex = 'PRUEBA-IA'` da las dos con sus horas; el log de sv5
  tiene `[registro] anadida`; reaprobar L2 da «ya estaban registradas». No se comprueba
  «Sincronizar con Sigrid»: con `OBRA_PRUEBAS_FORZAR` lo escrito va a la 0404 y la obra del portal
  es otra, así que la sincronización de su ámbito no ve esas líneas (§4 explica el casado por synckey).
- **M2 (mismo entorno)**: una L3 igual: el conflicto lista las dos; «No registrar» ⇒ L3
  `conflicto` con el texto nuevo; reaprobar L3 con «Pisar» ⇒ L1 y L2 a 0 en Sigrid (Lectura S) y
  L3 escrita: «pisar» sigue como hoy.
- **M3 (limpieza)**: `python prueba_escritura_sigrid.py limpiar` (simulación) y, revisado,
  `limpiar --ejecutar`; Lectura S `SELECT COUNT(*) FROM hmores WHERE tex = 'PRUEBA-IA'` = 0; las
  L1–L3 a la papelera. Como en F-085 M1 (`progress/manual_F-085.md`).
- Por cola no hay prueba manual: R14 y R17 la cubren en unit.

## 8. Ficheros

**Crear**: sv5 `tests/test_f088_pipeline_anadir.py` (R1–R12, con `tests/dobles.py`),
`tests/test_f088_contrato.py` (R13, R14); sv4 `tests/test_f088_envio.py` (R15–R20, SQLite y
dobles de F-022/F-002), `tests/test_f088_modal_js.py` (R21–R28, node; sin node, se salta) y un test
de R29 sobre `docs/ARCHITECTURE.md`.
**Modificar**: sv5 `pisado.py`, `registro_models.py`, `registro_pipeline.py` (y su docstring, paso
9), `api/app.py`, `resultado_json.py`, `transfer_consumer.py` (docstring); sv4 `web/app.py`,
`transfer_queue_publisher.py`, `reparto_obras.py`, `parte_repository.py`, `static/app.js`,
`static/styles.css`; `docs/ARCHITECTURE.md` (doble canal y semántica 16, párrafo F-053);
`azure-apps/partes.md` (commit aparte, §9).
**Tests existentes que cambian, con su porqué en el informe** (cambia el texto pedido, no se relaja
nada): `partes-front/tests/test_f053_textos_pisado.py` (r19: «Marca las que quieras pisar…» ⇒ el
texto de R22; siguen «(no se borra)», «→ 0 h» y el `value` con prefijo, ahora `data-clave`),
`test_f022_reparto_obras.py` (≈362, «decide si se pisa»), `test_f022_vistas_seleccion.py:396`
(`ap-pisar` ⇒ `ap-conf-op`, para que no quede vacío).
**NO se tocan**: `sigrid_write_client.py` (ninguna sentencia nueva), `reajuste_pipeline.py`,
`reajuste_lineas.py`, `franquicia_pipeline.py`, `estado_parte.py`, `parte_abierto.py`,
`racha_ciz.py`, `reglas_registro.py`, `sincronizacion.py`, `sincronizar_ambito.py`, `orm_models.py`
(sv3 y sv4), sv1–sv3, `infra/`, `prueba_escritura_sigrid.py`.

## 9. Frontera

**¿Cruza la frontera del proyecto? Sí.** No cambia ningún recurso compartido (ni Sigrid a nivel de
esquema, ni `psql-albaranes-rs9k2`, ni colas, ni variables), pero cambia el contrato interno
sv4 → sv5 que `azure-apps/partes.md` documenta, y lo que `partes` deja en los partes de Sigrid:
- `azure-apps/partes.md` (commit aparte, `git pull --rebase` antes, push del humano): §3.4 y la
  nota de F-022 (≈142: `{obra, lineas, pisar_claves, anadir_claves, usuario}`; ≈553: las claves de
  añadir viajan como `<obra>::<clave>`, solo por `ejecutar`); §3.5 punto 5 (≈809–829: «añadir»
  escribe la nueva sin tocar la otra, y el resultado trae `anadidas` y `junto_a`/`motivo`); punto 6
  (≈831: «escrita» puede venir «añadida junto a…»); y la nota a `porcentajes` (≈919–935): desde
  F-088, una línea de `partes` puede convivir a propósito con una de `porcentajes:` del mismo
  recurso, día y código; su `dedicacion-transfer`, que borra al pisar, la vería como conflicto.
- `dedicacion.md` es de `porcentajes`: no se toca.

**Despliegue**: sin interruptor. Primero sv5 y después sv4. sv5 nuevo con sv4 viejo: nada cambia
(sin `anadir_claves`). sv4 nuevo con sv5 viejo: Pydantic ignora el campo desconocido y la línea
se queda `conflicto` (falla a lo seguro, sin escribir de más). Vuelta atrás: la imagen anterior;
lo ya añadido se queda en Sigrid (dos líneas), como lo pisado se queda a 0.

## 10. Riesgos y alternativas descartadas

- **Horas duplicadas por error**: «Añadir» al lado de «Pisar» invita a equivocarse. Mitigación:
  «Pisar» por defecto, la suma resultante a la vista (R22) y el rastro (R8, R19). Si sale mal,
  se corrige en Sigrid o se reaprueba otra línea con «Pisar».
- **La clave no lleva los ides vistos**: entre el modal y la escritura puede aparecer otra línea
  que choque y «añadir» (como «pisar» hoy) se aplica a todas las de esa clave. Para «añadir» no es
  destructivo. Atarlo a los ides es una mejora también para «pisar»: fuera de alcance.
- **Clave sin partida en obra no agrupada**: dos líneas del portal de partidas distintas comparten
  clave; «añadir» las escribe todas (ya pasa con «pisar»).
- Descartadas: un mapa `decisiones` que sustituya a `pisar_claves` (rompe el contrato y obliga a
  desplegar a la vez: D2 b); dejar «añadir» por la cola (D2 c): no destruye, pero es una decisión
  humana del modal y su respuesta se espera ahí, como la de pisar.

## 11. Decisiones

| Decisión | Opciones | Recomendado | Decidido |
|---|---|---|---|
| D1 ¿«Añadir» también en lo que hoy se omite sin preguntar? (R6) | (a) No: solo en los conflictos que hoy se confirman; `parte_cerrado`, `linea_enlazada` e `incidencia_en_sigrid` siguen omitidas; (b) (a) + `linea_enlazada` pasa a conflicto SIN «Pisar» («Añadir» o «No registrar», por defecto «No registrar»; por la cola quedaría `conflicto` en vez de `omitido`); (c) (b) + `parte_cerrado` (la nueva iría al parte En registro o al complementario) | (a): es lo literal (el modal), y M0 dice si (b) merece feature propia. Incidencia: nunca, la duplicaría | (a) · humano 2026-12-02 |
| D2 ¿Cómo viaja la decisión? (R13–R17) | (a) lista nueva `anadir_claves`, mismo formato que `pisar_claves`, solo por HTTP síncrono; cola, publicador y consumidor la vacían o ignoran; (b) mapa `decisiones {clave: pisar\|anadir}` en lugar de `pisar_claves`; (c) (a) pero «añadir» también por la cola | (a) | (a) · humano 2026-12-02 |
| D3 ¿Se recuerda la decisión? (R11, R12) | (a) No hace falta guardar nada: escrita, la synckey hace que la añadida no vuelva a chocar; una línea nueva se decide otra vez; (b) columna nueva en `parte_registros` (gemelo sv3/sv4 + migración) para preseleccionar «Añadir» al reaprobar una que no entró | (a) | (a) · humano 2026-12-02 |
| D4 ¿Qué se hace con la suma del día en Sigrid? (R22) | (a) Informar en el modal de las horas que quedarán; no se bloquea; (b) (a) + no ofrecer «Añadir» si la suma del código ese día pasa de 24 h | (a) | (a) · humano 2026-12-02 |
| D5 Rastro (R3, R8, R19) | (a) INFO de sv5 con `junto_a` y `usuario` + `sigrid_motivo` «anadida: convive con…» + `sigrid_registrado_by`; (b) (a) + entrada en `undo_log` | (a) | (a) · humano 2026-12-02 |
| D6 Forma del control (R21–R26) | (a) tres radios por conflicto en los dos modales, «Pisar» por defecto; en el de resultado, lo dejado en «No registrar» vuelve así; (b) igual pero el de resultado siempre con «Pisar» (como hoy la casilla); (c) un desplegable por conflicto | (a) | (a) · humano 2026-12-02 |
| D7 ¿«Pisar» por defecto también si lo que choca es de esta app (`partes:`)? | (a) Sí, siempre (lo literal); (b) «Añadir» por defecto cuando todas las que chocan son `partes:` de otras líneas del portal | (a) | (a) · humano 2026-12-02 |

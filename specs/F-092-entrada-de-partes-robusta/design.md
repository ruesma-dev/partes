<!-- specs/F-092-entrada-de-partes-robusta/design.md -->
# F-092 · Diseño técnico

**Rigor: `critico`.** Disparador 2 de «Niveles de rigor» (`CHECKPOINTS.md`): la herramienta de
reparación escribe en producción (`parte_documents` de la base `partes` y la biblioteca de
SharePoint). Disparador 3: `infra/add_secrets_partes.ps1` maneja los secretos del Key Vault.

## 1. Servicios, límite y frontera

- **sv3** (`services/partes-persistencia`): el casado de partida leída (es el único que casa
  por código en la ingesta), el nombre con que se archiva una foto y la herramienta de
  reparación (es el único que archiva en SharePoint y ya tiene blob, Graph y base).
- **sv2** (`services/partes-api`): el MIME de la imagen que se manda al proveedor. Es quien
  sabe qué admite el proveedor y el único punto por el que pasa todo adjunto, venga de sv1 o
  de un mensaje ya encolado. **sv1 no se toca** (D2).
- **infra**: `add_secrets_partes.ps1` y las alertas. **sv4 y sv5 no se tocan.**
- Nada se copia entre servicios y la lista cerrada de duplicados no crece. `obras_agrupadas.py`
  (cuatro copias) no se toca: sus `normalizar`/`clave` son de postventa y VAR, no del casado por
  código. `_casar_partida_por_codigo` de sv4 (`app.py`, solo al cambiar la obra de un parte) se
  queda como está: lo que deje en blanco lo casa sv3 en la pasada de la siguiente ingesta (R7).
- **¿Cruza la frontera del proyecto?** **Sí.** (a) Recursos nuevos de Azure en `rg-partes-dev`:
  un grupo de acción y tres reglas de alerta sobre `log-partes-dev`. (b) Un paso de operación
  sobre el servidor COMPARTIDO `psql-albaranes-rs9k2` (`max_connections` a 350, §8), decidido
  por el humano el 2026-12-11: el parámetro lo cambia el líder con su orden y el reinicio lo
  decide el humano. Ni endpoint, ni tabla, ni variable de entorno nuevos. Se actualiza
  `azure-apps/partes.md` (§10); los documentos del servidor y del datamart son de otros
  proyectos y no se tocan (aviso en §8).

## 2. Lo que ya existe y condiciona el diseño

- `_match_codigo_leido(leida, hojas)` (sv3, `partida_conciliador.py`): igualdad de `norm_cod` y,
  si no, prefijo único. `conciliar_todos` repasa TODAS las líneas de partes activos en cada
  ingesta (salvo `manual` y entradas), así que lo guardado se arregla solo tras desplegar.
  `norm_cod` lo usa también `juntar_lineas.clave_partida` (F-080, F-089): no se cambia.
- `ExtractPartePipeline._build_attachment` (sv2): `final_mime = mime_type or guessed_mime or
  "image/jpeg"`; con `application/octet-stream` el primer término gana y el proveedor da 400. Un
  PDF con ese MIME y nombre `.pdf` ya se trata bien (sv1 `PdfPageSplitter` y sv2 miran el nombre
  en minúsculas). sv1 solo admite `.pdf/.jpg/.jpeg/.png/.webp` o su MIME (`_is_eligible`).
- `SharePointParteStorage._safe_filename` (sv3) añade `.pdf` a todo lo que no acaba en `.pdf` y
  `upload_parte_pdf` sube siempre con `application/pdf`: una foto quedaría `foto.jpeg.pdf`, que
  SharePoint no abre. La vista previa del portal sí la pinta (elige el tipo por
  `source_filename`: `.pdf`, `.png`, `.jpg`, `.jpeg`; no `.webp`).
- `_archive_to_sharepoint` (sv3) guarda sin URL si Graph falla y nadie reintenta. El parte guarda
  `raw_context_json` con `transport.document_id` (lo pone sv1 en `_build_context` y sv2 lo
  reenvía intacto) y `source_sha256` (el sha256 del mismo fichero que está en `input/`).
- sv1 con poco correo solo escribe a nivel DEBUG; sí deja a INFO «Arranque
  email-partes-ingestor» en cada arranque y a ERROR «error en run_once, continuando...» en cada
  ciclo fallido. Los logs están en `ContainerAppConsoleLogs_CL` (`ContainerAppName_s`, `Log_s`).
- sv3 y sv4 crean su motor con el pool por defecto de SQLAlchemy (5 + 10 por réplica).

## 3. Partida (sv3, `application/services/partida_conciliador.py`, capa application)

- `_plegar(grupos: tuple[str, ...]) -> tuple[str, ...]`: en cada grupo con alguna letra
  (`not g.isdigit()`), `L` → `I` y `1` → `I`; los numéricos, intactos.
- `_buscar(objetivo, hojas, clave) -> tuple[PartidaNodo | None, int]`: la lógica de hoy
  (igualdad única; si no hay iguales, prefijo único) con `clave(h.cod)`; devuelve además cuántos
  candidatos vio (iguales + de prefijo).
- `_match_codigo_leido(leida, hojas) -> tuple[PartidaNodo | None, bool]` (nadie más la llama):
  primero `_buscar` con `norm_cod`; si devuelve nodo o vio algún candidato, ese es el resultado y
  el segundo valor es `False` (R3). Solo con 0 candidatos repite con `lambda c:
  _plegar(norm_cod(c))` y devuelve `(nodo, True)` si casa (R1, R4).
- `casar` desempaqueta la pareja y, si es tolerante, deja el log INFO `[partida-concil]
  registro=%s obra=%s: partida leida %r casada por tolerancia con %s` (R2). El update que
  devuelve no cambia de forma.
- No hay valor nuevo de `partida_match_method`: sigue `'parte'` (sv4 lo pinta y no se toca).

## 4. Fotos (sv2 y sv3)

- sv2, `application/pipelines/extract_parte_pipeline.py`: constantes de módulo
  `_MIME_POR_EXTENSION = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
  ".webp": "image/webp"}` e `_IMAGENES_ADMITIDAS`; función `mime_de_imagen(declarado: str,
  filename: str) -> str`: el declarado (en minúsculas) si es admitido; si no, la tabla con
  `Path(filename).suffix.lower()`; si no, `image/jpeg` (R8–R11). `_build_attachment` la usa en la
  rama de imagen; la de PDF no cambia (R12). Se quita `mimetypes` (su tabla depende del sistema).
- El worker de sv2 no cambia: reenvía `mime_type` del mensaje tal cual (R13); sv3 no lo usa.
- sv3, `infrastructure/storage/sharepoint_parte_storage.py` (capa infrastructure):
  `_safe_filename` conserva el nombre si acaba en una extensión de imagen de la misma tabla
  (copia local de cuatro literales; no es lógica compartida); `_content_type(nombre) -> str`
  devuelve el de la imagen o `application/pdf`, y `upload_parte_pdf` lo pasa a
  `_upload_by_parent` (R14, R15). El nombre del método no cambia.

## 5. Reparación (herramienta de consola de sv3)

- `application/services/reparacion_pdf.py` (application, puro, sin red ni base):
  `Candidato` (dataclass: `document_id`, `obra_codigo`, `fecha`, `estado`, `source_filename`,
  `source_sha256`, `transporte`), `transporte_de(raw_context_json) -> str | None` (R17),
  `clasificar(c, leer_blob) -> tuple[str, bytes | None]` (R18; `leer_blob` devuelve `None` si el
  blob no existe) y `reparar(candidatos, *, leer_blob, subir, guardar, esperados) -> Resultado`
  (R21–R24; `subir` y `guardar` inyectados; `guardar` devuelve si escribió la fila).
- `reparar_pdf_sharepoint.py` (raíz de sv3, como `medir_casado_recursos.py`): argumentos
  `--desde`, `--ejecutar`, `--esperados`; motor propio con `settings.database_url` (R25);
  `construir_blob_cliente` y `SharePointParteStorage` con los mismos ajustes que `build_app`;
  informe en `logs/reparacion_pdf_<AAAAMMDD-HHMM>.md` y `.csv` (R19, R20). Si SharePoint no está
  configurado (`settings.sharepoint_enabled` falso), `--ejecutar` termina con error sin tocar nada.
- **SQL** (solo el de la herramienta, base `partes`, tabla `parte_documents`; sin esquema nuevo
  ni fichero `NN_*.sql`). Lectura, en transacción `READ ONLY`: `id, obra_codigo, fecha,
  is_active, sustituido_por_id, source_filename, source_sha256, raw_context_json` donde
  `COALESCE(sharepoint_item_id,'') = ''`, `(is_active OR sustituido_por_id IS NOT NULL)` y
  `created_at_utc >= :desde`. Escritura, una transacción por parte: `UPDATE parte_documents SET
  sharepoint_url, sharepoint_item_id, sharepoint_drive_id WHERE id = :id AND
  COALESCE(sharepoint_item_id,'') = ''`.
- El fichero se sube a la carpeta del mes en que se repara (como hace la ingesta con el día en
  que guarda). Si se corta entre la subida y el UPDATE, repetir sube el mismo nombre encima.
- Precondiciones de quien lo lanza: `.env` de sv3 apuntando a producción y `az login` con
  lectura de blobs en `stpartespt7m3`. Si falta algo, la simulación falla sin escribir.

## 6. Secretos (`infra/`)

- `infra/lib_secretos_partes.ps1` (nuevo): `Test-FormaSecreto -Nombre -Valor` devuelve `$null`
  si vale o el texto de la regla incumplida (R27), sin el valor. Sin efectos: lo cargan el script
  y los tests (con `powershell -NoProfile`, si está en el PATH; si no, se saltan).
- `infra/add_secrets_partes.ps1`: `param([string[]]$Solo, [switch]$SoloValidar)`; conserva la
  tabla de los seis nombres. Por secreto: `Read-Host -AsSecureString` → `Test-FormaSecreto` →
  (si no es `-SoloValidar`) API REST del Key Vault con el token de `az account get-access-token
  --resource https://vault.azure.net`: `GET` del valor anterior (404 = no había), `PUT` con el
  cuerpo `{"value": …}` de `ConvertTo-Json` enviado como bytes UTF-8, `GET` y comparación con
  `-ceq`; si difiere, `PUT` del anterior y `throw` (R28, R29). TLS 1.2 forzado.
- Trampas de PowerShell 5.1 que el reviewer mira: `${nombre}?api-version=…` (el `?` forma parte
  del nombre de variable), `Invoke-RestMethod` manda las cadenas en ISO-8859-1 (por eso bytes) y
  ni el valor ni el token aparecen en `Write-Host`, `throw` ni en argumentos de `az`.
- Motivo de fondo: en 5.1 un argumento con comillas dobles pasado a `az.cmd` las pierde; un
  JSON sin comillas deja de serlo y `parse_graph_key` lo toma por «raw token». Es una hipótesis
  no reproducida, y el diseño no depende de ella: el valor deja de pasar por la línea de
  comandos, se valida antes (M3) y se compara al releerlo.

## 7. Aviso (`infra/`, Azure Monitor)

- `infra/alertas_partes.json` (nuevo, plantilla ARM en JSON, sin Bicep): parámetros `correos`
  (cadena separada por comas), `workspaceId`, `tags` y los umbrales; recursos: grupo de acción
  `ag-partes-avisos` con un receptor de correo por dirección y tres
  `Microsoft.Insights/scheduledQueryRules` (R34), frecuencia 5 min, que se resuelven solas.
  Consultas con comillas simples, p. ej. `ContainerAppConsoleLogs_CL | where ContainerAppName_s
  == 'ca-sv1-poller' and Log_s has 'Arranque email-partes-ingestor'`, medidas por recuento.
- `infra/add_alertas_partes.ps1` (nuevo): `param([string]$Correos, [switch]$Aplicar,
  [switch]$Quitar)`. Escribe los parámetros en un fichero temporal sin BOM (no lleva secretos;
  se borra en `finally`) y llama a `az deployment group what-if` o `create`; `-Quitar` usa `az
  resource delete`. No necesita la extensión `scheduled-query` (R35, R36).
- La consulta vive en un fichero y no en un argumento: es la misma trampa de comillas de §6.
- Por qué logs y no un latido: cubre lo que pasó (bucle de reinicios) y un token que caduca con
  sv1 en marcha (ciclos fallidos), sin tocar sv1. No cubre un sv1 colgado que no escribe nada:
  eso pediría un latido en sv1 y una regla de ausencia (D6 b).
- Coste: reglas de consulta de 5 min, del orden de uno o dos euros al mes cada una (cifra
  orientativa, sin comprobar en la factura).

## 8. Conexiones (paso de operación; sin código)

- **Decidido por el humano el 2026-12-11:** el servidor se queda fijo en `Standard_B2s` y
  `max_connections` pasa de 50 a **350** (15 reservadas: 335 útiles, frente a las 35 de hoy; el
  pico diario normal era de 27–35 y hubo 43 el 2026-12-11). No es una decisión abierta.
- El cambio del parámetro lo lanza el líder con la orden del humano. Es estático: no entra en
  vigor hasta **reiniciar el servidor**, y el momento del reinicio lo decide el humano.
- Reinicio: corta unos minutos a todas las aplicaciones del servidor (albaranes, porcentajes,
  facturas, datamart, dedicación, postventa…). Hora de poco uso y fuera de la carga nocturna
  del datamart.
- Comprobación posterior (M5): el valor en vigor es 350 (`SHOW max_connections`) y las
  aplicaciones conectan (el portal de partes abre una obra y `pg_stat_activity` vuelve a tener
  sesiones de cada base).
- Vuelta atrás: `max_connections` a 50 y otro reinicio.
- Datos del servidor: `shared_buffers` 1 GB, `work_mem` 4 MB, memoria media del 50–56 % y picos
  del 80 %. 350 es un techo, no el uso esperado; cada conexión abierta gasta memoria propia, así
  que conviene mirar la memoria los días siguientes al reinicio.
- En código, nada, y no se limitan conexiones por este motivo: la pasada de sv3 mantiene una
  conexión propia para su candado mientras abre otras, y un pool corto podría bloquearla.
- **Aviso para el humano:** `azure-apps/datamart_seg_anual.md` («Dónde vive el dato») sigue
  diciendo que el `B2s` es temporal y que se volverá a `B1ms`. Contradice lo decidido; es de
  otro proyecto y F-092 no lo toca. Si alguien bajara a `B1ms`, 350 no vale para 2 GB.

## 9. Ficheros

**Crear:** `services/partes-persistencia/application/services/reparacion_pdf.py`,
`services/partes-persistencia/reparar_pdf_sharepoint.py`, `infra/lib_secretos_partes.ps1`,
`infra/alertas_partes.json`, `infra/add_alertas_partes.ps1`; tests:
`services/partes-persistencia/tests/test_f092_partida_tolerante.py`,
`…/tests/test_f092_archivo_foto.py`, `…/tests/test_f092_reparacion_pdf.py`,
`services/partes-api/tests/test_f092_mime_imagen.py`, `tests/test_f092_infra_secretos.py`,
`tests/test_f092_infra_alertas.py`, `tests/test_f092_documentacion.py`.

**Modificar:** `services/partes-persistencia/application/services/partida_conciliador.py` (§3),
`services/partes-persistencia/infrastructure/storage/sharepoint_parte_storage.py` (§4),
`services/partes-api/application/pipelines/extract_parte_pipeline.py` (§4),
`infra/add_secrets_partes.ps1` (§6), `infra/README_partes.md` y `docs/ARCHITECTURE.md` (R39).
Los `.ps1` de `infra/`, en CRLF y sin BOM.

**NO se tocan:** `services/partes-email/**`, `services/partes-front/**`,
`services/partes-transfer/**`, las cuatro copias de `obras_agrupadas.py`, `juntar_lineas.py`,
`persist_parte_pipeline.py` (el archivo sigue siendo «mejor esfuerzo»), los `token_provider.py`,
los `session_factory.py`, `orm_models.py`, `blob_lifecycle_partes.ps1`, `config/prompts.yaml`.

## 10. Verificaciones manuales y documentación

Comandos completos en `progress/spec_F-092.md`. Ninguna la lanza un agente sin permiso expreso.

- **M0** (líder, solo lectura, antes de desplegar): líneas `'sin'` con partida leída, por obra y
  código, para ver qué va a casar R1 y que no hay sorpresas en otros presupuestos.
- **M1** (humano, o líder con permiso; **antes del 2026-12-25**): reparación. Simulación (se
  esperan 13 reparables), `--ejecutar --esperados 13`, y otra simulación que dé 0.
- **M2** (humano, en el portal, después de M1): parte 9b19671c de la 0726 (fecha 2026-02-01):
  con el PDF ya visible, si es la hoja repetida se manda a la papelera; si no, se le corrige la
  fecha. Línea 26190 (0702, 2026-11-17, 8 h, registrada): quien la pidió repite el borrado por
  su flujo normal. Las 8 fotos de `q-extraccion-poison` **no se reencolan**: sus días ya entraron.
- **M3** (humano): `add_secrets_partes.ps1 -Solo GRAPH-KEY -SoloValidar`, con el JSON bueno
  (vale) y con el mismo texto sin comillas (se rechaza). No sube nada.
- **M4** (humano): la consulta de `partes-sv1-reinicios` sobre el 2026-12-11 tiene que dar
  tramos de 30 min con 3 o más arranques, y ninguno un día normal; después, `what-if` y `-Aplicar`.
- **M5** (humano decide cuándo): reinicio del servidor, valor en vigor 350, las aplicaciones
  conectan; vuelta atrás a 50 (§8).
- **M6** (humano, tras desplegar sv2 → sv3): una foto `.jpeg` de un parte de la obra de pruebas
  0404 entra, se ve en el portal y «Abrir en SharePoint» abre la imagen; a la papelera. Repetir
  M0: las filas «Cl.01.08» y «C1.01.08» de la 0726 desaparecen tras la siguiente ingesta.
- **Documentación**: `docs/ARCHITECTURE.md` («Herramientas de consola», «Infra y despliegue») e
  `infra/README_partes.md` (el script de secretos deja de usar `az keyvault secret set`).
  `azure-apps/partes.md` §3.2, §3.3, §5.1, §5.4, §5.5 y §7: `git pull --rebase` antes, solo ese
  documento, commit aparte, sin push; ante un conflicto, PARAR.

## 11. Riesgos y decisiones

- La tolerancia de partida casa líneas ya guardadas de cualquier obra en la primera ingesta
  tras desplegar: M0 las enseña antes. No crea casados donde ya había un candidato literal.
- La reparación escribe en producción: simulación por defecto, `--esperados`, sha256
  comprobado y UPDATE condicionado a que el parte siga sin PDF.
- Plazo: la purga de `input/` es a los 14 días. Si el 2026-12-21 M1 no se ha hecho, el humano
  amplía la purga a 30 días (`$DIAS` en su copia de `blob_lifecycle_partes.ps1`) y la devuelve.
- Las alertas se basan en textos de log: R38 los ata al código. Avisan a quien diga D7.
- Descartado: arreglar el MIME en sv1 (no arregla lo ya encolado ni otra vía de entrada); un
  reintento automático del archivo en sv3 (más código en el camino crítico de la ingesta, y si
  Graph está caído vuelve a fallar; la alerta `partes-sv3-sin-pdf` avisa a tiempo de lanzar la
  herramienta); aviso en el portal (sv1 no tiene base: haría falta un latido guardado y solo lo
  vería quien tenga el portal abierto); un log nuevo en los tres `token_provider.py`.
- Fuera: `.webp` en la vista previa del portal (sv4), adjuntos sin extensión, «0»/«O» y otras
  confusiones de lectura, una alerta de conexiones sobre el servidor compartido (es de su dueño).

## Decisiones

| Decisión | Opciones | Recomendado | Decidido |
|---|---|---|---|
| D1 Tolerancia de la partida leída | (a) `L` y `1` valen por `I` en los grupos con letras, solo si lo literal no da candidato y con resultado único; (b) solo el literal `CL`/`C1` → `CI` en el primer grupo | (a) | |
| D2 Dónde se corrige el MIME de las fotos | (a) sv2, que es quien llama al proveedor; (b) sv1, en el origen | (a) | |
| D3 Foto archivada en SharePoint | (a) sv3 conserva la extensión de imagen; (b) dejarlo: `foto.jpeg.pdf`, que SharePoint no abre | (a) | |
| D4 Partes sin PDF | (a) herramienta de consola reutilizable más la alerta `partes-sv3-sin-pdf`; (b) además, reintento automático en sv3 | (a) | |
| D5 Cómo sube el secreto el script | (a) API REST del Key Vault: ni disco ni línea de comandos; (b) fichero temporal sin BOM y `--file`, borrado siempre | (a) | |
| D6 Aviso de lector caído | (a) Azure Monitor sobre los logs que ya hay, sin tocar sv1; (b) lo mismo más un latido en sv1 y una regla de ausencia; (c) aviso en el portal | (a) | |
| D7 A quién avisa | Lo decide el humano: direcciones que recibe `add_alertas_partes.ps1` por `-Correos` o por su copia local; nunca en el repositorio | — | |
| D8 `max_connections` del servidor compartido | Ya decidida; no se pregunta | — | 350, con el servidor fijo en `Standard_B2s` (humano, 2026-12-11) |
| D9 Una feature o dos | (a) una, con los guiones urgentes primero (reparación, secretos, alertas) y después sv2 y sv3; (b) partirla: F-092 con lo urgente y otra con partida y fotos | (a) | |

<!-- specs/F-092-entrada-de-partes-robusta/design.md -->
# F-092 · Diseño técnico

**Rigor: `critico`.** Disparador 2 de «Niveles de rigor» (`CHECKPOINTS.md`): la herramienta de
reparación escribe en producción (`parte_documents` de la base `partes` y la biblioteca de
SharePoint). Disparador 3: `infra/add_secrets_partes.ps1` maneja los secretos del Key Vault.

**Enmienda del 2026-12-11.** El humano corrigió dos puntos: la partida se casa normalizando los
dos lados (§3; sustituye a la tolerancia `L`/`1` y a la D1 anterior) y las fotos `.jpeg` y `.png`
se leen como un PDF (R11 y prueba de la cadena, §4). D2, D3 y D8, decididas.

## 1. Servicios, límite y frontera

- **sv3** (`services/partes-persistencia`): el casado de partida leída (solo él casa por código
  en la ingesta), el nombre con que se archiva una foto y la herramienta de reparación (solo él
  archiva en SharePoint y ya tiene blob, Graph y base).
- **sv2** (`services/partes-api`): el MIME de la imagen que se manda al proveedor; por él pasa
  todo adjunto, venga de sv1 o de un mensaje ya encolado. **sv1 solo gana un test** (R11).
- **infra**: `add_secrets_partes.ps1` y las alertas. **sv4 y sv5 no se tocan.**
- Nada se copia entre servicios y la lista cerrada de duplicados no crece. `obras_agrupadas.py`
  no se toca (sus `normalizar`/`clave` son de postventa y VAR). El casador por código de sv4
  (solo al cambiar la obra de un parte) se queda: lo que deje en blanco lo casa sv3 (R10).
- **¿Cruza la frontera del proyecto?** **Sí.** (a) Recursos nuevos de Azure en `rg-partes-dev`:
  un grupo de acción y tres reglas de alerta sobre `log-partes-dev`. (b) Un paso de operación
  sobre el servidor COMPARTIDO `psql-albaranes-rs9k2` (`max_connections` a 350, §8), ya
  decidido. Ni endpoint, ni tabla, ni variable nuevos. Se actualiza `azure-apps/partes.md`
  (§10); los documentos del servidor y del datamart son de otros proyectos (aviso en §8).

## 2. Lo que ya existe y condiciona el diseño

- `_match_codigo_leido` (sv3): igualdad de `norm_cod` y, si no, prefijo único. `norm_cod` lo usa
  también `juntar_lineas.clave_partida` (F-080, F-089): no se cambia.
- `conciliar_todos` repasa en cada ingesta TODAS las líneas de partes activos salvo `manual` y
  entradas: `fetch_registros_para_partida` no filtra las congeladas ni trae su estado. Hoy una
  línea registrada cuyo código leído no casa vuelve a `'sin'` en cada pasada.
- Medido el 2026-12-11 (M0): desde la obra 0672 las hojas empiezan por `CI` (4.206), `CP`, `CD`,
  `CI0`, `C0` (`C04.01`), `CD1`, `CD2` o `CO`; ninguna por `CL`, `C1`, `CJ` ni `CT`, ni es
  `CI.<número>` a secas. De 43 correcciones a mano con letra, la regla acierta 35.
- sv2 `_build_attachment`: `mime_type or guessed_mime or "image/jpeg"`; con
  `application/octet-stream` gana el primero y el proveedor da 400. Un PDF con ese MIME y nombre
  `.pdf` ya va bien. sv1 admite `.pdf/.jpg/.jpeg/.png/.webp` o su MIME (`_is_eligible`), descarta
  las imágenes incrustadas y reenvía el tipo que declara Graph.
- sv3 `SharePointParteStorage` añade `.pdf` a todo y sube con `application/pdf`: una foto
  quedaría `foto.jpeg.pdf`, que SharePoint no abre. La vista previa del portal elige el tipo
  por `source_filename` (`.pdf`, `.png`, `.jpg`, `.jpeg`; no `.webp`).
- `_archive_to_sharepoint` (sv3) guarda sin URL si Graph falla y nadie reintenta. El parte guarda
  `raw_context_json` con `transport.document_id` (lo pone sv1; sv2 lo reenvía intacto) y
  `source_sha256` (el del fichero que está en `input/`).
- sv1 sin correo solo escribe a DEBUG; deja «Arranque email-partes-ingestor» al arrancar y «error
  en run_once, continuando...» en cada ciclo fallido (`ContainerAppConsoleLogs_CL`, `Log_s`).

## 3. Partida (sv3)

`application/services/partida_conciliador.py` (application):

- `forma_partida(cod) -> tuple[str, ...]`: la forma normalizada del glosario. En mayúsculas;
  `^C\|` → `CI`; grupos por `[^0-9A-Z]+`; si el primero cumple `^C[IL1JT](\d.*)?$`, pasa a `CI`
  más lo capturado como grupo; cada grupo, `re.sub(r"^0+(?=.)", "", g)`. Vale para lo leído y
  para `h.cod`.
- `_buscar(objetivo, hojas, clave) -> tuple[PartidaNodo | None, int]`: la búsqueda de hoy con
  `clave(h.cod)`; devuelve además cuántos candidatos vio.
- `_capitulo_uno(leida) -> tuple[str, ...] | None`: `('CI', '1', n)` solo si `norm_cod(leida)`
  es `('C1', n)` con `n` numérico (R5, R6); mira lo leído, no su forma: «CI.8» no entra.
- `_match_codigo_leido(leida, hojas, *, congelada=False, partida_actual=None) ->
  tuple[PartidaNodo | None, str | None]` (nadie más la llama). Pasos, cada uno solo si el
  anterior no vio NINGÚN candidato: (1) `_buscar` con `norm_cod`, regla `'literal'` (R1); (2)
  con `forma_partida`, `'forma'` (R2–R4); (3) `_capitulo_uno` contra la forma de las hojas,
  `'capitulo'` (R5, D1). Con regla 2 o 3 y la línea congelada, el nodo solo vale si
  `nodo.ide == partida_actual`; si no, `(None, None)` (R9).
- `casar` pasa `congelada=r.get("congelada")` y `partida_actual=r.get("partida_ide")` (sin esas
  claves, como en la ingesta de F-080, no está congelada) y, si la regla no es `'literal'`, deja
  el log INFO `[partida-concil] registro=%s obra=%s: partida leida %r casada por %s con %s`
  (R3). El update no cambia de forma y el método sigue siendo `'parte'`.

`infrastructure/database/sqlalchemy_parte_repository.py` (infrastructure):
`fetch_registros_para_partida` añade al SELECT `sigrid_estado`, `partida_ide` y el `approved` del
parte, y devuelve `"congelada": esta_congelado(...)` (ya la importa) y `"partida_ide"`.
`apply_partida_matches` no cambia. Sin columnas nuevas.

Por qué R9 «conserva»: la pasada recalcula todo cada vez; con solo lo literal, una línea casada
por la regla nueva y registrada después volvería a `'sin'`. Y una registrada y `'sin'` (las «CT.
1. 8» de la 0720) no gana una partida que Sigrid no tiene. La pareja de F-037 no se mira.

## 4. Fotos (sv1 prueba; sv2 y sv3 cambian)

- sv2, `application/pipelines/extract_parte_pipeline.py`: constantes `_MIME_POR_EXTENSION`
  (`.jpg` y `.jpeg` → `image/jpeg`, `.png` → `image/png`, `.webp` → `image/webp`) e
  `_IMAGENES_ADMITIDAS`; `mime_de_imagen(declarado: str, filename: str) -> str`: el declarado
  (en minúsculas) si es admitido; si no, la tabla con `Path(filename).suffix.lower()`; si no,
  `image/jpeg` (R12–R15). `_build_attachment` la usa en la rama de imagen; la de PDF no cambia
  (R16). Se quita `mimetypes` (su tabla depende del sistema). El worker no cambia (R17).
- sv3, `infrastructure/storage/sharepoint_parte_storage.py` (infrastructure): `_safe_filename`
  conserva el nombre si acaba en una de esas extensiones (cuatro literales propios, no lógica
  compartida) y `_content_type(nombre) -> str` da el de la imagen o `application/pdf`, que
  `upload_parte_pdf` pasa a `_upload_by_parent` (R18, R19).
- Cadena (R11): fixture raíz `tests/fixtures/f092_fotos.json`, una fila por caso (`.jpeg`, `.jpg`
  y `.png`, cada una con su tipo bueno y con `application/octet-stream`): adjunto de Graph,
  mensaje de `q-extraccion` esperado, adjunto que recibe el proveedor y nombre y Content-Type
  del archivo. La leen tres tests, uno por servicio: sv1 (`_is_eligible`, troceador y sumidero
  doblado), sv2 (pipeline con proveedor doblado) y sv3 (almacén con HTTP doblado). Los servicios
  no se importan en un mismo proceso (mismos nombres de paquete): por eso no es un único test.
- PNG: lo soportan todas las piezas (sv1; los tres adaptadores de proveedor de sv2; sv3 tras
  R18; la vista previa del portal). Límites que siguen: una foto no pasa por la conversión y el
  giro del PDF; una imagen incrustada en el cuerpo se descarta; `.heic` no se admite.

## 5. Reparación (herramienta de consola de sv3)

- `application/services/reparacion_pdf.py` (application, puro, sin red ni base):
  `Candidato` (dataclass: `document_id`, `obra_codigo`, `fecha`, `estado`, `source_filename`,
  `source_sha256`, `transporte`), `transporte_de(raw_context_json) -> str | None` (R21),
  `clasificar(c, leer_blob) -> tuple[str, bytes | None]` (R22; `leer_blob` da `None` si el blob
  no existe) y `reparar(candidatos, *, leer_blob, subir, guardar, esperados) -> Resultado`
  (R25–R28; `subir` y `guardar` inyectados; `guardar` devuelve si escribió la fila).
- `reparar_pdf_sharepoint.py` (raíz de sv3, como `medir_casado_recursos.py`): `--desde`,
  `--ejecutar`, `--esperados`; motor propio con `settings.database_url` (R29);
  `construir_blob_cliente` y `SharePointParteStorage` con los ajustes de `build_app`; informe en
  `logs/reparacion_pdf_<AAAAMMDD-HHMM>.md` y `.csv` (R23, R24). Sin SharePoint configurado
  (`settings.sharepoint_enabled` falso), `--ejecutar` termina con error sin tocar nada.
- **SQL** (solo el de la herramienta, base `partes`, tabla `parte_documents`; sin esquema nuevo
  ni fichero `NN_*.sql`). Lectura, en transacción `READ ONLY`: `id, obra_codigo, fecha,
  is_active, sustituido_por_id, source_filename, source_sha256, raw_context_json` donde
  `COALESCE(sharepoint_item_id,'') = ''`, `(is_active OR sustituido_por_id IS NOT NULL)` y
  `created_at_utc >= :desde`. Escritura, una transacción por parte: `UPDATE parte_documents SET
  sharepoint_url, sharepoint_item_id, sharepoint_drive_id WHERE id = :id AND
  COALESCE(sharepoint_item_id,'') = ''`.
- Se sube a la carpeta del mes en que se repara; si se corta entre la subida y el UPDATE,
  repetir sube el mismo nombre encima. Hace falta el `.env` de sv3 y `az login` con lectura de blobs.

## 6. Secretos (`infra/`)

- `infra/lib_secretos_partes.ps1` (nuevo): `Test-FormaSecreto -Nombre -Valor` devuelve `$null`
  si vale o el texto de la regla incumplida (R31), sin el valor. Sin efectos: lo cargan el script
  y los tests (con `powershell -NoProfile`, si está en el PATH; si no, se saltan).
- `infra/add_secrets_partes.ps1`: `param([string[]]$Solo, [switch]$SoloValidar)`; conserva la
  tabla de los seis nombres. Por secreto: `Read-Host -AsSecureString` → `Test-FormaSecreto` →
  (si no es `-SoloValidar`) API REST del Key Vault con el token de `az account get-access-token
  --resource https://vault.azure.net`: `GET` del valor anterior (404 = no había), `PUT` con el
  cuerpo `{"value": …}` de `ConvertTo-Json` enviado como bytes UTF-8, `GET` y comparación con
  `-ceq`; si difiere, `PUT` del anterior y `throw` (R32, R33). TLS 1.2 forzado.
- Trampas de PowerShell 5.1 que el reviewer mira: `${nombre}?api-version=…` (el `?` forma parte
  del nombre de variable), `Invoke-RestMethod` manda las cadenas en ISO-8859-1 (por eso bytes) y
  ni el valor ni el token aparecen en `Write-Host`, `throw` ni en argumentos de `az`.
- Que 5.1 quite las comillas de un argumento de `az.cmd` es una hipótesis sin reproducir; el
  diseño no depende de ella: el valor no pasa por la línea de comandos y se compara al releerlo.

## 7. Aviso (`infra/`, Azure Monitor)

- `infra/alertas_partes.json` (nuevo, plantilla ARM en JSON, sin Bicep): parámetros `correos`
  (cadena separada por comas), `workspaceId`, `tags` y los umbrales; recursos: grupo de acción
  `ag-partes-avisos` con un receptor de correo por dirección y tres
  `Microsoft.Insights/scheduledQueryRules` (R38), frecuencia 5 min, que se resuelven solas.
  Consultas con comillas simples, p. ej. `ContainerAppConsoleLogs_CL | where ContainerAppName_s
  == 'ca-sv1-poller' and Log_s has 'Arranque email-partes-ingestor'`, medidas por recuento.
- `infra/add_alertas_partes.ps1` (nuevo): `param([string]$Correos, [switch]$Aplicar,
  [switch]$Quitar)`. Escribe los parámetros en un fichero temporal sin BOM (sin secretos; se
  borra en `finally`) y llama a `az deployment group what-if` o `create`; `-Quitar` usa `az
  resource delete` (R39, R40). La consulta va en un fichero, no en un argumento (§6).
- Logs y no latido: cubre el bucle de reinicios y un token que caduca con sv1 en marcha, sin
  tocar sv1; no cubre un sv1 colgado en silencio (D6 b). Coste sin comprobar: 1–2 €/mes por regla.

## 8. Conexiones (paso de operación; sin código)

- **Decidido por el humano el 2026-12-11:** servidor fijo en `Standard_B2s` y `max_connections`
  de 50 a **350** (335 útiles frente a 35; pico normal de 27–35 y 43 el 2026-12-11).
- El parámetro lo lanza el líder con la orden del humano. Es estático: no entra en vigor hasta
  **reiniciar el servidor**, y el momento lo decide el humano. El reinicio corta unos minutos a
  todas las aplicaciones del servidor (albaranes, porcentajes, facturas, datamart, dedicación,
  postventa…): hora de poco uso y fuera de la carga nocturna del datamart.
- Comprobación posterior (M5): `SHOW max_connections` da 350 y las aplicaciones conectan (el
  portal abre una obra; `pg_stat_activity` vuelve a tener sesiones de cada base). Vuelta atrás:
  `max_connections` a 50 y otro reinicio.
- Datos del servidor: `shared_buffers` 1 GB, `work_mem` 4 MB, memoria media del 50–56 % y picos
  del 80 %. 350 es un techo, no el uso esperado: conviene mirar la memoria los días siguientes.
- En código, nada, y no se limitan conexiones por este motivo: la pasada de sv3 mantiene una
  conexión propia para su candado mientras abre otras, y un pool corto podría bloquearla.
- **Aviso para el humano:** `azure-apps/datamart_seg_anual.md` («Dónde vive el dato») sigue
  diciendo que el `B2s` es temporal; es de otro proyecto y F-092 no lo toca.

## 9. Ficheros

**Crear:** en sv3 `application/services/reparacion_pdf.py` y `reparar_pdf_sharepoint.py`; en
`infra/` `lib_secretos_partes.ps1`, `alertas_partes.json` y `add_alertas_partes.ps1`;
`tests/fixtures/f092_fotos.json`. Tests `test_f092_<x>.py`: en sv3 `partida_normalizada`,
`archivo_foto`, `reparacion_pdf` y `fotos_cadena`; en sv2 `mime_imagen` y `fotos_cadena`; en sv1
`fotos_cadena`; en la raíz `infra_secretos`, `infra_alertas` y `documentacion`.

**Modificar:** en sv3 `application/services/partida_conciliador.py`,
`infrastructure/database/sqlalchemy_parte_repository.py` (§3) e
`infrastructure/storage/sharepoint_parte_storage.py` (§4); en sv2
`application/pipelines/extract_parte_pipeline.py` (§4); `infra/add_secrets_partes.ps1` (§6),
`infra/README_partes.md` y `docs/ARCHITECTURE.md` (R43). Los `.ps1`, en CRLF y sin BOM.

**NO se tocan:** el código de sv1, sv4 y sv5, las cuatro copias de `obras_agrupadas.py`,
`juntar_lineas.py`, `recurso_conciliador.py`, `persist_parte_pipeline.py` (el archivo sigue
siendo «mejor esfuerzo»), los `token_provider.py`, los `session_factory.py`, `orm_models.py`,
`blob_lifecycle_partes.ps1`, `config/prompts.yaml`.

## 10. Verificaciones manuales y documentación

Pasos, comandos y resultado esperado en `progress/spec_F-092.md`. Ninguna la lanza un agente
sin permiso expreso.

- **M0** (líder, solo lectura): **hecha el 2026-12-11** (datos en §2 y R3–R7). Se repite tras
  desplegar sv3 y la siguiente ingesta: las no congeladas de R3 dejan de salir.
- **M1** (humano, o líder con permiso; **antes del 2026-12-25**): reparación; 13 blobs y 13
  reparables comprobados el 2026-12-11. Simulación, `--ejecutar --esperados 13` y simulación a 0.
- **M2** (humano, portal, tras M1): parte 9b19671c de la 0726 (papelera si es la hoja repetida;
  si no, corregir la fecha) y línea 26190 de la 0702 (repetir el borrado por su flujo normal).
  Las 8 fotos de `q-extraccion-poison` **no se reencolan**: sus días ya entraron.
- **M3** (humano): `add_secrets_partes.ps1 -Solo GRAPH-KEY -SoloValidar` con el JSON bueno
  (vale) y con el mismo texto sin comillas (se rechaza). No sube nada.
- **M4** (humano): primera parte **hecha el 2026-12-11** (tramos de 30 min con 10, 6, 6, 6 y 4
  arranques; un día normal, 0 o 1: la regla habría saltado). Falta `what-if` y `-Aplicar`.
- **M5** (humano decide cuándo): reinicio, valor en vigor 350, las aplicaciones conectan (§8).
- **M6** (humano, tras desplegar sv2 → sv3): una foto `.jpeg` y otra `.png` de un parte de la
  obra 0404 entran, se ven en el portal y «Abrir en SharePoint» las abre. Y se repite M0.
- **Documentación**: `docs/ARCHITECTURE.md` e `infra/README_partes.md`. `azure-apps/partes.md`
  §3.2, §3.3, §5.1, §5.4, §5.5 y §7: `git pull --rebase` antes, commit aparte, sin push.

## 11. Riesgos y decisiones

- La normalización casa líneas ya guardadas y no congeladas de cualquier obra en la primera
  ingesta tras desplegar. No toca donde había un candidato literal ni las congeladas (R9). Con
  capítulos reales `CT`, `CJ`, `CL` o `C1` junto a `CI`, lo literal gana y, sin literal, dos
  hojas con la misma forma dejan la línea en blanco.
- No se arregla: «CJ28», «C.1.2.8», «CT 0 10», un número mal leído (1.13 por 1.10) ni elegir la
  hoja más específica cuando lo leído es prefijo de varias.
- La reparación escribe en producción: simulación por defecto, `--esperados`, sha256
  comprobado y UPDATE condicionado. Plazo: si el 2026-12-21 M1 no se ha hecho, el humano amplía
  la purga a 30 días (`$DIAS` en su copia de `blob_lifecycle_partes.ps1`) y la devuelve.
- Las alertas se basan en textos de log: R42 los ata al código. Avisan a quien diga D7.
- Descartado: el MIME en sv1 (no arregla lo ya encolado); un reintento automático del archivo
  en sv3 (más código en el camino crítico, y con Graph caído vuelve a fallar); aviso en el
  portal (solo lo ve quien lo tenga abierto); un log nuevo en los tres `token_provider.py`.
- Fuera: `.webp` en la vista previa del portal, adjuntos sin extensión, una alerta de
  conexiones sobre el servidor compartido (es de su dueño).

## Decisiones

| Decisión | Opciones | Recomendado | Decidido |
|---|---|---|---|
| D1 «C1.8» se lee como `CI.1.8` (el 1 pegado a la C hace de capítulo), solo si nada más casa y sale una única hoja | (a) sí: ninguna obra tiene `CI.<número>` a secas; (b) no: queda en blanco | (a) | |
| D2 Dónde se corrige el MIME de las fotos | Ya decidida | — | sv2, y `.jpeg`, `.jpg` y `.png` se leen como un PDF (humano, 2026-12-11) |
| D3 Foto archivada en SharePoint | Ya decidida | — | sv3 conserva la extensión de imagen (humano, 2026-12-11) |
| D4 Partes sin PDF | (a) herramienta de consola reutilizable más la alerta `partes-sv3-sin-pdf`; (b) además, reintento automático en sv3 | (a) | |
| D5 Cómo sube el secreto el script | (a) API REST del Key Vault: ni disco ni línea de comandos; (b) fichero temporal sin BOM y `--file`, borrado siempre | (a) | |
| D6 Aviso de lector caído | (a) Azure Monitor sobre los logs que ya hay, sin tocar sv1; (b) lo mismo más un latido en sv1 y una regla de ausencia; (c) aviso en el portal | (a) | |
| D7 A quién avisa | Lo decide el humano: direcciones que recibe `add_alertas_partes.ps1` por `-Correos` o por su copia local; nunca en el repositorio | — | |
| D8 `max_connections` del servidor compartido | Ya decidida | — | 350, con el servidor fijo en `Standard_B2s` (humano, 2026-12-11) |
| D9 Una feature o dos | (a) una, con los guiones urgentes primero (reparación, secretos, alertas) y después sv2 y sv3; (b) partirla: F-092 con lo urgente y otra con partida y fotos | (a) | |

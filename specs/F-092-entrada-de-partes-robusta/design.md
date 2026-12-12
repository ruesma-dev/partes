<!-- specs/F-092-entrada-de-partes-robusta/design.md -->
# F-092 · Diseño técnico

**Rigor: `critico`.** Disparador 3 de «Niveles de rigor» (`CHECKPOINTS.md`), seguridad:
`infra/add_secrets_partes.ps1` maneja los secretos del Key Vault `kv-partes-pt7m3`. El
disparador 2 ya no se cita por la reparación (retirada): de él solo queda el paso de operación
de §8 sobre el servidor compartido `psql-albaranes-rs9k2`, que no lleva código.

**Enmienda del 2026-12-11.** El humano corrigió dos puntos: la partida se casa normalizando los
dos lados (§3; sustituye a la tolerancia `L`/`1` y a la D1 anterior) y las fotos `.jpeg` y `.png`
se leen como un PDF (R11 y prueba de la cadena, §4). D2, D3 y D8, decididas.

**Aprobada el 2026-12-11 con una restricción** (el humano: «ok a todo, pero no recuperes lo que
no se ha procesado, ya lo han hecho a mano»): no se recupera ni reprocesa nada de lo que falló.
Salen §5, M1 y M2; se quedan la alerta `partes-sv3-sin-pdf` (avisa, no recupera) y R10.

**Enmienda del 2026-12-12 (PARADA 2).** OK del humano a todo salvo la D1: «1.8 debería casar con CI.8 o CI.08. CI es un capítulo esperado, no existe C nunca».
Se retira el paso 3 (`_capitulo_uno`, regla `'capitulo'`); quedan literal → forma (§2, §3, §11).

## 1. Servicios, límite y frontera

- **sv3** (`services/partes-persistencia`): el casado de partida leída (solo él casa por código
  en la ingesta) y el nombre con que se archiva una foto (solo él archiva en SharePoint).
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
  `CI.<número>` a secas (como capítulo, `CI.8` solo está en la 0674 y la 0691). De 43 correcciones a mano con letra, la regla acierta 35 (medido
  antes de la enmienda del 2026-12-12, sin repetir).
- sv2 `_build_attachment`: `mime_type or guessed_mime or "image/jpeg"`; con
  `application/octet-stream` gana el primero y el proveedor da 400. Un PDF con ese MIME y nombre
  `.pdf` ya va bien. sv1 admite `.pdf/.jpg/.jpeg/.png/.webp` o su MIME (`_is_eligible`), descarta
  las imágenes incrustadas y reenvía el tipo que declara Graph.
- sv3 `SharePointParteStorage` añade `.pdf` a todo y sube con `application/pdf`: una foto
  quedaría `foto.jpeg.pdf`, que SharePoint no abre. La vista previa del portal elige el tipo
  por `source_filename` (`.pdf`, `.png`, `.jpg`, `.jpeg`; no `.webp`).
- `_archive_to_sharepoint` (sv3) guarda sin URL si Graph falla, deja el log «SharePoint fallo (se
  guarda sin URL)» y nadie reintenta ni avisa.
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
- `_capitulo_uno`: retirada el 2026-12-12. `forma_partida` ya iguala «C1.8», `CI.8` y `CI.08`, y
  `2A` con `02A`, al quitar los ceros de la izquierda en los dos lados: no cambia (R5, R6).
- `_match_codigo_leido(leida, hojas, *, congelada=False, partida_actual=None) ->
  tuple[PartidaNodo | None, str | None]` (nadie más la llama). Dos pasos: (1)
  `_buscar` con `norm_cod`, regla `'literal'` (R1); (2) solo si (1) no vio NINGÚN candidato, con
  `forma_partida`, `'forma'` (R2–R6, D1). Con la regla 2 y la línea congelada, el nodo solo vale si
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

## 5. Reparación (retirada)

Retirada el 2026-12-11 (el humano: ya lo han hecho a mano). No hay herramienta de consola, ni
módulo `reparacion_pdf.py`, ni SQL propio: F-092 no escribe en `parte_documents` ni en
SharePoint fuera de la ingesta de siempre.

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
- `partes-sv3-sin-pdf` avisa de que un parte se ha guardado sin su PDF y nada más: ni lo
  recupera ni lo reintenta nadie (D4); qué hacer con ese parte lo decide el humano.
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

**Crear:** en `infra/` `lib_secretos_partes.ps1`, `alertas_partes.json` y
`add_alertas_partes.ps1`; `tests/fixtures/f092_fotos.json`. Tests `test_f092_<x>.py`: en sv3
`partida_normalizada`, `archivo_foto` y `fotos_cadena`; en sv2 `mime_imagen` y `fotos_cadena`;
en sv1 `fotos_cadena`; en la raíz `infra_secretos`, `infra_alertas` y `documentacion`. Ningún
fichero de producción nuevo en los servicios.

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
- **M1**: retirada el 2026-12-11 (el humano: ya lo han hecho a mano).
- **M2**: retirada como tarea el 2026-12-11. El parte 9b19671c (0726) y la línea 26190 (0702)
  quedan a criterio del humano en el portal; las 8 fotos de `q-extraccion-poison` **no se
  reencolan**: sus días ya entraron.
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
- «C1.8» sin hoja `CI.8` ni `CI.08` queda en blanco, como «CI.8»: la de la 0721 sigue así (D1).
- No se arregla: «CJ28», «C.1.2.8», «CT 0 10», un número mal leído (1.13 por 1.10) ni elegir la
  hoja más específica cuando lo leído es prefijo de varias.
- Un parte que se guarde sin PDF se queda sin él: F-092 solo avisa (`partes-sv3-sin-pdf`). Lo
  que falló el 2026-12-11 no se recupera ni se reprocesa (D4); la purga de blobs no se toca.
- Las alertas se basan en textos de log: R42 los ata al código. Avisan solo al humano (D7).
- Descartado: el MIME en sv1 (no arregla lo ya encolado); un reintento automático del archivo
  en sv3 (más código en el camino crítico, y con Graph caído vuelve a fallar) y una herramienta
  que lo recupere (D4, el humano); aviso en el portal (solo lo ve quien lo tenga abierto); un
  log nuevo en los tres `token_provider.py`.
- Fuera: `.webp` en la vista previa del portal, adjuntos sin extensión, una alerta de
  conexiones sobre el servidor compartido (es de su dueño).

## Decisiones

| Decisión | Opciones | Recomendado | Decidido |
|---|---|---|---|
| D1 Cómo se lee «C1.8» | (a) como `CI.1.8` (el 1 hace de capítulo); (b) queda en blanco; (c) como `CI.08`: `C1` es `CI` mal leído | (a) | (c) (humano, 2026-12-12, PARADA 2; corrige la (a) del 2026-12-11) |
| D2 Dónde se corrige el MIME de las fotos | Ya decidida | — | sv2, y `.jpeg`, `.jpg` y `.png` se leen como un PDF (humano, 2026-12-11) |
| D3 Foto archivada en SharePoint | Ya decidida | — | sv3 conserva la extensión de imagen (humano, 2026-12-11) |
| D4 Partes sin PDF | (a) herramienta de consola reutilizable más la alerta `partes-sv3-sin-pdf`; (b) además, reintento automático en sv3 | (a) | Ninguna de las dos: no se recupera nada, ni herramienta ni reintento; solo la alerta `partes-sv3-sin-pdf` (humano, 2026-12-11: «ya lo han hecho a mano») |
| D5 Cómo sube el secreto el script | (a) API REST del Key Vault: ni disco ni línea de comandos; (b) fichero temporal sin BOM y `--file`, borrado siempre | (a) | (a) (humano, 2026-12-11) |
| D6 Aviso de lector caído | (a) Azure Monitor sobre los logs que ya hay, sin tocar sv1; (b) lo mismo más un latido en sv1 y una regla de ausencia; (c) aviso en el portal | (a) | (a) (humano, 2026-12-11) |
| D7 A quién avisa | Lo decide el humano: direcciones que recibe `add_alertas_partes.ps1` por `-Correos` o por su copia local; nunca en el repositorio | — | Solo al correo del humano, pasado por `-Correos` o por la copia local; nunca escrito en el repositorio (humano, 2026-12-11) |
| D8 `max_connections` del servidor compartido | Ya decidida | — | 350, con el servidor fijo en `Standard_B2s` (humano, 2026-12-11) |
| D9 Una feature o dos | (a) una, con los guiones urgentes primero (reparación, secretos, alertas) y después sv2 y sv3; (b) partirla: F-092 con lo urgente y otra con partida y fotos | (a) | (a) una feature (humano, 2026-12-11); sin la reparación, el orden es secretos, alertas, partida, fotos y documentación |

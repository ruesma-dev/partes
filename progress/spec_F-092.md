<!-- progress/spec_F-092.md -->
# Resumen de la spec · F-092 Entrada de partes robusta y reparación de lo roto el 2026-12-11

Spec: `specs/F-092-entrada-de-partes-robusta/` (requirements 141 líneas, 39 requisitos; design
236; tasks 25 tareas). Escrita por el spec-author el 2026-12-11, sin aprobar.

**Qué se hace:** cinco arreglos pequeños y una reparación. sv3 casa «Cl.01.08» y «C1.01.08» con
`CI.01.08` y archiva las fotos con su extensión; sv2 manda las fotos al proveedor con su tipo
real aunque Graph diga `application/octet-stream`; una herramienta de consola devuelve el PDF a
los 13 partes que se guardaron sin él; `add_secrets_partes.ps1` deja de estropear el JSON, lo
valida y admite cargar un solo secreto; y tres alertas de Azure Monitor avisan por correo si el
lector se cae. Las conexiones no llevan código: el humano ya decidió subir `max_connections` a
350 y queda como paso de operación (reinicio, comprobación y vuelta atrás).

## Por punto

1. **Partida** (sv3, `partida_conciliador.py`). Si el código leído no tiene ningún candidato
   literal en el presupuesto, se busca otra vez tratando `L` y `1` como `I`, solo en los grupos
   que llevan letras y solo si sale una única hoja. `CD`, `CP` y los capítulos numéricos no se
   tocan. Las líneas ya guardadas se arreglan solas en la primera ingesta tras desplegar (la
   pasada de partidas repasa todos los partes activos). `norm_cod` no cambia (F-080, F-089).
   `obras_agrupadas.py` no se toca. El casador por código de sv4 (solo al cambiar la obra de un
   parte) tampoco: lo que deje en blanco lo casa sv3 en la siguiente ingesta.
2. **Fotos** (sv2, `extract_parte_pipeline.py`). El tipo se decide así: el declarado si es
   `image/jpeg|png|webp`; si no, la extensión (sin distinguir mayúsculas); si no, `image/jpeg`.
   Comprobado leyendo el código: un PDF como `octet-stream` con nombre `.pdf` o `.PDF` ya
   funciona hoy (sv1 y sv2 miran el nombre); un adjunto sin extensión y con `octet-stream` lo
   descarta sv1 (sigue igual). Y un defecto que nadie había visto porque ninguna foto llegó
   nunca a sv3: **sv3 archiva todo como `.pdf`** (`foto.jpeg.pdf`, que SharePoint no abre). Se
   corrige en sv3 (unas pocas líneas). La vista previa del portal ya pinta `.jpg`, `.jpeg` y `.png`.
3. **Reparación** (sv3, `reparar_pdf_sharepoint.py`). El emparejamiento sale del código: el
   parte guarda `raw_context_json` con `transport.document_id`, que es el nombre del blob
   `input/<id>.pdf`; se comprueba además que el sha256 del blob es el `source_sha256` del parte.
   Sin argumentos solo lee y deja un informe; con `--ejecutar --esperados 13` sube cada PDF con
   el mismo adaptador de la ingesta y escribe las tres columnas `sharepoint_*` de ese parte, y
   nada más. Idempotente. Recomiendo herramienta reutilizable y no reintento automático: el
   reintento mete código en el camino crítico de la ingesta y, con Graph caído, vuelve a fallar;
   la alerta `partes-sv3-sin-pdf` avisa a tiempo de lanzarla dentro de los 14 días.
4. **Secretos** (`infra/add_secrets_partes.ps1` y `lib_secretos_partes.ps1`). `-Solo GRAPH-KEY`
   carga uno; valida la forma antes de subir (JSON con sus tres claves); sube por la API REST
   del Key Vault, sin `--value` ni fichero; relee y compara, y si no coincide restaura el valor
   anterior. `-SoloValidar` prueba sin subir. Nunca imprime valores.
5. **Aviso** (`infra/alertas_partes.json` y `add_alertas_partes.ps1`). Tres reglas sobre los
   logs que ya existen: 3 o más arranques de sv1 en 30 min, 5 o más ciclos fallidos de sv1 en
   15 min, y un «SharePoint fallo (se guarda sin URL)» de sv3. Simula por defecto; `-Aplicar` las
   crea. Hoy no existe ningún aviso de esto: la campana del portal cuenta partes con problemas y
   `/api/admin/poison` solo mira las colas de sv5.
6. **Conexiones**. Decidido por el humano el 2026-12-11: servidor fijo en `Standard_B2s` y
   `max_connections` a 350. El parámetro lo lanza el líder con su orden; solo entra en vigor al
   reiniciar, y el reinicio lo decide el humano (M5). En código, nada: limitar los pools es lo
   contrario de lo pedido y la pasada de sv3 necesita varias conexiones a la vez.

## Decisiones para el humano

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

Notas a las decisiones:
- D5: el README de `infra/` promete que los secretos no se escriben en disco; (a) lo mantiene.
- D6: (a) cubre el bucle de reinicios del 2026-12-11 y un token que caduca con sv1 en marcha.
  No cubre un sv1 colgado que no escribe nada; eso es (b), que añade sv1 a la feature y al
  despliegue.
- D8: no es una decisión abierta. Con 350 quedan 335 conexiones útiles (hoy 35). Datos del
  servidor: `shared_buffers` 1 GB, `work_mem` 4 MB, memoria media del 50–56 % y picos del 80 %.
- D9: con (a) la reparación se lanza cuando la feature entera esté aprobada. Si el 2026-12-21
  no se ha lanzado, hay una salida sin código: ampliar la purga a 30 días (abajo, «Riesgos»).

**¿Cruza la frontera del proyecto?** Sí. Recursos nuevos de Azure en `rg-partes-dev` (un grupo
de acción y tres reglas de alerta) y un paso de operación sobre el servidor compartido
`psql-albaranes-rs9k2`. Se actualiza `azure-apps/partes.md` (T16, commit aparte, sin push).

**Aviso para el humano:** `azure-apps/datamart_seg_anual.md` («Dónde vive el dato») sigue
diciendo que el `B2s` es temporal y que se volverá a `B1ms`. Contradice lo decidido hoy; es de
otro proyecto y F-092 no lo toca: lo tiene que corregir su dueño.

**Ficheros.** Crear: `services/partes-persistencia/application/services/reparacion_pdf.py`,
`services/partes-persistencia/reparar_pdf_sharepoint.py`, `infra/lib_secretos_partes.ps1`,
`infra/alertas_partes.json`, `infra/add_alertas_partes.ps1` y siete ficheros de test. Modificar:
`partida_conciliador.py` y `sharepoint_parte_storage.py` (sv3), `extract_parte_pipeline.py`
(sv2), `infra/add_secrets_partes.ps1`, `infra/README_partes.md`, `docs/ARCHITECTURE.md`. No se
tocan sv1, sv4, sv5, `obras_agrupadas.py`, el esquema ni los pools.

**Orden.** T1–T4 reparación; T5–T6 secretos; T7–T8 alertas; T9–T10 partida; T11–T12 MIME en
sv2; T13–T14 archivo de fotos en sv3; T15–T16 documentación; T17 mutación; T18–T24 manuales;
T25 `init.sh`. Despliegue, cuando lo pida el humano: `redeploy_partes.ps1 -Solo sv2` y después
`-Solo sv3`. La herramienta y los guiones de `infra/` no necesitan desplegar.

**Riesgos:**
- La tolerancia de partida casa líneas ya guardadas de cualquier obra. M0 las enseña antes.
- La reparación escribe en producción (13 filas y 13 ficheros): simulación por defecto,
  `--esperados`, sha256 comprobado y UPDATE condicionado a que el parte siga sin PDF.
- Plazo del 2026-12-25. Salida si se acerca: en `infra/blob_lifecycle_partes.ps1` cambiar en
  local `$DIAS = 14` por `30`, lanzarlo, deshacer el cambio del fichero y, tras reparar,
  lanzarlo otra vez con 14. Es un cambio en producción que hace el humano.
- `max_connections` no entra en vigor hasta reiniciar el servidor compartido, y el reinicio
  corta unos minutos a albaranes, porcentajes, facturas, datamart, dedicación y postventa.
  Con picos de memoria del 80 %, conviene mirar la memoria los días siguientes: 350 es un
  techo, no el uso esperado.
- Sin comprobar, porque no se ha tocado Azure ni producción: que PowerShell 5.1 quite las
  comillas es una hipótesis (el arreglo no depende de ella: el valor ya no pasa por la línea
  de comandos y se compara al releerlo); las versiones de API de la plantilla y que la regla
  habría saltado el 2026-12-11 (M4 lo prueba con los logs de ese día); el coste de las alertas
  (orientativo: uno o dos euros al mes por regla); y que la cuenta del humano pueda leer blobs
  de `stpartespt7m3` (si no, la simulación de M1 falla sin escribir).

## Verificaciones manuales

- **M0 · líder, solo lectura, antes de desplegar.** Qué va a casar la tolerancia:
  ```sql
  SELECT r.obra_codigo, r.partida, count(*) AS lineas
  FROM parte_registros r JOIN parte_documents d ON d.id = r.document_id
  WHERE d.is_active AND r.partida_match_method = 'sin' AND COALESCE(r.partida, '') <> ''
  GROUP BY 1, 2 ORDER BY 1, 2;
  ```
- **M1 · humano, o líder con permiso expreso; antes del 2026-12-25.** Desde
  `services/partes-persistencia`, con el `.env` de sv3 y `az login`:
  ```
  ../../.venv/Scripts/python.exe reparar_pdf_sharepoint.py
  ../../.venv/Scripts/python.exe reparar_pdf_sharepoint.py --ejecutar --esperados 13
  ../../.venv/Scripts/python.exe reparar_pdf_sharepoint.py
  ```
  La primera tiene que dar 13 reparables (6 de la 0726, 6 de la 0728 y uno de la 0730); la
  tercera, 0. Si la primera no da 13, no se ejecuta y se mira el informe de `logs/`.
- **M2 · humano, en el portal, después de M1.** Parte 9b19671c (0726, fecha 2026-02-01, líneas
  sin registrar): abrir su PDF; si es la hoja repetida, a la papelera; si no, corregirle la
  fecha. Línea 26190 (0702, 2026-11-17, 8 h, registrada): el usuario que pidió borrarla repite
  el borrado por el flujo normal del portal. Las 8 fotos de `q-extraccion-poison` no se
  reencolan: sus días ya entraron en otro PDF y se duplicarían.
- **M3 · humano.** `. .\00_vars_partes.ps1` y `.\add_secrets_partes.ps1 -Solo GRAPH-KEY
  -SoloValidar`: con el JSON bueno dice que vale; con el mismo texto sin comillas lo rechaza.
- **M4 · humano.** Probar la regla contra el día del incidente y darla de alta:
  ```
  $WS = az monitor log-analytics workspace show -g rg-partes-dev -n log-partes-dev --query customerId -o tsv
  az monitor log-analytics query -w $WS --analytics-query "ContainerAppConsoleLogs_CL | where TimeGenerated between (datetime(2026-12-11) .. datetime(2026-12-12)) | where ContainerAppName_s == 'ca-sv1-poller' and Log_s has 'Arranque email-partes-ingestor' | summarize arranques = count() by bin(TimeGenerated, 30m) | order by TimeGenerated asc" -o table
  .\add_alertas_partes.ps1 -Correos "<direcciones de D7>"
  .\add_alertas_partes.ps1 -Correos "<direcciones de D7>" -Aplicar
  ```
  La consulta tiene que dar tramos con 3 o más arranques durante la caída. Azure manda un correo
  de alta a cada dirección del grupo.
- **M5 · el reinicio lo decide el humano; a una hora de poco uso y fuera de la carga nocturna
  del datamart.** El parámetro a 350 ya lo ha lanzado el líder con su orden; falta reiniciar:
  ```
  az postgres flexible-server restart -g rg-albaranes-dev -n psql-albaranes-rs9k2
  ```
  Comprobación posterior, de solo lectura, en una sesión contra el servidor: `SHOW
  max_connections;` tiene que dar 350, y `SELECT datname, count(*) FROM pg_stat_activity WHERE
  datname IS NOT NULL GROUP BY 1 ORDER BY 2 DESC;` tiene que volver a mostrar sesiones de cada
  base. El portal de partes abre una obra. Vuelta atrás:
  ```
  az postgres flexible-server parameter set -g rg-albaranes-dev -s psql-albaranes-rs9k2 -n max_connections --value 50
  az postgres flexible-server restart -g rg-albaranes-dev -n psql-albaranes-rs9k2
  ```
- **M6 · humano, tras desplegar sv2 y sv3.** Enviar al buzón una foto `.jpeg` de un parte de la
  obra de pruebas 0404: entra, se ve en el portal y «Abrir en SharePoint» abre la imagen; el
  parte, a la papelera. Repetir M0 tras la siguiente ingesta: las filas «Cl.01.08» y «C1.01.08»
  de la 0726 ya no salen.

**Fuera de alcance:** el orden del parte de Delegación (es de porcentajes); `.webp` en la vista
previa del portal (sv4); adjuntos sin extensión; otras confusiones de lectura («0» por «O»,
«I» suelta por «1»); el reintento automático del archivo; el latido de sv1; una alerta de
conexiones sobre el servidor compartido; avisar de una `GRAPH_KEY` mal formada desde los
servicios (tres copias de `token_provider.py`).

**Nivel de rigor:** `critico`. Disparador 2: la herramienta de reparación escribe en producción
(`parte_documents` de `partes` y SharePoint). Disparador 3: `add_secrets_partes.ps1` maneja los
secretos del Key Vault.

Esto sustituye a la PARADA 1: tu OK aprueba la spec y el plan.

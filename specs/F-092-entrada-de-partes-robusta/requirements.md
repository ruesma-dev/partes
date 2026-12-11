<!-- specs/F-092-entrada-de-partes-robusta/requirements.md -->
# F-092 · Requisitos

Lo que falló el 2026-12-11 y lo que quedó roto. Seis puntos de la ficha: (1) partida «Cl»/«C1»
por «CI», (2) fotos que llegan como `application/octet-stream`, (3) reparar los 13 partes sin PDF,
(4) `add_secrets_partes.ps1`, (5) aviso de lector caído, (6) conexiones a PostgreSQL. El (6) no
lleva código: es un paso de operación, ya decidido (350 conexiones, `design.md` §8). Fuera: el orden del parte de
Delegación. D1–D9 en `design.md`, «Decisiones»: D8 decidida, el resto sin decidir.

Glosario. **Grupos** de un código: lo que devuelve `norm_cod` (`'Cl.01.08'` → `('CL','1','8')`).
**Forma tolerante**: los mismos grupos, cambiando `L` y `1` por `I` solo en los grupos que
contienen alguna letra. **Candidato literal**: hoja cuyos grupos igualan los leídos o los tienen
por prefijo. **Imagen admitida**: `image/jpeg`, `image/png`, `image/webp`. **Id de transporte**:
el `document_id` que sv1 da al blob `input/<id>.pdf`, guardado en `raw_context_json`
(`transport.document_id`); no es el id del parte. **Reparable**: parte sin PDF cuyo blob existe
y cuyo sha256 coincide con `source_sha256`.

## A. Partida leída con «Cl» o «C1» (sv3)

- R1. CUANDO una partida leída no tiene ningún candidato literal en el presupuesto de la obra, el
  sistema debe repetir la búsqueda (igualdad y, si no, prefijo único) comparando la forma
  tolerante de lo leído con la forma tolerante de cada hoja. (capa: unit)
- R2. CUANDO la búsqueda tolerante da una sola hoja, el sistema debe casar la línea con ella
  (`partida_match_method='parte'`, puntuación 1.0) y dejar un log INFO con registro, obra, código
  leído y código casado: «Cl.01.08», «C1.01.08» y «cl.1.8» casan con la hoja `CI.01.08`.
  (capa: unit)
- R3. SI la búsqueda literal encuentra algún candidato, uno o varios, ENTONCES el sistema debe dar
  el resultado de hoy sin aplicar la forma tolerante (con `C1.01.01`, `C1.01.02` y `CI.01` en el
  presupuesto, «C1.01» sigue ambigua y queda `'sin'`). (capa: unit)
- R4. SI la búsqueda tolerante da más de una hoja, ENTONCES la línea debe quedar `'sin'` con el
  aviso de hoy (con `CI.01.08` y `CL.01.08`, «C1.01.08» no casa). (capa: unit)
- R5. El sistema no debe tocar los grupos solo numéricos ni otras letras: «CD.01.08», «CP.1.8»
  y «01.08» no casan con `CI.01.08`; «CI.I.08» no casa con `CI.01.08`; «11.08» no casa con
  `II.08`. (capa: unit)
- R6. El sistema no debe cambiar `norm_cod` ni `clave_partida` (F-080, F-089):
  `norm_cod('Cl.01.08')` sigue siendo `('CL','1','8')`. (capa: unit)
- R7. MIENTRAS un parte esté activo y su línea no sea `manual` ni de entrada (F-072), la pasada
  de partidas que sigue a cada ingesta debe aplicar R1–R5 también a las líneas ya guardadas: una
  línea `'sin'` con «Cl.01.08» pasa a `'parte'`; una `manual` no se toca. (capa: unit)

## B. Fotos (sv2 extrae, sv3 archiva)

- R8. CUANDO un adjunto no es PDF y su MIME declarado es una imagen admitida, sv2 debe enviarlo
  al proveedor con ese MIME. (capa: unit)
- R9. CUANDO un adjunto no es PDF y su MIME declarado no es una imagen admitida
  (`application/octet-stream`, `image/jpg`, vacío u otro), sv2 debe deducirlo de la extensión del
  nombre sin distinguir mayúsculas: `.jpg` y `.jpeg` → `image/jpeg`, `.png` → `image/png`,
  `.webp` → `image/webp`. (capa: unit)
- R10. SI ni el MIME declarado ni la extensión dan una imagen admitida, ENTONCES sv2 debe usar
  `image/jpeg`, como hoy. (capa: unit)
- R11. El sistema nunca debe enviar al proveedor una imagen con un MIME que no sea una imagen
  admitida. (capa: unit)
- R12. CUANDO un PDF llega con MIME `application/octet-stream` y nombre acabado en `.pdf` o
  `.PDF`, sv2 debe tratarlo como PDF (`application/pdf`), como hoy. (capa: unit)
- R13. El sistema debe escribir en `meta.source_mime_type` del sobre el MIME enviado, y dejar el
  mensaje de `q-persistencia` como hoy (mismo `filename`, `mime_type` y `context`). (capa: unit)
- R14. CUANDO el nombre del fichero que se archiva acaba en `.jpg`, `.jpeg`, `.png` o `.webp`
  (sin distinguir mayúsculas), sv3 debe conservar esa extensión, sin añadir `.pdf`, y subirlo a
  SharePoint con el Content-Type de su imagen. (capa: unit)
- R15. CUANDO el nombre acaba en `.pdf` o en cualquier otra cosa, sv3 debe archivarlo como hoy
  (acabado en `.pdf`, `application/pdf`). (capa: unit)

## C. Reparación de los partes sin PDF (herramienta de consola de sv3)

- R16. El sistema debe tomar por candidato todo parte con `sharepoint_item_id` vacío (NULL o
  `''`), activo o sustituido (`is_active` o `sustituido_por_id` con valor) y con `created_at_utc`
  igual o posterior a `--desde` (por defecto, hoy menos 14 días). (capa: unit)
- R17. El sistema debe sacar el id de transporte de `raw_context_json` y aceptarlo solo si son 32
  caracteres hexadecimales; SI falta o no lo son, ENTONCES el parte queda `sin_transporte` y no
  se toca. (capa: unit)
- R18. El sistema debe clasificar cada candidato con transporte en `reparable`, `blob_no_existe`
  (el blob ya se purgó) o `sha_distinto` (el sha256 del blob no es su `source_sha256`); solo los
  `reparable` se reparan. (capa: unit)
- R19. CUANDO se lanza sin `--ejecutar`, el sistema debe solo leer (transacción `READ ONLY` en
  `partes`, descarga de blobs) y dejar en `logs/` un Markdown y un CSV (UTF-8 con BOM y `;`) con
  una fila por candidato: id del parte, obra, fecha, estado (`activo`/`sustituido`) y categoría.
  (capa: unit)
- R20. El sistema no debe poner en el informe ni en la consola nombres, DNIs, remitentes,
  asuntos, nombres de fichero, URL ni secretos. (capa: unit)
- R21. SI con `--ejecutar --esperados N` los reparables no son exactamente N, ENTONCES el sistema
  debe terminar con código 2 sin subir ni escribir nada. (capa: unit)
- R22. CUANDO repara un parte, el sistema debe subir el fichero con el mismo adaptador de la
  ingesta (`upload_parte_pdf`, con su `source_filename` y su `source_sha256`) y, solo si la subida
  acaba bien, escribir `sharepoint_url`, `sharepoint_item_id` y `sharepoint_drive_id` de ese
  parte, y ninguna otra columna ni tabla, con la condición de que `sharepoint_item_id` siga
  vacío, en una transacción por parte. (capa: unit)
- R23. SI la subida o la escritura de un parte falla, ENTONCES el sistema debe anotarlo como
  `fallo` con el tipo de la excepción, seguir con los demás y terminar con código distinto de 0.
  (capa: unit)
- R24. CUANDO se repite la ejecución, el sistema no debe volver a subir un parte que ya tiene
  `sharepoint_item_id`: la segunda pasada da 0 reparables. (capa: unit)
- R25. El sistema no debe borrar ni modificar blobs, ni usar `SessionFactory` (que crea la base y
  entra en la de administración del servidor compartido). (capa: unit)

## D. `infra/add_secrets_partes.ps1`

- R26. CUANDO se pasa `-Solo <nombre[,nombre]>`, el script debe pedir solo esos secretos; SI algún
  nombre no está en su lista, ENTONCES debe fallar antes de pedir ningún valor. Sin `-Solo`, pide
  los seis de hoy y un valor vacío salta el secreto. (capa: unit)
- R27. El script debe validar cada valor antes de subirlo: `GRAPH-KEY` tiene que ser un JSON (o el
  base64 de un JSON) con `tenant_id`, `client_id` y `client_secret` no vacíos; los demás, un
  texto sin blancos ni saltos de línea y sin comillas alrededor. SI no valida, ENTONCES no lo
  sube, dice qué regla incumple, sigue con el siguiente y termina con código distinto de 0.
  (capa: unit)
- R28. El script debe subir el valor sin pasarlo por la línea de comandos ni escribirlo en disco:
  no usa `--value` ni ningún fichero con el valor. (capa: unit)
- R29. CUANDO ha subido un secreto, el script debe releerlo y compararlo con lo tecleado; SI
  difiere, ENTONCES debe volver a subir el valor que había antes (si lo había) y terminar con
  error. (capa: unit)
- R30. El script nunca debe imprimir un valor ni un trozo de él. (capa: unit)
- R31. CUANDO se pasa `-SoloValidar`, el script debe pedir y validar sin subir nada. (capa: unit)
- R32. CUANDO ha cambiado algún secreto, el script debe recordar por pantalla que las apps no lo
  toman hasta reiniciar su revisión, sin reiniciar nada. (capa: unit)
- R33. El script debe seguir en CRLF y sin BOM, y los guardianes de F-077 (R30) deben seguir en
  verde. (capa: unit)

## E. Aviso de lector caído (infra, Azure Monitor)

- R34. La plantilla `infra/alertas_partes.json` debe declarar un grupo de acción y tres reglas de
  alerta sobre los logs de `log-partes-dev`: `partes-sv1-reinicios` (3 o más arranques de
  `ca-sv1-poller` en 30 min), `partes-sv1-ciclos-fallidos` (5 o más «error en run_once» en 15 min)
  y `partes-sv3-sin-pdf` (1 o más «SharePoint fallo (se guarda sin URL)» de `ca-sv3-persistencia`
  en 15 min), con los umbrales como parámetros. (capa: unit)
- R35. CUANDO `add_alertas_partes.ps1` se lanza sin `-Aplicar`, debe ejecutar solo la simulación
  (`what-if`); con `-Aplicar`, desplegar la plantilla, de forma idempotente y con los tags
  obligatorios; con `-Quitar`, borrar las tres reglas y el grupo. (capa: unit)
- R36. SI no hay destinatarios (ni `-Correos` ni `$ALERTA_CORREOS` de la copia local sin
  versionar), ENTONCES el script debe fallar antes de llamar a Azure. (capa: unit)
- R37. Ningún fichero versionado de la feature debe contener correos, identificadores de
  suscripción o de tenant, ni IPs. (capa: unit)
- R38. Cada texto de log que busca una regla debe existir tal cual en el código del servicio que
  lo emite; si alguien lo cambia, un test lo dice. (capa: unit)

## F. Documentación y límites

- R39. `docs/ARCHITECTURE.md` e `infra/README_partes.md` deben describir la herramienta de
  reparación, las alertas, el script de secretos y el archivo de fotos; `azure-apps/partes.md`,
  lo mismo en commit aparte (`design.md` §10). (capa: unit)
Límites, que comprueba el reviewer con `git diff --stat dev...` y no un test: no cambian sv1,
sv4, sv5, ninguna copia de `obras_agrupadas.py`, el esquema de la base ni la configuración de
los pools de conexiones.

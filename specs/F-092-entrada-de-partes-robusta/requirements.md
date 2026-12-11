<!-- specs/F-092-entrada-de-partes-robusta/requirements.md -->
# F-092 · Requisitos

Lo que falló el 2026-12-11 y lo que quedó roto. Seis puntos de la ficha: (1) partida leída que no
casa, (2) fotos, (3) reparar los 13 partes sin PDF, (4) `add_secrets_partes.ps1`, (5) aviso de
lector caído, (6) conexiones: sin código, paso de operación ya decidido (350, `design.md` §8).
Fuera: el orden del parte de Delegación. Decisiones en `design.md`, «Decisiones».

**Enmienda del 2026-12-11** (el humano corrigió la propuesta: «normalizar para casar […] mejora
el match» y «si es jpeg o png debe poder leerlo, no solo pdfs»). La sección A sustituye a la
anterior (R1–R7, tolerancia `L`/`1`); R11 es nuevo; el resto se renumera. D2, D3 y D8, decididas.

Glosario. **Búsqueda**: igualdad con una sola hoja y, si no hay iguales, prefijo de una sola
hoja; **candidatos**, las hojas iguales o con ese prefijo. **Forma normalizada** de un código
(leído o de hoja): en mayúsculas; un `|` pegado a la `C` inicial vale por `I`; se parte en
grupos como `norm_cod`; si el primer grupo es `C` más una de `I`, `L`, `1`, `J`, `T` y detrás no
hay nada o empieza por cifra, pasa a `CI` y lo de detrás es otro grupo (`CI1.9` → `CI`, `1`,
`9`); y cada grupo pierde los ceros de la izquierda, también los mixtos (`03A` → `3A`).
**Congelada**: `esta_congelado` de sv3 (parte aprobado, o `sigrid_estado` `encolado`,
`registrado` o `dedicacion`). **Imagen admitida**: `image/jpeg`, `image/png`, `image/webp`. **Id
de transporte**: el `document_id` que sv1 da al blob `input/<id>.pdf`, guardado en
`raw_context_json` (`transport.document_id`). **Reparable**: parte sin PDF cuyo blob existe y
cuyo sha256 coincide con `source_sha256`.

## A. Partida leída que no casa (sv3)

Las hojas de ejemplo son `CI.1.3`, `CI.1.8`, `CI.1.9` y `CI.2.8` (obras 0720 y 0721).

- R1. SI la búsqueda de hoy (con `norm_cod`) tiene algún candidato, uno o varios, ENTONCES el
  sistema debe dar el resultado de hoy y no intentar nada más. (capa: unit)
- R2. CUANDO no hay candidato con `norm_cod`, el sistema debe repetir la búsqueda comparando la
  forma normalizada de lo leído con la de cada hoja. (capa: unit)
- R3. CUANDO esa búsqueda da una hoja, el sistema debe casar la línea (`'parte'`, puntuación 1.0)
  y dejar un log INFO: «CT. 1. 8», «CT.1.8», «CJ.1.8», «Cl.01.08», «C1.01.08» y «C|.1.8» casan
  con `CI.1.8`; «CT. 1. 3» con `CI.1.3`; «CT.2.8» y «C1.2.8» con `CI.2.8`; «CI1.9» con `CI.1.9`;
  y «CI.3A.1» con la hoja `CI.03A.1`. (capa: unit)
- R4. SI esa búsqueda tiene más de un candidato sin una igual única, ENTONCES la línea debe
  quedar `'sin'` con el aviso de hoy. (capa: unit)
- R5. CUANDO tampoco la forma normalizada tiene candidato y lo leído es el grupo `C1` seguido de
  un solo grupo numérico («C1.8», «C1 08»), el sistema debe buscar `CI.1.<número>` y casar si
  sale una única hoja: «C1.8» casa con `CI.1.8` (D1). (capa: unit)
- R6. El sistema no debe aplicar R5 a «CI.8», «Cl.8», «CT.8» ni «C18»: quedan `'sin'`. (capa: unit)
- R7. El sistema no debe cambiar lo demás: «CD.1.8», «CP.1.8», «CO.1.8» y «01.08» no casan con
  `CI.1.8`; `C04.01`, `CD1.01`, `CO.1`, `CI0.01.01`, `CI_F1.01.01` y `CI.1.19A1` siguen casando
  con su propia hoja; «CT 0 10», «CJ28» y «C.1.2.8» quedan `'sin'`. (capa: unit)
- R8. El sistema no debe cambiar `norm_cod` ni `clave_partida` (F-080, F-089):
  `norm_cod('Cl.01.08')` sigue siendo `('CL','1','8')`. (capa: unit)
- R9. MIENTRAS una línea esté congelada, R2 y R5 no deben darle una partida que no tenga: si la
  hoja que encuentran es su `partida_ide` actual, la conserva; si no, queda como la deja la
  búsqueda de hoy. Una línea registrada y `'sin'` con «CT. 1. 8» sigue `'sin'`. (capa: unit)
- R10. MIENTRAS un parte esté activo y su línea no esté congelada ni sea `manual` ni de entrada
  (F-072), la pasada de partidas de cada ingesta debe aplicar R1–R7 también a lo ya guardado:
  una `'sin'` con «CT.1.8» pasa a `'parte'`; una `manual` no se toca. (capa: unit)

## B. Fotos (sv1 admite, sv2 extrae, sv3 archiva)

- R11. El sistema debe leer un adjunto `.jpg`, `.jpeg` o `.png` igual que un PDF, declare el
  correo el tipo que declare (también `application/octet-stream`): sv1 lo admite y lo encola, sv2
  lo manda al proveedor como imagen con su tipo y sv3 lo archiva con su extensión. Los tres
  eslabones se prueban con los mismos casos: una foto `.jpeg` y otra `.png`. (capa: integración)
- R12. CUANDO un adjunto no es PDF y su MIME declarado es una imagen admitida, sv2 debe enviarlo
  al proveedor con ese MIME. (capa: unit)
- R13. CUANDO no es PDF y su MIME declarado no es una imagen admitida (`application/octet-stream`,
  `image/jpg`, vacío u otro), sv2 debe deducirlo de la extensión, sin distinguir mayúsculas:
  `.jpg` y `.jpeg` → `image/jpeg`, `.png` → `image/png`, `.webp` → `image/webp`. (capa: unit)
- R14. SI ni el MIME declarado ni la extensión dan una imagen admitida, ENTONCES sv2 debe usar
  `image/jpeg`, como hoy. (capa: unit)
- R15. El sistema nunca debe enviar al proveedor una imagen con otro MIME. (capa: unit)
- R16. CUANDO un PDF llega como `application/octet-stream` con nombre acabado en `.pdf` o `.PDF`,
  sv2 debe tratarlo como PDF (`application/pdf`), como hoy. (capa: unit)
- R17. El sistema debe escribir en `meta.source_mime_type` del sobre el MIME enviado, y dejar el
  mensaje de `q-persistencia` como hoy (mismo `filename`, `mime_type` y `context`). (capa: unit)
- R18. CUANDO el nombre del fichero que se archiva acaba en `.jpg`, `.jpeg`, `.png` o `.webp`
  (sin distinguir mayúsculas), sv3 debe conservar esa extensión, sin añadir `.pdf`, y subirlo a
  SharePoint con el Content-Type de su imagen. (capa: unit)
- R19. CUANDO el nombre acaba en `.pdf` o en cualquier otra cosa, sv3 debe archivarlo como hoy
  (acabado en `.pdf`, `application/pdf`). (capa: unit)

## C. Reparación de los partes sin PDF (herramienta de consola de sv3)

- R20. El sistema debe tomar por candidato todo parte con `sharepoint_item_id` vacío (NULL o
  `''`), activo o sustituido (`is_active` o `sustituido_por_id` con valor) y con `created_at_utc`
  igual o posterior a `--desde` (por defecto, hoy menos 14 días). (capa: unit)
- R21. El sistema debe sacar el id de transporte de `raw_context_json` y aceptarlo solo si son 32
  hexadecimales; SI falta o no lo son, ENTONCES queda `sin_transporte` y no se toca. (capa: unit)
- R22. El sistema debe clasificar cada candidato con transporte en `reparable`, `blob_no_existe`
  (el blob ya se purgó) o `sha_distinto` (el sha256 del blob no es su `source_sha256`); solo los
  `reparable` se reparan. (capa: unit)
- R23. CUANDO se lanza sin `--ejecutar`, el sistema debe solo leer (transacción `READ ONLY`,
  descarga de blobs) y dejar en `logs/` un Markdown y un CSV (UTF-8 con BOM y `;`) con una fila
  por candidato: id del parte, obra, fecha, estado (`activo`/`sustituido`) y categoría. (capa: unit)
- R24. El sistema no debe poner en el informe ni en la consola nombres, DNIs, remitentes,
  asuntos, nombres de fichero, URL ni secretos. (capa: unit)
- R25. SI con `--ejecutar --esperados N` los reparables no son exactamente N, ENTONCES el sistema
  debe terminar con código 2 sin subir ni escribir nada. (capa: unit)
- R26. CUANDO repara un parte, el sistema debe subir el fichero con el adaptador de la ingesta
  (`upload_parte_pdf`, con su `source_filename` y su `source_sha256`) y, solo si la subida acaba
  bien, escribir `sharepoint_url`, `sharepoint_item_id` y `sharepoint_drive_id` de ese parte y
  nada más, solo si `sharepoint_item_id` sigue vacío, en una transacción por parte. (capa: unit)
- R27. SI la subida o la escritura de un parte falla, ENTONCES el sistema debe anotarlo como
  `fallo` con el tipo de la excepción, seguir con los demás y salir con código ≠ 0. (capa: unit)
- R28. CUANDO se repite la ejecución, el sistema no debe volver a subir un parte que ya tiene
  `sharepoint_item_id`: la segunda pasada da 0 reparables. (capa: unit)
- R29. El sistema no debe borrar ni modificar blobs, ni usar `SessionFactory` (que crea la base y
  entra en la de administración del servidor compartido). (capa: unit)

## D. `infra/add_secrets_partes.ps1`

- R30. CUANDO se pasa `-Solo <nombre[,nombre]>`, el script debe pedir solo esos secretos; SI algún
  nombre no está en su lista, ENTONCES debe fallar antes de pedir ningún valor. Sin `-Solo`, pide
  los seis de hoy y un valor vacío salta el secreto. (capa: unit)
- R31. El script debe validar cada valor antes de subirlo: `GRAPH-KEY`, un JSON (o su base64) con
  `tenant_id`, `client_id` y `client_secret` no vacíos; los demás, un texto sin blancos, saltos
  de línea ni comillas alrededor. SI no valida, ENTONCES no lo sube, dice qué regla incumple,
  sigue con el siguiente y sale con código ≠ 0. (capa: unit)
- R32. El script debe subir el valor sin pasarlo por la línea de comandos ni escribirlo en disco:
  no usa `--value` ni ningún fichero con el valor. (capa: unit)
- R33. CUANDO ha subido un secreto, el script debe releerlo y compararlo con lo tecleado; SI
  difiere, ENTONCES debe volver a subir el valor anterior (si lo había) y dar error. (capa: unit)
- R34. El script nunca debe imprimir un valor ni un trozo de él. (capa: unit)
- R35. CUANDO se pasa `-SoloValidar`, el script debe pedir y validar sin subir nada. (capa: unit)
- R36. CUANDO ha cambiado algún secreto, el script debe recordar por pantalla que las apps no lo
  toman hasta reiniciar su revisión, sin reiniciar nada. (capa: unit)
- R37. El script debe seguir en CRLF y sin BOM; los guardianes de F-077 (su R30), verdes. (capa: unit)

## E. Aviso de lector caído (infra, Azure Monitor)

- R38. `infra/alertas_partes.json` debe declarar un grupo de acción y tres reglas sobre los logs
  de `log-partes-dev`, con los umbrales como parámetros: `partes-sv1-reinicios` (3 o más arranques
  de `ca-sv1-poller` en 30 min), `partes-sv1-ciclos-fallidos` (5 o más «error en run_once» en
  15 min) y `partes-sv3-sin-pdf` (un «SharePoint fallo (se guarda sin URL)» en 15 min). (capa: unit)
- R39. CUANDO `add_alertas_partes.ps1` se lanza sin `-Aplicar`, debe ejecutar solo la simulación
  (`what-if`); con `-Aplicar`, desplegar la plantilla, de forma idempotente y con los tags
  obligatorios; con `-Quitar`, borrar las tres reglas y el grupo. (capa: unit)
- R40. SI no hay destinatarios (ni `-Correos` ni `$ALERTA_CORREOS` de la copia local sin
  versionar), ENTONCES el script debe fallar antes de llamar a Azure. (capa: unit)
- R41. Ningún fichero versionado de la feature debe contener correos, identificadores de
  suscripción o de tenant, ni IPs. (capa: unit)
- R42. Cada texto de log que busca una regla debe existir tal cual en el código del servicio que
  lo emite. (capa: unit)

## F. Documentación y límites

- R43. `docs/ARCHITECTURE.md` e `infra/README_partes.md` deben describir la herramienta de
  reparación, las alertas, el script de secretos y el archivo de fotos; `azure-apps/partes.md`,
  lo mismo en commit aparte (`design.md` §10). (capa: unit)

Límites, que comprueba el reviewer con `git diff --stat dev...` y no un test: no cambian sv4,
sv5, el código de sv1 (solo gana un test), ninguna copia de `obras_agrupadas.py`, el esquema de
la base ni la configuración de los pools de conexiones.

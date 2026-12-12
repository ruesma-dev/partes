<!-- specs/F-092-entrada-de-partes-robusta/requirements.md -->
# F-092 · Requisitos

Lo que falló el 2026-12-11, para que no vuelva a fallar. Puntos de la ficha: (1) partida leída
que no casa, (2) fotos, (3) retirado, (4) `add_secrets_partes.ps1`, (5) aviso de lector caído,
(6) conexiones: sin código, paso de operación ya decidido (350, `design.md` §8).
Fuera: el orden del parte de Delegación. Decisiones en `design.md`, «Decisiones».

**Aprobada el 2026-12-11 con una restricción** (el humano: «ok a todo, pero no recuperes lo que
no se ha procesado, ya lo han hecho a mano»): F-092 no recupera ni reprocesa nada de lo que
falló ese día. Sale la sección C (R20–R29); los demás requisitos conservan su número.

**Enmienda del 2026-12-11** (el humano corrigió la propuesta: «normalizar para casar […] mejora
el match» y «si es jpeg o png debe poder leerlo, no solo pdfs»). La sección A sustituye a la
anterior (R1–R7, tolerancia `L`/`1`); R11 es nuevo; el resto se renumera. D2, D3 y D8, decididas.

**Enmienda del 2026-12-12 (PARADA 2).** El humano dio su OK a todo salvo a la D1: «1.8 debería
casar con CI.8 o CI.08. CI es un capítulo esperado, no existe C nunca»;
detrás de CI siempre van dos dígitos, a veces con el 0 omitido (`8` = `08`) o con una letra
(`02A`). Cambian R5, R6 y la mención de R5 en R9; «C1.8» no era un caso de R3 y R3 no cambia.

Glosario. **Búsqueda**: igualdad con una sola hoja y, si no hay iguales, prefijo de una sola
hoja; **candidatos**, las hojas iguales o con ese prefijo. **Forma normalizada** de un código
(leído o de hoja): en mayúsculas; un `|` pegado a la `C` inicial vale por `I`; se parte en
grupos como `norm_cod`; si el primer grupo es `C` más una de `I`, `L`, `1`, `J`, `T` y detrás no
hay nada o empieza por cifra, pasa a `CI` y lo de detrás es otro grupo (`CI1.9` → `CI`, `1`,
`9`); y cada grupo pierde los ceros de la izquierda, también los mixtos (`03A` → `3A`).
**Congelada**: `esta_congelado` de sv3 (parte aprobado, o `sigrid_estado` `encolado`,
`registrado` o `dedicacion`). **Imagen admitida**: `image/jpeg`, `image/png`, `image/webp`.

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
- R5. El sistema debe leer `C1` siempre como `CI`: «C1.8», «C1 08», «c1-8», «C1.08» y «Cl.8»
  valen lo mismo que «CI.8» y casan por la forma (R2) con la hoja `CI.08` o `CI.8`; nunca con
  `CI.1.8` ni `CI.01.08` (D1). «CI.2A.1» casa con `CI.02A.1`; `8` no es `80`. (capa: unit)
- R6. SI la obra no tiene hoja `CI.8` ni `CI.08` (ni una única con ese prefijo), ENTONCES «C1.8»,
  «CI.8», «CT.8» y «C18» (= «CI8») deben quedar `'sin'`; si la tiene, casan con ella. (capa: unit)
- R7. El sistema no debe cambiar lo demás: «CD.1.8», «CP.1.8», «CO.1.8» y «01.08» no casan con
  `CI.1.8`; `C04.01`, `CD1.01`, `CO.1`, `CI0.01.01`, `CI_F1.01.01` y `CI.1.19A1` siguen casando
  con su propia hoja; «CT 0 10», «CJ28» y «C.1.2.8» quedan `'sin'`. (capa: unit)
- R8. El sistema no debe cambiar `norm_cod` ni `clave_partida` (F-080, F-089):
  `norm_cod('Cl.01.08')` sigue siendo `('CL','1','8')`. (capa: unit)
- R9. MIENTRAS una línea esté congelada, R2 no debe darle una partida que no tenga: si la
  hoja que encuentra es su `partida_ide` actual, la conserva; si no, queda como la deja la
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

## C. Reparación de los partes sin PDF (retirada)

- R20–R29: retirados el 2026-12-11 (el humano: ya lo han hecho a mano). No hay herramienta ni
  reintento: de un parte guardado sin PDF solo avisa la alerta `partes-sv3-sin-pdf` de R38.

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

- R43. `docs/ARCHITECTURE.md` e `infra/README_partes.md` deben describir las alertas, el script
  de secretos y el archivo de fotos; `azure-apps/partes.md`, lo mismo en commit aparte
  (`design.md` §10). (capa: unit)

Límites, que comprueba el reviewer con `git diff --stat dev...` y no un test: no cambian sv4,
sv5, el código de sv1 (solo gana un test), ninguna copia de `obras_agrupadas.py`, el esquema de
la base ni la configuración de los pools de conexiones; y no se crea ninguna herramienta que
recupere o reprocese partes (D4).

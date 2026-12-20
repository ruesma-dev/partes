<!-- specs/F-092-entrada-de-partes-robusta/tasks.md -->
# F-092 · Tareas

Rama `feature/F-092-entrada-de-partes-robusta` (desde `dev` d6c02bf), copia `partes-wt-f092`.
Rigor crítico: fase RED por tarea de código, cobertura y campaña de mutación sobre lo tocado.
Un commit por tarea (`F-092 Tn: …`). Orden: secretos (T5–T6) y alertas (T7–T8), que no necesitan
desplegar; partida (T9–T11); fotos (T12–T16); documentación (T17–T18). Tests de sv3 desde
`services/partes-persistencia`, de sv2 desde `services/partes-api`, de sv1 desde
`services/partes-email`, los de `infra/` desde la raíz; todos sin red ni base real (SQLite y
dobles). Enmienda del 2026-12-11: T9–T12 (partida normalizada y cadena de fotos) sustituyen a las
anteriores y el resto se renumera. Aprobada el 2026-12-11 con una restricción (no se recupera ni
se reprocesa nada de lo que falló): T1–T4, T22 y T23 quedan retiradas, sin renumerar. Las
decisiones están todas tomadas (`design.md`, «Decisiones»).
Enmienda del 2026-12-12 (PARADA 2, D1 corregida: «C1.8» es `CI.08`, nunca `CI.1.8`): en T9 y T10
sale el paso «capítulo» (`_capitulo_uno`) y queda el orden literal → forma; T17–T19 y T28 se
repiten sobre esa corrección; en T21, «C1.8» de la 0721 no desaparece.

- T1–T4: retiradas el 2026-12-11 (el humano: ya lo han hecho a mano); no hay herramienta de reparación que implementar
- [x] T5: Tests RED de secretos en `tests/test_f092_infra_secretos.py` (R30–R37: lectura estática de `add_secrets_partes.ps1`: parámetros, sin `--value` ni fichero con el valor, sin valor en `Write-Host`/`throw`, relectura y restauración, recordatorio, CRLF sin BOM; y `Test-FormaSecreto` ejecutada con `powershell -NoProfile` si está en el PATH: JSON válido, JSON sin comillas, base64, clave vacía, blancos, comillas alrededor; análisis sintáctico de los dos `.ps1`)  |  Verificación: `python -m pytest tests/test_f092_infra_secretos.py -q` falla
- [x] T6: `infra/lib_secretos_partes.ps1` y `infra/add_secrets_partes.ps1` según design §6 (`-Solo`, `-SoloValidar`, API REST, relectura)  |  Verificación: T5 en verde y `python -m pytest tests/test_f077_infra_sesame.py -q` en verde
- [x] T7: Tests RED de alertas en `tests/test_f092_infra_alertas.py` (R38–R42: la plantilla es JSON válido con el grupo y las tres reglas, sus nombres, ventanas y umbrales por parámetro; el script simula por defecto, exige destinatarios, pasa los tags y tiene `-Quitar`; ningún correo, GUID ni IP en los ficheros de la feature; cada texto de log de las consultas está en `services/partes-email/main.py`, `…/polling_pipeline.py` o `services/partes-persistencia/…/persist_parte_pipeline.py`)  |  Verificación: `python -m pytest tests/test_f092_infra_alertas.py -q` falla
- [x] T8: `infra/alertas_partes.json` y `infra/add_alertas_partes.ps1` según design §7  |  Verificación: T7 en verde
- [x] T9: Tests RED de la partida normalizada (R1–R10) en `tests/test_f092_partida_normalizada.py` de sv3: `forma_partida` sobre leídos y hojas; todos los casos literales de R3, R5, R6 y R7 (los medidos el 2026-12-11: «CT. 1. 8», «CT.1.8», «CT. 1. 3», «CT.2.8», «CT 0 10», «C1.8», «CJ28», «C.1.2.8», «CI1.9»; y que `CD`, `CP`, `CO`, `C04.01`, `CD1.01`, `CI0.01.01`, `CI_F1.01.01`, `CI.1.19A1` y los numéricos no cambian); el orden literal → forma (sin «capítulo» desde el 2026-12-12); ambiguos; congelada que conserva y congelada que no gana partida (R9); `casar` sobre una línea guardada `'sin'` y sobre una `manual`; `norm_cod` y `clave_partida` intactos; log INFO  |  Verificación: `python -m pytest tests/test_f092_partida_normalizada.py -q` falla
- [x] T10: `forma_partida`, `_buscar` y `_match_codigo_leido` en `partida_conciliador.py`, y `casar` con `congelada` y `partida_actual`, según design §3  |  Verificación: T9 en verde y `python -m pytest tests -q -k "partida or f080 or f089 or f072"` en verde
- [x] T11: `fetch_registros_para_partida` devuelve `congelada` (`esta_congelado` con `sigrid_estado` y el `approved` del parte) y `partida_ide`, con su test RED sobre SQLite (línea registrada, encolada, de parte aprobado y pendiente)  |  Verificación: `python -m pytest tests/test_f092_partida_normalizada.py -k repositorio -q` falla antes y pasa después
- [x] T12: Fixture raíz `tests/fixtures/f092_fotos.json` y los tres tests de la cadena (R11) `tests/test_f092_fotos_cadena.py` en sv1 (ya en verde: sv1 no cambia), sv2 y sv3 (RED), con `.jpeg`, `.jpg` y `.png`, cada una con su tipo y con `application/octet-stream`  |  Verificación: en sv1 `python -m pytest tests/test_f092_fotos_cadena.py -q` pasa; en sv2 y sv3 falla
- [x] T13: Tests RED del MIME de imagen (R12–R17: tabla de casos declarado × nombre, mayúsculas, `image/jpg`, vacío, sin extensión, PDF como `octet-stream`, `meta.source_mime_type` del sobre) en `tests/test_f092_mime_imagen.py` de sv2  |  Verificación: `python -m pytest tests/test_f092_mime_imagen.py -q` falla
- [x] T14: `mime_de_imagen` y su uso en `_build_attachment` (`extract_parte_pipeline.py`), sin `mimetypes`, según design §4  |  Verificación: T13 y la cadena de sv2 en verde, y `python -m pytest tests -q` de sv2 en verde
- [x] T15: Tests RED del archivo de fotos (R18, R19: nombre final y Content-Type de `.jpg`, `.JPEG`, `.png`, `.webp`, `.pdf`, `.PDF` y sin extensión, con el cliente HTTP doblado) en `tests/test_f092_archivo_foto.py` de sv3  |  Verificación: `python -m pytest tests/test_f092_archivo_foto.py -q` falla
- [x] T16: `_safe_filename` y `_content_type` en `sharepoint_parte_storage.py` según design §4  |  Verificación: T15 y la cadena de sv3 en verde
- [x] T17: `tests/test_f092_documentacion.py` (R43) y los textos de `docs/ARCHITECTURE.md` (alertas y script de secretos en «Infra y despliegue»; archivo de fotos de sv3) e `infra/README_partes.md`  |  Verificación: `python -m pytest tests/test_f092_documentacion.py -q` en verde
- [x] T18: `azure-apps/partes.md` (§3.2, §3.3, §5.1, §5.4, §5.5, §7), con `git -C C:/Users/pgris/PycharmProjects/azure-apps pull --rebase` antes y commit aparte allí, sin push (conflicto ⇒ `blocked`)  |  Verificación: `git -C C:/Users/pgris/PycharmProjects/azure-apps log -1 --stat` muestra solo `partes.md`
- [x] T19: Cobertura de las líneas cambiadas y campaña de mutación de rigor crítico sobre `partida_conciliador.py`, `fetch_registros_para_partida`, `sharepoint_parte_storage.py` y `extract_parte_pipeline.py` (pasada de campaña, tras el APPROVED del reviewer principal); cada superviviente con test o justificación (`progress/mutacion_F-092.md`)  |  Verificación: `python -m harness.mutacion --feature F-092`, informe sin `PENDIENTE`
- [x] T20: M0, líneas `'sin'` con partida leída y hojas de los presupuestos (líder, solo lectura): hecha el 2026-12-11, sus datos son los casos de R3–R7  |  Verificación: MANUAL (líder): hecha; resultado en `progress/spec_F-092.md` §M0
- [ ] T21: Repetición de M0 tras desplegar sv3 y la siguiente ingesta (las no congeladas de R3 dejan de salir: en la 0721 solo «CT.2.8»; «C1.8» y las registradas siguen `'sin'`)  |  Verificación: MANUAL (líder): consulta de `progress/spec_F-092.md` §M0; resultado en `progress/manual_F-092.md`
- T22: retirada el 2026-12-11 (el humano: ya lo han hecho a mano); M1 no se hace
- T23: retirada como tarea el 2026-12-11; el parte 9b19671c y la línea 26190 quedan a criterio del humano en el portal, y las 8 fotos de la cola de fallidos no se reencolan
- [ ] T24: M3, forma de `GRAPH-KEY` sin subir nada  |  Verificación: MANUAL (humano): `.\add_secrets_partes.ps1 -Solo GRAPH-KEY -SoloValidar` con el JSON bueno y con el mismo sin comillas
- [x] T25 (hecha 2026-12-20, humano; comprobada por el líder): M4, alertas: la prueba de la consulta sobre el 2026-12-11 está hecha (la regla habría saltado); falta la simulación y el alta  |  Verificación: MANUAL (humano): comandos de `progress/spec_F-092.md` §M4
- [x] T26 (hecha 2026-12-20, humano; 350 en vigor, comprobado por el líder): M5, reinicio del servidor compartido cuando lo decida el humano (el parámetro a 350 lo lanza el líder), valor en vigor y aplicaciones conectadas; vuelta atrás a 50  |  Verificación: MANUAL (humano): comandos de `progress/spec_F-092.md` §M5
- [ ] T27: M6, tras desplegar sv2 → sv3: una foto `.jpeg` y otra `.png` en la obra 0404  |  Verificación: MANUAL (humano): pasos de `progress/spec_F-092.md` §M6
- [x] T28: Ejecutar `bash harness/init.sh` en verde  |  Verificación: `bash harness/init.sh`

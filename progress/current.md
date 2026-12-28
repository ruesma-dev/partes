<!-- progress/current.md -->
# Trabajo en curso

Limpiado el 2026-11-16: las secciones anteriores (2026-08-19 a 2026-11-15) están archivadas
tal cual al final de `progress/history.md` («Archivado de current.md · 2026-11-16»).

Feature activa: ninguna. Última cerrada: **F-096** (2026-12-28, respuesta del humano a la PARADA 2 el 2026-12-28, literal: «Haz tu el push y despliegues», tomada como OK a la PARADA 2 y al equivalente de `parte_repository.py:5144`; sin desplegar: sv3 y sv4). Anterior: **F-091** (2026-12-27, OK del humano el 2026-12-27 («Ok») a la PARADA 2, a los dos equivalentes (`parte_repository.py:6104` y `app.py:4496`) y a dejar el log R31 como está; sin desplegar: sv4). Anterior: **F-095** (2026-12-17, OK del humano a la PARADA 2 y a los equivalentes de `:146`; desplegada el 2026-12-18, sv3 y sv4 `r20261218092119`). Anterior: **F-092** (2026-12-12, OK del humano a la PARADA 2 y al segundo superviviente de la mutación; desplegada por el humano: sv2 `r20261212183013` el 2026-12-12 y sv3 `r20261213201357` el 2026-12-13, este con F-090). Anterior: **F-090** (2026-12-11, OK del humano: «ok a todo»; desplegada el 2026-12-13, sv3 `r20261213201357`). Anterior: **F-089** (2026-12-10, OK del humano: «ok»; desplegada el 2026-12-10, sv3 y sv4 `r20261210121455`; M0 en 0; falta M1). Anterior: **F-080** (2026-12-09, OK del humano: «ok f80»; desplegada el 2026-12-10, sv3 `r20261210121455`). Anterior: **F-086** (2026-12-07, OK del humano: «ok»; desplegada el 2026-12-07, sv4 `r20261207210452`; faltan M1–M4). Anterior: **F-088** (2026-12-03, OK del humano: «ok a la feature»; desplegada el 2026-12-03, sv5 y sv4 `r20261203175557`; M1–M3 OK el 2026-12-04). Anterior: **F-057** (2026-12-02, OK del humano: «ok a todo»; desplegada el 2026-12-03, sv4 `r20261203175557`; M2 en verde el 2026-12-04). Anterior: **F-085** (2026-11-28, OK del humano: «ok»; desplegada el 2026-11-28, sv3 `r20261128121243`, sv5 `r20261128121503`, sv4 `r20261128121721`, con `MOVER_INICIO` apagado; M1 y M2 en modo pruebas NO se hicieron antes de desplegar y siguen pendientes, y M5 al encender la parte B). Anterior: **F-084** (2026-11-27, OK del humano: «ok»; desplegada el 2026-11-28 con las mismas revisiones; M1 y M2 en verde, `progress/manual_F-084.md`; M3 pendiente del OK expreso del humano). Anterior: **F-082** (2026-11-26, OK del humano: «ok»; desplegada el 2026-11-26, sv4 `r20261126182437`; MANUAL pendientes del humano). Anterior: **F-083** (2026-11-25, OK del humano: «1 hazlo»; desplegada el 2026-11-25, sv5 `r20261125120627`; M4 pendiente de repetir en unos días con la base 416461). Anterior: **F-072** (2026-11-24, desplegada el 2026-11-25 sv2–sv5 `r20261125120627`, **apagada**: variables vacías).

## F-091 · done 2026-12-27 (copia `partes-wt-f091`, rama `feature/F-091-papelera-con-filtros`)

- Spec aprobada por el humano el 2026-12-23 («ok», D1–D6 en a). Tras el OK, la revisión aclaró
  R19 y design §5 (una lista de más de 5000 en bruto se rechaza al validar; `4abee3dc`), sin
  cambio de comportamiento, y el nombre `_sql_bloqueo_lineas`.
- Reviewer principal: CHANGES_REQUESTED (ciclo 1, dos tests) y APPROVED en `699ab83b`.
  Campaña de mutación (la lanzó el líder, 3 workers): 89 evaluados, 82 muertos, 7
  supervivientes (2 equivalentes, `parte_repository.py:6104` y `app.py:4496`, aceptados por el
  humano el 2026-12-27; 5 tapados con tests), 0 timeouts. Reviewer de evidencias: APPROVED en
  `7c952faa`, `ARNES_SIN_CACHE=1 bash harness/init.sh` en verde.
- Observación 4 del reviewer (la clave `obra` del log R31 va sin quitar caracteres de control):
  el humano decide dejarla como está (2026-12-27).
- M0 hecha (80 líneas sueltas, 0 partes). Quedan M1 (humano, local) y M2 (humano, producción
  tras desplegar sv4), `design.md` §9.
- `azure-apps/partes.md` (`c2e7e74`) ya está en `origin/main`.

## F-096 · done 2026-12-28 (copia `partes-wt-f096`, rama `feature/F-096-papelera-anula-reparto`)

- Spec aprobada por el humano el 2026-12-23 («ok»: D3 b, el resto a). Implementada (T1–T16, T20),
  sv3 y sv4; `progress/impl_F-096.md`. Reviewer: CHANGES_REQUESTED en `71c94886` (ciclo 1, un
  test) y APPROVED en `399c92bf`. Campaña (la lanzó el líder, 5 workers, sobre `34723570`): 133
  generados, 100 evaluados, 88 muertos, 12 supervivientes (11 tapados con tests; 1 equivalente,
  `parte_repository.py:5144`, aceptado por el humano), 0 timeouts. Reviewer de
  evidencias: APPROVED en `7eaf0431`, `init.sh` en verde.
- **MANUAL pendientes** (`design.md` §10):
  - **M2** (humano, PostgreSQL local, nunca producción): `cd services/partes-front;
    $env:PG_TEST_URL = "postgresql://<usuario>@localhost:5432/<base_de_pruebas>"; python -m pytest
    tests/test_f096_carrera_pg.py -q`. Esperado: 40 passed.
  - **M1** (líder, solo lectura, producción, tras desplegar sv3 y sv4 y la primera pasada):
    `SELECT id, estado, fecha_int, (cambios::jsonb ? 'foto') AS con_foto, resultado::jsonb ->
    'anulado' AS anulado, actualizado_at_utc FROM reparto_pendiente ORDER BY id;` Esperado: 1 y 2
    `pendiente` sin foto; todo pendiente nuevo, con ella.
  - **M4** (líder, Log Analytics de sv3, tras la primera pasada): `Log_s has 'reparto'`; ningún
    «reparto propuesto» con ids en la papelera y `repartos_descartados` en el resultado.
  - **M3** (humano, producción, opcional): solo si la línea 25650 de la 0721 (16-10) es un error:
    a la papelera, y el reparto 2 debe quedar `obsoleto` con `anulado`.
- Para el humano, del reviewer (no bloquean, cambiarían la spec): la sincronización de ámbito
  anula sin pedir recálculo, y si sv3 se adelanta a la anulación el aviso puede durar hasta la
  siguiente ingesta.
- `azure-apps/partes.md`: commit `1154ea5`, ya en `origin/main` (visto el 2026-12-28).

## F-093 · spec escrita (spec-author, 2026-12-13; copia `partes-wt-f093`, sin aprobar)

- Spec en `specs/F-093-partida-sugerida-por-ia/` (40 requisitos, 34 tareas); resumen, medidas y
  verificaciones manuales en `progress/spec_F-093.md`. F-093 sigue en `todo`.
- Propuesta: sv3 detecta los casos (línea `sin`, o casada por categoría con empate), sv2 pregunta
  al proveedor con texto (código leído, categoría y hojas; sin nombres ni DNIs) y el portal
  enseña la sugerencia aparte, con «Aceptar» y «Descartar». Apagado por defecto (`PARTIDA_IA`).
- **Decisiones abiertas del humano (D1–D8, tabla en `design.md` §13)**: servicio de la llamada,
  qué es «baja confianza», partida mientras nadie confirma, columnas y marca, datos al proveedor,
  coste y repetición, juntar y aprobar, y las líneas sin código. Recomendada la (a) en todas
  salvo D2, que es la (b): empate, porque la puntuación vale 0,90 en 2.122 de 2.123 líneas.
- **Aviso medido**: el beneficio es pequeño. 845 de las 847 líneas `sin` sin código están en 8
  obras sin presupuesto (la obra gemela de otra empresa) y la IA no puede elegir; con código
  quedan unas 20 líneas en 2 meses. Dos mejoras sin IA quedan fuera y anotadas: buscar en el
  presupuesto de la obra gemela y desempatar «OFIC.1ª GRUISTA» a favor de `GRUISTA`.
- Medido solo con SELECT en `partes` y en el datamart; nada escrito, ningún proveedor llamado.

## F-095 · done 2026-12-17 (OK del humano: «ok» a la PARADA 2 y a los dos equivalentes de `partida_matcher.py:146`; review APPROVED en la pasada 2; sin desplegar: sv3 y sv4)

## F-095 · in_progress 2026-12-14 (sin spec; PARADA 1 aprobada: «ok, además se podría poner una regla que si sale oficial con oficio manda oficio. o una lista de equivalentes»)

- Decidido: D1 b (desempate general: el oficio gana al rango genérico), D2 a (las dos copias de `partida_matcher.py`, test gemelo y lista cerrada de `CLAUDE.md`), D3 a (la conciliación no toca líneas congeladas), D4 a (las 13 registradas de la 0730 se quedan como están). Añadido por el humano: lista de equivalentes de oficio, sembrada solo con casos medidos.
- Exploración en `progress/explore_F-095.md`. F-094: spec en curso en `partes-wt-f094`; F-093 en espera.
- Implementer (2026-12-14, copia `partes-wt-f095`): T1 desempate `especifico` en sv3, T2 congeladas fuera de `casar`, T3 copia sv4 + test gemelo + `CLAUDE.md`, T4 medida y mutación. Informe en `progress/impl_F-095.md`.
  - Lista de equivalentes: **no se añade**. Ningún caso medido (todas las categorías vivas casan con la hoja de su misma palabra; no hay GRUERO ni en líneas ni en hojas). Detalle en el informe.
  - Mutación: 9 mutantes, 4 muertos, 5 supervivientes; 3 cerrados con tests (copia del test en sv4) y 2 equivalentes (`:146`) que necesitan la aceptación del humano. `progress/mutacion_F-095.md`.
  - **MANUAL M1 (líder, solo lectura)**, tras desplegar sv3 y pasar una ingesta, en la base `partes`:
    `SELECT r.id, r.sigrid_estado, r.partida_cod, r.partida_match_method FROM parte_registros r WHERE r.id IN (24454,24455,24458,24459,25086,25087,25088,25089,25090,25091,25092,25732,26241,25528,25529,25530,25730,25731,26106,26107,26108,26109,26237,26238,26239,26242) ORDER BY r.id;`
    Esperado: las 13 registradas (24454, 24455, 24458, 24459, 25086–25092, 25732, 26241) siguen en `CI.01.09`; las 13 libres (25528–25530, 25730, 25731, 26106–26109, 26237–26239, 26242) pasan a `CI.01.10`, `auto_categoria`. Si alguna libre ha pasado a congelada antes de la ingesta, se queda donde esté.
  - F-092 R9: dos tests adaptados (`casar` ya no devuelve update para la congelada; el resultado, que conserve lo que tiene, es el mismo). No es conflicto: D3 a es más estricto que R9.

## F-092 · done 2026-12-12

- Desplegada (humano): sv2 `r20261212183013` (2026-12-12 18:32) y sv3 `r20261213201357` (2026-12-13 20:15), con F-090. Las dos sanas y en 0 réplicas (sin correos desde entonces). sv3 arrancó y paró sin errores. El primer redeploy salió con un aviso de suscripción porque se cargó `00_vars_partes.ps1` (redactado) en vez de la copia local: inofensivo, `az` siguió en la suscripción activa.
- 2026-12-13 08:24–08:48: Graph respondió 503 `ErrorMailboxStoreUnavailable` (buzón de Microsoft caído); sv1 reintentó y siguió solo.
- El humano acepta («k») el superviviente de `partida_conciliador.py:129` como equivalente y la integración en `dev`.
- `init.sh` en verde sobre `d5ff658b`, con `dev` dentro. Sin desplegar: un solo despliegue, sv2 y después sv3 (con F-090).
- 2026-12-18: sv3 y sv4 `r20261218092119` desplegadas por el humano con F-095; arranque sin errores.
- **T25 / M4 hecha (humano, 2026-12-20)**: grupo `ag-partes-avisos` activo con 1 destinatario (no es el buzón de partes) y las tres reglas activas (`partes-sv1-reinicios`, `partes-sv1-ciclos-fallidos`, `partes-sv3-sin-pdf`). Comprobado por el líder con `az monitor` (solo lectura).
- **T26 / M5 hecha (humano, 2026-12-20)**: reinicio de `psql-albaranes-rs9k2` a las 10:04 UTC. Comprobado por el líder: `max_connections` = 350 en vigor (sin reinicio pendiente) y ningún error de conexión en los logs de sv1, sv4 y sv5 después del reinicio. Domingo: solo había sesiones de `partes` y de mantenimiento de Azure; las demás bases se reconectan al usarse.
- **T21 / M0 repetida (líder, solo lectura, 2026-12-21)**: la regla funciona en producción. Las 4 líneas `omitido` de la 0720 (9444, 9445, 9446 y 9448: «CT. 1. 3» y «CT. 1. 8») pasaron a `parte` con `CI.1.3` y `CI.1.8`; las 5 `registrado` de la 0720 siguen `sin` (R9). En la 0721, «CT.2.8» (línea 23616) sigue `sin`: la 0721 es de Porsan y **no tiene presupuesto en Sigrid** (0 filas en `obrparpar` de la obra 2855829), así que no hay hoja con la que casar; la expectativa de la spec suponía una hoja que no existe. Lo arreglaría F-094 (obra gemela). Ruido menor: sv3 escribe el INFO «casada por forma» en cada pasada para las líneas ya casadas.
- **T24 / M3 hecha por el líder (2026-12-21) con valores FICTICIOS**, sin Azure ni Key Vault: `Test-FormaSecreto` en PowerShell 5.1 acepta el JSON con comillas y su base64, y rechaza el mismo JSON sin comillas (el fallo del 2026-12-11) y un JSON sin `client_secret`. El valor real no se ha tocado; que es bueno lo demuestra sv1, que lee el buzón sin fallos desde el 2026-12-11.
- Sigue pendiente la MANUAL T27 (fotos `.jpeg` y `.png` en la 0404): desde el despliegue solo han llegado PDF (80 documentos).
- **F-095 M1 hecha (líder, solo lectura, 2026-12-20)** sobre los 26 ids de la 0730: las 13 libres en GRUISTA (`auto_categoria`); de las 13 que se dieron por congeladas, las 9 `registrado` siguen en OFICIAL y las 4 `borrado_sigrid` (25091, 25092, 25732 y 26241) pasaron a GRUISTA, lo correcto porque `borrado_sigrid` no congela (F-024). Ningún cambio a mano en `undo_log` sobre ellas. Reparto 3 (0678, 18-11) `obsoleto` desde el 2026-12-17 11:54 UTC: la 0678 ya se puede aprobar.

## F-092 · implementer 2026-12-11 (copia `partes-wt-f092`, rama `feature/F-092-entrada-de-partes-robusta`)

- T5–T18 hechas, un commit por tarea; informe en `progress/impl_F-092.md`. T19 (mutación) repetida el
  2026-12-12 tras la corrección de la D1: 22/24 muertos, 2 supervivientes (`partida_conciliador.py:101`, no equivalente, solo con códigos como «ß», aceptado por riesgo por el humano el 2026-12-12; `:129`, equivalente); T20–T27 son manuales (líder y humano).
- `azure-apps/partes.md`: commit aparte `5c29945` en `azure-apps` (solo `partes.md`), **sin push**.
- Desviaciones (justificadas en el informe): R41 tolera el buzón de entrada del sistema (ya documentado
  antes de F-092) y la `contentVersion` `1.0.0.0` de ARM; las consultas de las alertas de ciclos y de
  sin-PDF usan `contains` (frases con comas y paréntesis), la de reinicios `has`, como la de M4.
- Ni `az`, ni Key Vault, ni base real, ni SharePoint, ni Sigrid: los tests de PowerShell doblan `az`,
  `Invoke-RestMethod` e `Invoke-Kv`.

## F-092 · in_progress 2026-12-11 (spec con Fable; aprobada: «ok a todo, pero no recuperes lo que no se ha procesado, ya lo han hecho a mano»)

- Aprobada con D1 a, D5 a, D6 a, D7 (avisos solo al humano, nunca en el repo) y D9 a. Retirada la reparación (R20–R29, T1–T4, T22 y M2):
  no se recupera ni reprocesa nada de lo del 2026-12-11. Las anotaciones de abajo sobre «roto y por reparar» quedan como historia.
- **PARADA 2 (2026-12-12): OK con una corrección.** El humano: «ok a todo excepto que 1.8 debería casar con
  CI.8 o CI.08. CI es un capítulo esperado, no existe C nunca. […] siempre hay 2 dígitos (excepto alguna
  ocasión que puede ser 3 como CI.02A, o 1 porque se ignore el 0)». Cambia D1: «C1.8» se lee `CI.08`, no
  `CI.1.8`; se retira el paso «capítulo» (R5). Acepta el superviviente de `partida_conciliador.py:99`.
  Medido (datamart, obras 0672–0799): capítulo `CI.8` solo en la 0674 (1 hija) y la 0691 (14); la línea
  «C1.8» de la 0721 (14-oct) seguirá en blanco. Con la corrección revisada, se integra con este mismo OK.
- Implementer terminado (82cbd909, `init.sh` en verde, cobertura 100 % de 65 líneas); review pasada 1
  CHANGES_REQUESTED solo por estas MANUAL (C4). Detalle de cada una en `progress/spec_F-092.md`.
- MANUAL pendientes (ninguna la lanza un agente sin permiso expreso):
  - **T21 · M0 repetida (líder, solo lectura)**, tras desplegar sv3 y la siguiente ingesta, en la base
    `partes`:
    `SELECT r.obra_codigo, r.partida, r.sigrid_estado, count(*) AS lineas FROM parte_registros r JOIN parte_documents d ON d.id = r.document_id WHERE d.is_active AND r.partida_match_method = 'sin' AND COALESCE(r.partida, '') <> '' GROUP BY 1, 2, 3 ORDER BY 1, 2;`
    Esperado: de la 0721 solo desaparece «CT.2.8», si no está congelada («C1.8» sigue: es `CI.08` y la
    obra no tiene esa hoja); las registradas de la 0720 («CT. 1. 8», «CT.1.8», «CT. 1. 3», «CT 0 10»)
    siguen. Resultado en `progress/manual_F-092.md`.
  - **T24 · M3 (humano)**, desde `infra`: `. .\00_vars_partes.ps1` y
    `.\add_secrets_partes.ps1 -Solo GRAPH-KEY -SoloValidar`. Con el JSON bueno dice que vale; con el
    mismo texto sin comillas lo rechaza. No sube nada.
  - **T25 · M4 (humano)**, desde `infra`, con su correo (D7; nunca en el repo):
    `.\add_alertas_partes.ps1 -Correos "<su correo>"` (simulación, `what-if`) y después
    `.\add_alertas_partes.ps1 -Correos "<su correo>" -Aplicar`. Esperado: un grupo `ag-partes-avisos`
    y tres reglas; Azure manda un correo de alta. Vuelta atrás: `.\add_alertas_partes.ps1 -Quitar`.
  - **T26 · M5 (humano, cuando él decida; hora de poco uso, no de madrugada)**:
    `az postgres flexible-server restart -g rg-albaranes-dev -n psql-albaranes-rs9k2`. Después,
    `SHOW max_connections;` da 350, `SELECT datname, count(*) FROM pg_stat_activity WHERE datname IS NOT NULL GROUP BY 1 ORDER BY 2 DESC;`
    muestra sesiones de cada base y el portal abre una obra. Vuelta atrás:
    `az postgres flexible-server parameter set -g rg-albaranes-dev -s psql-albaranes-rs9k2 -n max_connections --value 50`
    y otro reinicio.
  - **T27 · M6 (humano)**, tras `.\redeploy_partes.ps1 -Solo sv2` y `-Solo sv3`: enviar al buzón una
    foto `.jpeg` y otra `.png` de un parte de la obra 0404. Esperado: entran las dos, se ven en el
    portal y «Abrir en SharePoint» abre cada imagen. Después, los partes a la papelera.

- Incidente del 2026-12-11: GRAPH-KEY sobrescrita a las 10:05; sv1 caído de 10:34 a 12:49. El humano
  restauró la versión de junio a las 12:46 y el líder refrescó la referencia y reinició sv1, sv3 y sv4
  con su permiso («arreglalo ya»). Entraron los 10 correos parados.
- Roto y por reparar: 13 partes sin PDF (límite 2026-12-25, purga del blob `input/`), 8 fotos de la
  0728 en la cola de fallidos (sus días entraron en otro PDF), parte 9b19671c (0726, fecha 2026-02-01)
  y el borrado de la línea 26190 (0702), que dio 500 por falta de conexiones.
- Sesame (F-077): primera lectura real correcta, 270 empleados en el índice, sin DNIs en los logs.

## F-092 · spec escrita (spec-author, 2026-12-11; copia `partes-wt-f092`, sin aprobar)

- Spec en `specs/F-092-entrada-de-partes-robusta/`; resumen para el líder en `progress/spec_F-092.md`.
- Enmendada el 2026-12-11 con las correcciones del humano: la partida se casa normalizando lo
  leído y la hoja (sustituye a la tolerancia `L`/`1`), y `.jpeg`, `.jpg` y `.png` se leen como un
  PDF, con prueba de la cadena sv1 → sv2 → sv3. 43 requisitos y 28 tareas.
- Decididas por el humano: D2 (MIME en sv2), D3 (foto archivada con su extensión) y D8 (servidor
  fijo en `Standard_B2s` y `max_connections` a 350; el parámetro lo lanza el líder y el reinicio
  lo decide el humano).
- Validadas con el humano (D1 corregida el 2026-12-12: «C1.8» es `CI.08`; ver arriba): D4 (herramienta de reparación sin
  reintento automático), D5 (secretos por la API REST del Key Vault), D6 (alertas de Azure
  Monitor sin tocar sv1), D7 (destinatarios) y D9 (una sola feature).
- Toca sv3, sv2 e `infra/`; sv1 solo gana un test; sv4 y sv5 no. Cruza la frontera: alertas nuevas
  en `rg-partes-dev` y un paso del humano sobre el servidor compartido; `azure-apps/partes.md` en T18.
- Manuales M0–M6 con sus comandos en `progress/spec_F-092.md`; M0 hecha y M4 con la primera parte
  hecha; M1 (reparación) antes del 2026-12-25.
- `bash harness/init.sh` completo en esta copia el 2026-12-11, en verde (código 0).

## F-090 · done 2026-12-11 (sin spec; propuesta en el chat, OK del humano: «completa el respaldo»)

- Decisión del humano («respeta los dias que se digan en sesame»): el respaldo solo lleva los días que
  marcan a la vez los calendarios de Sesame de Madrid, Sevilla y Tomares; ni el 24 ni el 31 de diciembre.
- Medido en producción el 2026-12-11 sobre esos cinco días: sin Sesame y sin registrar solo hay dos
  líneas, 26811 y 26812 (0678, 7-dic, 16 h). Son las que cambian.
- Implementer 2026-12-11: T1–T3 hechas. Hallazgo: el JSON NO estaba en git (`*.json` en el `.gitignore`
  de sv3; solo existía en la copia principal). Entra con una excepción en ese `.gitignore`. Informe en
  `progress/impl_F-090.md`. Campaña de mutación hecha: 2 de 2 muertos, 0 supervivientes.
- MANUAL (humano), pendientes:
  - **Ma**, tras fusionar y antes de desplegar, en la carpeta desde la que se despliega:
    `git ls-files --error-unmatch services/partes-persistencia/config/calendario_laboral.json` y
    `git grep -n 2026-12-07 -- services/partes-persistencia/config/calendario_laboral.json`.
  - **Mb**: desplegar sv3, `infra/redeploy_partes.ps1 -Solo sv3`.
  - **Mc**: ya no aplica. Las líneas 26811 y 26812 (0678, 7-dic) se registraron el 2026-12-11 a las
    11:43 con código de hora extra (HEOF). Medido ese día: no queda ninguna línea sin registrar en los
    cinco días, ni hay partes del 2025-12-31 ni del 2026-04-01 (observación O1 de la review).
- Review: APPROVED (pasada 2, f4dec1e). **Cerrada el 2026-12-11** con el OK del humano («ok a todo»).
- F-077: M4 lanzada por el humano el 2026-12-11 (sv3 `r20261211105930`, sv4 `r20261211110056`).

## F-089 · implementer 2026-12-09 (copia `partes-wt-f089`, rama `feature/F-089-juntar-lineas-tras-editar`)

- **Ciclo 2** (review pasada 2): C-3 arreglado (deshacer no deja sin partir la línea que restaura un
  snapshot con marcas: la extra automática juntada vuelve automática); invariante de deshacer en las
  nueve acciones (`test_f089_invariante_deshacer.py`, 39 tests; `registro_clase` con la tocada fuera
  de la junta, por R4). C-4 (partes antes que líneas), O7 (comentario), C-5 (informe con una sola
  Verificación). Design §7 con enmienda fechada; azure-apps `555ef44` (sin push).

- **Ciclo 1** (review pasada 1): C-1 arreglado (la entrada de junta guarda `horas`/`horas_orig` de la
  superviviente; deshacer la deja sin partir DESPUÉS del snapshot; test de invariante con snapshot
  de línea y de parte), C-2 (log sin `description`), O3 (`RepositorioFake` admite `juntas`/`actor`)
  y O5 (`FOR UPDATE` de las líneas antes de leer las juntas). Design §4/§7 con enmienda fechada;
  azure-apps `f0bd9a8` (sin push). Desviación 7 del informe corregida. Commits `e2ab9c3`…

- Hechas T1–T17 y T21 (un commit por tarea, `F-089 Tn: …`); `init.sh` en verde (cobertura 99,1 %
  de 431 líneas). azure-apps `partes.md` en commit aparte `838c2e1` (sin push). T18 (mutación) va
  en la pasada de campaña; T19–T20 (M1, M0) son del humano/líder. Informe en `progress/impl_F-089.md`.
- Desviaciones (justificadas en el informe): `Junta.clave` (identidad de R10); `get_registro_documento`
  en sv4 en vez de cambiar el retorno de `set_registro_partida`/`update_registro` (un test de F-024
  fija `is True`); relación de juntas ligadas cerrada transitivamente (R20, dos juntas encadenadas);
  la absorbida se normaliza «sin partir» después del snapshot de la acción; guardianes ajenos
  ajustados (F-037 claves, F-069 resumen, F-017 recuento de `_actor`, dos de F-042 de deshacer).

## F-089 · spec enmendada (spec-author, 2026-12-09)

- DA1–DA7 decididas por el humano («1ok») como se recomendaban; barrido quitado («quitalo»): M0
  del 2026-12-09 dio 0 grupos (231 líneas pendientes, 104 partes). M0 se repite tras desplegar
  (líder, solo lectura). Spec sin barrido, 21 tareas; resumen en `progress/spec_F-089.md`.

## F-089 · spec escrita (spec-author, 2026-12-09; copia `partes-wt-f089`, sin aprobar)

- Spec en `specs/F-089-juntar-lineas-tras-editar/`; resumen para el líder en `progress/spec_F-089.md`.
- Para validar con el humano: DA1–DA7 de design §10 (pendiente = `sigrid_estado` vacío; alcance
  por pedido; recálculo suelto tras partida/código/editar línea; borrado físico de la absorbida;
  barrido por mensaje al worker; junta unida al deshacer de su parte; sin deshacer en «+ Nuevo»).
- Cruza la frontera solo en lo documental: `azure-apps/partes.md` (T19).

## F-086 · implementer 2026-12-07 (copia `partes-wt-f086`, rama `feature/F-086-tipo-coherente-con-el-codigo`)

- Hechas T1–T11 (un commit por tarea, `F-086 Tn: …`); informe en `progress/impl_F-086.md`.
  T12 (mutación, pasada de campaña) y T13 (M1–M4, humano/líder) abiertas; T14, `init.sh` en verde.
- Desviaciones, justificadas en el informe: `ResultadoCorreccion` gana `documentos` (respaldo del
  recálculo para una línea sin recurso o fecha, como el `PATCH` de F-085); dos guardianes de fuente
  ajenos fijaban el texto que R19 cambia y se ajustan (F-022 R8: la petición de `#aprobar-todo`;
  F-064 R22/R23: la huella de `conjuntoAprobacion`, que §6 de `design.md` no listaba).
- `azure-apps/partes.md` no se toca (design §9: no cruza la frontera).

## F-057 · done 2026-12-02 (OK del humano: «ok a todo»; reviewer APPROVED en a3a6295, pasada 1 sobre 8f16f42; copia `partes-wt-f057`; desplegada el 2026-12-03, sv4 `r20261203175557`; M2 en verde el 2026-12-04)

- M2 (T10), líder, 2026-12-04, con permiso del humano («puedes hacer tu m2»), en el portal
  desplegado y la obra 0404: dos partes en la misma celda (alta manual de dos días y cambio de
  fecha del segundo); cambiar solo la línea de uno deja las filas del otro en espera, con el mismo
  pedido y el mismo terminado en los dos; «Deshacer» igual (`de_la_celda` con el otro). Partes a la
  papelera; nada en Sigrid. `progress/manual_F-057.md`.

- Revisión: `progress/review_F-057.md`, sin cambios requeridos. `ARNES_SIN_CACHE=1 bash harness/init.sh`
  del reviewer: exit 0; sv4 4297 passed, 1 skipped; cobertura 100 % de 8 líneas cambiadas.
- **M1 (T1, líder, solo lectura, 2026-11-30)**: 0 celdas con varios partes hoy en la base `partes`
  (consulta de `design.md` §7). El arreglo vale para las que vengan; no hay caso real que repasar.
- **Mutación (T9, informativa)**: 6 generados, 3 evaluados (uno por línea), 3 muertos, 0 supervivientes,
  0 timeouts (`progress/mutacion_F-057.md`).
- **Cierre (líder, 2026-12-02)**: el humano contestó «ok a todo» al mensaje que enseñaba la spec de
  F-088 y recordaba que F-057 seguía esperando su OK; el líder lo toma como el OK a F-057 y se lo dice.
- **Pendiente del humano**: T10 = M2 tras desplegar sv4 (`.\redeploy_partes.ps1 -Solo sv4`), en la obra
  0404, con la consulta de solo lectura de `design.md` §7 («M2») y de `tasks.md` T10.
- Observación O1 del reviewer (39 avisos de ruff en el test nuevo, mismo patrón que F-069): deuda, no puerta.

## F-057 · implementer 2026-11-30 (copia `partes-wt-f057`, rama `feature/F-057-pedido-celda-todos-los-partes`)

- Hechas T2–T8 y T11 (un commit por tarea, `F-057 Tn: …`); informe en `progress/impl_F-057.md`.
- T1: `dev` (29e8a3f) sigue integrado en la rama, sin nada nuevo que integrar; queda abierta solo por
  M1 (líder, solo lectura). T9 (mutación, pasada de campaña) y T10 (M2, humano tras desplegar sv4) abiertas.
- Sin desviaciones de diseño. Tests de T4/T6 que ya pasaban antes del código: además de los tres
  de caracterización que la spec declara (E10, R8, R10), los «sin pedido» por naturaleza (R4 papelera,
  R5 cola caída, R6 por POST, R14 otra acción); los discriminantes de cada R están en el informe.
- `azure-apps/partes.md` no cambia (l. 128 y 499 ya dicen «en los partes de la celda»).

## F-057 · spec revisada 2026-11-30 (spec-author; copia `partes-wt-f057`, rama integrada con `dev` en 45a96db)

- Veredicto: **VIGENTE, solo retoques** (`progress/spec_F-057.md`). El hueco sigue (reproducido con un
  test desechable: `d-y2` de la misma celda queda sin pedido al guardar y al deshacer).
- `documentos_de_los_dias` (F-052) evaluada y descartada: mete los partes con solo incidencias del día,
  que F-049 deja fuera (`test_f049_e12a_r39`). DA1–DA5 siguen en (a); ninguna reabierta.
- Retoques: líneas de hoy, formato (rigor, Frontera, tabla de Decisiones), choque F-060 ⇒ F-081,
  ejemplo E10, T9 informativa. Sin preguntas bloqueantes para el humano.

## F-088 · done 2026-12-03 (OK del humano: «ok a la feature»; reviewer APPROVED en 0cb2bbd, pasada 2, y evidencias en 754411c; copia `partes-wt-f088`; desplegada el 2026-12-03, sv5 y sv4 `r20261203175557`)

- Despliegue (humano, 2026-12-03): `redeploy_partes.ps1 -Solo sv5,sv4`. Comprobado por el líder
  el 2026-12-04: las dos revisiones activas, 100 % del tráfico, `Healthy`; en Log Analytics, cero
  `Traceback`/`ERROR`/`CRITICAL`, `Uvicorn running` en las dos y `CABLEADO` en sv4.
- M1–M3 (T12–T13), 2026-12-04, con permiso del humano («push hecho haz las pruebas»): las pasó el
  implementer en local y modo pruebas (obra 0404, `PRUEBA-IA`), `progress/manual_F-088.md`. M1 OK
  salvo el último texto: reaprobar L2 da 422 «ya registrada(s)» en el portal (no llega a sv5), no
  «ya estaban registradas»; no duplica. M2 OK. M3 OK: el líder comprobó después, solo lectura, que en
  Sigrid no queda nada de 417410–417412 ni del parte 2888598 y que siguen las 7 `PRUEBA-IA` antiguas
  (el `= 0` de §7 no se da por ellas); 26110–26112 `borrado_sigrid` y el documento en la papelera.
  Abierto (humano): corregir o no el texto esperado de §7 M1.

- Cierre (líder, 2026-12-03): el OK a la feature acepta también el superviviente 2701 como falso
  (T11 marcada). T12–T13 (M1–M3) siguen abiertas: necesitan permiso expreso del humano.
- Automejoras: el humano pidió «dejar la petición a arnes base». Anotadas como reincidencias en
  `arnes-base`: `ENCARGO_pendiente_falsos_supervivientes_con_cache_previa.md` y
  `ENCARGO_pendiente_dobles_de_respuesta_con_la_forma_serializada.md`. No se aplican en `partes`.

- Revisión: pasada 1 CHANGES_REQUESTED (67d8349: la suma de R22 no contaba las horas nuevas con la
  forma real de `asdict(Conflicto)`; faltaba test de «Añadir» en el modal de resultado); ciclo 1 del
  implementer; pasada 2 APPROVED (a9cd837); pasada de evidencias APPROVED (754411c, 293cd38).
- T11 (líder): dos campañas de mutación. La 1 (c839564): 23 evaluados, 19 muertos, 4 supervivientes
  en `web/app.py` (2678, 2684, 3529 reales, cubiertos en el ciclo 1; 2682 falso). La 2 (f6a92ca,
  mismo código que 0cb2bbd): 22 muertos y 1 superviviente, el 2701, que la campaña 1 dio por muerto
  y a mano tumba 8 tests. Es un falso superviviente intermitente de la campaña paralela, con causa
  sin averiguar; análisis en `progress/mutacion_F-088.md`. Aceptada por el humano en el cierre.
- Pendiente del humano: permiso para T12–T13 (M1–M3 en modo pruebas, obra
  0404); push de `azure-apps` (608e799); despliegue sv5 primero y sv4 después.
- Automejoras propuestas por el reviewer, sin aplicar: revalidar todo no muerto antes de contarlo y
  guardar su evidencia (`harness/mutacion.py`, genérica: iría también a `arnes-base`); en C4, que los
  fixtures que imitan la respuesta de otro servicio salgan de su modelo; en C4 bis, reproducir a mano
  un superviviente que otra campaña dio por muerto.

## F-088 · implementer (2026-12-02; copia `partes-wt-f088`)

- Hechas T1–T10 y T14 (un commit por tarea). Abiertas: T11 (mutación, líder), T12–T13 (M1–M3 en
  modo pruebas, con permiso expreso del humano). Informe: `progress/impl_F-088.md`.
- azure-apps `partes.md`: commit aparte 608e799, **sin push** (antes del push: `pull` y después `push`).
- Desviaciones (justificadas en el informe): radios con `value` = clave (R21) y `data-op`;
  `anadir_claves` solo en el payload a sv5 si hay alguna (F-022 R33); texto propio del 422 de añadir.
- Tests existentes enmendados además de los tres de la spec: `test_f002_publisher` r12 (texto de R20),
  el plano exacto de `test_f022_r22_agregar_ejecucion_todos_bien` (`anadidas`) y el espía de
  `test_f060_pipeline_mover` (`anadir_claves`).
- Ciclo 1 (2026-12-03, commits C1-1…C1-5): R22 suma `nuevas[]` (asdict de sv5 sin `nueva_can`),
  test de «Añadir» en el modal de resultado, `esc` (obs. 1), design §5/§7 y R4 enmendados,
  `ok is False` en los tres 422 de añadir. `init.sh` exit 0. Estado sigue `in_review`.

## F-088 · spec escrita (spec-author, 2026-12-02; copia `partes-wt-f088`, sin aprobar)

- `specs/F-088-anadir-linea-en-conflicto/` (requirements 143/150, design 226/250, tasks T0–T14).
  Resumen, hallazgos y preguntas: `progress/spec_F-088.md`.
- Propuesta: tercera opción «Añadir» por conflicto (sv5 escribe la nueva sin tocar la de Sigrid;
  viaja como `anadir_claves`, solo HTTP síncrono); «Pisar» por defecto; «Pisar» y «No registrar»
  sin cambios. sv4 y sv5; ningún gemelo; cruza la frontera (`azure-apps/partes.md`, contrato sv4 → sv5).
- Decisiones abiertas para el humano: D1–D7 (`design.md` §11), todas recomendadas en (a). La de
  más peso: D1 (si «añadir» se abre también a la línea enlazada). Antes de enseñarla, el líder pasa
  M0 (`design.md` §7, solo lectura en `partes`).

## Despliegue F-080 + F-089 · 2026-12-10 (humano; verificado por el líder)

- sv3 y sv4 `r20261210121455`, sanas. Esquema inicializado en las dos; sv4 con 100 % del tráfico; sv3
  ingirió 10 partes por correo tras desplegar, sin errores en Log Analytics.
- M0 de F-089 (solo lectura): 0 grupos pendientes por juntar.
- M1 de F-089 (líder, a petición del humano; obra 0404, recurso de pruebas, 14-dic, sin aprobar): el cambio
  de partida (undo 538) provoca la junta 539, una línea de 8 h; «Deshacer» separa en dos de 4 h con los mismos
  ids y el recálculo `deshacer_edicion` no vuelve a juntar. Sin errores en sv3. Parte 1c33b9e5 en la papelera.

## F-089 · done 2026-12-10 (OK del humano: «ok»; copia `partes-wt-f089`; sin desplegar: sv3 y sv4)

- Mergeada en `dev` con `--no-ff`. Falta que el humano despliegue sv3 y después sv4 (el sv3 lleva
  también F-080). Tras desplegar: M1 (humano, portal, obra 0404, sin aprobar) y M0 (líder, solo lectura).
- Siguiente: F-081 (decisiones D2 y D9-D14 pendientes del humano; integrar `dev` en su rama).

## F-089 · human_review 2026-12-10 (líder): pasada 3 APPROVED (a4a8d2f); campaña 100 mutantes, 82
muertos, 16 supervivientes (9 huecos cerrados con tests en 258c8ee, 7 equivalentes), 2 timeouts por bucle;
evidencias APPROVED (ded54af). init.sh en verde sobre 258c8ee. PARADA 2: espera el OK del humano.

## F-089 · in_review 2026-12-10 (líder): ciclo 2 hecho (C-3, C-4, C-5, O7; 1a16f76..7cfc5dd; azure-apps
555ef44 sin push). init.sh del implementer en verde sobre dd50522. Pasada 3 (la última: otro
CHANGES_REQUESTED ⇒ `blocked`).

## F-089 · in_progress, ciclo 2 (ÚLTIMO; líder): pasada 2 CHANGES_REQUESTED (87f5f91): C-3 deshacer una
`celda_edit` deja manual una extra automática juntada (9 h en vez de 7, reproducido), C-4 orden de bloqueo
de O5 contra F-061, C-5 informe contradictorio. El invariante de deshacer se extiende a las 9 acciones de
`undo_log`. Un tercer CHANGES_REQUESTED ⇒ `blocked`.

## F-089 · in_review 2026-12-09 (líder): ciclo 1 hecho (C-1, C-2, O3, O5; hasta 2c9e74b; azure-apps
f0bd9a8 sin push). El último init.sh del implementer tuvo 1 KO ajeno en la raíz (`test_f059_r9`,
timeout bajo carga; solo, en verde): lo repite el reviewer. Pasada 2.

## F-089 · in_progress, ciclo 1 (líder): pasada 1 CHANGES_REQUESTED (`progress/review_F-089.md`):
C-1 deshacer pierde horas de una superviviente partida (reproducido), C-2 log con el nombre del
trabajador. Se piden también O3 (doble de `escribir_pasada`) y O5 (bloqueo en `_separar_juntas`).
El arreglo de C-1 puede añadir `horas_orig` a la entrada de junta: detalle técnico dentro de D4,
sin consulta al humano. Pasada 2: incremental desde 61129cd salvo `undo_last` y `_separar_una`.

## F-089 · in_review 2026-12-09 (líder): implementer terminado en 8fac68e (T1–T17, T21; init.sh en
verde, cobertura 99,1 % de 431 líneas; azure-apps 838c2e1 sin push). Reviewer pasada 1, `critico`, `xhigh`.

## F-089 · in_progress 2026-12-09 (líder)

- Spec aprobada por el humano el 2026-12-09: DA1–DA7 como se recomendaban («1ok») y barrido
  quitado («quitalo»; M0 del líder ese día: 0 grupos a juntar en 231 líneas pendientes de 104
  partes). M0 se repite tras desplegar. Implementer lanzado (`critico`, esfuerzo `high`).

## F-080 · done 2026-12-09 (OK del humano: «ok f80»; copia `partes-wt-f080`; sin desplegar: sv3)

- Mergeada en `dev` con `--no-ff`. Falta que el humano despliegue sv3. O2 queda como está.
- Lo que F-080 no cubre (juntar tras editar en el portal y en los partes ya guardados) lo
  pidió el humano el 2026-12-09 («el 2 deberia hacerse ya»): es F-089.

## F-080 · human_review 2026-12-08 (líder): reviewer APPROVED en la pasada 3 (b19f4fd). Mutación
informativa: 19 evaluados, 11 muertos, 8 supervivientes: 1 real (nombre que recibe `casar`) cerrado con un
test en 2942ade; 6 equivalentes (2 condicionados a horas de 2 decimales) y 1 inocuo (`progress/mutacion_F-080.md`).
O2 pendiente del humano (recomendado: dejarlo). Falta: OK del humano; después desplegar sv3.

## F-080 · in_review 2026-12-08 (líder): ciclo 2 hecho (8bb4df3 O7, f7e5d70 Evidencias). Reviewer pasada 3,
incremental desde 2976d41.

## F-080 · in_progress 2026-12-08, ciclo 2 (líder): pasada 2 CHANGES_REQUESTED solo por documentación
(falta «Evidencias» en `impl_F-080.md` y una etiqueta sv3/sv4 mal puesta); el código, dado por bueno. Se añade
O7 (una línea del paso nuevo en `docs/ARCHITECTURE.md`). O6 corregido aquí (cabecera).

## F-080 · in_review 2026-12-08 (líder): ciclo 1 hecho (734cf68, b4e91ba: O1 y O3), init.sh en verde.
Reviewer pasada 2 (nivel `estandar`).

## F-080 · in_progress 2026-12-08, sube a `estandar` (líder)

- La pasada única `express` dio CHANGES_REQUESTED (`progress/review_F-080.md`) solo por la PUERTA TAMAÑO:
  `impl_F-080.md` 86 líneas > 40. El código, correcto. Por la regla del carril («un CHANGES_REQUESTED en esa
  pasada saca la feature del carril: sube de nivel»), F-080 pasa a `estandar` (tope de impl 220; fase RED ya
  hecha; mutación informativa tras el APPROVED). Ciclo 1 del implementer: O1 (calcular antes de mutar) y O3
  (`_norm_cod` privado) del reviewer; O2 queda para el humano.

## F-080 · human_review 2026-12-08 (líder): implementer terminado (799faa2), `progress/impl_F-080.md`;
init.sh en verde, carril 3/3 ficheros y 115/150 líneas, cobertura 96,2 %. Reviewer en pasada única (express).

## F-080 · in_progress 2026-12-08 (express; PARADA 1 aprobada por el humano: «ok f80»; copia `partes-wt-f080`)

- Alcance decidido por el humano: solo se junta con la MISMA partida (casada igual o la misma leída); dos
  partidas leídas distintas son dos líneas aunque queden sin partida. El caso Porsan no se junta.
- Diseño A de `progress/explore_F-080.md` (juntar en memoria antes de guardar, con `casar` extraído del
  conciliador). Lanzado el implementer.

## F-086 · done 2026-12-07 (OK del humano: «ok»; reviewer APPROVED pasada 1; copia `partes-wt-f086`; desplegada el 2026-12-07, sv4 `r20261207210452`)

- Despliegue (humano, 2026-12-07): `redeploy_partes.ps1 -Solo sv4`. Comprobado por el líder el 2026-12-08:
  revisión activa, 100 % del tráfico, `Healthy`; en Log Analytics, cero `Traceback`/`ERROR`/`CRITICAL`,
  `Uvicorn running` y `CABLEADO`; ningún `[clase]` todavía (M0 daba 0 incoherentes).

- Pendiente del humano: desplegar sv4 (`.\redeploy_partes.ps1 -Solo sv4`) y permiso para M1–M4
  (`design.md` §8; M1 hace un `UPDATE` en la base, M4 escribe en Sigrid en modo pruebas). O1 del reviewer:
  en M2 poner 0 h antes de elegir la incidencia.

## F-086 · human_review 2026-12-07 (líder): reviewer APPROVED en pasada 1 (`progress/review_F-086.md`, sin
cambios requeridos, O1–O6). Mutación T12 (informativa): 20 evaluados, 17 muertos, 3 supervivientes: 9 real
(línea convertible sin recurso) cerrado con un test en 57ea2df, 15 equivalente, 13 inocuo
(`progress/mutacion_F-086.md`). Capa e2e N/A. Falta: OK del humano; después despliegue de sv4 y M1–M4.

## F-086 · in_review 2026-12-07 (líder): implementer terminado (T1–T11, T14; 0c315c2), `progress/impl_F-086.md`;
init.sh en verde (sv4 4461 passed, cobertura 100 % de 115 líneas). Lanzado el reviewer principal.

## F-086 · in_progress 2026-12-07 (spec aprobada por el humano: «f86», D1–D9 como se recomendaba)

- Spec puesta al día con `dev` 3e90fcf (F-057, F-088) por el spec-author: vigente, solo retoques.
- M0 (líder, solo lectura, 2026-12-07) sobre activas: (1) CI* en línea de horas 0; (2) incidencia con
  código de horas 0; (3) CI* de otra letra 0; (4) `borrado_sigrid` 23. Hoy no hay ninguna incoherente:
  la parte A vale para las que vengan.
- Pregunta al humano sin contestar: en qué estado estaba la línea que «Aprobar seleccionadas» no reaprobó.
- Lanzado el implementer (copia `partes-wt-f086`).

## F-086 · spec escrita (spec-author, 2026-11-30; copia `partes-wt-f086`, sin aprobar)

- Spec en `specs/F-086-tipo-coherente-con-el-codigo/`; resumen, hallazgos y preguntas en
  `progress/spec_F-086.md`. Solo sv4; rigor `estandar` (D8); no cruza la frontera.
- Decisiones abiertas para el humano: D1–D9 de `design.md` §10 (sobre todo D1 corrección sola al
  cargar la vista, D2 qué casos se corrigen solos, D4 qué reaprueba «Aprobar seleccionadas» y D7
  partir). M0 (líder, solo lectura) va antes de T1.
- **Puesta al día 2026-12-07** (merge de `dev` 3e90fcf, sin conflictos): VIGENTE con retoques de
  números de línea y de relación con F-057/F-088; ninguna decisión cambia. Detalle al principio de
  `progress/spec_F-086.md`.

## F-085 · done 2026-11-28 (OK del humano: «ok»; reviewer principal APPROVED en 05e25f6, evidencias APPROVED en aef7024; copia `partes-wt-f085`; **sin desplegar**: antes M1 y M2 en modo pruebas)

- **Cierre (líder, 2026-11-28)**: mutación 172 mutantes, muestra 100: 95 muertos, 5 supervivientes, 0 timeouts.
  Los 5 supervivientes son equivalentes (`progress/equivalentes_F-085.py`, «5/5 equivalentes demostrados»,
  exit 0) y quedan **aceptados por el humano el 2026-11-28** con su «ok» a la PARADA 2, que los listaba uno
  a uno y pedía su decisión. Cobertura de lo cambiado 100 % (220/220). `init.sh` exit 0 a la primera y sin
  caché (reviewer de evidencias).
- Pendiente del humano: M1 y M2 (local, modo pruebas) antes de desplegar; desplegar sv3, sv4 y sv5;
  encender `MOVER_INICIO` (sv5 y luego sv4) y entonces M5. A mirar en M1: el aviso D16 nombra las líneas
  por id; `manual` también lo ponen el alta a mano y el clon de celda (D8).
- El push de `azure-apps` del 2026-11-27 18:21 (`origin/main` = 60d7f70) lo hizo el humano (2026-11-28: «si fue mio»).
- **Despliegue del 2026-11-28 (humano)**: push de `dev` hecho; sv3 `r20261128121243`, sv5 `r20261128121503`, sv4
  `r20261128121721`, las tres `Running`. `MOVER_INICIO` sin definir (apagado). M1 y M2 de F-085 (local, modo
  pruebas) no se pasaron antes: siguen pendientes.
- Automejoras propuestas, sin aplicar: C4, un requisito de selección múltiple no queda demostrado solo con
  la cola apagada; `test_f047_r23` debería contar `var x = function`; RM5, la muestra del reviewer con el
  mutante de `generar_mutantes` y banco propio.
- Feature aparte sin dar de alta (D13): guardar las horas al salir del campo, una entrada de deshacer por edición.
- **M1 y M2 hechas el 2026-11-28 por el implementer** (humano: «haz tu las pruebas»; local, modo pruebas, obra 0404;
  `progress/manual_F-085.md`). M1 en verde salvo dos pasos que exigen sv3 y la cola y quedan para el portal de
  producción: la extra automática desaparece tras el recálculo (y vuelve al deshacer) y el aviso D16. M2 en verde
  con el orden corregido: la secuencia de design §8 M2 (dar de alta V los días 2–4 y aprobar primero el 3) no da
  «inicio + CIZ hermano», porque con el 2 ya en el portal el 3 es `fin` (F-060); hay que dar de alta cada día justo
  antes de aprobarlo. Limpieza comprobada por el líder con lecturas: en Sigrid no queda nada de la prueba (parte
  2882718 borrado, `MAX(hmores.ide)` = 416616) y los 9 partes de prueba están en la papelera. Quedan en `undo_log`
  de producción las entradas 425 y 426 de la prueba sin deshacer (son las más recientes): pendiente de que el
  humano decida si se marcan. T15 `[x]`; T17 sigue abierta por esos dos pasos de M1.

### F-085 · implementer (2026-11-27; copia `partes-wt-f085`, rama `feature/F-085-codigo-de-incidencia-convierte-la-linea`)

- Hechas T1–T8 y T10–T13 (un commit por tarea, `F-085 Tn: …`). T9 y T14 (mutación) son del
  líder en la pasada de campaña; T15–T17 son manuales (humano). T18: `init.sh` (ver informe).
- azure-apps (`partes.md`), dos commits aparte y **sin push**: `761c28e` (parte A) y `60d7f70`
  (parte B). Antes del push del humano: `git -C <azure-apps> pull` y después `push`.
- `MOVER_INICIO` nace **apagado** en sv4 y en sv5 (D12). La parte B no hace nada sin él.
- **Desviaciones de la spec (justificadas)**:
  1. `set_registro_hora(..., incidencias=tabla)` en vez de `clase: ClaseNueva`: la clase se
     calcula DENTRO de la transacción con el estado leído de la línea (sin carrera entre leer y
     escribir); `decidir` sigue siendo la función pura de `conversion_clase.py`.
  2. Devuelve `False` (no `None`) si la línea no existe: lo exige el test de F-066 `is False`.
  3. La conversión a incidencia pone también `extra_auto = False` (si no, sv3 borraría la línea
     convertida como si fuera una extra automática suya); deshacer lo restaura (`_REG_UNDO_MARCAS`).
  4. Tests ajenos enmendados con su porqué: `test_f066_set_registro_hora` r14 y r18,
     `test_f017_punto_unico` (25 `_actor(request)`, uno nuevo por el recálculo), `test_f037_revert`
     r9 (la clave `hora_match_method` nueva de `fetch_registros_para_recurso`).
  5. **Limitación aceptada (D16, humano 2026-11-27: «,1 b»)**: con la cola, una selección de
     varias líneas de un MISMO parte se cambia de una en una. Tras la primera, las demás dan el
     409 de F-043 sin tocarse. El portal avisa de cuáles no se guardaron y recarga si alguna se
     guardó (`avisoNoGuardadas`, ciclo 1). R8, R13 y design §2 están enmendados por el líder.
- **Verificaciones MANUAL (humano)**, design §8. Lectura S = la de F-083 §8 (`Invoke-RestMethod …
  /api/sql/read`, `$KEY` del Key Vault); lectura P = `psql -X -v ON_ERROR_STOP=1 -c "<sql>"
  "host=<servidor> dbname=partes user=<usuario> sslmode=require"`. Las M1–M3 van en LOCAL y en modo
  pruebas: `OBRA_PRUEBAS_FORZAR=true`, obra 0404, marca `PRUEBA-IA`, y `/health` de sv5 con
  `modo_pruebas: True` (si no, **PARA**). Limpieza al acabar con `prueba_escritura_sigrid.py`, como
  en F-062 §9.
  - **M1 (parte A)**: una línea de 10 h (8 + extra automática de 2). Elegir CIA ⇒ la página se
    recarga, Tipo «AT · …», sin horas y, tras el recálculo, sin la extra. Deshacer ⇒ todo como
    antes (la extra vuelve tras el recálculo). Otra vez CIA y aprobar ⇒ S:
    `SELECT h.ide, h.fec, a.cod, h.can, h.synckey FROM hmores h LEFT JOIN auxhor a ON a.ide =
    h.horide WHERE h.synckey = 'partes:<id>'` da CIA con `can` 0. Elegir CIZ ⇒ 400 «El fin de incidencia
    (CIZ) lo pone el sistema…». En otra incidencia, elegir HLxx ⇒ Ordinaria con las horas vacías.
    **D16**: con sv3 y la cola funcionando, en el detalle de UN parte seleccionar 3 líneas de horas
    y elegir CIH en una de ellas ⇒ sale un aviso «2 de 3 línea(s) no se han guardado: - El parte
    se está recalculando (extras): espera a que termine. (líneas <id>, <id>)». Al aceptarlo la
    página se recarga con una línea en H y las otras dos como estaban. Cuando sv3 termina, repetir
    con las dos que quedan da el mismo aviso para una de ellas; se acaba de una en una.
  - **M2 (parte B, `MOVER_INICIO=true` y `MOVER_CIZ=true` en sv5 y en sv4)**: V los días 2–4.
    Aprobar el 3 (CIV y CIZ hermano), luego el 4 (el CIZ pasa al 4) y luego el 2 ⇒ S: CIV el 02
    con `partes:<id2>`, nada con `partes:<id3>` y el CIZ el 04. En el portal, el 3 queda
    `omitido · inicio_movido: el inicio de la incidencia (CIV, linea <ide>) paso al dia
    2026-..-02: este dia es intermedio`. Poner V el 1 y aprobarlo ⇒ CIV el 01 y el 2 `omitido`.
  - **M3 (parte B, opcional, solo con autorización de la edición a mano)**: V 1–3 y aprobar el 3.
    El humano cambia a mano en Sigrid el CIZ de pruebas a CIV. Aprobar el 1 ⇒ `INSERT` del CIV
    del 01, sin mover, y en la consola de sv5 `racha_inicio_no_movido registro_id=<id1> ide=<ide>`.
  - **M5 (producción, solo lectura, tras encender B)**: la consulta S de design §8 M5 con `?` = el
    máximo `ide` de `hmores` al encender ⇒ **ningún par** de CI* de la misma racha en días seguidos.
  - M4 (reparación del 0678, D15) queda **fuera**: ningún agente escribe en producción ni en Sigrid.

## F-085 · spec escrita (spec-author, 2026-11-27; copia `partes-wt-f085`, sin aprobar)

- Spec en `specs/F-085-codigo-de-incidencia-convierte-la-linea/`; resumen y hallazgos en
  `progress/spec_F-085.md`. Rigor `critico` (disparador 2).
- Decisiones abiertas para el humano: D1–D15 de `design.md` §12 (sobre todo D1 partir en dos, D9
  qué CI* se mueve, D12 `MOVER_INICIO`, D13 guardado por paso del campo de horas fuera, D14
  enmendar F-081 R3, D15 reparación del 0678). M0 (líder, solo lectura) va antes de T1.

## F-082 · done 2026-11-26 (OK del humano: «ok»; reviewer APPROVED pasada 2, SHA 5a897d3; copia `partes-wt-f082`; **desplegada el 2026-11-26**, sv4 `r20261126182437`, arranque sin errores en Log Analytics; faltan las MANUAL de abajo, que hace el humano)

- T1 (2f033d9): tests en rojo `services/partes-front/tests/test_f082_sin_partida.py` (fase RED, 8 en rojo).
- T2 (55a892c): fila fija «— Sin partida —» en `buildPartidaPicker` (app.js) y celda
  `cell-partida` de obra/parte/trabajador: sin partida + método `manual` ⇒ «sin partida»
  con etiqueta «manual», sin ⚠. Sin cambios de backend. Sin desviaciones de la PARADA 1.
- Informe: `progress/impl_F-082.md`.
- **Verificaciones MANUAL (humano)**, en el portal tras desplegar sv4 (o en local), con
  **Ctrl+F5** antes de empezar para recargar `app.js`; en una obra con líneas sin registrar:
  1. **Detalle de obra** (`/obras/<obra>`) ⇒ ✎ de la celda «Partida» de una línea ⇒ la primera
     fila del desplegable es «— Sin partida —»; elegirla ⇒ la página recarga y la celda dice
     «sin partida» con la etiqueta «manual», sin ⚠. Repetirlo en el detalle de parte (`/partes/<id>`) y de trabajador (`/trabajadores/<clave>`).
  2. **Misma página**, marcar varias líneas de la misma obra ⇒ barra de selección «Editar
     partida» ⇒ sale «— Sin partida —» arriba; elegirla ⇒ todas quedan «sin partida · manual».
  3. **Detalle de una obra sin presupuesto** ⇒ ✎ de una línea ⇒ el panel ofrece «— Sin partida —»
     y debajo «Esta obra no tiene partidas»; elegirla ⇒ «sin partida · manual».
  4. Tras el paso 1, **Deshacer** ⇒ la línea vuelve a su partida (o a su aviso ⚠) de antes.

## F-084 · done 2026-11-27 (OK del humano: «ok»; reviewer principal APPROVED en 986f868, evidencias APPROVED en 34a5dbb; copia `partes-wt-f084`; **sin desplegar**: faltan sv3 y sv4, y después M1–M3)

- **Cierre (líder, 2026-11-27)**: mutación 198 mutantes, muestra 100: 93 muertos, 7 supervivientes, 0 timeouts.
  Los 7 supervivientes son equivalentes (`progress/equivalentes_F-084.py`, «7/7 equivalentes demostrados»,
  exit 0) y quedan **aceptados por el humano el 2026-11-27** con su «ok» a la PARADA 2, que los listaba uno
  a uno y pedía su decisión. Cobertura de lo cambiado 100 % (303/303). `init.sh` exit 0 (reviewer de evidencias).
- Riesgos aceptados (observaciones del reviewer): misma persona casada en un parte y sin casar en otro ⇒
  recuperar no detecta el choque; dos líneas sin trabajador ⇒ 409 falso (lado seguro).
- Automejoras propuestas, sin aplicar: `--incremental` debería conservar los análisis rellenos; un test que
  mata un mutante solo lleva `rN` si afirma ese requisito; pedir `ARNES_SIN_CACHE=1` al reviewer para C1.

- T1–T9 y T12 hechas (commits `F-084 T1`…`T9`; azure-apps `e09fd49`, sin push). T10 (mutación)
  y T11 (manual) quedan para el líder y el humano. Informe: `progress/impl_F-084.md`.
- Decisiones menores (detalle en el informe): agrupar por el primer motivo; `recuperar_parte`
  devuelve None si no existe (404); fecha vacía = sin cambio; «Ver PDF» solo con visor, como Conciliar.
- **Verificaciones MANUAL (humano)**, design §12, tras desplegar sv3 y sv4 (en el portal, **Ctrl+F5**
  antes de empezar para recargar `app.js`):
  1. **M1** (solo lectura, base `partes`):
     `SELECT column_name FROM information_schema.columns WHERE table_name = 'parte_documents' AND column_name LIKE 'sustituido%';`
     ⇒ **2 filas**: `sustituido_por_id` y `sustituido_at_utc` (las añade el DDL de arranque).
  2. **M2** (portal, solo lectura): abrir `/problemas` ⇒ el parte `5c1a9b04` sale en «Sustituido por
     otra página del mismo correo» con `89f17181` de sustituto (enlace «ver» a `/partes/89f17181…`);
     y el número del enlace «Problemas» de la navegación = `total` de `GET /api/problemas/resumen`.
  3. **M3** (portal, **escribe**: solo con el OK expreso del humano para esta acción): en `/problemas`,
     «Recuperar» `5c1a9b04` con fecha `25/11/2026` ⇒ si ya hay otro parte activo del 25/11 de esa obra
     con los mismos trabajadores (el reenvío), 409 con el texto «Corrige la fecha o descarta antes el
     otro parte» y ese parte nombrado; entonces «Descartar» `5c1a9b04` ⇒ vuelve a `/problemas` con
     «Parte movido a la papelera», deja de salir allí y en el contador, y aparece en `/papelera`.
     Sin choque, la recuperación da «Parte recuperado» y el parte sale en `/partes` con fecha 25/11;
     «Deshacer» («Recuperar parte») lo devuelve a inactivo con su fecha anterior.
  Resultado, en `progress/manual_F-084.md` (T11).

### F-084 · spec_ready 2026-11-26 (spec-author; copia `partes-wt-f084`)

- Spec escrita: `specs/F-084-partes-con-problemas/` (rama `feature/F-084-partes-con-problemas`).
  Resumen, decisiones y preguntas al líder en `progress/spec_F-084.md`.
- Decisiones abiertas para el humano: D1–D10 (recomendado (a) en todas: sv3 deja rastro en
  dos columnas nuevas y sigue sustituyendo igual; pestaña `/problemas` en sv4 con contador;
  «Recuperar» nuevo con 409 ante choque; retroactivo; poison de sv2/sv3 y sustitución de
  partes congelados, fuera). Rigor `critico` propuesto (D9).
- Preguntas de datos para el líder: retirados de F-061 entre los 112 inactivos y sustituidos
  aprobados o con líneas en Sigrid.

## F-083 · done 2026-11-25 (OK del humano: «1 hazlo»; copia `partes-wt-f083`)

- T1–T5 hechas y commiteadas (T1 9a73523, T2 c43d3be, T3 6fc7ccc, T5 10681ce; T4 al cerrar);
  `azure-apps` 5078dc0 en `main`, **sin push**.
- **Desviación justificada (T2, R22)**: además de los dos subcasos que nombra R22, se enmienda
  el gemelo de pipeline del mismo subcaso en `test_f062_ciz_mismo_dia.py`,
  `test_f062_r11_lo_que_no_es_ciz_posterior_no_lo_impide[fila1]` (un CIV posterior del tramo,
  mismo fichero, mismo comentario `# F-083 R8`). Era el único test fuera de la lista que
  fallaba con la suite completa de sv5, y su aserción contradice R8 y R15: no se puede cumplir
  la spec y conservarla. Los subcasos de otro recurso, `can` ≠ 0 y anterior se conservan.
  Lo valida el reviewer.
- **M0 hecha por el líder el 2026-11-24** (Sigrid `ruesma`, solo lectura, consulta de design §8,
  `truncated: False`): 416318 (20261118, CIV, can 0, `partes:25090`), 416356 (20261119, CIV, can
  0, `partes:25091`) y 416319 (20261120, CIV, can 0, `partes:25092`). Coincide con lo esperado.
- **T6 hecha (implementer, 2026-11-24)**: campaña del líder 19 evaluados, 17 muertos, 2
  supervivientes (`racha_ciz.py:189` y `:196`, `is not None` → veracidad), propuestos como
  **equivalentes, aceptados por el humano el 2026-11-24** («acepto ñas 2 equivalentes»;
  M1 y M3 autorizadas: «aturoizo m1 y m3») (`progress/equivalentes_F-083.py`,
  exit 0). Encargo del reviewer: quitar `list(candidatas)` de `decidir_fin` muere con
  `test_f083_puro_r2_con_un_iterador` (comprobado a mano). RM7: N/A a mi juicio; lo decide el
  reviewer de evidencias. Sin cambios de producción.
- **T7 M1–M3 hechas (implementer, 2026-11-24/25)**: M1, M2 y M3 en verde y limpieza hecha (Sigrid
  PT26/00417 borrado, partes de prueba en la papelera); el cambio CIZ→CIV lo hizo el líder por
  sigrid-api con autorización del humano. Falta M4 tras desplegar sv5 (`progress/manual_F-083.md`).
- Reviewer: principal APPROVED (c25a504) y evidencias APPROVED (cacb373; RM7 aplicada, H1 a
  criterio del humano). Hecho el merge a `dev`, push del humano (34aa5e4) y despliegue
  del humano el 2026-11-25 (sv2–sv5 `r20261125120627`; arranques sin errores en Log Analytics,
  sv5 con `MOVER_CIZ=true` y `OBRA_PRUEBAS_FORZAR=false`). `azure-apps` 5844bc9 (`partes.md`
  3c: «desplegado»), **sin push**. Falta: repetir M4 en unos días (base 416461), que cierra T7.

## F-072 · done 2026-11-24 (OK del humano: «dame codigo para desplegar»)

- T28: 222 evaluados, 178 muertos, 44 supervivientes; 31 muertos con tests nuevos y 13
  **equivalentes aceptados** por el humano el 2026-11-24 («acepto los 13 equivalentes de F-072»).
- T29–T31: hechas por el implementer a petición del humano («haz tu las pruebas»), en verde
  (`progress/manual_F-072.md`). Sigrid limpia (PT26/00417 borrado); partes de prueba en papelera.
  Sin cotejar: el preview real de porcentajes (lectura de `dedicacion` denegada).
- Reviewer, pasada de evidencias: **APPROVED** (d6aa07a), `init.sh` en verde, cobertura 99,7 %.
- Falta: push de `dev` y despliegue (encendido sv5 → sv3 → sv2 → sv4,
  avisar a porcentajes).

## 2026-11-23 · cola tras F-072: F-083 → F-082 → F-080 → F-081

- **F-083** (alta, `todo`, crítico, prioridad 1: la siguiente a implementar por decisión del humano, «f83 ponla la siguiente a implementar»). Caso del correo de Administración de obra (0730, vacaciones 18-20/11): el CIZ del 20 se cambió a mano a CIV en Sigrid y, al reaprobar el 19 («omitido · intermedio»), sv5 no encontró CIZ posterior y escribió uno el 19. Spec lanzada en la copia `partes-wt-f083` (rama `feature/F-083-ciz-solo-fin-de-racha`).
  - **Spec escrita (spec-author, 2026-11-23)**: `specs/F-083-ciz-solo-fin-de-racha/`, F-083 en `spec_ready` en su rama. Resumen y decisiones en `progress/spec_F-083.md`. Decisiones abiertas para el humano: D1–D8 (lo recomendado: solo sv5; cualquier línea posterior de la racha deja el día como intermedio; sv4, el ↻ y `racha_desordenada` sin cambios; respetar el CIZ quitado a mano; bajo `MOVER_CIZ`; nada retroactivo). Aviso: la rama sale de 011bc2a, que lleva F-072 sin fusionar en `dev`.
- **F-081**: spec aprobada por el humano el 2026-11-23 (D1-D8 como se recomendaba; commit db01b37 en su rama, copia `partes-wt-f081`). Espera a F-082 (T15 depende de ella).

## F-072 · desbloqueada 2026-11-21: el humano elige (b) («la b»); anotada en tasks.md encima de T16. F-070 a `todo`.

**Implementer, tras el desbloqueo.** Enmienda (b) hecha y commiteada: RED 6aef54d y código
b66a749 (sv4 manda `partida_metodo` de la línea base; sv5 lo lleva a `LineaEntrada` en reajuste
y franquicia). Después, T16–T27: conflictos por partida, catálogo de entradas, repositorio y
endpoints de sv4, `app.js`, documentación y `azure-apps` (cd58cab, sin push). T32 en verde:
`init.sh` da ENTORNO LISTO y la cobertura, 99,3 %. T28–T31 son para el líder y el humano. Interpretaciones
(i)–(x), en `progress/impl_F-072.md`.

### Bloqueo original 2026-11-21 (implementer, en T16): la guarda de sv5 omite reajustes y franquicias

**Hecho y commiteado** (rama `feature/F-072-postventa-var-como-obras`), T1–T15:
- el gemelo `obras_agrupadas.py` en sv2–sv5, con los ajustes y los tests R4–R11 y R41;
- sv2: la marca, sin consulta de obra, y el prompt;
- sv3: el casado de la entrada, `save_parte` y la conciliación (R14–R22, R42, R43);
- sv5 T14–T15 (f4ea30d): `partidas_de_obra`, `LineaEntrada.partida_metodo`,
  `motivo_partida_agrupada` y el paso 2d de `RegistroPipeline.preparar` (R36, R37, R39).
- Suites en verde: sv5 1665 passed (suite completa), sv3 2943 passed y 2 skipped, sv2 465 passed.
- Las trazas RED de T1–T14 están guardadas. El informe `progress/impl_F-072.md` aún no está escrito.

**Motivo: la spec se contradice.** Design §6 pone la guarda (R36) en `RegistroPipeline.preparar`. Una
línea sin `partida_metodo` de entrada se omite. Pero design §10 dice que no se tocan
`reajuste_pipeline.py` ni `franquicia_pipeline.py`, «que copian obra y partida de líneas que ya
pasaron la guarda». No es así: los dos llaman a `preparar` con una `LineaEntrada` que construyen
ellos, con `partida_ide` y `partida_cod` y **sin** `partida_metodo`. `FranquiciaIn` y
`LineaReajusteIn` ni siquiera tienen el campo. Con las agrupadas encendidas, en POSTV2 y en VAR:
- la franquicia de un trabajador cuyo día de ajuste cae en una entrada se omite;
- las extras nuevas del reajuste también, con `partida_agrupada: sin entrada var: …`.

Comprobado con el `preparar` real y los dobles de `tests/f072_comun.py`: la extra
`(obra VAR, partida 91012 «29»)` sale con `omitir`. Arreglarlo sin decidir es improvisar: o se
tocan ficheros que §10 excluye, o se cambia el contrato sv4→sv5.

**Opciones** (para el líder y el humano):
- **(a)** `preparar(…, guarda_agrupada=True)`, y reajuste y franquicia pasan `False`. Toca los 2
  ficheros de §10, unas 2 líneas cada uno. En esas dos vías solo se comprueba la marca; la hoja
  activa y el universo VAR también se dejarían de comprobar.
- **(b)** Llevar `partida_metodo` por `FranquiciaIn`, `LineaReajusteIn` y `OpReajuste`, y que sv4
  lo mande desde la línea base. La guarda se aplica siempre, como dice R36. Toca sv4 (los
  payloads de reajuste y franquicia) y los 2 pipelines de sv5.
- **(c)** Dejarlo así y documentarlo como límite: en las obras agrupadas no hay reajuste de
  extras nuevas ni franquicia; sv4 ve el motivo `partida_agrupada:` de la línea.
- **Recomendación: (b).** Es la única que mantiene R36 para toda escritura en una obra agrupada.
  (a) es la más barata.

**Interpretaciones ya aplicadas, para que el reviewer las valide.** Irán también en el informe:
- **(i)** Los alias solo se leen en sv2 y sv3 (design §5–§6), pese al R1 literal.
- **(ii)** El segundo paso de `casar_var` es «la única con el mismo número inicial», al pie de
  la letra.
- **(iii)** En la forma base, un resultado mixto da `agrupada_varias_entradas`; varios fallos
  distintos dan `agrupada_sin_entrada`.
- **(iv)** Desviación justificada: el reemplazo del mismo día de `save_parte` (sv3) cuenta
  también la entrada. Si no, dos entradas del mismo día se pisarían.
- **(v)** `tests/test_f038_lectores_sigrid.py` (raíz) lista ficheros, no métodos.
  `partidas_de_obra` vive en `sigrid_write_client.py`, que ya está en la lista. R39 se prueba en
  `test_f072_guarda.py` (`max_rows` y `truncated`) y el guardián de raíz no cambia.
- **(vi)** Para T17, `lineas_existentes` solo leerá `hmores.paride` cuando se le pida, con un
  parámetro nuevo. Si lo lee siempre, rompe `test_f053_cliente_anular.py::…sql_exacto`, un test
  anterior que T25 prohíbe tocar. Comprobado: cae.

**`bash harness/init.sh` al bloquear** (2026-11-21): 2 fallos.
- **Raíz**: `test_f019_r22_…timeout_literal` caía por el `timeout=120` literal de
  `tests/test_f072_equivalencia_porcentajes.py`. Ya está arreglado con `escalar_timeout`, en
  0159869: 54/54.
- **PUERTA COBERTURA**: 81,4 % (669/822) contra el 90 % de `critico`. Es esperable a mitad de la
  feature. En esa pasada la suite de raíz paró en el primer fallo. Además, las copias del gemelo
  en sv2, sv4 y sv5 solo las ejercitan en parte sus propias suites. Se mide de nuevo en T32.

El resto, en verde: sv2 por caché, sv3 2943 passed y 2 skipped, sv4 3824 passed y sv5 1665
passed; PUERTA TAMAÑO también en verde: impl 88/220.

**Para retomar:** con la opción decidida, seguir por T16 (con el arreglo de la opción, si toca
código), y luego T17–T27 y T32. T28–T31 quedan para el líder y el humano.

## F-072 · spec escrita 2026-11-20 (pendiente de aprobación)

La spec está en `specs/F-072-postventa-var-como-obras/` (requirements 150/150, design 248/250,
T1–T32). El resumen, los hallazgos y las decisiones están en `progress/spec_F-072.md`. Rigor
crítico.

Las decisiones abiertas para el humano son DA1–DA12, todas con recomendación (a):
- forma en el papel;
- alias de postventa;
- sv2 sin relectura;
- un gemelo nuevo en la lista cerrada (sv3, sv4 y sv5);
- la entrada guardada sin columnas;
- obra cerrada solo como postventa (no aplica);
- VAR y POSTV2 fuera del selector normal;
- conflictos de sv5 por partida;
- partes ya guardados;
- bandeja sin cambios;
- configuración sin valores por defecto;
- sincronizar una entrada (fuera).

Conviene tener M0 (T29, consulta de solo lectura) antes de cerrar DA1 y DA9.

**Enmienda del humano del 2026-11-20** («V y número, POST y número, y variantes»), incorporada a
la spec:
- R41–R43;
- DA2 con los alias `POST` y `V`;
- DA13 nueva (colisión con una obra real: `150702-V` y la antigua `POSTV`);
- el gemelo pasa también a sv2.

La lectura de Sigrid (solo lectura) encontró `POSTV2` y `VAR` en las empresas 1 y 28. Detalle en
`progress/spec_F-072.md`.

## F-078 · DONE 2026-11-20, sin desplegar (alias DORSAN de la empresa 28)

Express, APPROVED en pasada única (`progress/review_F-078.md`); OK del humano «push hecho ok, a
todo». Integrada en `dev` en local. Pendiente del humano: redesplegar sv3; mover desde el portal
los 3 partes «Dorsan» (11–13/11) y el del 10/11 a la obra 0730 de Porsan; caso Alberto (DNI mal
en la plantilla de Porsan, casar MO/0018 en Conciliar); nombre de la obra 0730 de Porsan en Sigrid.

## F-077 · DONE 2026-11-19, sin desplegar (sv3 lee los festivos de Sesame HR, sin pasarela)

Review APPROVED en tres pasadas (`progress/review_F-077.md`): la 1 pidió 3 cambios fuera de
producción; la 2 los dio por resueltos junto con la enmienda de R13 (0 DNIs ⇒ fallo, decisión del
humano «a»); la 3 (evidencias) aprobó condicionado a la aceptación de los 3 equivalentes, que el
humano dio literalmente el 2026-11-19: «acepto» (anotada en `progress/mutacion_F-077.md`).
Campaña: 85 evaluados, 73 muertos, 9 supervivientes muertos con test, 3 equivalentes aceptados.
Integrada en `dev` en local.

Pendiente del humano (nada de esto lo hace el arnés): **M0–M6** (T17–T18), comandos en
«Verificaciones manuales pendientes» de `progress/impl_F-077.md`: rotar el token y cargar
`SESAME-TOKEN` con `add_secrets_partes.ps1`, contraste e `--impacto`, redespliegue apagado,
encendido con `add_sesame_partes.ps1`, portal y `-Quitar`. Sigue P5 de F-032 (RRHH Alicante).
Observaciones sin bloqueo: O2 (URL pública en `features.json`), O3 (`ultimas_paginas`
compartido), O4 (el doble `_ProveedorSinJornada` revienta también ante `hasattr`).

## F-077 · vuelta a in_progress 2026-11-19 (review 1 CHANGES_REQUESTED)

Cambio 3 de la review hecho por el líder (5e6ffb1). El humano elige **(A)** para O1 («a»):
enmienda de R13, índice con empleados pero 0 DNIs ⇒ fallo (anotada en requirements R13,
design §5.2 y tasks T5). Implementer: cambios 1–2 de `progress/review_F-077.md` y la enmienda.

## Abierto fuera del código (2026-11-16)

- **Verificaciones manuales** (líder, por lectura, 2026-11-16 ⇒ `progress/verificacion_manuales_2026-11-16.md`):
  OK F-047 M1 (por indicios), F-050 M2–M3, F-062 M6, F-055 M3. **Del humano**: F-068 M1 (falta un
  casado real), F-064 M2 (dos usuarios en el mismo navegador), F-046 M6 (pulsar «Aplicar»; el caso
  del 14/10 ya no existe; queda una fila `pendiente` en `reparto_pendiente`, recurso 2636243, 09/10).
  Hallazgo: la espera real de F-047 es 41–87 s (mediana 56 s), no 20–40 s: revisar el texto de R19.
- **Obra 0721, adjunto 4936_001.pdf**: reactivar la página 7 (doc 9d453e26) solo después de que
  Administración pase la página 11 al 29/10 (autorización del humano, escritura puntual).
- **Posible bug**: deshacer un cambio de fecha deja líneas con `fecha_int` NULL (doc 5ea328f7).
  En investigación ⇒ `progress/explore_bug_deshacer_fecha.md`.
- Las verificaciones manuales de F-020 a F-045 (septiembre–octubre) se dan por superadas por
  uso en producción (decisión del humano 2026-11-16).

## F-077 · in_review 2026-11-19 (líder)

El líder recortó su propia enmienda de design §4 a 2 líneas sin cambiar lo decidido (131ad40):
`design.md` 250/250. `bash harness/init.sh` en verde (ENTORNO LISTO; cobertura 99,2 %, 263/265).
T19 marcada; F-077 a `in_review`; siguiente: reviewer.

Manuales del humano M0–M6 (token rotado y `SESAME-TOKEN` en el Key Vault, contraste,
impacto, redespliegue apagado, encendido, portal y `-Quitar`): comandos en «Verificaciones
manuales pendientes» de `progress/impl_F-077.md`.

### Bloqueo en T19 (implementer, 2026-11-19): `design.md` pasaba del tope de tamaño

**Hecho.** T11 está commiteada (914f8d7) con la enmienda aplicada. Los 7 tests pasan y no cae
ninguno más:

| Suite | Resultado |
|---|---|
| sv4 | 3809 passed |
| sv3 | 2722 passed, 2 skipped |
| Raíz F-077 | 37/37 |

`PUERTA COBERTURA` da 99.2 % (263/265). El informe está en `progress/impl_F-077.md`.

**Motivo.** `bash harness/init.sh` termina con `1 comprobaciones fallidas`:
`PUERTA TAMAÑO: specs/F-077-sesame-directo-sin-pasarela/design.md: 252 líneas > tope 250`.

- Todo lo demás de `init.sh` está en verde.
- Lo que pasa de 250 son las 4 líneas que la enmienda añadió a design §4 (commit 76183db).
- Un reflujo sin cambiar palabras no ahorra ni una línea, porque la prosa ya va a ~97
  columnas. Bajar de 250 obliga a reescribir texto de la spec aprobada, y eso no le toca al
  implementer.

**Propuesta para el líder y el humano.** Recortar 2 líneas de design §4 sin cambiar lo
decidido. Por ejemplo, dejar la enmienda en «sv4, enmienda del 2026-11-18: el doble
`CalendarioNoFiable` de `test_f056_decisiones.py` deja de pasar `cliente=None`; arregla sus 4
tests y los 3 de `test_f032_sin_bloqueo.py` y `test_f056_vista.py`». Esa frase ocupa 2 líneas
en lugar de 4. Hecho eso, `init.sh` en verde, T19 marcada y F-077 a `in_review`.

## F-077 · desbloqueada 2026-11-18 (enmienda aprobada por el humano: «ok»)

Se amplía la lista cerrada de design §4 con `test_f056_decisiones.py` (una línea del doble
`CalendarioNoFiable`); anotada en `tasks.md` (T11). F-077 vuelve a `in_progress` y sigue en T11.

### Bloqueo original (implementer, T11): test fuera de la lista cerrada

**Motivo.** Con T11 aplicado (sv4 sin Sesame: `CalendarioProvider(activo=...)` en vez de
`cliente=`, design §5.4), la suite de sv4 da **7 failed, 3802 passed** (24 min). Los 7 caen en
ficheros que **no** están en la lista cerrada de design §4:

- `services/partes-front/tests/test_f056_decisiones.py`: `test_f056_r6_preflight_calendario_no_fiable`,
  `test_f056_r6_ejecutar_ajustar_sin_calendario_es_409`,
  `test_f056_r16_ejecutar_no_ajustar_sin_propuesta_si_se_guarda`,
  `test_f056_r8_ejecutar_ajustar_tras_rechazo_con_dia_sin_calendario`;
- `services/partes-front/tests/test_f032_sin_bloqueo.py`: `test_f032_r23_dia_de_ajuste_con_calendario_no_fiable`,
  `test_f032_r23_ajustar_con_calendario_no_fiable_se_decide` (importan el doble de `test_f056_decisiones.py`);
- `services/partes-front/tests/test_f056_vista.py`: `test_f056_r45_r6_decidir_ajustar_con_calendario_no_fiable_se_decide`.

**Causa única.** El doble `CalendarioNoFiable` de `test_f056_decisiones.py:397-401` hace
`super().__init__(cliente=None, respaldo_holiday_name=lambda d: None)` →
`TypeError: CalendarioProvider.__init__() got an unexpected keyword argument 'cliente'`. No es
un cambio de comportamiento: el doble solo sobrescribe `fiable_para`.

**Arreglo propuesto (para decidir el líder o el humano).** Ampliar la lista cerrada de design §4
con `test_f056_decisiones.py` y cambiar esa línea a
`super().__init__(respaldo_holiday_name=lambda d: None)` (el defecto `activo=False` equivale al
`cliente=None` de antes). Una línea; arregla los 7.

**Estado del trabajo.** T1–T10 y T12–T15 commiteadas (`fcafdad` T12, `f3a1db3` T13, `f9b9ec9`
T14–T15; `azure-apps` `a568995`, commit aparte, sin push). **T11 aplicada en el árbol y SIN
commitear** (su verificación no está en verde por lo anterior): settings, `calendario_provider.py`,
`web/app.py`, `trabajador_detail.html`, `logging_config.py` de sv4 y los `git rm` de
`infrastructure/sesame/`, `validar_datos_sesame.py` y sus tests (ya en el índice). Fuera de T11
todo lo demás está verde: suite de sv3 2722 passed / 2 skipped; guardianes de raíz F-077 37/37.
Los `.env.example` de sv3 y sv4 (no versionados) se han puesto al día con los nombres nuevos.
Pendiente tras desbloquear: commit de T11, T19 (`init.sh`), informe `progress/impl_F-077.md`.
T16 (mutación) y T17–T18 (manuales) quedan sin marcar, como se pidió.

## F-077 · spec escrita 2026-11-18 (spec_ready, pendiente de aprobación)

Spec en `specs/F-077-sesame-directo-sin-pasarela/`, resumen y DAs en `progress/spec_F-077.md`.
Decisiones abiertas para el humano: DA5–DA14 (normalización del DNI, «no encontrado», inactivos,
índice fallido a mitad, quitar el cliente de sv4, interruptor `FESTIVOS_SESAME_ENABLED`,
nombres, token de la herramienta, URL en infra, solo HTTPS), todas con recomendación (A).
F-077 sustituye a las M1–M7 y P0–P4 de F-032 (P5, RRHH, sigue).

## Siguiente en el backlog

F-072 (prioridad 1, sin spec) · F-057 (`spec_ready` desde 2026-10-24: refrescar contra F-068
antes de implementar) · F-070, F-071, F-073, F-067 sin spec · F-074 (consulta de obra de sv2,
prioridad la más baja).

## F-032 · DONE 2026-11-18, sin desplegar (festivos por trabajador desde Sesame)

Review APPROVED en tres pasadas (`progress/review_F-032.md`); la condición de la pasada 3 se
cumple con la **aceptación literal del humano del 2026-11-18: «acepto. push hecho. mejora como
encargo.»**, que cubre los 3 equivalentes y los 11 muertos por la raíz (anotada en cada uno en
`progress/mutacion_F-032.md`). Integrada en `dev` en local. La mejora del selector de la
herramienta de mutación queda como encargo en `arnes-base`.

Pendiente del humano (nada de esto lo hace el arnés):
- ~~sesame-api P0–P4~~ y ~~manuales M1–M7~~: **sustituidos por F-077** (Sesame HR directo, sin
  pasarela; decisión del humano 2026-11-18). Sigue **P5** (RRHH completa Alicante).
- Menores: 8 avisos de ruff en `services/partes-persistencia/tests/test_f032_campana.py`
  (fixtures importados, mejor en `conftest.py`); fila «Workers: 3» en Evidencias del informe.


## F-078 · human_review 2026-11-19 (express): alias DORSAN de la empresa 28 en empresas_membrete.yaml; informe en `progress/impl_F-078.md`.

## F-072 · spec_ready 2026-11-20 (pendiente de aprobación del humano)

Spec en `specs/F-072-postventa-var-como-obras/` (requirements 150, design 248, T1–T32; T29–T31
manuales); resumen y DA1–DA12 en `progress/spec_F-072.md`. Rigor `critico`. F-071 en `todo`.
M3 de F-077 hecha (despliegue apagado de sv3 y sv4 con F-032, F-077 y F-078, 2026-11-20).

## F-072 · in_progress 2026-11-21 (spec aprobada por el humano: «ok», DA1–DA13 en (a))

Lo decidido está en la columna «Decidido» de design §13. Siguiente: implementer (rigor `critico`).

## F-072 · in_review 2026-11-21 (líder)

Implementer: T1–T27 y T32 hechas (`progress/impl_F-072.md`); `init.sh` en verde, cobertura 99,3 %
(1065/1072). `azure-apps` cd58cab sin push. Siguiente: reviewer principal; después, campaña (T28).

## F-072 · vuelta a in_progress 2026-11-21 (review 1 CHANGES_REQUESTED)

`progress/review_F-072.md`: cambios 1–2 al implementer (sv4 `catalogo_entradas.py`:
`partida_capitulo` con la categoría y tests del desempate de `IndicePostventa`); cambio 3 (este
apunte) hecho por el líder. Decisiones abiertas para el humano: **D1** (segundo paso de
`casar_var`, R8) y **D2** (falso conflicto en `ReajustePipeline._choques`). Spec y tareas:
`specs/F-072-postventa-var-como-obras/tasks.md`; informe: `progress/impl_F-072.md`.

Manuales pendientes del humano (comandos completos en `tasks.md`):
- **T29 · M0** (antes de encender): consulta de solo lectura a la base `partes` sobre
  `parte_documents` (partes en POSTV2/VAR o con marca leída).
- **T30 · M1**: sv4 en local con `POSTVENTA_OBRA_COD=POSTV2 VAR_OBRA_COD=VAR
  VAR_PARTIDA_DESDE=29`; contar `/api/sigrid/obras` por agrupada y empresa y comparar con el
  preview de dedicación de porcentajes.
- **T31 · M2**: portal en local en modo pruebas (obra 0404, `OBRA_PRUEBAS_FORZAR=true`): un parte a
  `VAR-<n>` y otro a `Postv-<obra>`, aprobar, `prueba_escritura_sigrid.py verificar`, una línea
  sin marca en POSTV2 omitida con `partida_agrupada:`, y `prueba_escritura_sigrid.py limpiar --ejecutar`.

## F-072 · enmienda 2026-11-23 (humano: «D1 c, D2 a»)

R8 (segundo paso de `casar_var` solo si lo leído es solo un número) y R38 (también
`ReajustePipeline._choques`) enmendados en requirements y design; nueva T33 en `tasks.md`. Los
cambios 1–2 de la review 1 ya están (67d48e4). Siguiente: implementer con T33; luego reviewer
(pasada 2) y campaña.

## F-072 · in_review 2026-11-23 (líder): pasada 2 del reviewer

Cambios 1–2 de la review 1 (67d48e4) y T33 (enmienda D1 c / D2 a, 1adb0d2) hechos; `init.sh` en
verde, cobertura 99,7 %. Siguiente: reviewer pasada 2; después, campaña (T28).

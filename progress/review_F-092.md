<!-- progress/review_F-092.md -->
Revisión completa (pasada 1), contra `dev...c8844034` (merge-base `28d8d13a`). Pasada principal.

# F-092 · Review del reviewer

- **Veredicto: CHANGES_REQUESTED** (ciclo 1). Un solo motivo, de papeleo: las verificaciones MANUAL
  no están en `progress/current.md` (C4). El código, los tests y los límites están bien; ver «Cambios requeridos».
- **Nivel de rigor:** `critico`, declarado en `harness/features.json` (disparador 3, secretos del Key
  Vault). Exige fase RED, cobertura ≥ 90 % de lo cambiado, campaña de mutación exigida (uno por línea,
  muestreada) con cero supervivientes sin justificar, RM1–RM7 y MANUAL con su comando.
  `rigor.local.json` no cambia en la rama.

## Lo que ejecuté

- `ARNES_SIN_CACHE=1 bash harness/init.sh` → **código 0**: raíz 2631 passed / 50 skipped; sv1 81;
  sv2 622 (+1 skip); sv3 3304 (+2); sv4 4578 (+1); sv5 2024 (+1); `PUERTA COBERTURA` [OK] 100,0 %
  (65/65); `PUERTA TAMAÑO` [OK]; `CAPA E2E` N/A (ningún servicio la declara); ruff 1336 (deuda previa).
- **RM7 a mano**, en una copia de `infra/` y de los tests de mi scratchpad (nunca en el árbol), con
  `sys.executable -m pytest`. Cada mutación baja una puerta un paso por debajo del colaborador al que
  precede. Las cinco ponen la suite en rojo, y la base restaurada vuelve a verde (48 passed):
  - A · destinatarios (R40) bajo `az monitor log-analytics workspace show` → 3 failed (uno dinámico con `az` doblado).
  - B · comprobación de `-Solo` (R30) bajo `az account get-access-token` → 1 failed (el dinámico).
  - C · `GET` del valor anterior (R33) bajo el `PUT` → 4 failed.
  - D · `Test-FormaSecreto` bajo `Publish-SecretoVerificado` → 1 failed (estático).
  - E · corte de `-SoloValidar` bajo la subida → 1 failed (estático).
- **`Invoke-Kv` real contra un Key Vault falso local** (HTTP en 127.0.0.1, `powershell` 5.1): `GET` de
  un secreto inexistente → `Codigo 404`; `PUT` → 200, con `Content-Type: application/json; charset=utf-8`,
  `Bearer` correcto y el cuerpo en UTF-8 que decodifica al valor exacto, incluidos `ñ`, `<&>'` y `"`
  escapada dentro de un JSON. La relectura `-ceq` da `True`. Sin red → `Codigo 0`, sin lanzar. Los
  tests del implementer doblan `Invoke-Kv`; esto cubre el tramo que ellos no ejecutan.

## Focos pedidos por el líder

- **Partida (sv3).** `_match_codigo_leido`: (1) `_buscar` con `norm_cod`; si vio **algún** candidato,
  devuelve el resultado de hoy (nodo o `None`) y no sigue: lo que hoy casa literal, y lo que hoy es
  ambiguo, no cambia, esté congelada o no. (2) `forma_partida` en los dos lados, solo con cero
  candidatos. (3) `_capitulo_uno`, solo si la forma tampoco vio ninguno. Mira `norm_cod(leida)`, no la
  forma: «CI.8», «Cl.8», «CT.8» y «C18» quedan fuera (R6). **R9**: solo los pasos 2 y 3 pasan por
  `congelada and nodo.ide != partida_actual → (None, None)`. Tipos coherentes: `PartidaNodo.ide` es `int`
  y `partida_ide` es `Integer`. **R10**: `casar` no cambia de filtro (salta `manual` y las marcas de
  entrada) y `fetch_registros_para_partida` trae `congelada` (`esta_congelado`, la regla compartida) y
  `partida_ide`. **`norm_cod`** solo pierde el `import re` local (pasa al módulo). **`juntar_lineas.py`
  no se toca.** Los tests incluyen los casos medidos y una prueba de punta a punta sobre SQLite.
- **Secretos.** El valor no sale nunca de memoria. Va `Read-Host -AsSecureString` →
  `NetworkCredential` → cuerpo en bytes. Ni `--value`, ni ficheros, ni `Write-Host`/`throw` con
  `$val`/`$Valor`/`$token`. El token sale por stdout de `az` y solo va en la cabecera. URL con
  `${Nombre}?api-version`. TLS 1.2. Relectura `-ceq` y vuelta al anterior. Si la lectura previa no es
  200 ni 404, no sube. CRLF, ASCII y sin BOM. Guardián de F-077 en verde.
- **Alertas.** Los tres textos existen tal cual: `main.py:27`, `polling_pipeline.py:151` y
  `persist_parte_pipeline.py:432`. Lo vigila R42. Los nombres `ca-sv1-poller` y `ca-sv3-persistencia`
  coinciden con `create_sv1_poller.ps1` y `create_capps_partes.ps1`. `$TAGS` es un array `k=v`, como lo
  parte el script. Sin destinatarios, falla antes de cualquier `az` (probado ejecutando, y con RM7 A).
  R41 barre 18 ficheros. Las dos excepciones del test (el buzón del sistema, anterior a F-092, y la
  `contentVersion` de ARM) son razonables y van con nombre.
- **Fotos.** sv2 `mime_de_imagen`: el declarado si es una imagen admitida; si no, la extensión; si no,
  `image/jpeg`. Fuera `mimetypes`. La rama PDF no cambia. `source_mime_type` sale del adjunto enviado.
  sv3: `_safe_filename` conserva `.jpg/.jpeg/.png/.webp` sin distinguir mayúsculas, y `_content_type`
  llega a `_upload_by_parent`. La cadena se prueba con la misma fixture en los tres servicios.
- **Límites.** `git diff --stat dev...HEAD` (28 ficheros) no toca sv4, sv5, el código de sv1, ninguna
  `obras_agrupadas.py`, `orm_models.py`, `session_factory.py`, `token_provider.py`, migraciones,
  `juntar_lineas.py`, `recurso_conciliador.py`, `persist_parte_pipeline.py` ni `prompts.yaml`.
  **Nada recupera ni reprocesa partes.** No hay fichero de reparación ni código que reencole o lea la
  cola de fallidos: las únicas menciones de `poison` y de reencolar están en la documentación y dicen
  que no se hace.
- **Desviaciones del informe (1–7):** las acepto todas. La 3 (exigir comillas dobles en `GRAPH-KEY`)
  es justo el caso del incidente. La 4 (un valor de solo blancos ya no se salta, falla) es más
  estricta que antes y está justificada.

## Checkpoints

- **C1** [x] `init.sh` sin caché, código 0 · [x] ficheros base.
- **C2** [x] Una sola feature activa (`in_review`) · [x] prioridad 1, pedida por el humano · [x] rama
  `feature/F-092-entrada-de-partes-robusta` · [x] `current.md` con su sección · [x] `history.md` sin cambios que pedir.
- **C3** [x] Hexagonal: la normalización vive en `application/`, el SELECT en el repositorio y el
  Content-Type en el adaptador de almacenamiento · [x] primera línea con ruta, como el resto de
  `infra/` y de los tests (los JSON no admiten comentarios) · [x] sin prints, TODO, secretos ni
  dependencias nuevas · [x] trampas de dominio: no toca recursos, incidencias ni esquema.
- **C3 bis** N/A: no entra ningún documento de fuera en `docs/referencia/`.
- **C3 ter** [x] Las citas del humano («ok a todo, pero no recuperes…», «normalizar para casar…»)
  llevan fecha en la spec, en `features.json` y en `current.md`. No pude cotejarlas con el chat.
- **C3 quater** [x] `azure-apps` `5c29945`: solo `partes.md` (+44 −1), commit aparte y citado en el
  informe · [x] sin push (`main` ahead 9 de `origin/main`) · [x] lo que cambia (§3.2, §3.3, §5.1,
  §5.4, §5.5 y §7) coincide con la frontera de design §1.
- **C4** [x] Cada requisito vivo (R1–R19, R30–R43) tiene su `test_f092_rN_*` en verde (tabla abajo) ·
  [x] sin red ni base real: SQLite, `MockTransport`, y `az` e `Invoke-RestMethod` doblados ·
  **[ ] las MANUAL (humano) no están en `progress/current.md` con su comando exacto**: la sección de
  F-092 solo remite a `progress/spec_F-092.md` (cambio 1) · [x] dobles: la comprobación automática de
  `init.sh` está en verde, y `transporte_json` y `FabricaSesionSqlite` son los dobles comunes de sv3.
- **C4 bis**
  - [x] Rigor declarado (`critico`).
  - [x] Fase RED con trazas reales por tarea de código (T5, T7, T9, T11, T12, T13, T15, T17), incluido
    el `KeyError: 'congelada'` y los `('parte', 18) != ('sin', None)` de R9 antes del repositorio.
  - [x] Cobertura [OK] 100,0 % (65/65).
  - [x] «Evidencias» con los cuatro números y la fila «Capa e2e».
  - Mutación, totales, RM1–RM6, supervivientes y podados: **pendiente: pasada de evidencias** (T19).
  - RM7: [x] hecho en esta pasada (arriba).
  - Capa e2e: N/A, `CAPA E2E: N/A` y ningún requisito `(capa: e2e)`.
- **C4 ter** N/A: no existe `harness/rutas_sensibles.json`.
- **C5** [x] T5–T18, T20 y T28 `[x]`, con commit `F-092 Tn:` por tarea. T19 es la campaña (después
  de este APPROVED) y T21 y T24–T27 son MANUAL: abiertas a propósito. T1–T4, T22 y T23, retiradas ·
  [x] árbol limpio · [x] `features.json` en `in_review`.

## Cobertura de requisitos

| Req. | Test (servicio) |
|---|---|
| R1 | `test_f092_r1_*` (sv3): literal, literal gana a la forma, ambiguo no sigue, vacío |
| R2–R4 | `test_f092_r2_forma_partida`, `r2_*prefijo*`, `r3_casos_medidos_casan_por_forma`, `r4_*` (sv3) |
| R5, R6 | `test_f092_r5_*`, `r5_r6_capitulo_uno`, `r6_sin_el_uno_pegado_no_es_capitulo` (sv3) |
| R7, R8 | `test_f092_r7_*`, `r8_norm_cod_y_clave_partida_intactos` (sv3) |
| R9, R10 | `test_f092_r9_*` (incluido el repositorio sobre SQLite), `r10_*`, `r9_r10_*_de_punta_a_punta` (sv3) |
| R11 | `test_f092_r11_*` en sv1, sv2 y sv3, con `tests/fixtures/f092_fotos.json` |
| R12–R17 | `test_f092_r12_*` a `r17_*` en `test_f092_mime_imagen.py` (sv2) |
| R18, R19 | `test_f092_r18_r19_*` en `test_f092_archivo_foto.py` (sv3) |
| R30–R37 | `tests/test_f092_infra_secretos.py`: estáticos y ejecutados con `powershell` |
| R38–R42 | `tests/test_f092_infra_alertas.py`: plantilla, script ejecutado con `az` doblado, R41 y R42 |
| R43 | `tests/test_f092_documentacion.py` |

## Cambios requeridos

1. **`progress/current.md`, sección «F-092 · implementer»** (líneas 9–18). Hay que listar las
   verificaciones MANUAL pendientes, cada una con su comando exacto copiado de `progress/spec_F-092.md`
   §M0–§M6, y no solo remitir a ese fichero. Son: T21 (repetir M0 tras desplegar sv3: la consulta de
   §M0), T24 (M3: `. .\00_vars_partes.ps1` y `.\add_secrets_partes.ps1 -Solo GRAPH-KEY -SoloValidar`,
   con el JSON bueno y sin comillas), T25 (M4: `what-if` y `-Aplicar` con `-Correos`), T26 (M5:
   parámetro a 350, reinicio, `SHOW max_connections` y vuelta atrás) y T27 (M6: una foto `.jpeg` y otra
   `.png` en la 0404). C4 las pide en `current.md`; es el mismo motivo de rechazo que en F-082, F-084 y
   F-090. No hace falta tocar código. La pasada 2 será incremental sobre ese delta.

## Observaciones (no bloquean)

- El script de secretos ahora necesita permiso de **lectura** de secretos en el Key Vault, y antes
  bastaba con escribir, porque lee el valor anterior (design §6). Con solo permiso de escritura, se
  para antes de subir nada («No se pudo leer el valor anterior… (HTTP 403)»). Conviene que el README lo diga.
- `Test-FormaSecreto` valida `GRAPH-KEY` recortada (`Trim`), pero se sube tal cual se tecleó. Unos
  blancos alrededor de un JSON no rompen `json.loads`, así que el riesgo es bajo.
- `-Quitar` no es idempotente: `az resource delete` sobre una regla que ya no existe sale ≠ 0 y lanza.
  R39 solo pide idempotencia para `-Aplicar`.
- Hojas como `CI0.x` tienen la forma `('CI','0',…)`. Una lectura sin candidato literal puede casar con
  ellas por forma («CT 0 10» con una hoja `CI0.10`, si existiera). Las hojas de M0 no lo producen y el
  riesgo consta en design §11.

## Propuesta de automejora (para el humano; no aplicada)

- **Mover la regla «MANUAL en `current.md`» a una puerta de `init.sh`.** Es el cuarto rechazo seguido
  por el mismo papeleo (F-082, F-084, F-090 y F-092): `init.sh` podría avisar cuando `tasks.md` tiene
  tareas `MANUAL` abiertas y la sección de la feature en `current.md` no nombra su `Tn`. Así no gasta
  un ciclo de reviewer.
- **Que `infra` declare `comando_tests` en `harness/servicios.json`**, o que se documente que sus tests
  viven en la raíz. `init.sh` avisa «NADIE está comprobando los tests de infra», y no es cierto para
  F-092: `tests/test_f092_infra_*.py` corren en la suite de la raíz.

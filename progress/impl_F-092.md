# F-092 · Informe del implementer (`critico`)

Copia `partes-wt-f092`, rama `feature/F-092-entrada-de-partes-robusta`. Spec aprobada el
2026-12-11 sin la reparación: R20–R29, T1–T4, T22 y M2 retirados; no se ha escrito nada que
recupere ni reprocese partes. Ni `az`, ni Key Vault, ni base real, ni SharePoint, ni Sigrid.

## Corrección del 2026-12-12 (PARADA 2, D1)

El humano: «ok a todo excepto que 1.8 debería casar con CI.8 o CI.08. CI es un capítulo esperado,
no existe C nunca». Se retira el paso 3 (`_capitulo_uno`, regla `'capitulo'`): quedan literal →
forma. `forma_partida` no cambia de código: ya iguala «C1.8», «C1 08», «C1.08», «Cl.8», `CI.8` y
`CI.08`, y `2A` con `02A`. Sin hoja `CI.8`/`CI.08`, «C1.8» queda `'sin'`: la de la 0721 sigue en blanco.

| Commit | Qué |
|---|---|
| `5f4e9515` | tests RED en `test_f092_partida_normalizada.py`; fuera los de `_capitulo_uno` |
| `2aa17641` | `partida_conciliador.py`, `docs/ARCHITECTURE.md`, `test_f092_documentacion.py`, `current.md` |
| `47c17acf` | enmienda en requirements (R5, R6, R9), design, tasks y `spec_F-092.md` (R3 no cambia: no citaba «C1.8») |
| `8fbca1f` (`azure-apps`) | `partes.md` §3.3; `pull --rebase` sin conflicto, **sin push** |

RED (sv3) `python -m pytest tests/test_f092_partida_normalizada.py -q` → `17 failed, 100 passed`:
```
>       assert _match_codigo_leido(leida, hojas) == (None, None)
E       AssertionError: assert (PartidaNodo(...), 'capitulo') == (None, None)
FAILED …::test_f092_r5_c1_8_nunca_es_ci_1_8[C1.8-hojas1]   (hoja CI.1.8; y 15 más)
FAILED …::test_f092_r5_c1_8_sin_hoja_ci_8_sigue_sin         assert (18 is None)
```
Las igualdades con `CI.8`/`CI.08`, `2A` = `02A` y `8` ≠ `80` ya pasaban: son tests de guarda.
Documentación: `1 failed, 4 passed` antes del texto. Después, 117 y 5 en verde.

Sin repetir: el «35 de 43» de M0 se midió con el paso retirado (3 de las 43 eran `C1`).

## Qué cambió, por tarea

| Tarea | Commit | Qué |
|---|---|---|
| T5 | `1eed1341` | `tests/test_f092_infra_secretos.py` (RED) |
| T6 | `5506e5c0` | `infra/lib_secretos_partes.ps1` (nuevo) y `infra/add_secrets_partes.ps1` reescrito |
| T7 | `c27e5e55` | `tests/test_f092_infra_alertas.py` (RED) |
| T8 | `06fde6af` | `infra/alertas_partes.json` y `infra/add_alertas_partes.ps1` (nuevos) |
| — | `dc849ef0` | timeouts de los tests de PowerShell con `escalar_timeout` (R22 de F-019) |
| T9 | `e29b5202` | sv3 `tests/test_f092_partida_normalizada.py` (RED) |
| T10 | `6ca585c6` | sv3 `partida_conciliador.py` |
| T11 | `ec1d070f` | sv3 `sqlalchemy_parte_repository.py` + tests de repositorio |
| T12 | `f04223a8` | `tests/fixtures/f092_fotos.json` y `test_f092_fotos_cadena.py` en sv1, sv2 y sv3 |
| T13 | `3b10a588` | sv2 `tests/test_f092_mime_imagen.py` (RED) |
| T14 | `1de7d6ba` | sv2 `extract_parte_pipeline.py` |
| T15 | `d5a058ae` | sv3 `tests/test_f092_archivo_foto.py` (RED) |
| T16 | `99591eee` | sv3 `sharepoint_parte_storage.py` |
| T17 | `a28b40f0` | `tests/test_f092_documentacion.py`, `docs/ARCHITECTURE.md`, `infra/README_partes.md` |
| T18 | `d59aa3f3` | tareas marcadas y `current.md`; en `azure-apps`, commit aparte `5c29945` |

- **Secretos (R30–R37)**. `lib_secretos_partes.ps1` solo define funciones: `Test-FormaSecreto`
  (devuelve la regla incumplida, nunca el valor), `Get-UrlSecretoKv` (`${Nombre}?api-version=7.4`),
  `Invoke-Kv` (una llamada REST; el cuerpo `{"value":…}` de `ConvertTo-Json` como bytes UTF-8;
  nunca lanza) y `Publish-SecretoVerificado` (GET anterior → PUT → GET y `-ceq`; si difiere, PUT
  del anterior y `throw`; si la lectura previa no es 200 ni 404, no sube). El script: `-Solo`
  (admite comas; nombres desconocidos fallan antes de `Read-Host`), `-SoloValidar` (ni token ni
  `$KV`), TLS 1.2, token de `az account get-access-token`, sigue tras un fallo y sale con 1,
  recuerda reiniciar sin reiniciar. Conserva la tabla de seis nombres (guardián de F-077 verde).
- **Alertas (R38–R42)**. Plantilla ARM: parámetros `correos`, `workspaceId`, `tags`, `location` y
  umbral/ventana de cada regla (3/PT30M, 5/PT15M, 1/PT15M); `ag-partes-avisos` con un receptor por
  dirección (`copy`); tres `scheduledQueryRules` (2021-08-01), PT5M, `Count >=` umbral,
  `autoMitigate`. Script: `-Quitar` borra las tres reglas y el grupo con `az resource delete`;
  si no, destinatarios (`-Correos` o `$ALERTA_CORREOS`, separados por `,` o `;`, con forma de
  correo) ANTES de cualquier `az`; parámetros en un temporal UTF-8 sin BOM borrado en `finally`;
  `what-if` sin `-Aplicar`, `create` con él.
- **Partida (R1–R10)**. `forma_partida`, `_buscar` (devuelve el nodo y cuántos candidatos vio),
  `_capitulo_uno` (retirada el 2026-12-12) y `_match_codigo_leido(…, congelada, partida_actual) -> (nodo, regla)` según
  design §3. `casar` pasa `congelada`/`partida_ide` y deja el INFO `casada por <regla> con <cod>`
  si la regla no es `literal`. `norm_cod` y `clave_partida`, intactos (también se quitó el
  `import re` local de `norm_cod`, ahora a nivel de módulo). `fetch_registros_para_partida` añade
  `sigrid_estado`, `partida_ide` y `approved` y devuelve `congelada` (`esta_congelado`) y
  `partida_ide`.
- **Fotos (R11–R19)**. sv2: `_MIME_POR_EXTENSION`, `_IMAGENES_ADMITIDAS`,
  `mime_de_imagen(declarado, filename)` (también tolera `None`) y su uso en `_build_attachment`;
  fuera `mimetypes`. La rama PDF y el worker no cambian. sv3: `_TIPO_IMAGEN`,
  `_extension_imagen`, `_safe_filename` conserva `.jpg/.jpeg/.png/.webp` y `_content_type`, que
  `upload_parte_pdf` pasa a la subida. sv1: solo su test.

## Decisiones y desviaciones (justificadas)

1. **R41 y el buzón de entrada.** `docs/ARCHITECTURE.md` ya traía la dirección del buzón del
   sistema antes de F-092 y no es destinatario de ningún aviso: el test la tolera por nombre
   (construida por partes) y solo a ella. La `contentVersion` `1.0.0.0` de ARM también se
   excluye (tiene forma de IP). Ningún correo, GUID ni IP más en los 18 ficheros que revisa.
2. **`has` frente a `contains`.** La regla de reinicios usa `has 'Arranque email-partes-ingestor'`
   (la consulta que el humano probó en M4). Las otras dos usan `contains` porque sus frases
   llevan coma, puntos y paréntesis («error en run_once, continuando», «SharePoint fallo (se
   guarda sin URL)») y no quise depender de cómo trocea los términos `has`. R42 acepta ambos.
3. **Validación estricta de `GRAPH-KEY`.** `ConvertFrom-Json` de 5.1 acepta claves sin comillas y
   comillas simples (comprobado: `{tenant_id:"abc"}` y `{'tenant_id':'abc'}` parsean). sv1 usa
   `json.loads`, que no: por eso `Test-FormaSecreto` exige además `"clave"\s*:\s*"` para las
   tres claves. Así el caso del 2026-12-11 (JSON sin comillas) se rechaza.
4. **Vacío salta, blancos no.** El script salta con `IsNullOrEmpty` (antes `IsNullOrWhiteSpace`):
   un valor de solo blancos ya no se salta en silencio, falla la regla «blancos».
5. **Tests de PowerShell ejecutados, no solo leídos.** Además de la lectura estática de la spec,
   se ejecutan con `powershell -NoProfile` (se saltan si no está): `Test-FormaSecreto` con 14
   casos, `Publish-SecretoVerificado` con `Invoke-Kv` doblado (4 escenarios de R33), el script
   de secretos con `-Solo` desconocido, y el de alertas con `az` doblado por una función que
   anota la llamada y el fichero de parámetros. `Invoke-RestMethod` y `az` se redefinen para
   fallar si alguien llega a la red.
6. **Dos ajustes de test sin debilitar** (T6): una aserción de R34 cazaba `$token` en la
   condición de un `if` de la misma línea que un `throw` (se partió el `if` en el script) y el
   regex de R35 cortaba en la primera llave (se cambió por bloque entre `{` y su `\n}`).
7. **Almacén SharePoint único por módulo de test.** Crear `SharePointParteStorage` cuesta ~1,8 s
   (clientes `httpx`); los tests de sv3 lo crean una vez y vacían la lista de llamadas.

## Fase RED (trazas reales)

- **T5** `python -m pytest tests/test_f092_infra_secretos.py -q` →
  `18 failed, 3 passed, 4 errors`; p. ej. `FAILED …::test_f092_r30_parametros`,
  `…::test_f092_r33_relectura_distinta_restaura_el_anterior`,
  `…::test_f092_r34_el_token_no_va_a_az` (el script viejo usaba `--value $val`),
  `ERROR …::test_f092_r31_la_lib_define_la_regla` (`FileNotFoundError` de la lib).
- **T7** `python -m pytest tests/test_f092_infra_alertas.py -q` → `12 failed, 10 passed, 4 errors`;
  `FAILED …::test_f092_r40_sin_destinatarios_falla_sin_llamar_a_azure`,
  `…::test_f092_r39_quitar_borra_reglas_y_grupo`, `ERROR …::test_f092_r38_tres_reglas`
  (`FileNotFoundError: …alertas_partes.json`) y R41 sobre `docs/ARCHITECTURE.md` (decisión 1).
- **T9** (sv3) `python -m pytest tests/test_f092_partida_normalizada.py -q` →
  `ImportError: cannot import name 'forma_partida' from 'application.services.partida_conciliador'`.
  Comportamiento de `dev` con las hojas de la spec, con su `_match_codigo_leido`:
  ```
  'CT. 1. 8' -> None   'Cl.01.08' -> None   'C|.1.8' -> None   'CI1.9' -> None
  'CI.3A.1' -> None    'C1.8' -> None       'CT.2.8' -> None
  ```
- **T11** (sv3, con T10 ya hecho) `python -m pytest tests/test_f092_partida_normalizada.py -k repositorio -q`
  → `2 failed`:
  ```
  E       KeyError: 'congelada'
  E         {2: ('parte', 18)} != {2: ('sin', None)}
  E         {4: ('parte', 18)} != {4: ('sin', None)}
  E         {6: ('parte', 18)} != {6: ('sin', None)}
  ```
  (sin el repositorio, la registrada, la de `dedicacion` y la de parte aprobado ganaban `CI.1.8`).
- **T12** sv1 `7 passed`. sv2 → `3 failed, 3 passed` (los tres `octet-stream`). sv3 → `6 failed`:
  `E AssertionError: assert 'abcdef01_parte_0404.jpeg.pdf' == 'abcdef01_parte_0404.jpeg'`.
- **T13** (sv2) → `ImportError` de `mime_de_imagen` (la cadena de T12 ya mostraba el fallo real).
- **T15** (sv3) `python -m pytest tests/test_f092_archivo_foto.py -q` → `28 failed, 14 passed`
  (los 14 que pasan son los casos PDF de R19, que ya funcionaban);
  `FAILED …::test_f092_r18_r19_safe_filename[foto.jpg-foto.jpg-image/jpeg]`.
- **T17** `python -m pytest tests/test_f092_documentacion.py -q` → `5 failed`.

Todas en verde después (verificación de cada tarea): T6 51 passed (con F-077), T8 28, T10 90 y
`-k "partida or f080 or f089 or f072"` 475 passed, T11 92, T14 43 y sv2 entero 622, T16 48 y sv3
entero 3304, T17 41.

## Verificación real

- sv1 `81 passed`; sv2 `622 passed, 1 skipped` (17,2 s); sv3 `3304 passed, 2 skipped` (41,9 s);
  tests de raíz de F-092 `66 passed`.
- `bash harness/init.sh` en verde (abajo). Antes se corrigieron los 22 avisos de ruff que traían
  los tests nuevos (commit `e7a9782e`): ruff vuelve a 1336, la deuda previa.
- Límites (`git diff --stat dev...HEAD`): sin cambios en sv4, sv5, el código de sv1, las copias de
  `obras_agrupadas.py`, `orm_models.py`, los `session_factory.py` ni el esquema. Sin herramienta
  de reparación.
- `.ps1` nuevos y tocados: ASCII, CRLF, sin BOM (lo comprueban los tests); sintaxis validada con
  el `Parser` de PowerShell.

## Ecosistema (T18)

`git -C …/azure-apps pull --rebase` sin conflicto («up to date»). Commit aparte en `azure-apps`
`5c299457` («F-092: partes.md, alertas de lector caido, …»), solo `partes.md` (+44 −1): §3.2
(fotos en sv2), §3.3 (partida normalizada, fotos en SharePoint, aviso sin PDF), §5.1 (grupo y
alertas), §5.4 (script de secretos), §5.5 (scripts), §7 (avisos). **Sin push.**

## Pendiente y fuera de alcance

- **T19** (mutación, pasada de campaña): repetida el 2026-12-12; 22/24 muertos y 2 supervivientes: uno no equivalente, aceptado por riesgo por el humano el 2026-12-12, y uno equivalente (`progress/mutacion_F-092.md`).
- **MANUAL** (no lanzadas): T21 (repetir M0 tras desplegar sv3), T24 (M3, `-SoloValidar`), T25
  (M4, `what-if` y `-Aplicar` con el correo del humano), T26 (M5, reinicio del servidor), T27
  (M6, una foto `.jpeg` y otra `.png` en la 0404 tras desplegar sv2 → sv3).
- Fuera, como dice la spec: recuperar o reprocesar lo del 2026-12-11, `.webp` en la vista previa
  del portal, `.heic`, imágenes incrustadas, giro de fotos, latido de sv1.

## Evidencias

| Evidencia | Valor |
|---|---|
| Tests ejecutados | raíz 2631 passed, 50 skipped; sv1 81; sv2 622 + 1 skipped (caché); sv3 3329 + 2 skipped; sv4 y sv5 verdes por caché (no cambian) |
| Cobertura de líneas cambiadas | 100,0 % (54/54; umbral 90 % de `critico`) |
| Mutantes | Campaña del 2026-12-12: 40 generados, 24 evaluados (uno por línea, campaña completa), 22 muertos, 2 supervivientes, 0 timeouts; 857,2 s con 3 workers. `partida_conciliador.py:101`, no equivalente (solo distingue códigos como `ß`), aceptado por riesgo por el humano el 2026-12-12; `:129` (`if not nodo`), equivalente (`progress/mutacion_F-092.md`) |
| Tiempo de la suite | en `init.sh` del 2026-12-12: raíz 1758,8 s (con cobertura) y sv3 117,5 s; el 2026-12-11, sv2 17,2 s y sv1 4,8 s sueltas |
| Capa e2e | N/A (`CAPA E2E: N/A`, ningún servicio declara e2e) |

## Salida de `init.sh`

`bash harness/init.sh` (2026-12-12, tras `d2eeed60`), código 0:

```
[OK] pytest en verde (con medición de cobertura)        2631 passed, 50 skipped in 1758.78s
[OK] servicio sv1-email: en verde (caché: no cambia desde el verde del 2026-12-12)
[OK] servicio sv2-extraccion: en verde (caché: ídem)
[OK] servicio sv3-persistencia: pytest en verde         3329 passed, 2 skipped
[OK] servicio sv4-front / sv5-transfer: en verde (caché: no cambian)
[OK] PUERTA COBERTURA: 100.0% de 54 líneas cambiadas cubiertas (54/54, umbral 90% (del nivel critico))
[OK] PUERTA TAMAÑO: F-092 dentro de los topes (requirements 135/150, design 241/250, impl 205/220, review 87/140)
[OK] PUERTA CARRIL: N/A (F-092 es de nivel critico: no declara límites)
[OK] CAPA E2E: N/A (ningún servicio declara el bloque e2e)
ENTORNO LISTO. Puedes trabajar.
```

Nota: la primera pasada de `init.sh` (lanzada mientras se escribían los tests RED de T9) dio rojo
por `test_f019_r22_ningun_test_lanza_subprocesos_con_timeout_literal`: los tests de PowerShell
usaban `timeout=120` literal. Corregido con `escalar_timeout` en `dc849ef0`.

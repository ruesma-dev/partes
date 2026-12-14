<!-- specs/F-093-partida-sugerida-por-ia/design.md -->
# F-093 · Diseño técnico

**Rigor: `critico`.** Disparadores de «Niveles de rigor» (`CHECKPOINTS.md`): **3**, datos que
salen a un proveedor externo de IA desde sv2 (`services/partes-api/application/services/
sugerir_partida.py`, `config/prompts.yaml`); y **2**, columnas y tabla nuevas en la base `partes`
del servidor compartido `psql-albaranes-rs9k2` (`infrastructure/database/orm_models.py`), de las
que sale la partida que una persona acepta y que sv5 registra después en `hmores` de Sigrid.

## 1. Servicios, límite y frontera

- **sv3** (`partes-persistencia`): decide qué líneas preguntar, guarda la memoria, valida la
  respuesta y escribe la sugerencia en la línea. Es quien casa partidas; sigue sin llamar a
  ninguna IA y sin su clave.
- **sv2** (`partes-api`): hace la llamada. Tiene los proveedores, las claves, los reintentos y
  el prompt YAML con esquema; gana un caso de uso de solo texto.
- **sv4** (`partes-front`): enseña la sugerencia y la acepta o descarta.
- **sv5 y sv1 no se tocan.** Nada se copia entre servicios y la lista cerrada de duplicados de
  `CLAUDE.md` no crece: solo cambia `orm_models.py`, que ya es gemelo de sv3 y sv4.
- **¿Cruza la frontera del proyecto?** **Sí.** (a) Un uso nuevo del proveedor de IA de sv2, con
  datos distintos (texto, §8). (b) Cinco columnas en `parte_registros` y la tabla
  `partida_sugerencia_ia` en la base `partes` (solo esa base; nada a nivel de servidor). (c) Dos
  tipos de mensaje en `q-extraccion` y `q-persistencia`, blobs en `envelopes/sugerencias/` y
  variables de entorno en sv2, sv3 y sv4. Ni colas, ni contenedores, ni secretos, ni roles
  nuevos. Se actualiza `azure-apps/partes.md` (§12).
- **Capa e2e**: `harness/servicios.json` no declara bloque `e2e` en ningún servicio, así que no
  hay requisitos `(capa: e2e)` ni fase `qa-e2e`. El portal se prueba con plantillas y endpoints
  sobre SQLite (integración) y con la M4.

## 2. Lo medido (2026-12-13, solo lectura)

Base `partes`, partes activos del 2026-10-05 al 2026-12-11: 857 partes, 3.916 líneas.

| Qué | Dato |
|---|---|
| Método de partida | `auto_categoria` 1.983 (51 %), `sin` 966, `auto_nombre` 569, `parte` 324, `manual` 71 |
| Puntuación | `auto_categoria` vale 0,90 en 2.122 de 2.123 líneas de toda la historia (una a 0,70): un umbral numérico no separa nada |
| Corregidas a mano (`undo_log`, 125 líneas) | desde `sin` 106 (las 63 que siguen vivas traían partida leída); desde `auto_categoria` 13; `parte` 5; `manual` 1 |
| Las de `auto_categoria` | las 12 que siguen vivas eran empates: «CAPATAZ» con dos hojas (0686) y «OFIC.1ª GRUISTA» entre `OFICIAL` y `GRUISTA` (0692) |
| Empate | 992 de 1.983 líneas (50 %) y 23 de 55 casos (obra × categoría); 46 de las 216 editables hoy |
| `sin` sin partida leída | 847 líneas con horas (albañiles), 12 casos; 845 en 8 obras con **0 hojas** (la obra gemela de otra empresa). Nadie les pone partida: 752 ya están registradas así |
| `sin` con partida leída | 65 líneas, 32 casos; 41 en obras sin hojas, 4 sin obra y 20 en obras con presupuesto (12 casos: «CJ28», «CT 0 10», «01-01», «CURSO»…), de los que F-092 casará «CT. 1. 3» y «CT. 1. 8» |
| Tamaño | 22 obras con presupuesto: 102–2.426 hojas, 3.000–151.000 caracteres (mediana 44.000); solo CI: 57–167 hojas, 1.600–5.000 caracteres |
| Nombres | 58 de 1.663 hojas de CI llevan un paréntesis, casi siempre con un nombre (9 obras) |

- **Coste**: unos 5 casos `codigo` al mes (15.000 tokens de mediana, hasta 50.000) y unos 10 de
  CI (1.000): menos de 300.000 tokens de entrada al mes, más unos 17 casos al encender. A
  cualquier tarifa de 1 a 15 $ por millón, menos de 5 € al mes. La tarifa de `gpt-6.1-sol` **no
  está comprobada**.
- **Beneficio, dicho claro: pequeño.** La IA puede ayudar en unas 5–10 líneas con código al mes y
  en el empate `OFICIAL`/`GRUISTA`; no puede con las 847 `sin` (obras sin presupuesto, R4) ni con
  dos hojas `CAPATAZ` que solo distingue un nombre (R26).
- **Límite de la medida**: las hojas salen del datamart `sigrid_dm`, no de sigrid-api; la M0 lo
  repite contra sigrid-api. Consultas y detalle en `progress/spec_F-093.md`.

## 3. Cómo funciona

1. Una ingesta lanza `conciliar_todos` (sv3): casa y escribe como hoy. Después,
   `SugeridorPartidas.pasar` saca los casos de las candidatas, aplica a las líneas lo que la
   memoria ya tiene resuelto y publica los casos nuevos (blob y mensaje en `q-extraccion`).
2. sv2 despierta por la cola, pregunta al proveedor (solo texto) y deja el resultado en un blob
   y un mensaje en `q-persistencia`.
3. sv3 guarda la respuesta en la memoria y repite la pasada de partidas, que escribe la
   sugerencia en las líneas del caso (y publica hasta 20 casos más).
4. sv4 la enseña. «Aceptar» pone esa partida como `manual`; «Descartar» deja la línea `manual`
   con lo que tenía. sv3 no vuelve a tocar una línea `manual`.
5. Aprobar y registrar no cambian: sv5 recibe `partida_ide`, que una sugerencia nunca escribe.

## 4. sv3 (`services/partes-persistencia`)

**Crear**
- `application/services/casos_partida_ia.py` (application, puro, sin base ni red):
  `Caso` (dataclass congelada: `obra_ide`, `tipo`, `partida_leida`, `categoria`, `clave`,
  `huella`, `hojas`); `descripcion_recortada(res) -> str`; `hay_empate(categoria, nombre,
  candidatas, elegida_ide, puntuacion, umbral) -> bool` (repite `match_partida` sin la elegida);
  `es_candidata(registro, update) -> bool` (sin `update`: obra no leída en la pasada, la línea
  no se toca); `caso_de(registro, update, catalogo, version, max_hojas, umbral) -> Caso | None`;
  `clave_de`, `huella_de` (sha256 en hexadecimal; hojas ordenadas por código e ide);
  `pedido_de(caso, pedido_id) -> dict` (R14, R15); `sugerencia_de(registro, caso, fila) -> dict
  | None` (R25, R26).
- `application/services/sugeridor_partidas.py` (application): `SugeridorPartidas(repository,
  *, max_hojas, max_pedidos, reintento_min, max_intentos, version, umbral, reloj)` con
  `conectar(pedidos)`, `pasar(registros, updates, partidas_obra) -> dict` (contadores para el
  log) y `recibir(pedido_id, partidas_obra) -> str` (`resuelta`, `fallida` o `ignorada`). Sin
  `pedidos` conectados (proceso de la API, local) aplica la memoria y no pide.
- `domain/ports/pedidos_sugerencia.py`: `PedidosSugerencia` con `publicar(pedido) -> None` y
  `leer_resultado(pedido_id) -> dict`.
- `infrastructure/azure/pedidos_sugerencia_cola.py` (infrastructure): el puerto sobre
  `BlobCliente` y `ColaCliente` (contenedor `BLOB_ENVELOPES`, prefijo `sugerencias/`, cola
  `COLA_EXTRACCION`, por defecto `q-extraccion`).
- `medir_partida_ia.py` (herramienta de consola, raíz del servicio; R38).

**Modificar**
- `application/services/partida_conciliador.py`: `PartidaConciliador(…, sugeridor=None)`;
  `conciliar_todos` llama a `sugeridor.pasar(registros, updates, self._partidas_obra)` después
  de `apply_partida_matches`, dentro de un `try/except` con WARNING. **`casar` no cambia** (R5).
- `infrastructure/database/sqlalchemy_parte_repository.py`: `fetch_registros_para_partida`
  añade `en_papelera` y las cinco columnas de sugerencia. Nuevos: `memoria_sugerencias(obras)`,
  `reservar_sugerencia(fila) -> bool` (`INSERT … ON CONFLICT DO NOTHING`, R11),
  `repedir_sugerencia(…)` (R10), `fila_sugerencia(pedido_id)`, `cerrar_sugerencia(pedido_id,
  estado, partida_ide, proveedor, modelo) -> bool` (solo si sigue `pedida`) y
  `apply_partida_sugerencias(cambios) -> int`, un `UPDATE` condicionado a que la línea no sea
  `manual`, de entrada ni congelada (R27; los estados, de `ESTADOS_CONGELADOS`, sin copiarlos).
- `interface_adapters/workers/mensajes.py` (`TIPO_SUGERENCIA_PARTIDA`, `CLASE_SUGERENCIA`) y
  `despacho.py` (rama `_sugerencia`: `recibir` y, si no es `ignorada`, `conciliar_todos` de
  partidas; R22–R24).
- `main_worker.py` (construye el adaptador y lo conecta), `interface_adapters/api/app.py`
  (cableado; expone `app.state.partida_conciliador` y `app.state.sugeridor_partidas`) y
  `config/settings.py`: `PARTIDA_IA` (falso), `PARTIDA_IA_MAX_HOJAS` (3000),
  `PARTIDA_IA_MAX_PEDIDOS_PASADA` (20), `PARTIDA_IA_REINTENTO_MIN` (60),
  `PARTIDA_IA_MAX_INTENTOS` (3) y `PARTIDA_IA_VERSION` (1; subirla repite todos los casos).

## 5. sv2 (`services/partes-api`)

**Crear**
- `domain/models/partida_sugerida.py`: `PartidaSugerida` (Pydantic): `eleccion: int | None`.
- `domain/ports/llm_texto.py`: `LlmTextoClient.responder(*, model, instructions, user_text,
  response_model) -> BaseModel`.
- `application/services/sugerir_partida.py` (application): `SugerirPartida(prompts, schemas,
  clientes, provider, model)` con `ejecutar(pedido) -> dict` (el resultado de R19): compone el
  texto (una línea por hoja: `n | capítulo | código | descripción`), llama una vez y aplica R18.
- `interface_adapters/workers/despacho.py`: `clasificar(payload)` y `construir_handler(extraer,
  sugerir, blob, cola)` (R16, R19–R21); el cuerpo de la extracción se mueve aquí sin cambios.
- `evaluar_partida_ia.py` (herramienta de consola; R39).

**Modificar**
- `infrastructure/llm/openai_responses_client.py` y `gemini_genai_client.py`: implementan también
  `LlmTextoClient` con un método `responder` aparte (mismos reintentos y registro de llamadas).
  **`extract_document` no se toca.** El cliente de Claude no lo implementa (R20).
- `config/prompts.yaml` (prompt `partida_sugerida_es`, R17), `application/services/
  schema_registry.py` (`partida_sugerida`), `main_worker.py` (usa el despacho),
  `interface_adapters/api/app.py` (cableado, `app.state.sugerir_partida`, aviso de arranque) y
  `config/settings.py` (`PARTIDA_IA_PROVIDER` y `PARTIDA_IA_MODEL`, vacías por defecto).

## 6. sv4 (`services/partes-front`)

**Crear**
- `application/services/sugerencia_visible.py` (application, puro): `se_ofrece(*, visible,
  metodo, partida_ide, obra_ide, sugerida_ide, sugerida_obra_ide, en_papelera, motivo_congelada)
  -> bool` (R28). Es la única regla; plantillas y endpoint la usan.
- `templates/_partida_sugerida.html`: el fragmento (etiqueta `tag-ia`, que ya existe, hoja
  sugerida y los dos botones), incluido por `obra_detail.html`, `parte_detail.html` y
  `trabajador_detail.html`.

**Modificar**
- `infrastructure/database/parte_repository.py`: la vista de línea gana `partida_sugerida`
  (dict o None, ya filtrada con `se_ofrece`); nuevo `resolver_sugerencia_partida(registro_id,
  accion) -> dict`, que en una sesión comprueba `_exigir_reg_editable`, `_exigir_sin_recalculo`,
  `es_de_entrada` y `se_ofrece`, y escribe como `set_registro_partida` (mismo `_record_undo`).
- `interface_adapters/web/app.py`: `POST /api/registros/{registro_id}/partida-sugerida`
  (R30–R32); al aceptar llama a `_recalculo_suelto_de_linea` con `MOTIVO_CAMBIO_PARTIDA`.
- `static/app.js` (los dos botones: `fetch`, `MotivoHttp.lanzarSiFalla` y recarga, como el
  cambio de partida), `static/styles.css` y `config/settings.py` (`PARTIDA_IA_VISIBLE`, verdadero
  por defecto: a falso, el portal deja de ofrecer sugerencias sin desplegar nada).

## 7. Esquema (base `partes`; ORM gemelo, sin ficheros `NN_nombre.sql`)

`orm_models.py` de sv3 y sv4 (byte-idénticos). `ddl_complementario()` genera los `ALTER TABLE …
ADD COLUMN IF NOT EXISTS` y `create_all` crea la tabla al arrancar cualquiera de los dos.

- `parte_registros`: `partida_sugerida_ide` (Integer), `partida_sugerida_cod` (String 64),
  `partida_sugerida_res` (String 255), `partida_sugerida_capitulo` (String 8) y
  `partida_sugerida_obra_ide` (Integer); todas nulables, sin valor por defecto ni índice.
- `partida_sugerencia_ia`: `id` (PK), `obra_ide`, `clave` (String 64), `huella` (String 64),
  `tipo` (String 12), `partida_leida` (String 128) y `categoria` (String 64) informativas,
  `estado` (`pedida`, `resuelta`, `fallida`), `partida_ide` (nulable), `pedido_id` (String 36,
  índice), `intentos`, `proveedor`, `modelo`, `pedida_at_utc` y `resuelta_at_utc` (texto ISO,
  como `undo_log`). `UNIQUE (obra_ide, clave, huella)`.
- `tests/test_f010_orm_models_gemelos.py`: 62 columnas en `parte_registros` y la tabla nueva.

## 8. Contrato de mensajes y lo que viaja

- Pedido (`tests/fixtures/f093_pedido.json`): `{"version": 1, "pedido_id": "<uuid>",
  "tipo_caso": "codigo", "partida_leida": "CJ28", "categoria": "OFIC. 1ª ALBAÑIL", "hojas":
  [{"n": 1, "capitulo": "CI", "cod": "CI.1.8", "res": "CAPATAZ"}, …]}`.
- Resultado (`tests/fixtures/f093_resultado.json`): `{"version": 1, "pedido_id": "<uuid>",
  "eleccion": 1, "motivo": null, "proveedor": "openai", "modelo": "<modelo>"}`.
- Al proveedor llega solo ese texto. **No viajan** nombre, DNI, obra, parte, fecha ni horas, ni
  el paréntesis de las descripciones (donde van los nombres). El mismo proveedor recibe hoy el
  parte escaneado entero, con nombres y DNIs.
- `n` vuelve a ide en sv3 recalculando las candidatas y comprobando la huella: la hoja elegida
  está siempre en el presupuesto vigente (R22).
- Los blobs de `envelopes/` se purgan a los 14 días (`infra/blob_lifecycle_partes.ps1`).

## 9. Ficheros que NO se tocan

`partida_matcher.py`, `partida_catalog.py` y `text_match.py` (copias idénticas en sv3 y sv4);
`juntar_lineas.py`, `recurso_conciliador.py` y `obras_agrupadas.py`; `norm_cod`, `forma_partida`
y `_match_codigo_leido`; en sv2, `extract_parte_pipeline.py`, `parte_extraction_service.py` y el
prompt `parte_trabajo_es`; en sv4, `PATCH /api/registros/{id}/partida`, `_REG_UNDO_FIELDS`,
`_CAMPOS_CLON_CELDA` y todo el camino de aprobación; sv1, sv5, `infra/` y `harness/`.

## 10. Riesgos y alternativas descartadas

- **La IA sugiere mal.** No escribe la partida: una persona acepta. Antes de encender, la M1
  mide aciertos con las líneas ya corregidas a mano; `PARTIDA_IA_VISIBLE=false` la oculta.
- **Texto leído usado como orden** (lo manuscrito llega al prompt): la salida es un entero que
  validan sv2 (R18) y sv3 (R23); lo peor es una sugerencia equivocada.
- **Sugerencia rancia**: si sv4 cambia la obra de la línea, `partida_sugerida_obra_ide` la
  oculta (R28); si cambia la categoría, dura hasta la siguiente pasada y sigue siendo una hoja
  de su obra.
- **Orden de despliegue**: un sv2 anterior a F-093 que reciba `sugerir_partida` lo manda a la
  poison. sv2 y sv3 se despliegan apagados y `PARTIDA_IA` se enciende después (M2, M3).
- **Una pasada por respuesta**: 20 respuestas son 20 pasadas de partidas; cada ingesta ya hace
  una. Una fila `fallida` no se repite sola: se reabre subiendo `PARTIDA_IA_VERSION`.
- **Nombres sin paréntesis** («CAPATAZ 1 - Nombre») siguen viajando: residual, anotado.
- Descartado: la llamada en sv3 (clave y cliente de proveedor duplicados, D1); un endpoint HTTP
  en sv2 (escala a 0 por cola, sin entrada); un método `ia` sobre `partida_*` (un camino olvidado
  lo llevaría a Sigrid, D4); el umbral numérico (D2); mandar el nombre (D5); una cola nueva.

## 11. Verificación

- Tests sin red ni base real (dobles, SQLite y, en sv2, los SDK falsos de `f059_sdk_falsos.py`):
  sv3 `tests/test_f093_*.py`, sv2 `tests/test_f093_*.py`, sv4 `tests/test_f093_*.py`, raíz
  `tests/test_f093_contrato_sugerencia.py`. Ninguno llama a un proveedor.
- Mutación (crítico): `python -m harness.mutacion --feature F-093` sobre lo tocado.
- **MANUAL** (ningún agente las lanza sin permiso; comando exacto y resultado esperado de cada
  una en `tasks.md`, T28–T33; lo obtenido, en `progress/manual_F-093.md`):
  - **M0** (solo lectura): `medir_partida_ia.py` contra sigrid-api, antes de desplegar.
  - **M1** (humano; llama al proveedor real, unos 40 casos): `evaluar_partida_ia.py --ejecutar`.
    Con su informe de aciertos el humano decide si se enciende.
  - **M2** (humano): despliegue apagado de sv2, sv3 y sv4, y comprobación del esquema.
  - **M3** (humano): encender `PARTIDA_IA` en sv3; vuelta atrás con dos variables.
  - **M4** (humano, portal): aceptar, deshacer y descartar una sugerencia.
  - **M5** (solo lectura, a los 15 días): aceptadas, no aceptadas y sin resolver.

## 12. Documentación

- `docs/ARCHITECTURE.md`: semántica 26 (el paso entero), «Acceso a datos y sistemas externos»
  (el uso de solo texto del proveedor) y «Herramientas de consola» (las dos nuevas).
- `azure-apps/partes.md` (commit aparte, sin push): §3.2, §3.3, §3.4, §4.2 (62 columnas), tabla
  nueva en §4, §5.3 y §5.6 (variables). No se toca ningún otro documento del ecosistema.

## 13. Decisiones

| Decisión | Opciones | Recomendado | Decidido |
|---|---|---|---|
| D1 Servicio donde vive la llamada | (a) sv2 la hace y sv3 se la pide por las colas que ya hay; (b) sv3 llama al proveedor (clave y cliente también en sv3; la pasada espera a la IA); (c) sv2 con un endpoint HTTP (hoy escala a 0 y no tiene entrada) | (a) | |
| D2 Qué es «baja confianza» | (a) puntuación menor de 0,90 (1 línea de 2.123: no actuaría nunca); (b) empate: otra hoja de CI con la misma puntuación (50 % de las líneas, 23 casos, y lo eran las 12 corregidas a mano que siguen vivas); (c) toda `auto_categoria` (55 casos) | (b) | |
| D3 Partida de la línea mientras nadie confirma | (a) la de hoy: en blanco si quedó `sin`, la de categoría si era empate; la sugerencia va aparte; (b) en blanco también las de empate (hoy solo se corrige a mano el 0,6 % de las casadas por categoría); (c) la de la IA, con marca | (a) | |
| D4 Columna nueva y marca en el portal | (a) cinco columnas `partida_sugerida_*` y una tabla de memoria; etiqueta «IA» con «Aceptar» y «Descartar»; lo aceptado queda `manual`; (b) sin columnas: método `ia` sobre la partida y bloqueo al aprobar y en sv5; (c) solo la tabla, y sv4 calcula el caso (copiaría reglas de sv3) | (a) | |
| D5 Datos que viajan al proveedor | (a) partida leída, categoría y hojas (capítulo, código y descripción hasta el paréntesis); (b) lo mismo con la descripción entera (nombres en 58 hojas de CI); (c) además el nombre del trabajador | (a) | |
| D6 Coste y repetición en cada ingesta | (a) memoria por caso: se pregunta una vez por obra, código, categoría y presupuesto, con tope de 20 por pasada e interruptor apagado por defecto; (b) una vez por línea (unas 115 llamadas al encender y unas 450 al mes); (c) en cada ingesta | (a) | |
| D7 Juntar líneas (F-080, F-089) y aprobación | (a) la sugerencia no cuenta para juntar (se juntan al aceptar, por el recálculo de F-089) y no bloquea ni avisa al aprobar; (b) igual, con un aviso del número sin revisar en el modal; (c) bloquea la aprobación | (a) | |
| D8 Líneas `sin` que no traen partida leída | (a) entran, con las hojas de CI (como el paso por categoría); (b) entran con todas las hojas; (c) no entran | (a) | |

<!-- specs/F-091-papelera-con-filtros/design.md -->
# F-091 · Diseño técnico

**Rigor: `critico`.** Disparador 2 de «Niveles de rigor» (`CHECKPOINTS.md`): escribe en
producción —borrado físico (`DELETE`) de `parte_documents` y `parte_registros` en la base
`partes`—, que no se puede deshacer.

## 1. Servicios, límite y frontera

- **Solo sv4** (`services/partes-front`), confirmado leyendo el código: la papelera, su listado,
  su vaciado y su página viven solo ahí. Ni sv3 ni sv5 escriben `deleted_at_utc` (comprobado con
  `grep` en `services/partes-persistencia`, `partes-transfer`, `partes-api` y `partes-email`).
  No hay lógica nueva duplicada: la lista cerrada de `CLAUDE.md` no crece.
- **¿Cruza la frontera del proyecto?** **Sí, solo en lo documental.** Las rutas son internas
  (`include_in_schema=False`) y solo las usa el portal; ni esquema, ni variable de entorno, ni
  recurso compartido. Pero `azure-apps/partes.md` (fila «Papelera» del diccionario de columnas,
  ~línea 1159, y §3.4) dice que al vaciar «el retirado que ya no conserva ninguna fila se borra»
  en barrido global: pasa a «el de las líneas vaciadas», y §3.4 añade los filtros. T14, con
  `git -C … pull --rebase` antes y commit aparte allí.

## 2. Lo que hay hoy (dev `48ab2374`) y condiciona el diseño

- `ParteReviewRepository.list_papelera()` (`parte_repository.py:5857`) lee todos los partes con
  `deleted_at_utc` y todas las líneas sueltas, sin filtro ni `selectinload` (`num_lineas` es
  `len(d.registros)`, N+1). `count_papelera()` la reutiliza.
- `vaciar_papelera()` (`:5941`) borra TODO sin bloquear nada: lee, `session.delete` y al final
  `_borrar_retirados_sin_filas(session)` con barrido global (F-061 DA3). Una restauración que
  llegue entre su lectura y su `commit` se pierde: la carrera ya existe hoy.
- `restore_document` y `restore_registro` bloquean el parte con `_bloquear_documentos`
  (`FOR UPDATE` por `id` ascendente, `populate_existing`); `borrar_linea` y
  `soft_delete_worker` también. `hard_delete_registro`/`hard_delete_document` no bloquean (fuera
  de alcance).
- `POST /api/papelera/vaciar` (`app.py:4413`) no lleva cuerpo. `GET /papelera` (`:4418`) pinta
  `papelera.html` sin parámetros (salvo `message`).
- `app.js:2181` pide `confirm()` genérico y recarga. `_postJSON` no manda cuerpo.
- Patrones a imitar: los ids con tope de F-022 (`MAX_IDS_APROBACION = 5000`, 422 sin tocar
  nada) y los items con firma de F-052 (`{registro_id, firma}`, aplicar solo lo que no cambió).
- `sv4` no declara bloque `e2e` en `harness/servicios.json`: la pantalla se prueba con
  `TestClient` (integración) y `app.js` con `node` (patrón `tests/test_f086_app_js.py`).

## 3. Núcleo puro: `application/services/papelera_filtros.py` (nuevo)

Sin ORM ni red. Lo usan el listado (R1–R9) y la revalidación del vaciado (R22–R24): la regla
del filtro se escribe una vez.

- Constantes: `MAX_IDS_VACIAR = 5000`, `SIN_OBRA = "sin-obra"`, `SIN_DATO = "sin-dato"`,
  `TIPO_NORMAL = "normal"`, `MAX_LARGO_VALOR = 200`, `CAMPOS = ("obra", "desde", "hasta",
  "trabajador", "tipo", "borrado_por")`.
- `class FiltroNoValido(ValueError)` con el motivo legible.
- `@dataclass(frozen=True) FiltroPapelera` con los seis campos (`str | None`); propiedades
  `activo` (alguno con valor) y `solo_lineas` (trabajador o tipo con valor).
- `leer_filtro(params: Mapping[str, Any]) -> FiltroPapelera`: recorta espacios, vacío ⇒ None,
  valida fechas `AAAA-MM-DD` reales, `desde <= hasta` y largo; si no, `FiltroNoValido` (R9,
  R19). Ignora claves que no están en `CAMPOS`.
- `a_dict(f) -> dict[str, str]`: solo los campos con valor (para `data-filtros` y el POST).
- `tipo_clave(tipo_hora) -> str` (None/"" ⇒ `normal`) y `borrado_clave(deleted_by) -> str`
  (None/"" ⇒ `sin-dato`).
- `fecha_iso(valor) -> str | None`: los 10 primeros caracteres si son una fecha ISO; si no, None.
- `cumple_parte(f, *, obra_key, fecha, deleted_by) -> bool`: False si `f.solo_lineas` (R5, R24);
  si no, obra, fechas y quién (R2, R3, R6).
- `cumple_linea(f, *, obra_key, worker_key, fecha, tipo_hora, deleted_by) -> bool`: los seis.
- `opciones(partes, lineas) -> dict[str, list[tuple[str, str]]]`: `obra`, `trabajador`,
  `tipo`, `borrado_por`, cada una `(clave, etiqueta)` sin repetir, ordenada por etiqueta (R7).
  Etiquetas de tipo: `normal` ⇒ «Ordinaria», `extra` ⇒ «Extra», el resto tal cual (código de
  incidencia). `sin-obra` ⇒ «Sin obra»; `sin-dato` ⇒ «(sin dato)».
- `describir(f, opciones) -> str`: «Obra 0730 · Fecha del 01/12/2026 al 15/12/2026 · Tipo
  Extra…», con la etiqueta de cada clave (o la clave si no está en las opciones); «» sin filtro.
  Solo «desde» ⇒ «Fecha desde el …»; solo «hasta» ⇒ «Fecha hasta el …».

## 4. Repositorio (`infrastructure/database/parte_repository.py`)

**`list_papelera(self, filtro: FiltroPapelera | None = None) -> dict`.** Mismas consultas y
orden de hoy, con `selectinload(ParteDocumentOrm.registros)` en la de partes. Cada fila gana
`obra_key` (partes: `self._obra_key_for_doc(d)`; líneas: `obra_key_for_registro(r)`),
`obra_etiqueta` (partes: «código · nombre» o «Sin obra»; línea de entrada F-072:
`rotulo_entrada(r)[0]`), `worker_key` (líneas), `deleted_at_utc` (ya está: es la firma). Devuelve
además `total_documentos`, `total_registros` y `opciones` (de TODO, sin filtrar). Con `filtro`,
`documentos` y `registros` son los que cumplen (`cumple_parte` / `cumple_linea`).
`count_papelera()` sigue llamándola sin filtro (mismo número).

**`vaciar_papelera(self, *, partes: Sequence[tuple[str, str]], lineas: Sequence[tuple[int,
str]], filtro: FiltroPapelera) -> dict`** (argumentos obligatorios por nombre; sin «todo», R32).
`partes` y `lineas` son `(id, firma)`; repetidos fuera (gana el primero). Una transacción:

1. Lee (sin bloqueo) el `document_id` de cada línea pedida para saber qué partes bloquear.
2. Bloquea partes: `sorted(set(ids de partes) | set(partes de las líneas))`, con
   `_bloquear_documentos` por bloques de 1000 en orden ascendente (el orden global se mantiene:
   no hay abrazo mortal con `restore_*`, `borrar_linea` ni `soft_delete_worker`).
3. Bloquea líneas: nuevo `_sql_bloqueo_lineas(ids)` (`SELECT … FOR UPDATE ORDER BY id`,
   `populate_existing`), por bloques de 1000 ascendentes. No es `_sql_bloqueo_registros`, que ya
   existe (F-089, el deshacer) y bloquea las líneas de unos PARTES: no se toca ni se redefine.
4. Para cada parte pedido, ya bloqueado (R22, R24, R25): no existe, `deleted_at_utc` nulo,
   firma distinta o `not cumple_parte(filtro, obra_key=_obra_key_for_doc(doc), …)` ⇒
   `desfasados += 1`; `_tiene_linea_registrada(doc)` ⇒ `omitidos += 1`; si no,
   `session.delete(doc)` (sus líneas por la cascada, F-010 R11) y `documentos += 1`.
5. Para cada línea pedida (R23, R25): no existe, `deleted_at_utc` nulo, su parte con
   `deleted_at_utc` (ya no es suelta), firma distinta o no `cumple_linea` ⇒ `desfasados`;
   `vive_fuera(sigrid_estado)` ⇒ `omitidos`; si no, `session.delete(reg)`, `registros += 1` y su
   `document_id` a `tocados`.
6. `partes_borrados = self._borrar_retirados_sin_filas(session, sorted(tocados))` (R27; la
   función no cambia: ya acepta `ids` y solo borra retirados no aprobados sin filas).
7. `session.commit()`. Cualquier excepción antes ⇒ el `with` de la sesión no hace commit (R28).

Devuelve `{"documentos", "registros", "omitidos", "desfasados"}` y `"partes_borrados"` solo si
> 0 (como hoy). Log INFO `[papelera] vaciado: documentos=… registros=… omitidos=…
desfasados=… partes_borrados=… filtros=obra=<clave>,desde=…,hasta=…,tipo=…,trabajador=sí,
borrado_por=sí` (R31): la clave de obra no es un dato personal; la de trabajador (`nom-…`) y
el correo de `deleted_by` sí, por eso van como «sí».

**Firma**: se compara la cadena exacta de `deleted_at_utc` (la escribe solo sv4 con
`datetime.now(timezone.utc).isoformat()`, con microsegundos). Restaurar la pone a NULL y volver
a borrar escribe otra: un elemento restaurado y re-borrado tras cargar la página no casa (R26).

## 5. Web (`interface_adapters/web/app.py`)

- `GET /papelera`: `leer_filtro(request.query_params)`; con `FiltroNoValido` ⇒ contexto con
  `error_filtro`, listas vacías y sin botón (R9). Contexto nuevo: `filtro` (dict), `opciones`,
  `filtros_texto` (`describir`), `total_documentos`, `total_registros`, `max_ids`
  (`MAX_IDS_VACIAR`), `visibles` (n partes + n líneas), `solo_lineas`.
- Modelos Pydantic: `ItemPartePapelera(id: str (1–36), borrado: str (1–64))`,
  `ItemLineaPapelera(id: int > 0, borrado: str (1–64))`,
  `VaciarPapeleraPayload(partes: list[ItemPartePapelera] = [], lineas: list[ItemLineaPapelera]
  = [], filtros: dict[str, str | None] = {})`, con `max_length=MAX_IDS_VACIAR` en cada lista:
  una lista de más de 5000 entradas en bruto (repetidos incluidos) se rechaza ya al validar, con
  el 422 de FastAPI, antes de quitar repetidos.
- `POST /api/papelera/vaciar(payload: VaciarPapeleraPayload)`: sin cuerpo ⇒ 422 de FastAPI;
  quita repetidos; 0 elementos ⇒ 422 «No hay nada que vaciar»; más del tope sumando ⇒ 422
  «Demasiados elementos (N); el máximo es 5000: filtra para vaciar por partes»; `leer_filtro`
  ⇒ 422 con su motivo. Luego `repository.vaciar_papelera(...)` y `{"ok": True, **res}` (R19,
  R29). Los 422 siguen el formato `{"ok": False, "error": …}` de `_rechazo_ambito`.

## 6. Plantilla (`templates/papelera.html`) y JS (`static/app.js`)

- Barra de filtros: `<form method="get" class="papelera-filtros" data-papelera-filtros>` con
  `select` de obra, trabajador, tipo y quién (primera opción «Todos», `value=""`), dos
  `input type="date"` (`desde`, `hasta`), botón «Filtrar» (funciona sin JS) y enlace «Quitar
  filtros» si hay alguno. Los valores aplicados salen `selected`. `error_filtro` ⇒ aviso.
- Títulos «Partes borrados (n de N)» / «Líneas sueltas borradas (n de N)» con filtro (R8).
  Con `solo_lineas`, la tabla de partes se sustituye por el aviso de R5 (aunque N > 0).
- Filas: `data-document-id` + `data-borrado` + `data-num-lineas`; `data-registro-id` +
  `data-borrado` (R13). El resto de la fila, igual.
- Botón `#papelera-vaciar` solo si `visibles > 0`; texto según R11; con `visibles > max_ids`,
  `disabled` y el texto de R12 al lado. Lleva `data-filtros='{{ filtro|tojson }}'` y
  `data-filtros-texto`.
- `app.js`, funciones a dos espacios dentro del IIFE (comprobables con `node`):
  `itemsPapelera(raiz)` ⇒ `{partes, lineas, lineasDePartes}` de las filas pintadas;
  `avisoVaciarPapelera(items, filtrosTexto)` ⇒ texto de R14; `resultadoVaciarPapelera(d)` ⇒
  texto de R17; `wirePapelera()` sustituye el bloque de `:2181` (confirm, UNA petición con
  `fetch` y `Content-Type: application/json`, R15–R18) y hace `submit` del formulario al
  cambiar un filtro (R10). Restaurar/Eliminar uno a uno no cambian: su `reload()` conserva la
  URL.
- `static/styles.css`: la barra en una fila que se parte en móvil (pocas líneas).

## 7. Ficheros

| Acción | Ruta (bajo `services/partes-front/`) | Qué |
|---|---|---|
| crear | `application/services/papelera_filtros.py` | §3 |
| modificar | `infrastructure/database/parte_repository.py` | `list_papelera`, `vaciar_papelera`, `_sql_bloqueo_lineas` (nuevo; el `_sql_bloqueo_registros` de F-089 no se toca) |
| modificar | `interface_adapters/web/app.py` | §5 |
| modificar | `templates/papelera.html`, `static/app.js`, `static/styles.css` | §6 |
| crear | `tests/test_f091_filtros.py`, `test_f091_vaciar.py`, `test_f091_pagina.py`, `test_f091_papelera_js.py` | tests trazables `test_f091_rN_*` |
| adaptar | `tests/test_f004_endpoints_congelados.py`, `test_f010_r11_borrado_sin_sawarning.py`, `test_f019_portal.py`, `test_f061_papelera.py` | pasan las listas; mismas comprobaciones (R34) |
| modificar | `docs/ARCHITECTURE.md` (semántica 8) y `azure-apps/partes.md` | vaciado filtrado, retirado acotado |

**No se tocan**: `restore_document`, `restore_registro`, `hard_delete_document`,
`hard_delete_registro`, `_borrar_retirados_sin_filas`, `_bloquear_documentos`, `congelacion.py`
(`vive_fuera`, `motivo_borrado_definitivo`), `orm_models.py` (sin columnas ni índices nuevos),
`FiltrosSesion` de F-064, sv1, sv2, sv3, sv5 e `infra/`.

## 8. Carreras y límites (lo que pide el rigor)

| Caso | Qué pasa | R |
|---|---|---|
| Algo entra en la papelera tras cargar la página | No está pintado ⇒ no se manda ⇒ no se toca | R20, R26 |
| Restaurado y vuelto a borrar tras cargar | Firma distinta ⇒ `desfasados` | R26 |
| Otro usuario restaura antes del vaciado | Tras el bloqueo `deleted_at_utc` es NULL ⇒ `desfasados` | R30 |
| Otro usuario restaura durante el vaciado | `restore_*` espera el bloqueo del parte; luego no encuentra la fila y responde `ok: false` (como hoy con un id borrado) | R21 |
| Dos vaciados a la vez | El segundo espera; tras el bloqueo no encuentra las filas ⇒ `desfasados`, sin error | R30 |
| El parte de una línea suelta pasa a la papelera de partes tras cargar | La línea ya no es suelta ⇒ `desfasados` (se verá dentro de su parte) | R23 |
| Cambian la obra del parte de una línea suelta | No cumple el filtro enviado ⇒ `desfasados` | R23 |
| «Eliminar» uno a uno a la vez sobre lo mismo | `hard_delete_registro` borra la línea sin bloquear el parte: si espera nuestra fila bloqueada, tras el commit su `DELETE` no encuentra nada (comportamiento de hoy, fuera de alcance). El orden inverso (línea → parte) puede dar un abrazo mortal en el caso raro de un retirado; PostgreSQL aborta una de las dos transacciones entera y no queda nada a medias | — |
| Más de 5000 a la vista | Botón deshabilitado (R12); el servidor rechaza igual (R19) | R12, R19 |
| Petición manipulada (ids que no se ven) | Solo se borra lo que sigue en la papelera, con su firma y cumpliendo los filtros enviados; es el mismo usuario autenticado que podría «Eliminar» uno a uno | R22, R23 |

Tamaño: 5000 pares ≈ 400 KB de cuerpo; los `IN` van por bloques de 1000. Con partes de ~10–50
líneas, borrar 5000 partes son decenas de miles de filas en una transacción: aceptable en la
base `partes`; M0 dirá el tamaño real de hoy.

## 9. Verificaciones MANUAL (solo base `partes`; nada a Sigrid)

- **M0 (líder, solo lectura, antes de T1)**: dimensionar la papelera de producción con `psql`
  (opciones antes de la cadena; hace falta la regla de firewall que crea el humano):
  `SELECT 'partes', coalesce(obra_codigo,'(sin)'), count(*) FROM parte_documents WHERE
  deleted_at_utc IS NOT NULL GROUP BY 2 UNION ALL SELECT 'sueltas',
  coalesce(r.obra_codigo,'(sin)'), count(*) FROM parte_registros r JOIN parte_documents d ON
  d.id = r.document_id WHERE r.deleted_at_utc IS NOT NULL AND d.deleted_at_utc IS NULL GROUP BY 2
  ORDER BY 3 DESC;` Si el total supera 5000, se revisa D3 con el humano. (En la copia local, la
  base `localhost/partes` tiene hoy la papelera vacía: no sirve para dimensionar.)
- **M1 (humano, en local contra la base local, tras T11)**: con datos sintéticos (dos obras, una
  línea `registrado`), filtrar por una obra, vaciar y comprobar con `SELECT count(*) …` por obra
  que la otra sigue igual y la registrada sigue en la papelera; repetir con dos pestañas:
  restaurar en una y vaciar en la otra ⇒ el aviso dice «1 … no se han tocado» y lo restaurado
  vive.
- **M2 (humano, producción, tras desplegar sv4)**: filtrar por su obra, anotar lo que dice el
  aviso (sin aceptar) y comparar con la SELECT de M0 filtrada por esa obra; si casa, aceptar y
  repetir la SELECT: las demás obras, igual.

## 10. Decisiones

| Decisión | Opciones | Recomendado | Decidido |
|---|---|---|---|
| D1 Dónde se filtra | (a) en el servidor: `GET /papelera?obra=…`, la página pinta solo lo filtrado y la URL guarda los filtros; (b) en el navegador, ocultando filas (como los `.col-filter`) | (a): lo que se ve es lo que pintó el servidor, la misma función filtra y revalida el vaciado y se prueba sin navegador || (a) recomendada, aprobada por el humano el 2026-12-23 («ok») |
| D2 Vaciar sin lista de elementos | (a) desaparece: repositorio y endpoint exigen las listas; los tests viejos pasan los ids; (b) `vaciar_papelera()` sin argumentos sigue vaciando todo | (a): un POST sin cuerpo que lo borre todo es justo lo que se quiere evitar || (a) recomendada, aprobada por el humano el 2026-12-23 («ok») |
| D3 Tope por vaciado | (a) 5000 (partes + líneas sueltas), como F-022; (b) 1000; (c) sin tope, el navegador manda lotes (varias transacciones) | (a), revisable con M0 || (a) recomendada, aprobada por el humano el 2026-12-23 («ok») |
| D4 Revalidar los filtros en el servidor | (a) el POST lleva los filtros y lo que ya no los cumple se cuenta en `desfasados`; (b) solo ids y firma | (a): cubre una línea cuya obra cambió tras cargar, y R24 deja de depender del JS || (a) recomendada, aprobada por el humano el 2026-12-23 («ok») |
| D5 Qué fecha filtra | (a) la del parte o la línea (columna «Fecha»), `desde`–`hasta`; (b) además la de borrado | (a); la de borrado queda fuera || (a) recomendada, aprobada por el humano el 2026-12-23 («ok») |
| D6 Forma de los filtros | (a) desplegables con los valores presentes; (b) texto libre «contiene» | (a): una clave exacta no casa dos personas con nombre parecido sin que se note || (a) recomendada, aprobada por el humano el 2026-12-23 («ok») |

## 11. Riesgos y alternativas descartadas

- **Barrido de retirados acotado** (decidido en la ficha): un retirado sin filas que no venga de
  las líneas vaciadas ya no lo limpia «Vaciar». `hard_delete_registro` sigue limpiando el suyo y
  `limpiar_partes_vacios.py` queda para lo demás.
- **Una sola firma por fila** y no `updated_at`: la papelera no tiene otra columna de versión y
  dentro de la papelera no se edita nada; `deleted_at_utc` es lo que cambia al restaurar.
- **Descartado** borrar con `DELETE … WHERE id IN … AND deleted_at_utc = …` en SQL: salta la
  cascada del ORM y las comprobaciones de F-004/F-019 por fila (F-010 R11).
- **Descartado** guardar los filtros en la sesión (F-064): la URL ya los conserva al recargar;
  queda fuera.
- **Datos personales**: los nombres salen en pantalla como hoy; ni en el log ni en los ficheros
  del repositorio. Los tests usan datos sintéticos.
- **Fuera**: permisos por usuario, cambios en restaurar o en «Eliminar» uno a uno, filtro por
  fecha de borrado, persistencia de filtros en la sesión.

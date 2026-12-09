<!-- specs/F-089-juntar-lineas-tras-editar/design.md -->
# F-089 · Diseño técnico

**Rigor: `critico`.** Disparador 2 de «Niveles de rigor» (`CHECKPOINTS.md`): escribe en
producción, en la base `partes` (`parte_registros`: borra filas, suma horas; `undo_log`).
**Sin barrido** (D3 sustituida): el humano lo quitó el 2026-12-09 («quitalo»); motivo en §9.

## 1. Servicios, límite y frontera

- **sv3** (`services/partes-persistencia`): la regla (D1 a), la junta dentro de la pasada de
  recálculo y la entrada de junta en `undo_log`. Ya es quien reparte extras y el único
  que conoce la clave de F-080; la regla no se copia a sv4 ni crece la lista cerrada.
- **sv4** (`services/partes-front`): pide recálculo donde hoy no lo pide y separa al deshacer.
  sv4 no decide qué se junta: solo deshace lo que sv3 dejó escrito en la entrada de junta.
- **¿Cruza la frontera del proyecto?** **Sí, solo en lo documental.** Ni endpoint externo, ni
  variable compartida, ni recurso común: todo es la base propia `partes` (nada a nivel de
  servidor del PostgreSQL compartido) y `q-persistencia`. Pero `azure-apps/partes.md` lista los
  motivos del mensaje «recalcular» y las acciones de `undo_log` (§ F-042, F-049, F-068, F-084):
  se añaden los motivos nuevos y la acción `juntar_lineas`, que escribe sv3 (T17, con `git -C …
  pull --rebase` antes y commit aparte allí).

## 2. Lo que ya existe (dev `3e56e3d`) y condiciona el diseño

- `despacho._recalcular` (sv3): lee el pedido y hace `conciliar_todos()` sobre todo lo activo,
  bajo `candado_pasada` (~30 s). `_pasada`: `leer_pasada` (vista revertida, huellas F-069) →
  casado → extras → `escribir_pasada` (UNA transacción, `FOR UPDATE`, parejas cambiadas intactas).
  `fetch_registros_para_recurso` no trae `es_incidencia` ni nada de la partida.
- `undo_log` es una pila global LIFO de snapshots por `id`; `undo_last` se salta las filas que ya
  no existen. Un deshacer viejo que restaure las `horas` de una superviviente borraría las horas
  absorbidas: por eso la junta va a la pila (R15) y se separa antes (R20).
- sv4 no pide recálculo en: partida a mano, código de hora sin cambio de clase, editar línea,
  obra, «+ Nuevo» y extra de la matriz (los dos sin deshacer), restaurar de la papelera, ni al
  deshacer salvo fecha, celda, trabajador, clase y recuperar. Un parte «en espera» da 409 (F-043).
- Sin claves ajenas hacia `parte_registros.id`; el synckey de sv5 (`partes:<id>`) solo existe
  para líneas enviadas, nunca para pendientes.

## 3. Núcleo puro: `application/services/juntar_lineas.py` (sv3)

Se amplía el módulo de F-080 (la regla en un solo sitio):

- `clave_partida(partida_ide, partida_leida) -> tuple`: `("ide", ide)` o `("sin", norm_cod(leida))`.
  La usan `persist_parte_pipeline._juntar_lineas_safely` (sustituye su expresión en línea; la
  rama de entrada F-072 sigue igual) y `planificar_juntas` (R2).
- `pendiente(fila: dict) -> bool` (R3, DA1) y la clave
  `(document_id, recurso, fecha_int, obra_ide, tipo, hora_ide, clave_partida)` con los descartes
  de R4. `recurso` = `recurso_ide` o, si es NULL, `empleado_reside`.
- `@dataclass(frozen=True) PeticionJuntar(documentos: frozenset[str], actor: str | None)`:
  siempre un conjunto de partes (no hay «todos»: R28).
- `@dataclass(frozen=True) Junta(documento, superviviente, absorbidas: tuple[int, ...], horas,
  horas_extra_leidas, partida_match_method, hora_match_method, recurso, fecha_int, tipo)`.
- `planificar_juntas(filas, peticion, aplicando: frozenset) -> list[Junta]`: sobre la vista
  revertida; superviviente y marcas de R5–R6 (prioridad de marca: la de la superviviente si es
  fija; si no, la del primer miembro fijo en orden); grupos con (recurso, fecha) en `aplicando`
  fuera (R7); orden (fecha, documento, superviviente).
- `vista_juntada(filas, juntas) -> list[dict]`: copia sin las absorbidas y con la superviviente
  en `horas` = total, `horas_orig` = None. No muta la entrada.

## 4. La pasada (sv3)

`RecursoConciliador.conciliar_todos(self, juntar: PeticionJuntar | None = None)`; el
constructor gana `juntar_guardadas: bool = False` (cableado con `JUNTAR_GUARDADAS`, defecto
`true` en `Settings`; los tests anteriores no lo pasan y no cambian, R13).

En `_pasada`, tras `leer_pasada` y antes del casado (todo bajo el candado):

1. Si hay petición e interruptor: `juntas = planificar_juntas(lectura.registros, juntar,
   lectura.aplicando)` dentro de `try`; una excepción ⇒ WARNING y `juntas = []` (R12).
2. `registros = vista_juntada(lectura.registros, juntas)`: el casado y el reparto se calculan ya
   sobre la línea juntada (R8). Las absorbidas no reciben casado.
3. `escribir_pasada(lectura, updates, splits, juntas=juntas, actor=juntar.actor)`.
4. INFO de R14 y el resultado gana `juntas` y `absorbidas` solo si hubo petición.

`pareja_extra.LecturaPasada` gana `aplicando: frozenset = frozenset()`: los (recurso, fecha) con
reparto en `aplicando` de `reparto_pendiente`, leídos en `leer_pasada` haya o no reajuste.

`SqlAlchemyParteRepository`: `fetch_registros_para_recurso` añade `es_incidencia`,
`partida_ide`, `partida` (como `partida_leida`), `partida_match_method` y `horas_extra_leidas`.
`escribir_pasada(lectura, updates, splits, juntas=(), actor=None)`; `ResumenEscritura` gana
`juntas` y `absorbidas` (defecto 0). En `_escribir`:
  - paso 1: `_bloquear_documentos` incluye los partes de las juntas;
  - paso 3 bis (R10): con las filas bloqueadas se construye la misma vista que en `leer_pasada`
    y se replanifica con `PeticionJuntar(documentos={partes de las juntas})`; una junta que no
    sale idéntica se descarta y las claves de pareja de todos sus miembros se suman a las
    `cambiadas` (no se tocan casados, revert ni splits suyos en esta escritura);
  - paso 5 bis (tras el revert, antes de los splits): por junta confirmada, la superviviente
    toma `horas`, `horas_orig = None`, `horas_extra_leidas` y las marcas; las absorbidas se
    borran (`session.delete`). Sus `extra_auto` ya son candidatas del revert sin split, así que
    el paso 6 las borra como sobrantes; las de la superviviente se reutilizan (F-069);
  - una entrada de junta por parte (R15) en la misma sesión, antes del commit.
`ACCION_JUNTAR = "juntar_lineas"` y el payload, en `infrastructure/database/entrada_junta.py`
(nuevo, puro sobre filas ORM): `{"documento", "juntas": [{"superviviente": {"id", "trabajado",
"horas_extra_leidas", "partida_match_method", "hora_match_method"}, "absorbidas": [<todas las
columnas de la fila tal como estaba>]}]}`; `description` «Juntar líneas (automático) · N». Lo
fija `tests/fixtures/f089_entrada_junta.json`, que usan los tests de sv3 y de sv4.

> **Enmienda 2026-12-09 (ciclo 1, C-1).** La `superviviente` de la entrada guarda también sus
> `horas` y `horas_orig` de antes de la junta: `{"id", "trabajado", "horas", "horas_orig",
> "horas_extra_leidas", "partida_match_method", "hora_match_method"}`. Sin ellos, deshacer una
> acción cuyo snapshot guardó la superviviente partida (`registro_partida`, `parte_fecha`,
> `parte_obra`) le devolvía la pieza ordinaria como lo trabajado y se perdían sus extras. La
> fixture y `azure-apps/partes.md` §4.5 van al día. Detalle técnico dentro de D4, sin consulta.

## 5. Despacho y seguimiento (sv3)

- `SqlAlchemyRecalculoSeguimiento.documentos_del_pedido(pedido) -> list[str]`: partes con ese
  `recalculo_pedido_id` y sin él en `recalculo_terminado_id`.
- `despacho._recalcular`: `documentos = {document_id} ∪ documentos_del_pedido(pedido)` (si leer
  falla, solo el del mensaje), `actor = solicitado_por`. Sin `document_id` de texto, sin
  petición. Llama `conciliar_todos(juntar=…)` solo con petición: los dobles anteriores sin el
  parámetro siguen valiendo. `mensajes.py` no cambia (ningún motivo de barrido, R28); la
  ingesta sigue sin petición.

## 6. sv4: rutas que piden recálculo (`interface_adapters/web/app.py`)

Motivos nuevos en `recalculo_publisher.py`: `cambio_partida`, `cambio_codigo_hora`,
`edicion_linea`, `cambio_obra`, `alta_manual`, `nueva_extra`, `restaurar_papelera`,
`deshacer_edicion`, `deshacer_junta`. Ayudante nuevo `_pedir_recalculo_suelto(document_id,
motivo, actor) -> str` = `pedir_recalculo` sin marcar pedido (DA3).

| Ruta | Pide | Documentos |
|---|---|---|
| `PATCH /api/registros/{id}/partida` | suelto `cambio_partida` | el de la línea (el repositorio lo devuelve) |
| `PATCH /api/registros/{id}/hora` sin cambio de clase | suelto `cambio_codigo_hora` | `res.document_id` |
| `PATCH /api/registros/{id}` | suelto `edicion_linea` | el de la línea |
| `PATCH /api/partes/{id}/obra` | seguido `cambio_obra` | el parte (tras recasar partidas) |
| `POST /api/partes/nuevo` | compartido `alta_manual` | `document_ids` (nuevo en el retorno de `crear_parte_manual`) |
| `POST /api/registros/{id}/extra` | seguido `nueva_extra` | el de la base |
| `POST /api/registro/{id}/restore`, `/api/documento/{id}/restore` | seguido `restaurar_papelera` | el parte |

Todas responden `recalculo` (R18); su JS no cambia. Con clase cambiada, `…/hora` sigue F-085.

## 7. sv4: deshacer separa (`infrastructure/database/parte_repository.py`)

- `undo_last`: la entrada U a deshacer es la última no deshecha con `action != "juntar_lineas"`.
  Una entrada de junta no deshecha con `id` mayor va con U si su `documento` es un parte de U
  (snapshots de registro que existen, de documento, `creadas`, `reactivados`) o si alguno de
  sus `id` está en los snapshots de U: la absorbida no existe hasta que se reinserta. Con los
  partes bloqueados y de la más nueva a la más vieja, separa cada una (R20): reinserta cada absorbida con sus columnas y `horas` = lo trabajado, `horas_orig` =
  None, `extra_auto` = False; la superviviente vuelve a `horas` = su `trabajado`, `horas_orig` =
  None, sus `horas_extra_leidas` y marcas; borra sus `extra_auto` no congeladas. *Enmienda
  2026-12-09 (ciclo 1, C-1):* la superviviente vuelve a sus `horas` y `horas_orig` de la
  entrada, y absorbidas y supervivientes se dejan sin partir DESPUÉS de los snapshots de U; una
  entrada sin esos campos cae en lo de antes. *(O5)* Antes de leer las juntas, `FOR UPDATE`
  de las líneas de los partes de U, para esperar a una escritura de sv3 en curso. Las omisiones de
  R21 cuentan en `omitidos`. Todas se marcan `undone`.
- Respuesta: `lineas_separadas` y `documentos_separados` (R23). `list_undo` y `count_undo`
  filtran `juntar_lineas` (R22).
- `undo_apply` (app.py): si hay `documentos_separados`, los suma a la lista del recálculo que ya
  pide la acción; si la acción no pedía ninguno, pide uno compartido con `deshacer_junta`. Las
  acciones sin recálculo hoy que restauran líneas (`registro_edit`, `registro_partida`,
  `registro_hora`, `parte_obra`, …) piden uno compartido con `deshacer_edicion` (R24).
- `static/app.js`: el aviso de deshacer añade «(se separan N líneas juntadas)» si
  `lineas_separadas > 0` (R25; validación `node --check`).

## 8. Ficheros

**Crear:** sv3 `infrastructure/database/entrada_junta.py` y
`tests/test_f089_{planificar,pasada,despacho}.py`; sv4
`tests/test_f089_{rutas,deshacer,deshacer_js}.py`; raíz `tests/fixtures/f089_entrada_junta.json`.

**Modificar:** sv3 `application/services/{juntar_lineas,pareja_extra,recurso_conciliador}.py`,
`application/pipelines/persist_parte_pipeline.py` (solo `clave_partida`),
`infrastructure/database/{sqlalchemy_parte_repository,recalculo_seguimiento}.py`,
`interface_adapters/workers/despacho.py`, `interface_adapters/api/app.py` (cableado),
`config/settings.py`; sv4 `infrastructure/persistencia/recalculo_publisher.py`,
`interface_adapters/web/app.py`, `infrastructure/database/parte_repository.py`, `static/app.js`;
los dos `orm_models.py` (solo el docstring de `UndoLogOrm`: sv3 también escribe en `undo_log`);
raíz `tests/test_f042_contrato_recalculo.py`; `docs/ARCHITECTURE.md`; `azure-apps/partes.md`.

**No se tocan:** `congelacion.py`, `esta_congelado`/`ESTADOS_CONGELADOS` (se usan),
`obras_agrupadas.py`, `jornada_resolver.py`, `reparto_ponderado.py`, `partida_conciliador.py`
(solo se importa `norm_cod`), `mensajes.py` de sv3, sv1, sv2, sv5, `infra/`, el esquema y
Sigrid.

## 9. Verificaciones MANUAL. Solo base `partes`; nada a Sigrid

**M0 (líder, tras desplegar F-089; solo lectura; `psql` contra la base `partes`).** Si da 0
filas, nada; si da más, se enseña al humano y se decide aparte (F-089 no trae barrido).
**Resultado del 2026-12-09** (líder, antes de la spec enmendada): **0 grupos** a juntar entre
231 líneas pendientes de 104 partes; había 4 grupos del mismo recurso, día y código en partidas
distintas, que la regla no junta. Por eso el humano quitó el barrido («quitalo»): la ingesta ya
junta (F-080 desplegada) y lo que se edite lo junta F-089 al tocar el parte.

```sql
WITH l AS (
  SELECT r.document_id, r.fecha_int, COALESCE(r.recurso_ide, r.empleado_reside) AS rec,
         lower(trim(r.tipo_hora)) AS tipo, r.hora_ide, COALESCE(r.horas_orig, r.horas) AS h,
         CASE WHEN r.partida_ide IS NOT NULL THEN 'ide:' || r.partida_ide
              ELSE 'sin:' || array_to_string(ARRAY(
                SELECT CASE WHEN g ~ '^[0-9]+$' THEN COALESCE(NULLIF(ltrim(g, '0'), ''), '0')
                            ELSE upper(g) END
                FROM regexp_split_to_table(trim(COALESCE(r.partida, '')), '[^0-9A-Za-z]+')
                     WITH ORDINALITY AS t(g, i) WHERE g <> '' ORDER BY i), '.') END AS par
  FROM parte_registros r JOIN parte_documents d ON d.id = r.document_id
  WHERE d.is_active AND NOT d.approved AND r.deleted_at_utc IS NULL AND NOT r.es_incidencia
    AND NOT r.extra_auto AND COALESCE(r.sigrid_estado, '') = '' AND r.horas IS NOT NULL
    AND r.hora_ide IS NOT NULL AND r.obra_ide IS NOT NULL
    AND COALESCE(r.recurso_ide, r.empleado_reside) IS NOT NULL
    AND lower(trim(r.tipo_hora)) IN ('normal', 'extra')
    AND NOT EXISTS (SELECT 1 FROM parte_registros p
      WHERE p.document_id = r.document_id AND p.line_index = r.line_index
        AND p.empleado_line_no IS NOT DISTINCT FROM r.empleado_line_no
        AND p.fecha_int IS NOT DISTINCT FROM r.fecha_int
        AND p.sigrid_estado IN ('encolado', 'registrado', 'dedicacion'))
), g AS (
  SELECT document_id, fecha_int, count(*) AS n, sum(h) AS horas
  FROM l GROUP BY document_id, fecha_int, rec, tipo, hora_ide, par
  HAVING count(*) > 1 AND round(sum(h)::numeric, 2) <> 0
)
SELECT COALESCE(left(fecha_int::text, 6), 'TOTAL') AS mes, count(*) AS juntas,
       sum(n - 1) AS lineas_que_desaparecen, count(DISTINCT document_id) AS partes,
       round(sum(horas)::numeric, 2) AS horas
FROM g GROUP BY ROLLUP (left(fecha_int::text, 6)) ORDER BY 1;
```

Aproxima la regla: no mira repartos en `aplicando`.

**M1 (humano, tras desplegar sv3 y sv4, portal, obra 0404, sin aprobar nada):** 1) «+ Nuevo»: un
trabajador de prueba, día D, 4 h, partida A elegida a mano. 2) «+ Nuevo» igual con partida B.
3) En la vista de líneas, partida de la segunda ⇒ A; esperar el recálculo y recargar: una línea
de 8 h en A. 4) Deshacer: dos líneas de 4 h (A y B) y, tras el recálculo, siguen dos.
Comprobar: `SELECT id, horas, horas_orig, partida_cod FROM parte_registros WHERE document_id =
'<id>' ORDER BY line_index;` y `SELECT id, action, undone FROM undo_log WHERE action =
'juntar_lineas' ORDER BY id DESC LIMIT 3;`. Limpieza: borrar el parte desde el portal.

## 10. Decisiones

| Decisión | Opciones | Recomendado | Decidido |
|---|---|---|---|
| DA1 Qué es «pendiente» (D2) | (a) solo `sigrid_estado` vacío; (b) también `omitido`, `error`, `conflicto` y `borrado_sigrid` (no congelan, pero tienen historia en Sigrid y synckey propio) | (a) | (a), humano 2026-12-09 («1ok») |
| DA2 Alcance de cada pasada | (a) el parte del mensaje y los de su pedido; (b) todo lo activo (la primera pasada tras desplegar juntaría todo lo guardado, y bajo editores abiertos de otros partes) | (a) | (a), humano 2026-12-09 («1ok») |
| DA3 Recálculo tras partida, código de hora o editar línea | (a) seguido (parte «recalculando» ~30 s: la siguiente edición de ese parte da 409); (b) suelto, sin seguimiento (no bloquea; la junta se ve al recargar); (c) ninguno (se junta en la próxima pasada de ese parte: no cumple «tras cualquier cambio») | (b) | (b), humano 2026-12-09 («1ok») |
| DA4 La línea absorbida | (a) borrado físico, con la fila entera en la entrada de junta; (b) papelera marcada por sv3 (habría que esconderla de la papelera, de «Vaciar» y de «Restaurar») | (a) | (a), humano 2026-12-09 («1ok») |
| DA5 Cómo se lanza el barrido | (a) mensaje al worker con `tope` y `seco`, publicado por un script local de sv3; (b) script local que escribe directo en la base y luego pide recálculo; (c) ruta de administración de sv4 que publica el mensaje | (a) | sin objeto: barrido quitado (humano 2026-12-09, «quitalo») |
| DA6 A qué deshacer va unida una junta | (a) se separa al deshacer la acción anterior a ella que tocó sus partes (la que la provocó, normalmente); (b) cada junta es un paso propio de «Deshacer» (no es estable: la pasada siguiente vuelve a juntar) | (a) | (a), humano 2026-12-09 («1ok») |
| DA7 Acciones sin «Deshacer» (`+ Nuevo`, extra nueva, restaurar) | (a) su junta es definitiva hasta que se deshaga una acción anterior de ese parte; (b) darles «Deshacer» (otra feature) | (a) | (a), humano 2026-12-09 («1ok») |

## 11. Riesgos y alternativas descartadas

- **Carga de sv3.** Cada ruta nueva publica una pasada global (~30 s, serializada por el
  candado); en mañanas con una pasada cada 5–40 s la cola puede crecer. Si M1 lo muestra, se
  propone agrupar pedidos en otra feature. DA3 (a) no lo evita; (c) sí, pero incumple D1.
- **Junta en dos transacciones** (antes de `leer_pasada`): descartada; deja ~30 s un día con
  horas sumadas y extras viejas (o sin extras) visibles para aprobar.
- **Deshacer arrastra una junta ajena** (de un `+ Nuevo` sin deshacer, DA7): separa líneas que la
  pasada pedida vuelve a juntar. Sin pérdida de horas; solo una entrada de junta nueva.
- **Ids de las extras**: las de la superviviente se reutilizan; las de las absorbidas
  desaparecen (un editor abierto sobre ellas da 409 «celda cambiada», R27).
- **Reinsertar con `id` explícito** en PostgreSQL (`SERIAL`): válido y no mueve la secuencia.
- **Qué NO se hace**: juntar entre partes (fuera), barrido de lo guardado (quitado por el
  humano; M0 tras desplegar), juntar al desaprobar (se junta en la siguiente pasada de ese
  parte), cambiar F-080 en la ingesta, columnas nuevas.

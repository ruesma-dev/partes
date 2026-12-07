<!-- specs/F-057-pedido-celda-todos-los-partes/design.md -->
# F-057 · Editor de celda: el pedido de recálculo incluye todos los partes con líneas en la celda — diseño

**Nivel de rigor: `estandar`.** No cumple ningún disparador de `critico` (`CHECKPOINTS.md`, «Niveles
de rigor»): ni dinero, ni Sigrid, ni contrato público, ni puerta; solo amplía la lista de partes
del pedido de seguimiento que sv4 ya escribe en su propia base `partes` desde F-049.

> Revisado el 2026-11-30 contra `dev` 45a96db: mismo diseño que el aprobado el 2026-10-24 (sobre
> `e231fb9`), con líneas, choques y formato al día. Detalle de la revisión en `progress/spec_F-057.md`.

## 1. Servicio y límite

**Solo sv4** (`services/partes-front`). El pedido compartido lo escribe sv4 (F-043, F-049 R39):
es el único que sabe qué partes deben esperar a la pasada. sv3 ya marca terminado **todo**
documento con ese pedido (`marcar_terminado` filtra por pedido desde F-049 R41), así que un
parte más en la lista queda en espera y se libera con los demás sin tocar sv3. El mensaje, los
motivos (`edicion_celda`, `deshacer_edicion_celda`) y el contrato con sv3 no cambian.
Sin lógica gemela nueva: ninguna copia de la lista cerrada de `CLAUDE.md` se toca
(`edicion_celda.py` y `parte_repository.py` no están en ella).

## 2. Hoy (dev 45a96db)

- `guardar_celda` (`parte_repository.py` l. 2210) lee la celda con `_celda` (l. 2106) en la
  misma sesión, aplica `_exigir_reg_editable` y `_exigir_sin_recalculo` (l. 1024) a **cada**
  línea enviada (el popup manda todas las libres: R7/R12 de F-049), comprueba el reparto
  `aplicando` (R33), planifica y devuelve `documentos` = `plan.documentos` (tocados) y
  `afectadas` = `_afectadas(session, celda + creadas)` (l. 2124), que excluye las líneas de la
  celda y las incidencias.
- La ruta `POST /api/matriz/celda` (`app.py` l. 2520; pedido en l. 2562–2572) pide
  `_pedir_recalculo_compartido(documentos + afectados, …)` (l. 699), que quita repetidos, marca
  en una sentencia, publica con `document_id = ids[0]` y anula si falla (no lanza desde F-068).
- Deshacer: `undo_last` (l. 3924) llama a `_deshacer_creadas` (l. 4023; desde F-061 bloquea los
  partes de las creadas y retira el que se queda vacío), que da `document_ids` = partes de los
  snapshots y de las creadas, y `afectadas` de `_celdas_de` (l. 4076, la celda de ahora);
  `undo_last` hace `res.update(celda)` (l. 4019). La ruta `/api/undo` pide el recálculo de
  `celda_edit` en l. 1769–1776 con `document_ids + afectadas`.
- Un parte D2 de la celda sin líneas cambiadas no está en ninguna lista ⇒ sin pedido ⇒ sin
  espera ⇒ residual R-g de F-043 durante la pasada (requirements, «El hueco»).

## 3. Ficheros

**Modificar**:
- `services/partes-front/application/services/edicion_celda.py` — función pura
  `partes_restantes` (§4) e import de `Iterable` (`collections.abc`). Docstring del módulo: una
  línea con F-057.
- `services/partes-front/infrastructure/database/parte_repository.py`:
  - `guardar_celda`: tras `planificar_celda` y antes de escribir, `de_la_celda =
    list(partes_restantes((r.document_id for r in celda), plan.documentos))` (la celda leída
    en la sesión; las creadas van al parte de la plantilla, que ya es tocado). Se devuelve en
    la clave nueva `de_la_celda`; `vacio` gana `"de_la_celda": []` (R6, R12). Docstring F-057.
  - `_deshacer_creadas`: tras `_celdas_de`, `de_la_celda = list(partes_restantes((r.document_id
    for r in celda), documentos))` y se añade al dict que devuelve (R13, R14); la tupla sigue
    siendo `(campos, omitidas)` (los tests de F-061 la llaman directamente). `_celdas_de` suma a
    la celda de ahora (sin papelera ni incidencias) las propias líneas de la entrada, incluidas
    las creadas recién mandadas a la papelera; sus partes ya están en `documentos`, así que
    `partes_restantes` las descarta sin filtro extra.
- `services/partes-front/interface_adapters/web/app.py`:
  - `POST /api/matriz/celda`: `ids = res["documentos"] + res["de_la_celda"] + afectados` para
    `_pedir_recalculo_compartido` (R1, R2) y `de_la_celda=%s` en el INFO `[celda] guardada`
    (R11). La respuesta JSON no cambia (R10). Docstring: «y los demás partes de la celda».
  - `/api/undo` en `celda_edit`: `ids = document_ids + de_la_celda + afectadas` (R13). La
    respuesta lleva `de_la_celda` porque `res.update(celda)` ya la copia (R14).
- `docs/ARCHITECTURE.md` — semántica 3 (párrafo F-049, l. 275: «en los partes tocados» ⇒
  «en todos los partes con líneas en la celda (F-057)») y semántica 10 (l. 482–483: «Desde
  F-049 también esperan…» añade «y los demás partes de la misma celda (F-057)»).

**Crear**:
- `services/partes-front/tests/test_f057_pedido_celda.py` (§6).

**No se tocan**: sv3 entero (incluido `recalculo_seguimiento.py` y `despacho.py`), sv5, sv1, sv2;
`static/app.js`, `static/styles.css`, `templates/*`; `planificar_celda`, `PlanCelda`,
`plantilla`, `validar_horas`; `_celda`, `_afectadas`, `_celdas_de`, `otras_de_celda`,
`contexto_celda`, `_crear_en_celda`, `undo_last`, `documentos_de_los_dias`;
`marcar_recalculo_pedido_compartido`, `anular_recalculo_pedido_compartido`,
`_pedir_recalculo_compartido`, `_pedir_recalculo_seguido`; `_exigir_sin_recalculo`,
`congelacion.py`, `orm_models.py` (las dos copias), `seguimiento_recalculo.py`,
`recalculo_publisher.py`; `GET /api/matriz/celda/otras`; los tests existentes (ninguno compara
`documentos` de `guardar_celda`, la respuesta del POST ni la de deshacer como dict entero; el
INFO se comprueba por trozos; `test_f049_r22` mira `set(cuerpo)` del POST, que no cambia). Si un
test existente falla, **PARA** y `blocked`: no se adapta.

## 4. Núcleo puro · `application/services/edicion_celda.py`

```python
def partes_restantes(documentos: Iterable[str | None],
                     incluidos: Iterable[str]) -> tuple[str, ...]:
    """F-057 (R15): los partes de `documentos` que no están en `incluidos`,
    sin repetir, sin vacíos y en orden de aparición."""
```

Capa `application/services` (puro: sin ORM ni sesión, como el resto del módulo). Las líneas
de `_celda` vienen ordenadas por `id`, así que el orden de aparición es el de la primera línea
de cada parte (glosario, «resto de la celda»). Reutiliza `_sin_repetir` (l. 133), que no quita
vacíos: el filtro de `None` y `""` es de `partes_restantes`.

## 5. Por qué así (y no de otra forma)

- **No se toca `PlanCelda.documentos`**: significa «partes que se escriben» y alimenta el
  `document_id` del mensaje (el primer tocado) y el INFO; meter ahí partes no escritos lo
  confundiría y obligaría a cambiar tests del núcleo de F-049. Clave aparte (DA5-A).
- **Ni `_afectadas`**: su contrato (R38) es «otras obras del mismo día», lo que pinta el popup
  con enlaces (R36, R37). El resto de la celda es de **esta** obra: el usuario ya está en su
  página y, al recargar (F-049 R8), el servidor pinta esas filas en espera (F-043). Sin aviso
  nuevo (DA3-A).
- **Ni `documentos_de_los_dias`** (F-052 R23, 2026-11-03, posterior a la spec; la usan F-085 y la
  spec de F-081): da los partes activos con alguna línea activa de ese (recurso, fecha), de
  cualquier obra, **incidencias incluidas**. Cubriría a D2, pero también al parte que solo tiene
  una incidencia ese día: con el escenario E12 de F-049 devuelve `['d-v', 'd-x', 'd-y']`, y
  `test_f049_e12a_r39` exige que `d-v` no reciba el pedido. Reutilizarla obligaría a cambiar ese
  test (el contrato R38/R39 de F-049) o a filtrar incidencias en una función de cuatro usuarios.
  Además lee en otra sesión tras el commit, y la celda ya está leída en la de la escritura.
- **Congelados incluidos** (DA1-A): mismo criterio que las afectadas congeladas (F-049 §8:
  «su documento recibe P, seguimiento sin guarda»). sv3 no reescribe sus líneas congeladas, así
  que la espera de un parte todo congelado es inocua: sus ediciones ya dan 409 por congelación
  y «Aplicar» de F-046 ya espera por el tocado del mismo grupo.
- **Guarda de espera**: no cambia. R8 ya se cumple (toda línea libre enviada pasa por
  `_exigir_sin_recalculo` en la misma sesión que escribe). Un parte todo congelado no pasa por
  ella (sus líneas no se envían) y su pedido se sustituye (R9, DA4-A), igual que un afectado
  hoy: como cada pasada es completa, la del pedido viejo o la del nuevo deja los datos bien y
  la marca condicional de sv3 (F-043 R32) evita marcar lo que no toca.
- **Deshacer con la celda de ahora** (DA2-A): `_celdas_de` ya la calcula para `afectadas`;
  coherente con F-049 R26 («de ese momento»).

## 6. Tests · `tests/test_f057_pedido_celda.py` (nombres `test_f057_rN_…`)

Sin red ni PostgreSQL: SQLite de `tests/dobles.py`, cola y Sigrid falsos. Reutiliza por import
de `tests.test_f049_guardar_celda` los fixtures `entorno` y `montaje` y los ayudantes `_doc`,
`_reg`, `_post`, `_undo`, `_fila`, `_seguimiento`, `_poner_pedido`, `_undos`, `ColaFake` y las
constantes (sin copiarlos; comprobado que existen en 45a96db). Escenarios nuevos en el propio
fichero: `_dos_partes_libres` (E1: `d-y` 2 extra y `d-y2` 8 ord., obra Y), `_con_congelado`
(E2), `_con_otra_obra` (E3, `d-x` en X), `_con_papelera` (E4), `_dos_solo_extra` (E5),
`_con_incidencia` (E10: `d-v` con una V del recurso ese día). DNIs y nombres sintéticos.

- Núcleo (R15): orden de aparición, repetidos, `None` y vacíos fuera, incluidos fuera, todo
  incluido ⇒ `()`.
- R1, R2, R12 (E1): mismo pedido en `d-y` y `d-y2`, UN mensaje con `document_id = "d-y"`;
  `guardar_celda` directo devuelve `documentos == ["d-y"]` y `de_la_celda == ["d-y2"]`.
- R3 (E2), R4 (E4: `d-y2` sin pedido y `de_la_celda == []`; E10: `d-v` sin pedido), E3 (`d-x`
  con P y en `afectadas`; `d-y2` con P y fuera de `afectadas`), E5 (plantilla `d-y`, `d-y2` con P).
- R5 (E8): `ColaFake(error=…)` ⇒ `d-y` y `d-y2` sin pedido; con `al_enviar` que pone Q en
  `d-y2`, Q se conserva.
- R6: guardado sin cambios ⇒ nadie con pedido y `de_la_celda == []`.
- R7: tras E1, `PATCH /api/registros/{id de d-y2}` ⇒ 409 `MOTIVO_RECALCULANDO`, horas intactas.
- R8 (E6, caracterización: verde desde el principio, se declara en el informe): Q en `d-y2`
  ⇒ 409 y nada escrito, sin undo ni mensaje.
- R9 (E7): `d-y2` aprobado con Q ⇒ 200 y `d-y2` pasa a P.
- R10: claves de la respuesta del POST == `{ok, editadas, creadas, recalculo, afectadas}` y
  `afectadas == []` en E1.
- R11: INFO con `de_la_celda=` y `d-y2`; sin nombre, leído, DNI ni `WK`.
- R13, R14 (E9): deshacer E1 ⇒ mismo pedido nuevo en `d-y` y `d-y2`, un mensaje con motivo
  `deshacer_edicion_celda`, `document_ids == ["d-y"]`, `de_la_celda == ["d-y2"]`; deshacer
  con la creada de E5 a la papelera no la cuenta dos veces; deshacer otra acción (p. ej. un
  `PATCH`) no lleva `de_la_celda`.
- R16: sin test nuevo; lo comprueba el reviewer con `git diff --stat dev...HEAD` (solo los
  ficheros de §3) y la suite entera de sv4 y sv3 en verde.

## 7. Verificaciones manuales

- **M1 · líder, solo lectura, antes de T2** (cuántas celdas tienen varios partes; si da 0,
  la feature sigue valiendo para las que vengan, pero se anota). En la base `partes`:
  ```
  psql -X -v ON_ERROR_STOP=1 -c "SELECT COUNT(*) AS celdas, MAX(n) AS max_partes FROM (SELECT r.obra_ide, r.recurso_ide, r.fecha_int, COUNT(DISTINCT r.document_id) AS n FROM parte_registros r JOIN parte_documents d ON d.id = r.document_id WHERE d.is_active AND r.deleted_at_utc IS NULL AND NOT r.es_incidencia AND r.recurso_ide IS NOT NULL GROUP BY 1, 2, 3 HAVING COUNT(DISTINCT r.document_id) > 1) t" "host=<servidor> dbname=partes user=<usuario> sslmode=require"
  ```
  Aproxima la celda por (obra, recurso, día): la clave `rec-` de F-050; en obras agrupadas
  (F-072) la celda es por entrada, así que sobrecuenta un poco. Solo recuentos.
- **Despliegue** (lo lanza el humano, desde `infra/`): `.\redeploy_partes.ps1 -Solo sv4`. El sv3
  de F-049 (R41) ya está activo: el despliegue del 2026-11-28 subió todo `dev`. Sin variable de
  entorno nueva.
- **M2 · humano, tras desplegar sv4**: en la obra de pruebas 0404, con dos partes del mismo día
  y trabajador (en una obra real, solo con su autorización expresa), cambiar solo la línea de
  uno y, mientras recalcula, comprobar que las filas del otro salen en espera; luego
  «Deshacer». Solo lectura, con los dos ids de documento:
  ```
  psql -X -v ON_ERROR_STOP=1 -c "SELECT id, recalculo_pedido_id, recalculo_terminado_id FROM parte_documents WHERE id IN ('<doc 1>', '<doc 2>')" "host=<servidor> dbname=partes user=<usuario> sslmode=require"
  ```
  Esperado: el mismo `recalculo_pedido_id` en los dos y, tras la pasada, `recalculo_terminado_id`
  igual a él en los dos. En el log de sv4, `[celda] guardada … de_la_celda=['<doc 2>']`.

## 8. Frontera

**¿Cruza la frontera del proyecto? No.** Ni endpoint nuevo, ni tabla, ni variable de entorno, ni
base compartida a nivel de servidor (solo columnas de seguimiento de la base `partes` que F-049 ya
escribe), ni mensaje distinto a sv3. `azure-apps/partes.md` **no cambia**: ya dice (l. 128 y
l. 499, leído el 2026-11-30 en 76c5629) «en los partes de la celda y en los de otras obras»;
F-057 hace verdad ese texto. El reviewer lo confirma.

## 9. Decisiones

| Decisión | Opciones | Recomendado | Decidido |
|---|---|---|---|
| DA1 ¿Qué partes de la celda? | (a) todos, congelados incluidos; (b) solo los que tengan alguna línea libre en la celda; (c) nada, aceptar el residual R-g | (a): una sola regla, la misma que las afectadas; la espera de un congelado es inocua (§5) | (a) · humano 2026-10-24 |
| DA2 ¿También al deshacer? | (a) sí, con la celda en el momento de deshacer; (b) solo al guardar | (a): deshacer pide la misma pasada y tiene el mismo hueco | (a) · humano 2026-10-24 |
| DA3 ¿Avisar en el popup? | (a) no; (b) añadir al aviso de R36/R37 «y estos otros partes de esta obra» (toca `app.js`, sus tests y la respuesta del POST) | (a): es la misma obra; tras recargar sus filas salen en espera (F-043) | (a) · humano 2026-10-24 |
| DA4 Parte todo congelado y en espera con otro pedido | (a) el pedido nuevo lo sustituye sin 409, como un afectado; (b) 409 «espera a que termine» | (a): cada pasada es completa (§5) | (a) · humano 2026-10-24 |
| DA5 Forma en el repositorio | (a) clave nueva `de_la_celda` en `guardar_celda` y en deshacer, `documentos` y `document_ids` intactos; (b) ampliar `documentos` y `document_ids` | (a): el INFO distingue lo escrito de lo que solo espera y no se toca ningún test de F-049. Revisada el 2026-11-30: `documentos_de_los_dias` no es una tercera vía gratis (§5) | (a) · humano 2026-10-24 |

## 10. Riesgos y choques

- **F-081** (`todo`, `critico`, spec en revisión en `partes-wt-f081`): toca `parte_repository.py`
  (métodos nuevos `lineas_para_edicion`, `aplicar_edicion_sigrid`), `app.py` (rutas nuevas) y
  `congelacion.py` (solo el texto de `MOTIVO_LINEA_REGISTRADA`); deja la matriz de F-049 con 🔒
  en las registradas. Sin hunks comunes con §3: choque solo de desplazamiento. La que entre
  después en `dev` integra y comprueba con `git merge-tree`. Choques textuales habituales en
  `features.json`, `progress/current.md` y `BACKLOG.md` (este se regenera con `init.sh`).
- **F-047** (`done`): un parte **nuevo** en espera (pedido = su id) del resto de la celda tiene
  líneas libres ⇒ 409 por R8; nunca se sustituye su pedido (un parte nuevo no está congelado).
- **Cola caída con un congelado que tenía Q** (R9 + R5): se sustituye Q por P y, al anular,
  queda sin pedido: sale de espera antes de la pasada de Q. Ya pasa hoy con un afectado
  congelado (F-049); sus líneas no se editan (congeladas) y la pasada completa de Q lo deja bien.
- **Más partes en espera** tras guardar: los de la misma celda, ~30 s (una pasada, F-049).
- Descartadas: meter el resto en `PlanCelda` (cambiaría el núcleo y sus tests sin ganancia);
  ampliar `_afectadas` (rompe R38 y el popup); reutilizar `documentos_de_los_dias` (§5); tocar
  sv3 (no hace falta, R41).

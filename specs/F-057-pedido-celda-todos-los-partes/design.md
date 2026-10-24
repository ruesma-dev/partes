<!-- specs/F-057-pedido-celda-todos-los-partes/design.md -->
# F-057 · Editor de celda: el pedido de recálculo incluye todos los partes con líneas en la celda — diseño

## 1. Servicio y límite

**Solo sv4** (`services/partes-front`). El pedido compartido lo escribe sv4 (F-043, F-049 R39):
es el único que sabe qué partes deben esperar a la pasada. sv3 ya marca terminado **todo**
documento con ese pedido (`marcar_terminado` filtra por pedido desde F-049 R41), así que un
parte más en la lista queda en espera y se libera con los demás sin tocar sv3. El mensaje, los
motivos (`edicion_celda`, `deshacer_edicion_celda`) y el contrato con sv3 no cambian.
Sin lógica gemela nueva: ninguna copia de la lista cerrada de `CLAUDE.md` se toca.

## 2. Hoy (dev `e231fb9`)

- `guardar_celda` (`parte_repository.py`, ~l. 1951) lee la celda con `_celda` en la misma
  sesión, aplica `_exigir_reg_editable` y `_exigir_sin_recalculo` a **cada** línea enviada (el
  popup manda todas las libres: R7/R12 de F-049), planifica y devuelve `documentos` =
  `plan.documentos` (tocados) y `afectadas` = `_afectadas(session, celda + creadas)`, que
  excluye las líneas de la celda.
- La ruta (`app.py`, ~l. 2303) pide `_pedir_recalculo_compartido(documentos + afectados, …)`,
  que quita repetidos, marca en una sentencia, publica con `document_id = ids[0]` y anula si
  falla. Deshacer (`_deshacer_creadas`, ~l. 3208; ruta ~l. 1643) da `document_ids` = partes de
  los snapshots y de las creadas, y `afectadas` de `_celdas_de` (la celda de ahora).
- Un parte D2 de la celda sin líneas cambiadas no está en ninguna lista ⇒ sin pedido ⇒ sin
  espera ⇒ residual R-g de F-043 durante la pasada (requirements, «El hueco»).

## 3. Ficheros

**Modificar**:
- `services/partes-front/application/services/edicion_celda.py` — función pura
  `partes_restantes` (§4). Docstring del módulo: una línea con F-057.
- `services/partes-front/infrastructure/database/parte_repository.py`:
  - `guardar_celda`: tras `planificar_celda` y antes de escribir, `de_la_celda =
    list(partes_restantes((r.document_id for r in celda), plan.documentos))` (la celda leída
    en la sesión; las creadas van al parte de la plantilla, que ya es tocado). Se devuelve en
    la clave nueva `de_la_celda`; `vacio` gana `"de_la_celda": []` (R6, R12). Docstring F-057.
  - `_deshacer_creadas`: tras `_celdas_de`, `de_la_celda = list(partes_restantes((r.document_id
    for r in celda), documentos))` y se añade a lo que devuelve (R13, R14). `_celdas_de` suma a
    la celda de ahora (sin papelera ni incidencias) las propias líneas de la entrada, incluidas
    las creadas recién mandadas a la papelera; sus partes ya están en `documentos`, así que
    `partes_restantes` las descarta sin filtro extra.
- `services/partes-front/interface_adapters/web/app.py`:
  - `POST /api/matriz/celda`: `ids = res["documentos"] + res["de_la_celda"] + afectados` para
    `_pedir_recalculo_compartido` (R1, R2) y `de_la_celda=%s` en el INFO `[celda] guardada`
    (R11). La respuesta JSON no cambia (R10).
  - `/api/undo` en `celda_edit`: `ids = document_ids + de_la_celda + afectadas` (R13). La
    respuesta lleva `de_la_celda` porque `res.update(celda)` ya la copia (R14).
- `docs/ARCHITECTURE.md` — semántica 3 (párrafo F-049, ~l. 205: «en los partes tocados» ⇒
  «en todos los partes con líneas en la celda») y semántica 10 (~l. 292: «Desde F-049 también
  esperan…» añade «y los demás partes de la misma celda (F-057)»).

**Crear**:
- `services/partes-front/tests/test_f057_pedido_celda.py` (§6).

**No se tocan**: sv3 entero (incluido `recalculo_seguimiento.py`), sv5, sv1, sv2;
`static/app.js`, `static/styles.css`, `templates/*`; `planificar_celda`, `PlanCelda`,
`plantilla`, `validar_horas`; `_celda`, `_afectadas`, `_celdas_de`, `otras_de_celda`,
`contexto_celda`, `_crear_en_celda`; `marcar_recalculo_pedido_compartido`,
`anular_recalculo_pedido_compartido`, `_pedir_recalculo_compartido`,
`_pedir_recalculo_seguido`; `_exigir_sin_recalculo`, `congelacion.py`, `orm_models.py`
(las dos copias), `seguimiento_recalculo.py`, `recalculo_publisher.py`; `GET
/api/matriz/celda/otras`; los tests existentes (ninguno compara `documentos` de
`guardar_celda`, la respuesta del POST ni la de deshacer como dict entero; el INFO se
comprueba por trozos). Si un test existente falla, **PARA** y `blocked`: no se adapta.
- `PycharmProjects/azure-apps/partes.md`: **no cambia**. Ya dice (l. 60 y 353) «en los partes
  de la celda y en los de otras obras»; F-057 hace verdad ese texto. El reviewer lo confirma.

## 4. Núcleo puro · `application/services/edicion_celda.py`

```python
def partes_restantes(documentos: Iterable[str | None],
                     incluidos: Iterable[str]) -> tuple[str, ...]:
    """F-057 (R15): los partes de `documentos` que no están en `incluidos`,
    sin repetir, sin vacíos y en orden de aparición."""
```

Capa `application/services` (puro: sin ORM ni sesión, como el resto del módulo). Las líneas
de `_celda` vienen ordenadas por `id`, así que el orden de aparición es el de la primera línea
de cada parte (glosario, «resto de la celda»). Reutiliza `_sin_repetir`.

## 5. Por qué así (y no de otra forma)

- **No se toca `PlanCelda.documentos`**: significa «partes que se escriben» y alimenta el
  `document_id` del mensaje (el primer tocado) y el INFO; meter ahí partes no escritos lo
  confundiría y obligaría a cambiar tests del núcleo de F-049. Clave aparte (DA5-A).
- **Ni `_afectadas`**: su contrato (R38) es «otras obras del mismo día», lo que pinta el popup
  con enlaces (R36, R37). El resto de la celda es de **esta** obra: el usuario ya está en su
  página y, al recargar (F-049 R8), el servidor pinta esas filas en espera (F-043). Sin aviso
  nuevo (DA3-A).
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
`_reg`, `_post`, `_undo`, `_fila`, `_seguimiento`, `_poner_pedido`, `ColaFake` y las
constantes (sin copiarlos). Escenarios nuevos en el propio fichero: `_dos_partes_libres` (E1:
`d-y` 2 extra y `d-y2` 8 ord., obra Y), `_con_congelado` (E2), `_con_otra_obra` (E3, `d-x` en
X), `_con_papelera` (E4), `_dos_solo_extra` (E5). DNIs y nombres sintéticos.

- Núcleo (R15): orden de aparición, repetidos, `None` y vacíos fuera, incluidos fuera, todo
  incluido ⇒ `()`.
- R1, R2, R12 (E1): mismo pedido en `d-y` y `d-y2`, UN mensaje con `document_id = "d-y"`;
  `guardar_celda` directo devuelve `documentos == ["d-y"]` y `de_la_celda == ["d-y2"]`.
- R3 (E2), R4 (E4: `d-y2` sin pedido y `de_la_celda == []`), E3 (`d-x` con P y en
  `afectadas`; `d-y2` con P y fuera de `afectadas`), E5 (plantilla `d-y`, `d-y2` con P).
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

- **M1 · líder, solo lectura, antes de T1** (cuántas celdas tienen varios partes; si da 0,
  la feature sigue valiendo para las que vengan, pero se anota). En la base `partes`:
  ```
  psql -X -v ON_ERROR_STOP=1 -c "SELECT COUNT(*) AS celdas, MAX(n) AS max_partes FROM (SELECT r.obra_ide, r.recurso_ide, r.fecha_int, COUNT(DISTINCT r.document_id) AS n FROM parte_registros r JOIN parte_documents d ON d.id = r.document_id WHERE d.is_active AND r.deleted_at_utc IS NULL AND NOT r.es_incidencia AND r.recurso_ide IS NOT NULL GROUP BY 1, 2, 3 HAVING COUNT(DISTINCT r.document_id) > 1) t" "host=<servidor> dbname=partes user=<usuario> sslmode=require"
  ```
  Aproxima la celda por (obra, recurso, día): la clave `rec-` de F-050. Solo recuentos.
- **Despliegue** (lo lanza el humano, desde `infra/`): `.\redeploy_partes.ps1 -Solo sv4`, con
  la revisión de sv3 de F-049 ya activa (si F-049 aún no está desplegada, en el mismo
  despliegue: primero `-Solo sv3`, comprobar la revisión activa, luego `-Solo sv4`). Sin
  variable de entorno nueva.
- **M2 · humano, tras desplegar sv4**: en una celda con dos partes de la obra (de no haber,
  la obra de pruebas 0404 con dos partes del mismo día y trabajador), cambiar solo la línea de
  uno y, mientras recalcula, comprobar que las filas del otro salen en espera; luego
  «Deshacer». Solo lectura, con los dos ids de documento:
  ```
  psql -X -v ON_ERROR_STOP=1 -c "SELECT id, recalculo_pedido_id, recalculo_terminado_id FROM parte_documents WHERE id IN ('<doc 1>', '<doc 2>')" "host=<servidor> dbname=partes user=<usuario> sslmode=require"
  ```
  Esperado: el mismo `recalculo_pedido_id` en los dos y, tras la pasada, `recalculo_terminado_id`
  igual a él en los dos. En el log de sv4, `[celda] guardada … de_la_celda=['<doc 2>']`.

## 8. Decisiones abiertas (DA) — pendientes del humano

- **DA1 · ¿Qué partes de la celda?** A: todos, congelados incluidos (**recomendada**: una sola
  regla, la misma que las afectadas; la espera de un congelado es inocua, §5). B: solo los que
  tengan alguna línea libre en la celda (evita pintar en espera un parte aprobado, pero añade
  una excepción que las afectadas no tienen). C: no hacer nada y aceptar el residual R-g.
- **DA2 · ¿También al deshacer?** A: sí, con la celda en el momento de deshacer
  (**recomendada**: deshacer pide la misma pasada y tiene el mismo hueco). B: solo al guardar.
- **DA3 · ¿Avisar en el popup?** A: no (**recomendada**: es la misma obra; tras recargar sus
  filas salen en espera, F-043). B: añadir al aviso de R36/R37 «y estos otros partes de esta
  obra», lo que obliga a tocar `app.js`, sus tests y la respuesta del POST.
- **DA4 · Parte todo congelado y en espera con otro pedido.** A: el pedido nuevo lo sustituye
  sin 409, como un afectado (**recomendada**: cada pasada es completa, §5). B: 409 «espera a que
  termine» (más estricto que con las afectadas, sin ganancia en los datos).
- **DA5 · Forma en el repositorio.** A: clave nueva `de_la_celda` en `guardar_celda` y en
  deshacer; `documentos` y `document_ids` intactos (**recomendada**: el INFO distingue lo escrito
  de lo que solo espera y no se toca ningún test de F-049). B: ampliar `documentos` y
  `document_ids` (menos código, pero mezcla los dos significados).

Con otra respuesta que la recomendada, el spec-author ajusta requirements y design antes de T1.

## 9. Riesgos y choques

- **F-060** (`in_progress`, worktree `partes-wt-f060`, campaña de mutación en curso; no se
  toca): cambia el mismo `parte_repository.py` (sustituye `_rol_incidencia` por
  `_roles_de_racha`, hunks en ~l. 2098–2600 de dev) y `app.py` (~l. 2761), y añade texto en
  `docs/ARCHITECTURE.md` tras la semántica 4 (~l. 214). F-057 toca ~l. 1951–2025 y ~3208–3240
  del repositorio, ~l. 1643 y ~2303 de `app.py` y las l. ~205 y ~292 de `ARCHITECTURE.md`:
  sin hunks solapados, choque solo de desplazamiento. Si F-060 entra antes en `dev`, T1 rebasa
  y comprueba con `git merge-tree`. Choques textuales habituales en `features.json`,
  `progress/current.md` y `BACKLOG.md` (este se regenera con `bash harness/init.sh`).
- **F-047** (`spec_ready`): amplía `_exigir_sin_recalculo` (parte nuevo, pedido = su id); F-057
  no lo toca. Un parte nuevo libre en espera en la celda ⇒ 409 por R8; ninguno se sustituye.
- **Cola caída con un congelado que tenía Q** (R9 + R5): se sustituye Q por P y, al anular,
  queda sin pedido: sale de espera antes de la pasada de Q. Ya pasa hoy con un afectado
  congelado (F-049); sus líneas no se editan (congeladas) y la pasada completa de Q lo deja bien.
- **Más partes en espera** tras guardar: los de la misma celda, ~30 s (una pasada, F-049).
- Descartadas: meter el resto en `PlanCelda` (cambiaría el núcleo y sus tests sin ganancia);
  ampliar `_afectadas` (rompe R38 y el popup); tocar sv3 (no hace falta, R41).

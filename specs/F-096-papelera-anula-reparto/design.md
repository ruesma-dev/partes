<!-- specs/F-096-papelera-anula-reparto/design.md -->
# F-096 · Diseño técnico

**Rigor: `critico`.** Disparador 2 de «Niveles de rigor» (`CHECKPOINTS.md`): escribe en
producción, en la base `partes` (`reparto_pendiente.estado`), y protege la única escritura que
edita horas ya registradas en Sigrid (`/api/reajuste/ejecutar` de sv5, F-046), que pasa a nómina
y coste de obra. Carreras entre sv4 (varias réplicas) y sv3 (pasada bajo candado).

## 1. Servicios, límite y frontera

- **sv4** (`services/partes-front`): anula el reparto al sacar una línea del grupo, rechaza el
  borrado con un reajuste en curso, pide el recálculo y hace «Aplicar» en una transacción
  bloqueada que compara con la foto. Ya escribe estados de `reparto_pendiente` por CAS
  (F-046); F-096 le añade una transición (`pendiente`/`rechazado` → `obsoleto`).
- **sv3** (`services/partes-persistencia`): escribe la foto al proponer y no crea un pendiente
  con líneas ya fuera. Sigue siendo el único que calcula reparto, firma y propuesta.
- **Límite**: la firma de sv3 NO se copia a sv4 (D3). La foto la escribe sv3 y sv4 solo
  compara columnas guardadas con ella: no nace código gemelo y la lista cerrada de `CLAUDE.md`
  no crece. sv5 no cambia.
- **¿Cruza la frontera del proyecto?** **Sí, solo en lo documental.** Ni endpoint externo, ni
  variable, ni esquema, ni recurso compartido nuevos: la base propia `partes` (nada a nivel de
  servidor) y `q-persistencia` con el mismo mensaje. Pero `azure-apps/partes.md` dice quién
  escribe `reparto_pendiente` («sv4 —decisión, por CAS—») y lista los motivos de «recalcular»:
  se añade la anulación de sv4 y el motivo `anula_reparto` (T15: `git -C … pull --rebase`
  antes, commit aparte en `azure-apps`, push del humano).

## 2. Lo que hay hoy (código y base de producción, 2026-12-22, solo lectura)

- **H1.** `iniciar_aplicacion` (sv4) ya rechaza si falta una línea de `ids_grupo` («faltan
  líneas del día»). Reparto 3: `ids_grupo` = [24995, 25000, 25663]; con 25663 en la papelera,
  «Aplicar» daba 409. El caso real no llegó a escribir en Sigrid.
- **H2.** Pero esa comprobación va en una sesión y el CAS a `aplicando` en otra, sin bloqueo:
  un borrado entre las dos deja pasar el reajuste a sv5 con la línea ya borrada.
- **H3.** `borrar_linea` no mira repartos ni pide recálculo (F-089 §1 lo dejó así). El reparto
  sigue `pendiente` hasta la siguiente pasada: el preflight trae el aviso, excluye las líneas del
  día (F-046 R32) y aprobar el parte lo rechaza la R36 de F-046.
- **H4.** sv3 deja fuera del grupo las líneas de la papelera y las de partes inactivos
  (`_reclasificar_extras_jornada`), así que la firma cambia y la pasada lo pasa a `obsoleto`
  (R13 de F-046). Cualquier recálculo es una pasada completa (`despacho._recalcular`).
- **H5.** La firma de sv3 se calcula sobre la vista con las extras automáticas de lo libre ya
  revertidas en memoria (F-069): sv4 no puede rehacerla leyendo la base (D3 c).
- **H6.** Una línea de un grupo con reparto que vaya a la papelera es siempre libre: las
  congeladas no se pueden borrar (`_exigir_reg_editable`, F-004).
- **H7.** Producción: 3 filas en `reparto_pendiente`. Ids 1 (09-10) y 2 (16-10) `pendiente`, sin
  foto; id 3 `obsoleto`. El 2 tiene en su grupo una línea libre de la 0721 (25650, 4 h) del
  mismo tipo que la del caso real (M3). La 25665 de la ficha ya no existe en `parte_registros`.

## 3. Flujo

```
borrar (sv4, una transacción):
  bloquear partes de las líneas que salen ─► ¿alguna en ids_grupo de un `aplicando`? ─sí─► 409
        └─no─► marcar papelera / parte inactivo ─► CAS pendiente|rechazado ─► obsoleto (+anulado)
        ─► commit ─► recálculo `anula_reparto` (R10) ─► respuesta con repartos_anulados
Aplicar (sv4, una transacción): bloquear partes del grupo ─► comprobaciones F-046 + foto +
        espera ─► CAS ─► aplicando + reservas ─► commit ─► sv5 (fuera) ─► cerrar_aplicacion
sv3 (pasada): proponer ─► cambios con foto ─► guardar: ¿ids_grupo activos? ─no─► descartado
```

Las dos transacciones de sv4 toman el mismo bloqueo (`FOR UPDATE` de `parte_documents`, por id
ascendente) sobre el parte de la línea borrada, que está en `ids_grupo`: se serializan (R18).

## 4. Ficheros sv4 (`services/partes-front`)

- **Modificar `application/services/reparto_aviso.py`** (puro):
  - `ESTADOS_ANULABLES = (ESTADO_PENDIENTE, ESTADO_RECHAZADO)`; `MOTIVO_BORRAR_APLICANDO`
    («hay un reajuste de reparto en Sigrid en curso o sin confirmar en ese día: vuelve a pulsar
    «Aplicar» o espera»); `class RepartoEnCursoError(CongeladoError)` (409 por el manejador de
    siempre).
  - `repartos_afectados(filas, ids_salen) -> tuple[list[int], list[int]]`: `(anulables, en_curso)`
    de las filas (`id`, `estado`, `ids_grupo`) con algún id de `ids_salen` en `ids_grupo` (R4, R5).
  - `diferencia_foto(foto, actuales) -> str | None`: la primera línea que difiere o falta, con su
    motivo; `None` si todo coincide (R16). `actuales[id]` = `{horas, tipo_hora, sigrid_estado}`.
- **Modificar `infrastructure/database/parte_repository.py`**:
  - `_anular_por_salida(session, regs, *, actor, accion) -> AnulacionReparto` (dataclass
    `reparto_ids`, `documentos_restantes`): lee con `_filas_reparto` los repartos `pendiente`,
    `rechazado` y `aplicando` de las claves de `regs`, aplica `repartos_afectados`; con alguno en
    curso lanza `RepartoEnCursoError`; si no, CAS a `obsoleto` (`actualizado_at_utc`,
    `resultado.anulado` = `{por, at_utc, accion, registro_ids}`, R9) y devuelve los partes con
    líneas activas que quedan en esos grupos. Se llama con los partes ya bloqueados y ANTES de
    marcar la papelera (si lanza, no se escribe nada).
  - Lo llaman, dentro de su transacción: `borrar_linea`, `delete_document`, `soft_delete_obra`,
    `soft_delete_worker`, `_deshacer_creadas`, `_deshacer_reactivados`, `hard_delete_registro`
    y `hard_delete_document` (solo si la línea o el parte seguían activos, R3).
    `delete_document`, `soft_delete_obra`, los dos borrados definitivos y
    `_deshacer_reactivados` (que pasa de `staticmethod` a método para recibir el actor) ganan
    `_bloquear_documentos` antes de sus guardas (R8).
  - Retorno: `borrar_linea` y `undo_last` añaden `repartos_anulados` y `recalcular` a su dict;
    `delete_document`, `soft_delete_obra`, `soft_delete_worker` y los borrados definitivos
    devuelven además la `AnulacionReparto` (tupla ampliada; se adaptan sus llamadores y los
    tests que desempaquetan, sin cambiar lo que ya comprueban).
  - `iniciar_aplicacion` (R15–R17): una sola sesión. Bloquea los partes de las líneas activas
    del grupo y de `ids_grupo`; hace las comprobaciones de hoy, la foto (`diferencia_foto` sobre
    los ids de la foto; sin foto, WARNING y sigue) y la de espera con los partes ya bloqueados;
    CAS y reservas; un solo `commit`. Los mensajes de 409 de hoy no cambian.
- **Modificar `infrastructure/persistencia/recalculo_publisher.py`**: `MOTIVO_ANULA_REPARTO =
  "anula_reparto"`.
- **Modificar `interface_adapters/web/app.py`**: `api_registro_delete`, `delete_document`,
  `api_obra_delete`, `api_trabajador_delete`, `api_registro_hard` y `api_documento_hard` piden el
  recálculo de R10 con `_pedir_recalculo_compartido` / `_pedir_recalculo_suelto` y añaden
  `repartos_anulados` y `recalculo` (R11); `delete_document` captura `RepartoEnCursoError` como
  ya captura `CongeladoError` y su mensaje dice «reajuste de reparto anulado» si lo hubo. `/api/undo`
  solo añade `repartos_anulados` (R10: ya pide su recálculo). Actor de `_actor(request)` (F-017).
- **Modificar `infrastructure/database/orm_models.py`**: solo el docstring de los estados (R26).
- **Tests nuevos**: `tests/test_f096_anular.py` (R1–R11, R13, R14), `test_f096_caso_real.py`
  (R12), `test_f096_aplicar.py` (R15–R18), `test_f096_reparto_aviso.py` (puros: R4, R16, R19),
  `test_f096_carrera_pg.py` (R18 con dos hilos contra PostgreSQL real; se salta sin
  `PG_TEST_URL`: MANUAL M2). SQLite de `dobles.py` para el resto (el `FOR UPDATE` desaparece al
  compilar, así que la serialización se prueba con espías del bloqueo y con M2).

## 5. Ficheros sv3 (`services/partes-persistencia`)

- **Modificar `application/services/recurso_conciliador.py`**: `_cambios_reparto(p, regs,
  hora_ext)` añade `foto` (R20): `{str(id): {"horas", "tipo_hora", "sigrid_estado"}}` por id de
  `ids_grupo`, con las `horas_norm` de `p.ajustes` para las ordinarias libres ajustadas (las que
  `escribir_pasada` deja escritas como `horas`) y las leídas para el resto. Si `escribir_pasada`
  deja intacta una pareja porque cambió durante la pasada (huellas de F-069), la foto no
  coincide y «Aplicar» da 409: falla cerrado, que es lo seguro. `_guardar_repartos` pasa el
  contador `descartados` (R23).
- **Modificar `infrastructure/database/sqlalchemy_parte_repository.py`**: `_enriquecer` conserva
  `foto` (R22); `guardar_repartos`, antes de añadir un `pendiente` nuevo, comprueba en su sesión
  que cada id de `ids_grupo` existe, no está en la papelera y es de un parte activo; si no, no
  lo crea, WARNING y `descartados` (R23). Nada más cambia en la tabla ni en los CAS.
- **Modificar `infrastructure/database/orm_models.py`**: el mismo docstring que sv4 (gemelo).
- **`tests/dobles.py`**: `RepositorioFake.guardar_repartos` con la misma guarda.
- **Tests nuevos**: `tests/test_f096_foto.py` (R20–R22, R24) y `test_f096_guardar.py` (R23).

## 6. Lo que NO se toca

`reajuste_reparto.py` (`firma_grupo`, `decidir_grupo`, `clase_linea`), `reparto_ponderado.py`,
`cerrar_aplicacion`, `rechazar_reparto`, `repartos_de_registros`, `registros_con_reparto`,
`approve_document` (dejan de ver el reparto porque ya está `obsoleto`), `restore_registro`,
`restore_document` y su recálculo (R14), `vaciar_papelera` (R3), `congelacion.py` y
`recurso_conciliador.esta_congelado` (gemelos de F-024), `undo_log`, sv5 entero,
`mensajes.py`/`despacho.py` de sv3, `static/app.js` (las rutas ya recargan o pintan el error;
`repartos_anulados` es informativo), sv1, sv2 e `infra/`. Ninguna columna ni tabla nueva.

## 7. SQL

Ninguno nuevo ni fichero `NN_*.sql`. Base `partes`: `UPDATE reparto_pendiente SET estado =
'obsoleto' … WHERE id = :id AND estado IN ('pendiente', 'rechazado')` por ORM, y `SELECT … FROM
parte_documents … ORDER BY id FOR UPDATE` (el de F-061). Nada a nivel de servidor del PostgreSQL
compartido.

## 8. Riesgos

- **R-a · sv4 escribe `obsoleto`.** Antes solo lo hacía sv3. CAS en los dos lados: el que
  llega segundo no toca nada (R7); sv3 nunca crea un pendiente si sigue vivo otro del grupo, y con
  R23 tampoco uno con líneas ya fuera.
- **R-b · Ventana residual sv3.** Si sv3 comprueba `ids_grupo` (R23) justo antes de que sv4
  confirme el borrado, y sv4 busca repartos justo antes de que sv3 confirme el nuevo, nace un
  pendiente con la línea fuera. Dura una pasada (el recálculo de R10 ya está en la cola) y
  «Aplicar» lo rechaza (falta la línea, bajo bloqueo). Aceptado: cerrarlo exigiría que sv3
  bloquee partes de sv4 dentro de su pasada.
- **R-c · Bloqueos.** Siempre por id ascendente y una sola tanda por transacción, como F-061;
  `iniciar_aplicacion` suelta el bloqueo antes de llamar a sv5. Con PostgreSQL, un abrazo mortal
  aborta una de las dos y el usuario reintenta.
- **R-d · Foto que no cuadra por error de cálculo** ⇒ «Aplicar» siempre 409: falla cerrado; lo
  vigila R21 y M1 lo comprueba en producción.
- **R-e · Borrado bloqueado con `aplicando` colgado** (sv5 sin respuesta, F-046 R34): el borrado
  espera a que alguien reintente «Aplicar»; el 409 lo explica.
- **R-f · Hueco previo, fuera de F-096**: borrar una línea de un día SIN reparto sigue sin pedir
  recálculo; lo libre del día conserva el reparto F-045 calculado con ella hasta la siguiente
  pasada. Lo mismo, durante una pasada, para lo libre del parte tocado (R10 no lo pone en espera
  para poder seguir borrando en él, F-043 R38). Propuesta aparte si el humano lo quiere.

## 9. Decisiones

| Decisión | Opciones | Recomendado | Decidido |
|---|---|---|---|
| D1 Dónde se anula | (a) sv4 lo pasa a `obsoleto` en la transacción del borrado y pide el recálculo; (b) sv4 solo pide el recálculo con seguimiento y espera a sv3 (aviso visible hasta la pasada, y para siempre si la cola o sv3 fallan); (c) sv4 lo oculta al leer, sin escribir (tres lecturas distintas que mantener y la base dice otra cosa) | (a) || (a) recomendada, aprobada por el humano el 2026-12-23 («ok») |
| D2 Restaurar la línea | (a) el anulado sigue `obsoleto`; la restauración ya pide su recálculo (F-089 R17) y sv3 propone otro si procede; (b) resucitar el anulado si el grupo vuelve a ser el mismo (sv4 tendría que conocer la firma) | (a) || (a) recomendada, aprobada por el humano el 2026-12-23 («ok») |
| D3 Qué comprueba «Aplicar» | (a) bloqueo y una transacción (cierra H2) con las comprobaciones de F-046; (b) (a) más la foto que escribe sv3 (cubre ediciones de horas, tipo o estado de cualquier línea del grupo); (c) (a) más un gemelo de `firma_grupo` en sv4: crece la lista cerrada y no funciona (H5) | (b) || (b) recomendada, aprobada por el humano el 2026-12-23 («ok») |
| D4 Qué acciones anulan | (a) todas las que mandan líneas del grupo a la papelera o desactivan su parte (R2); las ediciones, no (las cubren D3 b y la pasada que ya piden); (b) solo «línea a la papelera»; (c) también toda edición: unas quince rutas más | (a) || (a) recomendada, aprobada por el humano el 2026-12-23 («ok») |
| D5 Borrar con reparto `aplicando` | (a) 409 y no se borra nada; (b) borrar igual (el reajuste puede estar ya en Sigrid con la línea) | (a) || (a) recomendada, aprobada por el humano el 2026-12-23 («ok») |
| D6 Recálculo tras anular | (a) con seguimiento para los otros partes del grupo y sin él si solo queda el tocado; (b) siempre sin seguimiento (nada espera: lo libre del día se puede registrar con el reparto viejo durante la pasada); (c) con seguimiento también del parte tocado (no deja seguir borrando en él hasta que acabe la pasada) | (a) || (a) recomendada, aprobada por el humano el 2026-12-23 («ok») |
| D7 sv3 no crea un pendiente con líneas ya fuera (R23) | (a) sí, comprueba al guardar; (b) no (el pendiente dura una pasada y «Aplicar» ya lo rechaza) | (a) || (a) recomendada, aprobada por el humano el 2026-12-23 («ok») |

## 10. Verificación MANUAL

- **M1** (líder, solo lectura, base `partes` de producción, tras desplegar sv3 y sv4 y la primera
  pasada): `SELECT id, estado, fecha_int, (cambios::jsonb ? 'foto') AS con_foto,
  resultado::jsonb -> 'anulado' AS anulado, actualizado_at_utc FROM reparto_pendiente ORDER BY id;`
  Esperado: 1 y 2 siguen `pendiente` y sin foto (misma firma: sv3 no los rehace; R17); todo
  pendiente nuevo, `con_foto` = true.
- **M2** (humano, local, PostgreSQL local, nunca producción): `cd services/partes-front;
  $env:PG_TEST_URL = "postgresql+psycopg://<usuario>@localhost:5432/<base_de_pruebas>"; python -m pytest
  tests/test_f096_carrera_pg.py -q`. Esperado: pasa (los dos órdenes de R18, 20 repeticiones
  cada uno).
- **M3** (humano, producción, OPCIONAL y solo si decide que la línea 25650 de la 0721 del 16-10
  es el mismo error que la del caso real): mandarla a la papelera en el portal y, sin esperar,
  `SELECT estado, resultado::jsonb -> 'anulado' FROM reparto_pendiente WHERE id = 2;` ⇒
  `obsoleto` con `anulado`; aprobar la 0694 de ese día ya no trae el aviso.
- **M4** (líder, Log Analytics de sv3, tras M3 o tras la primera pasada): `Log_s has 'reparto'`
  ⇒ ningún «reparto propuesto» con ids en la papelera; `repartos_descartados` en el resultado.

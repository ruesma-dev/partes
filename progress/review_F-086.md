<!-- progress/review_F-086.md -->
Revisión completa (pasada 1) · `git diff dev...60a2e82` (merge-base 3e90fcf) · código hasta 0c315c2

# F-086 · Review principal (reviewer, 2026-12-07)

**Veredicto: APPROVED**

**Nivel de rigor: `estandar`** (declarado en `features.json`, D8). Exige fase RED, cobertura e
informe «Evidencias». La mutación es informativa: la lanza el líder después (T12) y sus puntos son
N/A por nivel. `harness/rigor.local.json` no cambia en el diff.

## Lo que ejecuté yo

- `ARNES_SIN_CACHE=1 bash harness/init.sh` en `partes-wt-f086`: **exit 0, «ENTORNO LISTO»**. Suites:
  raíz 2555 passed / 50 skipped, sv1 74, sv2 579, sv3 2989, **sv4 4461 passed / 1 skipped**, sv5 2024.
  Ningún failed. `PUERTA COBERTURA` [OK] 100,0 % (115/115). `PUERTA TAMAÑO` OK. `CARRIL` N/A.
  `CAPA E2E` N/A (ningún servicio declara el bloque e2e). Al terminar, el árbol está limpio.
- Leí el diff entero de producción (`conversion_clase.py`, `parte_repository.py`, `app.py`, `app.js`
  y las 6 plantillas) y lo comparé con `design.md` §2–§6, además de los cinco `test_f086_*` y los
  cinco guardianes ajenos que se tocaron.

## Desviaciones del implementer: veredicto una a una

1. **`ResultadoCorreccion.documentos`**: legítima. Pone delante los partes tocados (el mensaje va
   con el primero, F-049) y sirve de respaldo cuando una línea no tiene recurso o fecha, como el
   `or [res.document_id]` del `PATCH` de F-085. `dict.fromkeys` quita los duplicados. R9 lo prueba:
   doc-a y doc-b con el mismo pedido y doc-c (otro día) sin él.
2. **«Actualizar» = `data-sigrid-actualizar` de F-024**: legítima. Comprobé que el clic lo coge el
   `ready` del IIFE de aprobar (`app.js` ≈5998), que **no tiene guarda**: se cablea en todas las
   páginas que cargan `app.js`, incluida la vista de parte. Hace `location.reload()` y nada más. Así
   no hay recarga nueva y F-043 R19/R40 se respeta. No se recarga sola: F-024 DA9 se cumple.
3. **Guardianes ajenos**: los cuatro ajustes son legítimos y ninguno tapa una regresión.
   - **F-022 R8**: sigue exigiendo `registro_ids: c.ids, ambito: ambitoDe(todo)` y `aprobar(peticion, c)`,
     y no toca las aserciones de `confirmar`. Lo único que cambia es la forma (R19 añade una clave).
   - **F-064 R22/R23**: la huella de `conjuntoAprobacion` cambia. Verifiqué en el diff que la función
     solo gana las 4 líneas de `c.borradas`, previstas en design §5. La huella antigua queda anotada
     en el comentario.
   - **F-017**: 25 → 26 `_actor(request)`. La llamada nueva es la del endpoint `corregir-clase`, que
     firma el `solicitado_por` del recálculo igual que el `PATCH` de F-085. El docstring lo explica.
   - **F-047 R23**: `F086_FUNCIONES = ("corregirClaseVista",)`, prevista en design §6. El regex
     `function (\w+)\(` cuenta también las funciones anidadas, así que sacar `wireIncidencia` de
     `wireNuevoParte` no altera el total (301), como decía §3.
4. **`del tipo_hora`** en `incoherencia`: legítima. La firma la fija R1 y la comparación de letra es
   la de `decidir` (punto fijo, R2 en verde).
5. **JSON mal formado → 422 de FastAPI**, no el 400 de R6: aceptable. Lo que R6 quiere de verdad
   («en ninguno se toca nada») se cumple, y los 10 cuerpos JSON inválidos dan 400.
6. Dónde va el párrafo de `ARCHITECTURE.md`: correcto (semántica 3, tras F-085; semántica 10).

## Checkpoints

- **C1** [x] `init.sh` sin caché en verde, salida vista (arriba) · [x] ficheros del arnés presentes.
- **C2** [x] una sola feature activa (F-086 `in_review`) · [x] cogida por prioridad (aprobada por el
  humano, «f86») · [x] rama `feature/F-086-tipo-coherente-con-el-codigo` · [x] `current.md` con la
  sesión de F-086 · [x] `history.md`: no hay feature nueva en `done`.
- **C3** [x] hexagonal: `incoherencia` es pura, vive en `application/services` y no importa nada de
  infraestructura. El SQL, el `FOR UPDATE` y el deshacer están en `parte_repository`; el endpoint y
  `_avisos_clase` en `interface_adapters` · [x] primera línea con la ruta en los 5 tests nuevos y en
  `_opciones_incidencia.html` · [x] sin `print`, sin TODO, sin secretos y sin dependencias nuevas.
  Los `console.log` solo aparecen dentro de los programas node de los tests · [x] trampas del
  monorepo: (1) `_recurso_de` usa `recurso_ide` y, si falta, `empleado_reside`, como en F-085;
  (2) la incidencia nace sin horas (`horas` None, test R5) y no cambia qué se registra de la racha;
  (3) no hay cambio de esquema y `orm_models.py` no se toca. No hay gemelos ni copias nuevos: la
  lista cerrada de `CLAUDE.md` no cambia.
- **C3 bis** N/A: no toca `docs/referencia/`.
- **C3 ter** N/A: no hay entregable que atribuya afirmaciones. La cita literal del humano en
  `requirements.md` lleva fecha (2026-11-30) y origen.
- **C3 quater** N/A, y lo comprobé además de leer la respuesta de la spec («no» en design §9). En
  `azure-apps/partes.md:545-547` dice «“Aprobar todo” y “Aprobar visibles” excluyen siempre…
  `borrado_sigrid` salvo casilla», y eso sigue siendo verdad. La sección F-022 (:550) no dice que lo
  seleccionado las excluya. Los endpoints `/api/registros/*` son internos del portal y el documento
  no los recoge: tampoco está el `PATCH …/hora` de F-085.
- **C4** [x] R1–R23 con test trazable y en verde (tabla abajo). R24 es MANUAL · [x] los unit tests
  no tocan red ni PostgreSQL: SQLite en memoria (`FabricaSesionSqlite`), `ColaFake`, `SigridConCi`
  y node con `document` y `fetch` dobles · [x] MANUAL: T13 (M1–M4) consta en `current.md` como
  abierta, y el comando exacto está en `design.md` §8 y en `tasks.md` T13. Es el mismo criterio que
  se aceptó en F-057 · [x] dobles: no hay ninguno nuevo. Se reutilizan los de F-042, F-085 y
  `tests/dobles.py`, y `init.sh` en verde.
- **C4 bis**
  - [x] `rigor` declarado (`estandar`).
  - [x] **fase RED**: hay salida real en `impl_F-086.md`. T1 da 63 failed / 7 passed (los 7 son de
    caracterización) y T7 da 28 failed / 33 passed, con los motivos agrupados. Ningún fallo es de
    import. R23 tiene su propia traza.
  - [x] **cobertura**: `PUERTA COBERTURA` [OK] 100 %.
  - [N/A por nivel] **mutación y RM1–RM7**: en `estandar` son informativas y la campaña (T12) va
    después de esta pasada. No hace falta pasada de evidencias, porque la capa e2e es N/A.
  - [x] **«Evidencias»**: trae los cuatro números y la fila «Capa e2e». Mutación figura como
    «pendiente».
  - [N/A] **capa e2e**: `CAPA E2E: N/A`.
- **C4 ter** N/A: `init.sh` no señala ninguna ruta sensible.
- **C5** [x] T1–T11 y T14 en `[x]`, cada una con su commit `F-086 Tn:`. T12 (líder) y T13 (humano)
  quedan abiertas a propósito, son posteriores a la review · [x] no hay temporales sin trackear ·
  [x] `features.json`: `in_review`, `spec_aprobada` 2026-12-07.

## Cobertura requisito → test

| R | Test(s) |
|---|---|
| R1 | `test_f086_r1_*` (5 casos, coherentes, sin datos personales, D2) y `test_f085_r1_incoherencia_decide_con_clase_hora` |
| R2 | `test_f086_r2_punto_fijo` |
| R3 | `test_f086_r3_aviso_y_marca`, `…_coherente_no_cambia` (×3 vistas) |
| R4 | `test_f086_r4_desplegable_sin_opcion_elegida` (×3) |
| R5 | `test_f086_r5_convierte_las_convertibles`, `…_usa_for_update` |
| R6 | `test_f086_r6_cuerpo_invalido_400` (×10), `…_mas_del_limite_422` (500 sí, 501 no) |
| R7 | `test_f086_r7_saltadas_con_su_motivo` (los 7 motivos), `…_parte_en_la_papelera` |
| R8 | `test_f086_r8_una_entrada_de_deshacer` (deshacer y recálculo F-085 R11), `…_sin_conversiones_sin_entrada` |
| R9 | `test_f086_r9_un_recalculo_compartido` (INFO sin nombre ni DNI), `…_cola_caida_…`, `…_sin_cola` |
| R10 | `test_f086_r10_*` (5: una vez, sin filas, aviso sin recarga, error, al cargar) |
| R11 | `test_f086_r11_get_no_escribe` (×3), `…_payload_de_aprobacion_coherente_no_cambia` |
| R12 | `test_f086_r12_*` (Nuevo parte igual, diálogo en 3 rutas, fragmento único) |
| R13 | `test_f086_r13_wire_incidencia_excluyente`, `…_una_sola_funcion_compartida`, `…_dialogo_al_abrir_y_al_elegir` |
| R14 | `test_f086_r14_cuerpo_con/sin_incidencia` (node), `…_con_incidencia_nace_incidencia`, `…_sin_incidencia_como_hoy`, `…_incidencia_con_horas_400` |
| R15 | `test_f086_r15_casilla_cero`, `…_repositorio_da_cero` |
| R16 | `test_f086_r16_*` (caracterización de `_cell_label` y del HTML) |
| R17 | `test_f086_r17_clic_filtra_el_dia_sin_pdf`, `…_doble_clic_abre_el_editor_con_su_fecha` |
| R18 | `test_f086_r18_calendario_del_trabajador_no_cambia` |
| R19 | `test_f086_r19_conjunto_cuenta_…`, `…_seleccion_con_borradas_las_incluye` (×3), `…_visibles_y_todo_como_hoy` (×2) |
| R20 | `test_f086_r20_aviso_…_y_no_incluirlas`, `…_sin_borradas_seleccionadas_sin_aviso` (×3) |
| R21 | `test_f086_r21_*` (×3) |
| R22 | `test_f086_r22_botones_por_linea_como_hoy` (×2) |
| R23 | `test_f086_r23_architecture_lo_nombra` |
| R24 | MANUAL (T13) |

## Observaciones (no bloquean)

- **O1 · M2**: R13 se cumple tal como está escrito, pero el diálogo abre con 8 h, y con horas la
  incidencia queda **bloqueada**, igual que en «Nuevo parte» hoy. En M2 el humano tendrá que poner
  antes 0 h para poder «elegir V». Si eso no es lo que esperaba, es un retoque de UX para otra
  feature, no un defecto de esta.
- **O2 · R21**: el texto de R21 nombra «reparto pendiente» e «incompatibles», y los tests de F-086
  no los siembran. El servidor no cambia (`lineas_para_registro` y `reparto_obras.py` siguen
  intactos en el diff) y sus propias suites siguen en verde.
- **O3**: el doble de `caja` en `_ejecutar_corregir` (`test_f086_app_js.py:43-47`) busca un
  `data-clase-actualizar` que el código final no usa. Es código muerto del test y no afecta a lo
  que se comprueba.
- **O4**: `_motivo_no_corregir` mira la espera de F-043 sin bloquear el parte, solo las líneas. Es
  lo mismo que hacen las demás ediciones. Una carrera con un recálculo recién pedido solo puede
  hacer que una línea se salte, nunca que se pise.
- **O5**: design §2 citaba `tipo_hora_de_codigo` para `horas_en_incidencia`. La implementación usa
  «no es CI* ni CIZ», que es equivalente porque todo código no vacío tiene clase (`clase_hora.py:82`).
- **O6 · riesgo aceptado** (design §9.1): si se deshace una corrección automática, la siguiente
  carga la vuelve a corregir. Conviene recordarlo en M1.

## Cambios requeridos

Ninguno.

<!-- progress/review_F-057.md -->
Revisión completa (pasada 1) · base `dev` 29e8a3f · HEAD 8f16f42

# F-057 · Revisión (pasada principal)

**Veredicto: APPROVED**

**Nivel de rigor:** `estandar`, declarado en `harness/features.json`. Exige C1–C3, C3 bis/ter
si aplican, C4 trazable, C5, **fase RED** en los centrales, **cobertura** de lo cambiado
≥ umbral y campaña de mutación **informativa** (muestreada, sin análisis de supervivientes).
Sin `harness/rigor.local.json` en el diff. Sin capa e2e (ningún `(capa: e2e)`, sin JS ni
plantillas), así que no hay pasada de evidencias obligatoria: la campaña (T9) va después y sus
totales al resumen final, sin bloquear.

## Lo que ejecuté yo (no del informe)

- `ARNES_SIN_CACHE=1 bash harness/init.sh` sobre 8f16f42: **exit 0, «ENTORNO LISTO»**. Raíz
  2553 passed/50 skipped (34 min 23 s); sv1 74; sv2 579/1 s; sv3 2989/2 s; **sv4 4297 passed,
  1 skipped** (33 min 6 s); sv5 1989/1 s. Sin inestables ajenos esta vez.
- Desde `services/partes-front`: `test_f057_pedido_celda.py` + `test_f049_guardar_celda.py` +
  `test_f061_borrado.py` ⇒ **148 passed** (2 min 1 s); el resto de F-049 y F-061
  (`editor_js`, `plan_celda`, `limpieza`, `papelera`, `portal`) ⇒ **191 passed**.
- Procesos: al empezar no había ningún `init.sh`/pytest de `partes` (sí de otros proyectos).
  La campaña de mutación de F-057 del líder arrancó **a la vez** que mi `init.sh` (14:45, el
  propio `init.sh` lo avisa) y acabó a las 15:51. Corrió en **modo paralelo**, con los mutantes
  en copias `wk_N` de `%TEMP%` («Mutante aplicado: ninguno» en esta copia), así que no tocó el
  árbol que medí. Mis números coinciden con los del implementer. Árbol limpio salvo los
  informes `progress/mutacion_F-057.*` del líder (sin commitear, no son míos).

## R16 · lo que no cambia (diff `dev...HEAD`)

`--name-status`: producción solo en `edicion_celda.py`, `parte_repository.py` y `app.py` (sv4);
un test **nuevo** (`A`), ningún test existente modificado. Los hunks de `parte_repository.py`
caen solo en el import, `guardar_celda` (l. 2224–2290) y `_deshacer_creadas` (l. 4035–4074):
`_celda`, `_afectadas`, `_celdas_de`, `documentos_de_los_dias`, `marcar_/anular_…compartido` y
`planificar_celda`/`PlanCelda` intactos. `_pedir_recalculo_compartido` y `_exigir_sin_recalculo`
intactos en `app.py`. `_deshacer_creadas` sigue devolviendo `(dict, omitidas)`
(`parte_repository.py:4073-4074`) y su único llamador desempaqueta dos (l. 3997). Ni sv3, sv5,
JS, plantillas, `orm_models.py`, `congelacion.py` ni gemelos.

## Lectura del código contra `design.md`

- `partes_restantes` (`edicion_celda.py:140-145`): pura, solo `collections.abc`; reutiliza
  `_sin_repetir`; filtra `None`/`""`; materializa `incluidos` en `set`.
- `guardar_celda`: `de_la_celda` sale de la celda leída en la misma sesión (`_celda`: no
  incidencia, fuera de papelera, documento activo, orden por `id` ⇒ R3, R4 y el orden del
  glosario) y **después** de `if not plan.hay_algo: return vacio` (R6); `vacio` lleva la clave.
- Ruta: `documentos + de_la_celda + afectados`; `_pedir_recalculo_compartido` ya quita repetidos
  conservando el primero (R2 «sin repetir», incluido el caso F-072 en que un parte sea a la vez
  de la celda y afectado por otra entrada). El JSON de respuesta se construye a mano con las
  cinco claves de siempre (R10).
- Deshacer: `de_la_celda` de `_celdas_de` **tras** el `flush` (celda del momento, DA2-A); las
  `regs` propias (también la creada ya en papelera) están en `document_ids`, así que no se
  cuelan (lo prueba `e5_r13`). Solo `celda_edit` llega a `res.update(celda)` (R14).

## Checkpoints

- **C1** [x] `ARNES_SIN_CACHE=1 bash harness/init.sh` exit 0 · [x] ficheros del arnés presentes.
- **C2** [x] una sola activa (F-057 `in_review`; `init.sh` lo valida) · [x] prioridad: era la
  `spec_ready` comprometida · [x] rama `feature/F-057-pedido-celda-todos-los-partes` · [x]
  `current.md` con la nota de la sesión (ver O3) · [x] `history.md` intacto.
- **C3** [x] hexagonal: el núcleo no importa nada del portal ni de la base · [x] primera línea
  con ruta en los cuatro ficheros de código · [x] sin `print`, TODO, secretos ni dependencias
  nuevas (grep del diff: 0 `print(`) · [x] trampas: no toca registro en Sigrid, incidencias
  (solo las excluye, como F-049) ni esquema.
- **C3 bis** N/A: el diff no toca `docs/referencia/`.
- **C3 ter** N/A: no hay entregable con afirmaciones atribuidas salvo la aprobación literal de
  la spec («si», 2026-10-24), que ya lleva fecha y origen.
- **C3 quater** N/A: la Frontera de `design.md` §8 dice «No». Comprobado que
  `azure-apps/partes.md:127-128` y `:499` ya dicen «en los partes de la celda»: F-057 hace verdad
  ese texto, sin cambio ni commit en `azure-apps`.
- **C4** [x] cada R1–R16 con test trazable y en verde (tabla abajo; R16 por diff y suite) · [x]
  sin red ni PostgreSQL: SQLite en memoria del montaje de F-049 y `ColaFake` · [x] MANUAL: M2 en
  `current.md` como «T10 (M2, humano tras desplegar sv4)», con el `psql` exacto en `tasks.md` T10
  y `design.md` §7 (criterio aceptado en F-010/F-022; ver O2) · [x] dobles: sin dobles nuevos;
  la comprobación automática de `init.sh` en verde.
- **C4 bis** [x] rigor declarado · [x] **RED** con salida real en `impl_F-057.md` (T2
  `ImportError`, T4 13 failed, T6 6 failed) · [x] **cobertura** `[OK] 100.0% de 8 líneas cambiadas
  (8/8, umbral 80%)` · mutación: N/A como puerta (informativa en `estandar`). Datos que vi en
  `progress/mutacion_F-057.md` del líder (SHA 8f16f42, 3943 s): 6 generados, 3 candidatos,
  **3 muertos, 0 supervivientes**; `parte_repository.py` sale con 0 mutantes (sin analizar: en
  `estandar` no se exige) · RM1–RM7: N/A por nivel (`estandar`) ·
  [x] sección «Evidencias» con tests, cobertura, mutación (pendiente, informativa), tiempo de la
  suite y fila «Capa e2e» (N/A justificada) · ningún N/A sin motivo.
- **C4 ter** N/A: el repositorio no tiene `harness/rutas_sensibles.json`.
- **C5** [x] T2–T8 y T11 `[x]` con commit `F-057 Tn:`; T1 (M1, líder), T9 (mutación, líder) y
  T10 (M2, humano) abiertas por diseño, no del implementer · [x] árbol limpio · [x]
  `features.json` en `in_review`.

## Cobertura: requisito → test (todos en verde) y si discrimina

Pregunta del líder: ¿cada «ausencia» que ya pasaba antes tiene su test discriminante? Sí.

| Req. | Tests | Discriminante (cayó en RED o caería con una implementación errónea) |
|---|---|---|
| R1 | `e1_r1_…`, `e5_r1_…` | sí, rojos en T4 (pedido en `d-y2`, un solo mensaje, `document_id` d-y) |
| R2 | `e1_r2_…`, `e3_r2_…` | sí, rojos en T4; espían `marcar_…` y afirman `[d-y,d-y2]` / `[d-y,d-y2,d-x]` |
| R3 | `e2_r3_…` | sí, rojo en T4 (congelado con el mismo pedido) |
| R4 | `e4_r4_linea…`, `r4_parte_en_la_papelera…`, `e10_r4_…` (ausencias) + `e4_r4_r12_…` | `e4_r4_r12` rojo en T4 (afirma `de_la_celda == []`); las tres ausencias tumban cualquier versión que no filtre papelera, documento inactivo o incidencia (p. ej. usar `documentos_de_los_dias`) |
| R5 | `e8_r5_cola_caida…`, `e8_r5_un_pedido_posterior…` (ausencias) + `e8_r5_la_marca_llego…` | este último rojo en T4: el pedido estaba en `d-y2` **al publicar**, así que las dos ausencias sí prueban que se quitó |
| R6 | `r6_sin_cambios…` (ausencia) + `r6_r12_…` | `r6_r12` rojo en T4 (clave en `vacio`, lista vacía) |
| R7 | `r7_editar_el_resto…` | sí, rojo en T4 (PATCH ⇒ 409 `MOTIVO_RECALCULANDO`) |
| R8 | `e6_r8_…` | caracterización declarada por la spec (F-049 R15) |
| R9 | `e7_r9_…` | sí, rojo en T4 (Q sustituido sin 409) |
| R10 | `e1_r10_…` | caracterización declarada (claves exactas) |
| R11 | `e1_r11_…` | sí, rojo en T4; además sin `Persona Siete`, `P. Siete`, el DNI sintético ni `WK` |
| R12 | `e1_r12_…`, `e3_r12_…` | sí, rojos en T4 (`KeyError`) |
| R13 | `e9_r13_…`, `e3_r13_…`, `r13_la_celda_del_momento…`, `e5_r13_…` | sí, rojos en T6; `r13_la_celda_del_momento` fija DA2-A (entra d-y3, sale d-y2) |
| R14 | `e9_r14_respuesta…`, `e9_r14_undo_last…` + `r14_deshacer_otra_accion…` (ausencia) | los dos primeros rojos en T6; la ausencia tumba una versión que meta la clave en todo deshacer |
| R15 | cinco `r15_…` | sí, rojos en T2 (`ImportError`) |
| R16 | diff + suite entera | ver la sección R16 |

## Cambios requeridos

Ninguno.

## Observaciones (no bloquean)

1. **O1 · ruff en el test nuevo** (`tests/test_f057_pedido_celda.py`): 39 avisos (33 F811 por
   importar las fixtures `montaje`/`entorno` de F-049, el mismo patrón que
   `test_f069_r20_inexistentes.py`; 5 RUF100 por `noqa: E402` innecesarios en l. 47-53; 1 I001).
   Ruff no es puerta; entran en la deuda que `init.sh` ya avisa.
2. **O2 · `progress/current.md`**: la nota del implementer nombra M2 por su tarea (T10) pero no
   pega el `psql` ni remite a `design.md` §7. Al cerrar, conviene que el líder lo enlace
   explícitamente, como en F-085.
3. **O3 · `progress/current.md:7`** sigue diciendo «Feature activa: ninguna» con F-057 en
   `in_review`. Es la línea del líder: actualizarla al cerrar.
4. **O4 · M1** (T1) sigue sin hacerse: el líder la anota en `current.md` antes de cerrar.

## Automejora del arnés

Ninguna propuesta.

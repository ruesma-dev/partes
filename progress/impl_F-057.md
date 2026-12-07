<!-- progress/impl_F-057.md -->
# F-057 · Informe del implementer (`estandar`)

Copia `partes-wt-f057`, rama `feature/F-057-pedido-celda-todos-los-partes` (integra `dev` 29e8a3f).
Solo sv4. No cruza la frontera del proyecto; no toca gemelos ni `azure-apps`.

## Qué cambió

Al guardar una celda de la matriz, y al deshacer ese guardado, el pedido de recálculo compartido
llega también a los **demás partes de la celda**: los que tienen líneas en la celda sin que se
haya cambiado ninguna, congelados incluidos. Antes solo lo recibían los partes tocados y los de
otras obras. Ahora esos partes quedan en espera durante la pasada de sv3, igual que los tocados,
y así se cierra el residual R-g de F-043 en ellos. La respuesta del POST no cambia (R10).

## Ficheros

| Fichero | Cambio | Tarea |
|---|---|---|
| `services/partes-front/application/services/edicion_celda.py` | `partes_restantes(documentos, incluidos)`, pura (R15); import de `Iterable`; línea F-057 en el docstring | T3 |
| `services/partes-front/infrastructure/database/parte_repository.py` | `guardar_celda`: clave `de_la_celda` (también en `vacio`) tras `planificar_celda`, con la celda leída en la misma sesión (R12). `_deshacer_creadas`: añade `de_la_celda` al dict con `_celdas_de` (la celda de ese momento); sigue devolviendo la tupla `(campos, omitidas)` (R13, R14) | T5, T7 |
| `services/partes-front/interface_adapters/web/app.py` | `POST /api/matriz/celda`: `ids = documentos + de_la_celda + afectados`, y `de_la_celda=` en el INFO `[celda] guardada` (R1, R2, R11). `/api/undo` de `celda_edit`: `document_ids + de_la_celda + afectadas` (R13). La respuesta de deshacer lleva `de_la_celda` por el `res.update(celda)` que ya existía (R14) | T5, T7 |
| `services/partes-front/tests/test_f057_pedido_celda.py` | nuevo, 33 tests (ver abajo) | T2, T4, T6 |
| `docs/ARCHITECTURE.md` | semántica 3 (pedido «en todos los partes con líneas en la celda», también al deshacer) y semántica 10 («y desde F-057 los demás partes de la misma celda») | T8 |
| `specs/.../tasks.md`, `progress/current.md` | marcas `[x]` y nota | — |

No se tocan (R16): `planificar_celda`, `PlanCelda`, `_celda`, `_afectadas`, `_celdas_de`,
`documentos_de_los_dias`, `_pedir_recalculo_compartido`, `marcar_/anular_recalculo_pedido_compartido`,
`_exigir_sin_recalculo`, sv3, sv5, `app.js`, plantillas, `orm_models.py`, `congelacion.py`. Tampoco
ningún test existente.

## Decisiones de diseño

- Exactamente las de `design.md` §3–§5. `partes_restantes` reutiliza `_sin_repetir` y filtra los
  `None` y `""`. La lista de incluidos se materializa en un `set`, así que también acepta generadores.
- En `guardar_celda`, `de_la_celda` se calcula después de `if not plan.hay_algo: return vacio`.
  Por eso un guardado sin cambios devuelve `[]` (R6).
- **Sin desviaciones** respecto a la spec.

## Tests (`tests/test_f057_pedido_celda.py`) y requisito que afirma cada uno

Montaje de F-049 importado de `tests.test_f049_guardar_celda` (`entorno`, `montaje`, `_doc`,
`_reg`, `_post`, `_undo`, `_fila`, `_seguimiento`, `_poner_pedido`, `_undos`, `ColaFake`,
constantes), sin copiarlo. Escenarios propios: `_dos_partes_libres` (E1), `_con_congelado` (E2),
`_con_otra_obra` (E3), `_con_papelera` (E4), `_con_parte_en_papelera` (R4), `_dos_solo_extra`
(E5) y `_con_incidencia` (E10).

| Req. | Tests |
|---|---|
| R15 | `r15_orden_de_aparicion_sin_repetir`, `r15_sin_vacios`, `r15_sin_los_ya_incluidos`, `r15_todo_incluido_es_vacio`, `r15_acepta_iterables_de_un_solo_uso` |
| R1 | `e1_r1_mismo_pedido_en_el_resto_de_la_celda` (y un solo mensaje con `document_id` d-y), `e5_r1_ordinaria_nueva_y_el_otro_parte_espera` |
| R2 | `e1_r2_una_sola_marca_en_orden` (`[d-y, d-y2]`), `e3_r2_tocados_resto_y_afectados` (`[d-y, d-y2, d-x]`) |
| R3 | `e2_r3_parte_congelado_de_la_celda_recibe_el_pedido` |
| R4 | `e4_r4_linea_en_la_papelera_no_es_de_la_celda`, `e4_r4_r12_de_la_celda_vacio_con_la_papelera`, `r4_parte_en_la_papelera_no_recibe_el_pedido`, `e10_r4_parte_con_solo_incidencia_no_recibe_el_pedido` |
| R5 | `e8_r5_cola_caida_quita_el_pedido_del_resto`, `e8_r5_un_pedido_posterior_en_el_resto_se_respeta`, `e8_r5_la_marca_llego_al_resto_antes_de_publicar` |
| R6 | `r6_sin_cambios_nadie_recibe_el_pedido`, `r6_r12_sin_cambios_de_la_celda_vacio` |
| R7 | `r7_editar_el_resto_espera_al_recalculo` (PATCH ⇒ 409 `MOTIVO_RECALCULANDO`) |
| R8 | `e6_r8_resto_libre_en_espera_es_409` |
| R9 | `e7_r9_congelado_en_espera_se_sustituye_sin_409` |
| R10 | `e1_r10_la_respuesta_no_cambia` |
| R11 | `e1_r11_info_con_de_la_celda_sin_datos_personales` |
| R12 | `e1_r12_repositorio_devuelve_de_la_celda`, `e3_r12_el_resto_no_incluye_otras_obras` |
| R13 | `e9_r13_deshacer_pide_tambien_en_el_resto`, `e3_r13_orden_document_ids_resto_y_afectadas`, `r13_la_celda_del_momento_de_deshacer` (DA2-A: entra d-y3 y sale d-y2), `e5_r13_la_creada_en_la_papelera_no_cuenta_dos_veces` |
| R14 | `e9_r14_respuesta_con_de_la_celda`, `e9_r14_undo_last_del_repositorio`, `r14_deshacer_otra_accion_no_lleva_de_la_celda` |
| R16 | sin test nuevo: lo comprueban el diff (`git diff --stat dev...HEAD`) y la suite entera |

## Fase RED (trazas reales)

**T2.** Con `partes_restantes` todavía ausente, desde `services/partes-front`:
`python -m pytest tests/test_f057_pedido_celda.py -k r15 -q -p no:cacheprovider`
```
tests\test_f057_pedido_celda.py:12: in <module>
    from application.services.edicion_celda import partes_restantes
E   ImportError: cannot import name 'partes_restantes' from 'application.services.edicion_celda' (C:\Users\pgris\PycharmProjects\partes-wt-f057\services\partes-front\application\services\edicion_celda.py)
ERROR tests/test_f057_pedido_celda.py
1 error in 0.77s
```
Tras T3: `5 passed in 0.22s`.

**T4.** Con T3 hecho y sin T5:
`python -m pytest tests/test_f057_pedido_celda.py -q -p no:cacheprovider --tb=line`
```
test_f057_pedido_celda.py:314: AssertionError: assert ('59a9dc17-...' is not None and None == '59a9dc17-...')
E   KeyError: 'de_la_celda'
test_f057_pedido_celda.py:342: assert 200 == 409
E   AssertionError: assert ('pedido-q', None) == ('82ed52c8-8f...0e190b', None)
E   assert "de_la_celda=['d-y2']" in "[celda] guardada obra=obr-678 fecha=2026-10-14 editadas=[1] materializadas=[] creadas=[] documentos=['d-y'] afectados=[] pedido=2ded83c1-... recalculo=pedido"
FAILED ...::test_f057_e1_r1_mismo_pedido_en_el_resto_de_la_celda
FAILED ...::test_f057_e1_r2_una_sola_marca_en_orden
FAILED ...::test_f057_e3_r2_tocados_resto_y_afectados
FAILED ...::test_f057_e1_r12_repositorio_devuelve_de_la_celda
FAILED ...::test_f057_e3_r12_el_resto_no_incluye_otras_obras
FAILED ...::test_f057_e2_r3_parte_congelado_de_la_celda_recibe_el_pedido
FAILED ...::test_f057_e4_r4_r12_de_la_celda_vacio_con_la_papelera
FAILED ...::test_f057_e5_r1_ordinaria_nueva_y_el_otro_parte_espera
FAILED ...::test_f057_e8_r5_la_marca_llego_al_resto_antes_de_publicar
FAILED ...::test_f057_r6_r12_sin_cambios_de_la_celda_vacio
FAILED ...::test_f057_r7_editar_el_resto_espera_al_recalculo
FAILED ...::test_f057_e7_r9_congelado_en_espera_se_sustituye_sin_409
FAILED ...::test_f057_e1_r11_info_con_de_la_celda_sin_datos_personales
13 failed, 13 passed, 1 warning in 22.96s
```
Ya pasaban 13 tests. Son los 5 de R15 (T3 ya estaba hecho) y estos 8:
- los tres de caracterización que declara la spec: E10 (R4), E6 (R8) y R10;
- cinco que afirman una **ausencia** de pedido y por eso ya se cumplían antes: R4 papelera de línea
  y de parte, R5 cola caída y pedido posterior respetado, y R6 por POST.

Para R4, R5 y R6 hay además un test discriminante que sí cayó en rojo:
`e4_r4_r12_…`, `e8_r5_la_marca_llego_al_resto_antes_de_publicar` y `r6_r12_…`. Es una precisión
sobre lo que dice T4 («falla en todos salvo E10, R8 y R10»), no un cambio de comportamiento.
Tras T5: `tests/test_f057_pedido_celda.py tests/test_f049_guardar_celda.py` ⇒ **123 passed**.

**T6.** Con T5 hecho y sin T7:
`python -m pytest tests/test_f057_pedido_celda.py -k "r13 or r14" -q -p no:cacheprovider --tb=line`
```
E   AssertionError: assert ('b77ce314-60...53eb9a', None) == ('536cc99b-7e...ab6ced', None)
test_f057_pedido_celda.py:413
E   KeyError: 'de_la_celda'     (l. 425, 434, 458, 473)
E   AssertionError: assert [['d-y', 'd-x']] == [['d-y', 'd-y2', 'd-x']]
test_f057_pedido_celda.py:442
FAILED ...::test_f057_e9_r13_deshacer_pide_tambien_en_el_resto
FAILED ...::test_f057_e9_r14_respuesta_con_de_la_celda
FAILED ...::test_f057_e9_r14_undo_last_del_repositorio
FAILED ...::test_f057_e3_r13_orden_document_ids_resto_y_afectadas
FAILED ...::test_f057_r13_la_celda_del_momento_de_deshacer
FAILED ...::test_f057_e5_r13_la_creada_en_la_papelera_no_cuenta_dos_veces
6 failed, 1 passed, 26 deselected, 1 warning in 9.47s
```
El que pasaba es `r14_deshacer_otra_accion_no_lleva_de_la_celda`, una ausencia ya cierta antes.
Tras T7: `test_f057 + test_f049 + test_f061_borrado` ⇒ **148 passed**.

## Salida de las suites

- Suite entera de sv4 (T7), desde `services/partes-front`: `python -m pytest -q -p no:cacheprovider`
  ⇒ **4297 passed, 1 skipped, 2 warnings in 1392.76s (0:23:12)**.
- `bash harness/init.sh` (T11): ver «Evidencias».

## Tareas abiertas

- **T1**: cerrada por el líder el 2026-11-30. No había nada que integrar (`dev` 29e8a3f ya es
  ancestro de la rama; F-081 no ha entrado). M1 (solo lectura): 0 celdas con varios partes hoy.
- **T9**: cerrada por el líder el 2026-11-30 (ver «Evidencias»).
- **T10**: M2 (humano), tras desplegar sv4 con `.\redeploy_partes.ps1 -Solo sv4`.

## Documento del ecosistema

No aplica: la Frontera de `design.md` §8 dice «No». Comprobado que `azure-apps/partes.md`
(l. 128 y l. 499) ya dice «en los partes de la celda». No he tocado ese repositorio.

## Evidencias

| Evidencia | Valor |
|---|---|
| Tests de F-057 | 33 (todos en verde) |
| Suite de sv4 | 4297 passed, 1 skipped (23 min 12 s) |
| `init.sh` (T11, 3c6cf1e) | exit 0, «ENTORNO LISTO»; suites 2553 passed/50 skipped (37 min 35 s) y sv4 4297 passed/1 skipped (32 min 53 s) |
| Cobertura de líneas cambiadas | `PUERTA COBERTURA: 100.0% de 8 líneas cambiadas cubiertas (8/8, umbral 80%)` |
| Otras puertas | `PUERTA TAMAÑO` en verde (requirements 114/150, design 213/250, impl 158/220); `PUERTA CARRIL` N/A (estandar) |
| Avisos (no bloquean) | F-057 sin `spec_aprobada` en `features.json` (es del líder: aprobada el 2026-10-24); ruff con 1262 avisos de deuda previa |
| Mutación | (líder, 2026-11-30, sobre 8f16f42) 6 generados, 3 evaluados (uno por línea, sin muestreo): 3 muertos, 0 supervivientes, 0 timeouts; `progress/mutacion_F-057.md` |
| Capa e2e | N/A: ningún requisito `(capa: e2e)`, sin cambios en JS ni en plantillas |

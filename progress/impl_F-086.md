# F-086 · Informe del implementer (`estandar`)

Copia `partes-wt-f086`, rama `feature/F-086-tipo-coherente-con-el-codigo`, base 79ec438 (con `dev`
3e90fcf integrado). Solo sv4.

## Fase RED

### Parte A (T1, antes de escribir código)

Comando: `python -m pytest tests/test_f086_coherencia.py tests/test_f086_app_js.py -q --tb=line`
(desde `services/partes-front`). Resultado: **63 failed, 7 passed**. Los 7 que pasan son los de
caracterización (R3 «coherente no cambia» ×3, R11 «el GET no escribe» ×3 y R11 payload de
aprobación), que por definición pasan ya en la base. Motivos agrupados (`grep | uniq -c`):

```
31 E   AttributeError: module 'application.services.conversion_clase' has no attribute 'incoherencia'
12 E   AssertionError: {"detail":"Method Not Allowed"}
 4 E   AssertionError: app.js no define corregirClaseVista
 3 E   AssertionError: 0                       (R10: corregirClaseVista(); no está en app.js)
 3 E   assert 'id="clase-aviso"' in '<!DOCTYPE html>…'   (R3, las tres vistas)
 2 E   assert (405 == 200)
 1 E   KeyError: 'saltadas'
 1 E   KeyError: 'convertidas'
 1 E   AttributeError: type object 'ParteReviewRepository' has no attribute 'corregir_clase'
 1 E   AttributeError: module 'interface_adapters.web.app' has no attribute 'LIMITE_CORREGIR_CLASE'
 1 E   AttributeError: module 'application.services.conversion_clase' has no attribute 'TIPOS_CONVERTIBLES'
```

Ningún error de import: todos fallan por lo que falta.

### Partes B, C y D (T7, antes de escribir código)

Comando: `python -m pytest tests/test_f086_app_js.py tests/test_f086_casilla_cero.py
tests/test_f086_anadir_linea.py tests/test_f086_aprobar_seleccion.py -q --tb=line`.
Resultado: **28 failed, 33 passed**. Los 33 que pasan: los 5 de R10 (parte A, ya en verde) y los
de caracterización, que por definición pasan en la base (R12 «Nuevo parte» igual, R14 servidor ×3,
R16 sin líneas ×11 y casillas vacías/con horas, R18, R19 visibles/todo y selección sin borradas,
R20 sin borradas seleccionadas ×3, R21 ×3, R22 ×2). Motivos de los 28 (`grep | uniq -c`):

```
10 E   TypeError: _cell_label() got an unexpected keyword argument 'hay_lineas'
 4 E   AssertionError: app.js no define wireIncidencia          (R13, R14: sigue anidada)
 3 E   AssertionError: addline-incidencia                         (R12: el diálogo no lo tiene)
 2 E   AssertionError: assert ({'registro_id...y': 'obr-10'}} == {'registro_id...rradas': True}   (R19)
 1 E   assert False                                               (R15: sin mx-pick)
 1 E   assert 'hay_lineas=bool(n_ids or e_ids)' in 'class ParteReviewRepository: …'
 1 E   assert '\n  function wireIncidencia(inc, ord, ext, alCambiar) {' in '// static/app.js …'
 1 E   KeyError: 'borradas'                                       (R19: conjuntoAprobacion)
 1 E   FileNotFoundError: … templates\_opciones_incidencia.html   (R12)
 1 E   AssertionError: assert {'claves': No...rcada': False} == {'claves': ['...arcada': True}   (R17 clic)
 1 E   AssertionError: assert {'2026-03-02'...6-03-05': 'V'} == {…}                               (R15 repo)
 1 E   AssertionError: assert 'ap-borradas-incluidas' in ''      (R20)
 1 E   AssertionError: assert ' · ' == 'Pepe Perez · 2026-03-03'  (R17 doble clic: sin fecha)
```

Ningún error de import. Antes de esta traza se corrigieron dos tests que fallaban por un error del
propio test, no del código: R16 tomaba la casilla «0» de la base por «casilla sin líneas» (lleva
`data-regs`) y R21 sembraba un parte en espera de un recálculo de sv4, que no excluye; lo que excluye
es el parte NUEVO en espera (F-047 R17: pedido = su propio id).

### R23 (T11)

Test escrito antes del texto; con `docs/ARCHITECTURE.md` de la base (`git stash` del doc):
`pytest tests -k "f086 and r23"` → `1 failed` con
`E   AssertionError: assert '`conversion_clase.incoherencia`' in '3. **Horas extra solo con código HE%** …`.
Con el texto, `1 passed`.

## Qué cambió (solo sv4)

- **A (R1–R11)**: `conversion_clase.incoherencia` / `Incoherencia` / `TIPOS_CONVERTIBLES = ("a_incidencia",)`
  (D2); `ParteReviewRepository.corregir_clase` (una sesión, `with_for_update`, saltadas con motivo,
  una entrada `registro_clase` «Corregir el tipo por el código (automático) · N línea(s)»);
  `POST /api/registros/corregir-clase` (400/422, `LIMITE_CORREGIR_CLASE = 500`, recálculo compartido
  `codigo_incidencia`, INFO `[clase] correccion automatica ids=… documentos=… recalculo=…` sin nombres
  ni DNIs); `_avisos_clase` en las vistas de obra, trabajador y parte; plantillas con «⚠ tipo ≠ código»,
  `data-clase-corregir="1"` (convertible y no congelada), desplegable con `data-current=""` y «— elige
  de nuevo el código (ahora X) —» (D3), y `#clase-aviso`; `corregirClaseVista()` en `app.js`.
- **B (R12–R14)**: `templates/_opciones_incidencia.html` (las 8 opciones de hoy), incluido en
  `nuevo_parte.html` y en `#addline-modal` (`#addline-incidencia`, tras Ordinarias/Extra);
  `wireIncidencia(inc, ord, ext, alCambiar)` sale a nivel de bloque y la usan las dos pantallas;
  el diálogo reinicia la incidencia al abrir y manda `incidencia_codigo` y horas 0 solo con incidencia.
- **C (R15–R18)**: `_cell_label(..., hay_lineas=False)` da «0» con líneas sin horas ni incidencia; la
  matriz pasa `hay_lineas=bool(n_ids or e_ids)`. Plantilla y JS sin cambios.
- **D (R19–R22)**: `conjuntoAprobacion` añade `c.borradas` (solo en modo selección); `#aprobar-todo`
  manda `incluir_borradas: true` si las hay; `aprobar` pinta `ap-borradas-incluidas` con el texto de
  R20 y la casilla «No incluirlas» (`#ap-excluir-borradas`), que repite el preflight con
  `incluir_borradas: false`. Servidor sin cambios.
- **Docs**: `docs/ARCHITECTURE.md` semánticas 3 y 10 (R23).

## Desviaciones y decisiones (para el reviewer)

1. `ResultadoCorreccion` gana `documentos` (los partes de las convertidas). El endpoint manda primero
   esos y luego `documentos_de_los_dias(pares)`: respaldo para una línea sin recurso o fecha (como
   el `or [res.document_id]` del `PATCH` de F-085) y «los tocados delante» de F-049.
2. «Actualizar» del aviso de R10 es el botón de F-024 (`data-sigrid-actualizar`), cuyo clic ya
   recoge el bloque de aprobar en todas las vistas: un `location.reload` nuevo rompía el guardián de
   F-043 R19/R40 (cuenta las recargas). Sin función ni recarga nuevas.
3. Guardianes de fuente ajenos ajustados (lo que fijaban cambia por diseño): F-022 R8 (el literal de
   la petición de `#aprobar-todo`, R19), F-064 R22/R23 (huella de `conjuntoAprobacion`; §6 de
   `design.md` solo nombraba las `HUELLAS` de F-047), F-017 (25 → 26 llamadas a `_actor(request)`:
   el endpoint nuevo firma el `solicitado_por` del recálculo, como F-085) y F-047 R23
   (`F086_FUNCIONES = ("corregirClaseVista",)`, previsto en §6). El test de fuente de F-085 R1 gana
   `test_f085_r1_incoherencia_decide_con_clase_hora` (T2).
4. `incoherencia` recibe `tipo_hora` por la firma de R1 pero no lo usa (`del tipo_hora`): la letra
   de una incidencia es `incidencia_codigo`, la misma comparación que `decidir` (punto fijo).
5. R6: un cuerpo que no es JSON válido lo rechaza FastAPI antes (422), no el 400 de R6; los tests
   cubren cuerpos JSON (None, lista, dict sin la clave, tipos mal, bool).
6. `ARCHITECTURE.md`: el párrafo de F-086 va tras el de la guarda de sv5 de F-085 (semántica 3).

## Caracterización comprobada a mano

Vistas de obra, trabajador y parte con líneas coherentes, renderizadas con las plantillas de la base
(`git stash` de `templates/`) y con las nuevas: `diff` solo muestra la línea nueva
`<div class="alert info clase-aviso-vista" id="clase-aviso" hidden></div>` en cada vista.

## Fuera de alcance / pendiente

- T12 (mutación, pasada de campaña tras el APPROVED) y T13 (M1–M4, humano/líder). Nada de
  producción ni de Sigrid tocado; `.env` intacto; sin push ni merge.
- No cruza la frontera (design §9): `azure-apps/partes.md` no se toca.

## Evidencias

| Evidencia | Valor |
|---|---|
| Tests de F-086 | 126 (5 ficheros `test_f086_*`) + 1 en `test_f085_conversion.py`, todos en verde |
| Suite sv4 (`init.sh`) | **4461 passed, 1 skipped** en 700 s |
| Suite raíz (`init.sh`) | 2555 passed, 50 skipped en 770 s; sv1, sv2, sv3, sv5 en verde (caché) |
| Cobertura de líneas cambiadas | **100.0 % (115/115)**, `PUERTA COBERTURA` |
| Mutación | pendiente: pasada de campaña (T12, informativa en `estandar`) |
| Capa e2e | N/A (`CAPA E2E: N/A`, ningún servicio declara el bloque e2e) |

Salida de `bash harness/init.sh` (final, exit 0): `PUERTA COBERTURA: 100.0% de 115 líneas
cambiadas`, `PUERTA TAMAÑO: OK`, `PUERTA CARRIL: N/A`, `CAPA E2E: N/A`. Dos pasadas anteriores
salieron en rojo y se corrigieron: F-017 (recuento de `_actor`) y F-043 (recuento de
`location.reload`), ver desviaciones 2 y 3.

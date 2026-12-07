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

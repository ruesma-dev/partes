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

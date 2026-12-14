<!-- progress/explore_F-095.md -->
# Exploración F-095 · desempate «OFIC.1ª GRUISTA» (2026-12-14, solo lectura)

El explorer no podía escribir ficheros: este informe lo guarda el líder a partir de lo que el explorer devolvió en el chat. Copia `partes-wt-f095`. Las rutas son de sv3 (`services/partes-persistencia/`) salvo que se diga otra cosa.

## 1. Mecánica del empate

- `_content_tokens("OFIC.1ª GRUISTA")` da `['ofic','gruista']`; «1ª» se descarta (`partida_matcher.py:43-45`).
- `_token_en` (`:61-75`) admite un prefijo de 4 letras o más en los dos sentidos, así que «ofic» casa con «oficial».
- `_score_rol` (`:78-96`) da 1,00 tanto contra OFICIAL como contra GRUISTA, y las dos puntúan 0,90 (`:140`).
- `_rol_exacto` (`:99-102`) es False en las dos.
- La clave `(score, exacto, rol_score, nombre_hits)` (`:146`) sale igual y la comparación es estricta (`:151`): gana la primera hoja.
- El orden lo pone `partidas_hoja`, ordenando el código como texto (`partida_catalog.py:157`):
  - con «CI.1.9» y «CI.1.10» va antes «CI.1.10», así que gana GRUISTA (9 obras, por casualidad);
  - con «CI.01.09» y «CI.01.10» va antes OFICIAL, así que gana OFICIAL (0692 y 0730).
- `_MANDO_CI` y `_VARIABLE` no influyen. Solo las usa `ambito_categoria`, que no llama nadie; el conciliador busca siempre en CI (`partida_conciliador.py:266`).
- Cambio mínimo: un término `especifico` en la clave, detrás de `exacto`. Solo actúa entre hojas ya empatadas en `score`: no crea casados nuevos ni toca `auto_nombre`.
  - (a) Solo GRUISTA.
  - (b) General: `GENERICOS = {oficial, peon, ayudante, operario}`, comparados con `_token_en`. `especifico` vale 1 si un token no genérico de la categoría casa con el rol de la hoja.
  - Comprobado con las funciones reales sobre los roles del datamart: «OFIC. 1ª ALBAÑIL» sigue en OFICIAL, porque no hay hoja ALBAÑIL a 0,90 («AYUDAS ALBAÑILERIA» da 0,70). «OFICIAL» sigue en OFICIAL, porque es exacto. CAPATAZ y ENCARGADO no llevan tokens genéricos.

## 2. Efecto sobre los datos actuales

Fuentes: base `partes` (solo SELECT, partes activos, líneas fuera de la papelera) y hojas de CI activas y sin hijas de `stg.partidas`.

- Hay `auto_categoria` vivas en 55 combinaciones obra × categoría.
- «OFIC.1ª GRUISTA» suma 587 líneas en 10 obras:
  - 561 están en GRUISTA, repartidas por 0678, 0694, 0697, 0702, 0704, 0707, 0711, 0720 y 0721;
  - **26 están en OFICIAL CI.01.09, en la 0730** (obra_ide 2872024). Es el mismo empate y nadie las ha corregido.
- **Las opciones (a) y (b) dan hoy lo mismo**: cambian esas 26 líneas, de CI.01.09 a CI.01.10, y ninguna otra.
- Estado de las 26 (ningún parte aprobado): 13 `registrado` (congeladas), 11 `omitido` y 1 `borrado_sigrid`. Solo 1 es editable de verdad.
- **Hallazgo previo a F-095: el paso por categoría no respeta la congelación.**
  - `casar` solo se salta `manual` y las marcas de entrada (`partida_conciliador.py:211-214`).
  - `congelada` solo se pasa al paso de código leído (`:235`).
  - `apply_partida_matches` escribe sin condición (`sqlalchemy_parte_repository.py:357-378`).
  - El líder lo ha comprobado en el código.
- En Sigrid (datamart `personal.partes_lineas`), la 0730 tiene sus 8 líneas en GRUISTA (422417) y ninguna en OFICIAL (422416), mientras `partes` guarda las 13 registradas en 422416. En la 0692 pasa lo mismo: las 23 registradas están en Sigrid en GRUISTA 1 (416801).
  - Todo indica que `partes` cambió la partida después de registrar.
  - No es un cruce línea a línea, y la frescura del datamart no se ha comprobado.

## 3. Por qué las 8 de la 0692 no casaron por nombre

Registros 25104, 25109, 25113, 25115, 25119, 25122, 25126 y 25129.

- Son del mismo trabajador que las 47 `auto_nombre` de hoy en CI.01.10. Con el casado de hoy darían `auto_nombre` 1,00.
- Se casaron en una sola ingesta, el 23-11 de 09:35 a 09:37 UTC, y se corrigieron a mano de 12:29 a 12:46 (undo 299–304, 341 y 342).
- Las hojas GRUISTA 2 y 3 (ids 425734 y 425735) son posteriores a los ids usados ese día, así que el presupuesto se reorganizó después.
- No se puede cerrar con los datos: el datamart no guarda la historia de `obrparpar.res`. La hipótesis más probable es que el nombre entró en la hoja entre las 09:37 y las 12:29. Lo confirmaría el log de sv3 de esa hora.

## 4. La copia de sv4

- `services/partes-front/application/services/partida_matcher.py` es byte-idéntica a la de sv3, igual que `text_match.py` y `partida_catalog.py`. Ninguna de las tres está en la lista cerrada de `CLAUDE.md`, y ningún test vigila que sigan iguales.
- Solo la usa `POST /api/partes/nuevo`, el alta manual de líneas (`app.py:4460`, `:4548-4594`), para que la línea no nazca en blanco.
- Si solo se cambia sv3, una línea GRUISTA creada a mano tomaría OFICIAL, y podría registrarse así antes de que sv3 la recase.
- Recomendación: cambiar las dos copias, añadir un test gemelo y proponer al humano ampliar la lista cerrada.

## 5. Tests

- Ningún test prueba `match_partida` directamente. Lo recorren de forma indirecta con «PEON» y sin hojas que casen:
  - sv3: `test_f072_conciliacion.py`, `test_f080_juntar_lineas.py` y `test_f092_partida_normalizada.py`;
  - sv4: los del alta manual.
- Ni (a) ni (b) rompen ningún test existente.
- Faltan: el empate con los dos órdenes de código, que el nombre siga ganando, que ALBAÑIL, OFICIAL, CAPATAZ y ENCARGADO no cambien y, con (b), un caso PEÓN o AYUDANTE con oficio.

## Recomendación del explorer

- Opción (b) acotada, en las dos copias.
- Tests nuevos `services/partes-persistencia/tests/test_f095_desempate_oficio.py` y `tests/test_f095_partida_matcher_gemelos.py`.
- Que el humano decida sobre la congelación en el paso por categoría y sobre la lista cerrada de `CLAUDE.md`.

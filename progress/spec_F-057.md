VIGENTE: sirve tal cual (solo retoques de nombres)

# F-057 · revisión de la spec contra `dev` 45a96db (spec-author, 2026-11-30)

Spec aprobada el 2026-10-24 (DA1–DA5 = A) sobre `e231fb9`. Revisada requisito a requisito y tarea a
tarea contra la rama `feature/F-057-pedido-celda-todos-los-partes` en 45a96db (integra `dev`, de
F-060 a F-085). Los requisitos R1–R16 no cambian de comportamiento; ninguna decisión se reabre.

## 1. ¿Sigue el problema? Sí

- Lectura del código: `guardar_celda` (l. 2210) sigue pidiendo solo `plan.documentos` (tocados) +
  `_afectadas` (l. 2124, que excluye las líneas de la celda); `/api/undo` de `celda_edit`
  (`app.py` l. 1769) sigue con `document_ids + afectadas`.
- Test desechable fuera del árbol (scratchpad, no está en el repo), con los fixtures de
  `tests/test_f049_guardar_celda.py`: celda con `d-y` (2 extra) y `d-y2` (8 ord.) de la misma obra;
  se cambia la extra de `d-y` ⇒ pedido en `d-y`, **`d-y2` sin pedido**, `afectadas` = [], un mensaje
  con `document_id` `d-y`. Tras «Deshacer», `document_ids` = `['d-y']` y `d-y2` sigue sin pedido.
- Ninguna feature posterior lo cierra. F-068 (casar/reasignar), F-085 (cambio de clase) y F-052
  (sincronizar) piden pedidos compartidos en otros caminos, no en el editor de celda.

## 2. ¿Sirve `documentos_de_los_dias` en vez de `de_la_celda`? No tal cual

- Existe desde F-052 (2026-11-03, posterior a la spec) y la usan F-085 (cambio de clase y su
  deshacer) y la spec de F-081: partes activos con alguna línea activa de ese (recurso, fecha),
  de cualquier obra, **incidencias incluidas**.
- Cubriría a `d-y2`, pero también a un parte con solo una incidencia del recurso ese día. Con el
  escenario E12 de F-049 devuelve `['d-v', 'd-x', 'd-y']` (comprobado con el test desechable), y
  `test_f049_e12a_r39_mismo_pedido_en_y_y_x_y_un_solo_mensaje` exige que `d-v` quede sin pedido.
  Reutilizarla obliga a cambiar ese test (el contrato R38/R39 de F-049, y R16 de esta spec) o a
  filtrar incidencias en una función con cuatro usuarios. No abarata DA5: se queda en (a). Lo
  explica `design.md` §5 y lo fija un ejemplo nuevo, E10 (requirements), que caracteriza R4.

## 3. Qué cambió respecto a la del 24/10 (todo retoque)

- **requirements.md**: «El hueco» con dev 45a96db y la reproducción; nota de F-072 (entrada
  agrupada = celda distinta, ya cubierta como afectada); párrafo de `documentos_de_los_dias`;
  marca `(capa: …)` en cada R (formato actual de `specs/SPECS.md`); R16 añade
  `documentos_de_los_dias` a lo que no se toca; ejemplo E10 (incidencia del recurso ese día ⇒
  sin pedido, R4); M1 «antes de T2» (T1 ya no es rebasar, la rama está integrada).
- **design.md**: nivel de rigor arriba (`estandar`, sin disparador de `critico`); §2 con las
  líneas de hoy (`guardar_celda` 2210, `_celda` 2106, `_afectadas` 2124, `_exigir_sin_recalculo`
  1024, `undo_last` 3924, `_deshacer_creadas` 4023, `_celdas_de` 4076; `app.py` 699, 1769, 2520) y
  lo que F-061 y F-068 añadieron alrededor; §3 dice que `_deshacer_creadas` sigue devolviendo una
  tupla de dos (los tests de F-061 la llaman directamente) e importa `Iterable`; ARCHITECTURE en
  l. ~275 y ~482 (eran ~205 y ~292); §5 añade por qué no `documentos_de_los_dias`; §6 añade
  `_undos` y el escenario E10; §7 M1 avisa del sobrecuento en obras agrupadas, el despliegue ya
  no necesita sv3 (todo `dev` subió el 2026-11-28) y M2 se hace en la obra 0404 (en una obra
  real, solo con autorización expresa); §8 **Frontera** nueva (no cruza; `azure-apps/partes.md`
  l. 128 y 499 ya dicen «en los partes de la celda»); §9 **Decisiones** en la tabla de
  `SPECS.md` con «Decidido» = (a) · humano 2026-10-24 en las cinco; §10 sustituye el choque con
  F-060 (ya `done`, sobraba) por F-081 y actualiza F-047 (ya `done`).
- **tasks.md**: T1 integra `dev` solo si avanzó (y `merge-tree` si entró F-081); T4 declara E10
  como caracterización; T7 corre también `tests/test_f061_borrado.py`; T9 mutación informativa
  sin analizar supervivientes (lo que exige `estandar` hoy).

## 4. Decisiones reabiertas

Ninguna. DA1–DA5 conservan su «Decidido» (a). DA5 se reconsideró por `documentos_de_los_dias`
y sigue en (a) por el motivo del punto 2.

## 5. Manuales

- M1: el SQL sigue valiendo contra el esquema de hoy (`parte_registros`, `parte_documents`,
  columnas comprobadas en `orm_models.py`). Solo lectura.
- M2: comando y resultado esperado siguen valiendo (`recalculo_pedido_id`,
  `recalculo_terminado_id` existen); despliegue `.\redeploy_partes.ps1 -Solo sv4` (parámetro
  `-Solo` comprobado).

## 6. Frontera y gemelos

Solo sv4; sin esquema, JS, plantillas ni `azure-apps`. `edicion_celda.py`, `parte_repository.py`
y `app.py` no están en la lista cerrada de gemelos de `CLAUDE.md`; F-057 no toca
`congelacion.py`, `orm_models.py`, `jornada_resolver.py`, `festivos_guardados.py` ni
`obras_agrupadas.py`.

## 7. Riesgos

- F-081 (spec en revisión en `partes-wt-f081`) toca los mismos ficheros en otros sitios: choque
  de desplazamiento, sin hunks comunes según su design.
- Los de la spec original (cola caída con un congelado que tenía Q; más partes en espera ~30 s).

## 8. Fuera de alcance

- Que los partes con solo incidencias esperen a la pasada (lo hacen F-085 y F-052 por su camino;
  F-049 los deja fuera a propósito).

## 9. Preguntas para el líder

- Ninguna bloqueante. Si el humano prefiere que también esperen los partes con solo incidencias
  (reutilizar `documentos_de_los_dias`), es otra decisión: cambia el contrato de F-049 y un test
  suyo, y habría que reescribir R4, R11, R12, R14 y R15.

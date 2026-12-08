# Exploración F-080 · juntar líneas sin partida o en la misma partida (sv3)

Solo lectura. Rutas relativas a `services/partes-persistencia/` salvo que se diga.

## 0. Hallazgo que cambia el planteamiento

En la ingesta **no existe un «después de conciliar partidas» en memoria**. El
orden real de `PersistPartePipeline.run` (`application/pipelines/persist_parte_pipeline.py`):

| Línea | Paso |
|---|---|
| 205 | `normalize` → `parte.registros` (reparto por partida LEÍDA, `parte_normalizer.py:244-343`) |
| 208-209 | `_match`: obra/entrada F-072, trabajador (`empleado.reside`), código de hora |
| 215 | `_compute_review_required` |
| 219 | festivos (F-032) |
| 230-239 | `save_parte` → INSERT de las líneas (`sqlalchemy_parte_repository.py:1226-1375`) |
| 251 | `_conciliar_partidas_safely` → `PartidaConciliador.conciliar_todos()` sobre **todos** los partes activos, **en BD** |
| 252 | `_conciliar_recursos_safely` → recurso + **extras por exceso de jornada** (`recurso_conciliador.py:685-857`) |

La partida casada solo existe en BD tras la línea 251. Hay dos sitios posibles:

- **A (recomendado): en memoria, entre `_match` y el guardado** (tras la línea
  209, dentro del `if self._matcher_provider is not None`), **anticipando** la
  partida con el mismo código del conciliador. Se guarda ya una sola línea.
- **B: en BD, entre 251 y 252.** Descartado: (1) tras el commit de 239, otra
  réplica o un recálculo de sv4 puede pasar `conciliar_todos` de recurso sobre
  las líneas nuevas y crear `extra_auto` emparejadas por `line_index`
  (`clave_pareja`) antes de que juntemos ⇒ extras huérfanas o candado F-046;
  (2) borrar filas ya escritas; (3) método nuevo en el repositorio y en el
  puerto ⇒ 4 ficheros, fuera de `express`.

**Cómo anticipar sin duplicar lógica (A):** partir `PartidaConciliador.conciliar_todos`
(`application/services/partida_conciliador.py:143-225`) en
`casar(registros: list[dict]) -> list[dict]` (cuerpo actual 146-214, sin
reindentar) y `conciliar_todos()` = fetch + `casar` + `apply_partida_matches` + log.
El pipeline le pasa dicts con la forma de `fetch_registros_para_partida`
(`sqlalchemy_parte_repository.py:283-294`: `registro_id`=índice, `obra_ide`,
`obra_codigo`, `categoria`, `nombre`=`empleado.nombre or nombre leído`,
`partida_match_method`=None, `partida_leida`=`reg.partida`). La caché TTL 600 s
de `_partidas_obra` (114-141) hace que la segunda lectura en 251 salga gratis
y con el mismo presupuesto. Obra sin presupuesto: `fetch_partidas_obra` devuelve
`[]` (`infrastructure/sigrid/sigrid_api_client.py:265-290`) ⇒ leída no
encontrada ⇒ `sin` (`partida_conciliador.py:170-181`): el caso Porsan.

Coherencia posterior: la línea juntada conserva la `partida` leída de la
primera; `conciliar_todos` (251 y siguientes ingestas) la recasa con esa leída,
su categoría y su nombre ⇒ el mismo resultado que se anticipó.

## 1. Punto exacto

`persist_parte_pipeline.py:209`, justo después de `self._match(parte)` y
antes de `_compute_review_required` (215), festivos (219) y `save_parte` (230).
Método nuevo `_juntar_lineas_safely(parte)` (best-effort: cualquier excepción
⇒ WARNING y no se junta nada). Condiciones para juntar: conciliador de
partidas cableado y con `casar`, obra casada (`parte.obra.ide`), y partida
anticipable para todas las líneas implicadas.

## 2. Interacciones

- **Extras por exceso de jornada** (`recurso_conciliador.py:685-857`, F-045
  `reparto_ponderado`): corren **después** (252), sobre lo guardado. Juntar
  antes es lo correcto: el total del día y el peso por obra no cambian; solo
  se reparte la cuota de esa obra sobre una línea en vez de dos (una
  `extra_auto` en vez de dos). Las extras explícitas negativas (−1, −1) se
  juntan en −2 y cuentan igual en el peso (`_lineas_dia`, 861-904).
- **Incidencias:** nunca se juntan (`es_incidencia`; sus `horas` son días,
  `parte_normalizer.py:345-359`).
- **Obras agrupadas (F-072):** con `parte.entrada`, todas las líneas llevan la
  partida de la entrada (`save_parte` 1330-1370, `_campos_entrada` 1391-1402) y
  `casar` las salta (método en `MARCAS_ENTRADA`, 150) ⇒ el pipeline usa
  `parte.entrada.ide` como partida de todas ⇒ se juntan (misma partida).
  Agrupada sin entrada ⇒ el parte va sin obra ⇒ no se junta (ver D5).
  `obras_agrupadas.py` (copia byte-idéntica en 4 servicios) **no se toca**.
- **Recálculo de un parte ya ingerido (F-042/F-043/F-049):** **no** pasa por
  `run`. El recálculo de sv4 es `despacho._recalcular` →
  `RecursoConciliador.conciliar_todos` (`interface_adapters/workers/despacho.py:75-86`;
  endpoint `interface_adapters/api/app.py:380-389`); F-049 añade líneas desde
  el portal (sv4). Nada de eso junta: las líneas que el humano separe o añada
  a mano nunca se vuelven a juntar. Solo ingestas nuevas, como pide la feature.
  Un PDF nuevo del mismo día/obra (reemplazo, `_deactivate_same_day_obra`) sí
  es ingesta nueva y se junta.
- **Congeladas (`esta_congelado`, `recurso_conciliador.py:126-150`):** sin
  interacción. Las líneas de un documento nuevo nacen con `sigrid_estado`
  NULL y `approved=False`; se junta antes de que existan en BD.
- **Campos que se pierden** (columnas en `infrastructure/database/orm_models.py:203-319`):
  no hay `texto`/observaciones ni `pos` por línea en sv3; el `tex` de Sigrid
  es solo la marca de pruebas y `pos` lo pone sv5
  (`services/partes-transfer/application/pipelines/registro_pipeline.py:981-1039`);
  la synckey es `partes:<registro_id>` ⇒ una línea juntada = una `hmores`.
  Se pierden de las líneas absorbidas: `line_index`, `empleado_line_no`,
  `partida` leída, `trabajador_nombre_leido`/DNI leído si venían de otra fila,
  `categoria`, `confianza_pct`, `empleado_match_*`, `hora_match_method`. El
  original completo sigue en `parte_documents.raw_extraction_json`. Huecos en
  `line_index` son inocuos: sv4 numera las nuevas con `max(line_index)+k`
  (`services/partes-front/infrastructure/database/parte_repository.py:2194-2202`).

## 3. Decisiones (con recomendación)

| # | Decisión | Recomendación |
|---|---|---|
| D1 | Clave | Mismo `empleado.reside` (no None), `tipo_hora` (`normal`/`extra`), `hora.ide` (no None), partida anticipada. Documento ⇒ misma fecha y obra. Sin recurso casado o sin código de hora, no se junta (van a revisión igualmente). |
| D2 | ¿Entre filas distintas del papel? | Sí, por recurso, no por fila: «−1 −1» no lo puede producir una sola fila del normalizador (una fila con partidas da UNA extra negativa, `parte_normalizer.py:301-302`), así que en Porsan la IA probablemente dio dos filas. **Verificar en el `raw_extraction_json` del caso** antes de cerrar. |
| D3 | Qué conserva la línea | Todo de la primera (menor `line_index`), incluida la `partida` leída; `horas` = suma; `horas_extra_leidas` = suma de las no nulas, redondeada a 2, None si 0 (criterio de `parte_normalizer.py:315-325`); `confianza_pct` = la mínima (opcional; la primera también vale). |
| D4 | Orden | La juntada ocupa el sitio de la primera; el resto mantiene su orden. Sin renumerar. |
| D5 | Sin obra casada | No juntar: al asignar la obra en el portal, la conciliación recasaría las leídas por separado. |
| D6 | Signo | Suma algebraica. En la práctica no hay mezcla: las `normal` son > 0 y desde F-048 las `extra` leídas solo son negativas, y el tipo está en la clave. |
| D7 | Suma 0 | No juntar (se deja como venía). Prácticamente inalcanzable por D6; evita una línea de 0 h. `horas` None ⇒ no se junta. |
| D8 | Presupuesto ilegible (Sigrid falla: `casar` no devuelve la línea) | No juntar esas líneas. |

## 4. Ficheros y tests

Código (3 ficheros, cuentan para el carril):
1. `application/services/partida_conciliador.py` — extraer `casar` (~15 líneas de diff).
2. `application/pipelines/persist_parte_pipeline.py` — paso 4 ter en el
   docstring, llamada en 209 y `_juntar_lineas_safely` (~35-40).
3. `application/services/juntar_lineas.py` (nuevo) — función pura
   `juntar(registros, partida_de) -> list[RegistroNormalizado]` (~70-80).

Total estimado ~120-135 líneas de 150. **Justo**: si el implementer se pasa,
sube a `estandar` (regla «sube solo»). `docs/ARCHITECTURE.md` describe F-048 en
detalle (207-216) y un párrafo F-080 sería natural, pero **sería el 4.º fichero**
(`docs/**` no está en `no_cuentan`): o no se documenta, o se sale del carril.

Tests nuevos: `tests/test_f080_juntar_lineas.py` (no cuentan):
- `test_f080_a1_porsan_sin_presupuesto_dos_partidas_una_linea` (4 + 4 con leídas
  01-01/01-02, obra con `fetch_partidas_obra` = [] ⇒ una de 8; −1/−1 ⇒ una de −2).
- `test_f080_a1_misma_partida_se_juntan` (leídas equivalentes `03.09`/`3-9`, y
  auto por categoría a la misma hoja).
- `test_f080_a1_suma_horas_extra_leidas`, `test_f080_a1_entrada_f072_se_juntan`.
- `test_f080_a2_partidas_distintas_no`, `test_f080_a2_una_con_partida_otra_sin_no`.
- `test_f080_a2_distinto_tipo_hora_recurso_no`, `test_f080_incidencias_no`.
- `test_f080_sin_obra_no`, `test_f080_presupuesto_ilegible_no`,
  `test_f080_sin_conciliador_no`, `test_f080_suma_cero_no`.
- `test_f080_conserva_la_primera` (line_index, orden, partida leída).
- `test_f080_casar_igual_que_conciliar_todos` (guarda del refactor).
Andamiaje reutilizable: `tests/f072_comun.py` (`LookupF072`, `RepoF072`, `pipeline`).

Tests existentes en riesgo: **ninguno previsto** si el paso exige
`partida_conciliador` con `casar` (`getattr`). Ningún test de pipeline cablea a
la vez `matcher_provider` y `partida_conciliador`: `test_f047_parte_nuevo_sv3.py:226-228`
lleva conciliador pero `matcher_provider=None`; `f072_comun.py:149-157`,
`test_f023_pipeline_match.py`, `test_f036_pipeline.py`, `test_f072_pipeline.py`,
`test_f032_ingesta.py`, `test_f051_lectura_dudosa.py`, `test_f054_revision_cabecera.py`
no lo cablean. El refactor de `conciliar_todos` lo cubre `test_f072_conciliacion.py`
(62-148); fuera de F-072 la cobertura del conciliador es escasa (de ahí el test
de guarda).

## 5. Carril `express` (cuatro preguntas)

1. **¿Producción, dinero, seguridad o recurso compartido?** No, con matiz.
   Cambia lo que la ingesta de producción guarda en la base propia `partes`
   (nada a nivel de servidor del PostgreSQL compartido), no escribe en Sigrid
   (eso es sv5) y no cambia totales de horas ni la partida imputada: solo el
   número de líneas. Ningún disparador de `CHECKPOINTS.md:49-57`.
2. **Ficheros/líneas vs límites (3 / 150):** 3 ficheros, ~120-135 líneas
   estimadas. Cabe justo; sin `ARCHITECTURE.md`.
3. **¿Contrato público?** No: sin columnas nuevas (`orm_models.py` intacto, no
   toca el gemelo de sv4), sin cambios de cola ni de API; `PersistParteResult`
   igual (solo `registros_persistidos` baja). `azure-apps` no cambia (C3 quater N/A).
4. **¿UI?** No se toca código de sv4, pero el portal enseñará una línea donde
   antes había dos en los partes nuevos. El humano debe saberlo.

**Veredicto:** cabe en `express` con el diseño A, pero al límite. Se sale si se
quiere el párrafo en `ARCHITECTURE.md`, si se elige B, o si el diff pasa de 150.

## 6. Riesgos y fuera de alcance

- **Pérdida del reparto manual (el más serio):** en una obra CON presupuesto,
  dos líneas `sin` por leídas no encontradas son justo las que el humano
  corrige a mano («⚠ no encontrada, asignar a mano»,
  `partida_conciliador.py:12-15`). Juntas, ya no puede dar 4 h a cada partida
  sin partir la línea. Y si una obra sin presupuesto lo recibe después,
  `conciliar_todos` (que recasa todo lo activo en cada ingesta, también lo ya
  registrado) mandará las 8 h a la leída de la primera (01-01). Alternativa a
  proponer al humano: juntar las `sin` con leídas distintas **solo si la obra
  no tiene hojas** de presupuesto, y en obras con presupuesto solo si las
  leídas son equivalentes. Contradice el alcance confirmado («en cualquier
  obra»), así que lo decide el humano.
- Las partidas automáticas por categoría pueden recasarse luego (el recurso
  pisa la categoría, `recurso_conciliador.py:332-395`). Si eran iguales, siguen
  iguales. Si eran distintas, no se juntan después: solo se junta en la ingesta.
- Duplicados de la IA (misma persona leída dos veces) salen como una línea de
  16 h en vez de dos de 8: mismo total y mismas extras, menos visible.
- Divergencia de la anticipación: solo si la caché del presupuesto caduca entre
  209 y 251 (≤ segundos). Despreciable.
- Fuera: lo ya guardado o registrado en Sigrid, recálculos, ediciones del
  portal, incidencias, sv4/sv5, `obras_agrupadas.py` y el esquema.

## 7. Decisión del humano (2026-12-07)

Sobre D1 de la PARADA 1 (alcance en obras con presupuesto), el humano: «se juntan si la partida obra
dia, etc. coincide. 2 partidas son 2 lineas». Es más estrecho que (a) y que (b): solo se juntan las
líneas con la MISMA partida (casada igual o, sin casar, con la misma partida leída, equivalente por
la normalización del conciliador), en cualquier obra. Dos partidas leídas distintas siguen siendo dos
líneas aunque las dos queden `sin`, también en obras sin presupuesto: el caso Porsan del 20/11
(01-01 y 01-02) NO se junta. D2–D4 como se recomendaban (pendiente del OK expreso a F-080).

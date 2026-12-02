<!-- progress/spec_F-088.md -->
# F-088 · spec escrita (spec-author, 2026-12-02)

Rama `feature/F-088-anadir-linea-en-conflicto`, copia `partes-wt-f088`, base `dev` a2ae96b.
Ficheros: `specs/F-088-anadir-linea-en-conflicto/` (requirements 143/150, design 226/250, tasks
15 tareas T0–T14). `python -m harness.tamano --feature F-088` dentro de los topes. No se tocó
código, ni `status` de `features.json`, ni producción, ni `azure-apps`.

## Qué se hace

- **sv5**: `ejecutar` acepta `anadir_claves` (mismo formato que `pisar_claves`). Una clave en esa
  lista que sigue siendo conflicto bajo el lock escribe la línea nueva con el `INSERT` de siempre,
  sin `pisadas`, y no toca las que chocan: en Sigrid quedan las dos. La escrita confirmada al
  releer lleva `junto_a` (ides) y `motivo` «anadida: convive con la linea N del parte P; no se
  piso», la clave va en `ResultadoRegistro.anadidas` y sale un INFO `[registro] anadida …` con
  `usuario`, sin nombres ni DNIs. Clave en las dos listas ⇒ no se escribe y WARNING. Sin
  sentencias SQL nuevas: `sigrid_write_client.py` no se toca.
- **sv4**: el modal pasa de una casilla a **tres radios por conflicto** («Pisar», «Añadir (quedan
  las dos)», «No registrar»), con «Pisar» por defecto, en los DOS modales (el de aprobar y el de
  resultado); enseña cuántas horas quedarían ese día con ese código si se añade. Envía
  `pisar_claves` y `anadir_claves` por `ejecutar` (HTTP síncrono); `encolar` rechaza
  `anadir_claves` y el publicador la vacía, como con pisar. La línea añadida queda `registrado` con
  el motivo de sv5 en `sigrid_motivo`. Sin columnas nuevas ni migración.
- «Pisar» y «No registrar» quedan exactamente como hoy (R9, caracterización).

## Decisiones abiertas (tabla en `design.md` §11, «Decidido» vacío)

| | Pregunta | Recomendación |
|---|---|---|
| D1 | ¿«Añadir» también en lo omitido sin preguntar (parte cerrado, línea enlazada, incidencia)? | (a) No: solo en los conflictos de hoy. (b) abriría la línea enlazada como conflicto sin «Pisar»; incidencia nunca (la duplicaría). M0 dice cuánto pesa (b) |
| D2 | ¿Cómo viaja la decisión? | (a) Lista nueva `anadir_claves`, solo HTTP síncrono; la cola la vacía |
| D3 | ¿Se recuerda la decisión en `partes`? | (a) No: escrita, la synckey basta; una línea nueva se decide otra vez |
| D4 | ¿Qué se hace con la suma del día en Sigrid? | (a) Se informa en el modal; no se bloquea |
| D5 | Rastro | (a) INFO de sv5 + `sigrid_motivo` + `sigrid_registrado_by`; sin `undo_log` |
| D6 | Forma del control | (a) Tres radios en los dos modales; en el de resultado, lo dejado en «No registrar» vuelve así |
| D7 | ¿«Pisar» por defecto aunque lo que choca sea de esta app? | (a) Sí, siempre (literal del humano) |

## Rigor y frontera

- **`critico`**, disparador 2: escribe en `hmores` de Sigrid (`ruesma`).
- **Cruza la frontera: sí.** Sin recurso compartido nuevo; cambia el contrato sv4 → sv5 que
  documenta `azure-apps/partes.md` (§3.4 ≈142 y ≈553, §3.5 puntos 5 y 6 ≈809–831, nota a
  `porcentajes` ≈919–935). Lo actualiza el implementer en commit aparte (T10), push del humano.
- Despliegue sin interruptor: sv5 primero, después sv4. sv4 nuevo con sv5 viejo falla a lo seguro
  (Pydantic ignora el campo; la línea queda `conflicto`).
- Servicios: sv4 y sv5. **Ningún gemelo de la lista cerrada se toca**; nada se copia entre servicios.

## Riesgos

- Horas duplicadas por error de clic: mitigado con «Pisar» por defecto, la suma a la vista y el rastro.
- La clave no lleva los ides vistos: si entre el modal y la escritura aparece otra línea que
  choca, «añadir» (como «pisar» hoy) se aplica a todas. No destructivo para añadir; fuera de alcance.
- Una añadida que no entra (parte cerrado entre medias) vuelve a preguntarse con «Pisar» por
  defecto al reaprobar (D3 (b) lo evitaría con esquema nuevo).
- Una línea posterior del mismo recurso, día y código choca con las dos: «Pisar» las pondría a 0
  a las dos (R12, deliberado: se decide otra vez).

## Fuera de alcance

D1 (b)/(c); el reajuste F-046 sigue rechazando una extra nueva que choca; selectores «todas»;
D7 (b); guardar la decisión (D3 (b)); atar la decisión a los ides vistos.

## Hallazgos del código

- `clave_conflicto` es `recurso|fecha|horide`, sin partida (salvo obra agrupada, donde los choques
  filtran por partida pero la clave sigue sin ella): una decisión se aplica a todas las líneas del
  portal y de Sigrid de esa clave. Ya pasa con pisar.
- Ya hoy una línea del portal choca con OTRA del portal ya registrada (`partes:<otro id>`); pisarla
  la deja a 0 en Sigrid y `registrado` en el portal (F-052: `anulada_en_sigrid`). «Añadir» es la
  salida limpia; por eso D7 existe.
- Modal de resultado: si se desmarca un conflicto y se marca otro de la misma obra, el desmarcado
  vuelve a salir MARCADO para pisar (`mostrarResultadoGrupos`). D6 (a) lo corrige.
- El reajuste F-046 mira choques solo para extras NUEVAS (`reajuste_lineas.veredicto_nueva`), sin
  exigir horas, y los rechaza; una línea añadida existente se reajusta sin problema.
- La franquicia lee E de Sigrid (`extras_del_periodo`): con una `HE*` añadida, E incluye las dos.
- F-081 (spec sin aprobar): no chocan en comportamiento (F-081 no toca `registro_pipeline.py` ni
  `pisado.py`); sí en texto en varios ficheros comunes (lista en `design.md` §6).
- Tests que fijan los textos de hoy y se enmiendan con su porqué: `test_f053_textos_pisado.py` r19,
  `test_f022_reparto_obras.py` ≈362, `test_f022_vistas_seleccion.py:396`.

## M0 pasada por el líder (2026-12-02, solo lectura en `partes`)

- En `conflicto`: 0 líneas. Omitidas por `linea_enlazada`: 0. Por `parte_cerrado`: 0. Por
  `incidencia_en_sigrid`: 1 (obra 0694, CIV del 16/10, omitida el 11/11).
- Mide el estado de hoy, no la historia: un conflicto ya pisado no deja rastro en estas columnas.
- Lectura: D1 (b) y (c) no tienen hoy ningún caso que resolver; se sostiene D1 (a).

## Preguntas para el líder

1. Pasar **M0** (`design.md` §7, lectura P, solo lectura) antes de enseñar la spec: da cuántas
   líneas están hoy en `conflicto` y cuántas omitidas por `linea_enlazada`/`parte_cerrado`, que es
   lo que decide si D1 (b) vale la pena.
2. Orden frente a F-081: ninguna bloquea a la otra; la segunda en integrarse resuelve el merge de
   texto.
3. Verificaciones manuales M1–M3 (modo pruebas, obra 0404, con limpieza): local, las hace el humano
   o el implementer con su permiso, como en F-085.

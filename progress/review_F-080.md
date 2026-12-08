Revisión completa (pasada 2, por cambio de carril `express` → `estandar`), sobre HEAD 2976d41, diff `dev...HEAD` (merge-base 8c7c98d).

# F-080 · Review

**Veredicto: CHANGES_REQUESTED.** Solo por documentación: `progress/impl_F-080.md` no trae la
sección «Evidencias», que en `estandar` es obligatoria (C4 bis). El código es correcto y no hay que tocarlo.

Pasada 1 (`express`, sobre 5b660a8): CHANGES_REQUESTED solo por la PUERTA TAMAÑO (impl 86 > 40), ya resuelta.

**Por qué completa y no incremental:** cambia el nivel, así que todo el diff se mide contra los
criterios de `estandar`. Se releen los tres ficheros de producción y el test. El delta del ciclo 1
(799faa2..HEAD) es O1 y O3, y no cambia el comportamiento.

## Nivel de rigor
`estandar`, declarado en `harness/features.json`. Exige fase RED y cobertura. La mutación y la capa
e2e son informativas (`harness/rigor.json`). El diff no toca `harness/rigor.local.json`; su capa
local solo trae `mutacion.timeout_por_mutante_s`. Tope de esta review: 140 líneas.

## C1 · Portero
`ARNES_SIN_CACHE=1 bash harness/init.sh` en la copia: **exit 0, `ENTORNO LISTO`**, sin ningún `[KO]`.
- Raíz: 2555 passed, 50 skipped (600,9 s).
- sv1: 74 passed. sv2: 579 passed, 1 skipped.
- **sv3: 3008 passed, 2 skipped (21,8 s).**
- sv4: 4462 passed, 1 skipped (579,6 s). sv5: 2024 passed, 1 skipped.
- `[OK] PUERTA COBERTURA: 96.6% de 59 líneas cambiadas cubiertas (57/59, umbral 80% (global), nivel estandar)`.
- `[OK] PUERTA TAMAÑO: impl 103/220, review 57/140`. `PUERTA CARRIL: N/A (estandar)`. `CAPA E2E: N/A`.
- Avisos previos que no bloquean: ruff 1296 (deuda) e `infra` sin `comando_tests`.

Corrección a la pasada 1: allí atribuí 4462 a sv3. Es sv4; sv3 es 3008.

## Checkpoints
- **C1** [x] `init.sh` en verde (arriba). [x] Existen los ficheros base.
- **C2**
  - [x] Una sola feature activa (lo valida `init.sh`).
  - [x] Prioridad: F-080 era la comprometida.
  - [x] Rama `feature/F-080-juntar-lineas-sin-partida`.
  - [x] `current.md` con las secciones de F-080 (ver O6).
  - [x] `history.md` intacto.
- **C3**
  - [x] Hexagonal: `juntar` es pura en `application/services`, el pipeline orquesta y `casar` sigue
    en el conciliador sin escribir. No se tocan dominio, infraestructura, esquema ni ORM.
  - [x] Primera línea con la ruta en los dos ficheros nuevos.
  - [x] Sin `print`, sin TODOs y sin secretos.
  - [x] Reglas de `ARCHITECTURE.md`: no hay escritura en Sigrid, el paso es solo en memoria y
    best-effort, y no se toca ninguna copia gemela (`obras_agrupadas.py` incluido).
  - [x] Límite de servicio: solo sv3. `casar` se reutiliza en vez de duplicarse, y `norm_cod` pasa a
    público sin copiarse (O3 cerrado).
- **C3 bis** N/A: no entra ningún documento de fuera.
- **C3 ter** N/A: no se registra ninguna conversación. La decisión de la PARADA 1 va con fecha y cita en `features.json`.
- **C3 quater** N/A: no cambia lo que sv3 expone ni consume (cola, API, columnas). No se toca `azure-apps`.
- **C4**
  - [x] Cada `acceptance` tiene tests y pasan (tabla abajo).
  - [x] Sin red ni BBDD: Sigrid en memoria (`f072_comun`) y repositorio doble.
  - [x] Dobles, cruzados a mano con el original:
    - `_RepoPartidas` declara `fetch_registros_para_partida()` y `apply_partida_matches(updates)`,
      que existen con esa firma en `SqlAlchemyParteRepository`
      (`sqlalchemy_parte_repository.py:260,297`);
    - el `Repo` del test de refactor solo añade un atributo de clase;
    - `LookupF072` y `RepoF072` no cambian.
  - N/A MANUAL: la feature no declara verificaciones manuales.
- **C4 bis**
  - [x] Nivel declarado (`estandar`).
  - [x] **Fase RED**: `impl_F-080.md` trae la salida real («19 failed», 1 por la falta de `casar` y 18 por la de `_juntar_lineas_safely`).
    - **Reproducida por mí**: con `git archive 1593251` en el scratchpad (solo tests, sin código),
      `pytest tests/test_f080_juntar_lineas.py` da `19 failed in 1.32s`.
    - El fichero de test no cambia entre 1593251 y HEAD.
    - Es RED real, anterior al código, y no una ruptura deliberada a posteriori.
  - [x] **Cobertura**: `[OK]` 96,6 % (57/59).
  - N/A por nivel: **mutación y RM1–RM7**. Son informativas en `estandar` y la campaña la lanza el líder tras el APPROVED.
  - [ ] **«Evidencias»**: el informe no tiene esa sección. Los datos están repartidos y en parte mal etiquetados:
    - en «Salida de `init.sh`» pone «sv3: 4462 passed (10:35)», cuando 4462 es sv4;
    - falta la fila de mutación («pendiente, informativa»);
    - no hay una tabla única con los cuatro números y la fila «Capa e2e».
    - `implementer.md` la declara obligatoria y no sacrificable por el tope. Ver el cambio 1.
  - N/A **capa e2e**: `CAPA E2E: N/A (ningún servicio declara el bloque e2e)`.
- **C4 ter** N/A: `init.sh` no señala ninguna ruta sensible tocada.
- **C5**
  - [x] `sdd=false`, sin `tasks.md`. Commits `F-080: ...` por paso (RED 1593251, refactor bdf91de, código df0575c, ciclo 1 734cf68).
  - [x] Árbol limpio (`git status` vacío tras `init.sh`).
  - [x] `features.json`: `in_review`, `estandar`.

## Acceptance → tests (`services/partes-persistencia/tests/test_f080_juntar_lineas.py`, 19 en verde)

| Acceptance | Tests |
|---|---|
| A1 · se juntan (sin partida o con la misma) | `a1_misma_partida_leida_equivalente` (01.01/1-1), `a1_sin_partida_leida_en_ninguna`, `a1_misma_leida_no_encontrada`, `a1_casadas_a_la_misma_partida_por_prefijo`, `a1_suma_horas_extra_leidas_y_extras_negativas`, `a1_entrada_f072`, `conserva_la_primera_y_el_orden` |
| A2 · no se juntan (Porsan) | `a2_porsan_sin_presupuesto_dos_partidas_dos_lineas`, `a2_partidas_casadas_distintas_no`, `a2_una_con_partida_otra_sin_no`, `a2_distinto_tipo_hora_no`; además `distinto_recurso`, `incidencias`, `sin_obra`, `presupuesto_ilegible`, `sin_conciliador`, `suma_cero`, `horas_none` |
| A3 · `init.sh` verde y APPROVED | `init.sh` en verde; APPROVED pendiente del cambio 1 |
| Refactor de `casar` | `casar_igual_que_conciliar_todos` (auto, leída, manual, VAR R20, sin obra, no encontrada) y `test_f072_conciliacion` |

## Revisión del código (diff completo)
- **`partida_conciliador.casar`**: el cuerpo es el de antes, sin escribir.
  - `casados` cuenta `partida_ide is not None`. Es equivalente, porque `_sin` y R20 ponen None y las ramas casadas llevan `nodo.ide` o `m.partida.ide`.
  - Si Sigrid falla, `continue` deja la línea fuera de `partida_de`, así que no se junta.
- **`_juntar_lineas_safely`**:
  - los dicts que construye tienen las mismas claves que `fetch_registros_para_partida`,
    incluido `nombre = empleado.nombre or leído`, como `emp_nom or leido` en el repositorio;
  - corre después de `_match`, que es donde se fija `parte.entrada`, y antes de
    `_compute_review_required` y de `save_parte`;
  - el conciliador llega cableado en producción (`interface_adapters/api/app.py:345`).
- **`juntar` (O1 cerrado)**: primero calcula todos los grupos en `cambios` y después muta, así que un fallo a medias ya no deja una línea sumada con sus absorbidas vivas.
- **Bordes comprobados**:
  - prefijo 03.09 / 03.09.01: la línea que queda es la 03.09, que la reconciliación en BD vuelve a casar al mismo nodo;
  - una línea `ide` frente a una `sin`: no se juntan;
  - leída vacía o en blanco: `norm_cod` da `()`, igual que sin leída.

## Cambios requeridos
1. **`progress/impl_F-080.md`: añadir al final la sección `## Evidencias`**, con la tabla de
   `implementer.md` («Sección "Evidencias"») y números reales:
   - tests: 19 de F-080 en verde, sv3 `3008 passed, 2 skipped`;
   - cobertura: `96.6% (57/59)` de `PUERTA COBERTURA`;
   - mutación: «pendiente: campaña informativa del líder tras el APPROVED»;
   - tiempo de la suite de sv3: el que imprime pytest (21,8 s en esta pasada);
   - fila «Capa e2e: N/A (`CAPA E2E: N/A`)».

   Corregir además en «Salida de `init.sh`» la etiqueta «sv3: 4462 passed (10:35)»: es sv4.
   No hay que tocar código. Después, `bash harness/init.sh` hasta `ENTORNO LISTO` y anotar la
   línea `PUERTA TAMAÑO` resultante.

La pasada 3 será incremental desde 2976d41: lo demás queda dado por bueno.

## Observaciones (no bloquean)
- **O2** (sigue para el humano): si la primera línea casa X por categoría y la segunda casa X por leída, queda la automática.
- **O4**: el `casar` anticipado duplica en el log los WARNING de «NO encontrada».
- **O5**: el portal verá una sola línea; las absorbidas pierden `line_index`, leída y categoría. El original sigue en `raw_extraction_json`.
- **O6** (para el líder): la cabecera de `progress/current.md` dice «Feature activa: ninguna» con F-080 en `in_review`.
- **O7**: `docs/ARCHITECTURE.md` no menciona el paso nuevo de la ingesta. Ya no hay tope de carril
  que lo impida. Conviene una línea en el flujo de sv3, en esta feature o como deuda anotada.

## Automejora (propuesta, no aplicada)
`leader.md`, regla del carril: al subir una feature de `express` a otro nivel, el relanzamiento del
implementer debe pedir de forma explícita lo que el nuevo nivel añade al informe («Evidencias» y,
si falta, la fase RED). Aquí el ciclo 1 cerró O1 y O3, pero no adaptó el informe a `estandar`.

Revisión de evidencias desde a4a8d2f (APPROVED de la pasada principal 3), sobre HEAD 9ae663f; delta: solo tests, `progress/` y `tasks.md`.

# F-089 · Review

**Veredicto: APPROVED.** La campaña cumple la regla de `critico`. Recalculé el alcance, los mutantes y la
muestra, y coinciden mutante a mutante. Los 16 supervivientes y los 2 timeouts tienen su veredicto. Reproduje a
mano 5 huecos, 2 equivalentes y 2 mutaciones de orden (RM7). Queda 0 sin justificar.
- **Pasada principal 3: APPROVED** sobre a4a8d2f (C-3, C-4, C-5 y O7 cerrados; invariante de deshacer en las 9
  acciones). P1 y P2 dieron CHANGES_REQUESTED (C-1 a C-5), todo cerrado. Su detalle está en el historial de git
  de este fichero (`git show a4a8d2f:progress/review_F-089.md`).

## Nivel de rigor
`critico`, declarado: fase RED, cobertura ≥ 90 %, mutación con uno por línea, el 60 % de los candidatos acotado a
[100, 300] y semilla 20261030. La e2e es informativa. El diff no toca `harness/rigor.local.json`. Tope: 140 líneas.

## Pasada de evidencias
- **Delta** (`git diff --stat a4a8d2f..HEAD`): `test_f089_deshacer.py` (+76), `_rutas.py` (+1), `_despacho.py`
  (+5/-1), `_pasada.py` (+58), `progress/` y `tasks.md` (T18 `[x]`). **Ningún fichero de producción.** Nada de lo
  aprobado queda invalidado.
- **Portero.** No lo relancé. Leí el log del líder (`init_f089_t18.log`, sobre 258c8ee): `ENTORNO LISTO`.
  - Raíz: 2565 passed, 50 skipped. sv4: 4578 passed, 1 skipped.
  - `PUERTA COBERTURA` 99.1 % (437/441). `PUERTA TAMAÑO`: impl 215/220, review 136/140.
  - Desde 258c8ee solo cambian `progress/` y `tasks.md`.
- **Regla del nivel (cabecera del informe, log y JSON).** 255 generados, 165 candidatos (uno por línea) y tope
  `min(300, max(100, ceil(0,6 × 165) = 99))` = **100**. Semilla `20261030`, `fiable: true`, 0 sin veredicto.
  Base en verde en los 3 workers. Ni cabecera «CAMPAÑA NO VÁLIDA» ni ningún `PENDIENTE`.
- **Recálculo independiente.**
  - `alcance_de_feature("F-089")` da 15 ficheros y 1087 líneas.
  - `generar_mutantes` sobre las fuentes de a4a8d2f da 255 mutantes, con el mismo reparto por fichero.
  - `seleccionar(..., ReglaMuestreo(True, 0.6, 100, 300), 20261030)` da C = 165, tope 100. **Los 100 coinciden
    con los del JSON**: diferencia simétrica 0 en (fichero, línea, operador, original, mutado).
  - Veredictos del JSON: 82, 16 y 2.
  - La campaña duró 25795 s (más de 60 s), así que no la reejecuté: me quedé en el recálculo puro más RM1-RM7.
- **Ficheros sin mutantes (6). Prueba de control** sobre el fichero entero, sin exclusión de alcance:
  - `orm_models.py` ×2: 218 mutantes; `recalculo_publisher.py`: 3; `persist_parte_pipeline.py`: 159;
    `pareja_extra.py`: 37; `api/app.py`: 55.
  - El generador funciona, así que los ceros son legítimos. Las 6 declaraciones (docstring, constantes de texto,
    import con llamada, argumento de cableado) se sostienen.
- **RM1.** El informe midió `a4a8d2f656db…`. HEAD difiere solo en tests y papeles, así que el alcance medido es el
  revisado.
- **RM2.** Línea base: sv4 1200 s y sv3 68 s. La media por mutante juzgado con la suite entera es 548,7 s; es más
  baja que la base porque se corre con `-x` y mueren el 82 %. 100 × 548,7 / 3 workers ≈ 18,3 ks, más la base
  (~1,3 ks) y el repaso en serie (~0,7 ks de base y 2 timeouts de 1306 s), cuadra con los 25,8 ks. No hay salto
  de orden de magnitud.
- **RM3.** Repasé los muertos de los operadores con más riesgo de equivalencia (veracidad, booleano, entero y
  ternario: 26). Ninguno es equivalente:
  - `frozen=True→False` quita el `__hash__`.
  - Los `get(..., 0→1)` de 607-610 se alcanzan con dobles que devuelven un dict parcial.
  - El `while True→False` de 763 deja la función sin retorno.
- **RM4: 5 huecos reproducidos a mano** en una copia aislada (`git archive HEAD` en el scratchpad,
  `rev089ev\copia`). El mutante sale de `generar_mutantes` + `aplicar_mutante`, y lo corro con
  `sys.executable -m pytest`. Primero con el mutante y después sin él:
  - `parte_repository.py:797` (`or {}`→`and {}`): `…t18_liga_por_el_id_de_la_superviviente` **1 failed / 1 passed**.
  - `:4315` (`or []`→`and []`): `…t18_liga_por_el_snapshot_de_documento` **1 failed / 1 passed**.
  - `:4412` (`in`→`not in`): los dos `…t18_r21_*` **2 failed / 2 passed**.
  - `sqlalchemy_parte_repository.py:751` (ternario): `…t18_r10_pareja_leida_…` **1 failed / 1 passed**.
  - `despacho.py:62` (`False`→`True`): `…r11_firma_ilegible_…` **1 failed / 1 passed**.
- **RM5: equivalentes.** Reproduje la demostración de todos:
  - `ParteRegistroOrm`, `Junta` y `PeticionJuntar` dan `__bool__`/`__len__` False False, y
    `bool(PeticionJuntar(frozenset()))` es True.
  - Con lupa, los dos que pidió el líder:
    - **`despacho.py:139`**: `leer` sale de `getattr(..., None)`, así que es `None` o un método enlazado
      (`SqlAlchemyRecalculoSeguimiento.documentos_del_pedido`, l. 58), siempre verdadero. Lo apliqué en la copia:
      `test_f089_despacho.py` **29 passed**. Equivalente.
    - **`sqlalchemy_parte_repository.py:171`**: `vista_revertida` (`pareja_extra.py:142-161`) y `quedan` filtran
      la MISMA lista `crudas` con la MISMA condición (`registro_id not in borrar`) y en el mismo orden, así que
      las longitudes son siempre iguales y `strict` nunca actúa. En la copia: `test_f089_pasada.py` **45 passed**
      con y sin el mutante. Equivalente.
  - 4449, 4478, `juntar_lineas.py:213` y `recurso_conciliador.py:596` y `:698`: mismo argumento (`None` o un
    objeto sin `__bool__`). Se sostiene.
- **RM6** N/A: no se quitó ninguna guarda. Los 9 huecos se cierran con tests y los equivalentes no tocan código.
- **RM7.** No hay ningún requisito central de orden, pero sí el orden de bloqueo de C-4 y O5. Lo bajé un paso por
  colaborador, en la copia:
  - (a) partes tras líneas: cae `test_f089_c4_bloquea_el_parte_antes_que_sus_lineas`.
  - (b) líneas tras leer las juntas: cae `test_f089_o5_bloquea_antes_de_buscar_las_juntas`.
  - Los dos son de la propia feature: 1 failed, 36 passed.
- **Timeouts (2), bucles de verdad:**
  - `parte_repository.py:4344`: `cambio = True` dentro de `while cambio:` no termina nunca.
  - `sqlalchemy_parte_repository.py:766`: con `if fuera:` el `while True` de `_confirmar_juntas` no retorna con
    `fuera` vacío.
  - Los dos siguieron en timeout en el repaso en serie, sin contención (base de 653 s y tope de 1306 s). No es
    lentitud: son mutantes detectados.
- **Tests nuevos.** Prueban comportamiento observable (qué juntas se ligan, `lineas_separadas`/`omitidos`, la
  pareja leída de un miembro absorbido entre leer y escribir, los kwargs de la llamada), no la forma del código.
  - `_ligadas` llama a `_juntas_ligadas` directamente; es aceptable, porque es la regla de design §7.
  - Usan SQLite en memoria y dobles: ni red ni base real.
- **Papeles.** «Verificación» y «Evidencias» de `impl_F-089.md` citan el mismo init (258c8ee) con las cifras del
  log, y la mutación con los totales del informe. «Pendiente» deja solo T19-T20 (MANUAL) y el push.
  - Los tests nuevos cuadran: sv4 112 + 4 `t18_*` = 116 (de 4574 a 4578 en la suite) y sv3 131 + 3 = 134.

## Checkpoints
- **C1** [x] Portero en verde: sin caché en la pasada 3, y el del líder sobre 258c8ee.
- **C2** [x] Una sola feature activa (`in_review`), en su rama, con `current.md` al día y `history.md` intacto.
- **C3** [x] Hexagonal. [x] Ruta en la primera línea. [x] Sin `print`, secretos ni nombres en los logs.
  [x] Ningún gemelo tocado.
- **C3 bis / C3 ter** N/A: no entra ningún documento de fuera ni se registra ninguna conversación.
- **C3 quater** [x] azure-apps `838c2e1`, `f0bd9a8` y `555ef44`: solo `partes.md`, en commits aparte y sin push.
- **C4** [x] R1-R30 con tests trazables y en verde (el invariante cubre las 9 acciones). [x] Sin red ni base
  real. [x] Los dobles imitan al real.
- **C4 bis**
  - [x] `critico`. [x] RED real (P1, ciclos 1 y 2). [x] Cobertura del 99,1 %. [x] «Evidencias» completas.
  - [x] Mutación con la regla del nivel, recalculada. [x] 0 supervivientes sin justificar: 9 huecos cerrados y
    7 equivalentes demostrados.
  - [x] RM1-RM7 (arriba). [x] Ficheros sin mutantes con declaración y prueba de control.
  - Capa e2e N/A: ningún servicio declara el bloque e2e.
- **C4 ter** N/A: `init.sh` no señala rutas sensibles.
- **C5** [x] T1-T18 y T21 con sus commits `F-089 Tn: …`. [x] Árbol limpio. T19-T20 (M1, M0) son MANUAL, tras
  desplegar.

## Requisitos → tests
- R1-R29: `test_f089_rN_*`. R30: los guardianes de gemelos.
- Ciclos: `c1_*`, `c2_*`, `o5_*` y `c3_*` (invariante, 38 casos), y `c4_*`.
- T18: `t18_*` (sv4 ×4, sv3 ×3), `r16_editar_linea_…` y `r11_firma_ilegible_…` reforzados.

## Observaciones (no bloquean)
- **O1, O4, O6 y O8**, como en las pasadas 1-3. O2: ruff, 1335 avisos. O9: `design.md` en 250/250.
- **O10.** El 60 % de 165 da 99 y el suelo lo sube a 100: la muestra es el 61 % de los candidatos. Es lo correcto
  según la regla.

## Automejora (propuesta, no aplicada)
- Las de la pasada 3 siguen en pie: el invariante de deshacer sobre TODAS las acciones de `undo_log` en C4, y la
  lista de tipos con caso o con motivo de «imposible».
- `reviewer.md`, RM5: cuando haya varios equivalentes del mismo patrón (`x is not None` → `x` con `x` de tipo sin
  `__bool__`), basta con una demostración de tipo por clase. Reproducirla vale para todo el grupo.

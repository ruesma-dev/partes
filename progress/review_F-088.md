<!-- progress/review_F-088.md -->
Revisión de evidencias desde 0cb2bbd · HEAD 0e4d947 · campaña 2 sobre f6a92ca

# F-088 · Review, pasada de evidencias (reviewer, 2026-12-03)

**Veredicto: APPROVED** (evidencias de rigor `critico`). Queda **1 superviviente**, `web/app.py:2701`,
que yo también tengo por **falso superviviente de la herramienta**. Según el nivel, la justificación
la acepta el **humano en la PARADA 2**. No pido una tercera campaña (punto 1).

Pasada principal: **APPROVED en 0cb2bbd** (a9cd837). El detalle, con la tabla requisito → test y los
checkpoints C1–C5, está en `git show a9cd837:progress/review_F-088.md`.

## Delta revisado

`git diff --stat 0cb2bbd..0e4d947`: solo `progress/mutacion_F-088.md` y `.json`, además de mis
propios informes. **Ni producción ni tests cambian** desde el SHA aprobado: el recálculo que sigue
vale para 0cb2bbd. `python -m harness.tamano --feature F-088`: OK (review 114/140, impl 220/220).
Aunque no hacía falta, pasé `ARNES_SIN_CACHE=1 bash harness/init.sh` entero: **EXIT 0**, «ENTORNO
LISTO». Suites: 2555, 74, 579, 2989, 4334 y 2024 passed, sin ningún failed. Cobertura 100 % (46/46,
critico). `CAPA E2E` N/A.

## Lo que ejecuté yo (resultado real)

| Qué | Resultado |
|---|---|
| Recálculo puro: `alcance_de_feature("F-088")` + `generar_del_alcance` (código de HEAD) | 149 líneas, 27 mutantes, 23 candidatos (uno por línea); **coincide** con el informe |
| Cruce de los 23 evaluados del JSON con lo generado (fichero, línea, col, operador, texto mutado) | 23 de 23 existen tal cual |
| Mutante 2701 (`if anadir:` → `if not anadir:`) a mano, en una copia de 0cb2bbd idéntica a HEAD en esa línea (md5 sin CR), con `PYTHONDONTWRITEBYTECODE=1` y `PYTHONPYCACHEPREFIX` vacío | **8 failed** / 128 passed: los 5 de `test_f088_envio.py` del informe y **3 más**: `test_f022_r33_{preflight,ejecutar}_payload_de_siempre` y `test_f022_r33_encolar_publicacion_de_siempre_sin_listado` |
| Prueba de control de los 5 ficheros sin mutantes: `generar_mutantes` sobre sus líneas del diff y sobre el fichero entero | 0 en las líneas del diff, en los 5. El fichero entero da 5 / 60 / 92 / 15 / 0: el generador funciona en 4, y `resultado_json.py` no tiene ningún operador mutable |
| RM7: dos mutaciones de orden a mano en sv5 (copia) | 2 MATAN (punto 3) |

## Juicio

1. **Superviviente 2701: el análisis es cierto y suficiente.** El mutante existe tal como lo dice el
   informe. Cambia la forma del payload en los dos sentidos: sin «añadir» aparece `anadir_claves: []`
   y con «añadir» falta la lista. Lo matan 8 tests, entre ellos los tres de F-022 R33 que el análisis
   no nombra. La herramienta dijo «muerto» en la campaña 1, sobre una línea idéntica y con los mismos
   tests de muerte. Un código 0 de la suite entera con ese mutante aplicado no es un veredicto
   reproducible. Juntando las dos campañas, **cada uno de los 23 candidatos lo ha dado por muerto la
   propia herramienta al menos una vez** con su línea igual: 2678, 2684 y 3529 tras los tests del
   ciclo 1, 2682 en la campaña 2 y 2701 en la 1. Además lo he reproducido a mano. Una tercera
   campaña costaría unos 75 minutos y mediría la herramienta, no F-088. No la exijo.
2. **Ficheros sin mutantes: declaraciones ciertas.** Las líneas que cada declaración nombra son las
   del diff: el docstring y `"anadir_claves": []` del publicador; los comentarios y el campo
   `anadidas` del modelo; el docstring, el comentario, el `Field` y `anadir_claves=set(...)` de la
   API; el docstring del consumidor; el comentario y `"anadidas": r.anadidas` de `resultado_json`.
   Los 7 tests citados existen. Discriminan, según mis mutaciones a mano de la pasada 1: sobre con la
   lista (P) lo caza `r17_el_sobre…`; la API sin pasar la lista (G), `r13_ejecutar_con…`; el JSON sin
   `anadidas` (K), `r3_escrita…`; la cola que añade (F), `r14_la_cola_no_anade`.
3. **RM1–RM7, con la campaña 2:**
   - RM1 [x] SHA medido `f6a92ca24e1c52dc48f0bfeb5575feaf53fce818`. Desde ahí hasta HEAD, y desde
     0cb2bbd, solo cambia `progress/`, así que el alcance medido es el que revisé.
   - RM2 [x] Línea base de sv4 836–860 s y de sv5 37–41 s; media 188,9 s; total 4345,8 s ≈ 23 × 188,9.
     La media es 0,22 veces la base de sv4, lejos de 0,1, y es la esperable con 22/23 muertos con
     `-x` y 9 mutantes de sv5. Como el tiempo total pasa de 60 s, no reejecuté la campaña: hice el
     recálculo puro y reproduje el no muerto (RM4).
   - RM3 [x] Ninguno de los 22 muertos es equivalente: todos cambian un texto, un estado o un
     código de respuesta que algún test fija. Los dos `-= → +=` de `registro_pipeline.py:903-904`
     revientan, porque `set + set` da `TypeError`.
   - RM4 [x] Aplicada sobre la copia del scratchpad (fila del 2701).
   - RM5 N/A: no se declara ningún mutante equivalente.
   - RM6 N/A: ni el ciclo 1 ni este quitan código defensivo; solo añaden aserciones.
   - RM7 [x] La regla pide mover el mutante antes del colaborador en requisitos de orden. El central
     de F-088 no es de ese tipo («qué sentencia se emite»), pero tiene un orden que importa, y probé
     dos mutaciones: (a) marcar `junto_a`/`motivo` y emitir el INFO **antes** de la relectura cae en
     `r7_parte_cerrado_al_escribir…`; (b) poner a 0 las que chocan **antes** del INSERT de una
     añadida cae en `r1_inserta_sin_pisadas…`. Las dos las cazan tests de F-088.
   - Cabecera «⚠ CAMPAÑA NO VÁLIDA»: no la lleva. «Sin veredicto (base rota)» = 0, con línea base
     por worktree. Timeouts 0, indeterminados 0.
4. **Capa e2e: N/A**, porque ningún servicio declara el bloque e2e (línea `CAPA E2E` de init.sh). La
   fila «Capa e2e» del informe del implementer lo dice.
5. **`app.js` fuera de la campaña.** La campaña muta solo Python (N/A por lenguaje). Lo cubren mis
   22 mutaciones a mano de las pasadas 1 y 2: mueren todas una vez añadido el test del ciclo 1.

## Checkpoints de C4 bis pendientes de la principal

- [x] Mutación con informe real y totales recalculados. [x] Ningún análisis ni declaración en
  `PENDIENTE`. [x] El superviviente reproducido a mano. [x] Muertos comprobados: recálculo y RM4.
- [x] Tiempo coherente (RM2). [ ] → **humano**: «cero supervivientes salvo justificación escrita
  aceptada por el humano». La justificación está escrita y la suscribo; la aceptación es suya.
- [x] Capa e2e N/A justificada. Ningún N/A sin motivo.

## Cambios requeridos

Ninguno.

## Observaciones

1. En la línea 89 del análisis, «La campaña 1 (sobre c839564, f6a92ca)» mezcla dos SHA: la campaña 1
   midió c839564, y f6a92ca es el commit de su informe. Errata sin efecto.
2. Hipótesis sin probar sobre los falsos supervivientes: las dos campañas se solaparon con mis
   `ARNES_SIN_CACHE=1 bash harness/init.sh` enteros en el mismo árbol principal (`partes-wt-f088`).
   Terminaron a las 22:50 y a las 00:53, dentro de las ventanas de las campañas (≈22:05–00:08 y
   ≈00:09–01:21, deducidas del tiempo total y de la hora del informe). En la segunda, además, hice un
   commit (a9cd837, 00:54) con la campaña corriendo. No encontré en el código ningún camino por el que
   eso restaure un worktree: el centinela es por ruta absoluta y solo se restaura ante una señal. Pero
   es lo único común a los dos casos. Hay otra coincidencia: con 3 workers y los mismos 23 candidatos
   ordenados, 2682 (índice 8) y 2701 (índice 11) caen los dos en `wk_2` del round-robin. Para
   descartarlo, conviene que la próxima campaña corra sin nada más escribiendo en ese árbol.

## Automejora (propuesta, no aplicada)

- **`harness/mutacion.py`: revalidar todo no muerto antes de contarlo.** Repetir la suite con el
  mutante aún aplicado y, antes, comprobar que el fichero en disco sigue siendo el mutado (hash). Si
  la segunda ejecución mata, o el fichero ya no es el mutado, se marca «veredicto inestable», no
  superviviente. Cuesta una suite por no muerto (en `critico` hay pocos), y los dos falsos de F-088
  los habría cazado la herramienta.
- **Guardar la evidencia de cada no muerto** en el JSON: código, las últimas 40 líneas de pytest
  (`N passed`), el worktree, el hash del fichero justo antes de lanzar pytest y la duración. Un
  «0 passed» o una duración muy por debajo de la línea base delatan al instante una suite que no
  corrió contra el mutante.
- **`CHECKPOINTS.md` C4 bis**: «un superviviente que la herramienta dio por muerto en otra campaña
  sobre la línea idéntica se reproduce a mano antes de analizarlo». Es lo que se hizo aquí, y conviene
  que sea regla.

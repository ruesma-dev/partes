<!-- progress/review_F-090.md -->
Revisión completa (pasada 1) · `git diff dev...HEAD` (base 740f2ef, HEAD c2f5414)

# Review F-090 · Calendario de respaldo de sv3 con los festivos comunes

**Veredicto: CHANGES_REQUESTED** (ciclo 1 de 2).

El código, el dato y los tests están bien: no hay que tocar nada de `services/`. Falta un punto de C4
que solo afecta a `progress/` (ver «Cambios requeridos»).

**Nivel de rigor: `critico`** (declarado). Exige fase RED, cobertura ≥ 90 % y mutación con 0
supervivientes. La capa e2e es informativa. El diff no toca `harness/rigor.local.json`. La campaña ya
estaba hecha al revisar, así que esta pasada cubre también las evidencias.

## Lo que ejecuté yo

- `ARNES_SIN_CACHE=1 bash harness/init.sh` sobre c2f5414: **verde, código 0**, sin ninguna suite por
  caché. Raíz 2565 passed / 50 skipped; sv1 74; sv2 579; sv3 3164 passed / 2 skipped; sv4 4578; sv5 2024.
  `PUERTA COBERTURA` 100 % (3/3, umbral 90 %), `PUERTA TAMAÑO` en `[OK]` y `CAPA E2E` N/A.
- **El dato**: crucé los calendarios del contraste de M1 (`logs/contraste_festivos_2026_20261211-1010.md`
  de la copia principal, solo lectura). Los días de lunes a viernes no nacionales comunes a Madrid,
  Sevilla y Tomares son exactamente los cinco del JSON. El 2026-06-04 lo tienen Sevilla y Tomares, pero
  no Madrid; el 24 y el 31 de diciembre, solo Madrid de los tres.
- **Mutantes a mano** en una copia del scratchpad, con solo los 21 tests de F-090 (base: 21 passed antes
  y después). Los nueve mueren:

| Mutación | Resultado |
|---|---|
| puerta `any(es_nacional…)` → `bool(solo_respaldo)` (la antigua) | 2 failed |
| puerta `any(` → `all(` | 8 failed |
| puerta «no está en el JSON» en vez de «es nacional» | 1 failed |
| `es_nacional`: `in` → `not in` (el que la regla «uno por línea» dejó fuera) | 10 failed |
| `es_nacional`: `[:4]` → `[:5]` (de la campaña) | 10 failed |
| `out +=` → `out -=` en el pie del informe (de la campaña) | 1 failed |
| JSON: 2026-11-02 → 2026-11-03 | 10 failed |
| JSON: 2026-12-07 → 2026-12-24 | 13 failed |
| `TablaCalendarioLaboral`: fila de Sesame O respaldo, en vez de manda la fila | 1 failed |

- **Versionado e imagen**: `git ls-files --error-unmatch` encuentra `config/calendario_laboral.json` y
  `git archive HEAD` lo incluye. La imagen se monta con `infra/build_images_partes.ps1`: robocopy de la
  carpeta (no excluye `config` ni `*.json`) y el `Dockerfile` de `infra/manifests/sv3`, con `COPY . .`.
  Su `.dockerignore` tampoco lo excluye, y ni `infra/` ni el Dockerfile definen
  `CALENDARIO_LABORAL_PATH`: vale la ruta por defecto, esa misma. Leído, sin construir la imagen.
- **Fusión sobre la copia principal**: en un clon del scratchpad con `dev` y el JSON antiguo ignorado,
  `git merge --no-ff` termina con 0, sin conflictos, y deja el JSON nuevo. Lo que dice el informe es cierto.
- **Efecto en el último laborable**: comparé el JSON antiguo y el nuevo del 2025-12-22 al 2027-01-10.
  Además de los cinco días solo cambian el 2025-12-31 y el 2026-04-01, como dice el informe.

## Cobertura de los `acceptance`

| `acceptance` | Tests (`test_f090_…`) | |
|---|---|---|
| 1 · cinco días no laborables; 24 y 31-dic laborables | `a1_*` (8 casos), sobre el JSON versionado | cubierto |
| 2 · manda la fila de Sesame | `a2_*` (2), en los dos sentidos | cubierto |
| 3 · 8 h del 7-dic sin fila, a extra | `a3_sin_fila_las_8_h_del_puente_pasan_a_extra` | cubierto |
| 4 · la puerta | `a4_*` (10 casos) | cubierto |
| 5 · `init.sh` en verde y APPROVED | esta review | `init.sh` sí; falta el APPROVED |

## Checkpoints

- **C1** [x] `ARNES_SIN_CACHE=1 bash harness/init.sh` con código 0 y sin cachés · [x] ficheros base presentes.
- **C2** [x] Una sola feature activa en esta rama · [x] prioridad: pedida por el humano el 2026-12-11 ·
  [x] rama `feature/F-090-respaldo-festivos-comunes` · [x] `current.md` con su sección (las de features
  anteriores ya estaban en `dev`) · [x] `history.md` sin cambios que pedir.
- **C3** [x] Hexagonal: `es_nacional` vive en el adaptador y solo la usa la herramienta de consola; el
  puerto y la aplicación no cambian · [x] cabecera de ruta en los `.py` (el JSON no admite comentarios) ·
  [x] sin prints, TODO, secretos ni dependencias nuevas · [x] trampas de dominio: no toca
  recurso/empleado, incidencias ni `orm_models.py` · [x] límite de servicio: solo sv3, sin gemelos.
- **C3 bis** N/A: no toca `docs/referencia/`.
- **C3 ter** [x] Las citas del humano («completa el respaldo», «respeta los dias que se digan en sesame»)
  llevan fecha en `features.json` y en `current.md`. No pude verificarlas contra el chat.
- **C3 quater** N/A: no cruza la frontera del proyecto. `azure-apps/partes.md` nombra el JSON como
  respaldo y sigue siendo cierto.
- **C4** [x] Cada `acceptance` con su test y en verde · [x] sin red ni PostgreSQL (SQLite en memoria) ·
  **[ ] las verificaciones MANUAL no están en `progress/current.md`**: solo en el informe (cambio 1) ·
  [x] dobles: `RepoFestivos.leer_todas` existe en el repositorio real; `init.sh` en verde.
- **C4 bis**
  - [x] Rigor declarado. [x] Fase RED: dos trazas reales, una por el JSON y otra por la puerta; reproduje la segunda
    (puerta antigua ⇒ los mismos 2 fallos).
  - [x] Cobertura: `[OK]`, 100 % de 3 líneas (3/3).
  - [x] Mutación: recalculé con `harness.alcance` y `harness.mutacion` ⇒ 20 líneas en alcance (15 + 5),
    3 mutantes, 2 candidatos con uno por línea, bajo el tope de 100: campaña completa. Coincide. 2
    muertos y 0 supervivientes; los dos reproducidos a mano (tabla).
  - [x] Campaña no reejecutada: 189,9 s según el informe, por encima de 60 s. Sin la cabecera «CAMPAÑA
    NO VÁLIDA» y con 0 sin veredicto.
  - [x] RM1: medida en cc63b42; desde ahí solo cambian los dos ficheros de la campaña. [x] RM2: 94,9 s ×
    2 workers frente a 72,5 s de línea base, coherente. RM5 y análisis de supervivientes N/A: no hay
    ninguno. RM6 N/A: no se quitó ninguna guarda. RM7 N/A: ningún requisito es un orden entre llamadas.
    Campaña manual y podados N/A: la automática dio mutantes y la selección estaba apagada.
  - [x] «Evidencias» presente; la fila de mutantes se quedó antigua (cambio 2).
  - Capa e2e N/A: ningún servicio declara el bloque `e2e`.
- **C4 ter** N/A: el repositorio no declara `harness/rutas_sensibles.json`.
- **C5** `tasks.md` N/A (`sdd=false`) · [x] commits `F-090 T1` a `T3` y los demás con `F-090: …` ·
  [x] árbol limpio · [x] `features.json` en `in_progress`: el estado lo mueve el líder.

## Cambios requeridos

1. **`progress/current.md`, sección F-090**: añadir las verificaciones MANUAL (humano) con su comando
   exacto. Hoy solo están en «Pendiente» de `progress/impl_F-090.md`, y C4 las pide en `current.md`
   (mismo motivo de rechazo que en F-082 y F-084). Son tres: (a) tras fusionar y antes de desplegar, en
   la carpeta desde la que se despliega, los `git ls-files --error-unmatch …` y `git grep -n 2026-12-07 …`
   del informe; (b) `infra/redeploy_partes.ps1 -Solo sv3`; (c) tras la siguiente pasada de conciliación,
   ver en el portal que las 16 h de las líneas 26811 y 26812 son extra.
2. **`progress/impl_F-090.md`, al día con la campaña**: la fila «Mutantes» de «Evidencias» dice «sin
   medir». Poner 3 generados, 2 evaluados, 2 muertos, 0 supervivientes y 2 workers, y quitar la campaña
   de «Pendiente».

Son cambios de papeleo: la pasada 2 revisa solo ese delta. Si no toca `services/`, la campaña sigue valiendo.

## Observaciones (no bloquean)

- **O1, para el resumen al humano**: a un trabajador sin fila y con jornada de 42 h (candef 9), el
  2025-12-31 y el 2026-04-01 le pasan a 6 h de ordinaria, y el resto a extra. Es la regla de F-015 y
  solo afecta a líneas sin congelar, pero la medición de producción («dos líneas») no miró esos dos días.
- **O2**: el respaldo también vale para las líneas sin DNI, no solo para quien Sesame no conoce. Los
  cinco días cuentan igual para ellas.
- **O3**: el R30 de la spec de F-032 sigue describiendo la puerta antigua. El informe lo declara; basta
  una enmienda fechada si se vuelve a tocar. `ARCHITECTURE.md` y `README_partes.md` no dicen qué hace
  saltar la puerta, así que siguen siendo ciertos.
- **O4**: nada avisa cuando llegue 2027 sin días en el JSON; solo lo dice su `_comentario`. Conviene
  apuntarlo en el backlog.

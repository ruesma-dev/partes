<!-- progress/review_F-092.md -->
Revisión incremental desde 88a47395 (pasada 2), delta `88a47395..bb01be01`. Pasada principal.

# F-092 · Review del reviewer

- **Veredicto: APPROVED** (pasada principal). Pasada 1 (`dev...c8844034`): CHANGES_REQUESTED, ciclo 1,
  solo por las MANUAL fuera de `current.md` (C4); el resto, aprobado y no se relee.
- **La feature NO pasa a `human_review`**: es `critico`, la mutación es exigida y T19 (campaña) está
  abierta, sin `progress/mutacion_F-092.md`. Siguen la pasada de campaña y la de evidencias
  (`leader.md`, «Orden de fases en `in_review`»). Se queda en `in_review`.
- **Nivel de rigor:** `critico`, declarado en `harness/features.json` (disparador 3, secretos del Key
  Vault). Exige fase RED, cobertura ≥ 90 % de lo cambiado, campaña de mutación exigida (uno por línea,
  muestreada) con cero supervivientes sin justificar, RM1–RM7 y MANUAL con su comando.
  `rigor.local.json` no cambia en la rama.

## Pasada 2 · el delta

- `git diff --stat 88a47395..bb01be01`: solo `progress/current.md` (+24). Ni código ni tests.
- `ARNES_SIN_CACHE=1 bash harness/init.sh` → **código 0**, `ENTORNO LISTO`: raíz 2631 passed / 50
  skipped; sv1 81; sv2 622; sv3 3304; sv4 4578; sv5 2024; `PUERTA COBERTURA` [OK] 100,0 % (65/65); `PUERTA TAMAÑO` [OK].
- **C4 · MANUAL en `current.md`** [x]. Cotejadas una a una con `progress/spec_F-092.md` §M0–§M6:
  - T21 (M0): la consulta SQL es la de la spec, letra a letra, con el mismo esperado («C1.8» y
    «CT.2.8» de la 0721 desaparecen si no están congeladas; las registradas de la 0720 siguen).
  - T24 (M3): `. .\00_vars_partes.ps1` y `.\add_secrets_partes.ps1 -Solo GRAPH-KEY -SoloValidar`;
    `-Solo` y `-SoloValidar` existen en el `param()` del script y `-SoloValidar` no sube.
  - T25 (M4): `-Correos "<su correo>"` (`what-if`), `-Aplicar` y vuelta atrás `-Quitar`: los tres
    parámetros existen; `ag-partes-avisos` es el `$GRUPO` del script.
  - T26 (M5): reinicio, `SHOW max_connections;` (350), la consulta de `pg_stat_activity` y la vuelta
    atrás con `parameter set ... --value 50`: igual que la spec.
  - T27 (M6): `.\redeploy_partes.ps1 -Solo sv2` y `-Solo sv3` (`-Solo` existe), `.jpeg` y `.png` de
    la 0404 y los partes a la papelera.
- **Sin datos sensibles**: ni correos (el destinatario va como `<su correo>`, D7), ni GUID, ni
  claves, ni IPs. `rg-albaranes-dev` y `psql-albaranes-rs9k2` ya están en ficheros versionados
  (`infra/00_vars_partes.ps1`, la spec, `docs/referencia/partes-proyecto.md`). Barrido con regex de
  GUID y de correo sobre `current.md`: cero.
- Nada del delta invalida lo aprobado en la pasada 1 (no toca firmas, ficheros ni el alcance medido).

## Pasada 1 · lo que ejecuté (resumen)

- `ARNES_SIN_CACHE=1 bash harness/init.sh` → **código 0**: raíz 2631 passed / 50 skipped; sv1 81;
  sv2 622 (+1 skip); sv3 3304 (+2); sv4 4578 (+1); sv5 2024 (+1); `PUERTA COBERTURA` [OK] 100,0 %
  (65/65); `PUERTA TAMAÑO` [OK]; `CAPA E2E` N/A (ningún servicio la declara); ruff 1336 (deuda previa).
- **RM7 a mano**, en una copia de `infra/` y de los tests de mi scratchpad (nunca en el árbol), con
  `sys.executable -m pytest`. Cada mutación baja una puerta un paso por debajo del colaborador al que
  precede. Las cinco ponen la suite en rojo, y la base restaurada vuelve a verde (48 passed):
  - A · destinatarios (R40) bajo `az monitor log-analytics workspace show` → 3 failed (uno dinámico con `az` doblado).
  - B · comprobación de `-Solo` (R30) bajo `az account get-access-token` → 1 failed (el dinámico).
  - C · `GET` del valor anterior (R33) bajo el `PUT` → 4 failed.
  - D · `Test-FormaSecreto` bajo `Publish-SecretoVerificado` → 1 failed (estático).
  - E · corte de `-SoloValidar` bajo la subida → 1 failed (estático).
- **`Invoke-Kv` real contra un Key Vault falso local** (HTTP en 127.0.0.1, `powershell` 5.1): `GET` de
  un secreto inexistente → `Codigo 404`; `PUT` → 200, con `Content-Type: application/json; charset=utf-8`,
  `Bearer` correcto y el cuerpo en UTF-8 que decodifica al valor exacto, incluidos `ñ`, `<&>'` y `"`
  escapada dentro de un JSON. La relectura `-ceq` da `True`. Sin red → `Codigo 0`, sin lanzar. Los
  tests del implementer doblan `Invoke-Kv`; esto cubre el tramo que ellos no ejecutan.

## Pasada 1 · focos pedidos por el líder (resumen; detalle en `git show 88a47395:progress/review_F-092.md`)

- **Partida (sv3)**: `_match_codigo_leido` solo normaliza con cero candidatos literales; R6 deja fuera
  «CI.8», «Cl.8», «CT.8» y «C18»; R9/R10 respetan las congeladas (`esta_congelado`); `juntar_lineas.py` intacto.
- **Secretos**: el valor nunca sale de memoria ni a ficheros; relectura `-ceq` y vuelta al anterior.
- **Alertas**: los tres textos vigilados existen tal cual (R42); sin destinatarios falla antes de `az`.
- **Fotos**: `mime_de_imagen` en sv2 y extensión y Content-Type conservados en sv3.
- **Límites**: no toca sv4, sv5, el código de sv1 ni las copias gemelas; nada recupera ni reprocesa partes.
- **Desviaciones 1–7 del informe**: aceptadas.

## Checkpoints

- **C1** [x] `init.sh` sin caché, código 0 en las dos pasadas · [x] ficheros base.
- **C2** [x] Una sola feature activa (`in_review`) · [x] prioridad 1, pedida por el humano · [x] rama
  `feature/F-092-entrada-de-partes-robusta` · [x] `current.md` con su sección · [x] `history.md` sin cambios que pedir.
- **C3** [x] Hexagonal: la normalización vive en `application/`, el SELECT en el repositorio y el
  Content-Type en el adaptador de almacenamiento · [x] primera línea con ruta, como el resto de
  `infra/` y de los tests (los JSON no admiten comentarios) · [x] sin prints, TODO, secretos ni
  dependencias nuevas · [x] trampas de dominio: no toca recursos, incidencias ni esquema.
- **C3 bis** N/A: no entra ningún documento de fuera en `docs/referencia/`.
- **C3 ter** [x] Las citas del humano («ok a todo, pero no recuperes…», «normalizar para casar…»)
  llevan fecha en la spec, en `features.json` y en `current.md`. No pude cotejarlas con el chat.
- **C3 quater** [x] `azure-apps` `5c29945`: solo `partes.md` (+44 −1), commit aparte y citado en el
  informe · [x] sin push (`main` ahead 9 de `origin/main`) · [x] lo que cambia (§3.2, §3.3, §5.1,
  §5.4, §5.5 y §7) coincide con la frontera de design §1.
- **C4** [x] Cada requisito vivo (R1–R19, R30–R43) tiene su `test_f092_rN_*` en verde (tabla abajo) ·
  [x] sin red ni base real · [x] **MANUAL en `progress/current.md` con su comando exacto** (pasada 2,
  bb01be01; en la pasada 1 era `[ ]`) · [x] dobles: la comprobación automática de `init.sh`, en verde.
- **C4 bis**
  - [x] Rigor declarado (`critico`).
  - [x] Fase RED con trazas reales por tarea de código (T5, T7, T9, T11, T12, T13, T15, T17), incluido
    el `KeyError: 'congelada'` y los `('parte', 18) != ('sin', None)` de R9 antes del repositorio.
  - [x] Cobertura [OK] 100,0 % (65/65).
  - [x] «Evidencias» con los cuatro números y la fila «Capa e2e».
  - Mutación, totales, RM1–RM6, supervivientes y podados: **pendiente: pasada de evidencias** (T19).
  - RM7: [x] hecho en la pasada 1 (arriba).
  - Capa e2e: N/A, `CAPA E2E: N/A` y ningún requisito `(capa: e2e)`.
- **C4 ter** N/A: no existe `harness/rutas_sensibles.json`.
- **C5** [x] T5–T18, T20 y T28 `[x]`, con commit `F-092 Tn:` por tarea. T19 es la campaña (la toca
  ahora, tras este APPROVED) y T21 y T24–T27 son MANUAL: abiertas a propósito. T1–T4, T22 y T23, retiradas ·
  [x] árbol limpio · [x] `features.json` en `in_review`.

## Cobertura de requisitos

| Req. | Test (servicio) |
|---|---|
| R1–R8 | `test_f092_r1_*` a `r8_*` en `test_f092_partida_normalizada.py` (sv3), con los casos medidos |
| R9, R10 | `test_f092_r9_*` (incluido el repositorio sobre SQLite), `r10_*`, `r9_r10_*_de_punta_a_punta` (sv3) |
| R11 | `test_f092_r11_*` en sv1, sv2 y sv3, con `tests/fixtures/f092_fotos.json` |
| R12–R17 | `test_f092_r12_*` a `r17_*` en `test_f092_mime_imagen.py` (sv2) |
| R18, R19 | `test_f092_r18_r19_*` en `test_f092_archivo_foto.py` (sv3) |
| R30–R37 | `tests/test_f092_infra_secretos.py`: estáticos y ejecutados con `powershell` |
| R38–R42 | `tests/test_f092_infra_alertas.py`: plantilla, script ejecutado con `az` doblado, R41 y R42 |
| R43 | `tests/test_f092_documentacion.py` |

## Cambios requeridos

Ninguno. El único de la pasada 1 (MANUAL en `current.md`, C4) está resuelto en bb01be01.

## Observaciones (no bloquean)

- El script de secretos ahora necesita permiso de **lectura** en el Key Vault (lee el valor anterior):
  con solo escritura se para sin subir nada (HTTP 403). Conviene que el README lo diga.
- `GRAPH-KEY` se valida recortada (`Trim`) y se sube tal cual; riesgo bajo (`json.loads` tolera blancos).
- `-Quitar` no es idempotente (`az resource delete` sobre algo que ya no existe lanza); R39 no lo pide.
- Una hoja `CI0.x` tiene forma `('CI','0',…)`: «CT 0 10» casaría con una `CI0.10` si existiera (design §11).

## Propuesta de automejora (para el humano; no aplicada)

- **«MANUAL en `current.md`» como aviso de `init.sh`** (cuarto rechazo por lo mismo: F-082, F-084, F-090,
  F-092): avisar si `tasks.md` tiene `MANUAL` abiertas que la sección de `current.md` no nombra.
- **El encargo de la pasada 2 pedía pasar a `human_review`** con la campaña de una feature `critico`
  sin lanzar. Propuesta: que `init.sh` avise si una `critico` llega a `human_review` sin `mutacion_F-XXX.md`.
- **`infra` en `harness/servicios.json`**: `init.sh` dice «NADIE está comprobando los tests de infra», y
  `tests/test_f092_infra_*.py` sí corren en la suite de la raíz.

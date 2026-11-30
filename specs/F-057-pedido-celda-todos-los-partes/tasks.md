<!-- specs/F-057-pedido-celda-todos-los-partes/tasks.md -->
# F-057 · Editor de celda: el pedido de recálculo incluye todos los partes con líneas en la celda — tareas

> DA1–DA5 decididas (A, humano 2026-10-24; `design.md` §9). Revisada el 2026-11-30 contra `dev`
> 45a96db: la rama ya integra `dev` (de F-060 a F-085). Cada tarea = un commit `F-057 Tn: ...`.
> Rama `feature/F-057-pedido-celda-todos-los-partes`; tests de sv4 desde `services/partes-front`.

- [ ] T1: Si `dev` avanzó desde 45a96db, integrarlo (si entró F-081, comprobar con `git merge-tree` que no hay hunks solapados en `parte_repository.py`, `app.py` ni `ARCHITECTURE.md`) y anotar el resultado de M1 en `progress/current.md`  |  Verificación: `bash harness/init.sh` en verde; M1 = MANUAL (líder, solo lectura) con el comando de `design.md` §7
- [x] T2: Escribir en `tests/test_f057_pedido_celda.py` los tests del núcleo (R15) y verlos en ROJO  |  Verificación: `python -m pytest tests/test_f057_pedido_celda.py -k r15` falla por `partes_restantes` ausente (traza RED en el informe)
- [x] T3: Añadir `partes_restantes` a `application/services/edicion_celda.py` (`design.md` §4)  |  Verificación: `python -m pytest tests/test_f057_pedido_celda.py -k r15` en verde
- [ ] T4: Escribir los tests de guardar (R1–R12, E1–E8 y E10) y verlos en ROJO; E10 (R4 sin `de_la_celda`), R8 y R10 son caracterización y pasan ya (se declara en el informe)  |  Verificación: `python -m pytest tests/test_f057_pedido_celda.py` falla en todos salvo E10, R8 y R10 (traza RED)
- [ ] T5: `guardar_celda` devuelve `de_la_celda` y la ruta `POST /api/matriz/celda` lo mete en el pedido y en el INFO (`design.md` §3)  |  Verificación: `python -m pytest tests/test_f057_pedido_celda.py tests/test_f049_guardar_celda.py` en verde
- [ ] T6: Escribir los tests de deshacer (R13, R14, E9) y verlos en ROJO  |  Verificación: `python -m pytest tests/test_f057_pedido_celda.py -k "r13 or r14"` falla (traza RED)
- [ ] T7: `_deshacer_creadas` devuelve `de_la_celda` (la tupla sigue siendo de dos) y `/api/undo` lo mete en el pedido de `celda_edit`  |  Verificación: `python -m pytest tests/test_f057_pedido_celda.py tests/test_f049_guardar_celda.py tests/test_f061_borrado.py` en verde y después `python -m pytest` (suite entera de sv4) en verde
- [ ] T8: Actualizar `docs/ARCHITECTURE.md` (semánticas 3 y 10, l. ~275 y ~482) y confirmar que `azure-apps/partes.md` no necesita cambio  |  Verificación: revisión del reviewer; `python -m harness.tamano --feature F-057` en verde
- [ ] T9: Campaña de mutación muestreada e informativa (rigor `estandar`, sin analizar supervivientes) sobre lo cambiado en `edicion_celda.py`, `parte_repository.py` y `app.py`; resultado en `progress/impl_F-057.md`  |  Verificación: `python -m harness.mutacion` con el nivel de `harness/rigor.json`
- [ ] T10: M2 tras desplegar sv4 (`.\redeploy_partes.ps1 -Solo sv4` desde `infra/`, lo lanza el humano; el sv3 de F-049 ya está activo)  |  Verificación: MANUAL (humano), solo lectura: `psql -X -v ON_ERROR_STOP=1 -c "SELECT id, recalculo_pedido_id, recalculo_terminado_id FROM parte_documents WHERE id IN ('<doc 1>', '<doc 2>')" "host=<servidor> dbname=partes user=<usuario> sslmode=require"` ⇒ mismo pedido y, tras la pasada, mismo terminado en los dos
- [ ] T11: Ejecutar `bash harness/init.sh` en verde  |  Verificación: salida «ENTORNO LISTO»

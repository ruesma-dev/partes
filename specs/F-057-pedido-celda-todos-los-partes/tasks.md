<!-- specs/F-057-pedido-celda-todos-los-partes/tasks.md -->
# F-057 · Editor de celda: el pedido de recálculo incluye todos los partes con líneas en la celda — tareas

> Antes de T1, el humano resuelve DA1–DA5 (`design.md` §8). Con otra respuesta que la
> recomendada, el spec-author ajusta la spec primero. Cada tarea = un commit `F-057 Tn: ...`.
> Rama `feature/F-057-pedido-celda-todos-los-partes`; tests de sv4 desde `services/partes-front`.

- [ ] T1: Rebasar la rama sobre `dev` (si F-060 ya entró, comprobar con `git merge-tree` que no hay hunks solapados en `parte_repository.py`, `app.py` ni `ARCHITECTURE.md`) y anotar el resultado de M1 en `progress/current.md`  |  Verificación: `bash harness/init.sh` en verde; M1 = MANUAL (líder, solo lectura) con el comando de `design.md` §7
- [ ] T2: Escribir en `tests/test_f057_pedido_celda.py` los tests del núcleo (R15) y verlos en ROJO  |  Verificación: `python -m pytest tests/test_f057_pedido_celda.py -k r15` falla por `partes_restantes` ausente (traza RED en el informe)
- [ ] T3: Añadir `partes_restantes` a `application/services/edicion_celda.py` (`design.md` §4)  |  Verificación: `python -m pytest tests/test_f057_pedido_celda.py -k r15` en verde
- [ ] T4: Escribir los tests de guardar (R1–R12, E1–E8) y verlos en ROJO; R8 y R10 son caracterización y pasan ya (se declara en el informe)  |  Verificación: `python -m pytest tests/test_f057_pedido_celda.py` falla en todos salvo R8 y R10 (traza RED)
- [ ] T5: `guardar_celda` devuelve `de_la_celda` y la ruta `POST /api/matriz/celda` lo mete en el pedido y en el INFO (`design.md` §3)  |  Verificación: `python -m pytest tests/test_f057_pedido_celda.py tests/test_f049_guardar_celda.py` en verde
- [ ] T6: Escribir los tests de deshacer (R13, R14, E9) y verlos en ROJO  |  Verificación: `python -m pytest tests/test_f057_pedido_celda.py -k "r13 or r14"` falla (traza RED)
- [ ] T7: `_deshacer_creadas` devuelve `de_la_celda` y `/api/undo` lo mete en el pedido de `celda_edit`  |  Verificación: `python -m pytest` (suite entera de sv4) en verde
- [ ] T8: Actualizar `docs/ARCHITECTURE.md` (semánticas 3 y 10) y confirmar que `azure-apps/partes.md` no necesita cambio  |  Verificación: revisión del reviewer; `python -m harness.tamano --feature F-057` en verde
- [ ] T9: Campaña de mutación muestreada (rigor `estandar`) sobre lo cambiado en `edicion_celda.py`, `parte_repository.py` y `app.py`; supervivientes analizados en `progress/impl_F-057.md`  |  Verificación: `python -m harness.mutacion` con el nivel de `harness/rigor.json`
- [ ] T10: M2 tras desplegar sv4 (`.\redeploy_partes.ps1 -Solo sv4` desde `infra/`, lo lanza el humano, con el sv3 de F-049 ya activo)  |  Verificación: MANUAL (humano), solo lectura: `psql -X -v ON_ERROR_STOP=1 -c "SELECT id, recalculo_pedido_id, recalculo_terminado_id FROM parte_documents WHERE id IN ('<doc 1>', '<doc 2>')" "host=<servidor> dbname=partes user=<usuario> sslmode=require"` ⇒ mismo pedido y, tras la pasada, mismo terminado en los dos
- [ ] T11: Ejecutar `bash harness/init.sh` en verde  |  Verificación: salida «ENTORNO LISTO»

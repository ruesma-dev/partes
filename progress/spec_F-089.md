<!-- progress/spec_F-089.md -->
# F-089 · Resumen de la spec para el líder (spec-author, 2026-12-09; enmendada el mismo día)

Spec: `specs/F-089-juntar-lineas-tras-editar/` (requirements 124 líneas, design 241, tasks 21
tareas). Rigor `critico` (disparador 2: escribe en producción, base `partes`).

## Enmienda del 2026-12-09
- DA1–DA7 decididas por el humano («1ok») como se recomendaban; columna «Decidido» rellena.
- **Barrido quitado** («quitalo»): M0 del líder ese día dio 0 grupos a juntar entre 231 líneas
  pendientes de 104 partes (4 grupos del mismo recurso/día/código en partidas distintas, que no
  se juntan). D3 queda sustituida: M0 se repite tras desplegar (líder, solo lectura); si da más
  de 0, se enseña al humano y se decide aparte. DA5 sin objeto. Fuera: mensaje `barrido_juntar`,
  `tope`/`seco`, script `lanzar_barrido_f089.py`, M2, M3 y sus tests y tareas. R28–R31 del
  barrido sustituidos por R28 «sin barrido»; los de contrato y guardianes pasan a R29–R30.

## Servicios
- **sv3**: la regla (una sola vez, en `juntar_lineas.py`) y la junta DENTRO de la pasada de
  recálculo, solo en los partes del pedido (misma transacción que revert, casados y splits de
  F-069), con la entrada `juntar_lineas` en `undo_log`. `mensajes.py` no cambia.
- **sv4**: pide recálculo en 7 rutas que hoy no lo piden (suelto en partida, código de hora y
  editar línea; seguido en el resto) y, al deshacer, separa las juntas.
- Sin columnas ni gemelos nuevos; los dos `orm_models.py` solo cambian un docstring.
- Frontera: **sí, solo documental**: `azure-apps/partes.md` (motivos nuevos y acción
  `juntar_lineas`), T17.

## Riesgos
- Carga de sv3: cada ruta nueva publica una pasada global (~30 s, serializada); con mañanas de
  una pasada cada 5–40 s la cola puede crecer.
- Deshacer puede arrastrar una junta que vino de un «+ Nuevo» sin deshacer: separa y la pasada
  vuelve a juntar; sin pérdida de horas.
- Lo pendiente que ya cumpla la regla y nadie toque no se junta (no hay barrido): M0 tras
  desplegar lo vigila.

## Manuales (comandos en design §9)
- M1 (humano, tras desplegar): portal, obra 0404, sin aprobar; T19.
- M0 (líder, tras desplegar): consulta de solo lectura; T20.

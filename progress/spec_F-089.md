<!-- progress/spec_F-089.md -->
# F-089 · Resumen de la spec para el líder (spec-author, 2026-12-09)

Spec: `specs/F-089-juntar-lineas-tras-editar/` (requirements 132 líneas, design 249, tasks 25
tareas). Rigor `critico` (disparador 2: escribe en producción, base `partes`).

## Servicios
- **sv3**: la regla (una sola vez, en `juntar_lineas.py`), la junta DENTRO de la pasada de
  recálculo (misma transacción que revert, casados y splits de F-069), la entrada `juntar_lineas`
  en `undo_log` y el barrido (mensaje `barrido_juntar` con `tope` y `seco`).
- **sv4**: pide recálculo en 7 rutas que hoy no lo piden y, al deshacer, separa las juntas.
- Sin columnas nuevas ni gemelos nuevos; los dos `orm_models.py` solo cambian un docstring.
- Frontera: **sí, solo documental**: `azure-apps/partes.md` (motivos nuevos y acción
  `juntar_lineas`), como hizo F-068.

## Lo que el código obligó a decidir (va en design)
- La junta no puede ir en una transacción propia antes de la pasada: dejaría ~30 s un día con
  horas sumadas y extras viejas a la vista. Va dentro de `escribir_pasada`, con replanificación
  sobre las filas bloqueadas (R10).
- `undo_log` es una pila global: un deshacer viejo que restaure las `horas` de la superviviente
  borraría las absorbidas. Por eso toda junta se apunta en la pila y se separa antes de deshacer
  cualquier acción de su parte o de sus líneas.
- Si la pasada juntara todo lo activo, la primera tras desplegar sería el barrido (contra D3).
  Por eso cada pasada junta solo en los partes de su pedido (DA2).
- Un parte «en espera» da 409 a toda edición unos 30 s: con recálculo seguido tras cada partida a
  mano, el reparto de partidas línea a línea se haría lento (DA3).

## Decisiones abiertas para el humano (tabla en design §10)
- DA1 qué es «pendiente»: solo `sigrid_estado` vacío (rec.) o también omitido/error/conflicto/
  borrado_sigrid.
- DA2 alcance de cada pasada: partes del pedido (rec.) o todo lo activo.
- DA3 recálculo tras partida / código de hora / editar línea: suelto sin seguimiento (rec.),
  seguido (bloquea ~30 s) o ninguno.
- DA4 absorbida: borrado físico con la fila en `undo_log` (rec.) o papelera marcada.
- DA5 barrido: mensaje al worker publicado por script local de sv3 (rec.), script que escribe
  en la base, o ruta de administración de sv4.
- DA6 a qué deshacer va unida una junta: a la acción anterior que tocó sus partes o líneas (rec.)
  o paso propio (inestable).
- DA7 «+ Nuevo», extra nueva y restaurar (sin deshacer): junta definitiva (rec.) o darles deshacer.

## Riesgos
- Carga de sv3: cada ruta nueva es una pasada global (~30 s, serializada); con mañanas de una
  pasada cada 5–40 s la cola puede crecer.
- Deshacer puede arrastrar una junta que vino de un «+ Nuevo» sin deshacer: separa y la pasada
  vuelve a juntar; sin pérdida de horas.
- M3 escribe en producción: solo con el OK expreso del humano a M0 y M2. Para publicar el mensaje
  con `az login`, la identidad del humano necesita permiso de envío en la cola (comprobar antes).

## Manuales (comandos en design §9)
M0 solo lectura (antes del barrido) · M1 en el portal, obra 0404, sin aprobar · M2 barrido seco ·
M3 barrido real con tope y OK expreso.

# F-096 · Resumen de la spec (spec-author, 2026-12-22)

Spec en `specs/F-096-papelera-anula-reparto/` (28 requisitos, 20 tareas). Rama
`feature/F-096-papelera-anula-reparto`, copia `partes-wt-f096`. La feature sigue en `todo`, sin
aprobar. Rigor `critico`, por el disparador 2: escribe estados en la base `partes` y protege
el reajuste que edita horas ya registradas en Sigrid.

## Qué se ha medido (solo lectura: código y base `partes` de producción)

- **En el caso real, «Aplicar» ya no podía escribir.** El reparto 3 tenía en `ids_grupo`
  [24995, 25000, 25663]. Con 25663 en la papelera, `iniciar_aplicacion` respondía 409 («faltan
  líneas del día»). Lo que fallaba era el **aviso**: seguía saliendo, excluía las líneas de ese
  día y bloqueaba aprobar el parte de la 0678 hasta la siguiente pasada de sv3.
- **Hay una carrera real.** Esa comprobación se hace en una sesión y el paso a `aplicando` en
  otra, sin bloqueo. Si alguien borra una línea justo entre las dos, sv5 recibe el reajuste con
  la línea ya borrada.
- **Ningún borrado pide recálculo hoy.** Desde F-089 solo lo pide restaurar.
- **sv4 no puede rehacer la firma de sv3.** sv3 la calcula sobre una vista en la que las extras
  automáticas de lo libre ya están revertidas en memoria (F-069). Copiarla, además de hacer
  crecer la lista cerrada, no funcionaría.
- **Producción, hoy.** Hay 3 repartos: el 1 (09-10, el de la M6 de F-046) y el 2 (16-10) están
  `pendiente` y el 3 está `obsoleto`. El grupo del 2 incluye una línea libre de la 0721 (25650,
  4 h), del mismo tipo que la del caso real. La 25665 que cita la ficha ya no existe.

## Qué se hace (con las recomendaciones)

1. **Anulación en sv4.** Cuando una línea del grupo sale a la papelera, o su parte deja de estar
   activo, sv4 pasa el reparto `pendiente` o `rechazado` a `obsoleto` en la misma transacción.
   Vale para la línea, el parte, la obra, el trabajador, los dos «deshacer» que mandan líneas a
   la papelera o desactivan partes, y el borrado definitivo de algo que seguía activo. Después
   pide un recálculo a sv3 con el motivo nuevo `anula_reparto`. El aviso desaparece al momento.
2. **Borrado bloqueado durante un reajuste.** Si el reparto está `aplicando`, el borrado se
   rechaza con 409.
3. **«Aplicar» en una sola transacción.** Bloquea los partes del día, que es el mismo bloqueo
   que toma el borrado, y compara además con una **foto** que deja sv3 (horas, tipo y estado de
   cada línea del grupo). Así cubre también las ediciones de horas o de tipo, no solo el
   borrado. Los repartos sin foto (el 1 y el 2) siguen con las comprobaciones de F-046.
4. **sv3 escribe la foto al proponer** y no crea un pendiente si alguna línea de su grupo ya
   está fuera.

## Decisiones para el humano (tabla completa en `design.md` §9)

| Decisión | Recomendado |
|---|---|
| D1 Dónde se anula | (a) sv4 lo pasa a `obsoleto` al borrar y pide el recálculo. Alternativas: solo pedir el recálculo (el aviso sigue hasta la pasada) u ocultarlo al leer. |
| D2 Restaurar la línea | (a) el reparto sigue `obsoleto`. Restaurar ya pide un recálculo (F-089) y sv3 propone otro si procede. |
| D3 Qué comprueba «Aplicar» | (b) bloqueo y una sola transacción, más la foto de sv3. Se descarta un gemelo de la firma: no funcionaría. |
| D4 Qué acciones anulan | (a) todas las que mandan a la papelera o desactivan el parte. Las ediciones no anulan; las cubren la foto y la pasada de sv3. |
| D5 Borrar con `aplicando` | (a) 409, no se borra. |
| D6 Recálculo tras anular | (a) con seguimiento para los otros partes del día y sin seguimiento para el tocado, para poder seguir borrando en él. |
| D7 Guarda en sv3 | (a) sv3 no crea un pendiente con líneas ya fuera. |

## Riesgos (`design.md` §8)

- sv4 pasa a escribir `obsoleto`, que antes solo escribía sv3. Los dos lados lo hacen por CAS.
- Queda una ventana de milisegundos en la que sv3 puede crear un pendiente con una línea fuera.
  Dura una pasada y «Aplicar» lo rechaza.
- Si la foto se calcula mal, «Aplicar» devolvería 409 siempre. Falla cerrado; lo vigilan R21 y M1.
- Un `aplicando` colgado (sv5 sin respuesta) impide borrar hasta que alguien reintente.

## Fuera de alcance

- El reparto ponderado (F-045) y el reajuste ya aplicado o materializado.
- Las ediciones no anulan el reparto (D4).
- **Hueco previo que conviene saber:** borrar una línea de un día SIN reparto sigue sin pedir
  recálculo. Lo libre de ese día conserva el reparto calculado con la línea borrada hasta la
  siguiente pasada. Se puede proponer como feature aparte.

## Verificaciones MANUAL (`design.md` §10)

- **M1** (líder, solo lectura, después de desplegar sv3 y sv4): consultar el estado, la foto y la
  anulación de `reparto_pendiente`. Lo esperado: el 1 y el 2 siguen sin foto y todo pendiente
  nuevo la lleva.
- **M2** (humano, PostgreSQL local): `test_f096_carrera_pg.py`, la carrera real en los dos órdenes.
- **M3** (humano, producción, opcional): solo si el humano decide que la línea 25650 de la 0721
  del 16-10 es un error. Mandarla a la papelera debe dejar el reparto 2 `obsoleto` al momento.
- **M4** (líder, Log Analytics de sv3): ningún «reparto propuesto» con líneas en la papelera.

Despliegue: sv3 y sv4 en cualquier orden. sv4 sin la sv3 nueva sigue funcionando con las
comprobaciones de F-046, porque los repartos no tendrán foto.

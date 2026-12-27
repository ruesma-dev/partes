<!-- progress/spec_F-091.md -->
# Resumen de la spec · F-091 La papelera se filtra y «Vaciar» borra solo lo que se ve

Spec: `specs/F-091-papelera-con-filtros/` (requirements 132 líneas, 34 requisitos; design 231;
tasks 19 tareas, 3 manuales). Escrita por el spec-author el 2026-12-22 en la copia
`partes-wt-f091`, rama `feature/F-091-papelera-con-filtros`. Rigor `critico` (disparador 2:
borrado definitivo en la base `partes` de producción).

**Estado: sin aprobar.** F-091 sigue en `todo`. Faltan las seis decisiones de abajo.

## Qué se propone, en corto

- **Solo sv4**, confirmado en el código: la papelera, su listado, su vaciado y su página solo
  existen ahí, y ningún otro servicio escribe `deleted_at_utc`. No cambia el esquema.
- **Filtros en el servidor**: `/papelera?obra=…&desde=…&hasta=…&trabajador=…&tipo=…&borrado_por=…`.
  Cada filtro es un desplegable con los valores que hay en la papelera, más «Sin obra» y las
  fechas desde y hasta. Se combinan y valen para las dos tablas. Un parte cuenta en la obra con
  que lo agrupa el portal (la misma de `/obras` y de «Borrar obra»). Con un filtro de trabajador
  o de tipo, la tabla de partes sale vacía y lo dice. Los títulos dicen «(n de N)» y hay un
  enlace «Quitar filtros». Sin filtros, la página es la de hoy.
- **«Vaciar» borra lo que se ve.** El botón se llama «Vaciar papelera» sin filtros y «Vaciar lo
  filtrado» con filtros. La pantalla manda cada parte y cada línea pintados, con su **firma**
  (el `deleted_at_utc` que se vio), y los filtros aplicados. El aviso dice cuántos partes (con
  cuántas líneas), cuántas líneas sueltas y con qué filtros, que lo que siga en Sigrid o en
  dedicación se queda, que lo que entre después no se borra y que no se puede deshacer.
- **En el servidor**, en una transacción: bloquea los partes (y después las líneas) por id
  ascendente, igual que restaurar, y borra solo lo que sigue en la papelera con la misma firma y
  cumpliendo los filtros. Lo demás no se toca y se cuenta en un recuento nuevo, `desfasados`.
  Lo que sigue en Sigrid o en dedicación se omite y se cuenta, como hoy. El parte retirado sin
  filas se borra solo si es de las líneas vaciadas.
- **Hoy hay una carrera.** `vaciar_papelera` no bloquea nada: una restauración que llegue
  mientras vacía se pierde. Con el bloqueo, esa carrera desaparece.

## Decisiones (tabla en `design.md` §10)

| Decisión | Recomendado |
|---|---|
| D1 Dónde se filtra | (a) **en el servidor**: la URL guarda los filtros; la misma función filtra la página y revalida el vaciado |
| D2 Vaciar sin lista | (a) **desaparece**: un POST sin cuerpo ya no borra nada; los tests viejos pasan los ids |
| D3 Tope por vaciado | (a) **5000** elementos (partes + líneas sueltas), como F-022; por encima, botón deshabilitado y 422. Revisable con M0 |
| D4 Revalidar filtros en el servidor | (a) **sí**: lo que ya no cumple el filtro (p. ej. le cambiaron la obra) va a `desfasados` |
| D5 Qué fecha filtra | (a) la del parte o de la línea (columna «Fecha»); la fecha de borrado queda fuera |
| D6 Forma de los filtros | (a) **desplegables** con los valores presentes, no texto libre |

## Riesgos

- **Retirados sin filas**: «Vaciar» ya no los barre todos (lo decide la ficha); quedan los que no
  vengan de las líneas vaciadas. `limpiar_partes_vacios.py` sigue disponible.
- **«Eliminar» uno a uno a la vez sobre el mismo parte**: no bloquea el parte. En el caso raro de
  un retirado puede haber un abrazo mortal: PostgreSQL aborta una de las dos transacciones
  entera y no queda nada a medias. Cambiarlo queda fuera de alcance.
- **Tamaño de la papelera de producción, sin medir.** Desde esta copia solo llego a la base local
  (`localhost/partes`), que tiene la papelera vacía. Para medir la de producción hace falta la
  regla de firewall, que la crea el humano. Es M0, y va antes de T1.
- **Datos personales**: los nombres siguen en pantalla como hoy. En el log, el trabajador y quién
  lo borró salen solo como «sí».

## Fuera de alcance

Permisos por usuario; cambios en restaurar o en «Eliminar» uno a uno; filtrar por fecha de
borrado; guardar los filtros en la sesión (F-064): la URL ya los conserva al recargar.

## Verificaciones MANUAL (detalle y comandos en `design.md` §9)

- **M0 HECHA por el líder el 2026-12-22 (solo lectura, producción)**: 0 partes en la papelera y 80 líneas sueltas en 5 obras (0713: 35, 0720: 23, 0692: 13, 0721: 8, 0704: 1). Muy por debajo del tope de 5000: D3 no cambia.
- **M0** (líder, solo lectura, antes de T1): recuento de la papelera de producción por obra
  (partes y líneas sueltas). Si pasa de 5000, se revisa D3.
- **M1** (humano, en local): se siembran dos obras y una línea `registrado`. Se filtra por una
  obra y se vacía: la otra obra y la registrada siguen. Prueba con dos pestañas: se restaura en
  una y se vacía en la otra, y lo restaurado sigue vivo.
- **M2** (humano, en producción, tras desplegar sv4): se filtra por su obra y se compara el
  aviso con la SELECT antes de aceptar. Después, las demás obras siguen igual.

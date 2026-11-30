# F-086 · Tipo coherente con el código, incidencias al añadir línea, casilla de 0 h y «Aprobar» que reaprueba — Requisitos

**Servicio**: solo sv4 (`services/partes-front/`). sv3 y sv5 no cambian (D9). Sin esquema, colas ni
endpoints que consuman otros. **Rigor `estandar`** (`design.md`, cabecera; D8). Cuatro partes
independientes: **A** (R1–R11), **B** (R12–R14), **C** (R15–R18), **D** (R19–R22); D7 decide si se
parte. **Petición del humano (2026-11-30, literal)**: «el tipo debende del codigo, en este caso no
deberia haber tenido que cambiar, al actualziar pagia o entrar y salir que comprube. al añair linea
que pueda añadir incidencias, y lo del doble click. si selecciono varias para aprobar y le doy a al
boton y una de ellas tiene reaprobar, que el aprobar tambien lance el reaprobar». Caso de origen:
`features.json` (F-086) y `design.md` §1.

**Amplía**: F-085 (la conversión también al cargar la vista y al volver a elegir el mismo código).
**Matiza**: F-024 R22/R25 y DA7 (con selección explícita, las `borrado_sigrid` seleccionadas
entran, D4) y F-049 R4 (una casilla con línea a 0 h sí abre el editor).

## Definiciones

- **Incoherencia** de una línea (`conversion_clase.incoherencia`, sobre su `hora_codigo` actual):
  `a_incidencia` (no es incidencia y su código es de incidencia con letra, F-085 R1), `fin` (no es
  incidencia y su código es `CIZ`), `sin_letra` (no es incidencia y su código es de incidencia sin
  letra en la tabla), `otra_letra` (incidencia cuyo código es de incidencia con otra letra) y
  `horas_en_incidencia` (incidencia cuyo código tiene clase de F-066). Sin código, o con cualquier
  otra combinación, la línea es **coherente**.
- **Convertible**: `a_incidencia` (y lo que añada D2). Las demás solo avisan.
- **Congelada**: la regla de F-004 (`congelacion.py`), sin cambios.

## A. sv4 · el tipo sigue al código (punto 1)

R1. `conversion_clase.py` debe ofrecer `incoherencia(*, es_incidencia, incidencia_codigo,
tipo_hora, hora_codigo, tabla) -> Incoherencia | None` con `tipo`, `convertible` y `texto` (sin
nombres ni DNIs) para los cinco casos de las Definiciones y None para las coherentes, decidiendo
«es CI*» solo con `clase_hora.py` (F-085 R1, test de fuente). (capa: unit)
R2. Para cada caso convertible, aplicar `decidir(codigo=hora_codigo)` debe dejar un estado cuya
`incoherencia` es None (punto fijo: la corrección no se repite). (capa: unit)
R3. Las vistas de obra, de trabajador y de parte deben pintar en la columna Tipo de una línea
incoherente un aviso con su `texto`, y marcar su fila con `data-clase-corregir="1"` si es
convertible y no está congelada; el HTML de una línea coherente no cambia (caracterización).
(capa: integración)
R4. El desplegable de código de una línea incoherente no congelada no debe preseleccionar ninguna
opción y su primera opción debe decir «— elige de nuevo el código (ahora <cod>) —», para que
elegir el mismo código lance el `PATCH /api/registros/{id}/hora` de F-085 (D3). (capa: integración)
R5. `POST /api/registros/corregir-clase` con `{registro_ids}` debe convertir, en UNA transacción
y con las filas bloqueadas (`FOR UPDATE`), cada línea activa, no congelada, sin recálculo
pendiente (F-043) y convertible, a lo que da `decidir(codigo=hora_codigo)`; los `hora_*` y
`hora_match_method` no cambian. (capa: integración)
R6. SI el cuerpo no es una lista de enteros no vacía, ENTONCES 400; SI trae más de
`LIMITE_CORREGIR_CLASE` (500) ids, ENTONCES 422; en ninguno se toca nada. (capa: integración)
R7. Las líneas que no se convierten (inexistentes, en la papelera, congeladas, con recálculo
pendiente, coherentes o no convertibles) deben volver en `saltadas` (`{id: motivo}`) sin tocarse.
(capa: integración)
R8. Una llamada que convierte debe dejar UNA entrada de deshacer `registro_clase` («Corregir el
tipo por el código (automático) · N línea(s)») con las marcas de F-085 R10; deshacerla deja las
líneas como estaban y pide el recálculo de F-085 R11. Sin conversiones, ninguna entrada. (capa:
integración)
R9. CUANDO hay conversiones, sv4 debe pedir UN recálculo compartido (F-049) de
`documentos_de_los_dias` de sus (recurso, fecha) con motivo `codigo_incidencia`; SI la cola
falla, ENTONCES lo convertido queda y la respuesta trae `recalculo: fallo`. La respuesta es
`{ok, convertidas, saltadas, recalculo}` y deja un INFO con ids y documentos, sin nombres ni DNIs.
(capa: integración)
R10. CUANDO se carga una vista de R3, `app.js` debe mandar UNA vez R5 con los ids de las filas
`data-clase-corregir="1"` que no estén congeladas ni en espera; sin filas, ninguna petición. Con
`convertidas`, avisa «N línea(s) pasaron a incidencia por su código» con «Actualizar» (sin
recargar sola, F-024 DA9); sin ellas o con error, nada. (capa: unit)
R11. El `GET` de las vistas no debe escribir nada (ni la línea ni el deshacer ni la cola), y el
payload de aprobación de una línea coherente no cambia (caracterización de
`lineas_para_registro`). (capa: integración)

## B. sv4 · «Añadir línea de parte» con incidencia (punto 2)

R12. El diálogo `#addline-modal` debe tener un selector `#addline-incidencia` con las mismas
opciones, en el mismo orden, que el de «Nuevo parte»; las dos páginas las toman de un único
fragmento de plantilla (D6). (capa: integración)
R13. En el diálogo, incidencia y horas deben ser excluyentes como en «Nuevo parte»: elegir una
incidencia pone ordinarias y extra a 0 y las bloquea; con horas distintas de 0, la incidencia se
bloquea; al abrir, sin incidencia, 8 y 0. La regla vive en UNA función de `app.js` que usan las
dos pantallas (sin copia). (capa: unit)
R14. CUANDO se añade con incidencia, el cuerpo de `/api/partes/nuevo` debe llevar
`incidencia_codigo` y horas 0, y la línea nace incidencia (`es_incidencia`, letra en `tipo_hora`
e `incidencia_codigo`); sin incidencia, el cuerpo es el de hoy. (capa: unit e integración)

## C. sv4 · la casilla de 0 h en la matriz de la obra (punto 3)

R15. Una casilla (trabajador, día) con al menos una línea de horas, horas que suman 0 y sin
incidencia debe tener etiqueta «0» (D5), clase `mx-pick`, `data-fecha`, `data-trabajador` y
`data-regs`. (capa: integración)
R16. Las casillas sin líneas y las que tienen horas o incidencia deben salir con la misma
etiqueta y atributos que en la base de la rama (caracterización). (capa: unit)
R17. En esa casilla, el doble clic debe abrir el editor de F-049 con su fecha y el clic simple
debe marcar el filtro por día, sin abrir el PDF (como una casilla con horas). (capa: unit)
R18. La vista de trabajador no cambia: su calendario no tiene editor de celda ni PDF por día
(caracterización del HTML de un día con una línea a 0 h). (capa: integración)

## D. sv4 · «Aprobar seleccionadas» también reaprueba (punto 4)

R19. CUANDO se aprueba en modo selección (líneas marcadas, F-022), la petición debe llevar
`incluir_borradas: true` si alguna seleccionada visible está `borrado_sigrid` (D4); en modo
visibles o todo, como hoy (F-024 R25). `omitido`, `error`, `conflicto` y `encolado` ya viajan
(F-024 DA8): sin cambios. (capa: unit)
R20. CUANDO el modal de confirmación incluye borradas seleccionadas, debe decir «N línea(s)
borradas en Sigrid van incluidas porque las seleccionaste: se volverán a escribir en Sigrid» con
una casilla «No incluirlas» que repite el preflight sin ellas; en el listado salen como
«reaprobación». (capa: unit)
R21. El servidor no cambia: con `incluir_borradas`, las borradas viajan; `registrado`,
`dedicacion`, reparto pendiente, parte en espera e incompatibles siguen fuera con su motivo en
«Excluidas» (caracterización del preflight). (capa: integración)
R22. Los botones por línea (Aprobar, ↻, Revisar, Reaprobar) deben mandar lo mismo que hoy.
(capa: unit)

## Documentación y verificación

R23. `docs/ARCHITECTURE.md` (semánticas 3 y 10) debe nombrar `incoherencia`,
`/api/registros/corregir-clase` y la regla de R19; lo vigila un test de fuente. (capa: unit)
R24. Las verificaciones M0–M4 de `design.md` §8 se hacen con su comando exacto y su resultado
real en `progress/`. (capa: MANUAL (humano))

## Fuera de alcance

La coherencia `normal` ↔ `extra` por el prefijo `HE` (F-066; hallazgo en `progress/spec_F-086.md`),
convertir al aprobar o en sv5, migrar en lote por SQL, cambiar el texto de la guarda de sv5 (D9),
editar líneas congeladas (F-081), abrir el PDF desde una casilla con horas (hoy tampoco se abre:
hallazgo), un editor de celda en la vista de trabajador.

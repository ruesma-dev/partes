# Manuales de F-077 (encender los festivos de Sesame HR)

Guía: «Verificaciones manuales pendientes» de `progress/impl_F-077.md`. M3 (despliegue
apagado) se hizo el 2026-11-20 y consta allí.

## Origen (2026-12-10)

Aviso de Administración: el 7-dic no cuenta como festivo en el reparto de horas. sv3 usa el
respaldo (nacionales fijos, Viernes Santo y el JSON), porque Sesame está sin encender y
`festivos_trabajador` está vacía. sv4 pinta el calendario con `holidays` (Madrid) y sí lo marca.
El humano elige encender Sesame: «vamos con c».

## Decisiones del humano

- 2026-12-10, «no voy a rotar eltoken»: se usa el token actual, que estuvo en el historial de
  git de `sesame-api`. Riesgo aceptado; el cliente de sv3 solo hace `GET` (con test).
- 2026-12-11, «esos dias si son festivos segun convenio de madrid»: los días del calendario de
  Madrid que no son festivo oficial (24-dic, 31-dic, 2-ene, 5-ene, 6-abr…) cuentan como festivo:
  lo trabajado esos días va entero a extra.

## M0 · 2026-12-11

`SESAME-TOKEN` cargado por el humano en el Key Vault (comprobado por nombre, sin leer el valor).
El `.env` de sv3 no lleva el token: la herramienta lo pide por consola y la lanza el humano.

## M1 · 2026-12-11 · OK

`contrastar_festivos_sesame.py --ano 2026 --base-url <api> --impacto`, lanzada por el humano.
Siete calendarios, todos `ok` (ni `FALTAN DEL RESPALDO` ni `INCOMPLETO`): Alicante 21,
Guadalajara 19, Málaga 19, Toledo 19, Tomares 16, Madrid 22 (por defecto), Sevilla 16.

- Madrid trae 2026-04-02, 2026-11-02, 2026-11-09 y 2026-12-07, que faltan en el respaldo.
- Para RRHH: Guadalajara no trae el 2026-12-07 y Toledo sí.

## M2 · 2026-12-11 · NO VÁLIDA, por repetir

Dio 1 línea afectada, pero leyó la base `partes` local (la del `.env` de sv3): esa línea no existe
en producción. Hay que repetirla con `PG_*` de producción en el entorno de esa consola.

Pendiente en producción a las 10 h del 2026-12-11, del 7-dic y sin aprobar: obra 0678, 2 partes
(24 h normales y 2 h extra); obra 0686, 1 parte (8 h normales y 1 h extra).

## M2 repetida contra producción · 2026-12-11 10:14 · OK, con un hueco

596 líneas de 56 personas, 0 días mixtos, 0 DNIs con error. Clases: 451 reajustables, 145 libres.

- 575 son de `semana`: no cambian. Los días que cambian son lunes (2-nov, 9-nov, 7-dic) y la
  jornada del resto de la semana solo mira los días posteriores (`es_ultimo_laborable`).
- 21 son del propio festivo. Las 14 del 2-nov y 9-nov están congeladas y, sin ninguna libre ese
  día, ni cambian ni generan propuesta (`REPARTO_REAJUSTE=true` en producción).
- Las 7 libres son del 7-dic: 26807 y 26813 (0678), 27002 y 27003 (0686), y 26394–26396 (0713,
  `omitido`/`borrado_sigrid`), que pueden volver como extra pendiente.

**Hueco:** 26811 y 26812 (0678, 7-dic, 16 h) NO cambian: Sesame no encuentra a esos dos
trabajadores por DNI y siguen con el respaldo, que no tiene el 7-dic. No encontrados (por recurso):
2146395, 2352678, 2495744, 2558488, 2757089, 2757092, 2798044. Por aclarar (pueden ser de otro
calendario): 2146405, 2647133, 2673769, 2777451, 2777463, 2812814, 2857773.

## M4 · 2026-12-11 · encendido, falta ver la primera lectura

`add_sesame_partes.ps1`, lanzado por el humano. Revisiones `ca-sv3-persistencia--r20261211105930` y
`ca-sv4-front--r20261211110056`, las dos listas y con `[sesame][wiring] CABLEADO`. Sin errores y sin
ningún texto con forma de DNI en los logs de sv3 (11 899 líneas). A las 11:49 no había entrado
ningún parte desde el encendido: `festivos_trabajador` sigue vacía. Encender no recalcula solo: la
fila de cada trabajador se guarda al entrar un parte nuevo suyo.

- Porsan (empresa 28): sus 15 trabajadores con partes en noviembre y diciembre no están en Sesame.
  Humano, 2026-12-11: «no estan metidos en sesame. ya lo estaran en el futuro». Hasta entonces usan
  el respaldo (F-090). Al darlos de alta con su DNI entran solos: sv3 no mira la empresa.
- 7-dic: a las 11:49 la 0678 y la 0713 estaban ya como extra y registradas. Quedan con ordinarias
  27111 (0711, registrada), 27109 (0711, omitida) y 27002 (0686, omitida), para Administración.

## M5 y M6

Pendientes: portal (aviso solo en quien no tiene fila) y `-Quitar`.

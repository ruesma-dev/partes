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

## M4–M6

Pendientes, después de M2. Encender no recalcula solo: la fila de cada trabajador se guarda al
entrar un parte nuevo suyo, y esa pasada recalcula lo activo no congelado.

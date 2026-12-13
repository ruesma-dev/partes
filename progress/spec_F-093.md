<!-- progress/spec_F-093.md -->
# Resumen de la spec · F-093 Partida sugerida por IA

Spec: `specs/F-093-partida-sugerida-por-ia/` (requirements 150 líneas, 40 requisitos; design 245;
tasks 34 tareas, 6 de ellas manuales). Escrita por el spec-author el 2026-12-13 en la copia
`partes-wt-f093`, rama `feature/F-093-partida-sugerida-por-ia`. Rigor `critico`.

**Estado: sin aprobar.** F-093 sigue en `todo`. Faltan las ocho decisiones de abajo.

## Qué se propone, en corto

Cuando sv3 termina de casar partidas como hoy, mira qué líneas quedaron sin partida o casadas
por categoría con empate, y por cada **caso distinto** (obra, código leído, categoría y
presupuesto) le pide a sv2 una sugerencia, una sola vez. sv2 pregunta al proveedor con texto: el
código leído, la categoría y las hojas del presupuesto numeradas; la IA contesta un número de la
lista o «no lo sé». sv3 comprueba que esa hoja existe y la guarda **aparte** de la partida de la
línea. El portal la enseña con la etiqueta «IA» y dos botones: «Aceptar» pone esa partida como
`manual` y «Descartar» deja la línea como estaba. A Sigrid solo va `partida_ide`, que una
sugerencia nunca escribe. Todo llega apagado (`PARTIDA_IA`) y se enciende después de medir.

## Aviso antes de decidir: el beneficio medido es pequeño

- De las 966 líneas `sin`, **847 no traen código y 845 están en 8 obras sin ninguna hoja** de
  presupuesto: la obra «gemela» de otra empresa (mismo código, otro `obra_ide`). Son albañiles.
  Nadie les pone partida a mano y 752 ya están registradas en Sigrid sin ella. Ahí la IA no tiene
  lista de la que elegir: no se pregunta.
- Con código leído y sin casar hay 65 líneas: 41 en esas obras sin hojas (traen códigos del
  presupuesto de la obra principal, como «01.05.02.06» o «PC 14»), 4 sin obra y **20 en obras con
  presupuesto** (12 casos). F-092, desplegada hoy, casará sola «CT. 1. 3» y «CT. 1. 8». Quedan
  cosas como «CJ28», «CT 0 10», «02.11», «01-01», «C1.8», «to» o «CURSO».
- De las casadas por categoría se han corregido a mano 13 en toda la historia (0,6 %). Ocho son
  «OFIC.1ª GRUISTA» casada con `OFICIAL` en vez de `GRUISTA` (la hoja elegida lleva hoy el nombre
  del trabajador; no sé por qué no casó por nombre entonces). Cuatro son «CAPATAZ» entre dos
  hojas que solo distingue el nombre que llevan, y en 3 de esas 4 el nombre de la hoja elegida no
  es el del trabajador: la persona sabía algo que no está en los datos. La otra ya no existe.
- Es decir: unas 5–10 líneas con código al mes y un empate concreto. Dos cosas darían más y no
  son IA; quedan **fuera** y las anoto por si el humano las quiere como features aparte:
  (1) buscar la partida leída en el presupuesto de la obra gemela (41 líneas hoy);
  (2) desempatar «OFIC.1ª GRUISTA» a favor de `GRUISTA` en el casado por categoría.

## Lo medido (2026-12-13, solo lectura)

Base `partes`, partes activos del 2026-10-05 al 2026-12-11: 857 partes, 3.916 líneas fuera de la
papelera. Hojas, del datamart `sigrid_dm` (`stg.partidas`, activas y sin hijas).

| Mes | Partes | Líneas | `sin` con código | `sin` sin código (horas) | `auto_categoria` | `auto_nombre` | `parte` | `manual` |
|---|---|---|---|---|---|---|---|---|
| 2026-10 | 184 | 1.015 | 11 | 239 | 459 | 253 | 17 | 36 |
| 2026-11 | 352 | 1.560 | 50 | 379 | 784 | 186 | 102 | 27 |
| 2026-12 (hasta el 11) | 318 | 1.341 | 4 | 229 | 740 | 130 | 205 | 8 |

- **Puntuación**: en toda la historia, `auto_categoria` vale 0,90 en 2.122 líneas y 0,70 en una;
  `auto_nombre`, 0,92 (79) o 1,00 (518). No hay un número que separe «baja» de «alta».
- **Correcciones a mano** (`undo_log`, acción `registro_partida`, 137 sin deshacer; la primera de
  cada línea, 125): desde `sin` 106 (43 de líneas que ya no existen; las 63 vivas traían partida
  leída), desde `auto_categoria` 13, desde `parte` 5 y desde `manual` 1.
- **Empate** (el `match_partida` de sv3, ejecutado en local sobre las hojas de CI de 22 obras):
  992 de 1.983 líneas `auto_categoria` (50 %) y 23 de 55 casos obra × categoría. Los dos casos
  corregidos a mano que siguen vivos son empates. De las 216 `auto_categoria` editables hoy, 46.
- **Estado de las líneas**: 2.463 registradas, 1.071 omitidas, 27 `borrado_sigrid` y 355
  pendientes. Editables hoy (sin estado y sin aprobar): 348, con 25 `sin` con código y 46 empates.
- **Tamaño del presupuesto** (22 obras con hojas): 102 a 2.426 hojas y 3.000 a 151.000
  caracteres de código más descripción (mediana 44.000); solo CI, 57 a 167 hojas y 1.600 a 5.000.
- **Nombres en las hojas**: 58 de 1.663 hojas de CI llevan paréntesis (9 obras), casi siempre un
  nombre («CAPATAZ (…)»). Alguna lo lleva sin paréntesis («CAPATAZ 1 - …»).
- **Coste estimado**: unos 5 casos con código al mes (15.000 tokens de mediana, 50.000 el mayor)
  y unos 10 de CI (1.000): menos de 300.000 tokens de entrada al mes, más unos 17 casos al
  encender. Con cualquier tarifa de 1 a 15 $ por millón de tokens, menos de 5 € al mes. **La
  tarifa real de `gpt-6.1-sol` no la he comprobado.**

Límites de la medida, para que nadie la lea de más:
- Las hojas son las del datamart, no las de sigrid-api. Que esas 9 obras no tengan presupuesto
  hay que confirmarlo con la M0 (o con el log `[partida-concil] obra=… partidas=0` de sv3).
- Al repetir el casado en local, 16 de 55 casos dan otra hoja ganadora que la guardada: el orden
  de las hojas no es el mismo. El empate no depende del orden; la ganadora, sí.
- La 13.ª línea corregida desde `auto_categoria` ya no existe y no he podido clasificarla.

Consultas (todas `SELECT`, con `d.is_active AND r.deleted_at_utc IS NULL` salvo donde se dice):
- Métodos y puntuaciones: `SELECT r.partida_match_method, round(r.partida_match_score::numeric, 2),
  count(*) FROM parte_registros r JOIN parte_documents d ON d.id = r.document_id WHERE … GROUP BY
  1, 2;` (la de puntuaciones de toda la historia, sin el filtro).
- Correcciones: la primera entrada `registro_partida` sin deshacer de cada línea
  (`jsonb_array_elements(payload::jsonb -> 'registros')`, `row_number()` por `id`), con su
  `partida_match_method` y `partida_cod` anteriores, unida a la línea de hoy.
- Empate y tamaño: hojas de CI de cada obra en `stg.partidas` (`activa`, `categoria = 'CI'`, sin
  hijas por `capitulo_padre_id`) y `match_partida` de la copia de trabajo dos veces por caso, la
  segunda sin la hoja ganadora. No ha salido ningún nombre ni DNI a ningún fichero del repositorio.

## Decisiones para el humano

| Decisión | Opciones | Recomendado | Por qué |
|---|---|---|---|
| **D1** Servicio donde vive la llamada | (a) sv2 la hace y sv3 se la pide por las colas que ya hay; (b) sv3 llama al proveedor; (c) sv2 con un endpoint HTTP | **(a)** | sv2 ya tiene proveedores, claves, reintentos y prompts. Con (b) la clave de OpenAI y un cliente de proveedor entran también en sv3 (lógica copiada: límite de servicio) y la pasada de conciliación espera a la IA. Con (c) sv2 dejaría de escalar a 0. El precio de (a): es asíncrono (la sugerencia aparece segundos o minutos después) y hay dos mensajes nuevos |
| **D2** Qué es «baja confianza» | (a) puntuación menor de 0,90; (b) empate: otra hoja de CI con la misma puntuación; (c) toda `auto_categoria` | **(b)** | (a) no actuaría nunca: 1 línea de 2.123. (b) cubre lo que de verdad se corrige a mano y son 23 casos. La sugerencia solo se enseña si es **otra** hoja, así que el 50 % de líneas con empate no se llena de etiquetas |
| **D3** Partida de la línea mientras nadie confirma | (a) la de hoy: en blanco si quedó `sin`, la de categoría si era empate, y la sugerencia aparte; (b) en blanco también las de empate; (c) la de la IA, con marca | **(a)** | Nada empeora respecto a hoy. (b) dejaría sin partida a la mitad de las casadas por categoría, que casi nunca se corrigen. (c) choca con «nunca llega a Sigrid sin confirmación» |
| **D4** Columna nueva y marca en el portal | (a) cinco columnas `partida_sugerida_*` y una tabla de memoria; etiqueta «IA» con «Aceptar» y «Descartar»; lo aceptado queda `manual` (y se puede deshacer); (b) sin columnas: método `ia` sobre la partida y bloqueo al aprobar y en sv5; (c) solo la tabla, y sv4 calcula el caso | **(a)** | Con la sugerencia en columnas aparte, que no viaje a Sigrid es una propiedad del diseño y no una comprobación que alguien puede olvidar. La quinta columna guarda la obra de la sugerencia: si cambian la obra de la línea, deja de ofrecerse |
| **D5** Datos que viajan al proveedor | (a) partida leída, categoría y hojas (capítulo, código y descripción hasta el paréntesis); (b) la descripción entera; (c) además el nombre del trabajador | **(a)** | Ni nombre, ni DNI, ni obra, ni parte, ni fecha, ni horas. El paréntesis se corta porque ahí van los nombres, y sin el nombre del trabajador no le sirven a la IA. El mismo proveedor ya recibe hoy el parte escaneado entero |
| **D6** Coste y repetición en cada ingesta | (a) memoria por caso, tope de 20 pedidos por pasada, interruptor apagado por defecto; (b) una vez por línea; (c) en cada ingesta | **(a)** | La conciliación repasa todas las líneas activas en cada ingesta: sin memoria se preguntaría lo mismo cientos de veces. Con (a) son unos 15 casos al mes. Un caso se vuelve a preguntar solo si cambia el presupuesto de la obra |
| **D7** Juntar líneas (F-080, F-089) y aprobación | (a) la sugerencia no cuenta para juntar y no bloquea ni avisa al aprobar; (b) igual, con un aviso del número sin revisar en el modal de aprobar; (c) bloquea la aprobación | **(a)** | Juntar sigue mirando la partida real; al aceptar, el recálculo de F-089 junta lo que proceda, como con cualquier cambio a mano. La partida no es obligatoria hoy (752 líneas registradas sin ella), así que bloquear sería una regla nueva. (b) es barato de añadir después si se echa en falta |
| **D8** Líneas `sin` que no traen partida leída | (a) entran, con las hojas de CI; (b) entran con todas las hojas; (c) no entran | **(a)** | Es lo que se pidió («si no encuentra partida de otra forma») y el paso por categoría ya busca solo en CI. En la práctica casi no se usará: esas líneas están en obras sin presupuesto |

Si el humano elige otra opción en D1, D3 o D4, la spec hay que rehacerla antes de implementar.

## Por servicio

- **sv3**: módulo puro de casos (`casos_partida_ia.py`), el sugeridor, un puerto y su adaptador
  de blob y cola, seis métodos de repositorio, una rama nueva en el despacho y seis variables.
  `casar` no cambia; `partida_matcher.py` tampoco (es copia idéntica en sv4).
- **sv2**: un caso de uso de solo texto (`sugerir_partida.py`), un puerto `LlmTextoClient` que
  implementan los clientes de OpenAI y Gemini con un método aparte, el prompt
  `partida_sugerida_es`, el despacho por `tipo` y dos variables. La extracción no se toca.
- **sv4**: una regla (`se_ofrece`), un fragmento de plantilla en las tres vistas, un endpoint
  (`POST /api/registros/{id}/partida-sugerida`), dos botones y una variable para ocultarlo todo.
- **Esquema**: 5 columnas en `parte_registros` (62 en total) y la tabla `partida_sugerencia_ia`,
  en las dos copias de `orm_models.py`. Sin colas, contenedores, secretos ni roles nuevos.
- **No se toca**: sv1, sv5, `infra/`, `harness/` ni la lista de duplicados de `CLAUDE.md`.
- **Capa e2e**: no aplica; `harness/servicios.json` no declara bloque `e2e`.

## Verificaciones manuales

Ninguna la lanza un agente sin permiso expreso. Resultado en `progress/manual_F-093.md`.

- **M0 · medir contra sigrid-api (humano o líder, solo lectura; antes de desplegar)**, desde
  `services\partes-persistencia`: `..\..\.venv\Scripts\python.exe medir_partida_ia.py`.
  Esperado: informe en `logs/` con los casos por obra y tipo, las obras sin hojas, ningún caso
  por encima de 3.000 hojas, y el fichero `logs/f093_casos.json`.
- **M1 · evaluar el prompt con el proveedor real (humano; unos 40 casos, céntimos)**, desde
  `services\partes-api`: `..\..\.venv\Scripts\python.exe evaluar_partida_ia.py --casos
  ..\partes-persistencia\logs\f093_casos.json --ejecutar`. Esperado: cero elecciones fuera de
  lista; aciertos, fallos y «no lo sabe» sobre los casos que una persona ya resolvió. **Es la
  puerta del encendido: lo decide el humano con ese informe.**
- **M2 · despliegue apagado (humano)**, desde `infra`: `.\redeploy_partes.ps1 -Solo sv2`,
  `.\redeploy_partes.ps1 -Solo sv3` y `.\redeploy_partes.ps1 -Solo sv4`, en ese orden. Después
  (líder, solo lectura): `SELECT column_name FROM information_schema.columns WHERE table_name =
  'parte_registros' AND column_name LIKE 'partida_sugerida%' ORDER BY 1;` (5 filas) y `SELECT
  count(*) FROM partida_sugerencia_ia;` (0).
- **M3 · encender (humano, tras su OK a M1)**: `az containerapp update -n ca-sv3-persistencia -g
  rg-partes-dev --set-env-vars PARTIDA_IA=true`. Tras la siguiente ingesta (líder, solo lectura):
  `SELECT estado, tipo, count(*) FROM partida_sugerencia_ia GROUP BY 1, 2 ORDER BY 1, 2;` muestra
  casos `pedida` o `resuelta`, y `az storage message peek --queue-name q-extraccion-poison
  --account-name stpartespt7m3 --auth-mode login` no devuelve mensajes. Vuelta atrás: `az
  containerapp update -n ca-sv3-persistencia -g rg-partes-dev --set-env-vars PARTIDA_IA=false` y
  `az containerapp update -n ca-sv4-front -g rg-partes-dev --set-env-vars
  PARTIDA_IA_VISIBLE=false`.
- **M4 · portal (humano)**: en una línea con la etiqueta «IA», «Aceptar» (la partida cambia y
  queda `manual`), «Deshacer» (vuelve la sugerencia) y «Descartar» (desaparece y la línea queda
  `manual` con lo que tenía). No hace falta aprobar nada.
- **M5 · a los 15 días (líder, solo lectura)**: `SELECT count(*) FILTER (WHERE
  partida_match_method = 'manual' AND partida_ide = partida_sugerida_ide) AS aceptadas, count(*)
  FILTER (WHERE partida_match_method = 'manual' AND partida_sugerida_ide IS NOT NULL AND
  partida_ide IS DISTINCT FROM partida_sugerida_ide) AS no_aceptadas, count(*) FILTER (WHERE
  COALESCE(partida_match_method, '') <> 'manual' AND partida_sugerida_ide IS NOT NULL) AS
  sin_resolver FROM parte_registros;`.

## Para el líder

- `requirements.md` está en el tope justo (150 de 150) y `design.md` en 245 de 250: una enmienda
  que añada requisitos obliga a recortar o a partir la feature (sv2 y sv3 por un lado, el portal
  por otro).
- `harness/features.json`: actualizado solo el campo `spec` de F-093; el estado sigue `todo`.
- `azure-apps` está un commit por delante de `origin/main` (el de F-092, sin push): la T26 hará
  `pull --rebase` encima.
- Durante la medida no se ha escrito en ninguna base, ni en Sigrid, ni en Azure, y no se ha
  llamado a ningún proveedor de IA.
- `bash harness/init.sh` en verde con la spec escrita (2026-12-14): raíz 2.631 tests, sv1 a sv5
  en verde, puerta de tamaño dentro de los topes, capa e2e N/A. Tardó más de una hora (la raíz
  sola, 33 minutos) porque la máquina estaba ocupada con otros proyectos.
- La firma del commit dice «Claude Fable 5.2» y no «Claude Opus 5.5» como pedía el encargo: es
  el modelo que de verdad lo ha escrito y lo que manda la sesión. Si el líder prefiere la otra,
  el commit no está subido y se puede enmendar.

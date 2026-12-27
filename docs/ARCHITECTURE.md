<!-- docs/ARCHITECTURE.md -->
# Arquitectura · partes (monorepo)

> Este documento es NORMATIVO: el spec-author diseña contra él y el
> reviewer rechaza lo que lo incumpla. Si no está aquí, no es un requisito.
> El documento maestro del dominio, con todo el detalle, es
> `docs/referencia/partes-proyecto.md`; este fichero destila lo normativo.

## Qué hace este proyecto

Los encargados de obra envían por correo (`partes@ruesma.es`) los partes
diarios de trabajo en papel escaneado (PDF). El sistema los captura (sv1),
extrae las líneas con IA (sv2), las concilia contra los maestros de Sigrid
y las persiste en PostgreSQL (sv3), ofrece un portal de revisión y
aprobación para Administración (sv4) y registra las líneas aprobadas en el
ERP Sigrid como partes mensuales de mano de obra (sv5). Desplegado como 5
Container Apps en `rg-partes-dev` (spaincentral).

## Capas y estructura

Monorepo: cada servicio en `services/<nombre>` con arquitectura hexagonal
idéntica — `domain/` (modelos y ports, sin dependencias externas),
`application/` (pipelines + steps con objeto de contexto; la composición se
hace en el punto de entrada), `infrastructure/` (adaptadores: Azure, Graph,
Gemini, PostgreSQL, sigrid-api), `interface_adapters/` (api o web),
`config/settings.py` (pydantic-settings sobre `.env`). Python 3.12,
Pydantic v2, FastAPI donde hay HTTP.

Puntos de entrada: `main.py` en todos; sv2 y sv3 tienen además
`main_worker.py` (bucle de cola, KEDA). Comunicación entre servicios:
sv1→sv2→sv3 por colas de Azure Storage (`q-extraccion`, `q-persistencia`,
at-least-once); desde **F-042**, sv4 también publica en `q-persistencia`
un mensaje `{"tipo": "recalcular", ...}` al guardar o deshacer la fecha de
un parte, (F-049) una celda de la matriz de obra o (F-068) al casar,
reasignar o deshacer un trabajador (semántica 3), que sv3 distingue del de
sv2 (sin `tipo`);
sv4↔sv5 por **doble canal** (ver más abajo);
sv2/sv3/sv4/sv5→Sigrid solo a través de `sigrid-api` (Function App). No hay
librería compartida: los servicios se acoplan únicamente por mensajes,
HTTP y la BBDD `partes`.

### El doble canal sv4 ↔ sv5 (F-002)

Aprobar una obra × mes entera son cientos de líneas: por HTTP síncrono
bloqueaba al usuario minutos y rozaba los cortes del balanceador. Por eso
conviven dos caminos, y cuál se usa depende de lo que la acción necesita:

- **Cola `q-transfer`** para el grueso del registro. sv4 sube el payload
  al contenedor `transfer` (`peticiones/<id>.json`) y encola solo la
  referencia —un mensaje de Storage Queue no llega a 64 KB—; responde en
  cuanto está encolado y deja las líneas en `sigrid_estado='encolado'`.
- **Cola `q-transfer-result`** de vuelta: sv5 publica el veredicto por
  línea (`resultados/<id>.json`) y un hilo daemon de sv4 lo vuelca en las
  columnas `sigrid_*`. Va por cola, y no escribiendo sv5 en PostgreSQL,
  para que sv5 siga sin BBDD y la duplicación de `orm_models.py` no crezca
  a una tercera copia.
- **HTTP interno síncrono** para lo que exige respuesta inmediata: el
  preflight del modal, la confirmación de pisar conflictos (edita líneas
  ajenas de Sigrid: desde F-053 las pone a 0, nunca las borra; por eso
  nunca viaja por una cola con reentregas), la de **añadir** (F-088:
  `anadir_claves` escribe la nueva junto a la que choca, sin tocarla; solo
  viaja por `/api/aprobar/ejecutar`, `encolar` la rechaza con 422 y el sobre
  de `q-transfer` la lleva siempre vacía) y, desde F-024, la
  **comprobación de solo lectura** `POST /api/registro/comprobar` (¿siguen
  en Sigrid las líneas `registrado`?), que sv4 pide al abrir una obra o una
  persona y con el botón «Comprobar en Sigrid».
- **HTTP interno síncrono también para el reajuste (F-046)**:
  `POST /api/reajuste/comprobar` (solo lectura, sin lock: ¿se pueden editar
  estas líneas?) y `POST /api/reajuste/ejecutar` (escribe bajo el **mismo
  lock** que el registro). Es destructivo —edita horas ya registradas—, así
  que nunca va por cola; un rechazo es `ok: false` sin nada escrito y un
  502 o un timeout es «no se sabe» (sv4 lo deja `aplicando` y el reintento
  es seguro: lo ya aplicado vuelve como `ya_aplicada`).
- **HTTP interno síncrono de solo lectura para sincronizar (F-052)**:
  `POST /api/sincronizar/leer` (sin lock ni `/api/sql/write`, base
  `ruesma`) devuelve las líneas `hmores` de una obra o un recurso en un
  periodo y las de los synckeys `partes:<id>` del portal, con su `origen`;
  sv4 las compara (semántica 22). Un fallo o un corte es 502 sin parciales.
- **Sin colas configuradas, sv4 degrada al HTTP síncrono de siempre**: es
  lo que permite trabajar en local sin Azurite y desplegar el código antes
  que la infraestructura. Quitar `COLAS_ACCOUNT_URL` es también el
  rollback.

Dentro de sv5, `TRANSFER_WORKERS` hilos (por defecto 3) consumen la cola
**en el mismo proceso que la API**, no en un worker aparte con KEDA:
maxReplicas=1 es restricción dura y el lock que serializa la escritura es
de proceso. Esos hilos solapan la fase de *preparación* (datos maestros:
obra, recurso por DNI, `reshor`, reglas) y se serializan en la de
*escritura* —parte `hmo`, correlativo `PT<AA>/NNNNN`, synckeys,
conflictos e inserción—, que corre entera bajo el lock. Ganancia real
esperada: ×1,4–×2, no ×N; el lock sigue siendo el cuello.

Los mensajes que agotan sus reintentos caen en `q-transfer-poison` /
`q-transfer-result-poison`. El portal muestra el recuento en la cabecera y
permite **reencolarlos a mano** (≤32 por clic, allowlist cerrada de dos
colas); el traslado hace *send* antes que *delete*, de modo que un fallo a
mitad duplica el mensaje pero nunca lo pierde.

### Ingesta de sv1: correos adjuntos (F-020)

El escáner envía cada parte como **correo adjunto** (`message/rfc822`) con
el PDF dentro. sv1 descarga su `$value` (MIME RFC 822, sin llamadas Graph
nuevas) y `MimePdfExtractor` (tras el puerto `ExtractorCorreoAdjunto`) lo
recorre hasta **5 niveles** de correos anidados; más ⇒ no se ingiere nada
de ese adjunto. Cada PDF interior sigue el camino de un PDF directo y su
contexto añade `embedded_in` (la cadena de correos). El correo va a
`Procesados` si no falló nada y entró ≥ 1 documento; si no, a `Errores`.

## Semántica de dominio imprescindible

1. **Empleado ≠ recurso.** `emp` es la persona (con DNI); `res` es el
   recurso productivo que se imputa a obras. Las líneas de Sigrid
   (`hmores.reside`) apuntan al RECURSO. El sistema arrastra ambos ides y
   tiene una red de seguridad que resuelve el recurso por DNI al registrar.
2. **Identificación por DNI normalizado** en todo el sistema; nombre solo
   como último recurso, con alias aprendidos (`empleado_alias`). F-030: el
   DNI leído es **canónico** (de 1 a 7 dígitos y letra, ceros a la
   izquierda hasta 8, como en Sigrid). F-036: solo es **recurso persona**
   el de `res.cla = 1` (0 consumo, 2 medio), y el casado del trabajador
   elige un **recurso** persona, no una ficha. F-040: el alias se aprende
   también contra el **recurso** (`empleado_alias.recurso_ide`), con o sin
   ficha y con o sin DNI; es lo único que identifica a quien no tiene DNI
   ni ficha (semántica 12).
3. **Horas extra solo con código HE%** en la ficha del recurso (`reshor`).
   **Regla de extra y códigos excluidos (F-066)**: una hora es extra si su
   código, sin espacios a los lados y en mayúsculas, empieza por `HE` y no
   es un **código excluido**; sin código, la clase no se sabe. Excluido hoy:
   `HENC` («HORA ENCARGADO», `auxhor` ide 63), que empieza por `HE` sin ser
   extra; decisión del humano del 2026-11-06: «HENC no debe ser tenido en
   cuenta por la app» (no se ofrece, no se asigna, no se elige ni cuenta
   como extra). `auxhor.ext` **no decide nada**: la M1 de F-066
   (2026-11-06) lo vio a 0 en todos los códigos, también en los siete `HE*`;
   se guarda en `parte_registros.hora_ext` como dato informativo. En sv4 la
   lista y la regla viven solo en `application/services/clase_hora.py`
   (Python y el fragmento T-SQL `condicion_sql_extra`): el catálogo de tipos
   de hora omite los excluidos, el selector de código de hora fija
   `tipo_hora` por la regla y `/api/sigrid/tipos-hora` manda `extra` al JS.
   **Código de incidencia en el selector (F-085)**: elegir en una línea un
   código de incidencia (`es_codigo_incidencia` de `clase_hora.py`: empieza
   por `CI` y no es `CIZ`) la **convierte** en incidencia con la forma
   canónica de la ingesta (`es_incidencia`, la letra de
   `config/incidencias.yaml` en `tipo_hora` e `incidencia_codigo`, horas y
   `horas_orig` nulos); otra letra la cambia de letra y, en una incidencia,
   un código de horas la devuelve a horas con las horas vacías (revoca
   F-066 R14). La decide `application/services/conversion_clase.py`
   (puro). `CIZ` (`es_codigo_fin`) y un CI* sin letra en la tabla dan 400
   sin tocar nada. Un cambio de clase deja una entrada de deshacer
   `registro_clase` (con `horas_orig`, `extra_auto` e `incidencia_codigo`),
   pide UN recálculo compartido (F-049) de los partes de ese recurso y día
   con motivo `codigo_incidencia` (`deshacer_codigo_incidencia` al
   deshacer; sv3 retira la extra automática no congelada de esa base) y el
   portal recarga la página. Mientras sv3 recalcula, las demás líneas de
   esos partes dan 409 (F-043): con la cola, una selección de varias líneas
   de un MISMO parte se cambia de una en una (D16, limitación aceptada por
   el humano el 2026-11-27) y el portal dice qué líneas no se guardaron
   (cuántas, el texto del servidor y su id, `avisoNoGuardadas` de
   `app.js`) y recarga si alguna se guardó. **sv3 respeta lo manual**: el casado de
   recurso no pisa el código de una línea con `hora_match_method =
   "manual"` (solo categoría, `hora_candef` y `recurso_precio_hora`; INFO
   `hora_manual_respetada`), como la partida. **sv5 guarda**: una línea
   que no es incidencia con un código CI* o CIZ (o un `hora_ide` que es un
   CI* de su recurso) se omite con `MOTIVO_CODIGO_INCIDENCIA` («codigo de
   incidencia en una linea de horas: vuelve a elegir el codigo en el
   portal»), tras las omisiones previas y antes de mensuales y de «sin
   horas»: nunca escribe un HL* o HE* por ella (caso 0678, 18/11/2026).
   **El tipo sigue al código (F-086, sv4)**: una línea YA guardada que no
   casa con su código lo dice `conversion_clase.incoherencia` (pura, «es
   CI*» con `clase_hora.py`): `a_incidencia` (línea de horas con un CI* con
   letra), `fin` (CIZ en una línea de horas), `sin_letra`, `otra_letra` y
   `horas_en_incidencia`. Las vistas de obra, de trabajador y de parte la
   avisan («⚠ tipo ≠ código») y su desplegable sale sin opción elegida, para
   que volver a elegir el mismo código lance el `PATCH` de F-085 (D3). Solo
   `a_incidencia` se corrige sola (D2): al cargar la vista, la página manda
   `POST /api/registros/corregir-clase` con esas filas (el `GET` no escribe)
   y el servidor las convierte con `decidir`, en una transacción con `FOR
   UPDATE`, con una entrada de deshacer `registro_clase` y UN recálculo
   compartido con motivo `codigo_incidencia`; salta las congeladas, las de
   un parte en espera y las de la papelera, y la página avisa con
   «Actualizar» sin recargar sola. La guarda de sv5 no cambia (D9).
   sv3 y sv5 la adoptan con F-067; hasta entonces sv3 aún podría asignar
   `HENC` por categoría a una línea nueva (sv5 no la elige: no está en
   `reshor`). Los mensuales (MENC) no registran por horas: sus «extras» del
   papel se omiten con motivo. El exceso se mide contra la **jornada DEL DÍA** y se
   separa como extra automática (`extra_auto`) en sv3. Desde **F-015** esa
   jornada no es plana: es el `candef` (8 h si inválida) de lunes a jueves,
   y el **último día laborable de la semana** —según el calendario del
   trabajador, festivos incluidos— recibe el resto de la jornada semanal,
   `max(0, S − 4 × candef)`. `S` sale del mapa configurable
   `JORNADA_SEMANAL_POR_CANDEF` (espejo en sv3 y sv4, por defecto
   `8:40,9:42`); un `candef` que no esté en el mapa se queda con la jornada
   plana `5 × candef`. Las excepciones por trabajador viven en
   `empleado_jornada`. Con `candef = 8` y `S = 40` el resto vale 8: idéntico
   a antes de F-015. Lo ya **congelado** (semántica 10) cuenta en el total
   del día pero no se recalcula. **F-037**: la base y sus extras
   automáticas (mismos `document_id`, `line_index`, `empleado_line_no`,
   `fecha_int`) se congelan juntas para el recálculo de sv3: si una está
   congelada, ninguna se revierte ni se vuelve a partir, y las extras
   automáticas no congeladas de una pareja cuya extra ya está congelada son
   duplicados y se borran. La regla por línea (semántica 10) no cambia.
   **F-069 · extras con id estable, una transacción**: la pasada ya no
   escribe el revert antes de calcular. `leer_pasada` lo aplica en memoria
   (vista revertida) y guarda una huella por pareja; `escribir_pasada` hace
   revert, casados de recurso y splits en UNA transacción (`FOR UPDATE` en
   PostgreSQL), sin red, y cada split **reutiliza en el sitio** la
   `extra_auto` que su pareja ya tenía (mismo `id`; por orden si hay
   varias). Un lector nunca ve una base sin su extra ni ids que cambian.
   Si sv4 cambió una pareja entre lectura y escritura, esa pareja no se
   toca en esa pasada (WARNING y `parejas_cambiadas` en el log). sv4, al
   rechazar un ámbito con ids que ya no existen, lo dice y pide recargar.
   **F-045 · reparto ponderado**: las ordinarias del día (recurso y fecha,
   todas las obras) suman la jornada del día, repartida entre las obras en
   proporción a sus horas (ordinarias + extras explícitas) y, dentro de cada
   obra, entre sus líneas, por mayor resto a medias horas (0,25 o 0,01 si
   las horas no lo permiten; desempate: mayor resto, mayor peso, el que llegó
   antes). Ya no hay «último parte en llegar»: 10 h + 4 h con jornada 8 dan
   5,5 + 4,5 y 2,5 + 1,5. Las extras negativas se mantienen y se reparten
   igual. Lo congelado va en **modo residual**: no cambia, cuenta, y se
   reparte lo que queda de jornada; si el reparto ideal lo cambiaría, sv3
   lo avisa (WARNING y `repartos_con_congeladas`) para el reajuste de F-046.
   Las líneas en la papelera no pesan en el día.
   **F-048 · extras leídas en la ordinaria**: la ingesta de sv3 suma las
   extras leídas > 0 de cada fila del papel a la ordinaria de esa fila (un
   registro `normal` con lo trabajado; ordinarias primero en el reparto por
   partidas) y guarda lo leído como extra en `horas_extra_leidas` (solo
   traza; sv4 la enseña como «incl. X h extra leídas» y no la edita). El
   reparto de arriba hace el resto: en laborable, jornada + exceso (solo 10
   extras ⇒ 8 + 2; 4 + 5 ⇒ 8 + 1; 4 + 2 ⇒ 8 + (−2), sin umbral), dos líneas
   por fila y nunca una `extra` explícita al lado; en no laborable, todo a
   `extra_auto` (mismos importes, una línea menos). La extra negativa leída
   sigue explícita. Solo ingestas nuevas: lo guardado antes no cambia.
   **F-080 · juntar líneas de la misma partida**: la ingesta de sv3 junta en
   una sola las líneas del mismo recurso, tipo, código de hora y misma
   partida (casada a la misma, o `sin` con la misma leída o sin ninguna),
   sumando `horas` y `horas_extra_leidas`; dos partidas distintas siguen
   siendo dos líneas. Va en memoria, tras casar y antes de guardar
   (`juntar_lineas.py`, best-effort). Solo ingestas nuevas.
   **F-089 · juntar también lo guardado**: la pasada de recálculo de sv3
   junta con la misma regla las líneas **pendientes** (parte activo y no
   aprobado, línea sin `sigrid_estado`, fuera de la papelera, no
   `extra_auto` ni congelada por su pareja) del mismo parte, recurso, día,
   obra, tipo, código de hora y partida. Alcance (DA2): solo el parte del
   mensaje y los que llevan su pedido aún sin terminar
   (`documentos_del_pedido`); la ingesta no junta lo guardado y **no hay
   barrido** de toda la base. Va dentro de la transacción única de F-069,
   antes del casado y del reparto: la superviviente es la de menor
   (`line_index`, `id`) y se queda con la suma de lo trabajado, las
   absorbidas se **borran** y su fila entera va a una entrada
   `juntar_lineas` de `undo_log` (una por parte; formato en
   `tests/fixtures/f089_entrada_junta.json`). Un día con reparto
   `aplicando` no se junta; si sv4 cambió el grupo entre lectura y
   escritura, esa junta se descarta (WARNING). Si planificar o aplicar
   falla, la pasada reparte sin juntar. Interruptor `JUNTAR_GUARDADAS`
   (sv3, encendido por defecto). Para que haya pasada, sv4 pide ahora
   recálculo **suelto** (sin dejar el parte «recalculando») al cambiar
   partida, código de hora sin cambio de clase, tipo u horas de una línea,
   y **con seguimiento** al cambiar la obra, «+ Nuevo», la extra de la
   matriz y restaurar de la papelera. Las entradas de junta no salen en
   «Deshacer»: deshacer una acción separa antes, de la más nueva a la más
   vieja, las juntas posteriores ligadas a ella por parte o por línea
   (reinserta las absorbidas con su `id`, sin partir; las no separables
   cuentan en `omitidos`) y pide el recálculo de esos partes.
   **F-046 · reajuste en Sigrid al aprobar** (interruptor `REPARTO_REAJUSTE`
   de sv3, apagado por defecto: apagado, todo es F-045). Lo congelado se
   divide en **reajustable** (`registrado`, o solo por parte aprobado) y
   **duro** (`encolado`, `dedicacion`, ordinaria sin horas, pareja con más
   de una extra automática). Si el ideal del día cambia algo reajustable y
   hay al menos una ordinaria libre, sv3 da el ideal a lo libre y deja el
   reparto `pendiente` en `reparto_pendiente` (con la firma del grupo; si
   el día cambia, `obsoleto` y otro). Al aprobar, sv4 lo avisa: «Aplicar»
   (CAS a `aplicando`, sv5 edita Sigrid, `aplicado`, y sv3 lleva los
   valores a `partes` antes de repartir: `materializado`) o «Mantener lo
   registrado» (`rechazado`; sv3 reparte en residual: `mantenido`). sv5
   solo hace `UPDATE` de `can` y `tot = can × pre` (con el `pre` de la
   línea) e `INSERT` de extras nuevas, en un lote con guardia; **nunca
   borra** (una línea a 0 queda `can = 0`). Sin decisión las líneas del día
   no viajan y no se aprueba el parte. La pasada de sv3 corre bajo un
   candado consultivo de PostgreSQL (`pg_try_advisory_lock`, sesión propia,
   ≤ `CANDADO_CONCILIAR_ESPERA_S`).
   **F-096 · sacar una línea del grupo anula el reparto al momento**: toda
   acción de sv4 que manda a la papelera una línea de `ids_grupo` o deja
   inactivo su parte (línea, parte, obra o trabajador a la papelera,
   deshacer una celda o «Recuperar parte», borrado definitivo de algo aún
   activo) pasa el reparto `pendiente`/`rechazado` a `obsoleto` por CAS en
   su MISMA transacción, con los partes bloqueados antes (`FOR UPDATE`,
   por id) y la traza en `resultado.anulado` (quién, cuándo, acción, ids);
   con un reparto `aplicando` la acción entera da 409. Después pide UN
   recálculo con motivo `anula_reparto` (con seguimiento para los otros
   partes del grupo; sin él si solo queda el tocado). Vaciar la papelera
   no toca repartos. sv3 deja en `cambios.foto` lo que escribió para cada
   id del grupo al proponer y no crea un `pendiente` con líneas ya fuera
   (`repartos_descartados`); «Aplicar» hace sus comprobaciones, la foto,
   la espera y el CAS en una transacción con los partes bloqueados, y sv5
   va fuera de ella.
   El reparto solo lo calcula sv3 (`conciliar_todos`, que recalcula todo lo
   activo no congelado) y solo cuando le llega un mensaje por
   `q-persistencia`. **F-042**: además de cada ingesta de sv2, lo dispara
   sv4 al **guardar o deshacer la fecha** de un parte (`tipo:
   "recalcular"`, motivo `cambio_fecha` / `deshacer_cambio_fecha`); la
   fecha se guarda aunque la cola falle y el portal lo avisa
   (`recalculo`: `pedido`, `fallo`, `sin_cola`). En sv3 un recálculo
   fallido se reintenta y acaba en `q-persistencia-poison`. Editar horas,
   obra o líneas sigue esperando a la siguiente pasada (salvo el editor de
   celda de F-049 y el trabajador desde F-068, abajo).
   **F-043**: el portal confirma el cambio de fecha con el alcance del parte
   (`GET /api/partes/{id}/alcance`: trabajadores y líneas activas) y sigue el
   recálculo: antes de publicar, sv4 escribe en el documento
   `recalculo_pedido_id` (uuid4) y su hora; sv3 lo lee **antes** de su pasada
   y, al acabar sin excepción, lo copia a `recalculo_terminado_id` solo si el
   documento sigue con ese pedido (UPDATE condicional: un pedido posterior no
   se marca). Distintos y con menos de 600 s (`ESPERA_MAX_S`) = parte **en
   espera** (semántica 10); `GET /api/recalculo?ids=…` (1–50) da el estado
   (`sin_seguimiento`, `pendiente`, `terminado`, `vencido`, `no_existe`) y el
   portal lo sondea cada 5 s sin recargar nunca solo: al terminar ofrece
   «Actualizar», que recarga conservando scroll y filtros.
   **F-047 · parte nuevo en espera**: el pedido también lo escribe **sv3 al
   guardar un parte nuevo** (con el conciliador de recurso y el seguimiento
   cableados): `recalculo_pedido_id` = id del propio documento, en el mismo
   commit que el documento y sus líneas. Tras las dos conciliaciones, si la
   de recurso no lanzó (también la `TimeoutError` del candado de F-046), lo
   marca con `marcar_terminado(id, id)` (log `parte nuevo repartido`); si
   lanzó, no lo marca, no propaga y el parte vence a los 10 min. Un sha256
   repetido no guarda ni marca. sv4 deduce el motivo (`motivo_espera`:
   pedido = id ⇒ `nuevo`; si no, `recalculo`) y pinta el parte nuevo
   «procesando…» con textos propios en obra, trabajador, detalle y `/partes`
   (`motivos_espera`, una consulta); no lo aprueba (semántica 10).
   **F-049 · editor de celda de la matriz de obra**: el doble clic en la
   matriz «Horas por día» edita la celda entera (obra, clave de trabajador
   de F-050 y fecha) y ofrece la ordinaria o la extra que falte; se guarda
   en UNA transacción con comprobación de que nada cambió desde que se abrió
   (`POST /api/matriz/celda`) y se deshace como una sola acción (las líneas
   creadas van a la papelera). Lo escrito manda: las parejas automáticas
   tocadas se **materializan** (`horas_orig` NULL, `extra_auto` falso), así
   que sv3 ya no restaura esa base ni borra esa extra; la jornada la sigue
   aplicando sv3 en la pasada. La pasada es **completa** y reparte por
   (recurso, día) entre obras, así que guardar puede cambiar ese día en
   otras obras (nunca otros días, que solo dependen del calendario): sv4 lo
   avisa al abrir (`GET /api/matriz/celda/otras`) y tras guardar, y escribe
   UN **pedido compartido** (uuid4) en todos los partes con líneas en la
   celda (F-057: los tocados y los demás de la celda, congelados incluidos;
   también al deshacer, con la celda de ese momento) y en los de esas
   otras obras, en una sentencia, antes de publicar UN mensaje (motivos
   `edicion_celda` / `deshacer_edicion_celda`, `document_id` = el primer
   parte tocado). sv3 marca terminado **todo** documento que lleve ese
   pedido (`marcar_terminado` filtra por pedido, no por documento); un
   pedido de un solo parte (uuid4) o el de F-047 (el id del parte) nunca
   coincide con el de otro. Despliegue: **sv3 antes que sv4** (con sv4
   nuevo y sv3 viejo, las otras obras esperarían hasta vencer).
   **F-068 · casar, reasignar y deshacer un trabajador**: una línea sin
   casar no tiene jornada y sv3 no la reparte; al casarla quedaba entera
   como ordinaria y aprobable hasta la siguiente pasada. Ahora
   `POST /api/conciliacion/confirmar`, las cuatro formas de
   `POST /api/empleado/reasignar` y deshacer una entrada `empleado` piden,
   **después** de confirmar el casado (y el alias), UN recálculo con el
   **pedido compartido** de F-049 sobre los partes de las líneas que
   escribieron o restauraron (las congeladas omitidas no aportan parte;
   `document_id` del mensaje = el primero por `id` de línea). Motivos
   `casado_conciliacion`, `reasignacion_trabajador` y `deshacer_trabajador`.
   Sin líneas escritas no se marca ni se publica (`recalculo` null). Las
   respuestas añaden `recalculo` y `partes_recalculo`; el portal lo pinta en
   la tarjeta de Conciliar y, si falla, avisa de no aprobar esos partes
   hasta ver sus extras. Los partes del pedido quedan en espera (semántica
   10) como los de una celda; aprobar durante la pasada sigue permitido
   (F-047 DA3-B; estudiarlo es F-073). sv3 no cambia.
4. **Incidencias sin horas** (`can=0`) y **solo inicio/fin de racha**
   (código CI* el primer día, CIZ el último); los intermedios no se
   registran. Sigrid pinta el tramo completo a partir del par — verlo con
   solo 2 líneas físicas es correcto. La racha cruza partes y obras.
   **Desde F-060**, con el interruptor **`MOVER_CIZ`** encendido (la misma
   variable en sv4 y en sv5, apagada por defecto), el rol lo decide sv4 con
   el histórico de la persona (`persona_de`) en una **ventana** del día 1
   del mes anterior hasta el día anterior, de todas las obras, **por la
   letra** (V seguida de B abre una racha nueva) y **sin la papelera**:
   último día con líneas de la misma letra ⇒ `fin`, si no ⇒ `inicio`; con
   `fin` manda `racha_registro_ids` (las líneas de la racha y las de la
   papelera `registrado`/`encolado` del tramo, también de los días
   saltados). Varios `fin` de una racha en una aprobación: solo el último.
   Si la racha ya tiene su CIZ en Sigrid (synckey de una de esas líneas),
   sv5 lo **mueve** al día nuevo con un `UPDATE` de esa misma línea (fecha,
   synckey y, si cambia de mes u obra, parte), nunca `DELETE` ni otro CIZ;
   la línea que lo tenía queda `omitido` con motivo `fin_movido`. Un CIZ ya
   posterior ⇒ `intermedio` (desde F-083, cualquier línea de la racha
   posterior en Sigrid, sea cual sea su código, deja el día como
   intermedio, y un CIZ cambiado a mano deja la racha sin fin: WARNING
   `racha_fin_no_ciz`, y el `inicio` tampoco escribe su CIZ hermano); en un parte cerrado ⇒ `ciz_en_parte_cerrado`;
   enlazado ⇒ `linea_enlazada`. Un trabajo o un inicio aprobado antes de
   una incidencia ya registrada solo avisa (`racha_desordenada`). Apagado
   en sv4, el rol es el de antes de F-060 (`intermedio` si el siguiente día
   ya ingerido es incidencia; sin listas ni avisos); apagado en sv5, cada
   `fin` escribe su CIZ. Se enciende sv5 y luego sv4; se apaga sv4 y luego
   sv5: **apagar los dos es la vuelta atrás completa** (lo ya movido no se
   deshace).
   **Desde F-062**, con el mismo `MOVER_CIZ`, el **`inicio` escribe su CI*
   y un CIZ el MISMO día** (como Administración: un día suelto ya no queda
   solo con su CI*): sv4 lo marca con `ciz_mismo_dia` y le manda su tramo
   delante en `racha_registro_ids`; sv5 escribe los dos con **una sola
   sentencia de dos filas** (el CIZ, «hermano», con synckey
   `partes:<id>:ciz`, `pos` detrás del CI* y la cuenta del código CIZ).
   Si la racha sigue, el siguiente `fin` encuentra ese hermano por
   `partes:<id>:ciz` y lo **mueve** como cualquier CIZ (`UPDATE`); la línea
   del inicio conserva su CI* y sigue `registrado` (sin `fin_movido`). Sin
   hermano: si su `fin` viaja en la misma aprobación (lo escribe ese
   `fin`), si la racha ya tiene un CIZ posterior, si el hermano ya existe,
   si hay un CIZ ajeno ese día o si el recurso no tiene CIZ (WARNING).
   Nada es retroactivo: una racha abierta antes de F-062 recibe su CIZ con
   su siguiente `fin`.
   **Desde F-085 (parte B)**, con el interruptor **`MOVER_INICIO`** (la
   misma variable en sv4 y en sv5, apagada por defecto; exige `MOVER_CIZ`
   encendido), el **inicio se recoloca hacia atrás**: un `inicio` aprobado
   el día D, anterior al inicio ya escrito de su racha, busca en las mismas
   candidatas del paso 6 bis (sus synckeys van en la MISMA lectura
   `lineas_de_racha` y su parte en la misma de `estados_de_partes`) el
   **inicio previo** (`inicio_previo` de `racha_ciz.py`: la primera línea
   de la racha posterior a D, de su mismo código, con synckey de un
   registro y un CIZ de la racha en su día o después) y lo **mueve** a D
   con el `UPDATE` de F-060 (`stmt_mover_linea`; nunca `DELETE` ni otro
   CI*). Enlazado ⇒ `linea_enlazada`; en un parte cerrado ⇒
   `inicio_en_parte_cerrado`; sin inicio previo ⇒ el `INSERT` de siempre
   (WARNING `racha_inicio_no_movido` si había una posterior de su código).
   INFO `inicio_movido`. La escrita lleva `movida_de` = X y sv4 deja X
   `omitido` con motivo `inicio_movido` (mismo CAS que `fin_movido`, por
   el código de la escrita); con `MOVER_INICIO` sv4 tampoco da
   `racha_desordenada` a un `inicio` cuyo siguiente día que cuenta es de
   su misma letra. Se enciende sv5 y luego sv4; apagar los dos es la vuelta
   atrás (lo ya movido no se deshace).
5. **Parte mensual por obra** (`hmo`, código `PT<AA>/NNNNN`) con el mes
   NATURAL de la fecha real de trabajo; las líneas llevan **synckey**
   (`partes:<registro_id>`, en `hmores.synckey`, no en `tex`) para
   idempotencia (reaprobar no duplica) y detección de conflictos.
   **Pisar** un conflicto confirmado **pone la línea existente a 0**
   (F-053: `can = 0`, `tot = 0`; synckey, `tex`, cuenta y lo demás
   intactos) y escribe la nueva: en Sigrid no se borra. **Una
   petición a sv5 = una obra** (F-022): sv4 reparte cada aprobación por
   `obra_key_for_registro` y manda una petición por obra (tope
   `APROBACION_MAX_OBRAS`, 10), sin «todo o nada»; sv5 no agrupa obras.
6. **Ides de Sigrid = MAX(ide)+1** bajo `UPDLOCK` (sin secuencias): por eso
   sv5 corre a UNA réplica fija. Fechas Sigrid: enteros `YYYYMMDD` (0=null).
   sv5 no escribe una línea sin fecha válida (F-055): `fecha_int` nulo, 0,
   imposible, anterior al 01/01/2026 o a más de 62 días de hoy se omite con
   `fecha_no_valida: …` antes de leer nada de Sigrid (también la cola, las
   extras nuevas del reajuste y la línea de ajuste de la franquicia).
   El nombre de un concepto está en `con.res` (¡no existe `con.nom`!).
7. **Schema PostgreSQL duplicado a propósito**: `orm_models.py` es
   **byte-idéntico** en sv3 y sv4, y desde F-010 lo comprueba el guardián
   `tests/test_f010_orm_models_gemelos.py` de la raíz en cada
   `bash harness/init.sh` (antes era una promesa, y llevaba meses rota). Un
   cambio de schema modifica los DOS ficheros en la misma feature. **Ocho
   tablas**: `parte_documents`, `parte_registros`, `empleado_alias`,
   `empleado_jornada` (excepciones de jornada por trabajador, F-015; nace
   vacía), `undo_log` (esta solo la usa sv4, pero la declaran las dos
   copias porque la base es una) y `dedicacion_bandeja` (F-019, la bandeja
   de salida hacia dedicación; la escribe solo sv4, semántica 15) y
   `reparto_pendiente` (F-046: la propone y materializa sv3, la decide sv4
   por CAS sobre `estado` y, desde F-096, sv4 también la anula a
   `obsoleto`; sin nombres ni DNIs) y `franquicia_ajuste`
   (F-056: el ajuste de franquicia de un recurso y periodo; lo decide y lo
   cierra solo sv4, por CAS sobre `estado` e índice único por recurso y
   periodo; sv3 solo la declara; semántica 21) — detalle
   en `partes-proyecto.md` §5. El DDL
   complementario de arranque (`ALTER TABLE … ADD COLUMN IF NOT EXISTS` +
   `CREATE INDEX IF NOT EXISTS`, que `create_all` no hace sobre tablas ya
   existentes) lo **genera** `ddl_complementario()` del propio ORM y lo
   aplican **sv3 y sv4** al arrancar: era la lista escrita a mano en cada
   servicio la que se quedó incompleta y distinta. Desde F-023,
   `parte_documents` lleva `empresa_membrete`, `empresa` y
   `empresa_origen` (nullables; semántica 12). Desde F-043,
   `parte_documents` lleva `recalculo_pedido_id` / `recalculo_pedido_at_utc`
   (los escribe sv4 y, desde F-047, sv3 al guardar un parte nuevo, con el id
   del documento) y `recalculo_terminado_id` / `recalculo_terminado_at_utc`
   (los escribe sv3), nullables y fuera de deshacer (semántica 3). Desde F-040,
   `empleado_alias` lleva `recurso_ide` (nullable) y `empleado_ide` pasa a
   nullable: el `DROP NOT NULL` va en `DDL_EXTRA_POSTGRES`, única
   sentencia del DDL de arranque que no es «solo añadir» (idempotente y sin
   tocar filas; los tests de F-010 la nombran entera). Desde F-048,
   `parte_registros` lleva `horas_extra_leidas` (`Float`, nullable, sin
   defecto; la escribe solo la ingesta de sv3, semántica 3): 57 columnas.
   Desde F-084, `parte_documents` lleva `sustituido_por_id` (`String(36)`) y
   `sustituido_at_utc` (`String(64)`), nullables y sin defecto: el rastro del
   reemplazo, que escribe solo sv3 y lee sv4 (semántica 8); fuera de
   deshacer. Los partes anteriores quedan a NULL.
8. **Papelera lógica en todo** (documentos y líneas): `is_active` +
   `deleted_*`; el único borrado físico es vaciar la papelera o «Eliminar»
   en ella. **Parte retirado (F-061, sv4)**: cuando un parte se queda sin
   ninguna línea viva (borrar la última línea, borrar una persona o
   deshacer una celda) no va a la papelera de partes: se **retira**
   (`is_active = false`, `deleted_at_utc` NULL y `deleted_by` con la marca
   `sin-lineas`), en la misma transacción y con su fila de
   `parte_documents` bloqueada (`FOR UPDATE`, por `id`). No sale en
   `/partes` ni en «Partes borrados», sus líneas siguen en «Líneas sueltas
   borradas» y su sha256 queda libre para que sv3 reingiera el PDF. La
   marca lo distingue del parte desactivado por el reemplazo de sv3
   (`deleted_by` NULL). Restaurar una de sus líneas lo devuelve; si ya hay
   otro parte activo del mismo sha256 (se reprocesó), restaurar responde
   409 sin escribir. Restaurar un parte de la papelera sin líneas vivas
   devuelve también sus líneas. Al vaciar la papelera, y al «Eliminar» su
   última fila, el parte retirado que no conserva **ninguna** fila se
   borra físicamente (decisión del humano); el que conserva filas que
   viven fuera sigue retirado. **Vaciar es de lo visible (F-091, sv4)**:
   `/papelera` se filtra en el servidor (obra, fecha, trabajador, tipo y
   quién lo borró, en la URL; trabajador o tipo dejan vacía la tabla de
   partes) y «Vaciar» manda cada parte y línea suelta pintados con su
   firma (el `deleted_at_utc` que se vio) y los filtros (tope 5000). En
   una transacción, el servidor bloquea (`FOR UPDATE`, por `id`) los
   partes y después las líneas, y borra solo lo que sigue en la papelera
   con la misma firma y cumpliendo los filtros; lo demás no se toca y
   cuenta en `desfasados`, y lo que vive fuera, en `omitidos`. Sin la
   lista no hay vaciado. El parte retirado sin filas se borra solo si es
   de las líneas vaciadas (ya no hay barrido global). Borrar una obra y
   «Borrar parte» siguen
   mandando el parte a la papelera de partes. `/partes` cuenta solo las
   líneas vivas y marca con «Sin líneas» el parte activo sin ninguna.
   **Parte sustituido y pestaña «Problemas» (F-084)**: el reemplazo de sv3
   (`_deactivate_same_day_obra`: mismo día, obra y trabajador) sigue
   desactivando igual, también entre páginas del mismo correo, pero deja
   rastro en el desactivado (`sustituido_por_id` = el parte nuevo y
   `sustituido_at_utc`, misma transacción, sin papelera) y, si los dos son
   del mismo `email_id`, un WARNING `reemplazo del mismo envio`.
   `/problemas` (sv4) lista los activos sin obra, sin fecha, con fecha futura
   o posterior al correo (más un día de margen) o sin líneas, y los
   **sustituidos** (inactivos, fuera de la papelera y no retirados): «del
   mismo envío», «reenvío» o «sin sustituto»; para los anteriores a F-084 el
   sustituto es una pista (activo de la misma fecha y obra creado después).
   Lo decide el módulo puro `partes_con_problemas.py`. El contador de la
   navegación (`GET /api/problemas/resumen`) cuenta todos menos los
   reenvíos. «Recuperar» (`POST /api/partes/{id}/recuperar`, fecha opcional)
   reactiva un sustituido conservando el rastro, con 409 si choca con otro
   activo del mismo día y obra con la misma clave de trabajador del portal,
   si su sha256 ya está activo, si es congelado con fecha o si está en espera
   de recálculo; pide el recálculo (`recuperar_parte`) y se deshace
   (`parte_recuperar`, con `actor`). «Descartar» lo manda a la papelera.
9. **Partidas CD/CI**: el presupuesto de la obra (`obrparpar`) es un árbol
   del que solo las hojas admiten imputación; CD = costes directos
   (códigos numéricos), CI = indirectos (códigos con letras).
10. **Congelación de lo aprobado (F-004, sv4)**: una línea rechaza toda
    edición de usuario si su parte está `approved`, o si su
    `sigrid_estado` es `encolado` (petición en vuelo hacia sv5) o
    `registrado` (ya escrita en Sigrid). `omitido`/`error`/`conflicto` NO
    congelan: editarlas es el camino de arreglo. Tampoco `borrado_sigrid`
    (F-024): estaba registrada y una comprobación vio que Administración la
    borró en Sigrid; se edita y se reaprueba («Reaprobar»), y sv3
    (`esta_congelado`) dice lo mismo. Las aprobaciones masivas excluyen
    siempre `registrado` y `borrado_sigrid` salvo casilla explícita, y
    (F-022) aprueban solo lo seleccionado y visible, o lo visible, con el
    `ambito` de la vista: un id ajeno a ella es 422 sin tocar nada.
    Desde F-086 (R19, D4), «Aprobar seleccionadas» (selección explícita)
    incluye sus `borrado_sigrid` visibles (`incluir_borradas`, como
    «Reaprobar»), con aviso en el modal y una casilla «No incluirlas»;
    «Aprobar visibles» y «Aprobar todo» siguen como antes. La regla se escribe UNA
    vez, en `services/partes-front/application/services/congelacion.py`, y
    la usan tanto las guardas del repositorio (`CongeladoError` → HTTP 409
    con motivo) como las vistas que pintan el candado. Desaprobar
    («Marcar pendiente») levanta la capa «aprobado», **nunca** la capa
    «vive en Sigrid»: el synckey es estable por `registro_id`, así que
    reaprobar una línea editada NO actualiza el ERP. Las acciones masivas
    (undo, reasignaciones, borrados por obra/persona, vaciar papelera)
    omiten lo congelado y devuelven el recuento en vez de abortar.
    **Parte en espera (F-043)**: no es congelación (la regla de arriba no
    cambia) sino una guarda aparte, `_exigir_sin_recalculo`, detrás de cada
    guarda de congelación del repositorio: mientras sv3 recalcula un parte
    (`pendiente`, semántica 3) sus ediciones dan 409 con «El parte se está
    recalculando (extras): espera a que termine.» (`RecalculandoError`,
    subclase de `CongeladoError`), salvo cambiar la fecha y deshacer, que
    piden su propia pasada. Lo pinta el servidor (`data-recalculando`), así
    que vale en cualquier pestaña, y vence a los 10 min. Desde F-049 también
    esperan los partes de otras obras del mismo día de una celda guardada
    (pedido compartido, semántica 3), y desde F-057 los demás partes de la
    misma celda, aunque no se haya cambiado ninguna de sus líneas. Desde F-047, un parte **nuevo** en
    espera (semántica 3) tampoco se aprueba: `approve_document` lo rechaza
    con ese motivo y `lineas_para_registro` deja fuera sus líneas
    (`excluidas["recalculando"]`), porque sv3 no reparte lo aprobado. El de
    un recálculo de sv4 se aprueba como antes (DA3-B): F-046 «Aplicar» pide
    un recálculo y registra las líneas en la misma petición.
    **Reparto pendiente (F-046)**: tampoco cambia la regla. Las líneas de un
    día con reparto `pendiente`, `aplicando` o `rechazado` no se registran
    sin decidir («Aplicar» / «Mantener lo registrado») y su parte no se
    aprueba (`RepartoPendienteError`); las vistas lo marcan
    (`data-reparto`). La única escritura de sv3 sobre líneas congeladas es
    materializar un reparto `aplicado` (los valores que sv5 ya escribió).
    Guardar una celda de la matriz (F-049) da 409 si su día tiene un reparto
    `aplicando`; con uno `pendiente` lo avisa y se vuelve a calcular.
    **Sincronizar (F-052)**: la otra escritura sobre líneas congeladas es
    «Traer las horas de Sigrid» (`aplicar_traer_de_sigrid`), solo horas, solo
    en líneas `registrado` y con CAS; no pasa por la guarda de congelación,
    pero sí descarta el parte en espera y el día con reparto que bloquea. La
    regla de congelación no cambia (semántica 22).
11. **Identidad del portal (F-017, sv4)**: quién firma una escritura se
    resuelve en **un único punto**, `_actor(request)` en
    `interface_adapters/web/app.py`, que delega en las funciones puras de
    `interface_adapters/web/identidad.py`. Ninguna ruta, plantilla ni
    repositorio lee `settings.default_reviewer` ni una cabecera de Easy
    Auth por su cuenta: el autor **se recibe por parámetro** (`by=`,
    `usuario=`, `approved_by=`, `actor=`), no se averigua — leer una
    cabecera HTTP es transporte, no dominio. El valor es el principal de
    Entra normalizado (minúsculas, sin caracteres de control, 120), o un
    marcador reservado que ningún valor externo puede fabricar: `local:…`
    en un puesto de desarrollo y `sin-identidad` —con WARNING por
    petición— si el proceso está desplegado y la cabecera no llega. El
    consumidor de `q-transfer-result` es el único punto de escritura sin
    petición HTTP: toma el actor **del sobre**, y si el sobre no lo trae
    sella `sin-identidad` con WARNING (nunca `NULL`, nunca
    `DEFAULT_REVIEWER`). A partir de F-017, **`NULL` en una columna de
    autor significa «fila anterior a F-017»** — con **una excepción que
    hay que conocer: `undo_log.actor`**, que sigue naciendo `NULL` después
    del corte en casi todas las acciones (escribirla para todas es trabajo
    de F-018). La única que la rellena es `parte_recuperar` (F-084), así que
    ahí un `NULL` no dice nada sobre la fecha.
    `GET /whoami` permite comprobar la identidad resuelta sin escribir
    ninguna fila. `DEFAULT_REVIEWER` sobrevive con otro significado: ya no
    es «quién firma el portal» sino la etiqueta de la sesión local.
    **Filtros por usuario (F-064)**: con ese mismo actor, `clave_filtros`
    (pura, en `identidad.py`) da una **clave de filtros** —16 hex del
    SHA-256, sin el UPN en claro— que `base.html` pinta en
    `<body data-filtros-usuario>`; vacía con `sin-identidad` desplegado.
    `FiltrosSesion` (`static/app.js`) guarda en `localStorage`
    (`partes.filtros.v1:<clave>`) los filtros **por usuario y pantalla**
    (filtros por columna, días con su periodo, la casilla de la matriz y la
    búsqueda de las tres listas) y los repone al volver, con el aviso
    «Quitar filtros». Caducan a las **8 h** sin cargar ninguna página (la
    cookie de Easy Auth). La **selección de líneas nunca se guarda**: con
    un filtro repuesto, aprobar sigue enviando solo lo visible (F-022).
12. **Empresa y alta (F-023)**: maestros de TODAS las empresas (`con.emp`;
    `SIGRID_EMPRESA` ya no se usa). «De alta a D» = `con.fecbaj` NULL, 0 o
    `> D` (nunca `emp.fecbaj`). Hay códigos de obra en dos empresas: la
    **empresa del parte** sale del **membrete** (sv2 lo copia; sv3 lo
    traduce con `config/empresas_membrete.yaml`), si no de la obra única,
    los trabajadores o el nombre; si no, revisión. El trabajador se casa
    entre las fichas de alta de esa empresa y el **recurso**, entre los de
    la persona de alta a la fecha de la línea en la empresa de su obra
    (`emp.reside` solo desempata). Nada se elige al azar. sv5 firma la
    cabecera con la empresa de la obra y verifica cada recurso. Los
    listados de Sigrid se paginan y `truncated: true` es error. F-036
    (sustituye al respaldo F-030 de «ficha de recurso»): sv3 casa el
    trabajador (DNI → alias → nombre) contra los **recursos persona**
    (`res.cla = 1`) de alta a la fecha y de la empresa del parte, con
    **DNI del recurso** = el `emp.dni` de su ficha (`res.conide`) y, si
    está vacío, `res.cif` (un DNI que Sigrid conoce sin ningún recurso
    persona queda sin casar, `dni_sin_recurso`, sin alias ni nombre);
    el nombre puntúa con el máximo entre `con.res`
    del recurso y el de su ficha. Se guarda `empleado_reside` = el recurso
    elegido y `empleado_dni` = su DNI; con ficha, `empleado_ide`/código/
    nombre de la ficha; sin ella, `empleado_ide` NULL, código y nombre del
    recurso y `recurso_dni`/`recurso_nombre` (sv4 lo da por casado). El
    conciliador confirma ese mismo recurso. Lo ya ingerido no se re-casa.
    F-035: los selectores de trabajador del portal (Conciliar, nuevo
    parte, modal y detalle de obra) ofrecen esos mismos **recursos
    persona** (`res.cla = 1`, alta a hoy, DNI `emp.dni` de la ficha o, si
    falta, `res.cif`; sin DNI no salen), filtrados por empresa; elegir uno
    sin ficha deja la línea en `recurso_manual` (casada) con su
    `empleado_reside`, y sv3/sv5 siguen eligiendo el recurso por DNI y
    empresa de la obra. F-040 (**recursos sin DNI**): quien no tiene DNI
    del recurso se identifica por su **clave de persona** (`emp:<conide>`
    con ficha, `res:<res.ide>` sin ella) y compite por nombre, pero si gana
    solo **se propone** (`nombre_sin_dni`: a Conciliar, sin casar). El
    portal ofrece esos recursos marcados «sin DNI»; confirmarlos o
    reasignarlos aprende el alias contra el recurso, y desde entonces esa
    variante casa sola por alias (`alias`/`recurso_nombre`). El conciliador
    conserva el recurso de una línea sin DNI ni ficha si sigue siendo
    persona, sin DNI, de alta y de la empresa (`elegir_sin_dni`; si no, sin
    recurso y a revisión). sv5 no cambia: escribe una línea sin DNI con
    recurso casado (existe, empresa de la obra, de alta). Lo ya ingerido
    no se re-casa.
13. **Cuenta analítica de la línea (F-021, sv5)**: `hmores.caaide` = la
    cuenta `caa` del **centro de la obra destino** (`obr.cenide`, su
    empresa) cuya subcuenta (texto tras el primer punto de `con.cod`) es
    la de la ficha del recurso: `reshor.caaide` del tipo de hora escrito o,
    si no tiene, del tipo por defecto (`res.horide`). Nunca `res.caaide`
    ni `auxhor.caacod`. **F-031 (respaldo de partida)**: solo si el recurso
    no da subcuenta, la de la cuenta de la **partida** de la línea
    (`obrparpar.caaide`) si es de coste (`CI*`/`CD*`; nunca `CP` ni
    `INGR`), llevada igual al centro de la obra; la acción lleva
    `caa_origen` (`recurso`/`partida`/None) y, si es de la partida, una
    `caa_nota` que el modal lista aparte. Sin subcuenta, sin esa cuenta en
    la obra o con varias: `caaide = 0` y la línea se escribe igual (aviso
    en el preflight solo en los dos últimos). Una lectura de `caa` por
    petición y, solo si hace falta, una de partidas.
14. **Incidencia y horas el mismo día (F-025, solo sv4)**: Sigrid no
    clasifica sus incidencias; la clase de cada letra vive en la tabla
    versionada `services/partes-front/config/incidencias.yaml`
    (`INCIDENCIAS_PATH`), que sv4 lee al arrancar y sin la que no levanta
    (falta una letra, clase desconocida, código que no empieza por `CI`).
    Día completo: V, B, M, F, H; parcial: AT, FJ. La persona es el DNI
    normalizado (si no hay, la clave de trabajador) y se miran todas sus
    líneas activas de ese día, de cualquier obra y estado. La clave de
    trabajador del portal (F-050, `worker_key_for_registro`) es
    `rec-{recurso}` en toda línea casada con recurso (con o sin ficha); si
    no, `emp-{ficha}`, `nom-` + leído normalizado o `sin-trabajador`: una
    fila por obra, empresa y persona. **Bloqueo**:
    incidencia de día completo + horas (|h| > 0) ⇒ las líneas de ese
    día-trabajador no viajan a sv5 (`excluidas.incompatible`, con motivo en
    `excluidas_detalle`; ni `incluir_borradas` ni `pisar_claves` lo
    levantan; las `registrado`/`borrado_sigrid` se
    cuentan solo en su estado). **Aviso**: incidencia parcial + extra > 0
    ⇒ viaja y el grupo del preflight lo lista en `avisos_incidencia`. Se
    marca en la matriz y las líneas de la vista de obra, y en el
    calendario y las líneas de la de trabajador; crear y editar no se
    bloquea. El rol de racha (`_rol_incidencia`) y las extras por jornada
    no cambian.
15. **Horas de los mensuales a dedicación (F-019, sv5 decide, sv4
    publica)**: «mensual» es el recurso con algún código `M*` en `reshor`
    (el criterio P1 de dedicación, compartido: si allí cambia, aquí se
    sigue). Con el interruptor de sv5 `MENSUALES_A_DEDICACION` **apagado**
    (por defecto) todo es como antes. **Encendido**, `ReglasRegistro`
    manda a la acción `dedicacion` (con `codigo_mes`) las ordinarias, las
    extra sin `HE*` y las incidencias de cualquier rol de un mensual; solo
    cambia `omitir` → `dedicacion` e incidencia `escribir` → `dedicacion`
    (R3 bis): las extra de un mensual con `HE*` (capataz `MCAP`+`HECAP`)
    siguen a Sigrid con su `HE*`, y nada de un recurso sin `M*` cambia.
    Antes mandan las omisiones de siempre (recurso no verificado, tipo
    raro, sin recurso, sin horas); si la synckey ya está en Sigrid, es
    `ya_registrado` (Sigrid manda). `dedicacion` no escribe, no abre parte,
    no pide cuenta ni entra en conflictos; viaja en `resultado.dedicacion`
    (`{registro_id, recurso_ide, codigo_mes}`) por los dos canales. sv4,
    en la MISMA transacción que pone la línea en `sigrid_estado =
    'dedicacion'`, hace upsert de su fila en `dedicacion_bandeja` (una por
    línea, `version` + `vigente`, sin nombres ni DNIs; reaplicar el mismo
    resultado no la toca). `dedicacion` **congela** como `registrado` (sv4
    y sv3), no se borra definitivamente y no viaja al aprobar
    (`excluidas.dedicacion`). **«Retirar de dedicación»**
    (`POST /api/dedicacion/retirar`, con `ambito`) deja la fila
    `vigente = false` con `version + 1` y libera la línea, que se corrige y
    se reaprueba. La lee dedicación con `GRANT SELECT` solo sobre esa tabla
    (`infra/sql/01_dedicacion_lectura.sql`, lo ejecuta el humano); partes
    no calcula porcentajes ni lee la base de dedicación.
16. **Parte destino y asiento analítico (F-031, sv5 decide, sv4 pinta)**:
    Sigrid genera el asiento analítico de un parte al «Contabilizar parte»
    (Administración, por lotes): lo pasa a **Imputado** (`con.est` 10) y
    crea un asiento tipo 32 con Debe = Σ `hmores.tot` por `hmores.caaide`.
    sv5 no escribe asientos ni cambia estados. Estados del parte (`conest`
    tipo 35): 1 En registro (`EST_PARTE_ACTIVO`), 3 Cerrado, 10 Imputado.
    **«Cerrado» = cualquier parte que no esté En registro** (humano,
    2026-10-06): sv5 nunca escribe en él. Lee TODOS los partes de la obra y
    mes (`partes_del_periodo`) y escribe en el de mayor `ide` En registro;
    si el periodo tiene partes cerrados, ese es el **complementario**
    (reutilizado o, si no hay ninguno En registro, creado como siempre:
    `PT<AA>/NNNNN` de la empresa, `Parte <obra>`), sin tocar el original.
    Duplicados (synckey) y pisado miran todos los partes del periodo: una
    línea con horas ajenas del mismo recurso, día y tipo en un parte
    cerrado se omite (`parte_cerrado: …`); en otro En registro, conflicto
    confirmable con su `parte_cod`. Tras el alta se relee el periodo y se
    usa el parte En registro que haya, propio o de `porcentajes`; si no
    hay ninguno, un reintento con el siguiente código y, si tampoco, error
    sin insertar líneas. El preflight lleva por
    parte `estado`, `complementario`, `cerrados`, `del_periodo` y `aviso`,
    y el modal rotula «complementario». Comprobación:
    `comprobar_asiento_analitico.py` (Herramientas de consola).
    **Guarda de parte abierto (F-034)**: toda sentencia de sv5 que toca
    `hmores` —alta de línea, pisado y, en el reajuste F-046, la guardia,
    el `UPDATE` y la extra nueva— lleva `EXISTS (SELECT 1 FROM con c WITH
    (UPDLOCK, HOLDLOCK) WHERE c.ide = <parte> AND c.est = ?)`: si
    Administración cierra o contabiliza el parte entre la elección (dentro
    del lock) y el `commit`, la sentencia afecta 0 filas y el cierre espera
    a nuestro `commit`. El `INSERT` de una línea que pisa solo entra si
    ninguna de sus pisadas sigue con horas (no duplica si su puesta a 0
    no entró). Tras escribir, sv5 **relee por synckey**: lo que no está en el
    parte elegido sale `omitido` con `parte_no_abierto: el parte <cod> ya
    no esta En registro (<estado>)…` y se reaprueba (irá al
    complementario); `anuladas` (antes `borradas`) cuenta las pisadas
    que ya no tienen horas. El
    modal de resultado de sv4 agrupa las omitidas por motivo y el badge
    `omitido` lleva el texto entero.
    **Pisar sin borrar (F-053)**: ninguna sentencia de sv5 borra en Sigrid
    (el único `DELETE` que queda es el `limpiar` manual de
    `prueba_escritura_sigrid.py`, solo líneas `PRUEBA-IA` de la obra de
    pruebas). El pisado es `stmt_anular_linea`: `UPDATE hmores SET can = 0,
    tot = 0` con `WHERE` optimista (`ide`, recurso, día, código y `can`
    leído), sin enlaces y con la guarda de parte abierto. Solo choca una
    línea **con horas** (una a 0 no es conflicto ni `parte_cerrado`), salvo
    para incidencias; en un parte En registro, una incidencia que ya consta
    se omite (`incidencia_en_sigrid: …`) y un choque con una línea enlazada
    (albarán, factura, dedicación o nómina) también (`linea_enlazada: …`).
    Si una pisada cambió antes de ponerla a 0, la nueva sale
    `pisada_no_anulada: …` y se reaprueba. Una línea del portal pisada
    queda a 0 con su synckey: reaprobarla es `ya_registrado` y la
    comprobación de F-024 la da `presente` con «horas: portal X, Sigrid 0».
    `porcentajes` sigue borrando al pisar: aviso en `azure-apps/partes.md`.
    **Añadir en vez de pisar (F-088)**: cada conflicto del modal tiene tres
    opciones (Pisar, por defecto; Añadir; No registrar). `ejecutar` recibe
    `anadir_claves` (mismo formato que `pisar_claves`, con el prefijo de
    obra en sv4): bajo el lock, si la clave sigue siendo conflicto, sv5
    escribe la nueva con el `INSERT` de siempre, sin pisadas, y no toca las
    que chocan: en Sigrid quedan las dos y el día suma las dos. La escrita
    confirmada al releer trae `junto_a` (ides) y `motivo` («anadida:
    convive con la linea N del parte P; no se piso»), que sv4 guarda en
    `sigrid_motivo` de la línea `registrado`; la clave va en `anadidas` y
    sv5 deja un INFO `[registro] anadida` con `usuario`. Una clave en las
    dos listas no se escribe (WARNING `decision_ambigua`; sv4 ya responde
    422). Las omisiones de siempre (`parte_cerrado`, `incidencia_en_sigrid`,
    `linea_enlazada`) mandan sobre «añadir». Reaprobar una añadida es
    `ya_registrado`; otra línea del mismo recurso, día y código choca con
    las dos. «Añadir» solo viaja por HTTP síncrono, como pisar.
    **Parte compartido con `porcentajes` (v5)**: su `dedicacion-transfer`
    (F-037) también da de alta y escribe en los partes de obra de Sigrid.
    Toda alta de sv5 pasa por `_crear_parte` con el **alta protegida**,
    texto y parámetros idénticos a los suyos (`stmts_crear_parte`): `con`
    + `hmo` en una transacción; la cabecera solo entra si el código está
    libre en la empresa y el periodo no tiene ya un parte En registro
    (`NOT EXISTS` con `UPDLOCK, HOLDLOCK` fuera de `MAX(ide)`), y el `hmo`
    solo si ese `con` no lo tiene. Después sv5 relee el periodo y usa el
    parte En registro que haya, suyo o del otro servicio (`creado` solo si
    es suyo); si no hay, un reintento con el siguiente código y, si
    tampoco, error sin insertar líneas. `porcentajes` tiene **copia
    literal** de `estado_parte.py` y `cuenta_analitica.py` (su test de
    copias los compara byte a byte): cambiarlos, o cambiar el alta, obliga
    a **avisar a `porcentajes` en el mismo trabajo**. No entra en la lista
    cerrada de duplicación de `CLAUDE.md`: es una dependencia entre
    repositorios, documentada aquí y en `azure-apps/partes.md`.
17. **Lectura fila a fila y lectura dudosa (F-051, sv2 lee, sv3 juzga)**:
    el prompt `parte_trabajo_es` ordena asignar cada cifra a la fila en
    cuya franja está escrita (por su «Nº» y su DNI/nombre impresos, nunca a
    la más cercana ni a la de arriba), celda vacía = `null`, sin mover
    cifras entre filas, y avisa de los escaneos girados y de las tablas con
    pocas cifras sueltas (fin de semana), donde el modelo las desplazaba.
    Cada fila trae además la **autocomprobación** `numero_linea_horas` (el
    «Nº» leído partiendo de la cifra), declarada en el JSON Schema antes de
    las horas. sv3 marca la **lectura dudosa** (`review_required`, WARNING
    con motivo y filas, sin nombres ni DNIs) por dos motivos, puros sobre
    el payload: `autocomprobacion_fila` (fila con horas y
    `numero_linea_horas` ≠ `numero_linea`; sin el campo no salta) y
    `tabla_dispersa` (alguna fila con horas y alguna con trabajador sin
    horas ni incidencia), esta con el interruptor `REVISAR_TABLA_DISPERSA`
    (encendido por defecto; medido el 2026-10-19: habría marcado 8 de 108
    partes laborables y 9 de 17 de fin de semana). El campo viaja en
    `raw_extraction_json` (sin columna). Solo afecta a ingestas nuevas.
18. **Parte sin obra o sin fecha (F-054, sv3)**: sv3 manda a revisión
    (`review_required`) todo parte sin obra casada (`obra.ide` nulo: `none`
    y los sin casar de F-023) o sin fecha (`fecha_int` nulo o ≤ 0), con un
    WARNING `sin_obra` / `sin_fecha` sin nombres. La bandera no bloquea la
    aprobación ni la baja nadie al poner obra o fecha en el portal. Solo
    ingestas nuevas; lo guardado antes no se toca (el humano descartó la M2
    de F-054 el 2026-10-23: los partes sin obra se corrigen en el portal).
19. **Página escaneada como imagen derecha (F-059, sv2)**: OpenAI, con el
    PDF como `input_file`, no aplica el `/Rotate` de la página y lee de lado
    el JPEG que el escáner guarda girado (cabecera vacía 12/12 en el banco).
    Si el PDF es una **página escaneada** (una página cuyo contenido es solo
    `q cm Do Q` de un JPEG `DCTDecode` de 8 bits en RGB o grises, a página
    completa, sin giro en la matriz), sv2 le manda en su lugar esa imagen
    girada en sentido horario los grados del `/Rotate`, como la enseña un
    visor (JPEG RGB calidad 90, sin EXIF; `infrastructure/document/
    pagina_pdf_imagen.py`, puerto en `domain/ports/conversor_pagina.py`).
    Lo que no es página escaneada va como PDF (`no_aplica`, INFO con el
    motivo cerrado) y si la conversión lanza, también (`error`, WARNING con
    el tipo y el sha256 corto, sin nombre de fichero). Interruptor
    `PAGINA_COMO_IMAGEN` (encendido por defecto) y lista
    `PAGINA_COMO_IMAGEN_PROVEEDORES` (`openai` por defecto; un nombre
    desconocido no arranca); OpenAI manda `detail` = `OPENAI_IMAGE_DETAIL`
    (`high`) en toda `input_image`, fotos del móvil incluidas. El original
    no cambia: sv1 lo guarda tal cual, `meta.source_*` (y la deduplicación
    de sv3 por sha256) siguen siendo suyos, y `meta.adjunto_ia` (en
    `raw_extraction_json`, sin columna) dice qué se mandó: `conversion`
    (`convertida` / `no_aplica` / `error` / `apagada`), `motivo`, tipo y
    tamaño, y giro y medidas si se convirtió.
20. **Relectura de la cabecera y prompt de cabecera (F-058, sv2)**: si la
    lectura primaria (`IA_PROVIDER`, hoy OpenAI) trae trabajadores y su
    cabecera sale **vacía** (sin obra ni fecha) o su **obra no existe en
    Sigrid**, sv2 relee el mismo documento **una vez** con
    `RELECTURA_CABECERA_PROVIDER` (`gemini` por defecto, con su modelo), el
    mismo prompt, esquema y catálogo auxhor; el adjunto sigue la regla de
    F-059 con ese proveedor (hoy Gemini recibe el PDF). Si la releída es
    útil (con cabecera vacía: trae obra o fecha; con obra inexistente: trae
    una obra que existe y no es la misma clave), se toma su **cabecera
    entera** y firma y empleados siguen siendo los de la primaria; si no, o
    si la relectura falla, queda la primaria (F-054 la manda a revisión).
    La existencia de la obra se pregunta **en el momento** a sigrid-api
    (`SigridLookupClient.existe_obra`, sin caché, como mucho dos consultas
    por página: la obra leída y la releída) por la clave (sin acentos,
    mayúsculas, sin espacios ni guiones y sin ceros a la izquierda si es
    numérica), de cualquier empresa y también de baja; no casa la obra (eso
    sigue en sv3). Desde F-063 es un `SELECT DISTINCT con.cod … WHERE
    con.cod LIKE ?` parametrizado, sin funciones sobre `con.cod` (un
    recorrido sin funciones por fila, ~0,1 s; con el `%` inicial no es una
    búsqueda por índice), con el patrón `%c1%c2%…%` de la clave (cada
    carácter con sus variantes de mayúscula y acento) como único parámetro;
    trae candidatos distintos y el resultado exacto lo da sv2 con la misma
    `clave_obra` (`domain/models/clave_obra.py`) sobre cada uno. Tope
    `OBRA_EXISTE_TIMEOUT_S` (5 s); un fallo, `truncated` o el tope superado
    son «no se sabe»: no se relee por obra y la extracción sigue. Cada
    consulta deja un INFO `[obra-sigrid]` con `document_id`, resultado y ms
    (para medir los tiempos en Log Analytics), sin el código. Traza solo
    cuando se relee:
    `meta.relectura_cabecera` (`motivo` `cabecera_vacia` |
    `obra_inexistente`, `provider`, `model`, `resultado` `aplicada` |
    `vacia` | `no_casa` | `error`, `error_tipo`, `consulta_obra_ms`) y
    `debug.relectura_cabecera` (la cabecera primaria y el `debug` de la
    relectura), en `raw_extraction_json` sin columna; `meta.provider` y
    `meta.model` siguen siendo los de la primaria. Interruptor
    `RELECTURA_CABECERA` (encendido); si el proveedor de relectura es el
    primario, no está habilitado o no tiene clave, sv2 arranca igual y lo
    avisa en el log de cableado; `/health` enseña `relectura_cabecera`.
    Además, el punto 1 del prompt `parte_trabajo_es` avisa de que toda
    página tiene una cabecera encima de la tabla «PERSONAL» de la que salen
    la obra, el día, el mes y el año, el membrete y el resto, que se busque
    aunque el escaneo salga desplazado y que nunca se invente un valor.
21. **Franquicia de extras (F-056, sv5 lee y escribe, sv4 decide)**:
    algunos trabajadores solo cobran como extra lo que pasa de X horas en
    el mes de nómina (16 -> 15, etiquetado por el mes del 15). X es el
    **campo extendido de recurso** «Franquicia Horas» que rellena
    Administración en Sigrid: la definición en `defext` (tip 33, `cod` `10`,
    `camtip` 1 = número entero) y el valor en `conext.valn` del `res.ide`
    del recurso (`conide` = `con.ide` = `res.ide`). Su `cod` lo da
    `FRANQUICIA_CAMPO_EXT` de sv5 (vacío = `apagada`: no se lee nada) y SOLO
    sv5 lo lee. Primero comprueba que hay exactamente una definición de tip
    33 con ese `cod` y que es entera (si no, `no_disponible` con WARNING;
    sv5 arranca y registra igual); los valores se leen siempre filtrando
    por tip 33 (el `cod` `10` de tip 42 es otro campo y nunca se lee) y por
    el `res.ide` de la línea, el que sv3 eligió con la empresa de la obra,
    **nunca por DNI**: una persona con recursos en dos empresas tiene una X
    en cada uno y cuenta la del recurso de la obra. Sin fila, NULL o 0 es
    `inactiva` (X = 0); de 1 a 200 h, `activa`; negativo, más de 200 o más
    de una fila, `invalida`. «No se sabe» nunca es X = 0: no se escribe. Con E = las horas `HE%` del recurso en el periodo (todas
    las obras y partes, sin la propia línea), el ajuste es
    `A = -min(E, X)` si E > 0 (si no, 0): una línea `hmores` de extra con
    `can = A` el **día de ajuste** (último del periodo con jornada > 0,
    F-015, con el calendario del trabajador), en la obra de más horas de
    ese día entre las líneas del recurso del ajuste, synckey `partes:franquicia:<id>` y `tex` sin cifras.
    Recalcular es un `UPDATE` de `can`/`tot`; nunca hay `DELETE` ni se
    escribe en `res`, `defext` ni `conext`. La línea de ajuste no choca con las demás (pisado y
    reajuste la ignoran). En sv4, el preflight de aprobar pide a sv5 la
    franquicia de la selección (`/api/franquicia/recursos`, una llamada) y
    `comprobar` por candidato, y trae un bloque `franquicias` consultivo.
    El humano decide en el modal (`ajustar`, `no_ajustar`, `recalcular`,
    `mantener`; viaja con `ejecutar`/`encolar` y se guarda ANTES que las
    líneas) o desde la vista de trabajador (`POST /api/franquicia/decidir`,
    solo `ajustar`/`recalcular`). Aplicar
    (`POST /api/franquicia/{id}/aplicar`) llama a sv5 `ejecutar` bajo el
    lock del registro, con 409 si quedan líneas del trabajador en cola. Es
    seguro de repetir (idempotente por la synckey) y la fila de
    `franquicia_ajuste` queda `aplicado` (con E, A y la X que usó sv5) o
    `error`. Quién decide y quién aplica sale de `_actor` (F-017), y queda
    fuera de `undo_log`.
22. **Sincronizar con Sigrid (F-052, sv5 lee, sv4 compara y concilia hacia
    el portal)**: desde una obra (`obr-`) o una persona (`rec-`, F-050), el
    botón «Sincronizar con Sigrid» compara el periodo visible con Sigrid
    (`POST /api/sincronizar`; el GET de la vista no llama a sv5). sv5 lee
    (`/api/sincronizar/leer`) y etiqueta cada línea por su synckey
    (`partes`, `ciz`, `franquicia`, `ajena`, `manual`); sv4 casa por synckey
    (respaldo de F-024 por `sigrid_hmores_ide`) y clasifica cada línea en
    una de 12 clases (`application/services/sincronizacion.py`); la clase de
    hora de Sigrid es extra por la regla de la semántica 3 (`clase_hora`:
    prefijo `HE` sin los excluidos; `auxhor.ext` no sirve). El resultado es efímero, con una firma por ítem. Un
    `registrado` que no está en Sigrid se confirma con F-024 y pasa a
    `borrado_sigrid`, salvo en **modo seco** (`SINCRONIZAR_SECO`, `true` por
    defecto), que solo informa. Las acciones (`POST /api/sincronizar/
    aplicar`, ≤ `SINCRONIZAR_MAX_ITEMS_ACCION`) validan el ámbito como F-022,
    **vuelven a sincronizar** y aplican solo los ítems con la misma clase y
    firma: `marcar_registrada` y `traer_de_sigrid` (escrituras nuevas, CAS,
    `sigrid_motivo` «Sincronizado con Sigrid: …» y actor de `_actor`; traer
    pide UN recálculo compartido con motivo `sincronizar`), y `a_papelera`,
    `reaprobar` (el modal de aprobar) y `restaurar` por sus rutas de siempre.
    No dependen del modo seco. Ninguna escribe en Sigrid; en Sigrid no se
    borra (la escritura hacia el ERP será otra feature).
23. **Festivos de cada trabajador desde Sesame (F-032, F-077; sv3 escribe,
    sv4 lee)**: con `SESAME_BASE_URL` y `SESAME_TOKEN` configurados, sv3 pide
    a la **API oficial de Sesame HR** (sin pasarela desde F-077: índice
    DNI → empleado en memoria, `FestivosSesameHr`) los festivos de cada DNI
    del parte al ingerirlo (los años de su semana ISO,
    `refresco_festivos.py`, ANTES de `save_parte`) y los guarda en la tabla
    **`festivos_trabajador`** (una fila por DNI normalizado × año:
    `festivos_json` `{fecha: nombre}`, `n_festivos`, `leido_en_utc`; índice
    único `ux_festivos_trabajador_dni_ano`). Un DNI ausente del índice de
    empleados deja al trabajador sin fila; un fallo del índice abre un corte
    de 60 s sin llamadas. Si Sesame falla o da menos de `SESAME_FESTIVOS_MINIMOS`, se
    conserva la fila que hubiera; si no hay ninguna, el parte va a revisión.
    Leer es la misma cascada en los dos servicios (`festivos_guardados.py`,
    gemelo de la lista cerrada): la fila del DNI manda (fuente `sesame`); sin
    fila o sin DNI, cada servicio usa su respaldo de siempre (sv3, el JSON
    `calendario_laboral.json`; sv4, la librería `holidays`). sv3 calcula con
    `TablaCalendarioLaboral` (caché ≤ 60 s que el refresco invalida, así la
    pasada de esa ingesta reparte ya con la fila nueva; las líneas
    congeladas no se recalculan y un día mixto con `REPARTO_REAJUSTE` queda
    propuesto en `reparto_pendiente`). sv4 NO llama a Sesame (F-077: ni
    cliente ni jornada del contrato): con `FESTIVOS_SESAME_ENABLED=true` lee
    la tabla entera, cacheada ≤ 60 s. **Fin del
    bloqueo `[SIN-SESAME]`** (DA17 = B): sin fila, sv4 solo avisa («Sin
    calendario de Sesame») en la vista de trabajador, en la de obra, en
    «+ Nuevo» y en el preflight (`aviso_sesame` del grupo). Ya no hay
    `sesame_bloqueo`, ni override `forzar_sin_sesame`, ni líneas nuevas
    marcadas; las que ya llevaban `[SIN-SESAME]` conservan texto y badge. La
    **rejilla de obra** marca el festivo en cada celda con el calendario del
    DNI de su fila (`get_obra(holiday_name_de=…)`); la cabecera solo marca
    fin de semana y fecha futura. El día de ajuste de la franquicia (F-056)
    se calcula con el calendario resuelto aunque no sea fiable.
24. **Obras agrupadas (F-072; postventa y VAR como entradas)**: la obra de
    postventa (`POSTVENTA_OBRA_COD`, p. ej. `POSTV2`) y la de obras varias
    (`VAR_OBRA_COD`, p. ej. `VAR`) agrupan obras: cada **entrada** es la
    obra agrupada más UNA partida hoja activa suya, y se trata como una
    obra. Postventa de la obra X: la hoja cuyo código normalizado es el de X
    entero o X seguido solo de letras, la más corta (`0578` → `0578B`;
    `0656` no casa con `656`). VAR: las hojas activas con número inicial
    ≥ `VAR_PARTIDA_DESDE`. Las reglas viven en el gemelo
    `application/services/obras_agrupadas.py` (byte-idéntico en sv2–sv5,
    lista cerrada de `CLAUDE.md`; equivalencia con porcentajes en
    `tests/test_f072_equivalencia_porcentajes.py`). Todo vacío = apagado.
    - **sv2** lee el «Nº OBRA» tal cual. Si `leer_forma` ve una marca
      (`V-29`, `post 578`, `VAR`, separadores `-./` y espacios), no
      consulta la obra en Sigrid.
    - **sv3** casa la forma SOLO desde `obra_numero_leido`. Un código real
      no agrupado gana con WARNING `marca_colisiona` (`150702-V`).
      `ResolutorEntradas` da la entrada o un motivo de `obra_match_method`
      (`var_fuera_universo`, `postventa_obra_no_casa`,
      `agrupada_sin_entrada`…) y el parte va a revisión sin obra.
      `save_parte` escribe en cada línea la partida y la **marca**, que es
      `partida_match_method` = `postventa` | `var`: sin columnas nuevas. La
      conciliación no toca las líneas con marca. Deja en `sin` las de una
      obra agrupada que no la tengan.
    - **sv4** agrupa por `agr-<obra_ide>-<partida_ide>` y rotula
      `Postv-<partida>` / `VAR-<partida>`. `CatalogoEntradas` ofrece las
      entradas en `/api/sigrid/obras`, sin las agrupadas. Una obra agrupada
      sin entrada da 422. La partida de una entrada es fija (409). Reajuste
      y franquicia mandan la marca de la línea base.
    - **sv5** lee el presupuesto una vez por petición y omite con
      `partida_agrupada: …` lo que no es una entrada válida (también en
      modo pruebas, por la obra pedida). En una obra agrupada solo choca la
      misma partida (`choques(…, por_partida=True)`). La vista `agr-` no
      se sincroniza.

25. **Entrada de partes robusta (F-092; sv3 casa y archiva, sv2 manda)**:
    - **Partida leída que no casa (sv3)**: `_match_codigo_leido`
      (`partida_conciliador.py`) busca en dos pasos, el segundo solo si el
      primero no vio NINGÚN candidato (uno ambiguo para ahí y la línea
      queda `sin`): (1) `literal`, igualdad de `norm_cod` o prefijo único,
      como siempre; (2) `forma`, lo mismo con `forma_partida` en los dos
      lados (mayúsculas, `C|` → `CI`, un primer grupo `C` + `I`/`L`/`1`/`J`/`T`
      pasa a `CI`, ceros a la izquierda fuera también en grupos mixtos:
      «CT. 1. 8», «Cl.01.08» y «CI1.9» casan con `CI.1.8` y `CI.1.9`).
      `C1` es siempre `CI` mal leído y cada grupo detrás son dos dígitos con
      el 0 a veces omitido: «C1.8» vale lo mismo que `CI.8` y `CI.08`, nunca
      `CI.1.8`; sin esa hoja, la línea queda `sin` (D1, corregida por el
      humano el 2026-12-12). El paso 2 deja un log INFO `casada por forma`.
      `norm_cod` y `clave_partida` (F-080, F-089) no cambian. Una línea
      **congelada** (`esta_congelado`: parte aprobado o `encolado`,
      `registrado`, `dedicacion`; `fetch_registros_para_partida` trae
      `congelada` y `partida_ide`) solo acepta del paso 2 la
      partida que ya tiene: una registrada y `sin` sigue `sin`. Desde
      F-095 (D3 a) `casar` ni siquiera la mira: ver semántica 26.
    - **Fotos (sv1 → sv2 → sv3)**: un `.jpg`, `.jpeg` o `.png` entra como un
      PDF aunque el correo lo declare `application/octet-stream`. sv1 no
      cambia (reenvía el tipo declarado). sv2 elige el MIME con
      `mime_de_imagen` (`extract_parte_pipeline.py`): el declarado si es
      `image/jpeg`, `image/png` o `image/webp`; si no, el de la extensión;
      si no, `image/jpeg`; nunca otro, y sin `mimetypes`. Un PDF con
      `application/octet-stream` y nombre `.pdf` sigue yendo como PDF.
      `meta.source_mime_type` lleva el MIME enviado; el mensaje de
      `q-persistencia`, el de siempre. sv3 archiva la foto con su extensión
      (`foto.png`, no `foto.png.pdf`) y su Content-Type
      (`sharepoint_parte_storage.py`); el resto, como `.pdf`. La cadena la
      prueban tres tests con la misma fixture (`tests/fixtures/f092_fotos.json`).
      Fuera: `.heic`, imágenes incrustadas en el cuerpo y el giro de fotos.
    - **Parte sin PDF**: si SharePoint falla, sv3 guarda el parte sin URL
      (como siempre) y la alerta `partes-sv3-sin-pdf` avisa; nadie lo
      recupera ni lo reintenta (D4).

26. **Casado de partida por categoría y congeladas (F-095; sv3 y sv4)**:
    - **Desempate por oficio**: `match_partida` (`partida_matcher.py`, gemelo
      byte a byte en sv3 y sv4) ordena las hojas candidatas por la clave
      (puntuación, rol exacto, **oficio**, puntuación de rol, aciertos de
      nombre). «Oficio» vale 1 si un token de la categoría que no es un rango
      genérico (`GENERICOS`: oficial, peón, ayudante, operario, comparados con
      `_token_en`) casa con el rol de la hoja: «OFIC.1ª GRUISTA» casa con
      GRUISTA y no con OFICIAL, se escriban los códigos `CI.1.x` o `CI.01.x`.
      Solo decide entre hojas ya empatadas: no crea casados ni cambia la
      puntuación ni el método. No hay lista de equivalentes de oficio: no se
      midió ningún caso (F-095).
    - **Congeladas**: la conciliación de partidas de sv3 (`casar`) deja fuera
      las líneas congeladas (`congelada` de `fetch_registros_para_partida`)
      en todos los pasos —código leído, categoría y obra agrupada—, igual
      que las `manual`: ya viajaron a Sigrid con su partida. Juntar líneas
      (F-080, F-089) no pasa `congelada` y sigue igual.

## Acceso a datos y sistemas externos

- **sigrid-api** (Function App): ÚNICA vía a Sigrid; la instancia admite
  hasta **500.000 filas** por petición (`MAX_ALLOWED_ROWS`) y el balanceador
  corta a los 230 s. Lecturas contra `ruesma_rep` o `ruesma`; la ESCRITURA
  (solo sv5) siempre contra `ruesma`. sv2 lee el catálogo `auxhor` y, desde
  F-058, consulta en el momento si existe la obra leída (una `sql/read`
  parametrizada por página que la necesite, tope `OBRA_EXISTE_TIMEOUT_S`).
- **Límite de filas de las lecturas (F-038)**: sv3 y sv4 paginan los
  listados a 5.000 filas (`PAGINA_FILAS`, pedidas con `max_rows` 5.001);
  toda otra lectura de sv2, sv3, sv4 y sv5 pide `SIGRID_API_MAX_ROWS`
  (opcional, **500.000** por defecto, 1–500.000; fuera de rango el servicio
  no arranca). `truncated: true` es **siempre error**: nunca se decide con
  filas parciales (en sv2 el catálogo `auxhor` cae a la caché o vacío con
  WARNING y la extracción sigue). `SIGRID_API_TIMEOUT_S` tiene que estar en
  (0, 200] (sv5 suma 30 s al plazo HTTP: ≤ 230 s). La lista cerrada de
  lectores la vigila `tests/test_f038_lectores_sigrid.py`.
- **PostgreSQL** `psql-albaranes-rs9k2` (servidor COMPARTIDO con otros
  proyectos): solo la base `partes`; nada a nivel de servidor.
- **Sesame HR** (SaaS, API pública por HTTPS, F-077): SOLO sv3, con token
  Bearer (`SESAME_TOKEN`, secreto `SESAME-TOKEN` del Key Vault) y solo
  `GET`: `/core/v3/employees` (índice DNI → empleado) y
  `/schedule/v1/holidays` al ingerir; la herramienta de contraste, también
  `/schedule/v1/holiday-calendar`. sv4 no llama a Sesame. Sin
  `SESAME_BASE_URL`/`SESAME_TOKEN`, sv3 arranca con la integración apagada
  (log `[sesame][wiring] DESACTIVADO`); sv4, sin `FESTIVOS_SESAME_ENABLED`.
  partes ya no depende de la pasarela `sesame-api` (nunca desplegada).
- **Microsoft Graph**: buzón (sv1) y SharePoint (sv3).
- **Google Gemini** (sv2): extracción estructurada; hoy el primario es
  OpenAI (`IA_PROVIDER=openai`) y Gemini relee la cabecera cuando sale
  vacía o su obra no existe (F-058, `RELECTURA_CABECERA_PROVIDER`).
- Desde local se apunta a los backends reales (ver `partes-proyecto.md`
  §9): escritura en Sigrid SOLO en modo pruebas (obra 0404, `PRUEBA-IA`).
- Los unit tests NO tocan ninguno de estos sistemas: mocks, fixtures y
  SQLite en memoria donde haga falta.

## Infra y despliegue

`infra/` (PowerShell 5.1; encoding: sin BOM, `00_vars` LF y el resto CRLF).
Recursos propios en `rg-partes-dev`; reutiliza el ACR `acralbaranesdev` y
el PostgreSQL de albaranes. El código va horneado en la imagen: cambiar
código exige `redeploy_partes.ps1 -Solo svX` (orden seguro
**sv2 → sv3 → sv5 → sv4 → sv1**); reiniciar no basta. Secretos en Key
Vault `kv-partes-pt7m3` vía managed identity (`keyvaultref`); `.env` no
viaja nunca. Los identificadores reales (suscripción, tenant) viven en
`infra/*.local.ps1`, sin versionar; los scripts versionados van redactados.
Sesame se enciende (y con `-Quitar` se apaga) en sv3 y sv4 en un solo paso
con `infra/add_sesame_partes.ps1` (F-032, F-077), tras el contraste previo.

Secretos (F-092): `infra/add_secrets_partes.ps1` pide cada valor por consola
(`-Solo GRAPH-KEY` pide solo ese), lo valida con `Test-FormaSecreto`
(`infra/lib_secretos_partes.ps1`: `GRAPH-KEY` es un JSON, o su base64, con
`tenant_id`, `client_id` y `client_secret` entre comillas dobles; el resto,
sin blancos ni comillas alrededor), lo sube por la API REST del Key Vault
(ni por la línea de comandos ni por disco), lo relee y, si no coincide,
vuelve a subir el anterior. `-SoloValidar` valida sin subir. Nunca imprime
un valor ni reinicia nada: recuerda que las apps toman el valor nuevo al
reiniciar su revisión.

Avisos (F-092): `infra/alertas_partes.json` (plantilla ARM) declara el grupo
de acción `ag-partes-avisos` y tres reglas de Azure Monitor sobre los logs
de `log-partes-dev`, evaluadas cada 5 min: `partes-sv1-reinicios` (3 o más
arranques de sv1 en 30 min), `partes-sv1-ciclos-fallidos` (5 o más «error en
run_once» en 15 min) y `partes-sv3-sin-pdf` (un «SharePoint fallo (se guarda
sin URL)» de sv3 en 15 min). Los textos los vigila
`tests/test_f092_infra_alertas.py` contra el código que los emite. Las
despliega `infra/add_alertas_partes.ps1`: simula (`what-if`) por defecto,
crea con `-Aplicar` y borra con `-Quitar`; los destinatarios llegan por
`-Correos` o por `$ALERTA_CORREOS` de la copia local, nunca versionados.
No cubren un sv1 colgado en silencio (no hay latido).

## Herramientas de consola

Scripts sueltos en la raíz de su servicio, para lanzar A MANO desde una
terminal: no forman parte de ningún pipeline ni los llama el portal. Cada
uno explica su uso en el docstring de cabecera; aquí solo consta que
existen y para qué sirven.

- `services/partes-transfer/prueba_escritura_sigrid.py` — prueba de
  ESCRITURA de partes en Sigrid por fases, siempre contra la obra de
  pruebas 0404 y con marca `PRUEBA-IA`; dry-run salvo `--ejecutar`.
- `services/partes-transfer/comprobar_asiento_analitico.py` (F-031) —
  SOLO LECTURA (`/api/sql/read`): lista los partes de una obra y mes con
  su estado, líneas y líneas nuestras, y para cada Imputado compara el
  Debe de su asiento por cuenta con sus líneas (`cuadra`, `descuadre`,
  `sin_asiento`, `varios_asientos`). Sin nombres ni contrapartidas.
- `services/partes-persistencia/medir_casado_recursos.py` (F-036) — SOLO
  LECTURA (`/api/sql/read` y SELECT en `partes` en transacción READ ONLY):
  antes de desplegar F-036, recursos persona de alta por empresa (sin DNI,
  DNI solo por ficha, `res.cif` distinto de la ficha, `MO/` que no son
  persona) y, por línea activa, qué hará el conciliador con su recurso y
  qué daría el casado nuevo. Markdown y CSV en
  `services/partes-persistencia/logs/` (ignorada por git), sin nombres ni
  DNIs. F-040 añade la columna `sin_dni_sin_ficha` y la categoría por
  línea `propone_sin_dni` (se ejecuta desde la rama antes de desplegar).
- `services/partes-front/limpiar_partes_vacios.py` (F-061) — los partes
  ACTIVOS que ya estaban vacíos antes de F-061 reciben la misma regla. Sin
  argumentos SOLO LEE (transacción READ ONLY en `partes`) y deja un
  Markdown y un CSV en `services/partes-front/logs/`, sin nombres ni DNIs:
  por parte, categoría (`todas_en_papelera`, `sin_filas_leidos`,
  `sin_filas_nada_leido`, `sin_filas_manual`), acción prevista (`borrar`
  sin filas, `retirar` con filas) y motivo de exclusión (aprobado, línea
  que vive fuera o en vuelo, PT26/00373, 00375 y 00376). Con `--ejecutar
  --esperados N` (N = candidatos del informe; si no coincide, código 2 sin
  escribir) aplica la regla bajo bloqueo y con la marca
  `sin-lineas · F-061-limpieza`. Lo lanza el humano; sin `SessionFactory`.
- `services/partes-persistencia/contrastar_festivos_sesame.py` (F-032,
  F-077) — contraste previo al encendido, SOLO LECTURA: compara cada
  calendario de Sesame HR (`GET /schedule/v1/holiday-calendar`, una vez;
  URL `https://` de `--base-url` o `SESAME_BASE_URL`, token de
  `SESAME_TOKEN` o pedido por consola sin eco) con el JSON de
  respaldo de sv3, de lunes a viernes, y marca `INCOMPLETO` (menos de
  `--festivos-minimos`) y `FALTAN DEL RESPALDO` (la puerta: con eso no se
  enciende). Con `--impacto` cuenta, sobre los partes activos (`READ ONLY`),
  las líneas de un día o semana ISO que cambiaría (`libre`, `reajustable`,
  `dura`, días mixtos). Markdown sin DNIs y CSV (BOM, `;`) en `logs/`; si
  falla la configuración o el listado, sale ≠ 0 sin escribir.

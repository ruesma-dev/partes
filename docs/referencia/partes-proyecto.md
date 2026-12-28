<!-- docs/referencia/partes-proyecto.md -->
# PARTES DE TRABAJO — Documento maestro del proyecto

> Origen: redactado por el humano (pgris) en la raíz del monorepo · Fecha
> del documento: 2026-08-13.
> Incorporado a `docs/referencia/` el 2026-08-13.
> Llegó ya en Markdown: no requirió conversión con `markitdown`.

> **Redactado.** Se ha sustituido por un marcador la IP del SQL Server de
> Sigrid (`<ip-vpn-sigrid>`). El detalle está fuera del repositorio
> (infra local).

> **Corregido el 2026-08-18 por F-010**: §5 (esquema real de la base
> `partes`). La versión anterior describía tres tablas y listaba en
> `parte_registros` columnas que nunca existieron (`approved*`,
> `is_active`, `page_number`, `created_at_utc`, `created_by`,
> `nombre_norm`), un índice en `fecha_int` que no existe y `confianza_pct`
> en `parte_documents` (la que hay es `firma_confianza_pct`). Se corrige
> en el sitio, contra `information_schema` de la base real.

> **Actualizado el 2026-10-01 por F-023**: §4.6 (casado por empresa y
> alta), §5.1 (columnas de empresa del parte) y §6.6 (`SIGRID_EMPRESA`
> deja de usarse; tabla de alias del membrete).

> **Actualizado el 2026-10-05 por F-030**: §4.6 y §7 (DNI canónico y
> «ficha de recurso» de quien no tiene ficha de empleado).

> Sistema completo de captura, revisión y registro en Sigrid de los partes
> diarios de trabajo de Construcciones Ruesma. Julio 2026.
> Estado: **desplegado en Azure y operativo** (sv1–sv4 en producción de
> pruebas; sv5 recién dado de alta, escribiendo en modo normal).

---

## 1. Qué hace el sistema

Los encargados de obra envían por **correo** (a `partes@ruesma.es`) los
partes diarios en papel escaneado/foto (PDF). El sistema:

1. **Captura** el correo y su adjunto (sv1).
2. **Extrae con IA** las líneas del parte: trabajador, día, horas
   ordinarias/extra, incidencias, partida de imputación, firmas (sv2).
3. **Concilia contra Sigrid** (el ERP): casa obra, trabajador (por DNI),
   partida y tipo de hora; calcula las horas extra por exceso de jornada;
   guarda todo en PostgreSQL y archiva el PDF en SharePoint (sv3).
4. **Portal de revisión** para Administración: ver, corregir, completar,
   crear partes manualmente y aprobar (sv4).
5. **Registra en Sigrid** las líneas aprobadas, creando/actualizando los
   partes mensuales de mano de obra del ERP (sv5).

Además del flujo por correo, el portal permite **crear partes a mano**
(trabajador + obra + días + horas/incidencia) con el mismo destino final.

---

## 2. Arquitectura de microservicios

Cinco microservicios (cada uno = un proyecto PyCharm = un Container App),
arquitectura hexagonal (Ports & Adapters), pipeline + steps con objeto de
contexto, Pydantic v2, Python 3.12.

```
correo partes@ruesma.es
      │ (Microsoft Graph)
      ▼
┌───────────────┐   q-extraccion    ┌────────────────┐
│ sv1 · email   │ ────────────────▶ │ sv2 · extracción│  (IA: Gemini)
│ ca-sv1-poller │   (Azure Queue)   │ ca-sv2-extraccion│
└───────────────┘                   └────────┬───────┘
                                             │ q-persistencia ◀── sv4 (F-042:
                                             ▼        «recalcular» al cambiar la fecha)
                                    ┌────────────────────┐
                                    │ sv3 · persistencia │──▶ PostgreSQL `partes`
                                    │ ca-sv3-persistencia│──▶ SharePoint (PDF)
                                    └────────┬───────────┘──▶ sigrid-api (lecturas)
                                             │
                                             ▼
┌─────────────────────────┐  HTTP   ┌────────────────────┐
│ sv4 · portal revisión   │ ──────▶ │ sv5 · transfer     │──▶ sigrid-api (ESCRITURA)
│ ca-sv4-front (Easy Auth)│ interno │ ca-sv5-transfer    │      └▶ Sigrid (SQL Server)
└─────────────────────────┘         └────────────────────┘
```

| Servicio | Proyecto PyCharm | Rol | Réplicas |
|---|---|---|---|
| sv1 | `partes-email` | Poller/webhook del buzón; encola PDFs | 1/1 (productor) |
| sv2 | `partes-api` | Worker de extracción con IA (Gemini) | KEDA 0–N (cola) |
| sv3 | `partes-persistencia` | Worker de conciliación y persistencia | KEDA 0–N (cola) |
| sv4 | `partes-front` | Portal FastAPI + Jinja2 (Easy Auth Entra) | 1 |
| sv5 | `partes-transfer` | Registro en Sigrid (escritura) | **1/1 fijo** |

Comunicación: sv1→sv2→sv3 por **colas de Azure Storage** (patrón
at-least-once, KEDA despierta a los workers); sv4→sv3 también por
`q-persistencia` desde F-042 (mensaje «recalcular» al guardar o deshacer la
fecha de un parte); sv4→sv5 por **HTTP síncrono
interno** (necesario para confirmar conflictos en el mismo modal);
sv3/sv5→Sigrid a través de **sigrid-api** (Function App pasarela al SQL
Server on-premises por VPN). sv5 es el ÚNICO con credencial de escritura.

---

## 3. Flujo funcional detallado

### 3.1 Captura (sv1)
Vigila el buzón `partes@ruesma.es` vía Microsoft Graph. Por cada correo
con PDF: guarda el adjunto, registra metadatos (remitente, asunto, fecha)
y encola un mensaje en `q-extraccion`.

### 3.2 Extracción IA (sv2)
Worker KEDA. Lee el PDF y llama a **Gemini** con prompt YAML + esquema
estructurado. Extrae: obra (número y nombre leídos), encargado y jefe de
obra, firmas (encargado / jefe de obra / administración), y por línea:
trabajador (nombre y **DNI** si figura), categoría, día, horas ordinarias
y extra, incidencias (V/B/AT/FJ/F/H/M), partida de imputación y texto.
Publica el sobre en `q-persistencia` con confianza por campo.

### 3.3 Conciliación y persistencia (sv3)
Worker KEDA con los **matchers** contra los maestros de Sigrid (leídos
por sigrid-api, cacheados en el wiring):

- **Obra**: código exacto > nombre por similitud.
- **Trabajador** (F-036): DNI exacto > alias > nombre por similitud
  (umbral 0.55) contra los **recursos persona** (`res.cla = 1`) de alta de
  la empresa del parte, con **alias aprendidos** (tabla `empleado_alias`)
  que Administración confirma desde el portal (vista Conciliar). Se guarda
  la ficha `emp` enlazada al recurso elegido o, si no tiene, el recurso.
  F-040: un recurso **sin DNI** (ni en su ficha ni en `res.cif`) también
  compite por nombre, pero si gana solo se **propone** en Conciliar
  (`nombre_sin_dni`); su alias aprendido sí casa.
- **Recurso**: el conciliador confirma el recurso elegido por el casado
  (`recurso_ide`), que es lo que luego necesita la escritura.
- **Partida**: contra el presupuesto de la obra (`obrparpar`), guardando
  capítulo (CD/CI/…), método y score.
- **Tipo de hora**: contra `auxhor` (HLOF ordinaria, HEOF extra, CI*
  incidencias…), con precios coste/nómina y `candef` (jornada por defecto
  del recurso, `reshor`).
- **Cómputo de extras**: si un día trae más horas ordinarias que la
  jornada (`candef`, u 8 h si no es válida), divide la línea: jornada
  como ordinarias + exceso como **extra automática** (`extra_auto`,
  conservando `horas_orig`); admite ajustes negativos. Desde F-045 la
  jornada se **reparte en proporción** entre las obras y líneas del día
  (mayor resto, a medias horas), no al último parte en llegar. Base y extra
  automática se congelan juntas para el recálculo (F-037): si una ya está
  en Sigrid, la pareja no se vuelve a partir. Desde F-042 se repite
  también cuando sv4 cambia (o deshace) la fecha de un parte; desde F-043
  sv3 marca en el documento el recálculo pedido que ha terminado. Desde
  F-048 las **extras leídas** > 0 de una fila se suman en la ingesta a su
  ordinaria (se guarda lo leído en `horas_extra_leidas`), así que también
  siguen la regla de jornada: solo 10 extras en laborable ⇒ 8 + 2.
- **Reajuste del reparto** (F-046, con `REPARTO_REAJUSTE=true`; apagado
  por defecto): si el reparto ideal del día cambiaría líneas ya en Sigrid
  o de parte aprobado y queda alguna ordinaria libre, sv3 da el ideal a lo
  libre y deja un **reparto pendiente** (`reparto_pendiente`) para que lo
  decida el humano al aprobar. Si se aplicó en Sigrid, la pasada siguiente
  lleva esos valores a `partes` antes de repartir. La pasada corre bajo un
  candado consultivo de la base `partes` (una réplica a la vez).

Persiste documento + registros en PostgreSQL y sube el PDF a
**SharePoint** (Graph), guardando drive/item/URL.

### 3.4 Portal (sv4)
FastAPI + Jinja2 + vanilla JS, protegido con **Easy Auth** (Entra ID).
Vistas: **Partes** (documentos con estado y PDF), **Obras** y
**Trabajadores** (matriz horas×día del mes, con modo *mes natural* o
*mes nómina*), **Conciliar** (alias de trabajadores), **Papelera**
(borrado lógico recuperable) y **+ Nuevo** (partes manuales).

Funcionalidad clave: edición inline de líneas (día, obra, categoría,
tipo, horas, código de hora, partida con chips de filtro **CD/CI**,
recurso); KPIs (ordinarias, extra, incidencias, registros); avisos de
jornada incompleta (ordinarias < candef en día laborable); festivos
(librería `holidays`, pendiente de migrar a sesame-api); creación manual
con calendario multi-día, incidencias exclusivas con horas, y flujo
encadenado (tras crear se queda en la página con los días vacíos);
aprobación con **preflight** (modal con qué se registrará y qué no, y
por qué) → registro vía sv5 → estado por línea.

Reparto pendiente (F-046): si las líneas aprobadas cambian el reparto de
un día con líneas ya registradas o aprobadas, el modal lo avisa antes de
registrar, con las líneas afectadas (obra, parte de Sigrid, horas antes →
después), y pide decidir cada día: **«Aplicar»** (sv5 edita Sigrid y las
líneas del día se registran con el reparto nuevo) o **«Mantener lo
registrado»** (no se toca Sigrid; el día se recalcula y sus líneas se
registran en otra aprobación). Si alguna línea no se puede editar en
Sigrid (parte cerrado, enlazada, cambiada a mano), solo se ofrece
«Mantener», con el motivo. Sin decisión, esas líneas no viajan y el parte
no se puede aprobar; la matriz, el calendario y las líneas lo marcan.

Incidencia y horas el mismo día (F-025): si una persona tiene en un día
una incidencia de **día completo** y horas (de cualquier obra), las
líneas de ese día **no se registran**: el modal lo dice fuera de
«Excluidas» («N línea(s) no se registran…») y cada una sale en
«Excluidas» con su motivo; no hay casilla para forzarlo, hay que corregir
el día. Con una incidencia **parcial** y horas extra, se registra y el
modal muestra un aviso. La matriz y el calendario marcan esos días (rojo
el bloqueo, ámbar el aviso) y las líneas llevan una insignia con el
motivo.

### 3.5 Registro en Sigrid (sv5)
Recibe de sv4 la obra y las líneas aprobadas y aplica el **pipeline de
registro**:

1. Resuelve la **obra destino** (o la obra de pruebas si
   `OBRA_PRUEBAS_FORZAR=true`).
2. Agrupa por **periodo** (año/mes de la fecha real de trabajo): el parte
   de Sigrid es por obra y mes natural.
   - 2b. Red de seguridad: líneas sin `recurso_ide` pero con DNI se
     resuelven contra Sigrid (emp.dni vía res.conide ∪ res.cif).
3. Carga los **tipos de hora de cada recurso** (`reshor`) y aplica las
   reglas:
   - Ordinarias → código laborable del recurso (HLOF…).
   - Extra → SOLO si el recurso tiene código HE% en su ficha; si no, se
     omite con motivo (los mensuales con MENC no registran por horas).
   - **Una línea de horas con un código de incidencia** (CI\* o CIZ, o
     un `hora_ide` que es un CI\* del recurso) no se escribe (F-085): se
     omite con «codigo de incidencia en una linea de horas: vuelve a
     elegir el codigo en el portal». Antes, sv5 tomaba el primer HL\* y
     escribía horas (caso 0678). En el portal, elegir un CI\* con letra
     convierte la línea en incidencia (§4.4).
   - **Incidencias**: van SIN horas (can=0). Solo se registran el
     **inicio** de la racha (con su código CI*) y el **fin** (código
     CIZ); los días intermedios se omiten. El rol lo calcula sv4. Con
     `MOVER_CIZ` encendido en sv4 y en sv5 (F-060), con el histórico de
     la persona: del día 1 del mes anterior hasta el día anterior,
     saltando días vacíos, cruzando partes/obras, por la letra de la
     incidencia y sin la papelera. Último día con la misma letra ⇒ fin
     (con `racha_registro_ids`); si no ⇒ inicio. Un fin cuya racha ya
     tiene su CIZ en Sigrid **lo mueve** (un `UPDATE` de fecha, synckey y
     parte de la misma línea, nunca un borrado) en vez de escribir otro,
     y la línea que lo tenía queda `omitido` (`fin_movido`). Desde
     F-062, con el mismo interruptor, el inicio escribe su CI* **y un CIZ
     el mismo día** (sv4 lo marca con `ciz_mismo_dia`; synckey
     `partes:<id>:ciz`, las dos filas en una sola sentencia); si la racha
     sigue, el siguiente fin mueve ese CIZ y el inicio conserva su CI*
     (§4.4). Desde F-083, cualquier línea de la racha posterior en
     Sigrid, sea cual sea su código, deja el día como intermedio (sin
     CIZ ni hermano), y un CIZ cambiado a mano deja la racha sin fin.
     Desde F-085, con `MOVER_INICIO` (apagado por defecto), un inicio
     aprobado antes del inicio ya escrito de su racha **lo mueve** a su
     día (el mismo `UPDATE`) en vez de escribir otro CI\* (§4.4).
     Con
     `MOVER_CIZ` apagado en los dos, como antes de F-060: sv4 mira el
     histórico hacia atrás y hacia delante (`intermedio` si el siguiente
     día ya ingerido es incidencia) y cada fin escribe su CIZ. Sigrid
     pinta el tramo completo en su vista calendario a partir del par
     inicio/fin.
   - 3b. **Cuenta analítica** (F-021): de la ficha del recurso sale la
     **subcuenta** (lo que va tras el primer punto de la cuenta de
     `reshor.caaide` para el tipo de hora escrito; si ese tipo no tiene,
     la de su tipo por defecto `res.horide`, que es lo que llevan las
     incidencias). En `hmores.caaide` se escribe la cuenta del **centro
     de la obra destino** (y de su empresa) con esa subcuenta, leída de
     `caa`/`con` en UNA consulta por petición. Si el recurso no tiene
     subcuenta (p. ej. toda la empresa 28), o la obra no tiene esa cuenta
     o tiene varias, la línea se escribe con `caaide = 0`; en los dos
     últimos casos el modal del preflight lo avisa. Si la lectura de
     cuentas falla, la petición entera falla (no se escribe nada). Ni
     `res.caaide` ni `auxhor.caacod` intervienen. **Respaldo de la
     partida (F-031)**: la cuenta sigue saliendo del recurso; SOLO si el
     recurso no da subcuenta, se usa la de la cuenta de la partida de la
     línea (`obrparpar.caaide`) si es de coste (`CI*`/`CD*`; nunca `CP`
     ni `INGR`), en el mismo centro de la obra (una lectura de partidas
     por petición, solo si hace falta). La línea lleva entonces
     `caa_origen = partida` y una nota que el modal lista aparte.
   - **Mensuales a dedicación (F-019)**, solo con el interruptor de sv5
     `MENSUALES_A_DEDICACION=true` (apagado por defecto: con él apagado,
     las reglas de arriba son exactamente las de siempre). Un recurso con
     algún código `M*` en `reshor` es «mensual» (criterio P1 de
     dedicación). Sus horas ordinarias, sus extra si no tiene `HE*` y sus
     incidencias de cualquier rol (inicio, intermedio y fin) NO van a
     Sigrid: la acción es `dedicacion`, con su código `M*`. Las extra de
     un mensual con `HE*` (capataz `MCAP`+`HECAP`) se siguen escribiendo
     con su `HE*` como hoy. Encender solo puede cambiar `omitir` →
     `dedicacion` e incidencia de un `M*` `escribir` → `dedicacion`; nada
     de un recurso sin `M*` cambia. Antes siguen mandando las omisiones de
     siempre (recurso no verificado, tipo raro, sin recurso, sin horas), y
     si la synckey ya está en Sigrid la línea es «ya registrada». Una
     acción `dedicacion` no abre parte, no pide cuenta ni entra en
     conflictos: viaja en `dedicacion` del resultado y sv4 la publica en
     `dedicacion_bandeja` (§5.5 bis).
4. **Parte mensual**: lee TODOS los `hmo` de la obra+mes con su estado
   (`con.est`: 1 En registro, 3 Cerrado, 10 Imputado). F-031: sv5 solo
   escribe en un parte **En registro** (el de mayor `ide`); si no hay
   ninguno crea cabecera `con`+`hmo` con código `PT<AA>/NNNNN`
   correlativo de la empresa, relee el mes y usa el parte En registro que
   haya, propio o de `porcentajes` (si no hay ninguno, un reintento con el
   siguiente código y, si tampoco, error sin escribir líneas). Si el mes
   ya tiene partes **cerrados**
   (Cerrado o Imputado), el parte que recibe las líneas es el
   **complementario** (como lo hace Administración a mano): el original
   no se toca y el modal lo rotula y explica a dónde van las líneas.
   **Asiento analítico**: lo genera Sigrid al «Contabilizar parte» (pasa
   a Imputado; Debe = Σ `hmores.tot` por cuenta); sv5 no escribe asientos
   ni cambia estados. Se comprueba con `comprobar_asiento_analitico.py`
   (solo lectura).
   **Alta protegida (F-031 v5)**: `porcentajes` (dedicación) también crea
   y escribe partes de obra en Sigrid. El alta de sv5 (primer parte del
   mes y complementario) es la misma que la suya: la cabecera solo entra
   si el código está libre en la empresa y el mes no tiene ya un parte En
   registro de la obra; después sv5 relee el mes y usa el parte En
   registro que haya, suyo o de `porcentajes`. Si el código estaba cogido,
   reintenta una vez con el siguiente; si tampoco, error y no escribe
   líneas. `estado_parte.py` y `cuenta_analitica.py` están copiados
   literalmente en `porcentajes`: si cambian, se les avisa en el mismo
   trabajo.
5. **Líneas** `hmores` con `ide = MAX(ide)+1` bajo `UPDLOCK` (por eso
   sv5 va a 1 réplica), importes can×pre, y **synckey** en `tex` para
   idempotencia: reaprobar no duplica; detecta conflictos si alguien
   modificó la línea en Sigrid y pide confirmación para pisar. F-031:
   duplicados y conflictos se miran en TODOS los partes del mes; una línea
   con horas ajenas del mismo recurso, día y tipo en un parte cerrado se
   omite (`parte_cerrado: …`) y solo se pisan líneas de partes En registro.
6. Devuelve por línea: escrita (con ide de Sigrid) / ya registrada /
   omitida (motivo) / conflicto / a dedicación (F-019, con su código
   `M*`).

**Reajuste** (F-046, `POST /api/reajuste/comprobar` y `/ejecutar`, HTTP
síncrono desde sv4): edita líneas ya registradas por nosotros (synckey),
solo si su parte está En registro, no las enlaza nada (albarán, factura,
dedicación, nómina) y `can` sigue valiendo lo que el portal cree. En un
único lote (una transacción): guardia, `UPDATE hmores SET can, tot = can ×
pre` (con el `pre` de la propia línea; cuenta, partida y código de hora no
cambian) e `INSERT` de la extra nueva de una base registrada sin extra.
**Nunca borra**: una línea que queda a 0 se queda con `can = 0`, `tot = 0`.
Repetirlo es `ya_aplicada`. Va bajo el mismo lock que el registro.

Modo pruebas (apagado por defecto): desvía todo a la obra 0404 y marca
`PRUEBA-IA` en `tex`; el script `prueba_escritura_sigrid.py` permite
verificar/limpiar por mes.

---

## 4. El dominio de conocimiento, en detalle

Esta sección explica el **negocio** que modela la aplicación: qué es un
parte de trabajo en una constructora, cómo lo representa Sigrid, y por qué
las reglas del sistema son las que son. Es la sección que hay que leer
para entender cualquier decisión del código.

### 4.1 El parte de trabajo en papel (el origen de todo)

Cada obra tiene un **encargado** que apunta a diario, en una hoja por
semana o por mes, qué ha hecho su cuadrilla: para cada **trabajador** y
**día**, las horas ordinarias trabajadas, las horas extra si las hubo, o
una **letra de incidencia** si ese día no trabajó (vacaciones, baja…).
Opcionalmente anota a qué **partida** del presupuesto se imputa el
trabajo («alquiler plataforma elevadora», «cimentación»…). La hoja lleva
las firmas del encargado, del jefe de obra y, al validarla, de
Administración. Ese papel, fotografiado o escaneado y enviado por correo,
es la entrada del sistema.

Convenciones del papel que el sistema respeta:

- Las **incidencias se marcan solo el primer y el último día** del
  periodo; los intermedios se dejan en blanco («V……V» = vacaciones toda
  la quincena). Un día suelto lleva su letra sola.
- Las letras usadas y su significado (mapa a códigos Sigrid entre
  paréntesis): **V** vacaciones (CIV) · **B** baja por enfermedad (CIE)
  · **AT** accidente de trabajo (CIA) · **FJ** falta justificada (CIP)
  · **F** falta (CIF) · **H** huelga (CIH) ·
  **M** maternidad/paternidad (CIM). Si cada una es de **día completo**
  (V, B, M, F, H) o **parcial** (AT, FJ) lo dice la tabla versionada
  `services/partes-front/config/incidencias.yaml` (F-025): Sigrid no lo
  clasifica.
- Las horas extra se apuntan aparte de las ordinarias, pero muchos
  encargados escriben el total del día (p. ej. «13») y toca separar.

### 4.2 El modelo de Sigrid que toca esta aplicación

Sigrid (el ERP, SQL Server on-premises) modela TODO como **Conceptos**:
la tabla `con` es el padre genérico (con `ide` numérico global, `cod`,
`res` descripción, `fec` fecha) y cada tipo de entidad la extiende 1:1
por `ide`. Los que usa partes:

| Entidad | Tablas | Claves de lectura |
|---|---|---|
| **Obra** | `obr` ⋈ `con` (`obr.ide = con.ide`) | código (`con.cod`, ej. `0404`), nombre (`con.res` — ¡no existe `con.nom`!), centro de coste (`cenide`) |
| **Empleado** (persona) | `emp` ⋈ `con` | `emp.res` nombre completo, **`emp.dni`**, `con.cod` código |
| **Recurso** (productivo) | `res` | `res.conide` → `emp.ide` (a qué persona corresponde), `res.cif` (DNI de nuevo), `res.restipide` → categoría (`auxrestip.res`: «OFIC. 1ª ALBAÑIL») |
| **Tipos de hora** | `auxhor` | catálogo: código, descripción, `ext` (¿computa como extra?) |
| **Horas del recurso** | `reshor` (`reside`,`horide`) | qué tipos de hora tiene CADA recurso en su ficha, con **precio** (`pre`) y **`candef`** (cantidad por defecto = su jornada diaria) |
| **Parte de mano de obra** | `hmo` ⋈ `con` (cabecera) + `hmores` (líneas) | ver 4.4 |
| **Presupuesto** | `obrparpar` (partidas por obra) | ver 4.5 |

**La distinción crítica: empleado ≠ recurso.** El `emp` es la persona a
efectos administrativos (con su DNI); el `res` es el «recurso productivo»
que se imputa a las obras, con sus precios y tipos de hora. Un trabajador
puede estar «casado» como empleado (badge del portal) y aun así no tener
resuelto el recurso — y **las líneas del parte de Sigrid apuntan al
recurso** (`hmores.reside`), no al empleado. Por eso el sistema arrastra
ambos (`empleado_ide` y `recurso_ide`) y tiene una red de seguridad que
resuelve el recurso por DNI en el momento de registrar (doble camino:
`emp.dni` vía `res.conide`, y `res.cif`).

**Identificadores**: Sigrid no usa secuencias; los `ide` se asignan como
`MAX(ide)+1` (por eso la escritura serializa con `UPDLOCK HOLDLOCK` y
sv5 corre a UNA réplica). Las fechas son enteros `YYYYMMDD` (0 = null).

### 4.3 Tipos de hora y jornada: las reglas económicas

Cada recurso tiene en su ficha (`reshor`) los tipos de hora que puede
imputar, con su precio. Los relevantes:

- **HLOF** — Hora Laborable Oficial (ordinaria). Su `candef` es la
  **jornada diaria** del recurso (normalmente 8; si viene vacía o
  inválida, el sistema asume 8).
- **HEOF / HE%** — Horas Extra. **Regla clave: solo se registran extras
  a quien tiene un código HE en su ficha.** Los encargados y otros
  **mensuales** tienen en cambio el código **MENC** (mensualidad, precio
  mensual, p. ej. 6.500 €): cobran por mes, no por horas, así que sus
  «extras» del papel NO se registran (y el portal los excluye de los
  totales de extra).
- **CI\*** — Códigos de Incidencia (CIV, CIE, CIA, CIP, CIF, CIH, CIM)
  y **CIZ** («Fin de Incidencia»). Van **sin cantidad** (`can=0`): la
  línea marca el hecho, no una duración.

**Cómputo de extras por exceso** (en la conciliación, sv3): si un día
trae más ordinarias que la **jornada de ese día**, se divide la línea:
jornada como HLOF + exceso como extra automática (`extra_auto=true`,
conservando `horas_orig`). Admite ajustes negativos (un «8-1» = 8
ordinarias y −1 de regularización de extra). La base y sus extras
automáticas (mismos `document_id`, `line_index`, `empleado_line_no` y
`fecha_int`) se congelan **juntas** para el recálculo de sv3 (F-037): si
una ya está en Sigrid, ninguna se revierte ni se vuelve a partir, y una
extra automática no congelada de una pareja cuya extra ya está congelada
es un duplicado y se borra. Hasta F-037, una base `omitido` con su extra
`registrado` generaba otra extra en cada pasada.

**Reparto ponderado entre obras** (F-045). La jornada del día se reparte
entre todas las líneas ordinarias del trabajador ese día, de cualquier
obra: primero entre las obras, en proporción a sus horas (ordinarias +
extras explícitas), y dentro de cada obra entre sus líneas, en proporción
a las horas de cada una. Las cuotas van a **medias horas** (a cuartos o
centésimas si las horas o la jornada no son múltiplos de media hora) por
**mayor resto**: suelo de cada cuota y la media hora que falte al de mayor
resto; empate, al de más horas; luego al que llegó antes. La suma de
ordinarias es exactamente la jornada. Ejemplo con jornada 8: 10 h en A y
4 h en B dan A 5,5 + 4,5 y B 2,5 + 1,5 (hasta F-045, A 8 + 2 y B 0 + 4).
Con menos horas que la jornada, la extra negativa también se reparte
(4 h y 3 h dan 4,5 − 0,5 y 3,5 − 0,5). Una sola línea da lo de siempre.
Las extras explícitas no cambian y las incidencias ni pesan ni restan.
Las líneas en la **papelera** no pesan en el día.

**Extras leídas en laborable** (F-048, pedido el 2026-10-15: «cuando sea
laborable, aunque las horas sean extras se usa la regla de 8+x»). Si el
encargado apunta horas en la columna de extras, la ingesta de sv3 las
**suma a las ordinarias de esa fila** y el cómputo de extras por exceso
reparte el total como cualquier ordinaria: 10 extras solas ⇒ 8 + 2;
4 + 5 ⇒ 8 + 1 (hasta F-048, tres líneas: 8, −4 automática y 5 explícita);
4 + 2 ⇒ 8 + (−2); 6 + 2 ⇒ 8 sin extra. En sábado o festivo va todo a la
extra automática (4 + 5 ⇒ 0 + 9, los mismos importes que antes con una
línea menos). Con partidas, las ordinarias consumen primero. Lo leído como
extra queda en `horas_extra_leidas` de cada línea (el portal lo enseña como
«incl. X h extra leídas»); la extra **negativa** leída no se suma y sigue
explícita. Vale para lo que se ingiere desde el despliegue: lo ya guardado
no se recalcula solo.

**Cuándo se recalcula** (F-042). El reparto lo calcula solo sv3, en cada
pasada de `conciliar_todos` (recalcula todo lo activo no congelado), y esa
pasada solo corre cuando llega un mensaje a `q-persistencia`: cada parte
que ingiere sv2 y, desde F-042, cada vez que en el portal se **guarda o se
deshace la fecha** de un parte. sv4 publica entonces `{"tipo":
"recalcular", ...}` tras guardar; un parte leído en domingo y pasado a
jueves deja de tener todo a extra en 1–2 minutos (arranque de sv3 desde
cero réplicas). Si la cola falla, la fecha queda guardada y la pantalla
pide volver a guardarla. Editar horas, trabajador u obra, o borrar líneas,
sigue esperando a la siguiente pasada.

**El parte en espera** (F-043). Antes de guardar la fecha, el portal dice
cuántos trabajadores y líneas del parte se mueven y a qué día (la fecha de
una fila es la del PARTE entero). Al pedir el recálculo, sv4 escribe en
`parte_documents.recalculo_pedido_id` un id nuevo; sv3 lo lee antes de su
pasada y, al acabar, lo copia a `recalculo_terminado_id` (solo si sigue
siendo el pedido vigente). Mientras difieran y el pedido tenga menos de
10 min, **solo ese parte** queda en espera: sus filas salen marcadas
«recalculando…» y deshabilitadas en cualquier pestaña, y el servidor
rechaza sus ediciones (409) salvo cambiar la fecha y deshacer, porque una
edición a mitad de pasada se pisaría. El resto del portal sigue usable y
nada recarga solo: al terminar, una tarjeta ofrece «Actualizar», que
recarga conservando scroll y filtros. Pasados 10 min sin confirmar, el
parte se edita como siempre y el aviso pide actualizar.

**El parte nuevo también espera** (F-047). sv3 guarda el parte con las
horas leídas y después reparte ordinaria y extra; entre una cosa y otra
pasan unos segundos (o minutos, si hay otra pasada en curso) en los que el
portal enseñaría, por ejemplo, 10 h donde irán 8 + 2. Por eso sv3 guarda el
parte nuevo ya «en espera» (el pedido es el id del propio documento) y lo
da por repartido al terminar la conciliación. El portal lo marca
«procesando…» en las vistas de obra y trabajador, en el detalle y en el
listado de partes, con su propio aviso, y no deja aprobarlo hasta que
termine (ni suelto ni en bloque): sv3 no reparte lo aprobado. Si la
conciliación falla, vence a los 10 min como cualquier otra espera.

**La jornada del día no es plana** (F-015). El `candef` de Sigrid son las
horas de lunes a jueves; el **último día laborable de la semana** —el
mayor L–V que sea laborable en el calendario de ESE trabajador— recibe el
resto de la jornada semanal: `max(0, S − 4 × candef)`. Es como trabaja la
cuadrilla de régimen 42 h: 9-9-9-9-6, y hasta F-015 el viernes de 6 h
generaba una extra negativa de −3 h todas las semanas.

- `S` (jornada semanal) sale del mapa configurable
  `JORNADA_SEMANAL_POR_CANDEF` — el mismo valor en sv3 y en sv4, por
  defecto `8:40,9:42`. Un `candef` que no esté en el mapa se queda con la
  **jornada plana** `5 × candef`, que es el comportamiento anterior, y se
  avisa en el log.
- Los **festivos entre semana cuentan como jornada**: el último laborable
  recibe siempre `S − 4 × candef`, haya festivos o no. Si el viernes es
  fiesta, el resto se queda en el jueves; el sábado nunca es candidato.
- Con `candef = 8` y `S = 40` el resto vale `40 − 32 = 8`: **exactamente lo
  de antes de F-015** para todo el mundo que tenga jornada normal.
- Las **excepciones por trabajador** (otra jornada semanal, o un patrón
  explícito de horas por día) viven en `empleado_jornada` (§5.4). La tabla
  nace vacía.
- Lo que ya viajó a Sigrid (línea `encolado`/`registrado` o parte
  aprobado) **cuenta en el total del día pero no se recalcula**: si el día
  no se puede cuadrar sin tocarlo, no se genera ningún ajuste y se avisa.
  Desde F-045 lo que queda de jornada se reparte en proporción entre lo no
  congelado (**modo residual**); si el reparto ideal cambiaría lo ya
  registrado, sv3 lo avisa (WARNING con los `registro_id` y horas antes →
  después, y `repartos_con_congeladas`), sin tocarlo: el reajuste en
  Sigrid es F-046. Ej.: 0678 ya registrada con 8 + (−4) y 0704 con 8 →
  la 0704 queda 0 + 8 hasta F-046.

El portal (sv4) usa la misma jornada del día para los avisos de «jornada
incompleta», para el KPI de jornada de la vista trabajador y —cuando se le
pasa una fecha— para la jornada sugerida de «+ Nuevo».

### 4.4 El parte mensual de Sigrid (el destino)

En Sigrid los partes de mano de obra son **mensuales por obra**: una
cabecera `hmo` (extendiendo `con`, con código correlativo `PT<AA>/NNNNN`,
año y mes, obra y centro de coste) y una línea `hmores` por
(recurso, fecha, tipo de hora) con `can` (horas), `pre` (precio de la
ficha), `tot = can × pre` y `tex` (texto libre).

El sistema usa `tex` para su **synckey** (idempotencia): reaprobar una
línea ya registrada no la duplica; y si alguien la modificó en Sigrid a
mano, se detecta el **conflicto** y el portal pide confirmación antes de
pisar. En modo pruebas se añade la marca `PRUEBA-IA`, que permite
limpiar todo lo escrito de golpe.

**Incidencias en el destino**: replicando la convención del papel, solo
se registran **el primer día de la racha** (con su código CI\*) y **el
último** (con CIZ); los intermedios ni se escriben. La racha se calcula
con el histórico de la persona saltando días sin líneas y cruzando
partes/obras (una racha puede empezar en una obra y seguir tras un
traslado). La **Vista calendario** de Sigrid pinta el tramo completo
entre el par inicio/fin — ver 12 M seguidas en pantalla con solo 2
líneas físicas es el comportamiento correcto. Un día suelto (trabajo
antes y después) lleva su código, como la «A» de un accidente puntual;
desde F-062 (con `MOVER_CIZ`) lleva además su CIZ ese mismo día, como lo
graba Administración.

**Elegir el código de la incidencia en el portal (F-085)**. Si el revisor
cambia en una línea de horas el código a uno de incidencia (CIA, CIV…), la
línea pasa a ser esa incidencia: su letra sale de `config/incidencias.yaml`
(CIA → AT) y sus horas quedan vacías; sus horas extra automáticas de ese
día las retira el recálculo de sv3. El CIZ no se elige (lo pone el
sistema al cerrar la racha) y un CI\* que no está en la tabla tampoco: el
portal lo rechaza. Volver a un código de horas devuelve la línea a horas,
con las horas vacías para rellenarlas. Deshacer lo deja todo como estaba.
sv3 ya no pisa un código elegido a mano y sv5 no escribe horas con un
código de incidencia.

**El CIZ se mueve (F-060)**. Como los partes se aprueban día a día, el
fin de una racha no se conoce hasta que aparece un día trabajado. Regla
del humano (2026-10-23): el primer día es el inicio; el día siguiente de
la misma incidencia guarda el fin; ese fin **se va moviendo** con cada
día nuevo de la racha y se queda donde está cuando aparece un día
laborable. Ejemplo: día 1 V ⇒ CIV; día 2 V ⇒ CIZ el día 2; días 3 y 4 V ⇒
ese CIZ pasa al 3 y al 4; día 5 con horas ⇒ el CIZ se queda en el 4. En
Sigrid, un CIV y un CIZ. Igual para bajas y el resto de letras.

- **Ventana**: sv4 mira del día 1 del mes anterior al del día aprobado
  hasta el día anterior, en todas las obras. Sin nada en ella, el día es
  inicio (riesgo aceptado: una baja más larga que la ventana, o una
  racha anterior al sistema o puesta a mano, abre un CI\* nuevo).
- **Letra**: V seguida de B cierra la V y abre la B con su CI\*.
- **Papelera**: no cuenta para decidir; sí se buscan por synckey los CIZ
  de líneas suyas de la misma letra que llegaron a registrarse, de
  cualquier día del tramo de la racha hasta el día aprobado, también de
  los días que se saltan por tener todo en la papelera.
- **Mover sin borrar**: sv5 busca el CIZ por las synckeys de las líneas
  de la racha y hace UN `UPDATE` de esa línea: fecha, synckey y, si el
  día nuevo cae en otro mes u obra, el parte (con guarda de parte
  abierto en el de origen y en el de destino). Nunca `DELETE`.
- **Lo que no se mueve**: un CIZ ya en un día posterior (llegada
  desordenada) deja el día como intermedio; un CIZ en un parte cerrado
  (`ciz_en_parte_cerrado`) o enlazado (`linea_enlazada`) no se toca ni
  se duplica: se corrige a mano. Un trabajo o un inicio aprobado antes de
  una incidencia ya registrada no mueve nada hacia atrás: el modal avisa
  (`racha_desordenada`).
- **Interruptor**: `MOVER_CIZ`, la misma variable en sv4 (el rol y la
  lista de la racha) y en sv5 (mover el CIZ), apagada por defecto en los
  dos. Se enciende en sv5 y luego en sv4; se apaga en sv4 y luego en sv5.
  **La vuelta atrás completa es apagarla en los dos** (lo ya movido no se
  deshace): apagada solo en sv5, sv4 sigue con la regla nueva y la
  aprobación día a día escribe un CIZ por día. Encendido en producción
  desde el 2026-10-25 (sv5 y luego sv4).

**El CIZ del mismo día (F-062)**. Administración graba el CI\* de un
inicio y enseguida su CIZ el MISMO día (306 de 340 inicios desde 2025).
Con `MOVER_CIZ` encendido, el inicio hace lo mismo y el CIZ se mueve si
la racha sigue. Ejemplo: día 1 V ⇒ CIV **y CIZ** el 1; días 2, 3 y 4 V ⇒
ese CIZ pasa al 2, al 3 y al 4; día 5 con horas ⇒ el CIZ se queda en el 4.
Un día suelto queda con su CIV y su CIZ.

- **Quién lo decide**: sv4 marca el inicio con `ciz_mismo_dia` y le manda
  en `racha_registro_ids` su **tramo delante** (los días ya ingeridos de
  la misma letra, hasta el último del mes siguiente). No lo marca si el
  fin de esa racha viaja en la misma aprobación (de esa obra u otra): el
  CIZ lo escribe ese fin.
- **Cómo se escribe**: sv5 escribe el CI\* y el CIZ («hermano», synckey
  `partes:<id>:ciz`, `pos` detrás del CI\*, cuenta del código CIZ) con
  **una sola sentencia de dos filas**: entran los dos o ninguno.
- **Cuándo no**: si la racha ya tiene un CIZ posterior en Sigrid (llegada
  desordenada), si el hermano ya existe (reaprobación), si hay un CIZ
  ajeno de ese recurso ese día o si el recurso no tiene el código CIZ
  (WARNING `sin_ciz_mismo_dia`): solo el CI\*.
- **Cómo se mueve**: el siguiente fin busca también `partes:<id>:ciz` de
  cada línea de su racha y lo mueve con el `UPDATE` de F-060; la línea
  del inicio conserva su CI\* y sigue `registrado` (no hay `fin_movido`).
- **Nada es retroactivo**: una racha que quedó abierta antes (solo CI\*)
  recibe su CIZ con su siguiente fin. Quitar solo F-062 = volver sv4 a su
  revisión anterior (sv5 sigue moviendo los hermanos ya escritos).

**El inicio se recoloca hacia atrás (F-085, parte B)**. Si se aprueba un
día de la racha ANTERIOR a su inicio ya registrado (el parte del 18 llega
después del del 19), antes se escribía otro CI\* y la racha quedaba con
dos. Con `MOVER_INICIO` encendido en sv5 y en sv4 (apagado por defecto;
necesita `MOVER_CIZ`), el CI\* del 19 **pasa al 18** con un `UPDATE` de
esa misma línea, y la línea del 19 queda `omitido · inicio_movido` (día
intermedio). Ejemplo: CIV el 19 y CIZ el 25; aprobar el 18 ⇒ CIV el 18 y
CIZ el 25; aprobar luego el 17 ⇒ CIV el 17.

- **Qué es el inicio previo**: la primera línea de la racha después del
  día aprobado, con su mismo código y un CIZ de la racha en su día o más
  tarde. Un CI\* sin CIZ detrás no lo es: se escribe como siempre
  (WARNING `racha_inicio_no_movido`).
- **Lo que no se mueve**: enlazado (`linea_enlazada`) o en un parte
  cerrado (`inicio_en_parte_cerrado`): no se toca ni se escribe otro; se
  corrige a mano.
- **Sin aviso**: con el interruptor, el modal ya no avisa
  `racha_desordenada` a ese inicio (el siguiente día es de su letra).
- **Interruptor**: se enciende en sv5 y luego en sv4; apagarlo en los dos
  es la vuelta atrás (lo ya movido se queda).

### 4.5 Partidas de imputación (a qué se atribuye el coste)

El presupuesto de cada obra vive en `obrparpar`: un árbol de capítulos y
partidas del que solo las **hojas** admiten imputación. Dos familias:

- **CD — Costes Directos**: las partidas del presupuesto de ejecución,
  con códigos numéricos jerárquicos (`01.03.02.01 · ALQUILER PLATAFORMA
  ELEVADORA`).
- **CI — Costes Indirectos**: gastos generales de obra (`CI.1.10 ·
  GRUISTA`…), con códigos que empiezan por letras.

El parte imputa cada línea de mano de obra a una partida. La
conciliación casa el texto leído contra el presupuesto de ESA obra
(matching bidireccional con prefijos ≥4 caracteres); en el portal los
buscadores filtran por capítulo con chips **Todas / CD / CI** (2.211
partidas en una obra real: los códigos numéricos ordenan primero, por
eso el filtro).

### 4.6 Personas: identificación y aprendizaje

La clave de identidad en toda la casa es el **DNI normalizado** (sin
guiones/espacios, mayúsculas; vale NIE). Desde F-030 el DNI leído del
papel es además **canónico**: si son de 1 a 7 dígitos y una letra se
completan con ceros a la izquierda hasta 8, porque Sigrid los guarda
siempre con 8 y el cero que falta es del papel. Como los encargados escriben los
nombres «a su manera» («Fco. Javier Roldán»), la primera vez
Administración concilia a mano en el portal y el sistema **aprende el
alias** (`empleado_alias`): la siguiente vez casa solo.

**Empresa y alta (F-023).** Sigrid tiene varias empresas (`con.emp`) y
una misma persona puede tener fichas y recursos en más de una; hay además
**códigos de obra repetidos** en dos empresas («gemelas»). «De alta a la
fecha D» es `con.fecbaj` NULL, 0 o posterior a D, tanto del empleado como
del recurso (`emp.fecbaj` no cuenta). En la ingesta (sv3):

1. La **empresa del membrete**: sv2 copia el nombre de empresa impreso en
   el membrete o logotipo y sv3 lo traduce con la tabla versionada
   `config/empresas_membrete.yaml` (alias por `numemp`).
2. La **obra**: con membrete, solo compiten las obras de esa empresa con
   el código leído; sin él, obra única → esa; gemelas → la empresa donde
   tienen recurso de alta los trabajadores con DNI → el nombre (si gana
   con claridad) → si no, sin casar y a revisión. La **empresa del parte**
   es la de la obra (o la del membrete si no hay obra).
3. El **trabajador** (F-036): DNI → alias → nombre (umbral 0,55), siempre
   entre los **recursos persona** (`res.cla = 1`) de alta a la fecha del
   parte de la empresa del parte. El **DNI del recurso** es el de su ficha
   `emp` (`res.conide`) y, si está vacío, `res.cif`; el nombre puntúa con el
   mejor entre el del recurso y el de su ficha. Un recurso **sin DNI**
   compite por nombre con su clave de persona (`emp:<ficha>` o
   `res:<recurso>`), pero si gana no se casa: se **propone** en Conciliar
   (`nombre_sin_dni`, F-040), porque sin DNI nada confirma la identidad
   salvo el nombre leído. Un DNI con varios recursos sin desempate, solo de
   baja o de otra empresa queda sin casar (nunca se elige al azar), y
   también el de una persona que Sigrid conoce (ficha o recurso) sin
   ningún recurso persona (`dni_sin_recurso`): no se prueba el alias ni
   el nombre, que podrían casar a otra persona; va a Conciliar. Así,
   quien tiene ficha en una empresa y recurso en otra casa en la segunda.
   Con ficha enlazada, la línea guarda los datos de la ficha; **sin ficha**
   (antes, la «ficha de recurso» de F-030, ya retirada), `empleado_ide`
   NULL, código y nombre del recurso y método `recurso_dni` /
   `recurso_nombre`: no va a revisión por eso, el portal la muestra casada
   y no entra en la cola de conciliación. En los dos casos `empleado_dni`
   es el DNI del recurso y `empleado_reside` el recurso elegido. Lo ya
   ingerido no se re-casa: solo los partes nuevos.
4. El **recurso** de cada línea: entre los recursos persona de la persona
   de alta a la fecha de la línea y de la empresa de su obra; el recurso
   que eligió el casado (`empleado_reside`) desempata entre ellos y sale
   el mismo. Si no queda uno, `sin_recurso` y a revisión. Una línea sin
   DNI ni ficha conserva el recurso elegido a mano (F-040) mientras siga
   siendo persona, sin DNI, de alta y de la empresa; si no, sin recurso y
   a revisión.

**Recursos sin DNI (F-040).** El portal los ofrece en Conciliar y en los
selectores marcados «sin DNI». Confirmar uno (o reasignar a él por nombre
leído) aprende el alias **contra el recurso** (`empleado_alias.recurso_ide`,
con o sin ficha): desde entonces esa variante del nombre casa sola. sv5 los
escribe como cualquier línea con recurso casado (existe, empresa de la obra,
de alta), sin pedir DNI.

Al registrar, sv5 vuelve a comprobar empresa, alta y persona de cada
recurso y firma la cabecera con la empresa de la obra. En el portal los
combos muestran la empresa y reasignar un trabajador suelta su recurso.

### 4.7 Mes natural vs mes nómina

Las vistas de matriz permiten dos cortes: **mes natural** (1 → último
día) y **mes nómina** (el corte con el que Administración prepara la
nómina, que agrupa el final de un mes con el principio del siguiente).
El registro en Sigrid usa SIEMPRE el mes natural de la fecha real de
trabajo — el parte `PT26/00252` de agosto contiene los días de agosto,
se aprueben cuando se aprueben.

### 4.8 Festivos y jornada (hoy, y hacia dónde va)

Hoy los festivos salen de la librería `holidays` (subdivisión Madrid) y
la jornada teórica del `candef` de Sigrid. La evolución acordada es
tomarlos de **Sesame HR** (control horario) vía el servicio general
`sesame-api`: festivos reales por calendario asignado a cada trabajador,
y jornada (completa/reducida) del contrato — con lo que los avisos de
«jornada incompleta» y el cómputo de extras usarán la verdad de RRHH.

---

## 5. Esquema de la base de datos

**Servidor**: PostgreSQL Flexible Server `psql-albaranes-rs9k2`
(compartido con albaranes) · **Base de datos**: `partes` · ORM:
SQLAlchemy 2 (fichero `infrastructure/database/orm_models.py`,
**byte-idéntico** en sv3 y sv4, con guardián automático desde F-010).
**Ocho tablas**: `parte_documents`, `parte_registros`, `empleado_alias`,
`empleado_jornada`, `undo_log`, `dedicacion_bandeja` (F-019),
`reparto_pendiente` (F-046) y `franquicia_ajuste` (F-056).

Al arrancar, sv3 y sv4 ejecutan el mismo DDL complementario —`ALTER TABLE
… ADD COLUMN IF NOT EXISTS` por columna y `CREATE INDEX IF NOT EXISTS`—
porque `create_all()` no añade columnas ni índices a una tabla que ya
existe. Ese DDL se **genera del propio ORM** (`ddl_complementario()`), no
se escribe a mano: las dos listas manuales anteriores acabaron incompletas
y distintas entre servicios.

### 5.1 `parte_documents` — un PDF de parte recibido/creado

| Grupo | Columnas | Notas |
|---|---|---|
| Identidad | `id` (PK, uuid), `created_at_utc` | |
| Origen | `source_filename`, `source_attachment_filename`, `source_attachment_sha256`, `source_mime_type`, `source_sha256`, `page_number`, `page_count` | índice único PARCIAL por `source_sha256` `WHERE is_active`: deduplica reenvíos, pero un parte borrado no bloquea reingerir el mismo PDF |
| Correo | `email_id`, `email_subject`, `email_sender`, `email_received_datetime` | vacíos en creación manual |
| Obra leída/casada | `obra_numero_leido`, `obra_nombre_leido`, `obra_codigo`, `obra_ide`, `obra_nombre`, `obra_match_method`, `obra_match_score` | ide = `con.ide`/`obr` en Sigrid. Métodos de F-023: `codigo_membrete`, `codigo_trabajadores`, `codigo_nombre`; sin casar: `codigo_otra_empresa`, `codigo_ambiguo`, `nombre_ambiguo` |
| Empresa del parte (F-023) | `empresa_membrete`, `empresa`, `empresa_origen` | nullables: el texto del membrete tal cual, la empresa (`con.emp`) y de dónde sale (`membrete`, `obra`, `trabajadores`, `nombre`). NULL en los partes anteriores a F-023 |
| Día del parte | `fecha` (ISO), `fecha_int` (YYYYMMDD) | |
| Seguimiento del recálculo (F-043) | `recalculo_pedido_id`, `recalculo_pedido_at_utc`, `recalculo_terminado_id`, `recalculo_terminado_at_utc` | nullables; el pedido lo escribe sv4 al pedir el recálculo de F-042 (o sv3 al guardar un parte nuevo, con el id del documento: F-047) y el terminado, sv3 al acabar la pasada. Iguales = recalculado; distintos y < 10 min = parte en espera. No entran en deshacer |
| Personas del parte | `encargado_nombre`, `jefe_obra_nombre` | |
| Firmas | `firma_encargado`, `firma_jefe_obra`, `firma_administracion`, `firmado`, `firmante_nombre`, `firmante_rol`, `firma_confianza_pct` | |
| Extracción IA | `provider`, `model_name`, `prompt_key`, `schema_name`, `review_required`, `raw_extraction_json`, `raw_context_json` | trazabilidad completa. La confianza por línea vive en `parte_registros.confianza_pct`; aquí solo hay `firma_confianza_pct` (fila «Firmas») |
| SharePoint | `sharepoint_drive_id`, `sharepoint_item_id`, `sharepoint_url` | PDF archivado |
| Aprobación | `approved`, `approved_at_utc`, `approved_by` | |
| Papelera | `is_active`, `deleted_at_utc`, `deleted_by` | borrado lógico |

### 5.2 `parte_registros` — una línea (trabajador × día × tipo)

**56 columnas** (contadas contra la base real); FK `document_id` →
`parte_documents.id`, `document` relación ORM con `cascade="all,
delete-orphan"` (borrar el parte se lleva sus líneas). Índices:
`document_id`, `empleado_ide` y `deleted_at_utc`.

| Grupo | Columnas | Notas |
|---|---|---|
| Identidad | `id` (PK autoinc), `document_id` (FK), `line_index`, `empleado_line_no` | la línea NO guarda fecha de creación ni autor: eso vive en el documento |
| Trabajador leído | `trabajador_nombre_leido` | el nombre normalizado solo se guarda en `empleado_alias.nombre_norm` |
| Trabajador casado | `empleado_ide`, `empleado_codigo`, `empleado_nombre`, `empleado_dni`, `empleado_reside`, `empleado_match_method`, `empleado_match_score`, `categoria` | ide = `emp.ide`; reside = `res.ide` |
| Fecha | `fecha` (ISO), `fecha_int` (YYYYMMDD) | desnormalizadas del documento; `fecha_int` es el formato de Sigrid (NO está indexada) |
| Obra (por línea) | `obra_codigo`, `obra_ide`, `obra_nombre` | editable; manual la fija aquí |
| Horas | `tipo_hora` (normal/extra/V/B/AT/FJ/F/H/M), `horas`, `horas_orig`, `extra_auto` | extra_auto = generada por cómputo |
| Incidencias | `es_incidencia`, `incidencia_codigo`, `incidencia_texto`, `incidencia_dias` | sin horas |
| Partida | `partida` (texto leído), `partida_ide`, `partida_cod`, `partida_res`, `partida_capitulo` (CD/CI/…), `partida_match_method`, `partida_match_score` | contra `obrparpar` |
| Recurso Sigrid | `recurso_ide` (`res.ide`), `recurso_cif`, `recurso_precio_hora`, `hmo_ide`, `parte_estado` (ok/sin_recurso/sin_parte) | conciliación de sv3 |
| Tipo de hora Sigrid | `hora_ide`, `hora_codigo` (HLOF/HEOF/CI*…), `hora_descripcion`, `hora_ext` (¿es extra?), `hora_candef` (jornada), `hora_precio_coste`, `hora_precio_nomina`, `hora_match_method` | contra `auxhor`/`reshor` |
| Calidad | `confianza_pct` | de la extracción |
| **Registro en Sigrid** | `sigrid_estado` (registrado/omitido/error), `sigrid_parte_cod` (PT26/00251…), `sigrid_hmoide` (cabecera), `sigrid_hmores_ide` (línea), `sigrid_motivo`, `sigrid_registrado_at_utc`, `sigrid_registrado_by` | escrito por sv4 tras sv5 |
| Papelera (de la línea) | `deleted_at_utc`, `deleted_by` | soft-delete recuperable; NULL = activa. La APROBACIÓN es del documento (`parte_documents.approved*`): la línea no tiene `approved*` ni `is_active` |

### 5.3 `empleado_alias` — aprendizaje de la conciliación

| Columna | Notas |
|---|---|
| `nombre_norm` (clave) | nombre leído, normalizado |
| `empleado_ide`, `empleado_codigo`, `empleado_nombre`, `empleado_dni` | ficha de Sigrid a la que corresponde; sin ficha (F-040), `empleado_ide` NULL y código/nombre del recurso; `empleado_dni` NULL si no hay DNI |
| `created_at_utc`, `created_by` | quién lo confirmó en Conciliar |
| `recurso_ide` (F-040) | recurso elegido en el portal (`res.ide`); NULL si se eligió por ficha. Sin ficha ni DNI es lo único que identifica a la persona |

Cuando Administración concilia un nombre una vez, los siguientes partes
con ese nombre casan solos. Nunca hay un alias sin `empleado_ide` ni
`recurso_ide` (lo impide sv4 al escribir).

### 5.4 `empleado_jornada` — excepciones de jornada (F-015)

**Nace vacía y se espera que siga así**: es para los trabajadores cuyo
régimen no cabe en el `candef` de Sigrid. Mientras no tenga filas, la
jornada de cada día se deriva del mapa `JORNADA_SEMANAL_POR_CANDEF`
(§4.3). Desde **F-016** las filas se mantienen desde el portal, en
**`/admin/jornadas`** (§5.4.1); antes se cargaban por SQL a mano. Una fila
mal formada se ignora, no cambia el reparto.

| Columna | Notas |
|---|---|
| `id` (PK autoinc) | |
| `dni_norm` (indexado) | DNI normalizado, la clave de identidad de la casa |
| `jornada_semanal` | `S` de la excepción; NULL si solo hay patrón |
| `h_lun`…`h_dom` (7) | patrón explícito de horas por día; manda entero y no se aplica la regla del resto |
| `desde`, `hasta` | vigencia ISO. `desde` **inclusivo**, `hasta` **exclusivo** (una vigencia «hasta el 31/07» se carga como `hasta = 2026-08-01`); `hasta` NULL = abierta |
| `origen` | `manual` (hoy) / `sigrid` / `sesame`: deja sitio a importarlas sin migrar el modelo |
| `nota` | |
| `is_active` | papelera lógica |
| `created_at_utc`, `created_by`, `updated_at_utc`, `updated_by` | auditoría |

La leen sv3 (cómputo de extras) y sv4 (avisos y KPI), cada uno con su
propio adaptador y su caché con TTL (`JORNADA_CACHE_TTL_S`). Si la lectura
falla, los dos siguen con la jornada derivada y dejan un WARNING: la tabla
es un accesorio, no puede tumbar ni la conciliación ni el portal.

#### 5.4.1 La pantalla `/admin/jornadas` (F-016, solo sv4)

Alta, edición, cierre, desactivación y reactivación de las filas de
`empleado_jornada`. Tres cosas que hay que saber antes de tocarla:

- **El humano nunca ve ni escribe `hasta`.** La pantalla habla de
  **«último día incluido»** y la conversión `hasta = último día incluido +
  1 día` ocurre solo en la capa web. Una vigencia que acaba el 31/07 se
  escribe *31/07* y se guarda como `hasta = 2026-08-01`. Ese criterio es
  el motivo de que la palabra «exclusivo» no aparezca en la interfaz: el
  error de un día de más o de menos en una vigencia es **silencioso**, no
  produce ningún fallo, solo un reparto de horas distinto.
- **Cerrar ≠ desactivar.** «Cerrar…» pone la fecha de fin y la fila sigue
  activa (es historia legítima: la excepción dejó de aplicar). «Desactivar»
  es la papelera lógica (`is_active = false`). Ningún endpoint borra: la
  papelera es lógica (semántica 8 de `docs/ARCHITECTURE.md`).
- **Un solape se rechaza, no se resuelve solo.** Si la vigencia que se
  intenta guardar pisa la de otra fila **activa** del mismo DNI, se
  responde 409 nombrando esa fila y **no se escribe nada**; la otra fila
  **nunca** se ajusta automáticamente. Dos vigencias **contiguas** (el
  `hasta` de una igual al `desde` de la otra) **no** solapan: es el caso
  normal de encadenar vigencias.

Otros detalles de operación:

- `origen` lo pone siempre el servidor y vale `manual`: no es un campo del
  cliente.
- El trabajador se elige en un selector con búsqueda por DNI y nombre que
  consume el endpoint ya existente `GET /api/sigrid/empleados`. Sin Sigrid
  cableado, el selector llega deshabilitado y queda el alta manual del DNI.
  Un DNI que no consta en Sigrid **se guarda igual** y sale un aviso.
- **Los cambios no se ven al instante en todas partes.** sv4 invalida su
  propia caché tras cada escritura, pero sv3 sigue con los datos anteriores
  hasta `JORNADA_CACHE_TTL_S` (600 s por defecto). La pantalla lo avisa de
  forma permanente, con los minutos calculados desde esa variable.
- Se apaga entera —página y endpoints— con `JORNADAS_ADMIN_ENABLED=false`.
  Mientras no exista F-008 (roles), puede entrar cualquier usuario
  autenticado del portal, igual que en el reencolado de mensajes poison.
- `created_by` / `updated_by` llevan el **principal de Easy Auth** de quien
  hizo el cambio (F-017). Hasta el despliegue de esa feature llevaban `NULL`
  —no `DEFAULT_REVIEWER`, como decía este documento: esa variable nunca
  llegó a configurarse en `ca-sv4-front`—. Ver «Corte de auditoría (F-017)».

### 5.5 `undo_log` — historial para DESHACER del portal

Solo la escribe y la lee **sv4**; sv3 la declara igualmente porque las dos
copias del ORM son gemelas y la base es una.

| Columna | Notas |
|---|---|
| `id` (PK autoinc), `created_at_utc` | |
| `action`, `description` | qué se hizo (reasignar, casar, editar horas/fecha/obra…) y cómo se le enseña al usuario |
| `payload` | estado ANTERIOR de las filas afectadas (registros/documento/alias) en JSON: es lo que permite restaurarlas |
| `undone` | si ya se deshizo |
| `actor` | quién lo hizo. **Ojo: hoy no la escribe nadie** — ver «Corte de auditoría (F-017)», punto 3 |

### 5.5 bis `dedicacion_bandeja` — bandeja de salida hacia dedicación (F-019)

Una fila por línea de un mensual que sv5 mandó a dedicación. La escribe
**solo sv4**, en la misma transacción que deja la línea en
`sigrid_estado = 'dedicacion'`; la **lee** la aplicación de dedicación con
su rol de aplicación y un `GRANT SELECT` sobre esta tabla y ninguna otra
(`infra/sql/01_dedicacion_lectura.sql`, lo ejecuta el humano). Es un
**contrato publicado**: no se cambia sin avisar a dedicación. Nunca se
borra; sin FK a `parte_registros` a propósito; sin nombres ni DNIs.

| Columna | Notas |
|---|---|
| `registro_id` (PK, sin secuencia) | = `parte_registros.id` |
| `version`, `vigente` | 1 al crear; +1 en cada cambio; `vigente = false` = retirada. Reaplicar el mismo resultado no la toca |
| `recurso_ide`, `codigo_mes` | el trabajador para dedicación (`res.ide`) y su código `M*` |
| `fecha_int`, `anio`, `mes` | fecha real de trabajo; índice `(anio, mes)` para leer por periodo |
| `obra_ide`, `obra_codigo`, `obra_empresa` | de la línea y de `parte_documents.empresa` (F-023) |
| `partida_ide`, `partida_cod` | nulos si no casó |
| `tipo`, `horas` | `normal`/`extra`/`incidencia`; horas tal cual (negativas y festivos incluidos) |
| `incidencia_codigo`, `incidencia_clase` | letra y clase `dia_completo`/`parcial` (`config/incidencias.yaml`) |
| `prueba` | `forzada_pruebas` del resultado de sv5 |
| `enviado_por`, `enviado_at_utc`, `retirado_por`, `retirado_at_utc`, `actualizado_at_utc` | autoría; `actualizado_at_utc` cambia con `version` |

«Retirar de dedicación» (botón de las vistas, `POST /api/dedicacion/
retirar`) deja la fila `vigente = false` con `version + 1` y la línea
libre; reaprobarla la vuelve a `vigente` con otra versión.

### 5.5 ter `reparto_pendiente` — reajuste del reparto de un día (F-046)

Una fila por propuesta de reajuste de un (recurso, día). La **crea sv3**
(`pendiente`) cuando el reparto ideal cambiaría líneas ya en Sigrid o de
parte aprobado; la **decide sv4** («Aplicar» / «Mantener lo registrado»)
por CAS sobre `estado`; sv3 la **materializa** tras aplicarse. Sin nombres
ni DNIs; toda `NOT NULL` lleva `server_default`; fuera de `undo_log` (no
hay deshacer en Sigrid).

**F-096**: `obsoleto` ya no lo escribe solo sv3. sv4 pasa a `obsoleto`,
por CAS desde `pendiente` o `rechazado`, el reparto del que una acción saca
una línea de `ids_grupo` (línea, parte, obra o trabajador a la papelera;
deshacer una celda o «Recuperar parte»; borrado definitivo de algo aún
activo), en la misma transacción y con los partes bloqueados; con un
`aplicando` la acción se rechaza (409). Lo anota en `resultado.anulado`
(`por`, `at_utc`, `accion`, `registro_ids`) sin borrar reservas ni la
respuesta de sv5, y pide un recálculo con motivo `anula_reparto`. Restaurar
la línea no resucita el anulado: sv3 propone otro si procede. Vaciar la
papelera no toca ningún reparto. sv3 escribe en `cambios.foto`, por id de
`ids_grupo`, las horas, el tipo de hora y el estado en Sigrid que dejó al
proponer, y no crea un `pendiente` si alguna de esas líneas ya está fuera;
«Aplicar» compara la foto (sin foto, los anteriores a F-096, solo lo de
F-046) dentro de una única transacción bloqueada.

| Columna | Notas |
|---|---|
| `id` (PK) | serie |
| `recurso_ide`, `fecha_int` | el grupo; índice `ix_reparto_pendiente_grupo` |
| `estado` | `pendiente` → `aplicando` → `aplicado` → `materializado`; `rechazado` → `mantenido`; `obsoleto` si el día cambia (sv3) o si una línea de `ids_grupo` sale del grupo (sv4, F-096). Índice `ix_reparto_pendiente_estado` |
| `firma` | sha256 del grupo (líneas, horas, `horas_orig`, estados, aprobación) |
| `cambios` | JSON `{ids_grupo, cambios[], foto}`: por línea, antes → después, tipo, obra, documento, estado en Sigrid y, si es una extra nueva, su código de hora extra; `foto` (F-096), por id del grupo, `{horas, tipo_hora, sigrid_estado}` que quedaron escritos al proponer |
| `resultado` | JSON: ids reservados para las extras nuevas (secuencia de `parte_registros`), la respuesta de sv5 y, si sv4 lo anuló (F-096), `anulado` |
| `error` | último error (sv5 rechazó o no respondió, o descuadre al materializar) |
| `decision`, `decidido_por`, `decidido_at_utc` | `aplicar` / `mantener`, quién (`_actor`) y cuándo |
| `creado_at_utc`, `actualizado_at_utc`, `materializado_at_utc` | trazabilidad |

### 5.5 quater `franquicia_ajuste` — ajuste de la franquicia de extras (F-056)

Una fila por (recurso, periodo de nómina): la línea de ajuste que resta la
franquicia X de las extras del mes (`ARCHITECTURE.md`, semántica 21). La
**crea y la cierra solo sv4**: la decisión del modal de aprobar o de la vista
de trabajador, por CAS sobre `estado` y con el índice único como barrera
del alta, y el cierre tras llamar a sv5. sv3 solo la declara (copia gemela
del ORM). X NO se guarda aquí, porque vive en el campo extendido del
recurso en Sigrid (`defext` tip 33, `cod` `10`; valor en `conext.valn`) que lee sv5:
`franquicia` es la X que usó sv5 en la última aplicación. Sin nombres ni
DNIs; toda `NOT NULL` lleva `server_default`; fuera de `undo_log` (no hay
deshacer en Sigrid).

| Columna | Notas |
|---|---|
| `id` (PK) | serie; da la synckey `partes:franquicia:<id>` de la línea en Sigrid |
| `recurso_ide`, `periodo` | `res.ide` y mes de nómina `YYYY-MM` (el del 15); índice ÚNICO `ux_franquicia_ajuste_periodo` |
| `fecha_int`, `obra_ide`, `obra_codigo`, `partida_ide`, `partida_cod` | día de ajuste, obra y partida; fijos una vez creado (solo se rellenan si la fila no tenía día) |
| `estado` | `decidido` → `aplicado` / `error`; `rechazado` («No ajustar»). Índice `ix_franquicia_ajuste_estado` |
| `decision` | `ajustar` / `no_ajustar` / `recalcular`: la última que cambió la fila |
| `franquicia`, `extras`, `ajuste` | X usada, E y A de la última aplicación (NULL hasta aplicar) |
| `hmores_ide`, `hmoide`, `parte_cod`, `resultado` | la línea y el parte en Sigrid, y la respuesta de sv5 (JSON) |
| `error` | motivo del último fallo (hasta 255) |
| `decidido_por`, `decidido_at_utc`, `aplicado_por`, `aplicado_at_utc` | quién (`_actor`) y cuándo |
| `creado_at_utc`, `actualizado_at_utc` | trazabilidad |

### 5.6 Datos que NO están en esta BBDD

- Los **partes de Sigrid** (`con`+`hmo` cabecera, `hmores` líneas) viven
  en el SQL Server de Sigrid (base `ruesma`); esta BBDD solo guarda la
  referencia (`sigrid_*`).
- Los **PDF** viven en SharePoint (aquí solo drive/item/URL).
- `sesame-api` (festivos/jornada, futuro) no persiste nada.

---

### 5.7 Corte de auditoría (F-017)

**Fecha de despliegue: ⛔ PENDIENTE: fecha de despliegue** (la rellena quien
despliegue; hasta entonces el corte no ha ocurrido todavía).

Hasta F-017, las escrituras del portal se firmaban con la variable
`DEFAULT_REVIEWER`, que **nunca se configuró** en `ca-sv4-front`. Consecuencia
comprobada contra la base real el 2026-08-20: **la auditoría del portal estaba
en blanco desde el primer despliegue**. No había un autor genérico que
convivir con los reales; había ausencia.

Desde F-017, cada escritura del portal se firma con el **principal de Easy
Auth** de quien hizo la petición (`X-MS-CLIENT-PRINCIPAL-NAME`, o el claim
preferido del token si aquélla no llega), normalizado a minúsculas y truncado
a 120 caracteres.

**El criterio del corte, que es lo que hay que recordar dentro de un año:**

> **`autor IS NULL` ⇔ «fila anterior al despliegue de F-017».**

Es exacto y no necesita que nadie haya guardado la fecha en ninguna tabla:
desde F-017 el portal **siempre** resuelve un autor no vacío, así que ninguna
fila nueva puede quedar en `NULL`. Vale para las columnas de autor de
`parte_documents`, `parte_registros`, `empleado_alias` y `empleado_jornada`.

**Las filas anteriores no se han tocado**: ni migración, ni `UPDATE`, ni valor
inventado. Rellenar esos `NULL` con cualquier nombre sería inventar una firma,
que no es migrar sino falsificar una auditoría. `NULL` ya dice la verdad.

Tres cosas que conviene saber al leer estos valores:

1. **`local:…` no es una persona.** Es una sesión de desarrollo: el portal
   arrancado en un puesto local, sin Easy Auth delante, escribiendo contra
   esta misma base. `local:<DEFAULT_REVIEWER>` si esa variable está puesta en
   ese puesto, o `local:sin-identidad` si no.
2. **`sin-identidad` (sin prefijo) es un incidente.** Significa que el portal
   estaba **desplegado** y la petición llegó **sin** cabecera de Easy Auth:
   la autenticación no está inyectando la identidad. Cada caso deja además un
   WARNING en el log. Si aparece en la base, hay que mirar la autenticación
   del portal, no la fila.
3. **`undo_log.actor` sigue en `NULL`, y el criterio del corte NO le aplica.**
   La columna existe desde F-010 pero **no la escribe nadie**: las
   operaciones que F-017 firma (borrados y alta manual) no generan filas de
   `undo_log`, y las que sí las generan (ediciones) nunca han pasado un
   actor. Es la única de las columnas de autor que no participa del corte;
   arreglarlo es trabajo de **F-018**, que es quien se ocupa del log de
   acciones.

Para comprobar el corte en la base:

```sql
-- Filas anteriores a F-017 (deben mantener el mismo recuento para siempre)
SELECT count(*) FROM parte_documents
 WHERE approved_at_utc IS NOT NULL AND approved_by IS NULL;

-- Quién ha firmado desde el corte
SELECT approved_by, count(*) FROM parte_documents
 WHERE approved_by IS NOT NULL GROUP BY approved_by ORDER BY 2 DESC;
```

Para ver qué identidad está resolviendo el portal **sin escribir ninguna
fila**, está `GET /whoami`: devuelve el actor, por qué rama salió, si el
proceso se considera desplegado y por qué señal.

## 6. Recursos de Azure

### 6.1 Resource group propio: `rg-partes-dev` (spaincentral)

| Recurso | Nombre | Función |
|---|---|---|
| Container Apps Environment | `cae-partes-dev` | aloja los 5 servicios |
| Container App | `ca-sv1-poller` | sv1, min/max 1 |
| Container App | `ca-sv2-extraccion` | sv2, KEDA sobre `q-extraccion`, min 0 |
| Container App | `ca-sv3-persistencia` | sv3, KEDA sobre `q-persistencia`, min 0 |
| Container App | `ca-sv4-front` | sv4, **ingress externo** + Easy Auth (Entra) |
| Container App | `ca-sv5-transfer` | sv5, **ingress interno** (solo CAE), allow-insecure para HTTP, min/max 1 |
| Storage Account | `stpartespt7m3` | colas `q-extraccion`, `q-persistencia` (+ blobs de tránsito) |
| Key Vault | `kv-partes-pt7m3` | secretos (ver 6.4) |
| Managed Identity | `id-partes-dev` | pull del ACR (`--registry-identity`) + `keyvaultref` de secretos |
| Log Analytics | `log-partes-dev` | logs de los Container Apps |

Portal: `https://ca-sv4-front.yellowplant-2add9c3e.spaincentral.azurecontainerapps.io`

Tags obligatorios (Azure Policy acens): `acens-customer=Construcciones-Ruesma`,
`acens-environment=dev`, `acens-project=partes`, `acens-responsable-so-app=pgris`.

### 6.2 Recursos REUTILIZADOS de otros RG

| Recurso | Nombre | RG | Uso desde partes |
|---|---|---|---|
| Container Registry | `acralbaranesdev` | `rg-albaranes-dev` | imágenes `sv1-partes:latest` … `sv5-partes:latest` (build con `az acr build`) |
| PostgreSQL Flexible | `psql-albaranes-rs9k2` | `rg-albaranes-dev` | BBDD **`partes`** (esquema §5) |
| Function App | `func-sigridapi-dev-huyke` | `rg-sigrid-dev-data-api` | **sigrid-api**: pasarela SQL al Sigrid on-premises (VPN). sv3 lee (`ruesma_rep`/`ruesma`); sv5 escribe (SOLO base `ruesma`) |

### 6.3 Servicios externos

| Servicio | Uso |
|---|---|
| Microsoft Graph | sv1: buzón `partes@ruesma.es` · sv3: subida de PDF a SharePoint |
| Google Gemini | sv2: extracción estructurada de los partes |
| Entra ID | Easy Auth del portal sv4 (app registration propia) |
| Sigrid (SQL Server on-prem, `<ip-vpn-sigrid>` vía VPN) | destino final, a través de sigrid-api |

### 6.4 Secretos (Key Vault `kv-partes-pt7m3`, vía `keyvaultref` + MI)

Claves de Graph (client/secret del app registration), clave de Gemini,
contraseña de PostgreSQL, `SIGRID-API-FUNCTION-KEY` (function key de
sigrid-api; sv5 la referencia como secreto `sigrid-key`).

### 6.5 Infraestructura como scripts (`partes-infra`)

PowerShell 5.1 (encoding cuidado: sin BOM; `00_vars` LF, resto CRLF):

- `00_vars_partes.ps1` · variables + mapa `$IMG` (fuente única de tags).
- `00_capps_vars_partes.ps1` · MI, KV_URI, URLs de queue/blob, SIGRID_*.
- `fase1_infra_partes.ps1`, `create_capps_partes.ps1`,
  `create_sv1_poller.ps1`, `create_sv4_front.ps1`,
  `create_sv5_transfer.ps1`, `setup_sv4_easyauth.ps1`,
  `add_secrets_partes.ps1`.
- `build_images_partes.ps1` · robocopy a contexto temporal + `az acr build`
  con `manifests/svN/{Dockerfile,requirements.txt,.dockerignore}`.
- `redeploy_partes.ps1` · rebuild + revisión nueva (`--revision-suffix`)
  en orden seguro **sv2 → sv3 → sv5 → sv4 → sv1** (productor el último,
  sv5 antes que su consumidor sv4).

### 6.6 Variables de entorno relevantes por servicio (Container App)

| Servicio | Claves principales |
|---|---|
| sv1 | Graph (tenant/client/secret ref), buzón, QUEUE_URL |
| sv2 | GEMINI (secreto), colas, prompts/schema |
| sv3 | PG (host/db/user/secret), Graph SharePoint, SIGRID_API_BASE_URL + function key (lectura), colas, `EMPRESAS_MEMBRETE_PATH` (opcional; por defecto la tabla versionada `config/empresas_membrete.yaml`). `SIGRID_EMPRESA` ya no se usa (F-023): si sigue definida, se ignora |
| sv4 | PG, SIGRID_API_*, `TRANSFER_BASE_URL` (=fqdn interno de sv5) + `TRANSFER_TIMEOUT_S=120`, Easy Auth, `MOVER_CIZ=false` por defecto, `true` en producción desde el 2026-10-25 (F-060; `true` decide la racha con la ventana y manda `racha_registro_ids`; F-062: marca el inicio con `ciz_mismo_dia` y le manda su tramo delante, §4.4; se enciende DESPUÉS que en sv5 y se apaga ANTES; fuera del manifiesto, se cambia con `az containerapp update`), `MOVER_INICIO=false` por defecto (F-085; `true` deja la línea del inicio recolocado `omitido · inicio_movido` y no avisa `racha_desordenada` a ese inicio, §4.4; DESPUÉS que en sv5) |
| sv5 | SIGRID_API_BASE_URL, `SIGRID_API_FUNCTION_KEY` (secretref), **`SIGRID_API_DATABASE=ruesma`** (nunca la réplica), `SIGRID_EMPRESA` (inerte desde F-023: la empresa de la cabecera es la de la obra), `OBRA_PRUEBAS_FORZAR=false` (·true = pruebas·), `OBRA_PRUEBAS_COD=0404`, `MARCA_PRUEBAS=PRUEBA-IA`, `MENSUALES_A_DEDICACION=false` (F-019; `true` manda las horas de los mensuales a dedicación, §3.5), `MOVER_CIZ=false` por defecto, `true` en producción desde el 2026-10-25 (F-060; `true` mueve el CIZ de una racha con un `UPDATE` en vez de escribir otro; F-062: el inicio marcado escribe su CI* y un CIZ `partes:<id>:ciz` el mismo día, §4.4; va con el de sv4: apagar los dos es la vuelta atrás; fuera del manifiesto, se cambia con `az containerapp update`), `MOVER_INICIO=false` por defecto (F-085; `true`, con `MOVER_CIZ`, mueve hacia atrás el inicio ya escrito de una racha con el mismo `UPDATE` en vez de escribir otro CI\*, §4.4; ANTES que en sv4), `FRANQUICIA_CAMPO_EXT` (F-056; vacío por defecto = franquicia `apagada`, sin leer nada; el `cod` del campo extendido de recurso con la franquicia X, `10` al activarla (M4); un código malo, una definición de tip 33 que falte o sobre, o un `camtip` que no sea número entero es `no_disponible`, con WARNING, y sv5 arranca igual; `/health` dice `apagada` o `configurada`), API_PORT=8005 |

---

## 7. Reglas de negocio importantes (resumen)

- **Identificación de trabajadores por DNI** en todo el sistema; nombre
  solo como último recurso (con alias aprendidos). DNI leído canónico (8
  dígitos). Desde F-036 el trabajador se casa contra los **recursos
  persona** (`res.cla = 1`) de la empresa del parte; quien no tiene ficha
  de empleado queda casado por su recurso (`recurso_dni`/`recurso_nombre`).
- **Horas extra**: solo se registran en Sigrid si el recurso tiene código
  HE en su ficha (`reshor`); el exceso sobre la jornada (`candef`) se
  separa automáticamente como extra en la conciliación.
- **Incidencias sin horas** (can=0) y **solo inicio/fin de racha** (CI* /
  CIZ); intermedios ni se registran — Sigrid pinta el tramo. Desde F-060,
  con `MOVER_CIZ` encendido en sv4 y sv5, el CIZ de una racha se mueve
  (UPDATE) en vez de duplicarse (§4.4); desde F-062, el inicio escribe su
  CI* y un CIZ el mismo día y es ese CIZ el que se mueve.
- **Parte mensual por obra**: código `PT<AA>/NNNNN`; las líneas llevan
  synckey para idempotencia y detección de pisados.
- **Papelera** en todo (documentos y líneas): borrado lógico recuperable.
- **Mes natural vs mes nómina** en las vistas de matriz.
- sv5 **una réplica** (MAX(ide)+1 con UPDLOCK) y **base `ruesma`** (la
  réplica `ruesma_rep` no admite escritura).

## 8. Operativa

- **Despliegue**: cambiar código → `.\redeploy_partes.ps1 -Solo svX`
  (el código va horneado en la imagen; reiniciar no basta).
- **Logs**: `az containerapp logs show -n <app> -g rg-partes-dev --tail 60`.
- **Pruebas de escritura**: `prueba_escritura_sigrid.py` (fases
  `verificar` / `limpiar [--ejecutar]`, mes en CONFIG) contra la obra
  0404 con marca `PRUEBA-IA`.
- **Colas atascadas**: los workers a min 0 despiertan con mensajes; para
  depurar, subir temporalmente `--min-replicas 1`.

## 9. Pruebas en local

Todo el sistema puede ejecutarse en el PC de desarrollo (Windows +
PyCharm, Python 3.12, un venv por proyecto). Cada servicio arranca con
`python main.py` y lee su `.env` (nunca versionado; hay `.env.example`).

### 9.1 Qué apunta a dónde en local

En local NO se levanta ni Sigrid ni una nube paralela: los servicios
apuntan a los MISMOS backends que en Azure, con dos salvedades de
seguridad (BBDD y modo pruebas):

| Dependencia | En local |
|---|---|
| PostgreSQL | La BBDD `partes` del servidor de Azure (regla de firewall con tu IP, `MY_IP` en la infra) — o un PG local si se prefiere aislar |
| sigrid-api | La Function App real por Internet (function key en `.env`); las LECTURAS pueden ir a la réplica; la ESCRITURA de sv5 siempre a `ruesma` |
| Graph / Gemini | Las credenciales reales de desarrollo |
| sv4 → sv5 | `TRANSFER_BASE_URL=http://127.0.0.1:8005` en el `.env` de sv4 |

### 9.2 Arranque típico de una sesión de trabajo (portal + registro)

```powershell
# consola 1 — sv5 (registro en Sigrid), puerto 8005
cd C:\Users\pgris\PycharmProjects\partes-transfer
# .env: SIGRID_API_*, y OBRA_PRUEBAS_FORZAR=true mientras se prueba
python .\main.py

# consola 2 — sv4 (portal)
cd C:\Users\pgris\PycharmProjects\partes-front
python .\main.py
# navegador → http://127.0.0.1:<puerto sv4> · Ctrl+F5 tras cambiar JS/CSS
```

En el arranque de sv4 debe verse `[transfer][wiring] CABLEADO
base_url=http://127.0.0.1:8005`; si sale `DESHABILITADO`, falta la
variable y los botones de aprobar no aparecen.

Los workers (sv2/sv3) se arrancan igual (`python .\main_worker.py`) solo
cuando toca probar extracción/conciliación; consumen las colas de Azure,
así que un correo reenviado a `partes@ruesma.es` (o un mensaje inyectado
con `enqueue_test.py` desde la infra) los alimenta también en local.

### 9.3 El modo pruebas y el ciclo con Sigrid

Para probar el registro SIN tocar obras reales, sv5 tiene el **modo
pruebas** (`OBRA_PRUEBAS_FORZAR=true` en su `.env`): toda escritura se
desvía a la obra **0404** y las líneas llevan la marca `PRUEBA-IA` en
`hmores.tex`. El ciclo completo:

```powershell
cd C:\Users\pgris\PycharmProjects\partes-transfer
# ANO, MES en el bloque CONFIG del script (un mes por pasada)
python .\prueba_escritura_sigrid.py verificar          # ¿qué hay escrito?
python .\prueba_escritura_sigrid.py limpiar            # dry-run de los DELETE
python .\prueba_escritura_sigrid.py limpiar --ejecutar # borra lo PRUEBA-IA
```

`limpiar` borra las líneas con la marca y la cabecera del parte si la
descripción la lleva y queda vacía. La validación visual se hace en la
ficha del parte en Sigrid (pestañas «Líneas de detalle» — las líneas
físicas — y «Vista calendario» — que PINTA los tramos de incidencia
entre inicio y fin, no una línea por día).

Para pasar a comportamiento real en local: `OBRA_PRUEBAS_FORZAR=false`
en el `.env` (o borrar la línea: el defecto ya es false) y reiniciar sv5
— limpiando antes la 0404.

### 9.4 Validaciones antes de desplegar (convención del proyecto)

Todo cambio entregado pasa, como mínimo:

- `python -m py_compile <archivos.py>` (sintaxis Python),
- `node --check static/app.js` (sintaxis JS del portal),
- parseo Jinja2 de las plantillas tocadas,
- prueba funcional del caso concreto (a menudo con SQLite en memoria
  para el repositorio, o un upstream simulado para clientes HTTP),
- y en PowerShell, revisión de los pitfalls conocidos (`${var}:` en
  cadenas, backticks con espacios, encoding BOM/CRLF correcto).

El código va horneado en la imagen: en Azure un cambio exige
`redeploy_partes.ps1 -Solo svX` (build + revisión nueva); en local basta
reiniciar el `python main.py` (y Ctrl+F5 si hubo estáticos).

## 10. Hoja de ruta

- Cola `q-transfer` para aprobación asíncrona (Tanda 5).
- Integración **sesame-api**: festivos reales por trabajador y jornada
  (sustituye a la librería `holidays` y al candef como jornada teórica);
  aviso al registrar horas en festivo/domingo.
- Congelar registros aprobados (F3) y endurecer requisitos faltantes (F4).
- `GRAPH_KEY` a Key Vault donde falte (F5); revisión del prompt sv2
  (J.310 rev.1); `tipo_hora_resolver` con `auxhor.ext` para variantes HE%.

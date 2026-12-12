<!-- progress/spec_F-092.md -->
# Resumen de la spec · F-092 Entrada de partes robusta

Spec: `specs/F-092-entrada-de-partes-robusta/` (requirements 129 líneas, 33 requisitos vivos:
R1–R19 y R30–R43; design 237; tasks 22 tareas vivas). Escrita por el spec-author el 2026-12-11.

**Estado: APROBADA por el humano el 2026-12-11, con una restricción.** Sus palabras: «ok a todo,
pero no recuperes lo que no se ha procesado, ya lo han hecho a mano».

## Enmienda del 2026-12-12 (PARADA 2, corrige la D1)

OK del humano a todo salvo la D1: «1.8 debería casar con CI.8 o CI.08. CI es un capítulo esperado, no existe C nunca».
`C1` es siempre `CI` mal leído y cada grupo detrás son dos dígitos, a veces con el 0 omitido o con
una letra (`2A` = `02A`). «C1.8» vale lo mismo que `CI.8` y `CI.08`, nunca `CI.1.8`. Se retira el
paso (c) y quedan dos: literal → forma. La línea «C1.8» de la 0721 seguirá en blanco.

## Enmienda de aprobación del 2026-12-11 (no se recupera nada)

F-092 no recupera ni reprocesa nada de lo que falló el 2026-12-11. Sin renumerar:
- **Sale la reparación entera**: sección C de requisitos (R20–R29), design §5, T1–T4, T22 (M1),
  la herramienta de consola, su módulo y sus tests, y sus menciones en R43, en la mutación
  (T19), en los riesgos (el plazo y la ampliación de la purga de blobs ya no hacen falta) y en
  la lista de ficheros.
- **M2 deja de ser tarea (T23)**: el parte 9b19671c (0726) y el borrado de la línea 26190 (0702)
  no son de la feature; **quedan a criterio del humano en el portal**. Las 8 fotos de la cola de
  fallidos no se reencolan (ya estaba así).
- **Se queda la alerta `partes-sv3-sin-pdf`**: avisa de que un parte se ha guardado sin PDF y no
  recupera nada.
- **Se queda R10**: la pasada normal de la ingesta casa las líneas ya guardadas y no congeladas.
  No es recuperar: es el funcionamiento de hoy con la regla nueva.
- **Decisiones**: D1 (a), D5 (a), D6 (a), D9 (a); D7, solo al correo del humano; D4, no se
  recupera nada (ni herramienta ni reintento), solo la alerta.
- **Pendiente del líder** (no lo toca el spec-author): el título y la descripción de la ficha en
  `harness/features.json` siguen hablando de la reparación.

## Enmienda del 2026-12-11 (correcciones del humano)

Sus palabras: «1, normalizar para casar. convertir eso a CI.08 y en las partidas de sigrid,
convertir CI.8 a CI.08. mejora el match. 2 si es jpeg o png debe poder leerlo, no solo pdfs».
- **Partida**: la tolerancia `L`/`1` se sustituye por una **forma normalizada de los dos lados**
  (lo leído y la hoja). Sección A de requisitos nueva (R1–R10) y design §3. La D1 anterior deja
  de existir; la D1 de ahora es solo «C1.8 se lee como CI.1.8» (corregida el 2026-12-12: es `CI.08`).
- **Fotos**: requisito expreso R11 (`.jpeg`, `.jpg` y `.png` se leen como un PDF, declare el
  correo el tipo que declare) con prueba de la cadena sv1 → sv2 → sv3. D2 y D3, decididas.
- **Conexiones**: D8 decidida (350, servidor fijo en `Standard_B2s`).
- M0 hecha; M4, primera parte hecha.
- El resto de requisitos se renumera (los antiguos R8–R39 son R12–R43).

**Qué se hace:** cuatro arreglos pequeños y un paso de operación. sv3 casa las partidas leídas como
«CT.1.8», «CJ.1.8», «Cl.01.08» o «CI1.9» normalizando lo leído y la hoja, y archiva las fotos con
su extensión; sv2 manda las fotos al proveedor con su tipo real aunque Graph diga
`application/octet-stream`; `add_secrets_partes.ps1` deja de estropear el JSON, lo valida y
admite cargar un solo secreto; y tres alertas de Azure Monitor avisan por correo si el lector se
cae o si un parte se guarda sin PDF. Las conexiones no llevan código: `max_connections` sube a
350 y queda como paso de operación. De lo que falló el 2026-12-11 no se recupera nada.

## Por punto

1. **Partida** (sv3, `partida_conciliador.py` y `fetch_registros_para_partida`). Dos pasos, y
   el segundo solo si el primero no encontró NINGÚN candidato:
   - (a) lo literal de hoy (`norm_cod`);
   - (b) la forma normalizada de lo leído contra la de cada hoja: `C` + una de `I`, `L`, `1`,
     `J`, `T`, `|` al principio vale por `CI`; lo que va pegado detrás se separa («CI1.9» =
     «CI.1.9»); y los ceros de la izquierda se quitan también en los grupos mixtos («CI.03A.1»
     = «CI.3A.1»). Igualdad única y, si no, prefijo único; más de una hoja, en blanco;
   - (c) retirado el 2026-12-12 (D1): «C1.8», «Cl.8», «CT.8» y «C18» casan por (b) con `CI.8` o
     `CI.08` y, si la obra no tiene esa hoja, quedan en blanco.
   Con las hojas de la 0720 y la 0721: casan «CT. 1. 8», «CT.1.8», «CT. 1. 3», «CT.2.8»
   y «CI1.9»; no casan «C1.8», «CT 0 10», «CJ28» ni «C.1.2.8» (no hay hoja que les corresponda). `CD`,
   `CP`, `CO`, `C04.01`, `CD1`, `CI0.01.01` y los numéricos no cambian. `norm_cod` y
   `clave_partida` no se tocan; `obras_agrupadas.py`, tampoco.
   **Líneas congeladas.** Hoy la pasada de partidas SÍ repasa las congeladas (no las filtra ni
   lee su estado). La regla nueva no les da una partida que no tengan: una registrada y en
   blanco con «CT. 1. 8» sigue en blanco. Pero si la regla nueva encuentra justo la partida que
   la línea ya tiene, la conserva: sin eso, una línea casada por la regla nueva y registrada
   después volvería a quedar en blanco en la pasada siguiente. Criterio: `esta_congelado` de sv3
   (parte aprobado, o línea encolada, registrada o en dedicación).
2. **Fotos** (sv2 `extract_parte_pipeline.py`; sv3 `sharepoint_parte_storage.py`). `.jpeg`,
   `.jpg` y `.png` se leen igual que un PDF, venga como venga el tipo en el correo. El tipo se
   decide así: el declarado si es `image/jpeg|png|webp`; si no, la extensión (sin distinguir
   mayúsculas); si no, `image/jpeg`. sv3 archivaba todo como `.pdf` (`foto.jpeg.pdf`, que
   SharePoint no abre): ahora conserva la extensión de imagen. Prueba de la cadena con una
   fixture común y un test por servicio (sv1 admite y encola, sv2 manda el tipo, sv3 archiva),
   con jpeg y png. **PNG lo soportan todas las piezas**: sv1, los tres adaptadores de proveedor
   de sv2, sv3 con el arreglo y la vista previa del portal. Límites que siguen igual: una foto
   no pasa por la conversión y el giro que sí tiene el PDF; una imagen incrustada en el cuerpo
   del correo se descarta; `.heic` no se admite.
3. **Reparación**: retirada el 2026-12-11 (el humano: ya lo han hecho a mano). Ni herramienta
   ni reintento automático; de un parte guardado sin PDF solo avisa la alerta del punto 5.
4. **Secretos** (`infra/add_secrets_partes.ps1` y `lib_secretos_partes.ps1`). `-Solo GRAPH-KEY`
   carga uno; valida la forma antes de subir (JSON con sus tres claves); sube por la API REST
   del Key Vault, sin `--value` ni fichero; relee y compara, y si no coincide restaura el valor
   anterior. `-SoloValidar` prueba sin subir. Nunca imprime valores.
5. **Aviso** (`infra/alertas_partes.json` y `add_alertas_partes.ps1`). Tres reglas sobre los
   logs que ya existen: 3 o más arranques de sv1 en 30 min, 5 o más ciclos fallidos de sv1 en
   15 min, y un «SharePoint fallo (se guarda sin URL)» de sv3 (`partes-sv3-sin-pdf`: avisa de
   que un parte se ha guardado sin PDF, no lo recupera). Simula por defecto; `-Aplicar` las
   crea. Avisan solo al correo del humano (D7). Hoy no existe ningún aviso de esto: la campana del portal cuenta partes con problemas y
   `/api/admin/poison` solo mira las colas de sv5.
6. **Conexiones**. Decidido por el humano el 2026-12-11: servidor fijo en `Standard_B2s` y
   `max_connections` a 350. El parámetro lo lanza el líder con su orden; solo entra en vigor al
   reiniciar, y el reinicio lo decide el humano (M5). En código, nada: limitar los pools es lo
   contrario de lo pedido y la pasada de sv3 necesita varias conexiones a la vez.

## Decisiones (todas tomadas)

| Decisión | Opciones | Recomendado | Decidido |
|---|---|---|---|
| D1 Cómo se lee «C1.8» | (a) como `CI.1.8` (el 1 hace de capítulo); (b) queda en blanco; (c) como `CI.08`: `C1` es `CI` mal leído | (a) | (c) (humano, 2026-12-12, PARADA 2; corrige la (a) del 2026-12-11) |
| D2 Dónde se corrige el MIME de las fotos | Ya decidida | — | sv2, y `.jpeg`, `.jpg` y `.png` se leen como un PDF (humano, 2026-12-11) |
| D3 Foto archivada en SharePoint | Ya decidida | — | sv3 conserva la extensión de imagen (humano, 2026-12-11) |
| D4 Partes sin PDF | (a) herramienta de consola reutilizable más la alerta `partes-sv3-sin-pdf`; (b) además, reintento automático en sv3 | (a) | Ninguna de las dos: no se recupera nada, ni herramienta ni reintento; solo la alerta `partes-sv3-sin-pdf` (humano, 2026-12-11: «ya lo han hecho a mano») |
| D5 Cómo sube el secreto el script | (a) API REST del Key Vault: ni disco ni línea de comandos; (b) fichero temporal sin BOM y `--file`, borrado siempre | (a) | (a) (humano, 2026-12-11) |
| D6 Aviso de lector caído | (a) Azure Monitor sobre los logs que ya hay, sin tocar sv1; (b) lo mismo más un latido en sv1 y una regla de ausencia; (c) aviso en el portal | (a) | (a) (humano, 2026-12-11) |
| D7 A quién avisa | Lo decide el humano: direcciones que recibe `add_alertas_partes.ps1` por `-Correos` o por su copia local; nunca en el repositorio | — | Solo al correo del humano, pasado por `-Correos` o por la copia local; nunca escrito en el repositorio (humano, 2026-12-11) |
| D8 `max_connections` del servidor compartido | Ya decidida | — | 350, con el servidor fijo en `Standard_B2s` (humano, 2026-12-11) |
| D9 Una feature o dos | (a) una, con los guiones urgentes primero (reparación, secretos, alertas) y después sv2 y sv3; (b) partirla: F-092 con lo urgente y otra con partida y fotos | (a) | (a) una feature (humano, 2026-12-11); sin la reparación, el orden es secretos, alertas, partida, fotos y documentación |

Notas a las decisiones:
- D1: la (a) se implementó el 2026-12-11 y el humano la corrigió el 2026-12-12 en la PARADA 2.
- D4: las opciones eran las de la propuesta; el humano eligió no recuperar nada.
- D5: el README de `infra/` promete que los secretos no se escriben en disco; (a) lo mantiene.
- D6: (a) cubre el bucle de reinicios del 2026-12-11 y un token que caduca con sv1 en marcha.
  No cubre un sv1 colgado que no escribe nada; eso es (b), que añade sv1 a la feature y al
  despliegue.
- D8: no es una decisión abierta. Con 350 quedan 335 conexiones útiles (hoy 35). Datos del
  servidor: `shared_buffers` 1 GB, `work_mem` 4 MB, memoria media del 50–56 % y picos del 80 %.
- D9: una sola feature; la opción hablaba de la reparación, que ya no está.

**¿Cruza la frontera del proyecto?** Sí. Recursos nuevos de Azure en `rg-partes-dev` (un grupo
de acción y tres reglas de alerta) y un paso de operación sobre el servidor compartido
`psql-albaranes-rs9k2`. Se actualiza `azure-apps/partes.md` (T18, commit aparte, sin push).

**Aviso para el humano:** `azure-apps/datamart_seg_anual.md` («Dónde vive el dato») sigue
diciendo que el `B2s` es temporal y que se volverá a `B1ms`. Contradice lo decidido hoy; es de
otro proyecto y F-092 no lo toca: lo tiene que corregir su dueño.

**Ficheros.** Crear: `infra/lib_secretos_partes.ps1`, `infra/alertas_partes.json`,
`infra/add_alertas_partes.ps1`, la fixture `tests/fixtures/f092_fotos.json` y nueve ficheros de
test (uno en sv1). Modificar: `partida_conciliador.py`, `sqlalchemy_parte_repository.py` y
`sharepoint_parte_storage.py` (sv3), `extract_parte_pipeline.py` (sv2),
`infra/add_secrets_partes.ps1`, `infra/README_partes.md`, `docs/ARCHITECTURE.md`. No se tocan el
código de sv1, sv4, sv5, `obras_agrupadas.py`, el esquema, los pools ni
`blob_lifecycle_partes.ps1`; ningún fichero de producción nuevo en los servicios.

**Orden.** Secretos (T5–T6); alertas (T7–T8); partida (T9–T11); fotos (T12 cadena, T13–T14 MIME
en sv2, T15–T16 archivo en sv3); documentación (T17–T18); T19 mutación; T20–T21 y T24–T27
manuales; T28 `init.sh`. T1–T4, T22 y T23, retiradas. Despliegue, cuando lo pida el humano:
`redeploy_partes.ps1 -Solo sv2` y después `-Solo sv3`. Los guiones de `infra/` no necesitan desplegar.

**Riesgos:**
- La normalización casa líneas ya guardadas y no congeladas de cualquier obra en la primera
  ingesta tras desplegar. Lo literal gana siempre; dos hojas con la misma forma, en blanco.
- No se arregla: un número mal leído (1.13 por 1.10, 2 de las 43 correcciones medidas) ni elegir
  la hoja más específica cuando lo leído es prefijo de varias (6 de las 43).
- Un parte que se guarde sin PDF se queda sin él: F-092 solo avisa. Lo que falló el 2026-12-11
  no se recupera (decisión del humano); la purga de blobs sigue en sus 14 días, sin tocar.
- `max_connections` no entra en vigor hasta reiniciar el servidor compartido, y el reinicio
  corta unos minutos a albaranes, porcentajes, facturas, datamart, dedicación y postventa.
  Con picos de memoria del 80 %, conviene mirar la memoria los días siguientes: 350 es un
  techo, no el uso esperado.
- Sin comprobar, porque no se ha tocado Azure ni producción: que PowerShell 5.1 quite las
  comillas es una hipótesis (el arreglo no depende de ella: el valor ya no pasa por la línea
  de comandos y se compara al releerlo); las versiones de API de la plantilla; y el coste de
  las alertas (orientativo: uno o dos euros al mes por regla).

## Verificaciones manuales

- **M0 · líder, solo lectura. HECHA el 2026-12-11.** Resultado: desde la obra 0672 las hojas
  empiezan por `CI` (4.206 en 60 obras), `CP` (715), `CD` (119), `CI0` (34, obra 0694), `C0` (9,
  obra 0673), `CD1`, `CD2` o `CO`; ninguna por `CL`, `C1`, `CJ` ni `CT`, y ninguna es
  `CI.<número>` a secas. De 43 correcciones a mano con letra (40 `CT`/`CJ`, 3 `C1`), la regla da
  la misma partida que eligió la persona en 35 (medido el 2026-12-11 con el paso «capítulo», retirado
  el 2026-12-12; no se ha repetido). En blanco hoy: «CT. 1. 8», «CT.1.8», «CT. 1. 3»
  y «CT 0 10» (0720, ya registradas: siguen en blanco), «C1.8», «CT.2.8», «CJ28» y «C.1.2.8»
  (0721) y «CI1.9» (sin obra). **Se repite tras desplegar sv3 y la siguiente ingesta** (T21):
  ```sql
  SELECT r.obra_codigo, r.partida, r.sigrid_estado, count(*) AS lineas
  FROM parte_registros r JOIN parte_documents d ON d.id = r.document_id
  WHERE d.is_active AND r.partida_match_method = 'sin' AND COALESCE(r.partida, '') <> ''
  GROUP BY 1, 2, 3 ORDER BY 1, 2;
  ```
  De la 0721 solo tiene que desaparecer «CT.2.8», si no está congelada; «C1.8» sigue (es `CI.08` y
  la obra no tiene esa hoja), igual que las registradas de la 0720.
- **M1: retirada el 2026-12-11** (el humano: ya lo han hecho a mano).
- **M2: retirada como tarea el 2026-12-11.** El parte 9b19671c (0726) y la línea 26190 (0702)
  **quedan a criterio del humano en el portal**; F-092 no los toca. Las 8 fotos de
  `q-extraccion-poison` no se reencolan: sus días ya entraron en otro PDF y se duplicarían.
- **M3 · humano.** `. .\00_vars_partes.ps1` y `.\add_secrets_partes.ps1 -Solo GRAPH-KEY
  -SoloValidar`: con el JSON bueno dice que vale; con el mismo texto sin comillas lo rechaza.
- **M4 · humano. Primera parte HECHA el 2026-12-11**: la regla de reinicios habría saltado
  (tramos de 30 min con 10, 6, 6, 6 y 4 arranques; un día normal, 0 o 1). La consulta, por si se
  quiere repetir, y lo que falta (simulación y alta):
  ```
  $WS = az monitor log-analytics workspace show -g rg-partes-dev -n log-partes-dev --query customerId -o tsv
  az monitor log-analytics query -w $WS --analytics-query "ContainerAppConsoleLogs_CL | where TimeGenerated between (datetime(2026-12-11) .. datetime(2026-12-12)) | where ContainerAppName_s == 'ca-sv1-poller' and Log_s has 'Arranque email-partes-ingestor' | summarize arranques = count() by bin(TimeGenerated, 30m) | order by TimeGenerated asc" -o table
  .\add_alertas_partes.ps1 -Correos "<correo del humano, D7>"
  .\add_alertas_partes.ps1 -Correos "<correo del humano, D7>" -Aplicar
  ```
  Azure manda un correo de alta a la dirección del grupo. El correo no se escribe en ningún
  fichero versionado: va por `-Correos` o por `$ALERTA_CORREOS` de la copia local.
- **M5 · el reinicio lo decide el humano; a una hora de poco uso y fuera de la carga nocturna
  del datamart.** El parámetro a 350 ya lo ha lanzado el líder con su orden; falta reiniciar:
  ```
  az postgres flexible-server restart -g rg-albaranes-dev -n psql-albaranes-rs9k2
  ```
  Comprobación posterior, de solo lectura, en una sesión contra el servidor: `SHOW
  max_connections;` tiene que dar 350, y `SELECT datname, count(*) FROM pg_stat_activity WHERE
  datname IS NOT NULL GROUP BY 1 ORDER BY 2 DESC;` tiene que volver a mostrar sesiones de cada
  base. El portal de partes abre una obra. Vuelta atrás:
  ```
  az postgres flexible-server parameter set -g rg-albaranes-dev -s psql-albaranes-rs9k2 -n max_connections --value 50
  az postgres flexible-server restart -g rg-albaranes-dev -n psql-albaranes-rs9k2
  ```
- **M6 · humano, tras desplegar sv2 y sv3.** Enviar al buzón una foto `.jpeg` y otra `.png` de
  un parte de la obra de pruebas 0404: las dos entran, se ven en el portal y «Abrir en
  SharePoint» abre cada imagen; los partes, a la papelera. Y la repetición de M0.

**Fuera de alcance:** el orden del parte de Delegación (es de porcentajes); `.webp` en la vista
previa del portal (sv4); adjuntos sin extensión; otras confusiones de lectura («0» por «O»,
«I» suelta por «1», «CJ28», «C.1.2.8»); fotos `.heic` o incrustadas en el cuerpo del correo; el
giro de las fotos; recuperar o reprocesar lo que falló el 2026-12-11 y el reintento automático
del archivo (D4); el latido de sv1; una alerta de
conexiones sobre el servidor compartido; avisar de una `GRAPH_KEY` mal formada desde los
servicios (tres copias de `token_provider.py`).

**Nivel de rigor:** `critico`. Disparador 3 (seguridad): `infra/add_secrets_partes.ps1` maneja
los secretos del Key Vault. El disparador 2 ya no se cita por la reparación (retirada): de él
solo queda el paso de operación sobre el servidor compartido `psql-albaranes-rs9k2` (M5), que
no lleva código.

Esto sustituyó a la PARADA 1: el OK del humano del 2026-12-11 aprueba la spec y el plan, con la
restricción de arriba.

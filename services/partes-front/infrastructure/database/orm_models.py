# infrastructure/database/orm_models.py
"""ORM de partes de trabajo (SQLAlchemy 2.0).

Modelo real (un documento = un parte DIARIO de una obra, con varios
empleados). NUEVE tablas en la base ``partes``:

  - ``parte_documents``: cabecera del parte diario (fecha, obra leida +
    casada, encargado, jefe de obra, FIRMA) + metadatos de email/IA +
    estado de revision. Soft-delete.
  - ``parte_registros``: una fila por (empleado x tipo de hora) del parte:
    horas normales, extra o una incidencia. Cada registro lleva la
    IDENTIDAD del empleado (leida + casada contra Sigrid ``emp``), su
    categoria, y el CODIGO DE HORA de Sigrid (``auxhor``) resuelto. La
    fecha y la obra se desnormalizan desde el documento para agregar por
    trabajador sin joins.
  - ``empleado_alias``: alias aprendidos nombre leido -> empleado.
  - ``empleado_jornada``: EXCEPCIONES de jornada por trabajador (F-015).
    Nace vacia: mientras no tenga filas, la jornada de cada dia sale del
    mapa candef -> jornada semanal. La leen sv3 (computo de extras) y sv4
    (avisos y KPI).
  - ``undo_log``: historial para DESHACER del portal. SOLO la escribe sv4;
    sv3 ni la lee, pero la declara porque el schema de la base es UNO.
  - ``dedicacion_bandeja``: bandeja de SALIDA hacia dedicacion (F-019).
    Una fila por linea de un mensual que sv5 mando a dedicacion; la
    escribe sv4 al volcar el resultado y la LEE el rol de dedicacion (solo
    esta tabla). Es un contrato publicado: no se cambia sin avisar.
  - ``reparto_pendiente``: reajuste del reparto de jornada de un dia que
    cambiaria lineas ya en Sigrid o de parte aprobado (F-046). Lo propone
    y materializa sv3; sv4 lo ensena y recoge la decision del humano.
  - ``franquicia_ajuste``: la linea de ajuste de la franquicia de extras de
    un (recurso, mes de nomina) en Sigrid (F-056): decision humana y lo
    ultimo que respondio sv5. X NO vive aqui (es un campo extendido de
    recurso de Sigrid, ``defext``/``conext``, que solo lee sv5). La escribe
    y la lee sv4.
  - ``festivos_trabajador``: los festivos de Sesame de cada trabajador por
    (DNI, ano) (F-032). Solo los escribe sv3 al ingerir un parte; sv3 (el
    computo de extras) y sv4 (el portal) los leen. Guarda DNIs: dato
    personal.

La unicidad por ``source_sha256`` es un INDICE UNICO PARCIAL
``WHERE is_active`` (``DDL_EXTRA_POSTGRES``): un parte borrado no ocupa el
slot y el mismo PDF puede reingerirse.

ESTE FICHERO ESTA DUPLICADO A PROPOSITO en sv3 (``partes-persistencia``) y
sv4 (``partes-front``), que son los dos servicios que hablan con la base.
Las dos copias tienen que ser BYTE-IDENTICAS: lo comprueba el guardian
``tests/test_f010_orm_models_gemelos.py`` de la raiz del monorepo en cada
``bash harness/init.sh``. Quien toque una copia toca la otra en la misma
feature; si no, la comprobacion falla y dice que columna diverge (F-010,
tras meses con las dos copias descuadradas).

El DDL complementario de arranque se GENERA aqui (``ddl_complementario``)
en vez de escribirse a mano en cada repositorio: una segunda lista escrita
a mano es exactamente lo que se olvida de actualizar.
"""
from __future__ import annotations

from sqlalchemy import (
    Boolean,
    Float,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Text,
)
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
)
from sqlalchemy.schema import CreateColumn, CreateIndex


class Base(DeclarativeBase):
    pass


class ParteDocumentOrm(Base):
    __tablename__ = "parte_documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)

    # --- Origen del documento --- #
    source_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    source_mime_type: Mapped[str] = mapped_column(String(255), nullable=False)
    source_sha256: Mapped[str] = mapped_column(
        String(64), nullable=False, index=True
    )
    page_number: Mapped[int | None] = mapped_column(Integer)
    page_count: Mapped[int | None] = mapped_column(Integer)

    # --- Procedencia IA --- #
    provider: Mapped[str | None] = mapped_column(String(32))
    model_name: Mapped[str | None] = mapped_column(String(100))
    prompt_key: Mapped[str | None] = mapped_column(String(100))
    schema_name: Mapped[str | None] = mapped_column(String(100))

    # --- Dia del parte --- #
    fecha: Mapped[str | None] = mapped_column(String(16))    # ISO
    fecha_int: Mapped[int | None] = mapped_column(Integer)   # YYYYMMDD

    # --- Seguimiento del recalculo (F-043) --- #
    # sv4 escribe el «pedido» (uuid4 y hora UTC) antes de publicar el
    # recalculo de F-042; sv3 copia ese id a «terminado» al acabar la
    # pasada. Iguales => terminado; distintos y en plazo => parte en espera.
    # F-047: el pedido tambien lo escribe sv3 al guardar un parte nuevo, en
    # el mismo commit y con el id del documento (pedido = id => motivo
    # «nuevo» en sv4); lo marca terminado tras conciliar. Sin columna nueva.
    # Nullables: los partes anteriores quedan a NULL (sin seguimiento).
    recalculo_pedido_id: Mapped[str | None] = mapped_column(String(36))        # sv4 / sv3 (F-047)
    recalculo_pedido_at_utc: Mapped[str | None] = mapped_column(String(64))    # sv4 / sv3 (F-047)
    recalculo_terminado_id: Mapped[str | None] = mapped_column(String(36))     # sv3
    recalculo_terminado_at_utc: Mapped[str | None] = mapped_column(String(64)) # sv3

    # --- Obra LEIDA + CASADA --- #
    obra_numero_leido: Mapped[str | None] = mapped_column(String(64))
    obra_nombre_leido: Mapped[str | None] = mapped_column(String(255))
    obra_ide: Mapped[int | None] = mapped_column(Integer)
    obra_codigo: Mapped[str | None] = mapped_column(String(64))
    obra_nombre: Mapped[str | None] = mapped_column(String(255))
    obra_match_score: Mapped[float | None] = mapped_column(Float)
    obra_match_method: Mapped[str | None] = mapped_column(String(24))

    # --- Empresa del parte (F-023, DA11) --- #
    # Texto del membrete tal cual lo leyo sv2 (R6), empresa del parte
    # (con.emp, R15) y de donde sale: membrete | obra | trabajadores |
    # nombre (NULL si no se sabe). Nullables: los partes anteriores quedan
    # a NULL y nadie los re-casa (DA7).
    empresa_membrete: Mapped[str | None] = mapped_column(String(255))
    empresa: Mapped[int | None] = mapped_column(Integer)
    empresa_origen: Mapped[str | None] = mapped_column(String(24))

    # --- Responsables --- #
    encargado_nombre: Mapped[str | None] = mapped_column(String(255))
    jefe_obra_nombre: Mapped[str | None] = mapped_column(String(255))

    # --- Firma --- #
    firmado: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    firma_encargado: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    firma_jefe_obra: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    firma_administracion: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    firmante_rol: Mapped[str | None] = mapped_column(String(64))
    firmante_nombre: Mapped[str | None] = mapped_column(String(255))
    firma_confianza_pct: Mapped[float | None] = mapped_column(Float)

    # --- SharePoint (archivado del PDF) --- #
    sharepoint_url: Mapped[str | None] = mapped_column(Text)
    sharepoint_item_id: Mapped[str | None] = mapped_column(String(255))
    sharepoint_drive_id: Mapped[str | None] = mapped_column(String(255))

    # --- Email --- #
    email_id: Mapped[str | None] = mapped_column(String(255))
    email_subject: Mapped[str | None] = mapped_column(String(512))
    email_sender: Mapped[str | None] = mapped_column(String(255))
    email_received_datetime: Mapped[str | None] = mapped_column(String(64))
    source_attachment_filename: Mapped[str | None] = mapped_column(String(255))
    source_attachment_sha256: Mapped[str | None] = mapped_column(String(64))

    # --- Revision / estado --- #
    review_required: Mapped[bool | None] = mapped_column(Boolean)
    approved: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    approved_by: Mapped[str | None] = mapped_column(String(255))
    approved_at_utc: Mapped[str | None] = mapped_column(String(64))

    # --- Soft-delete --- #
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    deleted_at_utc: Mapped[str | None] = mapped_column(String(64))
    deleted_by: Mapped[str | None] = mapped_column(String(255))

    # --- Reemplazo de sv3 (F-084) --- #
    # sv3 los escribe al desactivar un parte por el de otro documento (mismo
    # dia, obra y trabajador); sv4 solo los lee. Nullables: los anteriores, NULL.
    sustituido_por_id: Mapped[str | None] = mapped_column(String(36))   # sv3
    sustituido_at_utc: Mapped[str | None] = mapped_column(String(64))   # sv3

    # --- Trazabilidad --- #
    raw_extraction_json: Mapped[str | None] = mapped_column(Text)
    raw_context_json: Mapped[str | None] = mapped_column(Text)
    created_at_utc: Mapped[str] = mapped_column(String(64), nullable=False)

    registros: Mapped[list["ParteRegistroOrm"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
    )


class ParteRegistroOrm(Base):
    __tablename__ = "parte_registros"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("parte_documents.id"), nullable=False, index=True
    )
    line_index: Mapped[int] = mapped_column(Integer, nullable=False)
    empleado_line_no: Mapped[int | None] = mapped_column(Integer)

    # --- Empleado LEIDO --- #
    categoria: Mapped[str | None] = mapped_column(String(64))
    trabajador_nombre_leido: Mapped[str | None] = mapped_column(String(255))

    # --- Empleado CASADO (Sigrid emp) --- #
    empleado_ide: Mapped[int | None] = mapped_column(Integer, index=True)
    empleado_codigo: Mapped[str | None] = mapped_column(String(64))
    empleado_nombre: Mapped[str | None] = mapped_column(String(255))
    empleado_dni: Mapped[str | None] = mapped_column(String(64))
    empleado_reside: Mapped[int | None] = mapped_column(Integer)
    empleado_match_score: Mapped[float | None] = mapped_column(Float)
    empleado_match_method: Mapped[str | None] = mapped_column(String(24))

    # --- Dia / obra (desnormalizado del documento) --- #
    fecha: Mapped[str | None] = mapped_column(String(16))    # ISO
    fecha_int: Mapped[int | None] = mapped_column(Integer)
    obra_codigo: Mapped[str | None] = mapped_column(String(64))
    obra_nombre: Mapped[str | None] = mapped_column(String(255))
    obra_ide: Mapped[int | None] = mapped_column(Integer)

    # --- Tipo de registro --- #
    tipo_hora: Mapped[str | None] = mapped_column(String(16))  # normal|extra|V|B|...

    # --- Borrado a nivel LINEA (soft delete -> papelera de sv4). --- #
    # NULL = activo. Lo escribe sv4; sv3 SOLO LO LEE para EXCLUIR estas
    # lineas de las conciliaciones (partida, recurso y reparto de jornada).
    deleted_at_utc: Mapped[str | None] = mapped_column(String(64), index=True)
    deleted_by: Mapped[str | None] = mapped_column(String(255))

    es_incidencia: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    incidencia_codigo: Mapped[str | None] = mapped_column(String(8))
    incidencia_texto: Mapped[str | None] = mapped_column(String(255))
    incidencia_dias: Mapped[float | None] = mapped_column(Float)

    horas: Mapped[float | None] = mapped_column(Float)
    partida: Mapped[str | None] = mapped_column(String(128))

    # --- PARTIDA CASADA contra el presupuesto (Sigrid obrparpar) --- #
    # La escribe la conciliacion automatica de sv3 al persistir (no el front).
    # partida_ide/cod/res identifican la partida; partida_capitulo es CD/CI/CP
    # del capitulo raiz; metodo: auto_nombre|auto_categoria|manual|sin.
    partida_ide: Mapped[int | None] = mapped_column(Integer)
    partida_cod: Mapped[str | None] = mapped_column(String(64))
    partida_res: Mapped[str | None] = mapped_column(String(255))
    partida_capitulo: Mapped[str | None] = mapped_column(String(8))
    partida_match_method: Mapped[str | None] = mapped_column(String(24))
    partida_match_score: Mapped[float | None] = mapped_column(Float)

    # --- RECURSO / PARTE DE TRABAJO casado (Sigrid res + hmo) --- #
    # Lo escribe la conciliacion automatica de sv3. recurso_ide = res.ide
    # (recurso del trabajador, via emp.reside o por DNI); recurso_cif = DNI;
    # hmo_ide = parte de trabajo localizado (reside+obra+ano+mes) o NULL;
    # parte_estado: ok | sin_recurso | sin_parte.
    recurso_ide: Mapped[int | None] = mapped_column(Integer)
    recurso_cif: Mapped[str | None] = mapped_column(String(64))
    hmo_ide: Mapped[int | None] = mapped_column(Integer)
    parte_estado: Mapped[str | None] = mapped_column(String(16))

    # --- Traza del REGISTRO en Sigrid --- #
    # La escribe sv4 (al aprobar y al volcar q-transfer-result); sv5 hace la
    # escritura real en el ERP. sv3 la LEE para no recomputar lo que ya esta
    # registrado o encolado.
    sigrid_estado: Mapped[str | None] = mapped_column(String(16))
    sigrid_registrado_at_utc: Mapped[str | None] = mapped_column(String(64))
    sigrid_registrado_by: Mapped[str | None] = mapped_column(String(255))
    sigrid_hmoide: Mapped[int | None] = mapped_column(Integer)
    sigrid_hmores_ide: Mapped[int | None] = mapped_column(Integer)
    sigrid_parte_cod: Mapped[str | None] = mapped_column(String(64))
    sigrid_motivo: Mapped[str | None] = mapped_column(String(255))

    # --- CODIGO DE HORA resuelto (Sigrid auxhor) --- #
    hora_ide: Mapped[int | None] = mapped_column(Integer)
    hora_codigo: Mapped[str | None] = mapped_column(String(64))
    hora_descripcion: Mapped[str | None] = mapped_column(String(128))
    hora_ext: Mapped[int | None] = mapped_column(Integer)   # 0 normal|1 extra
    hora_precio_coste: Mapped[float | None] = mapped_column(Float)
    hora_precio_nomina: Mapped[float | None] = mapped_column(Float)
    # Cantidad por defecto (CanDefecto) de la hora laborable del recurso =
    # jornada por defecto. La escribe la conciliacion de recurso (sv3) al
    # casar; sirve para contabilizar las horas extra.
    hora_candef: Mapped[float | None] = mapped_column(Float)
    # Precio/valor BASE de la hora laborable del recurso en Sigrid
    # (reshor.pre de su hora por defecto). Lo escribe la conciliacion de
    # recurso; es el coste hora asignado al trabajador.
    recurso_precio_hora: Mapped[float | None] = mapped_column(Float)
    # Horas ORIGINALES del registro normal antes de recortar parte del dia a
    # extra (para poder revertir y recalcular de forma idempotente). NULL si
    # el registro no ha sido recortado.
    horas_orig: Mapped[float | None] = mapped_column(Float)
    # F-048: horas de esta linea que la IA leyo como extra y la ingesta sumo
    # a la ordinaria; solo traza. NULL si ninguna (y en las extra_auto).
    horas_extra_leidas: Mapped[float | None] = mapped_column(Float)
    # Marca un registro EXTRA generado automaticamente por el calculo de
    # exceso de jornada (no venia en el parte). Se borra y recrea en cada
    # conciliacion. Los extra EXPLICITOS del parte tienen extra_auto=False.
    extra_auto: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    hora_match_method: Mapped[str | None] = mapped_column(String(24))

    confianza_pct: Mapped[float | None] = mapped_column(Float)

    document: Mapped[ParteDocumentOrm] = relationship(
        back_populates="registros"
    )


class EmpleadoAliasOrm(Base):
    """Alias aprendido: nombre LEIDO normalizado -> empleado de Sigrid.

    Lo escribe la conciliacion (sv4) al confirmar un casado manual; lo lee
    la INGESTA (sv3) antes de la similitud para casar de forma exacta las
    variantes recurrentes de cada trabajador (OCR / caligrafia).

    F-040: el alias puede ser de un recurso SIN ficha de empleado
    (`empleado_ide` NULL y `recurso_ide` el `res.ide`); nunca sin los dos
    (lo impide `upsert_empleado_alias` de sv4)."""
    __tablename__ = "empleado_alias"

    nombre_norm: Mapped[str] = mapped_column(String(300), primary_key=True)
    empleado_ide: Mapped[int | None] = mapped_column(Integer, nullable=True)
    empleado_codigo: Mapped[str | None] = mapped_column(String(60), nullable=True)
    empleado_nombre: Mapped[str | None] = mapped_column(Text, nullable=True)
    empleado_dni: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at_utc: Mapped[str] = mapped_column(String(40), nullable=False)
    created_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    #: F-040: recurso elegido en el portal (con o sin ficha). Sin ficha y sin
    #: DNI es lo unico que identifica a la persona.
    recurso_ide: Mapped[int | None] = mapped_column(Integer, nullable=True)


class EmpleadoJornadaOrm(Base):
    """EXCEPCION de jornada de UN trabajador, con vigencia (F-015).

    Lo normal es no tener fila aqui: la jornada del dia se deriva del
    ``candef`` de Sigrid por el mapa ``JORNADA_SEMANAL_POR_CANDEF``. Esta
    tabla es para los casos que ese mapa no puede expresar:

      - ``jornada_semanal`` sola: mismo reparto (candef de lunes a jueves
        y el resto el ultimo laborable) pero con OTRA jornada semanal;
      - ``h_lun``..``h_dom``: PATRON explicito de horas por dia de la
        semana. Manda entero y no se aplica la regla del resto.

    ``desde`` es inclusivo y ``hasta`` EXCLUSIVO (``desde <= fecha <
    hasta``); ``hasta`` nulo es vigencia abierta. ``origen`` deja sitio a
    que la excepcion venga algun dia de Sigrid (``auxtur``) o de Sesame
    sin cambiar el modelo. ``is_active`` es la papelera logica de la casa
    (semantica 8 de ``docs/ARCHITECTURE.md``): aqui no se borra, se
    desactiva.

    Las validaciones de negocio (al menos jornada o patron, sin solapes
    de vigencia por DNI, horas 0-24) son de F-016, que es quien pondra la
    pantalla; hasta entonces las filas se cargan por SQL a mano y el
    resolutor IGNORA la fila que venga mal formada.

    TODA columna ``NOT NULL`` lleva ``server_default`` a proposito: el
    DDL complementario de arranque emite un ``ALTER TABLE ... ADD COLUMN``
    por columna y, el dia que se anada una a una tabla ya con filas, sin
    ``server_default`` PostgreSQL lo rechaza y el servicio no arranca. Los
    de ``dni_norm``, ``desde`` y ``created_at_utc`` son centinelas que en
    la practica no se usan: ``create_all`` crea la tabla completa.
    """
    __tablename__ = "empleado_jornada"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    #: DNI normalizado (sin separadores, en mayusculas), como en
    #: `empleado_alias`: es la clave de identidad del trabajador. El
    #: `server_default` vacio es un centinela que no casa con ningun
    #: trabajador (nadie consulta la tabla por DNI vacio).
    dni_norm: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="", index=True
    )

    #: Horas ordinarias teoricas de la SEMANA. NULL si solo hay patron.
    jornada_semanal: Mapped[float | None] = mapped_column(Float)

    # --- Patron explicito de horas por dia (lunes..domingo) --- #
    h_lun: Mapped[float | None] = mapped_column(Float)
    h_mar: Mapped[float | None] = mapped_column(Float)
    h_mie: Mapped[float | None] = mapped_column(Float)
    h_jue: Mapped[float | None] = mapped_column(Float)
    h_vie: Mapped[float | None] = mapped_column(Float)
    h_sab: Mapped[float | None] = mapped_column(Float)
    h_dom: Mapped[float | None] = mapped_column(Float)

    # --- Vigencia (ISO YYYY-MM-DD, como `parte_registros.fecha`) --- #
    desde: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default="1900-01-01"
    )
    hasta: Mapped[str | None] = mapped_column(String(16))

    #: manual | sigrid | sesame.
    origen: Mapped[str] = mapped_column(
        String(16), nullable=False, default="manual", server_default="manual"
    )
    nota: Mapped[str | None] = mapped_column(String(255))

    # --- Papelera logica --- #
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )

    # --- Auditoria --- #
    created_at_utc: Mapped[str] = mapped_column(
        String(40), nullable=False, server_default="1970-01-01T00:00:00Z"
    )
    created_by: Mapped[str | None] = mapped_column(String(120))
    updated_at_utc: Mapped[str | None] = mapped_column(String(40))
    updated_by: Mapped[str | None] = mapped_column(String(120))


class UndoLogOrm(Base):
    """Historial de cambios para DESHACER. Cada fila = una accion del usuario
    (reasignar, casar, editar horas/fecha/obra...). 'payload' guarda el estado
    ANTERIOR de las filas afectadas (registros/documento/alias) en JSON, para
    poder restaurarlo. 'undone' marca si ya se deshizo.

    La escribe y la lee sv4 (el portal); sv3 la declara porque el schema
    de la base 'partes' es uno solo y las dos copias de este fichero son
    gemelas. Desde F-089, sv3 escribe ademas, en la transaccion de su
    pasada, una fila 'juntar_lineas' por parte en que junta lineas
    guardadas (formato en `tests/fixtures/f089_entrada_junta.json` de la
    raiz): no sale en la lista ni en el contador de sv4 y se separa al
    deshacer la accion anterior de ese parte o de esas lineas."""
    __tablename__ = "undo_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at_utc: Mapped[str] = mapped_column(String(40), nullable=False)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    undone: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    actor: Mapped[str | None] = mapped_column(String(120), nullable=True)


class DedicacionBandejaOrm(Base):
    """Bandeja de salida hacia dedicacion (F-019, DA1-DA2).

    Una fila por linea (``registro_id`` = ``parte_registros.id``) de un
    recurso MENSUAL que sv5 decidio mandar a dedicacion en vez de a
    Sigrid. La escribe SOLO sv4, en la misma transaccion que pone la
    linea en ``sigrid_estado = 'dedicacion'``; la lee el rol de la
    aplicacion de dedicacion con un ``GRANT SELECT`` sobre esta tabla y
    ninguna otra (``infra/sql/01_dedicacion_lectura.sql``).

    Nunca se borra: retirar una linea la deja ``vigente = false`` y
    reaprobarla la vuelve a ``true``; cada cambio sube ``version`` y
    ``actualizado_at_utc``, que es como el lector detecta los cambios.
    Sin FK a ``parte_registros`` a proposito: es un contrato publicado y
    la retirada es explicita. Sin nombres ni DNIs: el trabajador es su
    ``recurso_ide`` de Sigrid.

    TODA columna ``NOT NULL`` lleva ``server_default`` (como en
    ``empleado_jornada``): son centinelas para el DDL complementario de
    arranque; en la practica ``create_all`` crea la tabla completa y sv4
    escribe todas las columnas.
    """
    __tablename__ = "dedicacion_bandeja"
    __table_args__ = (
        Index("ix_dedicacion_bandeja_periodo", "anio", "mes"),
    )

    registro_id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=False
    )
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="1"
    )
    vigente: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
    recurso_ide: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    #: El codigo `M*` del recurso en Sigrid (`reshor`).
    codigo_mes: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default=""
    )
    # --- Fecha REAL de trabajo --- #
    fecha_int: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    anio: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    mes: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    # --- Obra de la linea y empresa del parte (F-023) --- #
    obra_ide: Mapped[int | None] = mapped_column(Integer)
    obra_codigo: Mapped[str | None] = mapped_column(String(64))
    obra_empresa: Mapped[int | None] = mapped_column(Integer)
    partida_ide: Mapped[int | None] = mapped_column(Integer)
    partida_cod: Mapped[str | None] = mapped_column(String(64))
    #: normal | extra | incidencia.
    tipo: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default=""
    )
    #: Tal cual la linea: negativas y festivos incluidos.
    horas: Mapped[float | None] = mapped_column(Float)
    incidencia_codigo: Mapped[str | None] = mapped_column(String(8))
    #: dia_completo | parcial (`config/incidencias.yaml` de sv4) o nula.
    incidencia_clase: Mapped[str | None] = mapped_column(String(16))
    #: `forzada_pruebas` del resultado de sv5.
    prueba: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    # --- Autoria --- #
    enviado_por: Mapped[str | None] = mapped_column(String(255))
    enviado_at_utc: Mapped[str | None] = mapped_column(String(64))
    retirado_por: Mapped[str | None] = mapped_column(String(255))
    retirado_at_utc: Mapped[str | None] = mapped_column(String(64))
    actualizado_at_utc: Mapped[str] = mapped_column(
        String(64), nullable=False, server_default=""
    )


#: Estados de `reparto_pendiente` (F-046, design §3). sv3 crea `pendiente`,
#: lo pasa a `materializado` (tras `aplicado`), `mantenido` (tras
#: `rechazado`) u `obsoleto` (si el dia cambia); sv4 lo pasa a `aplicando`,
#: `aplicado`, de vuelta a `pendiente` o a `rechazado` y, desde F-096,
#: tambien a `obsoleto` (de `pendiente` o `rechazado`) en la misma
#: transaccion que saca del grupo una linea de su `ids_grupo` (papelera,
#: parte inactivo); siempre por CAS sobre `estado`. Desde F-096, sv3 deja
#: en `cambios` la `foto` de lo escrito al proponer y «Aplicar» la compara.
REPARTO_PENDIENTE = "pendiente"
REPARTO_APLICANDO = "aplicando"
REPARTO_APLICADO = "aplicado"
REPARTO_MATERIALIZADO = "materializado"
REPARTO_RECHAZADO = "rechazado"
REPARTO_MANTENIDO = "mantenido"
REPARTO_OBSOLETO = "obsoleto"
ESTADOS_REPARTO: tuple[str, ...] = (
    REPARTO_PENDIENTE, REPARTO_APLICANDO, REPARTO_APLICADO,
    REPARTO_MATERIALIZADO, REPARTO_RECHAZADO, REPARTO_MANTENIDO,
    REPARTO_OBSOLETO,
)


class RepartoPendienteOrm(Base):
    """Reajuste del reparto de un (recurso, dia) pendiente de decision
    (F-046, design §3 y §5).

    Una fila por propuesta: sv3 la crea `pendiente` cuando el reparto
    ideal del dia (F-045) cambiaria lineas ya en Sigrid o de parte
    aprobado. ``firma`` es la huella del grupo (lineas, horas, estados):
    si el dia cambia, la fila pasa a `obsoleto` y nace otra. ``cambios``
    es JSON ``{ids_grupo, cambios[]}`` con, por linea, antes y despues;
    ``resultado`` guarda las reservas de ids de las extras nuevas y la
    respuesta de sv5. La decision (`aplicar` | `mantener`), quien y
    cuando quedan aqui: no entra en ``undo_log`` (no hay deshacer en
    Sigrid).

    Sin nombres ni DNIs: el trabajador es su ``recurso_ide`` de Sigrid.
    TODA columna ``NOT NULL`` lleva ``server_default`` (centinelas para el
    DDL complementario, como en ``dedicacion_bandeja``).
    """
    __tablename__ = "reparto_pendiente"
    __table_args__ = (
        Index("ix_reparto_pendiente_grupo", "recurso_ide", "fecha_int"),
        Index("ix_reparto_pendiente_estado", "estado"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    recurso_ide: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    fecha_int: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    estado: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default="pendiente"
    )
    firma: Mapped[str] = mapped_column(
        String(64), nullable=False, server_default=""
    )
    cambios: Mapped[str] = mapped_column(
        Text, nullable=False, server_default="{}"
    )
    resultado: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(String(255))
    #: aplicar | mantener.
    decision: Mapped[str | None] = mapped_column(String(16))
    decidido_por: Mapped[str | None] = mapped_column(String(120))
    decidido_at_utc: Mapped[str | None] = mapped_column(String(64))
    creado_at_utc: Mapped[str] = mapped_column(
        String(64), nullable=False, server_default=""
    )
    actualizado_at_utc: Mapped[str] = mapped_column(
        String(64), nullable=False, server_default=""
    )
    materializado_at_utc: Mapped[str | None] = mapped_column(String(64))


#: Estados de `franquicia_ajuste` (F-056, design §3). sv4 los cambia
#: siempre por CAS sobre `estado`: «Ajustar» o «Recalcular» -> `decidido`;
#: «No ajustar» -> `rechazado`; aplicar en sv5 -> `aplicado` o `error`.
FRANQUICIA_DECIDIDO = "decidido"
FRANQUICIA_APLICADO = "aplicado"
FRANQUICIA_RECHAZADO = "rechazado"
FRANQUICIA_ERROR = "error"
ESTADOS_FRANQUICIA: tuple[str, ...] = (
    FRANQUICIA_DECIDIDO, FRANQUICIA_APLICADO, FRANQUICIA_RECHAZADO,
    FRANQUICIA_ERROR,
)


class FranquiciaAjusteOrm(Base):
    """El ajuste de la franquicia de un (recurso, mes de nomina) (F-056,
    R15-R21, R34, design §3 y §5).

    Una fila por ``(recurso_ide, periodo)`` (indice UNICO): su ``id`` da la
    synckey de la linea en Sigrid, ``partes:franquicia:<id>``. Dia, obra y
    partida se fijan al crearla y no cambian (R8). ``franquicia`` (la X que
    uso sv5, NULL hasta la primera aplicacion), ``extras``, ``ajuste``,
    ``hmores_ide``, ``hmoide``, ``parte_cod`` y ``resultado`` son lo ultimo
    que respondio sv5. Quien decide y quien aplica quedan aqui: no entra en
    ``undo_log`` (en Sigrid no hay deshacer).

    Sin nombres ni DNIs: el trabajador es su ``recurso_ide`` de Sigrid.
    TODA columna ``NOT NULL`` lleva ``server_default``.
    """
    __tablename__ = "franquicia_ajuste"
    __table_args__ = (
        Index("ux_franquicia_ajuste_periodo", "recurso_ide", "periodo",
              unique=True),
        Index("ix_franquicia_ajuste_estado", "estado"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    recurso_ide: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    #: Mes de nomina `YYYY-MM` (el del dia 15).
    periodo: Mapped[str] = mapped_column(
        String(7), nullable=False, server_default=""
    )
    fecha_int: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    obra_ide: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    obra_codigo: Mapped[str | None] = mapped_column(String(32))
    partida_ide: Mapped[int | None] = mapped_column(Integer)
    partida_cod: Mapped[str | None] = mapped_column(String(32))
    #: X que uso sv5 en la ultima aplicacion (campo extendido); NULL hasta
    #: aplicar.
    franquicia: Mapped[float | None] = mapped_column(Float)
    extras: Mapped[float | None] = mapped_column(Float)
    ajuste: Mapped[float | None] = mapped_column(Float)
    estado: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default="decidido"
    )
    #: ajustar | no_ajustar | recalcular (la ultima que cambio la fila).
    decision: Mapped[str | None] = mapped_column(String(16))
    hmores_ide: Mapped[int | None] = mapped_column(Integer)
    hmoide: Mapped[int | None] = mapped_column(Integer)
    parte_cod: Mapped[str | None] = mapped_column(String(32))
    resultado: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(String(255))
    decidido_por: Mapped[str | None] = mapped_column(String(120))
    aplicado_por: Mapped[str | None] = mapped_column(String(120))
    decidido_at_utc: Mapped[str | None] = mapped_column(String(64))
    aplicado_at_utc: Mapped[str | None] = mapped_column(String(64))
    creado_at_utc: Mapped[str] = mapped_column(
        String(64), nullable=False, server_default=""
    )
    actualizado_at_utc: Mapped[str] = mapped_column(
        String(64), nullable=False, server_default=""
    )


class FestivoTrabajadorOrm(Base):
    """Los festivos de Sesame de un trabajador en un ano (F-032, R1).

    Una fila por ``(dni_norm, ano)`` (indice UNICO): solo de personas que
    Sesame conoce. Un 404 de Sesame no guarda nada (DA19 = B: sin fila,
    cada servicio usa su respaldo de siempre), asi que no hay fila ``*`` ni
    columna ``origen``. ``festivos_json`` es ``{fecha ISO: nombre o null}``
    con solo dias de ``ano``; ``n_festivos``, su tamano.

    El DNI es un DATO PERSONAL: nunca va a un log. Solo sv3 escribe (upsert
    al ingerir un parte); sv3 y sv4 leen. TODA columna ``NOT NULL`` lleva
    ``server_default``.
    """
    __tablename__ = "festivos_trabajador"
    __table_args__ = (
        Index("ux_festivos_trabajador_dni_ano", "dni_norm", "ano",
              unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dni_norm: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default=""
    )
    ano: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    festivos_json: Mapped[str] = mapped_column(
        Text, nullable=False, server_default="{}"
    )
    n_festivos: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    leido_en_utc: Mapped[str] = mapped_column(
        String(40), nullable=False, server_default="1970-01-01T00:00:00Z"
    )


#: DDL de PostgreSQL que el ORM no sabe expresar de forma portable y que
#: ambos servicios aplican al arrancar: el INDICE UNICO PARCIAL de
#: `source_sha256` (la unicidad vale solo entre partes ACTIVOS, para que un
#: parte borrado no bloquee la reingesta del mismo PDF) y, desde F-040, el
#: `DROP NOT NULL` de `empleado_alias.empleado_ide`.
DDL_EXTRA_POSTGRES: tuple[str, ...] = (
    (
        "CREATE UNIQUE INDEX IF NOT EXISTS ux_parte_documents_sha256_active "
        "ON parte_documents (source_sha256) WHERE is_active"
    ),
    # F-040 (R21): `create_all` no relaja un NOT NULL existente. Idempotente
    # en PostgreSQL (sobre una columna ya nullable no hace nada) y no toca
    # ninguna fila: la unica excepcion al DDL «solo aditivo» de F-010.
    "ALTER TABLE empleado_alias ALTER COLUMN empleado_ide DROP NOT NULL",
)


def ddl_complementario(metadata: MetaData = Base.metadata) -> tuple[str, ...]:
    """DDL idempotente que completa las tablas que YA existen.

    `Base.metadata.create_all()` crea la tabla que falta, pero NO anade
    columnas ni indices a una tabla ya creada. Esto genera lo que falta a
    partir del propio ORM, en orden determinista:

      1. un `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` por cada columna NO
         primaria (tablas por nombre, columnas por orden de declaracion),
      2. un `CREATE INDEX IF NOT EXISTS` por cada indice declarado,
      3. `DDL_EXTRA_POSTGRES`.

    Funcion PURA: compila contra el dialecto PostgreSQL sin abrir ninguna
    conexion, asi que se puede probar entera sin BBDD. Se genera del ORM a
    proposito: la lista escrita a mano que habia en cada servicio se quedo
    incompleta y distinta en cada uno (F-010).

    Sobre columnas que ya existen toda sentencia es un no-op. Aviso para
    quien anada columnas: una columna `NOT NULL` SIN `server_default` sobre
    una tabla con filas hace que PostgreSQL rechace el `ALTER` y el
    servicio no arranque. Es deliberado: mejor fallar en voz alta que
    inventar un valor por defecto para datos reales.
    """
    dialecto = postgresql.dialect()
    sentencias: list[str] = []
    for tabla in sorted(metadata.tables.values(), key=lambda t: t.name):
        for columna in tabla.columns:
            if columna.primary_key:
                continue
            definicion = str(CreateColumn(columna).compile(dialect=dialecto))
            sentencias.append(
                f"ALTER TABLE {tabla.name} ADD COLUMN IF NOT EXISTS {definicion}"
            )
        for indice in sorted(tabla.indexes, key=lambda i: i.name or ""):
            sentencias.append(
                str(CreateIndex(indice, if_not_exists=True).compile(dialect=dialecto))
            )
    sentencias.extend(DDL_EXTRA_POSTGRES)
    return tuple(sentencias)

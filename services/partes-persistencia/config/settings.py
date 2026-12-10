# config/settings.py
from __future__ import annotations

from pathlib import Path
from urllib.parse import quote_plus

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from application.services.obras_agrupadas import Ajustes, ajustes_de

_ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


class Settings(BaseSettings):
    """Configuracion del servicio 3 (partes-persister).

    Persiste el parte extraido por sv2 y lo casa contra Sigrid:
      - trabajador  -> emp  (por DNI / codigo / nombre)
      - obra        -> obr  (por codigo / nombre)
      - codigo hora -> auxhor (por tipo_hora normal/extra y codigo leido)

    Sigrid se cablea solo si estan las 3 credenciales SIGRID_API_*. Si
    faltan, el persist sigue funcionando y el casado se omite (los
    campos *_ide quedan a NULL y el front permite resolverlos a mano).
    """

    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ------------------------------------------------------------ #
    # BBDD (PostgreSQL). DB propia 'partes' (compartida con sv4).
    # ------------------------------------------------------------ #
    # --- Azure Storage (colas/blobs del pipeline). En Azure las inyecta la
    # Container App; en local se leen del .env como el resto de config. --- #
    # Connection strings para LOCAL (Azurite o cuenta con clave). Si estan,
    # MANDAN sobre las account_url + identidad. BLOBS se deriva de COLAS si
    # falta (Azurite: puerto 10001 -> 10000).
    colas_connection_string: str | None = Field(
        None, alias="COLAS_CONNECTION_STRING"
    )
    blobs_connection_string: str | None = Field(
        None, alias="BLOBS_CONNECTION_STRING"
    )

    colas_account_url: str | None = Field(None, alias="COLAS_ACCOUNT_URL")
    blobs_account_url: str | None = Field(None, alias="BLOBS_ACCOUNT_URL")

    pg_host: str = Field("localhost", alias="PG_HOST")
    pg_port: int = Field(5432, alias="PG_PORT")
    pg_db: str = Field("partes", alias="PG_DB")
    pg_user: str = Field("postgres", alias="PG_USER")
    pg_password: str = Field(..., alias="PG_PASSWORD")

    pg_admin_db: str = Field("postgres", alias="PG_ADMIN_DB")
    pg_admin_user: str = Field("postgres", alias="PG_ADMIN_USER")
    pg_admin_password: str = Field(..., alias="PG_ADMIN_PASSWORD")

    # ------------------------------------------------------------ #
    # Sigrid (sigrid-api). Casado trabajador / obra / codigo de hora.
    # Best-effort: si faltan, el casado se omite.
    # ------------------------------------------------------------ #
    sigrid_api_base_url: str | None = Field(None, alias="SIGRID_API_BASE_URL")
    sigrid_api_function_key: str | None = Field(
        None, alias="SIGRID_API_FUNCTION_KEY"
    )
    sigrid_api_database: str | None = Field(None, alias="SIGRID_API_DATABASE")
    # F-038 (R14, DA4): (0, 200]; el balanceador de sigrid-api corta a 230 s.
    sigrid_api_timeout_s: float = Field(30.0, alias="SIGRID_API_TIMEOUT_S",
                                        gt=0, le=200)
    # F-038 (R2, R3; DA1 = B, DA2 = A): opcional, 1..500.000 (tope de la
    # instancia); el defecto es el MAX_ROWS_DEFECTO del cliente. Las
    # lecturas paginadas no lo usan (piden PAGINA_FILAS + 1).
    sigrid_api_max_rows: int = Field(500_000, alias="SIGRID_API_MAX_ROWS",
                                     ge=1, le=500_000)

    # F-023 (DA5): SIGRID_EMPRESA ya no existe aqui. Los maestros son de
    # TODAS las empresas y la empresa de cada parte sale del membrete, la
    # obra o los trabajadores. Si la variable sigue en Azure, se ignora
    # (extra="ignore").

    # F-023 (DA3): tabla VERSIONADA de alias del membrete por empresa
    # (numemp -> [alias]). La mantiene el humano; va en la imagen.
    empresas_membrete_path: str = Field(
        "config/empresas_membrete.yaml", alias="EMPRESAS_MEMBRETE_PATH"
    )

    # ------------------------------------------------------------ #
    # Resolucion del codigo de hora (auxhor).
    #
    # Cuando el parte NO trae un codigo de hora explicito legible, el
    # resolver mapea ``tipo_hora`` (normal/extra) al flag auxhor.ext
    # (0/1) y elige el codigo configurado aqui. Si se dejan vacios,
    # elige el PRIMER auxhor activo con ese flag ``ext``.
    # ------------------------------------------------------------ #
    default_hora_normal_cod: str | None = Field(
        None, alias="DEFAULT_HORA_NORMAL_COD"
    )
    default_hora_extra_cod: str | None = Field(
        None, alias="DEFAULT_HORA_EXTRA_COD"
    )

    # ------------------------------------------------------------ #
    # Umbrales de casado (0..1). Por debajo del minimo, el match se
    # descarta (queda sin casar y el front lo resuelve a mano).
    # ------------------------------------------------------------ #
    empleado_min_score: float = Field(0.60, alias="EMPLEADO_MIN_SCORE")
    obra_min_score: float = Field(0.55, alias="OBRA_MIN_SCORE")

    # Jornada ordinaria estandar (horas). Lo que exceda en la columna Ord.
    # se reparte a extras de forma determinista. Preparado para jornada de
    # verano (luego se podra hacer dependiente de la fecha).
    jornada_ordinaria_horas: float = Field(8.0, alias="JORNADA_ORDINARIA_HORAS")
    # CanDefecto (horas) <= a este umbral se considera NO informado en
    # Sigrid: el reparto usa la jornada por defecto en su lugar.
    candef_minimo_valido: float = Field(2.0, alias="CANDEF_MINIMO_VALIDO")

    # ------------------------------------------------------------ #
    # Jornada del DIA (F-015). El candef de Sigrid dice cuantas horas
    # se hacen de lunes a jueves; este mapa dice cuantas TIENE la
    # semana, y el ultimo dia laborable recibe el resto. Un candef que
    # no este en el mapa se queda con la jornada plana de siempre.
    #
    # VARIABLE ESPEJO: el mismo nombre y el mismo valor por defecto en
    # sv4. Si las dos copias discrepan, el portal avisaria de jornadas
    # incompletas que sv3 no genera. No es secreto: viaja en el script
    # de provision, no por Key Vault.
    # ------------------------------------------------------------ #
    jornada_semanal_por_candef: str = Field(
        "8:40,9:42", alias="JORNADA_SEMANAL_POR_CANDEF"
    )
    # TTL (s) de la cache de `empleado_jornada` (excepciones por
    # trabajador). La tabla nace vacia y se lee entera de una vez.
    jornada_cache_ttl_s: int = Field(600, alias="JORNADA_CACHE_TTL_S")

    # ------------------------------------------------------------ #
    # F-046 · reajuste en Sigrid al aprobar. INTERRUPTOR (DA2): apagado
    # por defecto, sv3 reparte exactamente como F-045 y no lee ni escribe
    # `reparto_pendiente`. Se enciende DESPUES de desplegar sv5 y sv4 y de
    # la prueba M3. `CANDADO_CONCILIAR_ESPERA_S`: espera maxima por el
    # candado consultivo de la pasada (R18).
    # ------------------------------------------------------------ #
    reparto_reajuste: bool = Field(False, alias="REPARTO_REAJUSTE")
    candado_espera_s: float = Field(300.0, alias="CANDADO_CONCILIAR_ESPERA_S")

    # ------------------------------------------------------------ #
    # F-089 · juntar lo ya guardado en la pasada de recalculo (R13).
    # INTERRUPTOR encendido por defecto; `false` deja la pasada como
    # antes de F-089 (ninguna junta, ninguna entrada `juntar_lineas`).
    # ------------------------------------------------------------ #
    juntar_guardadas: bool = Field(True, alias="JUNTAR_GUARDADAS")

    # ------------------------------------------------------------ #
    # F-051 · lectura dudosa (DA2 = C). INTERRUPTOR encendido por
    # defecto: un parte con alguna fila con horas y alguna fila con
    # trabajador sin horas ni incidencia va a revision (`tabla_dispersa`).
    # Apagarlo deja solo la autocomprobacion de fila (siempre activa).
    # ------------------------------------------------------------ #
    revisar_tabla_dispersa: bool = Field(True, alias="REVISAR_TABLA_DISPERSA")

    # Calendario laboral (fin de semana + festivos). En fin de semana o
    # festivo no hay horas ordinarias: el reparto las manda todas a extra.
    # Con SESAME_BASE_URL/SESAME_TOKEN configurados manda Sesame y este
    # JSON queda de RESPALDO; sin ellas, es la unica fuente (F-003).
    calendario_laboral_path: str = Field(
        "config/calendario_laboral.json", alias="CALENDARIO_LABORAL_PATH"
    )

    # ------------------------------------------------------------ #
    # Sesame HR (F-003, F-077) — festivos REALES por trabajador, leidos
    # de la API oficial de Sesame HR con un token Bearer (solo GET). sv3
    # es el UNICO servicio que llama a Sesame; ya no hay pasarela.
    #
    # OPCIONAL: sin SESAME_BASE_URL y SESAME_TOKEN el calendario es el
    # JSON de siempre y no se hace ni una llamada (R10 de F-003). Una URL
    # que no empiece por https:// no arranca (DA14).
    #
    # F-032: con ellas, la ingesta guarda los festivos de cada trabajador
    # en `festivos_trabajador` y el computo de extras lee esa tabla. Una
    # respuesta con menos de SESAME_FESTIVOS_MINIMOS festivos del ano no
    # se guarda y cuenta como fallo (0 no controla; negativo o no entero
    # no arranca, R6).
    # ------------------------------------------------------------ #
    sesame_base_url: str | None = Field(None, alias="SESAME_BASE_URL")
    sesame_token: str | None = Field(None, alias="SESAME_TOKEN")
    sesame_timeout_s: float = Field(10.0, alias="SESAME_TIMEOUT_S", gt=0)
    sesame_festivos_minimos: int = Field(
        1, alias="SESAME_FESTIVOS_MINIMOS", ge=0)

    @field_validator("sesame_base_url")
    @classmethod
    def _sesame_solo_https(cls, valor: str | None) -> str | None:
        """F-077 (R16, DA14): con valor, solo `https://` (sin espacios)."""
        texto = (valor or "").strip()
        if texto and not texto.startswith("https://"):
            raise ValueError("SESAME_BASE_URL debe empezar por https://")
        return texto or None

    # ------------------------------------------------------------ #
    # SharePoint (Microsoft Graph). Archiva el PDF del parte. Best-effort:
    # si falla la subida, el parte se guarda igual en PostgreSQL (sin URL).
    # Se activa solo si hay GRAPH_KEY y la config minima del modo elegido.
    # ------------------------------------------------------------ #
    graph_key: str | None = Field(None, alias="GRAPH_KEY")
    graph_timeout_s: int = Field(60, alias="GRAPH_TIMEOUT_S")
    sharepoint_mode: str = Field("drive_id", alias="SHAREPOINT_MODE")
    sharepoint_drive_id: str | None = Field(None, alias="SHAREPOINT_DRIVE_ID")
    sharepoint_folder_url: str | None = Field(
        None, alias="SHAREPOINT_FOLDER_URL"
    )
    sharepoint_hostname: str | None = Field(None, alias="SHAREPOINT_HOSTNAME")
    sharepoint_site_path: str | None = Field(None, alias="SHAREPOINT_SITE_PATH")
    sharepoint_drive_name: str = Field(
        "Documentos", alias="SHAREPOINT_DRIVE_NAME"
    )
    # Carpeta raiz dentro del drive donde se archivan los partes. Debajo se
    # crea <root>/<YYYY>/<MM>/.
    sharepoint_folder_root: str = Field("partes", alias="SHAREPOINT_FOLDER_ROOT")
    sharepoint_create_link: bool = Field(
        True, alias="SHAREPOINT_CREATE_LINK"
    )
    sharepoint_link_type: str = Field("view", alias="SHAREPOINT_LINK_TYPE")
    sharepoint_link_scope: str = Field(
        "organization", alias="SHAREPOINT_LINK_SCOPE"
    )

    # ------------------------------------------------------------ #
    # API.
    # ------------------------------------------------------------ #
    api_host: str = Field("127.0.0.1", alias="API_HOST")
    api_port: int = Field(8011, alias="API_PORT")
    log_level: str = Field("INFO", alias="LOG_LEVEL")
    log_dir: str = Field("logs", alias="LOG_DIR")
    service_version: str = Field("1.0.0", alias="SERVICE_VERSION")

    # ------------------------------------------------------------ #
    # Derivados.
    # ------------------------------------------------------------ #
    @property
    def database_url(self) -> str:
        return (
            f"postgresql+psycopg://{self.pg_user}:{quote_plus(self.pg_password)}"
            f"@{self.pg_host}:{self.pg_port}/{self.pg_db}"
        )

    @property
    def admin_database_url(self) -> str:
        return (
            f"postgresql+psycopg://{self.pg_admin_user}:"
            f"{quote_plus(self.pg_admin_password)}"
            f"@{self.pg_host}:{self.pg_port}/{self.pg_admin_db}"
        )

    @property
    def sigrid_credentials_present(self) -> bool:
        return bool(
            (self.sigrid_api_base_url or "").strip()
            and (self.sigrid_api_function_key or "").strip()
            and (self.sigrid_api_database or "").strip()
        )

    @property
    def sigrid_catalog_enabled(self) -> bool:
        return self.sigrid_credentials_present

    @property
    def sesame_enabled(self) -> bool:
        """Hay Sesame HR cableado: URL y token no en blanco (R16).

        Mientras sea False, F-003 esta APAGADA en sv3: los festivos
        salen del JSON local, exactamente como antes.
        """
        return bool(
            (self.sesame_base_url or "").strip()
            and (self.sesame_token or "").strip()
        )

    @property
    def sharepoint_enabled(self) -> bool:
        if not (self.graph_key or "").strip():
            return False
        mode = (self.sharepoint_mode or "").strip().lower()
        if mode == "drive_id":
            return bool((self.sharepoint_drive_id or "").strip())
        if mode == "folder_url":
            return bool((self.sharepoint_folder_url or "").strip())
        if mode == "site_path":
            return bool(
                (self.sharepoint_hostname or "").strip()
                and (self.sharepoint_site_path or "").strip()
            )
        return False

    # ------------------------------------------------------------ #
    # F-072 · obras agrupadas (postventa y VAR como entradas). SIN
    # valores en el codigo (DA11): vacio = apagado. Con VAR_OBRA_COD,
    # VAR_PARTIDA_DESDE es un entero >= 0 o no arranca (R2). sv3 casa la entrada (R14-R18).
    # ------------------------------------------------------------ #
    postventa_obra_cod: str | None = Field(None, alias="POSTVENTA_OBRA_COD")
    postventa_alias: str | None = Field(None, alias="POSTVENTA_ALIAS")
    var_obra_cod: str | None = Field(None, alias="VAR_OBRA_COD")
    var_alias: str | None = Field(None, alias="VAR_ALIAS")
    var_partida_desde: str | None = Field(None, alias="VAR_PARTIDA_DESDE")

    @property
    def obras_agrupadas(self) -> Ajustes:
        """Ajustes validados de las obras agrupadas (gemelo F-072)."""
        return ajustes_de(
            postventa_cod=self.postventa_obra_cod,
            var_cod=self.var_obra_cod,
            var_desde=self.var_partida_desde,
            postventa_alias=self.postventa_alias,
            var_alias=self.var_alias,
        )

    @model_validator(mode="after")
    def _validar_obras_agrupadas(self) -> Settings:
        """R2: el error nombra VAR_PARTIDA_DESDE y el servicio no arranca."""
        self.obras_agrupadas
        return self

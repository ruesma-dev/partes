# tests/test_f092_infra_alertas.py
"""F-092 · R38–R42: el aviso de lector caido (`infra/alertas_partes.json` y
`infra/add_alertas_partes.ps1`).

  - R38: la plantilla ARM declara el grupo de accion y las tres reglas sobre
    los logs de `log-partes-dev`, con ventanas y umbrales por parametro.
  - R39, R40: el script simula por defecto, despliega con `-Aplicar`, borra
    con `-Quitar` y falla sin destinatarios antes de llamar a Azure. Se
    comprueba leyendo y, si hay `powershell`, ejecutandolo con `az` doblado
    por una funcion que solo anota la llamada (nada sale a la red).
  - R41: ningun fichero versionado de la feature lleva correos, GUID ni IP.
  - R42: cada texto de log que busca una regla existe tal cual en el codigo
    del servicio que lo emite.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from harness.tiempos import escalar_timeout

RAIZ = Path(__file__).resolve().parents[1]
INFRA = RAIZ / "infra"
PLANTILLA = INFRA / "alertas_partes.json"
SCRIPT = INFRA / "add_alertas_partes.ps1"
POWERSHELL = shutil.which("powershell") or shutil.which("pwsh")
necesita_ps = pytest.mark.skipif(POWERSHELL is None,
                                 reason="powershell no esta en el PATH")

GRUPO = "ag-partes-avisos"
# regla -> (parametro de umbral, valor, parametro de ventana, valor, emisor)
REGLAS = {
    "partes-sv1-reinicios": (
        "umbralReinicios", 3, "ventanaReinicios", "PT30M",
        RAIZ / "services/partes-email/main.py"),
    "partes-sv1-ciclos-fallidos": (
        "umbralCiclosFallidos", 5, "ventanaCiclosFallidos", "PT15M",
        RAIZ / "services/partes-email/application/pipelines/polling_pipeline.py"),
    "partes-sv3-sin-pdf": (
        "umbralSinPdf", 1, "ventanaSinPdf", "PT15M",
        RAIZ / "services/partes-persistencia/application/pipelines/"
               "persist_parte_pipeline.py"),
}
APP_DE_REGLA = {"partes-sv1-reinicios": "ca-sv1-poller",
                "partes-sv1-ciclos-fallidos": "ca-sv1-poller",
                "partes-sv3-sin-pdf": "ca-sv3-persistencia"}

# R41: ficheros versionados de la feature (los que crea o reescribe).
FICHEROS_FEATURE = [
    PLANTILLA, SCRIPT,
    INFRA / "add_secrets_partes.ps1", INFRA / "lib_secretos_partes.ps1",
    INFRA / "README_partes.md", RAIZ / "docs/ARCHITECTURE.md",
    RAIZ / "tests/fixtures/f092_fotos.json",
    RAIZ / "specs/F-092-entrada-de-partes-robusta/requirements.md",
    RAIZ / "specs/F-092-entrada-de-partes-robusta/design.md",
    RAIZ / "specs/F-092-entrada-de-partes-robusta/tasks.md",
    RAIZ / "progress/spec_F-092.md",
] + sorted(RAIZ.glob("tests/test_f092_*.py")) + sorted(
    RAIZ.glob("services/*/tests/test_f092_*.py"))
FICHEROS_FEATURE = [r for r in FICHEROS_FEATURE if r.exists()]


@pytest.fixture(scope="module")
def plantilla() -> dict:
    return json.loads(PLANTILLA.read_text(encoding="utf-8"))


def _recursos(plantilla: dict, tipo: str) -> dict[str, dict]:
    return {r["name"]: r for r in plantilla["resources"]
            if r["type"].lower() == tipo.lower()}


def _codigo(ruta: Path) -> str:
    return "\n".join(l for l in ruta.read_text(encoding="utf-8").splitlines()
                     if not l.lstrip().startswith("#"))


# ---------------------------------------------------------------- R38 -----

def test_f092_r38_parametros(plantilla) -> None:
    p = plantilla["parameters"]
    for nombre in ("correos", "workspaceId", "tags"):
        assert nombre in p, nombre
        assert "defaultValue" not in p[nombre], nombre
    for umbral, valor, ventana, tramo, _ in REGLAS.values():
        assert p[umbral]["defaultValue"] == valor, umbral
        assert p[ventana]["defaultValue"] == tramo, ventana


def test_f092_r38_grupo_de_accion_con_un_correo_por_direccion(plantilla) -> None:
    grupos = _recursos(plantilla, "Microsoft.Insights/actionGroups")
    assert list(grupos) == [GRUPO]
    grupo = grupos[GRUPO]
    assert grupo["tags"] == "[parameters('tags')]"
    copia = grupo["properties"]["copy"]
    assert [c["name"] for c in copia] == ["emailReceivers"]
    assert "parameters('correos')" in json.dumps(plantilla["variables"])
    assert "emailAddress" in copia[0]["input"]


def test_f092_r38_tres_reglas(plantilla) -> None:
    reglas = _recursos(plantilla, "Microsoft.Insights/scheduledQueryRules")
    assert sorted(reglas) == sorted(REGLAS)
    for nombre, (umbral, _, ventana, _, _) in REGLAS.items():
        r = reglas[nombre]
        props = r["properties"]
        assert r["tags"] == "[parameters('tags')]"
        assert props["scopes"] == ["[parameters('workspaceId')]"]
        assert props["evaluationFrequency"] == "PT5M"
        assert props["windowSize"] == f"[parameters('{ventana}')]"
        assert props["autoMitigate"] is True
        [criterio] = props["criteria"]["allOf"]
        assert criterio["timeAggregation"] == "Count"
        assert criterio["operator"] == "GreaterThanOrEqual"
        assert criterio["threshold"] == f"[parameters('{umbral}')]"
        assert criterio["query"].startswith("ContainerAppConsoleLogs_CL")
        assert f"ContainerAppName_s == '{APP_DE_REGLA[nombre]}'" in criterio["query"]
        assert GRUPO in json.dumps(props["actions"])


# ------------------------------------------------------------ R39, R40 ----

def test_f092_r39_parametros_del_script() -> None:
    codigo = _codigo(SCRIPT)
    m = re.search(r"param\s*\((.*?)\)\s*\n", codigo, re.DOTALL | re.IGNORECASE)
    assert m
    for p in (r"\[string\]\s*\$Correos", r"\[switch\]\s*\$Aplicar",
              r"\[switch\]\s*\$Quitar"):
        assert re.search(p, m.group(1)), p


def test_f092_r39_simula_por_defecto_y_crea_con_aplicar() -> None:
    codigo = _codigo(SCRIPT)
    assert "az deployment group what-if" in codigo
    assert "az deployment group create" in codigo
    assert re.search(r"if\s*\(\$Aplicar\)\s*\{[^}]*az deployment group create",
                     codigo, re.DOTALL)


def test_f092_r39_quitar_borra_las_tres_y_el_grupo() -> None:
    codigo = _codigo(SCRIPT)
    for nombre in list(REGLAS) + [GRUPO]:
        assert f'"{nombre}"' in codigo, nombre
    assert "az resource delete" in codigo
    assert "Microsoft.Insights/scheduledQueryRules" in codigo
    assert "Microsoft.Insights/actionGroups" in codigo


def test_f092_r39_parametros_en_fichero_temporal_borrado() -> None:
    codigo = _codigo(SCRIPT)
    assert re.search(r"finally\s*\{[^}]*Remove-Item\s+\$tmp", codigo, re.DOTALL)
    assert "UTF8Encoding($false)" in codigo
    assert '--parameters "@$tmp"' in codigo


def test_f092_r40_destinatarios_antes_de_azure() -> None:
    codigo = _codigo(SCRIPT)
    assert "$ALERTA_CORREOS" in codigo
    pos_comprobacion = codigo.find("Sin destinatarios")
    assert pos_comprobacion != -1
    assert pos_comprobacion < codigo.find("az monitor log-analytics")
    assert pos_comprobacion < codigo.find("az deployment")


def _ejecutar(tmp_path: Path, argumentos: str, previo: str = "") -> list[str]:
    """Lanza el script con `az` doblado. Devuelve las lineas de salida."""
    cuerpo = (
        "$ErrorActionPreference = 'Stop'\r\n"
        "$Global:RG = 'rg-falso'; $Global:LAW = 'log-falso'\r\n"
        "$Global:TAGS = @('acens-project=partes', 'acens-environment=dev')\r\n"
        "$Global:ALERTA_CORREOS = $null\r\n"
        + previo +
        "function Invoke-RestMethod { throw 'RED PROHIBIDA EN TESTS' }\r\n"
        "function az {\r\n"
        "  $linea = $args -join ' '\r\n"
        "  [Console]::Out.WriteLine('AZ|' + $linea)\r\n"
        "  $i = [array]::IndexOf($args, '--parameters')\r\n"
        "  if ($i -ge 0) {\r\n"
        "    $f = ([string]$args[$i + 1]).Substring(1)\r\n"
        "    [Console]::Out.WriteLine('PARAMS|' + ((Get-Content -Raw $f) -replace '\\s', ''))\r\n"
        "  }\r\n"
        "  $global:LASTEXITCODE = 0\r\n"
        "  if ($linea -like 'monitor log-analytics workspace show*') {"
        " return '/recurso/falso/log-falso' }\r\n"
        "}\r\n"
        "try {\r\n"
        f"  & '{SCRIPT}' {argumentos}\r\n"
        "  Write-Output 'FIN|OK'\r\n"
        "} catch { Write-Output ('FIN|ERROR|' + $_.Exception.Message) }\r\n")
    fichero = tmp_path / "prueba.ps1"
    fichero.write_text(cuerpo, encoding="utf-8-sig")
    r = subprocess.run(
        [POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
         "Bypass", "-File", str(fichero)],
        capture_output=True, text=True, check=False, timeout=escalar_timeout(120))
    assert r.returncode == 0, r.stderr
    return [l for l in r.stdout.splitlines() if l.strip()]


_CORREO = "persona" + "@" + "ejemplo.invalid"


@necesita_ps
def test_f092_r40_sin_destinatarios_falla_sin_llamar_a_azure(tmp_path) -> None:
    lineas = _ejecutar(tmp_path, "")
    assert not [l for l in lineas if l.startswith("AZ|")], lineas
    assert lineas[-1].startswith("FIN|ERROR|")
    assert "destinatarios" in lineas[-1]


@necesita_ps
def test_f092_r39_sin_aplicar_solo_simula(tmp_path) -> None:
    lineas = _ejecutar(tmp_path, f"-Correos '{_CORREO}'")
    llamadas = [l for l in lineas if l.startswith("AZ|")]
    assert lineas[-1] == "FIN|OK", lineas
    assert any("deployment group what-if" in l for l in llamadas), llamadas
    assert not any("deployment group create" in l for l in llamadas)
    assert not any("resource delete" in l for l in llamadas)
    [params] = [l for l in lineas if l.startswith("PARAMS|")]
    datos = json.loads(params[len("PARAMS|"):])["parameters"]
    assert datos["correos"]["value"] == _CORREO
    assert datos["workspaceId"]["value"] == "/recurso/falso/log-falso"
    assert datos["tags"]["value"] == {"acens-project": "partes",
                                      "acens-environment": "dev"}


@necesita_ps
def test_f092_r39_aplicar_despliega_y_lee_la_copia_local(tmp_path) -> None:
    otro = "otra" + "@" + "ejemplo.invalid"
    lineas = _ejecutar(tmp_path, "-Aplicar",
                       f"$Global:ALERTA_CORREOS = '{_CORREO}; {otro}'\r\n")
    llamadas = [l for l in lineas if l.startswith("AZ|")]
    assert lineas[-1] == "FIN|OK", lineas
    assert any("deployment group create" in l and "rg-falso" in l
               for l in llamadas), llamadas
    assert not any("what-if" in l for l in llamadas)
    [params] = [l for l in lineas if l.startswith("PARAMS|")]
    datos = json.loads(params[len("PARAMS|"):])["parameters"]
    assert datos["correos"]["value"] == f"{_CORREO},{otro}"


@necesita_ps
def test_f092_r39_correo_mal_formado_falla_sin_azure(tmp_path) -> None:
    lineas = _ejecutar(tmp_path, "-Correos 'no-es-un-correo'")
    assert not [l for l in lineas if l.startswith("AZ|")], lineas
    assert lineas[-1].startswith("FIN|ERROR|")


@necesita_ps
def test_f092_r39_quitar_borra_reglas_y_grupo(tmp_path) -> None:
    lineas = _ejecutar(tmp_path, "-Quitar")
    llamadas = [l for l in lineas if l.startswith("AZ|")]
    assert lineas[-1] == "FIN|OK", lineas
    borrados = [l for l in llamadas if "resource delete" in l]
    assert len(borrados) == 4, llamadas
    for nombre in REGLAS:
        assert any(f"-n {nombre} " in l and "scheduledQueryRules" in l
                   for l in borrados), nombre
    assert "actionGroups" in borrados[-1] and GRUPO in borrados[-1]
    assert not any("deployment" in l for l in llamadas)


def test_f092_r39_ps1_en_crlf_y_sin_bom() -> None:
    crudo = SCRIPT.read_bytes()
    assert not crudo.startswith(b"\xef\xbb\xbf")
    lineas = crudo.split(b"\n")[:-1]
    assert lineas and all(l.endswith(b"\r") for l in lineas)
    crudo.decode("ascii")


@necesita_ps
def test_f092_r39_sintaxis_valida(tmp_path) -> None:
    fichero = tmp_path / "parse.ps1"
    fichero.write_text(
        "$e = $null\r\n"
        f"[void][System.Management.Automation.Language.Parser]::ParseFile('{SCRIPT}',"
        " [ref]$null, [ref]$e)\r\n'ERRORES|' + @($e).Count\r\n", encoding="utf-8")
    r = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive",
                        "-ExecutionPolicy", "Bypass", "-File", str(fichero)],
                       capture_output=True, text=True, check=False, timeout=escalar_timeout(120))
    assert "ERRORES|0" in r.stdout, r.stdout + r.stderr


# ---------------------------------------------------------------- R41 -----

_BUZON_DE_ENTRADA = "partes" + "@" + "ruesma.es"
_CORREO_RE = re.compile(r"[\w.+-]+@[\w-]+\.[A-Za-z]{2,}")
_GUID_RE = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
                      r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
_IP_RE = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])")


@pytest.mark.parametrize("ruta", FICHEROS_FEATURE,
                         ids=lambda r: str(r.relative_to(RAIZ)))
def test_f092_r41_sin_correos_guid_ni_ip(ruta) -> None:
    # El buzon de entrada del sistema ya estaba documentado antes de F-092 y no
    # es destinatario de ningun aviso: es la unica direccion tolerada.
    # La version de esquema de ARM (`contentVersion`) tiene forma de IP y no lo es.
    texto = ruta.read_text(encoding="utf-8").replace(_BUZON_DE_ENTRADA, "")
    texto = re.sub(r'contentVersion"?\s*[:=]\s*"1\.0\.0\.0"', "", texto)
    assert not _CORREO_RE.search(texto), _CORREO_RE.search(texto).group(0)
    assert not _GUID_RE.search(texto), _GUID_RE.search(texto).group(0)
    assert not _IP_RE.search(texto), _IP_RE.search(texto).group(0)


# ---------------------------------------------------------------- R42 -----

def _textos_buscados(consulta: str) -> list[str]:
    return re.findall(r"Log_s\s+(?:has|contains)\s+'([^']+)'", consulta)


def test_f092_r42_cada_texto_existe_en_su_emisor(plantilla) -> None:
    reglas = _recursos(plantilla, "Microsoft.Insights/scheduledQueryRules")
    for nombre, (*_, emisor) in REGLAS.items():
        consulta = reglas[nombre]["properties"]["criteria"]["allOf"][0]["query"]
        textos = _textos_buscados(consulta)
        assert textos, nombre
        codigo = emisor.read_text(encoding="utf-8")
        for texto in textos:
            assert texto in codigo, (nombre, texto, emisor.name)

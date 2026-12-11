# tests/test_f092_infra_secretos.py
"""F-092 · R30–R37: `infra/add_secrets_partes.ps1` y `infra/lib_secretos_partes.ps1`.

Dos clases de prueba:

  - Lectura estatica de los dos scripts: parametros, sin `--value` ni fichero
    con el valor, ningun valor ni token en `Write-Host`/`throw`, relectura y
    restauracion, recordatorio de reiniciar, CRLF y sin BOM.
  - Ejecucion con `powershell -NoProfile` (si esta en el PATH; si no, se
    saltan) de `Test-FormaSecreto` y de `Publish-SecretoVerificado` con
    `Invoke-Kv` doblado. Nada toca la red: `Invoke-RestMethod` y `az` se
    sustituyen por funciones que fallan si alguien las llama.

Los valores de prueba son inventados y no se parecen a ningun secreto real.
"""
from __future__ import annotations

import base64
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from harness.tiempos import escalar_timeout

INFRA = Path(__file__).resolve().parents[1] / "infra"
SCRIPT = INFRA / "add_secrets_partes.ps1"
LIB = INFRA / "lib_secretos_partes.ps1"
POWERSHELL = shutil.which("powershell") or shutil.which("pwsh")

necesita_ps = pytest.mark.skipif(POWERSHELL is None,
                                 reason="powershell no esta en el PATH")

NOMBRES = ("GRAPH-KEY", "SIGRID-API-FUNCTION-KEY", "GEMINI-API-KEY",
           "ANTHROPIC-API-KEY", "OPENAI-API-KEY", "SESAME-TOKEN")

# Variables de PowerShell que llevan un valor secreto o el token.
_VARIABLES_SECRETAS = r"\$(val|Valor|sec|token|Token)\b|\.Valor\b"


def _codigo(ruta: Path) -> str:
    """El script sin comentarios de linea (lo que de verdad se ejecuta)."""
    return "\n".join(l for l in ruta.read_text(encoding="utf-8").splitlines()
                     if not l.lstrip().startswith("#"))


@pytest.fixture(scope="module")
def script() -> str:
    return _codigo(SCRIPT)


@pytest.fixture(scope="module")
def lib() -> str:
    return _codigo(LIB)


def _ps(codigo: str, tmp_path: Path) -> subprocess.CompletedProcess:
    """Ejecuta `codigo` en un powershell limpio, sin red: las llamadas que
    saldrian fuera se sustituyen por funciones que fallan."""
    cuerpo = (
        "$ErrorActionPreference = 'Stop'\r\n"
        "function Invoke-RestMethod { throw 'RED PROHIBIDA EN TESTS' }\r\n"
        "function Invoke-WebRequest { throw 'RED PROHIBIDA EN TESTS' }\r\n"
        "function az { throw 'AZ PROHIBIDO EN TESTS' }\r\n"
        f". '{LIB}'\r\n"
        + codigo)
    fichero = tmp_path / "prueba.ps1"
    fichero.write_text(cuerpo, encoding="utf-8-sig")
    return subprocess.run(
        [POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
         "Bypass", "-File", str(fichero)],
        capture_output=True, text=True, check=False, timeout=escalar_timeout(120))


# ---------------------------------------------------------------- R30 -----

def test_f092_r30_parametros(script) -> None:
    m = re.search(r"param\s*\((.*?)\)\s*\n", script, re.DOTALL | re.IGNORECASE)
    assert m, "sin param()"
    assert re.search(r"\[string\[\]\]\s*\$Solo\b", m.group(1))
    assert re.search(r"\[switch\]\s*\$SoloValidar\b", m.group(1))


def test_f092_r30_conserva_los_seis_nombres(script) -> None:
    for nombre in NOMBRES:
        assert re.search(rf'"{re.escape(nombre)}"\s*=\s*"', script), nombre


def test_f092_r30_desconocidos_antes_de_pedir_nada(script) -> None:
    pos_comprobacion = script.find("desconocid")
    assert pos_comprobacion != -1, "no comprueba los nombres de -Solo"
    assert pos_comprobacion < script.find("Read-Host")


@necesita_ps
def test_f092_r30_solo_con_nombre_desconocido_falla_sin_pedir(tmp_path) -> None:
    r = subprocess.run(
        [POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
         "Bypass", "-File", str(SCRIPT), "-Solo", "GRAPH-KEY,NO-EXISTE"],
        capture_output=True, text=True, check=False, timeout=escalar_timeout(120), cwd=tmp_path)
    salida = r.stdout + r.stderr
    assert r.returncode != 0
    assert "NO-EXISTE" in salida
    assert "desconocid" in salida.lower()
    assert "Read-Host" not in salida and "Pega el valor" not in salida


def test_f092_r30_vacio_salta(script) -> None:
    assert re.search(r"IsNullOrEmpty\(\$val\)", script)
    assert "saltado" in script


# ---------------------------------------------------------------- R31 -----

def test_f092_r31_la_lib_define_la_regla(lib) -> None:
    assert re.search(r"function\s+Test-FormaSecreto\b", lib)


def test_f092_r31_el_script_carga_la_lib_y_valida_antes_de_subir(script) -> None:
    assert re.search(r'^\.\s+\(?Join-Path\s+\$PSScriptRoot\s+"lib_secretos_partes\.ps1"',
                     script, re.MULTILINE)
    assert script.find("Test-FormaSecreto") < script.find(
        "Publish-SecretoVerificado -")


def test_f092_r31_sigue_y_sale_con_error(script) -> None:
    assert "$fallos++" in script
    assert re.search(r"if\s*\(\$fallos\s*-gt\s*0\)\s*\{\s*exit\s+1", script)


_JSON_BUENO = json.dumps({"tenant_id": "t-falso", "client_id": "c-falso",
                          "client_secret": "s-falso"})
_CASOS_FORMA = [
    # (nombre, valor, vale)
    ("GRAPH-KEY", _JSON_BUENO, True),
    ("GRAPH-KEY", base64.b64encode(_JSON_BUENO.encode()).decode(), True),
    ("GRAPH-KEY", "{tenant_id:t-falso,client_id:c-falso,client_secret:s-falso}",
     False),
    ("GRAPH-KEY", "{'tenant_id':'t','client_id':'c','client_secret':'s'}", False),
    ("GRAPH-KEY", json.dumps({"tenant_id": "t", "client_id": "c",
                              "client_secret": ""}), False),
    ("GRAPH-KEY", json.dumps({"tenant_id": "t", "client_id": "c"}), False),
    ("GRAPH-KEY", "no-es-json", False),
    ("GRAPH-KEY", "12345", False),
    ("GEMINI-API-KEY", "clave-falsa-123", True),
    ("GEMINI-API-KEY", "clave falsa", False),
    ("GEMINI-API-KEY", "clave-falsa\n", False),
    ("SESAME-TOKEN", '"token-falso"', False),
    ("SESAME-TOKEN", "'token-falso'", False),
    ("SESAME-TOKEN", "", False),
]


@necesita_ps
def test_f092_r31_test_forma_secreto(tmp_path) -> None:
    casos = [{"n": n, "v": v} for n, v, _ in _CASOS_FORMA]
    (tmp_path / "casos.json").write_text(json.dumps(casos), encoding="utf-8")
    r = _ps(
        f"$casos = Get-Content -Raw -Encoding UTF8 '{tmp_path / 'casos.json'}'"
        " | ConvertFrom-Json\r\n"
        "foreach ($c in $casos) {\r\n"
        "  $regla = Test-FormaSecreto -Nombre $c.n -Valor $c.v\r\n"
        "  if ($null -eq $regla) { 'VALE' } else { 'NO|' + $regla }\r\n"
        "}\r\n", tmp_path)
    assert r.returncode == 0, r.stderr
    lineas = [l for l in r.stdout.splitlines() if l.strip()]
    assert len(lineas) == len(_CASOS_FORMA), r.stdout
    for (nombre, valor, vale), linea in zip(_CASOS_FORMA, lineas):
        assert (linea == "VALE") is vale, (nombre, valor, linea)
        if not vale:
            regla = linea[3:]
            assert regla.strip(), (nombre, valor)
            # R34: la regla nunca lleva el valor ni un trozo de el.
            for trozo in re.findall(r"[\w-]{4,}", valor):
                if trozo not in ("tenant_id", "client_id", "client_secret"):
                    assert trozo not in regla, (trozo, regla)


# ------------------------------------------------------------- R32, R33 ---

def test_f092_r32_sin_value_ni_fichero(script, lib) -> None:
    for texto in (script, lib):
        assert "--value" not in texto
        assert "--file" not in texto
        for prohibido in ("Out-File", "Set-Content", "Add-Content",
                          "WriteAllText", "WriteAllBytes", "Export-Clixml"):
            assert prohibido not in texto, prohibido
    assert "az keyvault secret set" not in script


def test_f092_r32_api_rest_con_bytes_utf8_y_tls12(lib, script) -> None:
    assert "vault.azure.net/secrets/${Nombre}?api-version=" in lib
    assert re.search(r"UTF8\.GetBytes\(", lib)
    assert re.search(r"ConvertTo-Json", lib)
    assert "Tls12" in script
    assert re.search(r"az account get-access-token --resource https://vault\.azure\.net",
                     script)


def test_f092_r33_relee_compara_y_restaura(lib) -> None:
    m = re.search(r"function\s+Publish-SecretoVerificado\b(.*?)\n\}", lib, re.DOTALL)
    assert m, "sin Publish-SecretoVerificado"
    cuerpo = m.group(1)
    assert "-ceq" in cuerpo
    assert cuerpo.count("-Metodo PUT") == 2  # subida y vuelta atras
    assert cuerpo.count("-Metodo GET") == 2  # anterior y relectura


_DOBLE_KV = (
    "$Global:llamadas = New-Object System.Collections.ArrayList\r\n"
    "function Invoke-Kv {\r\n"
    "  param([string]$Metodo, [string]$Url, [string]$Token, [string]$Valor)\r\n"
    "  [void]$Global:llamadas.Add(\"$Metodo $Valor\")\r\n"
    "  if ($Metodo -eq 'PUT') { $Global:guardado = $Valor;"
    " return @{ Codigo = 200; Valor = $null } }\r\n"
    "  $n = @($Global:llamadas | Where-Object { $_ -like 'GET*' }).Count\r\n"
    "  if ($n -eq 1) { return $Global:antes }\r\n"
    "  return @{ Codigo = 200; Valor = $Global:releido }\r\n"
    "}\r\n"
)


def _publicar(tmp_path: Path, antes: str, releido: str) -> tuple[str, list[str]]:
    r = _ps(
        _DOBLE_KV
        + f"$Global:antes = {antes}\r\n"
        + f"$Global:releido = {releido}\r\n"
        + "try {\r\n"
          "  Publish-SecretoVerificado -Vault 'kv-falso' -Nombre 'GEMINI-API-KEY'"
          " -Valor 'nuevo-falso' -Token 'tok-falso'\r\n"
          "  'RESULTADO|OK'\r\n"
          "} catch { 'RESULTADO|ERROR|' + $_.Exception.Message }\r\n"
          "$Global:llamadas | ForEach-Object { 'LLAMADA|' + $_ }\r\n",
        tmp_path)
    assert r.returncode == 0, r.stderr
    lineas = r.stdout.splitlines()
    resultado = next(l for l in lineas if l.startswith("RESULTADO|"))
    llamadas = [l[len("LLAMADA|"):].strip() for l in lineas
                if l.startswith("LLAMADA|")]
    return resultado, llamadas


@necesita_ps
def test_f092_r33_relectura_igual_no_restaura(tmp_path) -> None:
    resultado, llamadas = _publicar(
        tmp_path, "@{ Codigo = 200; Valor = 'viejo-falso' }", "'nuevo-falso'")
    assert resultado == "RESULTADO|OK"
    assert llamadas == ["GET", "PUT nuevo-falso", "GET"]


@necesita_ps
def test_f092_r33_relectura_distinta_restaura_el_anterior(tmp_path) -> None:
    resultado, llamadas = _publicar(
        tmp_path, "@{ Codigo = 200; Valor = 'viejo-falso' }", "'NUEVO-FALSO'")
    assert resultado.startswith("RESULTADO|ERROR|")
    assert llamadas == ["GET", "PUT nuevo-falso", "GET", "PUT viejo-falso"]
    # R34: ni el valor nuevo ni el anterior en el mensaje.
    assert "nuevo-falso" not in resultado.lower()
    assert "viejo-falso" not in resultado.lower()


@necesita_ps
def test_f092_r33_relectura_distinta_sin_anterior_no_restaura(tmp_path) -> None:
    resultado, llamadas = _publicar(
        tmp_path, "@{ Codigo = 404; Valor = $null }", "'otro-falso'")
    assert resultado.startswith("RESULTADO|ERROR|")
    assert llamadas == ["GET", "PUT nuevo-falso", "GET"]


@necesita_ps
def test_f092_r33_lectura_previa_fallida_no_sube(tmp_path) -> None:
    resultado, llamadas = _publicar(
        tmp_path, "@{ Codigo = 403; Valor = $null }", "'nuevo-falso'")
    assert resultado.startswith("RESULTADO|ERROR|")
    assert llamadas == ["GET"]


# ---------------------------------------------------------------- R34 -----

@pytest.mark.parametrize("ruta", [SCRIPT, LIB], ids=lambda r: r.name)
def test_f092_r34_ningun_valor_en_pantalla_ni_en_errores(ruta) -> None:
    for linea in _codigo(ruta).splitlines():
        if re.search(r"\b(Write-Host|Write-Output|Write-Error|Write-Warning|throw)\b",
                     linea):
            assert not re.search(_VARIABLES_SECRETAS, linea), linea


def test_f092_r34_el_token_no_va_a_az(script) -> None:
    for linea in script.splitlines():
        if re.match(r"\s*az\s", linea):
            assert not re.search(_VARIABLES_SECRETAS, linea), linea


# ---------------------------------------------------------------- R35 -----

def test_f092_r35_solo_validar_no_sube_ni_pide_token(script) -> None:
    inicio = script.find("if (-not $SoloValidar) {")
    assert inicio != -1
    bloque = script[inicio:script.find("\n}", inicio)]
    assert "get-access-token" in bloque
    assert script.count("get-access-token") == 1
    pos_corte = script.find("if ($SoloValidar)")
    assert pos_corte != -1
    assert pos_corte < script.find("Publish-SecretoVerificado -")


# ---------------------------------------------------------------- R36 -----

def test_f092_r36_recuerda_reiniciar_sin_reiniciar(script) -> None:
    assert re.search(r"\$cambiados\.Count\s*-gt\s*0", script)
    assert re.search(r"Write-Host[^\n]*reinici", script, re.IGNORECASE)
    assert "revision restart" not in script
    assert "containerapp" not in script


# ---------------------------------------------------------------- R37 -----

@pytest.mark.parametrize("ruta", [SCRIPT, LIB], ids=lambda r: r.name)
def test_f092_r37_ps1_en_crlf_y_sin_bom(ruta) -> None:
    crudo = ruta.read_bytes()
    assert not crudo.startswith(b"\xef\xbb\xbf"), ruta.name
    lineas = crudo.split(b"\n")[:-1]
    assert lineas and all(l.endswith(b"\r") for l in lineas), ruta.name
    crudo.decode("ascii")  # sin caracteres que 5.1 lea mal sin BOM


@necesita_ps
@pytest.mark.parametrize("ruta", [SCRIPT, LIB], ids=lambda r: r.name)
def test_f092_r37_sintaxis_valida(ruta, tmp_path) -> None:
    r = _ps(
        "$errores = $null\r\n"
        f"[void][System.Management.Automation.Language.Parser]::ParseFile('{ruta}',"
        " [ref]$null, [ref]$errores)\r\n"
        "'ERRORES|' + @($errores).Count\r\n"
        "$errores | ForEach-Object { $_.Message }\r\n", tmp_path)
    assert "ERRORES|0" in r.stdout, r.stdout + r.stderr

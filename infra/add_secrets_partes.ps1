# add_secrets_partes.ps1
# Carga en el Key Vault de PARTES los secretos de la app, pedidos de forma
# SEGURA (no se guardan en disco ni se imprimen). Correlo DESPUES de
# fase1_infra_partes.ps1 (PG-PASSWORD ya la dejo ese script).
#
# F-092: cada valor se valida antes de subirlo (GRAPH-KEY, JSON con
# tenant_id, client_id y client_secret, o su base64; los demas, sin blancos
# ni comillas alrededor), se sube por la API REST del Key Vault (ni por la
# linea de comandos ni por disco) y se relee para compararlo con lo tecleado.
# Si no coincide, vuelve a subir el valor anterior y da error.
#
# Uso:
#     . .\00_vars_partes.ps1
#     .\add_secrets_partes.ps1                                 # los seis
#     .\add_secrets_partes.ps1 -Solo GRAPH-KEY                 # solo ese
#     .\add_secrets_partes.ps1 -Solo GRAPH-KEY -SoloValidar    # valida, no sube
#
# Las apps no toman un valor nuevo hasta reiniciar su revision: el script lo
# recuerda, pero no reinicia nada.

param(
    [string[]]$Solo,
    [switch]$SoloValidar
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "lib_secretos_partes.ps1")

# Nombre de secreto en KV  ->  descripcion de lo que tienes que pegar.
$secretos = [ordered]@{
    "GRAPH-KEY"               = "JSON de Graph {tenant_id,client_id,client_secret} (correo + SharePoint)"
    "SIGRID-API-FUNCTION-KEY" = "function key de sigrid-api"
    "GEMINI-API-KEY"          = "clave de Gemini (sv2, primario)"
    "ANTHROPIC-API-KEY"       = "clave de Anthropic (sv2, alterno) - opcional"
    "OPENAI-API-KEY"          = "clave de OpenAI (sv2, alterno) - opcional"
    "SESAME-TOKEN"            = "token de la API de Sesame HR, Bearer, solo sv3; rotado y, si Sesame lo permite, de solo lectura - opcional hasta encender Sesame (F-077)"
}

# -Solo: los nombres se comprueban antes de pedir ningun valor (R30).
$nombres = @($secretos.Keys)
if ($Solo) {
    $pedidos = @($Solo | ForEach-Object { $_ -split "," } | ForEach-Object { $_.Trim() } | Where-Object { $_ })
    $desconocidos = @($pedidos | Where-Object { -not $secretos.Contains($_) })
    if ($desconocidos.Count -gt 0) {
        throw "Secreto(s) desconocido(s) en -Solo: $($desconocidos -join ', '). Validos: $($nombres -join ', ')"
    }
    $nombres = $pedidos
}

$token = $null
if (-not $SoloValidar) {
    if (-not $KV) { throw "Falta `$KV. Haz primero:  . .\00_vars_partes.ps1" }
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $token = az account get-access-token --resource https://vault.azure.net --query accessToken -o tsv
    if ($LASTEXITCODE -ne 0 -or -not $token) {
        throw "Sin token del Key Vault: haz az login"
    }
}

$fallos = 0
$cambiados = @()
foreach ($nombre in $nombres) {
    Write-Host "`n$nombre  ->  $($secretos[$nombre])" -ForegroundColor Cyan
    $sec = Read-Host "  Pega el valor (vacio para SALTAR)" -AsSecureString
    $val = [System.Net.NetworkCredential]::new("", $sec).Password
    if ([string]::IsNullOrEmpty($val)) {
        Write-Host "  (saltado)" -ForegroundColor DarkGray
        continue
    }
    $regla = Test-FormaSecreto -Nombre $nombre -Valor $val
    if ($regla) {
        Write-Host "  NO se sube: $regla" -ForegroundColor Red
        $fallos++
        continue
    }
    if ($SoloValidar) {
        Write-Host "  Forma correcta (no se sube nada: -SoloValidar)" -ForegroundColor Green
        continue
    }
    try {
        Publish-SecretoVerificado -Vault $KV -Nombre $nombre -Valor $val -Token $token
        Write-Host "  OK guardado y releido en $KV" -ForegroundColor Green
        $cambiados += $nombre
    } catch {
        Write-Host "  ERROR: $($_.Exception.Message)" -ForegroundColor Red
        $fallos++
    }
}

if ($cambiados.Count -gt 0) {
    Write-Host "`nCambiados: $($cambiados -join ', ')." -ForegroundColor Yellow
    Write-Host "Las apps no toman el valor nuevo hasta reiniciar su revision; este script no reinicia nada." -ForegroundColor Yellow
}

if (-not $SoloValidar) {
    Write-Host "`nSecretos en el Key Vault de partes:" -ForegroundColor Yellow
    az keyvault secret list --vault-name $KV --query "[].name" -o tsv
}

if ($fallos -gt 0) { exit 1 }

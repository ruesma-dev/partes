# add_alertas_partes.ps1
# Aviso de lector caido (F-092): un grupo de accion (ag-partes-avisos) y tres
# reglas de Azure Monitor sobre los logs de log-partes-dev, declaradas en
# alertas_partes.json:
#   - partes-sv1-reinicios        3 o mas arranques de ca-sv1-poller en 30 min
#   - partes-sv1-ciclos-fallidos  5 o mas "error en run_once" en 15 min
#   - partes-sv3-sin-pdf          un "SharePoint fallo (se guarda sin URL)" en 15 min
#                                 (solo avisa: nadie recupera ese PDF)
#
# Los destinatarios NUNCA van en un fichero versionado: llegan por -Correos o
# por $ALERTA_CORREOS de tu 00_vars_partes.local.ps1 (separados por comas).
#
# Uso:
#     . .\00_vars_partes.ps1          # y tu 00_vars_partes.local.ps1
#     .\add_alertas_partes.ps1 -Correos "<correo>"            # simulacion (what-if)
#     .\add_alertas_partes.ps1 -Correos "<correo>" -Aplicar   # despliega (idempotente)
#     .\add_alertas_partes.ps1 -Quitar                        # borra reglas y grupo

param(
    [string]$Correos,
    [switch]$Aplicar,
    [switch]$Quitar
)

$ErrorActionPreference = "Stop"
if (-not $RG -or -not $LAW) { throw "Falta `$RG o `$LAW. Haz primero:  . .\00_vars_partes.ps1" }

$plantilla = Join-Path $PSScriptRoot "alertas_partes.json"
$REGLAS = @("partes-sv1-reinicios", "partes-sv1-ciclos-fallidos", "partes-sv3-sin-pdf")
$GRUPO = "ag-partes-avisos"

if ($Quitar) {
    foreach ($regla in $REGLAS) {
        az resource delete -g $RG -n $regla --resource-type "Microsoft.Insights/scheduledQueryRules" --only-show-errors
        if ($LASTEXITCODE -ne 0) { throw "No se pudo borrar la regla $regla" }
    }
    az resource delete -g $RG -n $GRUPO --resource-type "Microsoft.Insights/actionGroups" --only-show-errors
    if ($LASTEXITCODE -ne 0) { throw "No se pudo borrar el grupo $GRUPO" }
    Write-Host "OK borradas las tres reglas y el grupo $GRUPO en $RG." -ForegroundColor Green
    return
}

# Destinatarios: antes de llamar a Azure (R40).
if (-not $Correos) { $Correos = $ALERTA_CORREOS }
$lista = @(([string]$Correos) -split "[,;]" | ForEach-Object { $_.Trim() } | Where-Object { $_ })
if ($lista.Count -eq 0) {
    throw "Sin destinatarios: pasa -Correos o define `$ALERTA_CORREOS en 00_vars_partes.local.ps1"
}
$malos = @($lista | Where-Object { $_ -notmatch "^[^@\s]+@[^@\s]+\.[^@\s]+$" })
if ($malos.Count -gt 0) { throw "Hay $($malos.Count) destinatario(s) sin forma de correo" }

$ws = az monitor log-analytics workspace show -g $RG -n $LAW --query id -o tsv
if ($LASTEXITCODE -ne 0 -or -not $ws) { throw "No encuentro el workspace $LAW en $RG" }

$etiquetas = @{}
foreach ($t in $TAGS) {
    $par = $t -split "=", 2
    $etiquetas[$par[0]] = $par[1]
}

$parametros = @{
    '$schema'      = "https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#"
    contentVersion = "1.0.0.0"
    parameters     = @{
        correos     = @{ value = ($lista -join ",") }
        workspaceId = @{ value = [string]$ws }
        tags        = @{ value = $etiquetas }
    }
}

# Parametros a un fichero temporal sin BOM (az en 5.1 rompe el JSON inline); no
# lleva secretos y se borra siempre.
$tmp = Join-Path $env:TEMP ("alertas_partes_{0}.json" -f [guid]::NewGuid().ToString("N"))
try {
    [System.IO.File]::WriteAllText($tmp, ($parametros | ConvertTo-Json -Depth 6), (New-Object System.Text.UTF8Encoding($false)))
    if ($Aplicar) {
        az deployment group create -g $RG -n alertas-partes --template-file $plantilla --parameters "@$tmp" --only-show-errors -o none
        if ($LASTEXITCODE -ne 0) { throw "El despliegue de las alertas fallo" }
        Write-Host "OK alertas de partes desplegadas en $RG ($($lista.Count) destinatario(s)). Azure manda un correo de alta a cada uno." -ForegroundColor Green
    } else {
        az deployment group what-if -g $RG -n alertas-partes --template-file $plantilla --parameters "@$tmp"
        if ($LASTEXITCODE -ne 0) { throw "La simulacion de las alertas fallo" }
        Write-Host "Simulacion hecha; no se ha creado nada. Para crear:  -Aplicar" -ForegroundColor Yellow
    }
} finally {
    Remove-Item $tmp -Force -ErrorAction SilentlyContinue
}

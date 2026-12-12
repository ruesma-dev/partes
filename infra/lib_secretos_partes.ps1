# lib_secretos_partes.ps1
# Funciones de add_secrets_partes.ps1 (F-092, R31-R34). Sin efectos al cargarse:
# solo define funciones. La cargan el script y los tests.
#
# Ninguna funcion imprime un valor ni lo mete en un mensaje de error: las
# reglas dicen QUE incumple el valor, nunca el valor.

# Lo que exige sv1 (token_provider.parse_graph_key) a GRAPH-KEY.
$Global:CLAVES_GRAPH_KEY = @("tenant_id", "client_id", "client_secret")

function ConvertFrom-JsonEstricto {
    # Devuelve el objeto si el texto es un objeto JSON con las claves de
    # GRAPH-KEY entre comillas dobles y sus valores como cadenas; si no, $null.
    # ConvertFrom-Json de 5.1 admite claves sin comillas y comillas simples, y
    # sv1 (json.loads de Python) no: por eso se exigen las comillas dobles.
    param([string]$Texto)
    if (-not $Texto.StartsWith("{")) { return $null }
    try { $obj = $Texto | ConvertFrom-Json -ErrorAction Stop } catch { return $null }
    if ($obj -isnot [System.Management.Automation.PSCustomObject]) { return $null }
    foreach ($clave in $Global:CLAVES_GRAPH_KEY) {
        if ($Texto -notmatch ('"' + $clave + '"\s*:\s*"')) { return $null }
    }
    return $obj
}

function Test-FormaSecreto {
    # $null si el valor vale; si no, el texto de la regla que incumple (R31).
    param(
        [Parameter(Mandatory = $true)][string]$Nombre,
        [AllowEmptyString()][string]$Valor
    )
    if ([string]::IsNullOrEmpty($Valor)) { return "esta vacio" }

    if ($Nombre -eq "GRAPH-KEY") {
        $texto = $Valor.TrimStart([char]0xFEFF).Trim()
        $obj = ConvertFrom-JsonEstricto -Texto $texto
        if ($null -eq $obj) {
            try {
                $plano = [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($texto))
                $obj = ConvertFrom-JsonEstricto -Texto $plano.TrimStart([char]0xFEFF).Trim()
            } catch { $obj = $null }
        }
        if ($null -eq $obj) {
            return "no es un JSON (ni su base64) con claves y valores entre comillas dobles"
        }
        foreach ($clave in $Global:CLAVES_GRAPH_KEY) {
            if ([string]::IsNullOrWhiteSpace([string]$obj.$clave)) {
                return "falta la clave $clave o esta vacia"
            }
        }
        return $null
    }

    if ($Valor -match "\s") { return "tiene blancos o saltos de linea" }
    if ($Valor -match "^[`"']" -or $Valor -match "[`"']$") { return "tiene comillas alrededor" }
    return $null
}

function Get-UrlSecretoKv {
    param([string]$Vault, [string]$Nombre)
    return "https://$Vault.vault.azure.net/secrets/${Nombre}?api-version=7.4"
}

function Invoke-Kv {
    # Una llamada a la API REST del Key Vault. Devuelve @{Codigo; Valor}; nunca
    # lanza ni escribe nada. El valor va en el cuerpo como bytes UTF-8 (5.1
    # mandaria una cadena en ISO-8859-1), nunca en la linea de comandos.
    param([string]$Metodo, [string]$Url, [string]$Token, [string]$Valor)
    $cabeceras = @{ Authorization = "Bearer $Token" }
    try {
        if ($Metodo -eq "PUT") {
            $cuerpo = [System.Text.Encoding]::UTF8.GetBytes((@{ value = $Valor } | ConvertTo-Json -Compress))
            $r = Invoke-RestMethod -Method Put -Uri $Url -Headers $cabeceras -Body $cuerpo -ContentType "application/json; charset=utf-8"
        } else {
            $r = Invoke-RestMethod -Method Get -Uri $Url -Headers $cabeceras
        }
        return @{ Codigo = 200; Valor = [string]$r.value }
    } catch {
        $codigo = 0
        $respuesta = $_.Exception.Response
        if ($null -ne $respuesta) { $codigo = [int]$respuesta.StatusCode }
        return @{ Codigo = $codigo; Valor = $null }
    }
}

function Publish-SecretoVerificado {
    # Sube el valor, lo relee y lo compara (R33). Si lo releido no coincide,
    # vuelve a subir el valor anterior (si lo habia) y lanza un error.
    param([string]$Vault, [string]$Nombre, [string]$Valor, [string]$Token)
    $url = Get-UrlSecretoKv -Vault $Vault -Nombre $Nombre
    $antes = Invoke-Kv -Metodo GET -Url $url -Token $Token
    if ($antes.Codigo -ne 200 -and $antes.Codigo -ne 404) {
        throw "No se pudo leer el valor anterior de $Nombre (HTTP $($antes.Codigo)); no se sube nada"
    }
    $subida = Invoke-Kv -Metodo PUT -Url $url -Token $Token -Valor $Valor
    if ($subida.Codigo -ne 200) {
        throw "La subida de $Nombre fallo (HTTP $($subida.Codigo))"
    }
    $leido = Invoke-Kv -Metodo GET -Url $url -Token $Token
    if ($leido.Codigo -eq 200 -and $leido.Valor -ceq $Valor) { return }
    if ($antes.Codigo -ne 200) {
        throw "Lo releido de $Nombre no coincide con lo tecleado y no habia valor anterior al que volver"
    }
    $vuelta = Invoke-Kv -Metodo PUT -Url $url -Token $Token -Valor $antes.Valor
    if ($vuelta.Codigo -ne 200) {
        throw "Lo releido de $Nombre no coincide y NO se pudo volver al anterior (HTTP $($vuelta.Codigo)): revisa sus versiones en el portal"
    }
    throw "Lo releido de $Nombre no coincide con lo tecleado: se ha vuelto a subir el valor anterior"
}

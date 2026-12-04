param(
    [ValidatePattern('^([01]\d|2[0-3]):[0-5]\d$')]
    [string]$Hora = '07:00',
    [switch]$Quitar
)

$ErrorActionPreference = 'Stop'
$solmartNombre = 'SolMart - Carga de datos'

if ($Quitar) {
    Unregister-ScheduledTask -TaskName $solmartNombre -Confirm:$false
    return
}

$solmartPython = (& python -c 'import sys; print(sys.executable)').Trim()
if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $solmartPython -PathType Leaf)) {
    throw 'No se pudo identificar el ejecutable de Python.'
}

$solmartScript = Join-Path $PSScriptRoot 'solmart_carga.py'
$solmartInicio = [datetime]::Today.Add([timespan]::ParseExact(
    $Hora, 'hh\:mm', [cultureinfo]::InvariantCulture))
$solmartAccion = New-ScheduledTaskAction -Execute $solmartPython -Argument ('"' + $solmartScript + '"') -WorkingDirectory $PSScriptRoot
$solmartDisparador = New-ScheduledTaskTrigger -Daily -At $solmartInicio
$solmartUsuario = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$solmartPrincipal = New-ScheduledTaskPrincipal -UserId $solmartUsuario -LogonType Interactive -RunLevel Limited
$solmartOpciones = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

Register-ScheduledTask -TaskName $solmartNombre -Action $solmartAccion -Trigger $solmartDisparador -Principal $solmartPrincipal -Settings $solmartOpciones -Description 'Carga los CSV de SolMart en SQLite cuando cambian.' -Force | Out-Null
Write-Output "Carga programada todos los dias a las $Hora (hora local)."

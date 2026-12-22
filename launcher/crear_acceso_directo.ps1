# Crea el acceso directo "DEYsing pro" en el Escritorio de Windows
$ErrorActionPreference = "Stop"

$desktop = [Environment]::GetFolderPath("Desktop")
if (-not $desktop -or -not (Test-Path $desktop)) {
    $desktop = Join-Path $env:USERPROFILE "Desktop"
}

$shortcutPath = Join-Path $desktop "DEYsing pro.lnk"
$vbsPath      = "D:\programacionprueba\edicionprueba\launcher\launch_deysing_pro.vbs"
$icoPath      = "D:\programacionprueba\edicionprueba\launcher\deysing_pro.ico"
$workDir      = "D:\programacionprueba\edicionprueba"

$wsh = New-Object -ComObject WScript.Shell
$sc  = $wsh.CreateShortcut($shortcutPath)
$sc.TargetPath       = "$env:SystemRoot\System32\wscript.exe"
$sc.Arguments        = "`"$vbsPath`""
$sc.WorkingDirectory = $workDir
$sc.Description      = "DEYsing pro — Estudio IA, Upscayl GPU y CorelDRAW"
if (Test-Path $icoPath) {
    $sc.IconLocation = "$icoPath,0"
}
$sc.Save()

Write-Output "SHORTCUT_CREATED=$shortcutPath"

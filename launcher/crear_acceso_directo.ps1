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

# Notificar a Windows Explorer para refrescar el ícono del Escritorio de inmediato
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class ShellIconRefresher {
    [DllImport("shell32.dll", CharSet = CharSet.Auto, SetLastError = true)]
    public static extern void SHChangeNotify(int wEventId, int uFlags, IntPtr dwItem1, IntPtr dwItem2);
}
"@
[ShellIconRefresher]::SHChangeNotify(0x08000000, 0x0000, [IntPtr]::Zero, [IntPtr]::Zero)

Write-Output "SHORTCUT_CREATED=$shortcutPath"

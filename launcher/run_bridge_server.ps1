# Inicia DEYsign pro en primer plano heredando el puente de sesión de Antigravity.
# Detiene primero cualquier instancia previa en el puerto 8000 y lanza uvicorn con cachés en D:.

$ErrorActionPreference = "SilentlyContinue"
$AppDir = "D:\programacionprueba\edicionprueba"
$VenvPy = Join-Path $AppDir "venv\Scripts\python.exe"

$conns = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
foreach ($c in $conns) {
    Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue
}
Start-Sleep -Milliseconds 300

$env:U2NET_HOME     = "D:\programacionprueba\.cache\u2net"
$env:XDG_CACHE_HOME = "D:\programacionprueba\.cache"

Set-Location $AppDir
& $VenvPy -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --app-dir $AppDir

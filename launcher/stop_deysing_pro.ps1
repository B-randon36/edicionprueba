# Detiene el servidor local en segundo plano de DEYsing pro (puerto 8000)
$conns = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
foreach ($c in $conns) {
    Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue
}
Write-Output "DEYsing pro detenido."

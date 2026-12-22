# Lanzador automático de DEYsing pro (Asistente de Taller - Letreros Pro)
# Inicia servicios locales necesarios en segundo plano, espera a que la web responda
# y abre la aplicación en modo ventana limpia (Chrome / Edge App Mode).

$ErrorActionPreference = "SilentlyContinue"

$AppDir   = "D:\programacionprueba\edicionprueba"
$VenvPy   = Join-Path $AppDir "venv\Scripts\python.exe"
$LogDir   = Join-Path $AppDir "logs"
$LogOut   = Join-Path $LogDir "deysing_pro.log"
$LogErr   = Join-Path $LogDir "deysing_pro.err.log"
$BaseUrl   = "http://127.0.0.1:8000"
$HealthUrl = "$BaseUrl/"

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

function Test-UrlReady([string]$Url, [int]$TimeoutSec = 2) {
    try {
        $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec $TimeoutSec
        return ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 500)
    } catch {
        return $false
    }
}

function Open-DeysingApp([string]$Url) {
    $chromePaths = @(
        "C:\Program Files\Google\Chrome\Application\chrome.exe",
        "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        (Join-Path $env:LOCALAPPDATA "Google\Chrome\Application\chrome.exe")
    )
    foreach ($cp in $chromePaths) {
        if ($cp -and (Test-Path $cp)) {
            Start-Process -FilePath $cp -ArgumentList "--app=$Url", "--start-maximized"
            return
        }
    }

    $edgePaths = @(
        "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        "C:\Program Files\Microsoft\Edge\Application\msedge.exe"
    )
    foreach ($ep in $edgePaths) {
        if ($ep -and (Test-Path $ep)) {
            Start-Process -FilePath $ep -ArgumentList "--app=$Url", "--start-maximized"
            return
        }
    }

    Start-Process $Url
}

function Show-Splash([string]$StatusText) {
    $form = New-Object System.Windows.Forms.Form
    $form.Text = "DEYsing pro"
    $form.Size = New-Object System.Drawing.Size(390, 155)
    $form.StartPosition = "CenterScreen"
    $form.FormBorderStyle = "None"
    $form.TopMost = $true
    $form.BackColor = [System.Drawing.Color]::FromArgb(15, 23, 42)

    $border = New-Object System.Windows.Forms.Panel
    $border.Dock = "Fill"
    $border.Padding = New-Object System.Windows.Forms.Padding(2)
    $border.BackColor = [System.Drawing.Color]::FromArgb(56, 189, 248)

    $inner = New-Object System.Windows.Forms.Panel
    $inner.Dock = "Fill"
    $inner.BackColor = [System.Drawing.Color]::FromArgb(15, 23, 42)

    $title = New-Object System.Windows.Forms.Label
    $title.Text = "DEYsing pro"
    $title.Font = New-Object System.Drawing.Font("Segoe UI", 20, [System.Drawing.FontStyle]::Bold)
    $title.ForeColor = [System.Drawing.Color]::White
    $title.AutoSize = $false
    $title.TextAlign = "MiddleCenter"
    $title.SetBounds(15, 22, 356, 42)

    $sub = New-Object System.Windows.Forms.Label
    $sub.Name = "lblStatus"
    $sub.Text = $StatusText
    $sub.Font = New-Object System.Drawing.Font("Segoe UI", 10, [System.Drawing.FontStyle]::Regular)
    $sub.ForeColor = [System.Drawing.Color]::FromArgb(148, 163, 184)
    $sub.AutoSize = $false
    $sub.TextAlign = "MiddleCenter"
    $sub.SetBounds(15, 72, 356, 28)

    $bar = New-Object System.Windows.Forms.ProgressBar
    $bar.Style = "Marquee"
    $bar.MarqueeAnimationSpeed = 28
    $bar.SetBounds(45, 110, 296, 14)

    $inner.Controls.Add($title)
    $inner.Controls.Add($sub)
    $inner.Controls.Add($bar)
    $border.Controls.Add($inner)
    $form.Controls.Add($border)

    $form.Show()
    [System.Windows.Forms.Application]::DoEvents()
    return $form
}

# 1. Si el servidor ya está activo, abrir directo al instante
if (Test-UrlReady -Url $HealthUrl -TimeoutSec 2) {
    Open-DeysingApp -Url $BaseUrl
    exit 0
}

# 2. Verificar entorno Python del proyecto
if (-not (Test-Path $VenvPy)) {
    [System.Windows.Forms.MessageBox]::Show(
        "No se encontró el entorno virtual de DEYsing pro en:`n$VenvPy",
        "DEYsing pro — Error de inicio",
        [System.Windows.Forms.MessageBoxButtons]::OK,
        [System.Windows.Forms.MessageBoxIcon]::Error
    ) | Out-Null
    exit 1
}

$splash = Show-Splash -StatusText "Inicializando servicios locales y GPU..."

try {
    New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

    # 3. Iniciar Ollama en segundo plano solo si está instalado y aún no corre
    if (-not (Test-UrlReady -Url "http://127.0.0.1:11434/api/tags" -TimeoutSec 1)) {
        $ollamaExe = $null
        $cmdOllama = Get-Command ollama -ErrorAction SilentlyContinue
        if ($cmdOllama) {
            $ollamaExe = $cmdOllama.Source
        } else {
            $candOllama = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"
            if (Test-Path $candOllama) { $ollamaExe = $candOllama }
        }
        if ($ollamaExe) {
            Start-Process -FilePath $ollamaExe -ArgumentList "serve" -WindowStyle Hidden
        }
    }

    # 4. Variables de caché en disco D: para no llenar C:
    $env:U2NET_HOME     = "D:\programacionprueba\.cache\u2net"
    $env:XDG_CACHE_HOME = "D:\programacionprueba\.cache"

    # 5. Iniciar backend FastAPI (uvicorn) oculto
    $uvicornArgs = @(
        "-m", "uvicorn", "backend.main:app",
        "--host", "127.0.0.1",
        "--port", "8000",
        "--app-dir", $AppDir
    )
    Start-Process -FilePath $VenvPy `
                  -ArgumentList $uvicornArgs `
                  -WorkingDirectory $AppDir `
                  -WindowStyle Hidden `
                  -RedirectStandardOutput $LogOut `
                  -RedirectStandardError $LogErr

    # 6. Esperar hasta que FastAPI responda listo (máx. 25 s)
    $ready = $false
    for ($i = 0; $i -lt 50; $i++) {
        [System.Windows.Forms.Application]::DoEvents()
        if (Test-UrlReady -Url $HealthUrl -TimeoutSec 1) {
            $ready = $true
            break
        }
        Start-Sleep -Milliseconds 500
    }

    if ($splash) {
        $splash.Close()
        $splash.Dispose()
        $splash = $null
    }

    if ($ready) {
        Open-DeysingApp -Url $BaseUrl
    } else {
        [System.Windows.Forms.MessageBox]::Show(
            "DEYsing pro tardó demasiado en iniciar.`nRevisa el registro en:`n$LogErr",
            "DEYsing pro — No respondió el servidor",
            [System.Windows.Forms.MessageBoxButtons]::OK,
            [System.Windows.Forms.MessageBoxIcon]::Warning
        ) | Out-Null
        exit 1
    }
} finally {
    if ($splash) {
        $splash.Close()
        $splash.Dispose()
    }
}

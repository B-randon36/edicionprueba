@echo off
chcp 65001 >nul
title Instalador - Asistente de Taller Letreros Pro
color 0B

echo ==============================================================
echo      INSTALADOR - ASISTENTE DE TALLER: LETREROS PRO
echo      Juliaca / Puno - Peru (Compatible con CorelDRAW)
echo ==============================================================
echo.

cd /d "%~dp0"

REM Verificar que Python este instalado
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] No se encontro Python en el sistema.
    echo Por favor instala Python 3.10 o superior marcando "Add Python to PATH".
    pause
    exit /b 1
)

if not exist "venv" (
    echo [1/3] Creando entorno virtual local ^(venv^)...
    python -m venv venv
    if %errorlevel% neq 0 (
        echo [ERROR] No se pudo crear el entorno virtual.
        pause
        exit /b 1
    )
) else (
    echo [1/3] Entorno virtual ^(venv^) ya existe.
)

echo.
echo [2/3] Actualizando pip e instalando librerias del taller...
call venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo [ERROR] Hubo un problema instalando algunas dependencias.
    pause
    exit /b 1
)

if not exist "pedidos" mkdir pedidos
if not exist "referencias" mkdir referencias

echo.
echo [3/3] Preparando modelo local de recorte ^(rembg u2netp^)...
python -c "from rembg import new_session; new_session('u2netp'); print('Modelo local rembg listo.')"

echo.
echo ==============================================================
echo   INSTALACION COMPLETADA CON EXITO
echo   Ahora solo haz doble clic en: iniciar_taller.bat
echo ==============================================================
pause

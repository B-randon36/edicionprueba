@echo off
chcp 65001 >nul
title Asistente de Taller - Letreros Pro (Activo)
color 0A

cd /d "%~dp0"

echo ==============================================================
echo      ASISTENTE DE TALLER - LETREROS PRO
echo      Iniciando servidor local para CorelDRAW...
echo ==============================================================
echo.

if not exist "venv\Scripts\python.exe" (
    echo [AVISO] No se encontro el entorno virtual ^(venv^).
    echo Ejecutando instalacion inicial primero...
    call instalar.bat
)

if not exist "pedidos" mkdir pedidos
if not exist "referencias" mkdir referencias

echo Abriendo navegador en http://127.0.0.1:8000 ...
start "" powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 2; Start-Process 'http://127.0.0.1:8000'"

echo.
echo [IMPORTANTE] No cierres esta ventana mientras uses el Asistente.
echo Para apagar el sistema, simplemente cierra esta ventana o presiona Ctrl+C.
echo.

"venv\Scripts\python.exe" -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
pause

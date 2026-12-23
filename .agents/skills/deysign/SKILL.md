---
name: deysign
description: >-
  Inicia en ~4 segundos el servidor local de DEYsign pro (http://127.0.0.1:8000) con el puente activo de Antigravity + CorelDRAW + Upscayl Vulkan GPU. Úsalo siempre que el usuario diga "/deysign", "inicia DEYsign pro", "enciende el puente" o "inicia el servidor de DEYsign pro con el puente activo".
---

# Inicio Ultrarrápido de DEYsign pro (1 solo paso, ~4 segundos)

**REGLA ESTRICTA DE VELOCIDAD:**
- **NO** leas `main.py`, **NO** inspecciones carpetas, **NO** revises scripts ni hagas llamadas extra de verificación.
- Ejecuta **DIRECTAMENTE** este único comando usando `run_command` con `BypassSandbox: true`, `IsDaemon: true`, `WaitMsBeforeAsync: 4000` y `toolSummary: "Start DEYsign pro bridge server"`:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File D:\programacionprueba\edicionprueba\launcher\run_bridge_server.ps1
```

- Ese script detiene automáticamente cualquier instancia previa sin puente en el puerto `8000`, fija las cachés en `D:\programacionprueba\.cache` y levanta `uvicorn` heredando el puente activo de Antigravity.
- En cuanto `run_command` devuelva que el daemon inició (o veas `Uvicorn running on http://127.0.0.1:8000`), responde **en 1 sola línea**:
  `✓ Puente de DEYsign pro activo en http://127.0.0.1:8000 — vuelve a la ventana de DEYsign pro y pulsa «Sincronizar puente».`

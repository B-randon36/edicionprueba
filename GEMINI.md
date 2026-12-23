---
description: Estándar obligatorio de calidad para desglose en capas y armado en CorelDRAW en Letreros Pro.
---

# Reglas de Calidad — Desglose en Capas y CorelDRAW (Letreros Pro)

1. **Fondo limpio obligatorio (cero manchas grises de LaMa ni objetos flotando):**
   - **LaMa** solo se usa para borrar **textos**, elementos pequeños o fondos planos/repetitivos.
   - Si se retira un sujeto u objeto grande (`needs_generative_bg: true` en `manifest.json`) sobre un fondo fotográfico o ilustrado complejo, **ES OBLIGATORIO** reconstruir el fondo limpio con el subagente `image-generator` y fusionarlo con `D:\programacionprueba\.venv\Scripts\python.exe -m backend.ai_helpers blend-bg _clean_notext.png <fondo_gen.png> _union_mask.png 01_fondo_limpio.png` (o usar el fondo generado completo redimensionado a `W×H` si queda aún más uniforme).
   - **Siempre** inspecciona `01_fondo_limpio.png` con `read_file` antes de importarlo a CorelDRAW. **Prohibido** entregar fondos borrosos, con siluetas grises o con accesorios del sujeto flotando (ej. frascos/objetos).
2. **Recortes sin bordes mordidos ni halos de color (OBLIGATORIO):**
   - Pasa **siempre** `box: [x1, y1, x2, y2]` ajustada + puntos positivos (`1`) y negativos (`0`) en `backend.ai_helpers` (`pipeline` / `sam2`) para activar **Crop-First High-Res SAM 2.1 + Filtro Guiado RGB 3-canales + Decontaminación de bordes** (resolución 4×–6× mayor por objeto, cero bordes serruchados ni halos cian/amarillo/morado).
   - **Siempre** inspecciona los recortes clave con `read_file` antes de importarlos a CorelDRAW y corrige cualquier mordida o borde sucio.
3. **Entorno GPU:** usa `D:\programacionprueba\.venv\Scripts\python.exe` con `backend.ai_helpers` (`grid`, `ocr`, `pipeline`, `blend-bg`) y nunca `python` a secas.
4. **CorelDRAW:** usa `CorelDesigner` de `backend/corel_studio.py` con `BypassSandbox: true`, respetando `corel_version` (`24` = CorelDRAW 2022, `27` = CorelDRAW 2026) y guardando siempre `output/result.txt` y `output/preview.png`.
5. **Inicio ultrarrápido de DEYsign pro con puente:** ante `/deysign` o `"inicia DEYsign pro"`, NO leas archivos: ejecuta directamente `powershell.exe -NoProfile -ExecutionPolicy Bypass -File D:\programacionprueba\edicionprueba\launcher\run_bridge_server.ps1` (`BypassSandbox: true`, `IsDaemon: true`, `WaitMsBeforeAsync: 4000`).

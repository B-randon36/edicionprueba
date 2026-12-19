# Asistente de Taller - Letreros Pro

Acelerador visual local para talleres de letreros publicitarios, gigantografías, placas y señalética en **Juliaca / Puno, Perú**, diseñado para trabajar de la mano con **CorelDRAW** en Windows.

## Características Principales

1. **Generador de Diseños Minimalistas (Exportación directa a CorelDRAW):**
   - **5 apartados especializados:** Fachadas y Gigantografías, Letreros Esquinados / Tipo Bandera (con opción Doble Cara), Placas con guías de perforación a `2.5 cm`, Señalética Normativa Perú con galería de íconos vectoriales y Logotipos Minimalistas.
   - **SVG con medidas físicas exactas (`cm`):** Capas organizadas (`Fondo`, `Decoracion`, `Texto_Principal`, `Subtitulo`, `Contacto`, `Logo`, `Guia_Margen_Eliminar`, `Guia_Perforaciones`) y textos `<text>` 100% editables listos para convertir a curvas (`Ctrl + Q`) en CorelDRAW.
   - **4 variaciones minimalistas en vivo** + descarga en `.SVG` (CorelDRAW) y `.PNG` limpio (para enviar muestra por WhatsApp).
   - **Generador de Prompt Maestro (`qwen2.5:7b`):** Redacta prompts listos para **Nano Banana 3** y **Antigravity**, con guardado directo en `pedidos/pedido_actual.md`.

2. **Preparador de Fotos para Imprenta (Reemplazo rápido de Photoshop):**
   - Recorte automático de fondo (`rembg`).
   - Escalado rápido en CPU (`x2` o `x4`) con reducción de ruido y enfoque suave para gigantografías.
   - Conversión directa a **CMYK** (`TIFF` / `JPG` a 300 DPI) lista para impresión.
   - Comparador deslizable **Antes / Después** y envío en un clic al Generador de Letreros.

3. **Cotizador Rápido de Taller (en Soles `S/`):**
   - Calcula automáticamente el área en `m²` desde las medidas del diseño.
   - Precios por material editables y guardados automáticamente en el navegador (`localStorage`).
   - Resumen limpio en un clic listo para pegar en WhatsApp.

4. **Analizador de Diseños y Memoria del Taller (`taller_estilos.db`):**
   - Extrae colores dominantes en HEX y proporción desde cualquier foto de trabajos anteriores (`referencias/`).
   - Analiza el estilo automáticamente con IA de visión local (`qwen2.5vl:7b` con respaldo automático a `qwen2.5vl:3b`) o mediante etiquetas rápidas + `qwen2.5:7b`.
   - Guarda estilos reutilizables en SQLite para aplicarlos con un solo clic en futuros trabajos.

---

## Instalación y Uso Diario en Windows

1. **Primera vez:** Haz doble clic en `instalar.bat` para crear el entorno virtual `venv` e instalar todas las librerías necesarias.
2. **Todos los días:** Haz doble clic en `iniciar_taller.bat`. Se abrirá automáticamente en tu navegador en `http://127.0.0.1:8000`.

> **Nota sobre funcionamiento offline:** La aplicación funciona 100% sin internet y nunca se bloquea si Ollama está apagado.

## Configuración (`.env`)

```env
OLLAMA_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen2.5:7b
OLLAMA_VISION_MODEL=qwen2.5vl:7b
OLLAMA_VISION_FALLBACK=qwen2.5vl:3b
```

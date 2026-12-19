"""
Integración resiliente con Ollama local:
- Nunca bloquea la app si Ollama está apagado o un modelo no está descargado.
- Soporta respaldo automático de visión: OLLAMA_VISION_MODEL (qwen2.5vl:7b) -> OLLAMA_VISION_FALLBACK (qwen2.5vl:3b).
- Genera Prompts Maestros para Nano Banana 3 y Antigravity (con modo offline experto si Ollama no responde).
- Analiza fotos de referencia para sugerir categoría, marco, alineación y tipografía.
"""

import base64
import io
import json
from typing import Dict, Any, List, Optional
import httpx
from PIL import Image
from backend.config import (
    OLLAMA_URL,
    OLLAMA_MODEL,
    OLLAMA_VISION_MODEL,
    OLLAMA_VISION_FALLBACK,
)

APARTADOS_VALIDOS = {"fachadas", "bandera", "placas", "senaletica", "logotipos"}
TIPOGRAFIAS_VALIDAS = {"Montserrat", "Bebas Neue", "Oswald", "Impact", "Arial Black"}
MARCOS_VALIDOS = {"ninguno", "simple", "doble"}
VARIACIONES_VALIDAS = {"centrado", "izquierda", "banda", "marco"}

NOMBRES_APARTADOS = {
    "fachadas": "Letrero de Fachada / Gigantografía comercial",
    "bandera": "Letrero Esquinado / Tipo Bandera con soporte metálico",
    "placas": "Placa Corporativa / Acrílico con pernos distanciadores",
    "senaletica": "Señalética Normativa / Comercial de alta visibilidad",
    "logotipos": "Logotipo / Emblema Minimalista Vectorial",
}


async def verificar_estado_ollama() -> Dict[str, Any]:
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(f"{OLLAMA_URL}/api/tags")
            resp.raise_for_status()
            data = resp.json()
            modelos = [m.get("name", "") for m in data.get("models", [])]
    except Exception as exc:
        return {
            "online": False,
            "modelos_instalados": [],
            "modelo_texto_configurado": OLLAMA_MODEL,
            "modelo_texto_activo": None,
            "vision_disponible": False,
            "modelo_vision_configurado": OLLAMA_VISION_MODEL,
            "modelo_vision_activo": None,
            "detalle": f"Ollama apagado o sin conexión ({exc.__class__.__name__})",
        }

    def _buscar_modelo(objetivo: str) -> Optional[str]:
        if not objetivo:
            return None
        for m in modelos:
            if m.lower() == objetivo.lower():
                return m
        base = objetivo.split(":")[0].lower()
        for m in modelos:
            if m.lower().startswith(base):
                return m
        return None

    texto_activo = _buscar_modelo(OLLAMA_MODEL)
    # Priorizar modelo exacto configurado (qwen2.5vl:7b), luego fallback (qwen2.5vl:3b), luego cualquier VL instalado
    vision_activo = None
    for m in modelos:
        if m.lower() == OLLAMA_VISION_MODEL.lower():
            vision_activo = m
            break
    if not vision_activo and OLLAMA_VISION_FALLBACK:
        for m in modelos:
            if m.lower() == OLLAMA_VISION_FALLBACK.lower():
                vision_activo = m
                break
    if not vision_activo:
        for m in modelos:
            if "vl" in m.lower() or "llava" in m.lower():
                vision_activo = m
                break

    return {
        "online": True,
        "modelos_instalados": modelos,
        "modelo_texto_configurado": OLLAMA_MODEL,
        "modelo_texto_activo": texto_activo,
        "vision_disponible": vision_activo is not None,
        "modelo_vision_configurado": OLLAMA_VISION_MODEL,
        "modelo_vision_activo": vision_activo,
        "usando_fallback_vision": bool(
            vision_activo and vision_activo.lower() != OLLAMA_VISION_MODEL.lower()
        ),
        "detalle": "Ollama conectado localmente",
    }


def _generar_prompt_maestro_offline(datos: Dict[str, Any]) -> Dict[str, str]:
    apartado = datos.get("apartado", "fachadas")
    desc_tipo = NOMBRES_APARTADOS.get(apartado, "Letrero comercial minimalista")
    titulo = datos.get("titulo", "TU NEGOCIO")
    subtitulo = datos.get("subtitulo", "")
    contacto = datos.get("contacto", "")
    ancho = datos.get("ancho_cm", 300)
    alto = datos.get("alto_cm", 100)
    bg = datos.get("color_fondo", "#111111")
    fg = datos.get("color_texto", "#FFFFFF")
    accent = datos.get("color_acento", "#D4AF37")
    font = datos.get("tipografia", "Montserrat")
    variacion = datos.get("variacion", "centrado")

    prompt_nano = (
        f"OPCIÓN A (Fondo / Textura limpia para CorelDRAW): Diseño de fondo comercial minimalista de alta resolución "
        f"con proporción {ancho}x{alto} cm, tono base {bg} con sutiles detalles arquitectónicos modernos en {accent}, "
        f"dejando el 75% del área central completamente limpia y despejada (espacio negativo uniforme) para colocar "
        f"tipografía vectorial encima en CorelDRAW. Sin textos ni letras generadas, iluminación pareja de estudio.\n\n"
        f"OPCIÓN B (Mockup realista en fachada para mostrar al cliente): Fotografía realista de día en avenida comercial "
        f"urbana de Perú mostrando un {desc_tipo} de {ancho}x{alto} cm instalado profesionalmente. "
        f"Fondo del letrero en color {bg}, letras principales '{titulo}' en {fg} con tipografía gruesa estilo {font}"
        + (f", subtítulo '{subtitulo}'" if subtitulo else "")
        + f", detalles en {accent}, acabado limpio de taller publicitario, alto contraste y máxima legibilidad."
    )

    prompt_antigravity = (
        f"Actúa como diseñador técnico de imprenta y letreros para CorelDRAW. Necesito variaciones avanzadas para este pedido:\n"
        f"- Categoría: {desc_tipo} ({apartado})\n"
        f"- Medidas físicas reales: {ancho} cm de ancho x {alto} cm de alto (Escala {datos.get('escala', '1:1')}, margen de seguridad {datos.get('margen_cm', 5)} cm)\n"
        f"- Texto Principal: \"{titulo}\"\n"
        f"- Subtítulo / Rubro: \"{subtitulo or 'N/A'}\"\n"
        f"- Línea de Contacto: \"{contacto or 'N/A'}\"\n"
        f"- Paleta HEX: Fondo {bg} | Texto {fg} | Acento {accent}\n"
        f"- Tipografía base: {font} | Composición base: {variacion}\n"
        f"Genera propuestas SVG vectoriales manteniendo estrictamente width=\"{ancho}cm\" height=\"{alto}cm\" y capas <g> "
        f"separadas (Fondo, Decoracion, Texto_Principal, Subtitulo, Contacto, Logo, Guia_Margen_Eliminar) con textos <text> editables."
    )
    return {
        "prompt_nano_banana": prompt_nano,
        "prompt_antigravity": prompt_antigravity,
    }


async def generar_prompt_maestro(datos: Dict[str, Any]) -> Dict[str, Any]:
    estado = await verificar_estado_ollama()
    fallback = _generar_prompt_maestro_offline(datos)

    if not estado["online"] or not estado["modelo_texto_activo"]:
        return {
            **fallback,
            "origen": "plantilla_local_offline",
            "modelo_usado": None,
            "aviso": "Ollama está apagado o el modelo no está disponible. Se generó el Prompt Maestro con el motor local offline.",
        }

    modelo = estado["modelo_texto_activo"]
    apartado = datos.get("apartado", "fachadas")
    desc_tipo = NOMBRES_APARTADOS.get(apartado, "Letrero comercial")

    system_msg = (
        "Eres un experto director creativo y técnico de un taller de letreros publicitarios e imprenta en Perú "
        "que trabaja con CorelDRAW, Nano Banana 3 y Antigravity. Responde SIEMPRE en español y únicamente con un objeto JSON válido "
        "con dos claves exactas: \"prompt_nano_banana\" y \"prompt_antigravity\"."
    )
    user_msg = (
        f"Redacta dos Prompts Maestros profesionales listos para copiar y pegar para este trabajo del taller:\n"
        f"- Tipo de trabajo: {desc_tipo}\n"
        f"- Medidas reales: {datos.get('ancho_cm', 300)} x {datos.get('alto_cm', 100)} cm (margen {datos.get('margen_cm', 5)} cm)\n"
        f"- Título principal: {datos.get('titulo', 'TU NEGOCIO')}\n"
        f"- Subtítulo / Rubro: {datos.get('subtitulo', '')}\n"
        f"- Contacto: {datos.get('contacto', '')}\n"
        f"- Colores: Fondo {datos.get('color_fondo', '#111111')}, Letras {datos.get('color_texto', '#FFFFFF')}, Acento {datos.get('color_acento', '#D4AF37')}\n"
        f"- Tipografía: {datos.get('tipografia', 'Montserrat')} | Estilo visual: {datos.get('variacion', 'centrado')}\n\n"
        "Reglas:\n"
        "1. En \"prompt_nano_banana\" incluye DOS opciones claras: (A) un prompt para generar una textura/fondo limpio sin letras dejando amplio espacio central despejado para poner textos en CorelDRAW, y (B) un prompt para un mockup fotográfico realista del letrero ya instalado en una fachada comercial diurna.\n"
        "2. En \"prompt_antigravity\" redacta una especificación técnica precisa indicando medidas en cm, paleta HEX, jerarquía tipográfica y capas SVG (<g id=...>) compatibles con CorelDRAW para pedir variaciones avanzadas."
    )

    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(
                f"{OLLAMA_URL}/api/generate",
                json={
                    "model": modelo,
                    "system": system_msg,
                    "prompt": user_msg,
                    "format": "json",
                    "stream": False,
                    "options": {"temperature": 0.4},
                },
            )
            resp.raise_for_status()
            raw_txt = resp.json().get("response", "{}")
            parsed = json.loads(raw_txt)
            p_nano = str(parsed.get("prompt_nano_banana") or "").strip()
            p_anti = str(parsed.get("prompt_antigravity") or "").strip()
            if not p_nano or not p_anti:
                raise ValueError("Respuesta JSON incompleta del modelo")
            return {
                "prompt_nano_banana": p_nano,
                "prompt_antigravity": p_anti,
                "origen": "ollama",
                "modelo_usado": modelo,
                "aviso": "",
            }
    except Exception as exc:
        return {
            **fallback,
            "origen": "plantilla_local_respaldo",
            "modelo_usado": None,
            "aviso": f"Se usó el generador local rápido porque Ollama tardó o devolvió error ({exc.__class__.__name__}).",
        }


def _normalizar_sugerencia(raw: Dict[str, Any], default_nombre: str = "Estilo Taller Guardado") -> Dict[str, str]:
    ap = str(raw.get("apartado", "fachadas")).lower().strip()
    if ap not in APARTADOS_VALIDOS:
        ap = "fachadas"

    font = str(raw.get("tipografia", "Montserrat")).strip()
    if font not in TIPOGRAFIAS_VALIDAS:
        # Búsqueda flexible
        font_match = next((t for t in TIPOGRAFIAS_VALIDAS if t.lower() in font.lower()), "Montserrat")
        font = font_match

    marco = str(raw.get("marco", "simple")).lower().strip()
    if marco not in MARCOS_VALIDOS:
        marco = "simple"

    var = str(raw.get("variacion_preferida", "centrado")).lower().strip()
    if var not in VARIACIONES_VALIDAS:
        var = "centrado"

    return {
        "nombre_sugerido": str(raw.get("nombre_sugerido") or default_nombre).strip()[:60],
        "apartado": ap,
        "tipografia": font,
        "marco": marco,
        "variacion_preferida": var,
        "notas": str(raw.get("notas") or "Estilo extraído para reutilización rápida en el taller.").strip()[:200],
    }


def _miniatura_base64(image_bytes: bytes) -> str:
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    img.thumbnail((720, 720), Image.Resampling.BILINEAR)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=82)
    return base64.b64encode(buf.getvalue()).decode("ascii")


async def analizar_diseno_ia(
    image_bytes: Optional[bytes],
    adn_color: Dict[str, Any],
    etiquetas_manuales: List[str],
    descripcion_manual: str,
    usar_vision: bool = True,
) -> Dict[str, Any]:
    estado = await verificar_estado_ollama()
    colores_str = ", ".join(adn_color.get("colores_dominantes", []))
    prop_str = adn_color.get("proporcion", "3:1")
    tags_str = ", ".join(etiquetas_manuales) if etiquetas_manuales else "sin etiquetas manuales"

    # Heurística local determinista como base segura
    heuristica = {
        "nombre_sugerido": "Estilo Taller Personalizado",
        "apartado": "fachadas",
        "tipografia": "Montserrat",
        "marco": "simple",
        "variacion_preferida": "centrado",
        "notas": f"Paleta {colores_str} con proporción {prop_str}.",
    }
    texto_busqueda = (tags_str + " " + (descripcion_manual or "")).lower()
    if "placa" in texto_busqueda or "acrilico" in texto_busqueda or "acrílico" in texto_busqueda or "abogado" in texto_busqueda:
        heuristica.update({"apartado": "placas", "marco": "doble", "variacion_preferida": "marco", "nombre_sugerido": "Placa Elegante Taller"})
    elif "bandera" in texto_busqueda or "esquin" in texto_busqueda:
        heuristica.update({"apartado": "bandera", "tipografia": "Impact", "nombre_sugerido": "Letrero Bandera Alto Impacto"})
    elif "señal" in texto_busqueda or "senal" in texto_busqueda or "salida" in texto_busqueda or "seguridad" in texto_busqueda:
        heuristica.update({"apartado": "senaletica", "tipografia": "Arial Black", "nombre_sugerido": "Señalética Normativa Taller"})
    elif "logo" in texto_busqueda or "monograma" in texto_busqueda or "emblema" in texto_busqueda:
        heuristica.update({"apartado": "logotipos", "tipografia": "Oswald", "nombre_sugerido": "Logotipo Minimalista Taller"})

    esquema_instruccion = (
        "Devuelve ÚNICAMENTE un JSON válido en español con estas claves exactas:\n"
        "{\n"
        '  "nombre_sugerido": "Nombre corto fácil para el taller (ej. Placa Abogado Negro y Oro)",\n'
        '  "apartado": "fachadas | bandera | placas | senaletica | logotipos",\n'
        '  "tipografia": "Montserrat | Bebas Neue | Oswald | Impact | Arial Black",\n'
        '  "marco": "ninguno | simple | doble",\n'
        '  "variacion_preferida": "centrado | izquierda | banda | marco",\n'
        '  "notas": "Breve descripción del estilo en 1 oración"\n'
        "}"
    )

    # 1. Intentar análisis automático con modelo de visión (qwen2.5vl:7b o fallback qwen2.5vl:3b)
    if usar_vision and image_bytes and estado["online"] and estado["vision_disponible"]:
        modelo_v = estado["modelo_vision_activo"]
        try:
            b64_img = _miniatura_base64(image_bytes)
            prompt_v = (
                f"Analiza esta fotografía de un trabajo de letreros publicitarios / placas / señalética en Perú.\n"
                f"Colores HEX detectados: {colores_str}. Proporción: {prop_str}.\n"
                + (f"Contexto adicional del operario: {tags_str}. {descripcion_manual}\n" if (etiquetas_manuales or descripcion_manual) else "")
                + esquema_instruccion
            )
            async with httpx.AsyncClient(timeout=55.0) as client:
                resp = await client.post(
                    f"{OLLAMA_URL}/api/generate",
                    json={
                        "model": modelo_v,
                        "prompt": prompt_v,
                        "images": [b64_img],
                        "format": "json",
                        "stream": False,
                        "options": {"temperature": 0.2},
                    },
                )
                resp.raise_for_status()
                parsed = json.loads(resp.json().get("response", "{}"))
                norm = _normalizar_sugerencia(parsed, heuristica["nombre_sugerido"])
                return {
                    **norm,
                    "metodo": "vision_ia",
                    "modelo_usado": modelo_v,
                }
        except Exception:
            pass

    # 2. Respaldo con modelo de texto (qwen2.5:7b) + etiquetas manuales y ADN de color
    if estado["online"] and estado["modelo_texto_activo"]:
        modelo_t = estado["modelo_texto_activo"]
        try:
            prompt_t = (
                f"Estructura una ficha de estilo reutilizable para un taller de letreros en CorelDRAW a partir de estos datos:\n"
                f"- Colores dominantes HEX extraídos de la foto: {colores_str}\n"
                f"- Proporción física: {prop_str}\n"
                f"- Etiquetas marcadas por el maestro letrerista: {tags_str}\n"
                f"- Descripción breve: {descripcion_manual or 'Diseño minimalista de alto contraste'}\n\n"
                + esquema_instruccion
            )
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    f"{OLLAMA_URL}/api/generate",
                    json={
                        "model": modelo_t,
                        "prompt": prompt_t,
                        "format": "json",
                        "stream": False,
                        "options": {"temperature": 0.2},
                    },
                )
                resp.raise_for_status()
                parsed = json.loads(resp.json().get("response", "{}"))
                norm = _normalizar_sugerencia(parsed, heuristica["nombre_sugerido"])
                return {
                    **norm,
                    "metodo": "texto_ia",
                    "modelo_usado": modelo_t,
                }
        except Exception:
            pass

    # 3. Respaldo 100% offline sin Ollama
    return {
        **heuristica,
        "metodo": "offline_local",
        "modelo_usado": None,
    }

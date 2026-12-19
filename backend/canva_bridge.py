"""
Puente automático ultrarrápido entre la web local Letreros Pro (FastAPI) y Antigravity + Canva.
Incluye:
1. Modo Rápido Nativo (`create-design` con referencia de imagen subida en JPEG 4:4:4 / PNG ligero).
2. Modo Respaldo Automático «Cero Créditos de Canva» (`quota_exceeded` fallback):
   Si la cuenta de Canva es Free y agotó sus créditos de generación IA (`quota_exceeded`), NO falla:
   automáticamente extrae el fondo limpio sin letras con `image-generator`, recorta los escudos/fotos/objetos
   de la imagen original con `backend.canva_fallback_helper`, crea un lienzo nuevo en Canva con la medida exacta
   usando `add_page` + `copy-design` (0 créditos), inserta fondo + objetos separados + todos los textos editables
   con `edit-design`, guarda los cambios (`commit`) y devuelve igualmente el enlace editable de Canva.
"""

import io
import json
import os
import time
import uuid
from pathlib import Path
from typing import Dict, Any, Optional, Tuple

import httpx
from PIL import Image

from backend.config import BASE_DIR, CANVA_DIR, IA_GENERADAS_DIR
from backend.image_processor import abrir_imagen_corregida, imagen_a_png_bytes
from backend.database import (
    crear_trabajo_canva,
    actualizar_trabajo_canva,
    obtener_trabajo_canva,
    listar_disenos_canva,
)

PYTHON_VENV_EXE = BASE_DIR / "venv" / "Scripts" / "python.exe"
QUOTA_FLAG_FILE = CANVA_DIR / "_canva_free_quota_agotada.json"


def _cuota_canva_reciente_agotada() -> bool:
    """Evita perder 20s intentando create-design si Canva Free ya reportó quota_exceeded en las últimas 24 horas."""
    if not QUOTA_FLAG_FILE.exists():
        return False
    try:
        info = json.loads(QUOTA_FLAG_FILE.read_text(encoding="utf-8"))
        return (time.time() - float(info.get("ts", 0))) < 86400
    except Exception:
        return False


def _obtener_credenciales_ls() -> tuple[str, str, str]:
    addr = (os.environ.get("ANTIGRAVITY_LS_ADDRESS") or "").strip()
    csrf = (os.environ.get("ANTIGRAVITY_CSRF_TOKEN") or "").strip()
    proj = (os.environ.get("ANTIGRAVITY_PROJECT_ID") or "").strip()
    return addr, csrf, proj


async def estado_puente_canva() -> Dict[str, Any]:
    addr, csrf, _ = _obtener_credenciales_ls()
    if not addr or not csrf:
        return {
            "conectado": False,
            "modo": "manual_cola",
            "detalle": "Inicia el servidor desde Antigravity para habilitar el desglose automático en 1 clic.",
        }
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.post(
                f"http://{addr}/product.v1.ConversationService/ListConversations",
                headers={
                    "Content-Type": "application/json",
                    "Connect-Protocol-Version": "1",
                    "x-antigravity-csrf-token": csrf,
                },
                json={"pageSize": 1},
            )
            if resp.status_code == 200:
                return {
                    "conectado": True,
                    "modo": "automatico_antigravity",
                    "detalle": "Canva conectado (con respaldo automático sin créditos activo).",
                }
    except Exception:
        pass
    return {
        "conectado": False,
        "modo": "manual_cola",
        "detalle": "Sesión en modo local; las solicitudes quedan guardadas en pedidos/canva/.",
    }


def _preparar_imagen_subida_rapida(image_bytes: bytes, carpeta: Path, job_id: str) -> Tuple[Path, int, int]:
    """
    Prepara archivo ligero y nítido para subida instantánea a Canva (~200-600 KB en vez de 4+ MB)
    y devuelve `(ruta_archivo, ancho_px, alto_px)`.
    """
    img = abrir_imagen_corregida(image_bytes)
    max_lado = max(img.size)
    if max_lado > 1920:
        escala_red = 1920.0 / float(max_lado)
        nuevo_tam = (max(1, int(round(img.width * escala_red))), max(1, int(round(img.height * escala_red))))
        img = img.resize(nuevo_tam, Image.Resampling.LANCZOS)

    w, h = img.size
    tiene_transparencia = False
    if img.mode == "RGBA":
        extrema_alpha = img.getchannel("A").getextrema()
        if extrema_alpha and extrema_alpha[0] < 250:
            tiene_transparencia = True

    if tiene_transparencia:
        ruta_archivo = carpeta / f"{job_id}.png"
        ruta_archivo.write_bytes(imagen_a_png_bytes(img))
        return ruta_archivo, w, h

    if img.mode != "RGB":
        img = img.convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92, subsampling=0, optimize=True)
    ruta_archivo = carpeta / f"{job_id}.jpg"
    ruta_archivo.write_bytes(buf.getvalue())
    return ruta_archivo, w, h


def _elegir_donante_fuentes(ancho_px: int, alto_px: int) -> Dict[str, Any]:
    """Pre-selecciona en Python la plantilla donante de fuentes según proporción para ahorrar 3 llamadas a Canva."""
    if ancho_px > 0 and alto_px > 0:
        ratio = float(ancho_px) / float(alto_px)
        if 1.35 <= ratio <= 2.15:
            return {
                "tipo": "donante",
                "design_id": "DAHdY4P4ZMI",
                "w": 1024,
                "h": 593,
                "desc_fuentes": "horizontal 1024x593 (22 cajas: `YACgEZ1OEPI,0` condensada alta título, `YACgEa-oJH8,0` gruesa geométrica subtítulos, `YAHO2t8ea-o,0` condensada listas)",
            }
        if 0.45 <= ratio <= 0.72:
            return {
                "tipo": "donante",
                "design_id": "DAHdYyaRXtw",
                "w": 590,
                "h": 1024,
                "desc_fuentes": "vertical 590x1024 (15 cajas: `YADrvjt3J6s,0` impacto gigante, `YAFdtQi73Xs,0` display pesada, `YAFdJr3SNlU,1` cursiva gruesa, `YAFdJpUz64E,0` sans comercial, `YAGL4NInV3I,0` script)",
            }
    return {
        "tipo": "custom",
        "design_id": "DAHdb4BKUsk",
        "w": ancho_px or 1080,
        "h": alto_px or 1080,
        "desc_fuentes": f"lienzo exacto {ancho_px or 1080}x{alto_px or 1080}",
    }


def _instrucciones_respaldo_cero_creditos(
    ruta_img: Path,
    carpeta_trabajo: Path,
    ruta_resultado: Path,
    titulo: str,
    job_id: str,
    ancho_Hint: int = 0,
    alto_Hint: int = 0,
    extra_json_fields: str = "",
) -> str:
    ruta_fondo = carpeta_trabajo / f"{job_id}_fondo_limpio.png"
    ruta_cajas_json = carpeta_trabajo / f"{job_id}_cajas.json"
    ruta_uploads_json = carpeta_trabajo / f"{job_id}_uploads.json"
    donante = _elegir_donante_fuentes(ancho_Hint, alto_Hint)
    w_orig = ancho_Hint or donante["w"]
    h_orig = alto_Hint or donante["h"]
    w_canva = donante["w"]
    h_canva = donante["h"]

    if donante["tipo"] == "donante":
        paso_crear_t1 = (
            f'   - `call_mcp_tool(ServerName="canva_canva", ToolName="copy-design", Arguments={{"design_id": "{donante["design_id"]}", "user_intent": "Copy font donor canvas"}})` -> devuelve `<new_id>` y `<new_edit_url>` ({donante["desc_fuentes"]}). Escala coordenadas de `{w_orig}x{h_orig}` al lienzo `{w_canva}x{h_canva}`.'
        )
        paso_armado = (
            f"   TURNO 4 — ARMADO COMPLETO EN 1 SOLA LLAMADA `edit-design` (`finalize=\"keep_open\"`, `page_index=1`):\n"
            f"   Envía TODAS las operaciones juntas en una sola lista:\n"
            f"   1. `update_title` (`{titulo}`).\n"
            f"   2. `delete_element` sobre TODOS los elementos viejos con `type != \"text\"` del donante.\n"
            f"   3. Si hay fondo fotográfico real: `insert_fill` del paisaje puro `(0,0,{w_canva},{h_canva})`; si el fondo es sólido: `insert_shape` rectángulo `(0,0,{w_canva},{h_canva})` con `color=\"<HEX_FONDO>\"`.\n"
            f"   4. TODOS los elementos geométricos UNO POR UNO con `insert_shape` (`path` SVG `M/L/H/V/C/S/A/Z`, `view_box_width=100`, `view_box_height=100`): marcos, encabezados, cada rectángulo de color, cada triángulo (`M 0 0 L 100 0 L 50 100 Z`), globos, cápsulas y ondas.\n"
            f"   5. TODOS los recortes PNG individuales UNO POR UNO con `insert_fill` en su posición escalada a `{w_canva}x{h_canva}`.\n"
            f"   6. Para CADA texto del diseño, reutiliza una caja existente del donante eligiendo el `fontRef` más parecido al original aplicando: `replace_text` + `position_element` + `resize_element` (solo `width`) + `format_text` (`color` HEX, `font_size` entero, `font_weight` `\"bold\"`|`\"normal\"`, `font_style` `\"normal\"`|`\"italic\"`, `text_align`, `line_height`: `0.95`) + `layer_element(position=\"front\")`.\n"
            f"   7. `delete_element` sobre las cajas donantes sobrantes que no uses; solo si faltaron cajas, agrega las extra con `add_text`.\n"
        )
    else:
        paso_crear_t1 = (
            f'   - `call_mcp_tool(ServerName="canva_canva", ToolName="read-design", Arguments={{"design_id": "{donante["design_id"]}", "open_transaction": true, "filter": {{"fields": ["page_metadata"]}}, "user_intent": "Open base canvas"}})` -> en Turno 2 haces `add_page(width={w_canva}, height={h_canva}, background_color="<HEX_FONDO>")` + `commit` + `copy-design(page_numbers=[N+1])` -> `<new_id>`, `<new_edit_url>`.'
        )
        paso_armado = (
            f"   TURNO 4 — ARMADO COMPLETO EN 1 SOLA LLAMADA `edit-design` (`finalize=\"keep_open\"`, `page_index=1`):\n"
            f"   Envía TODAS las operaciones juntas: `update_title`, paisaje puro (solo si aplica), TODOS los `insert_shape` geométricos UNO POR UNO (encabezados, marcos, cajas, flechas, cápsulas, ondas), TODOS los `insert_fill` de recortes PNG UNO POR UNO, y TODOS los `add_text`.\n"
        )

    return (
        f"   MODO ULTRARRÁPIDO «DESGLOSE TOTAL UNO POR UNO — CERO CRÉDITOS» (PRESUPUESTO ESTRICTO: MÁXIMO 5 TURNOS):\n"
        f"   REGLAS DE VELOCIDAD OBLIGATORIAS (CUMPLE TODAS AL PIE DE LA LETRA):\n"
        f"   - PROHIBIDO leer archivos `.json` de esquemas MCP (`edit-design.json`, `create-upload-url.json`, etc.).\n"
        f"   - PROHIBIDO ejecutar scripts de exploración de píxeles/RGB en bucle.\n"
        f"   - PROHIBIDO leer miniaturas `media_0.png`, revisar recortes o hacer rondas extra de corrección visual.\n"
        f"   - PROHIBIDO pegar encabezados, marcos, rectángulos, flechas, cápsulas u objetos repetidos en una sola imagen de fondo: CADA figura geométrica va como `insert_shape` individual y CADA ilustración/cilindro/personaje/escudo/foto va como `insert_fill` individual.\n"
        f"   - NUNCA vuelvas a leer `{ruta_resultado}` después de escribirlo.\n\n"
        f"   TURNO 1 (TODO EN PARALELO):\n"
        f'   - `write_file(Path="{QUOTA_FLAG_FILE}", Content="{{\\"ts\\": {int(time.time())}}}", Overwrite=true)`\n'
        f'   - `read_file(Path="{ruta_img}")` (medidas reales: `{w_orig}x{h_orig}`).\n'
        f"{paso_crear_t1}\n"
        f"   *(Nota: SOLO invoca `image-generator` en el siguiente turno si hay texto impreso ENCIMA de ilustraciones/cilindros que debas recortar limpios o si existe un fondo fotográfico/paisaje real continuo. Si el fondo es sólido/geométrico y los objetos/escudos/fotos NO tienen texto encima, NO llames a `image-generator` y ahorra 60 segundos).* \n\n"
        f"   TURNO 2 (TODO EN PARALELO — Recortes + URLs de subida + Abrir transacción):\n"
        f"   - Si llamaste a `image-generator`, copia su salida a `{ruta_fondo}`.\n"
        f'   - Guarda `{ruta_cajas_json}` con `write_file` (array `[{{"id":"obj1","box":[x1,y1,x2,y2],"mascara":"solido|ia|hexagono|circulo|rect"}}]` — usa `"solido"` para objetos sobre fondo blanco/uniforme porque tarda 0.02s, `"hexagono"`/`"circulo"`/`"rect"` para fotos enmarcadas, y `"ia"` solo para personas/objetos sobre fondo complejo) y corre 1 solo comando:\n'
        f'     `Set-Location "{BASE_DIR}"; & "{PYTHON_VENV_EXE}" -m backend.canva_fallback_helper "<origen_recorte>" "{carpeta_trabajo}" --json-file "{ruta_cajas_json}"`\n'
        f"   - En el MISMO turno, llama en paralelo a `create-upload-url` una vez por cada objeto a subir (y una para `{ruta_fondo}` SOLO si es paisaje fotográfico real) + `read-design(design_id=<new_id>, open_transaction=true)` para obtener `<tx_new>`, `<page_id>` y los `locator_id` existentes.\n\n"
        f"   TURNO 3 (SUBIDA PARALELA EN ~2 SEGUNDOS):\n"
        f'   - Guarda `{ruta_uploads_json}` (`[{{"name":"obj1","file":"<path>","url":"<uploadUrl>"}}, ...]`) y sube TODOS a la vez con 1 solo comando:\n'
        f'     `Set-Location "{BASE_DIR}"; & "{PYTHON_VENV_EXE}" -m backend.canva_parallel_upload --json-file "{ruta_uploads_json}"`\n\n'
        + paso_armado
        + f"\n   TURNO 5 (CIERRE INMEDIATO SIN REVISIÓN DE MINIATURAS):\n"
        f'   - Si en el Turno 4 agregaste textos nuevos con `add_text`: corre 1 comando `& "{PYTHON_VENV_EXE}" -m backend.canva_fallback_helper --extract-texts "<ruta_output.txt>"`, aplica 1 sola llamada `edit-design(finalize="keep_open")` con sus `format_text`, y luego cierra.\n'
        f'   - Cierra llamando EN PARALELO a `edit-design(transaction_id=<tx_new>, finalize="commit")` + `write_file(Path="{ruta_resultado}", Overwrite=true)` con:\n'
        f'     `{{"status": "completed", {extra_json_fields}"design_id": "<new_id>", "edit_url": "<new_edit_url>", "titulo": "{titulo}"}}`\n'
        f"   Detente inmediatamente al terminar.\n"
    )


def _instrucciones_canva_rapido(
    ruta_img: Path,
    carpeta_trabajo: Path,
    ruta_resultado: Path,
    titulo: str,
    job_id: str,
    ancho_px: int = 0,
    alto_px: int = 0,
    extra_json_fields: str = "",
) -> str:
    respaldo = _instrucciones_respaldo_cero_creditos(
        ruta_img=ruta_img,
        carpeta_trabajo=carpeta_trabajo,
        ruta_resultado=ruta_resultado,
        titulo=titulo,
        job_id=job_id,
        ancho_Hint=ancho_px,
        alto_Hint=alto_px,
        extra_json_fields=extra_json_fields,
    )
    if _cuota_canva_reciente_agotada():
        return (
            f"MODO DIRECTO CERO CRÉDITOS CANVA (la cuenta Canva Free reportó `quota_exceeded` recientemente, así que NO llames a `create-design` para ahorrar 20 segundos y ve directo al armado por capas):\n"
            + respaldo
        )
    return (
        f"REGLA DE VELOCIDAD MÁXIMA: NO leas archivos `.json` de esquemas en tu primer intento, NO exportes PDF y NO vuelvas a leer `{ruta_resultado}` después de escribirlo. Ejecuta directamente:\n"
        f'   a) En tu primer turno llama directamente a `call_mcp_tool` con `ServerName="canva_canva"`, `ToolName="create-upload-url"`, `Arguments={{"user_intent": "Upload image to Canva"}}`.\n'
        f'   b) Sube `{ruta_img}` ejecutando: curl.exe -sS -X POST -H "Content-Type: application/octet-stream" --data-binary "@{ruta_img}" "<uploadUrl>" y toma `mediaId`.\n'
        f'   c) Llama directamente a `call_mcp_tool` con `ServerName="canva_canva"`, `ToolName="create-design"`, `Arguments={{"references": ["<mediaId>"], "brief": "Recreate this exact commercial sign/banner graphic (\'{titulo}\') as an editable Canva layout preserving exact proportions, 100% original colors and gradients, clean separated background, separated objects/mascots/icons, and every word/number as separate editable text layers.", "user_intent": "Create editable layered Canva design from uploaded image"}}`.\n'
        f"      -> SI `create-design` RESPONDE CON ERROR `quota_exceeded` (límite de Canva Free), salta de inmediato al bloque de RESPALDO AUTOMÁTICO «CERO CRÉDITOS CANVA» de abajo.\n"
        f'   d) Si `create-design` inició el job normalmente, usa `schedule` con `DurationSeconds` = `polling_policy.wait_seconds` y termina tu turno para esperar. Al despertar, llama a `call_mcp_tool` con `ServerName="canva_canva"`, `ToolName="get-create-design-async-job"`, `Arguments={{"job_id": "<job_id>", "continuation_token": "<continuation_token>", "user_intent": "Poll design job"}}` hasta que `status` sea `completed` (si aquí devuelve `quota_exceeded`, ejecuta el bloque de RESPALDO AUTOMÁTICO de abajo).\n'
        f"   e) Apenas `status` sea `completed`, usa `write_file` (`Overwrite=true`) en `{ruta_resultado}` con este JSON exacto y termina inmediatamente:\n"
        f'{{"status": "completed", {extra_json_fields}"design_id": "<design.id>", "edit_url": "<design.edit_url>", "titulo": "{titulo}"}}\n\n'
        + respaldo
    )


def _construir_prompt_desglose(
    ruta_img: Path,
    ruta_resultado: Path,
    titulo: str,
    job_id: str,
    ancho_px: int,
    alto_px: int,
) -> str:
    pasos = _instrucciones_canva_rapido(
        ruta_img=ruta_img,
        carpeta_trabajo=CANVA_DIR,
        ruta_resultado=ruta_resultado,
        titulo=titulo,
        job_id=job_id,
        ancho_px=ancho_px,
        alto_px=alto_px,
    )
    return (
        f"TAREA AUTOMÁTICA ULTRARRÁPIDA DE LETREROS PRO — DESGLOSAR EN CANVA:\n"
        + pasos
        + f"Si ocurre un error distinto a `quota_exceeded` que impida terminar incluso el respaldo, escribe en `{ruta_resultado}`: "
        f'{{"status": "error", "detalle": "<motivo breve>"}} y termina.\n'
    )


async def iniciar_desglose_canva(
    image_bytes: bytes,
    nombre_original: str,
    titulo: str,
) -> Dict[str, Any]:
    job_id = f"canva_{int(time.time())}_{uuid.uuid4().hex[:6]}"
    titulo_limpio = (titulo or Path(nombre_original or "Diseño Taller").stem).strip()[:80]

    ruta_img, ancho_px, alto_px = _preparar_imagen_subida_rapida(image_bytes, CANVA_DIR, job_id)
    ruta_resultado = CANVA_DIR / f"{job_id}_resultado.json"

    prompt_agente = _construir_prompt_desglose(ruta_img, ruta_resultado, titulo_limpio, job_id, ancho_px, alto_px)
    addr, csrf, proj = _obtener_credenciales_ls()

    if addr and csrf:
        body: Dict[str, Any] = {
            "title": f"Canva: {titulo_limpio}",
            "model": "flash",
            "tags": ["letreros-pro", "canva"],
            "prompt": [{"text": prompt_agente}],
        }
        if proj:
            body["projectId"] = proj

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    f"http://{addr}/product.v1.ConversationService/CreateConversation",
                    headers={
                        "Content-Type": "application/json",
                        "Connect-Protocol-Version": "1",
                        "x-antigravity-csrf-token": csrf,
                    },
                    json=body,
                )
                resp.raise_for_status()
                conv_id = (resp.json().get("conversation") or {}).get("id", "")

            registro = crear_trabajo_canva(
                job_id=job_id,
                titulo=titulo_limpio,
                estado="procesando",
                archivo_origen=f"/pedidos-canva/{ruta_img.name}",
                conversation_id=conv_id,
                detalle="Separando textos, objetos y fondo en Canva...",
            )
            return {
                "ok": True,
                "modo": "automatico_antigravity",
                "trabajo": registro,
            }
        except Exception as exc:
            detalle_err = f"Puente automático no disponible ({exc.__class__.__name__})."
    else:
        detalle_err = "Servidor iniciado fuera de Antigravity. Solicitud guardada en pedidos/canva/."

    registro = crear_trabajo_canva(
        job_id=job_id,
        titulo=titulo_limpio,
        estado="esperando_antigravity",
        archivo_origen=f"/pedidos-canva/{ruta_img.name}",
        detalle=detalle_err,
    )
    return {
        "ok": True,
        "modo": "manual_cola",
        "trabajo": registro,
        "orden_manual": prompt_agente,
    }


def _construir_prompt_generacion_ia(
    modo_ia: str,
    instruccion_usuario: str,
    proporcion: str,
    titulo: str,
    ruta_referencia: Optional[Path],
    ruta_salida_png: Path,
    ruta_resultado_json: Path,
    desglosar_canva: bool,
    job_id: str,
) -> str:
    if modo_ia == "fondo_sin_letras" and ruta_referencia is not None:
        brief_imagen = (
            f"Read and inspect the reference image at `{ruta_referencia}`. "
            f"Generate ONLY the clean background design, lighting, gradients, textures, and scenic/architectural backdrop inspired by this reference, "
            f"COMPLETELY REMOVING ALL TEXT, ALL LETTERS, ALL NUMBERS, PHONE BARS, AND FOREGROUND LOGOS. "
            f"Leave clean, balanced negative space so vector typography and product cutouts can be placed on top in CorelDRAW without visual clutter. "
            f"STRICT RULE: ZERO text, ZERO letters, ZERO numbers anywhere in the generated image. "
            f"Additional notes: {instruccion_usuario or 'Fondo comercial limpio de alta resolución sin ninguna letra'}. "
            f"Target aspect ratio: {proporcion}."
        )
    elif modo_ia == "recrear_recorte" and ruta_referencia is not None:
        brief_imagen = (
            f"Read and inspect the reference image at `{ruta_referencia}` (a cropped phone photo or pixelated graphic of a sign/logo). "
            f"Recreate this exact sign/graphic design as a clean, flat, straight-on frontal 2D commercial graphic ready for large-format printing. "
            f"CRITICAL: Remove all street overhead wires/cables, camera perspective distortion, reflections, shadows, walls, sky, and JPEG pixelation. "
            f"Keep the exact typography style, full vibrant colors, icons/emblems, and layout crisp, sharp, and high-contrast so each element separates cleanly into layers. "
            f"Additional instructions: {instruccion_usuario or 'Dejar limpio, frontal, nítido y de alta calidad publicitaria'}. "
            f"Target aspect ratio: {proporcion}."
        )
    else:
        brief_imagen = (
            f"Create a high-impact, clean, professional commercial sign / banner / graphic design ready for print shop production. "
            f"Design request: {instruccion_usuario}. "
            f"Target aspect ratio: {proporcion}. High contrast, clear separation between typography, objects, and background."
        )

    if desglosar_canva:
        pasos_canva = (
            f"3. Una vez copiada la imagen en `{ruta_salida_png}`, desglósala directo en Canva (con respaldo automático sin créditos si `create-design` devuelve `quota_exceeded`):\n"
            + _instrucciones_canva_rapido(
                ruta_img=ruta_salida_png,
                carpeta_trabajo=IA_GENERADAS_DIR,
                ruta_resultado=ruta_resultado_json,
                titulo=titulo,
                job_id=job_id,
                extra_json_fields=f'"imagen_generada_url": "/pedidos-ia/{ruta_salida_png.name}", ',
            )
        )
    else:
        pasos_canva = (
            f"3. Escribe inmediatamente el JSON final en `{ruta_resultado_json}` y detente:\n"
            f'{{"status": "completed", "imagen_generada_url": "/pedidos-ia/{ruta_salida_png.name}", "design_id": "", "edit_url": "", "titulo": "{titulo}"}}\n'
        )

    return (
        f"TAREA AUTOMÁTICA ULTRARRÁPIDA DE LETREROS PRO — GENERACIÓN / RESTAURACIÓN + CANVA:\n"
        f"1. Invoca directamente al subagente `image-generator` (`invoke_subagent` con `TypeName=\"image-generator\"`, `Role=\"Print Graphic Recreator\"`) "
        f"pasándole este brief exacto:\n"
        f"   '''{brief_imagen}'''\n"
        f"   Finaliza tu turno para esperar la respuesta del subagente `image-generator`.\n"
        f"2. Cuando `image-generator` responda con la ruta de la imagen generada, copia ese archivo PNG exactamente a `{ruta_salida_png}` "
        f"(usando PowerShell `Copy-Item -LiteralPath '<ruta_generada>' -Destination '{ruta_salida_png}' -Force`).\n"
        + pasos_canva
        + f"Si ocurre un error distinto a `quota_exceeded` que impida terminar incluso el respaldo, escribe en `{ruta_resultado_json}`: "
        f'{{"status": "error", "detalle": "<motivo breve>"}} y detente.\n'
        f"No hagas preguntas al usuario."
    )


async def iniciar_generacion_ia(
    modo_ia: str,
    instruccion: str,
    proporcion: str,
    titulo: str,
    desglosar_canva: bool,
    image_bytes: Optional[bytes] = None,
) -> Dict[str, Any]:
    job_id = f"ia_{int(time.time())}_{uuid.uuid4().hex[:6]}"
    titulo_limpio = (titulo or ("Diseño Restaurado" if modo_ia == "recrear_recorte" else "Diseño Nuevo")).strip()[:80]
    tipo_trabajo = "ia_y_canva" if desglosar_canva else "solo_ia"

    ruta_ref: Optional[Path] = None
    archivo_origen_url = ""
    if image_bytes:
        ruta_ref, _, _ = _preparar_imagen_subida_rapida(image_bytes, IA_GENERADAS_DIR, f"{job_id}_referencia")
        archivo_origen_url = f"/pedidos-ia/{ruta_ref.name}"

    ruta_salida_png = IA_GENERADAS_DIR / f"{job_id}_generada.png"
    ruta_resultado_json = IA_GENERADAS_DIR / f"{job_id}_resultado.json"

    prompt_agente = _construir_prompt_generacion_ia(
        modo_ia=modo_ia,
        instruccion_usuario=instruccion,
        proporcion=proporcion,
        titulo=titulo_limpio,
        ruta_referencia=ruta_ref,
        ruta_salida_png=ruta_salida_png,
        ruta_resultado_json=ruta_resultado_json,
        desglosar_canva=desglosar_canva,
        job_id=job_id,
    )

    addr, csrf, proj = _obtener_credenciales_ls()
    if addr and csrf:
        body: Dict[str, Any] = {
            "title": f"Diseño: {titulo_limpio}",
            "model": "flash",
            "tags": ["letreros-pro", "imagen-ia"],
            "prompt": [{"text": prompt_agente}],
        }
        if proj:
            body["projectId"] = proj

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    f"http://{addr}/product.v1.ConversationService/CreateConversation",
                    headers={
                        "Content-Type": "application/json",
                        "Connect-Protocol-Version": "1",
                        "x-antigravity-csrf-token": csrf,
                    },
                    json=body,
                )
                resp.raise_for_status()
                conv_id = (resp.json().get("conversation") or {}).get("id", "")

            msg_proceso = (
                "Generando imagen limpia y separando capas en Canva..."
                if desglosar_canva
                else "Generando imagen limpia en alta resolución..."
            )
            registro = crear_trabajo_canva(
                job_id=job_id,
                titulo=titulo_limpio,
                estado="procesando",
                archivo_origen=archivo_origen_url,
                conversation_id=conv_id,
                detalle=msg_proceso,
                tipo_trabajo=tipo_trabajo,
            )
            return {"ok": True, "modo": "automatico_antigravity", "trabajo": registro}
        except Exception as exc:
            detalle_err = f"No se pudo lanzar proceso ({exc.__class__.__name__})."
    else:
        detalle_err = "Inicia Letreros Pro desde Antigravity para habilitar generación y desglose."

    registro = crear_trabajo_canva(
        job_id=job_id,
        titulo=titulo_limpio,
        estado="esperando_antigravity",
        archivo_origen=archivo_origen_url,
        detalle=detalle_err,
        tipo_trabajo=tipo_trabajo,
    )
    return {
        "ok": True,
        "modo": "manual_cola",
        "trabajo": registro,
        "orden_manual": prompt_agente,
    }


def sincronizar_resultado_disco(job_id: str) -> Optional[Dict[str, Any]]:
    trabajo = obtener_trabajo_canva(job_id)
    if not trabajo:
        return None
    if trabajo["estado"] == "completado" and (trabajo["edit_url"] or trabajo.get("imagen_generada")):
        if trabajo.get("tipo_trabajo") != "ia_y_canva" or trabajo["edit_url"]:
            return trabajo

    posibles_rutas = [
        CANVA_DIR / f"{job_id}_resultado.json",
        IA_GENERADAS_DIR / f"{job_id}_resultado.json",
    ]
    ruta_res = next((p for p in posibles_rutas if p.exists()), None)
    if ruta_res is not None:
        try:
            data = json.loads(ruta_res.read_text(encoding="utf-8"))
            st = str(data.get("status", "")).lower()
            img_gen = str(data.get("imagen_generada_url") or "")
            png_esperado = IA_GENERADAS_DIR / f"{job_id}_generada.png"
            if png_esperado.exists():
                img_gen = f"/pedidos-ia/{job_id}_generada.png"

            if st == "completed":
                edit_url = str(data.get("edit_url") or "")
                msg = (
                    "Listo en Canva con sus capas editables."
                    if edit_url
                    else "Imagen limpia en alta calidad lista."
                )
                return actualizar_trabajo_canva(
                    job_id=job_id,
                    estado="completado",
                    design_id=str(data.get("design_id", "")),
                    edit_url=edit_url,
                    imagen_generada=img_gen if img_gen else None,
                    detalle=msg,
                )
            elif st == "error":
                return actualizar_trabajo_canva(
                    job_id=job_id,
                    estado="error",
                    imagen_generada=img_gen if img_gen else None,
                    detalle=str(data.get("detalle", "Error procesando el diseño.")),
                )
        except Exception:
            pass
    return trabajo


def listar_historial_sincronizado() -> list[Dict[str, Any]]:
    items = listar_disenos_canva()
    resultado = []
    for item in items:
        if item["estado"] in ("procesando", "esperando_antigravity"):
            act = sincronizar_resultado_disco(item["job_id"])
            resultado.append(act or item)
        else:
            resultado.append(item)
    return resultado

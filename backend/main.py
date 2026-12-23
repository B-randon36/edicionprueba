"""
Servidor principal FastAPI para Asistente de Taller - Letreros Pro.
Sirve el frontend local y expone los endpoints de estilos SQLite, generación SVG,
preparación de imágenes (rembg, upscaling x2/x4, CMYK), Prompts Maestros con Qwen,
guardado de pedidos y analizador de referencias del taller.
"""

import asyncio
import base64
import re
import shutil
import time
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict, Any

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.config import FRONTEND_DIR, PEDIDOS_DIR, CANVA_DIR, IA_GENERADAS_DIR, COREL_STUDIO_DIR, REFERENCIAS_DIR
from backend.corel_studio import (
    build_request_zip,
    create_studio_request,
    get_corel_studio_status,
    hydrate_studio_request,
    launch_antigravity_app,
    list_studio_requests,
    sync_antigravity_bridge,
)
from backend.database import (
    init_db,
    listar_estilos,
    crear_estilo,
    eliminar_estilo,
    eliminar_trabajo_canva,
)
from backend.svg_generator import generar_svg_coreldraw
from backend.canva_bridge import (
    estado_puente_canva,
    iniciar_desglose_canva,
    iniciar_generacion_ia,
    sincronizar_resultado_disco,
    listar_historial_sincronizado,
)
from backend.local_layer_engine import svg_a_pdf_bytes
from backend.image_processor import (
    abrir_imagen_corregida,
    quitar_fondo_pil,
    mejorar_resolucion_pil,
    obtener_ultimo_motor_upscale,
    imagen_a_png_bytes,
    convertir_a_cmyk_bytes,
    extraer_adn_imagen,
)
from backend.upscayl_engine import DEFAULT_UPSCAYL_MODEL, get_upscayl_status
from backend.ollama_service import (
    verificar_estado_ollama,
    generar_prompt_maestro,
    analizar_diseno_ia,
)

app = FastAPI(
    title="Asistente de Taller - Letreros Pro",
    description="Acelerador local de diseño para CorelDRAW e imprenta en Juliaca / Puno, Perú",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    init_db()


# ----------------- Modelos Pydantic -----------------


class EstiloCreateRequest(BaseModel):
    nombre: str
    apartado: str
    color_fondo: str
    color_texto: str
    color_acento: str
    tipografia: str = "Montserrat"
    marco: str = "simple"
    variacion_preferida: str = "centrado"
    proporcion: str = ""
    notas: str = ""
    imagen_referencia: str = ""


class SVGRequest(BaseModel):
    apartado: str = "fachadas"
    variacion: str = "centrado"
    ancho_cm: float = 300.0
    alto_cm: float = 100.0
    escala: str = "1:1"
    margen_cm: float = 5.0
    titulo: str = "FERRETERÍA EL SOL"
    subtitulo: str = "MATERIALES DE CONSTRUCCIÓN Y HERRAMIENTAS"
    contacto: str = "Jr. San Román 450 - Juliaca | Cel. 951 000 000"
    color_fondo: str = "#111111"
    color_texto: str = "#FFFFFF"
    color_acento: str = "#D4AF37"
    tipografia: str = "Montserrat"
    marco: str = "simple"
    lado_soporte: str = "izquierda"
    doble_cara: bool = False
    guia_perforaciones: bool = True
    icono_senaletica: str = "salida"
    iniciales: str = "FS"
    contenedor_logo: str = "circulo"
    logo_base64: str = ""
    logo_posicion: str = "izquierda"
    incluir_guias: bool = True


class PromptMaestroRequest(BaseModel):
    apartado: str = "fachadas"
    variacion: str = "centrado"
    ancho_cm: float = 300.0
    alto_cm: float = 100.0
    escala: str = "1:1"
    margen_cm: float = 5.0
    titulo: str = ""
    subtitulo: str = ""
    contacto: str = ""
    color_fondo: str = "#111111"
    color_texto: str = "#FFFFFF"
    color_acento: str = "#D4AF37"
    tipografia: str = "Montserrat"


class GuardarPedidoRequest(BaseModel):
    cliente: str = "Cliente de Taller"
    apartado: str = "fachadas"
    ancho_cm: float = 300.0
    alto_cm: float = 100.0
    escala: str = "1:1"
    titulo: str = ""
    subtitulo: str = ""
    contacto: str = ""
    color_fondo: str = "#111111"
    color_texto: str = "#FFFFFF"
    color_acento: str = "#D4AF37"
    tipografia: str = "Montserrat"
    prompt_nano_banana: str = ""
    prompt_antigravity: str = ""
    notas_extra: str = ""


class ReanalizarTextoRequest(BaseModel):
    archivo_referencia: str = ""
    colores_dominantes: List[str] = []
    proporcion: str = "3:1"
    etiquetas_manuales: List[str] = []
    descripcion_manual: str = ""


class SvgAPdfRequest(BaseModel):
    svg: str
    nombre: str = "diseno_coreldraw"


# ----------------- Endpoints de Sistema y Ollama -----------------


@app.get("/api/salud")
async def api_salud() -> Dict[str, Any]:
    ollama_info = await verificar_estado_ollama()
    return {
        "ok": True,
        "app": "Asistente de Taller - Letreros Pro",
        "ollama": ollama_info,
    }


# ----------------- Endpoints de Estilos (SQLite) -----------------


@app.get("/api/estilos")
def api_listar_estilos(apartado: Optional[str] = None) -> Dict[str, Any]:
    estilos = listar_estilos(apartado)
    return {"ok": True, "estilos": estilos}


@app.post("/api/estilos")
def api_crear_estilo(payload: EstiloCreateRequest) -> Dict[str, Any]:
    creado = crear_estilo(payload.model_dump())
    return {"ok": True, "estilo": creado}


@app.delete("/api/estilos/{estilo_id}")
def api_eliminar_estilo(estilo_id: int) -> Dict[str, Any]:
    eliminado = eliminar_estilo(estilo_id)
    if not eliminado:
        raise HTTPException(status_code=404, detail="Estilo no encontrado")
    return {"ok": True}


# ----------------- Endpoint de Generación SVG CorelDRAW -----------------


@app.post("/api/svg/generar")
def api_generar_svg(payload: SVGRequest) -> Response:
    svg_xml = generar_svg_coreldraw(payload.model_dump())
    return Response(content=svg_xml, media_type="image/svg+xml; charset=utf-8")


# ----------------- Endpoints de Prompts Maestros y Pedidos -----------------


@app.post("/api/prompts/generar")
async def api_generar_prompt_maestro(payload: PromptMaestroRequest) -> Dict[str, Any]:
    resultado = await generar_prompt_maestro(payload.model_dump())
    return {"ok": True, **resultado}


@app.post("/api/pedidos/guardar")
def api_guardar_pedido(payload: GuardarPedidoRequest) -> Dict[str, Any]:
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    contenido_md = f"""# Pedido de Diseño - Letreros Pro

- **Fecha y hora:** {ahora}
- **Cliente / Referencia:** {payload.cliente or 'Cliente en mostrador'}
- **Apartado:** `{payload.apartado}`
- **Medidas físicas:** `{payload.ancho_cm} cm x {payload.alto_cm} cm` (Escala `{payload.escala}`)
- **Tipografía:** `{payload.tipografia}`
- **Paleta HEX:** Fondo `{payload.color_fondo}` | Letras `{payload.color_texto}` | Acento `{payload.color_acento}`

## Textos del Letrero
- **Título Principal:** {payload.titulo or '(Sin título)'}
- **Subtítulo / Rubro:** {payload.subtitulo or '(Sin subtítulo)'}
- **Línea de Contacto:** {payload.contacto or '(Sin contacto)'}

---

## 1. Prompt Maestro para Nano Banana 3 (Fondos / Mockup de Fachada)

```text
{payload.prompt_nano_banana.strip()}
```

---

## 2. Prompt Técnico para Antigravity (Variaciones Vectoriales Avanzadas)

```text
{payload.prompt_antigravity.strip()}
```
"""
    if payload.notas_extra.strip():
        contenido_md += f"\n---\n\n## Notas Adicionales del Taller\n{payload.notas_extra.strip()}\n"

    destino = PEDIDOS_DIR / "pedido_actual.md"
    destino.write_text(contenido_md, encoding="utf-8")

    return {
        "ok": True,
        "ruta": str(destino),
        "ruta_relativa": "pedidos/pedido_actual.md",
        "fecha": ahora,
    }


# ----------------- Endpoints de Pestaña 2: Preparador de Fotos -----------------


@app.get("/api/fotos/upscayl-estado")
def api_upscayl_estado() -> Dict[str, Any]:
    return {"ok": True, **get_upscayl_status()}


@app.post("/api/fotos/procesar")
async def api_procesar_foto(
    archivo: UploadFile = File(...),
    quitar_fondo: bool = Form(False),
    escala: int = Form(1),
    mejorar_calidad: bool = Form(True),
    modo_recorte: str = Form("ia_alta_precision"),
    tolerancia_borde: int = Form(32),
    modelo_upscayl: str = Form(DEFAULT_UPSCAYL_MODEL),
) -> Dict[str, Any]:
    raw_bytes = await archivo.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="El archivo de imagen está vacío.")

    try:
        img = abrir_imagen_corregida(raw_bytes)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"No se pudo abrir la imagen: {exc}")

    orig_w, orig_h = img.size
    motor_info: Dict[str, str] = {"motor": "Local", "modelo": ""}

    if quitar_fondo:
        img = await asyncio.to_thread(quitar_fondo_pil, img, modo=modo_recorte, tolerancia=tolerancia_borde)

    if escala in (2, 4) or mejorar_calidad:
        img = await asyncio.to_thread(
            mejorar_resolucion_pil,
            img,
            factor=escala,
            mejorar_calidad=mejorar_calidad,
            modelo_upscayl=modelo_upscayl or DEFAULT_UPSCAYL_MODEL,
        )
        motor_info = obtener_ultimo_motor_upscale()

    png_bytes = await asyncio.to_thread(imagen_a_png_bytes, img)
    b64_png = "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii")
    new_w, new_h = img.size

    return {
        "ok": True,
        "imagen_base64": b64_png,
        "ancho_original": orig_w,
        "alto_original": orig_h,
        "ancho_final": new_w,
        "alto_final": new_h,
        "tiene_transparencia": quitar_fondo or (img.mode == "RGBA"),
        "motor_usado": motor_info.get("motor", ""),
        "modelo_usado": motor_info.get("modelo", ""),
    }


@app.post("/api/fotos/exportar-cmyk")
async def api_exportar_cmyk(
    archivo: Optional[UploadFile] = File(None),
    imagen_base64: Optional[str] = Form(None),
    formato: str = Form("TIFF"),
) -> Response:
    raw_bytes: Optional[bytes] = None
    if imagen_base64 and "," in imagen_base64:
        raw_bytes = base64.b64decode(imagen_base64.split(",", 1)[1])
    elif imagen_base64:
        raw_bytes = base64.b64decode(imagen_base64)
    elif archivo is not None:
        raw_bytes = await archivo.read()

    if not raw_bytes:
        raise HTTPException(status_code=400, detail="No se recibió imagen para convertir a CMYK.")

    img = abrir_imagen_corregida(raw_bytes)
    cmyk_bytes, mime_type, ext = convertir_a_cmyk_bytes(img, formato=formato)
    filename = f"impresion_cmyk_300dpi.{ext}"
    return Response(
        content=cmyk_bytes,
        media_type=mime_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ----------------- Endpoints de Pestaña 4: Analizador y Memoria -----------------


def _limpiar_nombre_archivo(nombre: str) -> str:
    limpio = re.sub(r"[^a-zA-Z0-9._-]", "_", nombre or "referencia.jpg")
    return limpio[:80]


@app.post("/api/memoria/analizar")
async def api_analizar_referencia(
    archivo: UploadFile = File(...),
    etiquetas_manuales: str = Form(""),
    descripcion_manual: str = Form(""),
) -> Dict[str, Any]:
    raw_bytes = await archivo.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Imagen vacía.")

    # Guardar foto de trabajo real en referencias/
    ts = int(time.time())
    safe_name = f"{ts}_{_limpiar_nombre_archivo(archivo.filename or 'trabajo.jpg')}"
    ruta_guardada = REFERENCIAS_DIR / safe_name
    ruta_guardada.write_bytes(raw_bytes)

    adn = extraer_adn_imagen(raw_bytes)
    lista_tags = [t.strip() for t in etiquetas_manuales.split(",") if t.strip()]

    sugerencia_ia = await analizar_diseno_ia(
        image_bytes=raw_bytes,
        adn_color=adn,
        etiquetas_manuales=lista_tags,
        descripcion_manual=descripcion_manual,
        usar_vision=True,
    )

    return {
        "ok": True,
        "archivo_referencia": f"/referencias/{safe_name}",
        "nombre_archivo": safe_name,
        "adn": adn,
        "sugerencia_ia": sugerencia_ia,
    }


@app.post("/api/memoria/estructurar-texto")
async def api_estructurar_texto(payload: ReanalizarTextoRequest) -> Dict[str, Any]:
    adn_parcial = {
        "colores_dominantes": payload.colores_dominantes,
        "proporcion": payload.proporcion,
    }
    image_bytes = None
    if payload.archivo_referencia:
        nombre = Path(payload.archivo_referencia).name
        posible = REFERENCIAS_DIR / nombre
        if posible.exists():
            image_bytes = posible.read_bytes()

    sugerencia = await analizar_diseno_ia(
        image_bytes=image_bytes,
        adn_color=adn_parcial,
        etiquetas_manuales=payload.etiquetas_manuales,
        descripcion_manual=payload.descripcion_manual,
        usar_vision=False,
    )
    return {"ok": True, "sugerencia_ia": sugerencia}


# ----------------- Conversión SVG de Pestaña 1 a PDF Vectorial CorelDRAW -----------------


@app.post("/api/desglose-local/svg-a-pdf")
def api_svg_a_pdf(payload: SvgAPdfRequest) -> Response:
    if not payload.svg or "<svg" not in payload.svg:
        raise HTTPException(status_code=400, detail="Contenido SVG inválido.")
    try:
        pdf_bytes = svg_a_pdf_bytes(payload.svg)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"No se pudo generar el PDF: {exc}")

    nombre_limpio = re.sub(r"[^a-zA-Z0-9._-]", "_", payload.nombre or "diseno_coreldraw")[:60]
    if not nombre_limpio.lower().endswith(".pdf"):
        nombre_limpio += ".pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nombre_limpio}"'},
    )


# ----------------- Endpoints de Puente Automático Canva (Antigravity) -----------------


@app.get("/api/canva/estado-puente")
async def api_canva_estado_puente() -> Dict[str, Any]:
    info = await estado_puente_canva()
    return {"ok": True, **info}


@app.get("/api/canva/historial")
def api_canva_historial() -> Dict[str, Any]:
    return {"ok": True, "disenos": listar_historial_sincronizado()}


@app.post("/api/canva/desglosar")
async def api_canva_desglosar(
    archivo: Optional[UploadFile] = File(None),
    imagen_base64: Optional[str] = Form(None),
    titulo: str = Form("Diseño Taller Desglosado"),
) -> Dict[str, Any]:
    raw_bytes: Optional[bytes] = None
    nombre_orig = "diseno.png"
    if archivo is not None:
        raw_bytes = await archivo.read()
        nombre_orig = archivo.filename or nombre_orig
    elif imagen_base64:
        b64_part = imagen_base64.split(",", 1)[1] if "," in imagen_base64 else imagen_base64
        raw_bytes = base64.b64decode(b64_part)

    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Debes subir o seleccionar una imagen para desglosar en Canva.")

    return await iniciar_desglose_canva(
        image_bytes=raw_bytes,
        nombre_original=nombre_orig,
        titulo=titulo,
    )


@app.post("/api/canva/generar-ia")
async def api_canva_generar_ia(
    modo_ia: str = Form("recrear_recorte"),
    instruccion: str = Form(""),
    proporcion: str = Form("16:9 Horizontal (Fachada / Letrero)"),
    titulo: str = Form("Diseño IA Taller"),
    desglosar_canva: bool = Form(True),
    archivo: Optional[UploadFile] = File(None),
    imagen_base64: Optional[str] = Form(None),
) -> Dict[str, Any]:
    raw_bytes: Optional[bytes] = None
    if archivo is not None:
        raw_bytes = await archivo.read()
    elif imagen_base64:
        b64_part = imagen_base64.split(",", 1)[1] if "," in imagen_base64 else imagen_base64
        raw_bytes = base64.b64decode(b64_part)

    if modo_ia in ("recrear_recorte", "fondo_sin_letras") and not raw_bytes:
        raise HTTPException(
            status_code=400,
            detail="Primero sube la imagen de referencia que deseas limpiar o de la que quieres extraer el fondo.",
        )
    if modo_ia == "crear_desde_texto" and not instruccion.strip():
        raise HTTPException(
            status_code=400,
            detail="Escribe qué imagen o diseño deseas generar con IA.",
        )

    return await iniciar_generacion_ia(
        modo_ia=modo_ia,
        instruccion=instruccion.strip(),
        proporcion=proporcion,
        titulo=titulo,
        desglosar_canva=desglosar_canva,
        image_bytes=raw_bytes,
    )


@app.get("/api/canva/trabajo/{job_id}")
def api_canva_trabajo(job_id: str) -> Dict[str, Any]:
    trabajo = sincronizar_resultado_disco(job_id)
    if not trabajo:
        raise HTTPException(status_code=404, detail="Trabajo de Canva no encontrado.")
    return {"ok": True, "trabajo": trabajo}


@app.delete("/api/canva/trabajo/{job_id}")
def api_canva_eliminar(job_id: str) -> Dict[str, Any]:
    eliminado = eliminar_trabajo_canva(job_id)
    if not eliminado:
        raise HTTPException(status_code=404, detail="Registro no encontrado.")
    return {"ok": True}


# ----------------- Estudio IA + CorelDRAW (Orquestador Directo) -----------------

_CORE_REQ_ID_RE = re.compile(r"^req_[A-Za-z0-9_]+$")


def _safe_corel_req_dir(req_id: str) -> Path:
    if not _CORE_REQ_ID_RE.match(req_id):
        raise HTTPException(status_code=400, detail="ID de solicitud inválido.")
    req_dir = (COREL_STUDIO_DIR / req_id).resolve()
    if req_dir.parent != COREL_STUDIO_DIR.resolve() or not (req_dir / "request.json").exists():
        raise HTTPException(status_code=404, detail="Solicitud no encontrada.")
    return req_dir


def _safe_corel_subpath(base_dir: Path, rel_path: str) -> Path:
    target = (base_dir / rel_path).resolve()
    try:
        target.relative_to(base_dir.resolve())
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="Ruta no permitida.") from exc
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Archivo no encontrado.")
    return target


@app.get("/api/corel-studio/status")
async def api_corel_studio_status() -> Dict[str, Any]:
    return await asyncio.to_thread(get_corel_studio_status)


@app.post("/api/corel-studio/sync-bridge")
async def api_corel_studio_sync_bridge() -> Dict[str, Any]:
    return await asyncio.to_thread(sync_antigravity_bridge)


@app.post("/api/corel-studio/open-antigravity")
async def api_corel_studio_open_antigravity() -> Dict[str, Any]:
    return await asyncio.to_thread(launch_antigravity_app)


@app.get("/api/corel-studio/requests")
async def api_corel_studio_list(limit: int = 30) -> Dict[str, Any]:
    items = await asyncio.to_thread(list_studio_requests, max(1, min(limit, 100)))
    return {"ok": True, "requests": items}


@app.get("/api/corel-studio/requests/{req_id}")
async def api_corel_studio_get(req_id: str) -> Dict[str, Any]:
    req_dir = _safe_corel_req_dir(req_id)
    return await asyncio.to_thread(hydrate_studio_request, req_dir, True)


@app.post("/api/corel-studio/requests")
async def api_corel_studio_create(
    message: str = Form(""),
    destination: str = Form("coreldraw_new"),
    corel_version: str = Form("24"),
    size_preset: str = Form("auto"),
    vectorize_graphics: bool = Form(True),
    upscale_images: bool = Form(False),
    upscale_model: str = Form(DEFAULT_UPSCAYL_MODEL),
    speed_mode: str = Form("fast"),
    files: List[UploadFile] = File(default=[]),
) -> Dict[str, Any]:
    clean_msg = (message or "").strip()
    uploaded: List[tuple[str, bytes]] = []
    for f in files:
        raw = await f.read()
        if raw:
            uploaded.append((f.filename or "imagen.png", raw))

    if not clean_msg and not uploaded:
        raise HTTPException(
            status_code=400,
            detail="Escribe una instrucción o adjunta al menos una imagen.",
        )
    if not clean_msg:
        clean_msg = "Desglosa esta imagen por completo en capas limpias y editables en CorelDRAW."

    valid_destinations = {"coreldraw_new", "coreldraw_active", "layers_png"}
    dest = destination if destination in valid_destinations else "coreldraw_new"
    cver = corel_version if corel_version in {"24", "27", "auto"} else "24"
    smode = "precise" if speed_mode == "precise" else "fast"

    try:
        return await asyncio.to_thread(
            create_studio_request,
            clean_msg,
            uploaded_files=uploaded,
            destination=dest,
            corel_version=cver,
            size_preset=size_preset or "auto",
            vectorize_graphics=vectorize_graphics,
            upscale_images=upscale_images,
            upscale_model=upscale_model or DEFAULT_UPSCAYL_MODEL,
            speed_mode=smode,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.delete("/api/corel-studio/requests")
async def api_corel_studio_clear_all() -> Dict[str, Any]:
    def _clear() -> int:
        removed = 0
        if COREL_STUDIO_DIR.exists():
            for child in list(COREL_STUDIO_DIR.iterdir()):
                if child.is_dir() and _CORE_REQ_ID_RE.match(child.name):
                    shutil.rmtree(child, ignore_errors=True)
                    removed += 1
        return removed

    count = await asyncio.to_thread(_clear)
    return {"ok": True, "deleted_count": count}


@app.delete("/api/corel-studio/requests/{req_id}")
async def api_corel_studio_delete(req_id: str) -> Dict[str, Any]:
    req_dir = _safe_corel_req_dir(req_id)
    await asyncio.to_thread(shutil.rmtree, req_dir, True)
    return {"ok": True, "deleted": req_id}


@app.get("/api/corel-studio/requests/{req_id}/input/{filename:path}")
async def api_corel_studio_input(req_id: str, filename: str) -> FileResponse:
    req_dir = _safe_corel_req_dir(req_id)
    target = _safe_corel_subpath(req_dir / "input", filename)
    return FileResponse(target)


@app.get("/api/corel-studio/requests/{req_id}/output/{filename:path}")
async def api_corel_studio_output(req_id: str, filename: str) -> FileResponse:
    req_dir = _safe_corel_req_dir(req_id)
    target = _safe_corel_subpath(req_dir / "output", filename)
    return FileResponse(target)


@app.get("/api/corel-studio/requests/{req_id}/download.zip")
async def api_corel_studio_zip(req_id: str) -> Response:
    _safe_corel_req_dir(req_id)
    zip_bytes = await asyncio.to_thread(build_request_zip, req_id)
    if not zip_bytes:
        raise HTTPException(status_code=404, detail="Aún no hay archivos de salida para descargar.")
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{req_id}.zip"'},
    )


# ----------------- Archivos estáticos y Frontend -----------------

app.mount("/referencias", StaticFiles(directory=str(REFERENCIAS_DIR)), name="referencias")
app.mount("/pedidos-canva", StaticFiles(directory=str(CANVA_DIR)), name="pedidos-canva")
app.mount("/pedidos-ia", StaticFiles(directory=str(IA_GENERADAS_DIR)), name="pedidos-ia")
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/favicon.ico", include_in_schema=False)
def serve_favicon():
    ico_path = FRONTEND_DIR / "favicon.ico"
    if not ico_path.exists():
        raise HTTPException(status_code=404, detail="Favicon no encontrado")
    return FileResponse(
        str(ico_path),
        media_type="image/x-icon",
        headers={"Cache-Control": "no-cache, must-revalidate"},
    )


@app.get("/")
def serve_index():
    index_path = FRONTEND_DIR / "index.html"
    if not index_path.exists():
        return JSONResponse({"mensaje": "Frontend aún no inicializado"}, status_code=200)
    return FileResponse(
        str(index_path),
        headers={"Cache-Control": "no-cache, no-store, must-revalidate", "Pragma": "no-cache"},
    )

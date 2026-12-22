"""
Estudio IA + CorelDRAW (Orquestador Antigravity + CorelDRAW COM + IAs Locales GPU).
Permite enviar imágenes y pedidos en lenguaje natural desde Letreros Pro para que
Antigravity desglose capas con las IAs locales (SAM 2.1, BiRefNet, LaMa, Depth V2, RapidOCR)
y arme el diseño final 100% editable directamente dentro de CorelDRAW (2022 v24 o 2026 v27).
"""

from __future__ import annotations

import io
import json
import logging
import os
import subprocess
import time
import urllib.error
import urllib.request
import uuid
import zipfile
from pathlib import Path
from typing import Any

from backend.config import COREL_STUDIO_DIR
from backend.upscayl_engine import DEFAULT_UPSCAYL_MODEL, get_upscayl_status

logger = logging.getLogger("letreros_pro.corel_studio")

GPU_TOOLBOX_ROOT = Path(r"D:\programacionprueba")
GPU_PYTHON_EXE = GPU_TOOLBOX_ROOT / ".venv" / "Scripts" / "python.exe"
GPU_TOOLBOX_DOC = GPU_TOOLBOX_ROOT / "TOOLBOX.md"

CDR_UNIT_INCH = 1
CDR_UNIT_MILLIMETER = 3
CDR_UNIT_CENTIMETER = 4
CDR_ALIGN_LEFT = 1
CDR_ALIGN_RIGHT = 2
CDR_ALIGN_CENTER = 3

COREL_VERSION_PROGIDS = {
    "auto": "CorelDRAW.Application",
    "27": "CorelDRAW.Application.27",
    "24": "CorelDRAW.Application.24",
}

_GPU_CACHE: dict[str, Any] | None = None


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    s = (hex_color or "#000000").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) != 6:
        return (0, 0, 0)
    try:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    except ValueError:
        return (0, 0, 0)


def _detect_gpu_info() -> dict[str, Any]:
    global _GPU_CACHE
    if _GPU_CACHE is not None:
        return _GPU_CACHE

    info: dict[str, Any] = {
        "cuda_available": False,
        "gpu_name": None,
        "vram_gb": None,
        "toolbox_ready": GPU_PYTHON_EXE.exists(),
    }
    try:
        proc = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=3,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            first_line = proc.stdout.strip().splitlines()[0]
            parts = [p.strip() for p in first_line.split(",")]
            if parts:
                info["cuda_available"] = True
                info["gpu_name"] = parts[0]
                if len(parts) > 1 and parts[1].isdigit():
                    info["vram_gb"] = round(int(parts[1]) / 1024)
    except Exception:
        pass

    _GPU_CACHE = info
    return info


def _is_antigravity_app_installed() -> Path | None:
    local_app = os.environ.get("LOCALAPPDATA", "")
    candidates = [
        Path(local_app) / "Programs" / "Antigravity" / "Antigravity.exe" if local_app else None,
        Path(r"C:\Program Files\Antigravity\Antigravity.exe"),
    ]
    for c in candidates:
        if c and c.is_file():
            return c
    return None


def _is_antigravity_app_running() -> bool:
    try:
        proc = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq Antigravity.exe", "/NH"],
            capture_output=True,
            text=True,
            timeout=3,
        )
        return "antigravity.exe" in (proc.stdout or "").lower()
    except Exception:
        return False


def _ping_antigravity_bridge() -> bool:
    ls_addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip()
    csrf = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
    if not ls_addr or not csrf:
        return False
    try:
        _call_antigravity_rpc("ListConversations", {"pageSize": 1}, timeout=2)
        return True
    except Exception:
        return False


def launch_antigravity_app() -> dict[str, Any]:
    """Abre la aplicación de escritorio de Antigravity si está instalada."""
    if _is_antigravity_app_running():
        return {"ok": True, "already_running": True, "message": "La aplicación Antigravity ya está abierta."}
    exe = _is_antigravity_app_installed()
    if not exe:
        return {
            "ok": False,
            "already_running": False,
            "message": "No se encontró Antigravity.exe instalado en este equipo.",
        }
    try:
        subprocess.Popen([str(exe)], cwd=str(exe.parent))
        return {
            "ok": True,
            "already_running": False,
            "message": "Abriendo la aplicación Antigravity... espera unos segundos y pulsa Sincronizar puente.",
        }
    except Exception as exc:
        return {"ok": False, "already_running": False, "message": f"No se pudo abrir Antigravity: {exc}"}


def sync_antigravity_bridge() -> dict[str, Any]:
    """Comprueba en vivo el puente con Antigravity y el estado de la app de escritorio."""
    connected = _ping_antigravity_bridge()
    app_running = _is_antigravity_app_running()
    app_installed = _is_antigravity_app_installed() is not None

    if connected:
        state = "connected"
        message = "Puente con Antigravity sincronizado y listo para trabajar en CorelDRAW."
    elif not app_running:
        state = "app_closed"
        message = "Antigravity está cerrado. Abre la aplicación de Antigravity y vuelve a pulsar «Sincronizar puente»."
    else:
        state = "needs_antigravity_server"
        message = (
            "Antigravity está abierto, pero el servidor local se inició desde el Escritorio sin credenciales de sesión. "
            "Para activar el puente, pide en Antigravity: «Inicia DEYsign pro con el puente activo» y luego pulsa «Sincronizar puente»."
        )

    return {
        "ok": True,
        "connected": connected,
        "app_running": app_running,
        "app_installed": app_installed,
        "bridge_state": state,
        "message": message,
    }


def get_corel_studio_status() -> dict[str, Any]:
    """Check installed CorelDRAW COM versions, GPU toolbox readiness, and Antigravity bridge."""
    bridge_ok = _ping_antigravity_bridge()
    app_running = _is_antigravity_app_running()
    app_installed = _is_antigravity_app_installed() is not None
    corel: dict[str, Any] = {
        "installed": False,
        "versions_available": [],
        "running": False,
        "active_version": None,
        "antigravity_connected": bridge_ok,
        "antigravity_app_running": app_running,
        "antigravity_app_installed": app_installed,
        "bridge_state": (
            "connected"
            if bridge_ok
            else ("app_closed" if not app_running else "needs_antigravity_server")
        ),
    }
    try:
        import pythoncom
        import pywintypes
        import win32com.client

        pythoncom.CoInitialize()
        try:
            for label, prog_id in [
                ("24", "CorelDRAW.Application.24"),
                ("27", "CorelDRAW.Application.27"),
            ]:
                try:
                    pywintypes.IID(prog_id)
                    corel["versions_available"].append(label)
                except Exception:
                    pass

            try:
                pywintypes.IID("CorelDRAW.Application")
                corel["installed"] = True
            except Exception:
                corel["installed"] = len(corel["versions_available"]) > 0

            for prog_id in ["CorelDRAW.Application.24", "CorelDRAW.Application.27", "CorelDRAW.Application"]:
                try:
                    app = win32com.client.GetActiveObject(prog_id)
                    corel["running"] = True
                    corel["active_version"] = f"{getattr(app, 'VersionMajor', '?')}.{getattr(app, 'VersionMinor', '0')}"
                    break
                except Exception:
                    pass
        finally:
            pythoncom.CoUninitialize()
    except Exception as exc:
        logger.warning("CorelDRAW status check failed: %s", exc)

    gpu = _detect_gpu_info()
    upscayl_info = get_upscayl_status()
    tools = [
        "SAM 2.1 (Recortes)",
        "BiRefNet (Fondos)",
        "LaMa (Limpieza)",
        "vtracer (Vectores)",
        "RapidOCR",
        "CorelDRAW COM",
    ]
    if upscayl_info["disponible"]:
        tools.insert(3, "Upscayl 4x (Vulkan)")
    return {
        "ok": True,
        "gpu": gpu,
        "corel": corel,
        "upscayl": upscayl_info,
        "tools": tools,
    }


class CorelDesigner:
    """High-level Python COM helper to create and edit designs live inside CorelDRAW."""

    def __init__(
        self,
        *,
        corel_version: str = "24",  # "24" (CorelDRAW 2022) | "27" (CorelDRAW 2026) | "auto"
        launch_if_closed: bool = True,
        dpi: float = 96.0,
        canvas_w_px: int = 1080,
        canvas_h_px: int = 1080,
    ) -> None:
        self.corel_version = str(corel_version)
        self.prog_id = COREL_VERSION_PROGIDS.get(self.corel_version, "CorelDRAW.Application")
        self.launch_if_closed = launch_if_closed
        self.dpi = float(dpi)
        self.px_to_mm = 25.4 / self.dpi
        self.canvas_w_px = int(canvas_w_px)
        self.canvas_h_px = int(canvas_h_px)
        self.app: Any = None
        self.doc: Any = None
        self._coinit = False

    def __enter__(self) -> "CorelDesigner":
        self.connect()
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close_com()

    def connect(self) -> Any:
        import pythoncom
        import win32com.client

        pythoncom.CoInitialize()
        self._coinit = True

        try:
            self.app = win32com.client.GetActiveObject(self.prog_id)
        except Exception:
            if not self.launch_if_closed:
                raise RuntimeError(f"CorelDRAW ({self.prog_id}) no está abierto.")
            try:
                self.app = win32com.client.Dispatch(self.prog_id)
            except Exception:
                self.app = win32com.client.Dispatch("CorelDRAW.Application")

        self.app.Visible = True
        return self.app

    def close_com(self) -> None:
        if self._coinit:
            import pythoncom

            self.doc = None
            self.app = None
            pythoncom.CoUninitialize()
            self._coinit = False

    def _color(self, hex_color: str) -> Any:
        r, g, b = _hex_to_rgb(hex_color)
        col = self.app.CreateColor()
        col.RGBAssign(r, g, b)
        return col

    def _px_box_to_corel_mm(
        self,
        x_px: float,
        y_px: float,
        w_px: float,
        h_px: float,
    ) -> tuple[float, float, float, float]:
        cx = x_px * self.px_to_mm
        cw = max(0.5, w_px * self.px_to_mm)
        ch = max(0.5, h_px * self.px_to_mm)
        cy_bottom = (self.canvas_h_px - (y_px + h_px)) * self.px_to_mm
        return cx, cy_bottom, cw, ch

    def new_document(self, width_px: int, height_px: int, name: str | None = None) -> Any:
        self.canvas_w_px = int(width_px)
        self.canvas_h_px = int(height_px)
        self.doc = self.app.CreateDocument()
        self.doc.Unit = CDR_UNIT_MILLIMETER
        self.doc.ActivePage.SetSize(
            self.canvas_w_px * self.px_to_mm,
            self.canvas_h_px * self.px_to_mm,
        )
        if name:
            try:
                self.doc.ActivePage.Name = name
            except Exception:
                pass
        return self.doc

    def new_document_cm(self, width_cm: float, height_cm: float, name: str | None = None) -> Any:
        w_mm = float(width_cm) * 10.0
        h_mm = float(height_cm) * 10.0
        self.canvas_w_px = max(16, round(w_mm / self.px_to_mm))
        self.canvas_h_px = max(16, round(h_mm / self.px_to_mm))
        self.doc = self.app.CreateDocument()
        self.doc.Unit = CDR_UNIT_MILLIMETER
        self.doc.ActivePage.SetSize(w_mm, h_mm)
        if name:
            try:
                self.doc.ActivePage.Name = name
            except Exception:
                pass
        return self.doc

    def use_active_or_new(self, width_px: int = 1080, height_px: int = 1080) -> Any:
        if self.app.Documents.Count > 0:
            self.doc = self.app.ActiveDocument
            self.doc.Unit = CDR_UNIT_MILLIMETER
            self.canvas_w_px = max(16, round(float(self.doc.ActivePage.SizeWidth) / self.px_to_mm))
            self.canvas_h_px = max(16, round(float(self.doc.ActivePage.SizeHeight) / self.px_to_mm))
            return self.doc
        return self.new_document(width_px, height_px)

    def create_layer(self, name: str) -> Any:
        layer = self.doc.ActivePage.CreateLayer(name)
        layer.Activate()
        return layer

    def add_rect(
        self,
        x_px: float,
        y_px: float,
        w_px: float,
        h_px: float,
        *,
        fill_hex: str | None = None,
        stroke_hex: str | None = None,
        stroke_mm: float = 0.0,
        radius_pct: int = 0,
        layer: Any | None = None,
    ) -> Any:
        target_layer = layer or self.doc.ActiveLayer
        cx, cy, cw, ch = self._px_box_to_corel_mm(x_px, y_px, w_px, h_px)
        max_r = max(0.0, min(cw, ch) / 2.0 - 0.01)
        r = (max(0.0, min(100.0, float(radius_pct))) / 100.0) * max_r
        shape = target_layer.CreateRectangle2(cx, cy, cw, ch, r, r, r, r)
        if fill_hex:
            shape.Fill.ApplyUniformFill(self._color(fill_hex))
        else:
            shape.Fill.ApplyNoFill()
        if stroke_hex and stroke_mm > 0:
            r_c, g_c, b_c = _hex_to_rgb(stroke_hex)
            shape.Outline.Width = float(stroke_mm)
            shape.Outline.Color.RGBAssign(r_c, g_c, b_c)
        else:
            shape.Outline.SetNoOutline()
        return shape

    def add_text(
        self,
        x_px: float,
        y_px: float,
        text: str,
        *,
        font: str = "Arial",
        size_pt: float = 28.0,
        color_hex: str = "#111111",
        bold: bool = False,
        italic: bool = False,
        align: str = "left",
        box_h_px: float | None = None,
        layer: Any | None = None,
    ) -> Any:
        target_layer = layer or self.doc.ActiveLayer
        h_est = box_h_px if box_h_px is not None else (size_pt * 1.35)
        cx, cy, _, _ = self._px_box_to_corel_mm(x_px, y_px, 100, h_est)
        align_map = {"left": CDR_ALIGN_LEFT, "right": CDR_ALIGN_RIGHT, "center": CDR_ALIGN_CENTER}
        shape = target_layer.CreateArtisticText(
            cx,
            cy,
            str(text),
            Font=font,
            Size=float(size_pt),
            Bold=1 if bold else 0,
            Italic=1 if italic else 0,
            Alignment=align_map.get(align, CDR_ALIGN_LEFT),
        )
        shape.Fill.ApplyUniformFill(self._color(color_hex))
        shape.Outline.SetNoOutline()
        return shape

    def import_image(
        self,
        image_path: str | Path,
        x_px: float,
        y_px: float,
        w_px: float,
        h_px: float,
        *,
        rotation_deg: float = 0.0,
        layer: Any | None = None,
    ) -> Any:
        target_layer = layer or self.doc.ActiveLayer
        abs_path = str(Path(image_path).resolve())
        opts = self.app.CreateStructImportOptions()
        opts.MaintainLayers = True
        try:
            imp = target_layer.ImportEx(abs_path, 0, opts)
            imp.Finish()
        except Exception:
            target_layer.Import(abs_path, 0, opts)
        shape = None
        try:
            shape = self.doc.ActiveShape
        except Exception:
            pass
        if shape is None and target_layer.Shapes.Count > 0:
            shape = target_layer.Shapes.Item(1)
        if shape is None:
            return None
        cx, cy, cw, ch = self._px_box_to_corel_mm(x_px, y_px, w_px, h_px)
        shape.SetBoundingBox(cx, cy, cw, ch, False)
        if abs(float(rotation_deg)) > 0.01:
            shape.Rotate(-float(rotation_deg))
        return shape

    def save_cdr(self, path: str | Path) -> None:
        opts = self.app.CreateStructSaveAsOptions()
        self.doc.SaveAs(str(Path(path).resolve()), opts)

    def export_png(self, path: str | Path, *, width_px: int = 900, height_px: int | None = None) -> Path:
        out_path = Path(path).resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        w_out = int(width_px)
        h_out = int(height_px) if height_px else max(16, round(w_out * self.canvas_h_px / max(1, self.canvas_w_px)))
        opts = self.app.CreateStructExportOptions()
        opts.ImageType = 4  # cdrRGBColorImage
        opts.Overwrite = True
        opts.SizeX = w_out
        opts.SizeY = h_out
        opts.ResolutionX = 96
        opts.ResolutionY = 96
        opts.AntiAliasingType = 1
        pal = self.app.CreateStructPaletteOptions()
        exp = self.doc.ExportEx(str(out_path), 802, 0, opts, pal)
        exp.Finish()
        return out_path

    def import_svg(
        self,
        svg_path: str | Path,
        x_px: float,
        y_px: float,
        w_px: float,
        h_px: float,
        *,
        ungroup: bool = False,
        layer: Any | None = None,
    ) -> Any:
        """Import a vectorized SVG (e.g. from color_vector_tools.vectorize_layer_to_svg) as editable curves."""
        shape = self.import_image(svg_path, x_px, y_px, w_px, h_px, layer=layer)
        if shape is not None and ungroup:
            try:
                shape.UngroupEx()
            except Exception:
                try:
                    shape.Ungroup()
                except Exception:
                    pass
        return shape

    def zoom_to_page(self) -> None:
        try:
            self.app.ActiveWindow.ActiveView.ToFitPage()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Antigravity Studio Orchestrator (Chat <-> Antigravity ConversationService)
# ---------------------------------------------------------------------------


def _call_antigravity_rpc(method: str, body: dict[str, Any], timeout: int = 15) -> dict[str, Any]:
    ls_addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip()
    csrf = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
    if not ls_addr or not csrf:
        raise RuntimeError(
            "La conexión local con Antigravity no está activa en este proceso "
            "(inicia el servidor desde Antigravity para habilitar el envío directo)."
        )
    url = f"http://{ls_addr}/product.v1.ConversationService/{method}"
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Connect-Protocol-Version": "1",
            "x-antigravity-csrf-token": csrf,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_text = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Antigravity API HTTP {exc.code}: {err_text[:200]}") from exc
    except Exception as exc:
        raise RuntimeError(f"No se pudo contactar a Antigravity local: {exc}") from exc


def create_studio_request(
    message: str,
    *,
    uploaded_files: list[tuple[str, bytes]],
    destination: str = "coreldraw_new",  # "coreldraw_new" | "coreldraw_active" | "layers_png"
    corel_version: str = "24",  # "24" (CorelDRAW 2022) | "27" (CorelDRAW 2026) | "auto"
    size_preset: str = "auto",
    vectorize_graphics: bool = True,
    upscale_images: bool = False,
    upscale_model: str = DEFAULT_UPSCAYL_MODEL,
    speed_mode: str = "fast",  # "fast" (flash, 3-4 turns ~1-2 min) | "precise" (pro)
) -> dict[str, Any]:
    req_id = f"req_{time.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    req_dir = COREL_STUDIO_DIR / req_id
    input_dir = req_dir / "input"
    output_dir = req_dir / "output"
    input_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    saved_inputs: list[dict[str, Any]] = []
    for idx, (orig_name, raw_bytes) in enumerate(uploaded_files):
        ext = Path(orig_name or "imagen.png").suffix.lower()
        if ext not in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}:
            ext = ".png"
        safe_fname = f"input_{idx + 1:02d}{ext}"
        fpath = input_dir / safe_fname
        fpath.write_bytes(raw_bytes)
        saved_inputs.append(
            {
                "filename": safe_fname,
                "originalName": orig_name or safe_fname,
                "path": str(fpath),
                "url": f"/api/corel-studio/requests/{req_id}/input/{safe_fname}",
            }
        )

    dest_map = {
        "coreldraw_new": f"Crear un documento NUEVO editable en CorelDRAW (corel_version='{corel_version}')",
        "coreldraw_active": f"Trabajar sobre el documento ACTIVO abierto en CorelDRAW (corel_version='{corel_version}')",
        "layers_png": "Exportar capas RGBA transparentes + manifest.json + preview.png en la carpeta output/",
    }
    dest_desc = dest_map.get(destination, dest_map["coreldraw_new"])

    files_block = ""
    if saved_inputs:
        lines = [f"- `{item['path']}` ({item['originalName']})" for item in saved_inputs]
        files_block = "\n\n**Imágenes adjuntas por el usuario (míralas primero con `read_file`):**\n" + "\n".join(lines)

    toolbox_note = (
        f"Lee `{GPU_TOOLBOX_DOC}` para usar las IAs locales en GPU con `{GPU_PYTHON_EXE}`"
        if GPU_PYTHON_EXE.exists()
        else "Usa las herramientas locales instaladas en el entorno virtual del proyecto"
    )

    vector_block = (
        "\n\n**Vectorización para cambio de color en CorelDRAW (ACTIVADA):**\n"
        "- Para capas gráficas/planas (logos, marcos, adornos, íconos, cintas planas o siluetas), "
        "vectorízalas a SVG por colores con `D:\\programacionprueba\\edicionprueba\\venv\\Scripts\\python.exe -m backend.color_vector_tools vectorize <capa.png> <capa.svg> --max-colors 6` "
        "(con `Set-Location D:\\programacionprueba\\edicionprueba`) e impórtalas con `CorelDesigner.import_svg(..., ungroup=True)` "
        "para que el usuario pueda cambiar cada color en 1 clic directamente dentro de CorelDRAW."
        if vectorize_graphics
        else ""
    )

    upscale_block = (
        "\n\n**Super-Resolución IA Upscayl Vulkan GPU (ACTIVADA):**\n"
        f"- Antes de desglosar una imagen borrosa/baja resolución (< 1600 px) O para mejorar las capas PNG recortadas y el fondo limpio antes de CorelDRAW, "
        f"escala con Upscayl Vulkan en la RTX 3060 usando: "
        f"`Set-Location D:\\programacionprueba\\edicionprueba; D:\\programacionprueba\\edicionprueba\\venv\\Scripts\\python.exe -m backend.upscayl_engine upscale <entrada.png> <salida_hd.png> --model {upscale_model} --scale 2` "
        "(usa `--scale 4` si la imagen es menor a 900 px; soporta PNG con transparencia RGBA nativamente)."
        if upscale_images
        else ""
    )

    is_fast = speed_mode != "precise"
    model_tier = "flash" if is_fast else "pro"
    bg_quality_rule = (
        "**REGLA OBLIGATORIA DE CALIDAD DEL FONDO (CERO MANCHAS GRISES DE LAMA):**\n"
        "- Después de ejecutar `backend.ai_helpers pipeline`, **SIEMPRE revisa `manifest.json` (`needs_generative_bg`) e inspecciona `01_fondo_limpio.png` con `read_file`**.\n"
        "- **PROHIBIDO** llevar a CorelDRAW un fondo borroso, con manchas grises de LaMa o con restos/accesorios flotando del sujeto recortado.\n"
        "- Si `needs_generative_bg` es `true` O si `01_fondo_limpio.png` tiene cualquier mancha/borrosidad/silueta:\n"
        "  1. Invoca al subagente `image-generator` (`TypeName=\"image-generator\"`, `Role=\"Background Reconstructor\"`) pasándole `_clean_notext.png` (o la imagen original) para generar el **fondo limpio 100% fotorrealista** eliminando por completo los sujetos recortados y TODOS los textos, continuando de forma natural el escenario exacto detrás (bosque, tronco, luces, cielo, textura, etc.) con el mismo encuadre e iluminación.\n"
        f"  2. Fusiona ese fondo limpio en el hueco exacto con: `{GPU_PYTHON_EXE} -m backend.ai_helpers blend-bg \"{output_dir}\\_clean_notext.png\" \"<ruta_fondo_generado>\" \"{output_dir}\\_union_mask.png\" \"{output_dir}\\01_fondo_limpio.png\"` (si el fondo generado completo se ve aún más limpio y alineado, redimensiónalo a `W×H` y guárdalo como `01_fondo_limpio.png`).\n"
        "  3. Vuelve a verificar `01_fondo_limpio.png` con `read_file` para confirmar que quedó impecable antes de armar CorelDRAW.\n\n"
        "**REGLA OBLIGATORIA DE BORDES NÍTIDOS EN RECORTES (CERO MORDIDAS NI HALOS):**\n"
        "- Pasa **SIEMPRE** una `box: [x1, y1, x2, y2]` ajustada + puntos positivos (`1`) y negativos (`0`) en bordes cercanos dentro de `_plan.json` para que `backend.ai_helpers` active **Crop-First High-Res SAM 2.1 + Filtro Guiado RGB 3-canales + Decontaminación de halos**.\n"
        "- Inspecciona los recortes clave antes de llevarlos a CorelDRAW; prohibido entregar bordes mordidos, serruchados o con halo de color del fondo.\n\n"
    )
    speed_rules = (
        "**MODO RÁPIDO OBLIGATORIO (PRESUPUESTO ESTRICTO: MÁXIMO 5 TURNOS · ~1–2 MINUTOS):**\n"
        "- PROHIBIDO inspeccionar código fuente de librerías, listar 100 fuentes de Windows o generar tiras comparativas de fuentes.\n"
        "- PROHIBIDO recortar hojitas, puntitos o adornos minúsculos: separa SOLO las **3 a 6 capas principales realmente útiles** (fondo limpio + sujeto/elementos clave + textos editables).\n"
        "- Usa **1 SOLO comando `backend.ai_helpers pipeline`** para correr LaMa + SAM 2.1 + `_union_mask.png` en un único arranque de PyTorch (~15–25s).\n"
        "- Usa tipografías estándar instaladas en Windows según el estilo (ej. `Palatino Linotype` / `Georgia` / `Garamond` para serif, `Montserrat` / `Arial Black` / `Impact` para sans/comercial).\n\n"
        + bg_quality_rule
        + "**FLUJO EXACTO:**\n"
        f"1. **TURNO 1 (en paralelo):** `read_file` de la imagen adjunta + 1 comando sin PyTorch: `Set-Location D:\\programacionprueba\\edicionprueba; {GPU_PYTHON_EXE} -m backend.ai_helpers grid <img_in> \"{output_dir}\\_grid.jpg\"; {GPU_PYTHON_EXE} -m backend.ai_helpers ocr <img_in>`.\n"
        f"2. **TURNO 2 (1 solo proceso GPU):** Mira `_grid.jpg` con `read_file`, escribe `_plan.json` (`text_boxes` + máximo 3–5 `objects` principales) y ejecuta `{GPU_PYTHON_EXE} -m backend.ai_helpers pipeline <img_in> \"{output_dir}\" --plan-json \"{output_dir}\\_plan.json\"`.\n"
        "3. **TURNO 3 (Control de calidad del fondo):** Si `manifest.json` marca `needs_generative_bg: true` (el borrador quedó en `_lama_draft_bg.png` y aún NO existe `01_fondo_limpio.png`) O si ves cualquier mancha borrosa, lanza `image-generator` con `_clean_notext.png` y genera `01_fondo_limpio.png` limpio y fotorrealista (usa `blend-bg` o el fondo generado redimensionado a `W×H` si quedó aún más nítido). Verifícalo con `read_file`.\n"
        f"4. **TURNO FINAL (CorelDRAW + cierre en 1 solo script con `BypassSandbox: true`):** Ejecuta 1 script Python usando `CorelDesigner(corel_version='{corel_version}')` de `D:\\programacionprueba\\edicionprueba\\backend\\corel_studio.py` que importe `01_fondo_limpio.png` limpio, las capas de `manifest.json` (`import_image` / `import_svg`), cree todos los textos artísticos editables (`add_text`), guarde `preview.png`, borre temporales (`_grid.jpg`, `_plan.json`, `_clean_notext.png`, `_union_mask.png`, `_lama_draft_bg.png`) y escriba `result.txt` en `{output_dir}`."
        if is_fast
        else (
            "**Instrucciones de orquestación (Modo Máxima Precisión):**\n"
            + bg_quality_rule
            + f"1. Lee `{GPU_TOOLBOX_DOC}` y las imágenes adjuntas con `read_file` en tu primer turno.\n"
            f"2. NUNCA uses `python` a secas ni inspecciones código fuente de `layerd`/`sam2`. Usa `{GPU_PYTHON_EXE}` con `Set-Location D:\\programacionprueba\\edicionprueba` y `backend.ai_helpers` (`grid`, `ocr`, `pipeline`, `blend-bg`).\n"
            "3. Para vectorizar gráficos/adornos planos a curvas editables por color en CorelDRAW, usa `D:\\programacionprueba\\edicionprueba\\venv\\Scripts\\python.exe -m backend.color_vector_tools vectorize`.\n"
            f"4. Si el destino es CorelDRAW, usa `CorelDesigner(corel_version='{corel_version}')` de `D:\\programacionprueba\\edicionprueba\\backend\\corel_studio.py` con `BypassSandbox: true`.\n"
            f"5. OBLIGATORIO al terminar — guarda en `{output_dir}`: `result.txt`, `preview.png` y las capas generadas (borrando archivos temporales `_grid.jpg`, `_plan.json`, `_clean_notext.png`, `_union_mask.png`)."
        )
    )

    prompt = (
        "El usuario envió este pedido desde **Letreros Pro — Estudio IA + CorelDRAW**.\n\n"
        f"**Pedido del usuario:**\n{message.strip()}\n\n"
        f"**Destino elegido:** {dest_desc}\n"
        f"**Tamaño / medidas físicas:** {size_preset}\n"
        f"**Carpeta de salida para la web:** `{output_dir}`"
        f"{vector_block}"
        f"{upscale_block}"
        f"{files_block}\n\n"
        f"{speed_rules}"
    )

    project_id = os.environ.get("ANTIGRAVITY_PROJECT_ID", "").strip()
    title_clean = " ".join(message.strip().split())[:48] or "Nuevo pedido CorelDRAW"
    rpc_body: dict[str, Any] = {
        "title": f"Corel IA: {title_clean}",
        "model": model_tier,
        "tags": ["letreros-pro", "coreldraw", "design-studio"],
        "prompt": [{"text": prompt}],
    }
    if project_id:
        rpc_body["projectId"] = project_id

    data = _call_antigravity_rpc("CreateConversation", rpc_body)
    conv = data.get("conversation", {})
    conv_id = conv.get("id", "")
    run_state = conv.get("state", {}).get("runState", "RUN_STATE_RUNNING")

    record = {
        "requestId": req_id,
        "createdAt": time.time(),
        "createdLabel": time.strftime("%H:%M:%S"),
        "message": message.strip(),
        "destination": destination,
        "corelVersion": corel_version,
        "sizePreset": size_preset,
        "vectorizeGraphics": bool(vectorize_graphics),
        "upscaleImages": bool(upscale_images),
        "upscaleModel": upscale_model or DEFAULT_UPSCAYL_MODEL,
        "speedMode": "fast" if is_fast else "precise",
        "conversationId": conv_id,
        "runState": run_state,
        "summary": "",
        "inputs": saved_inputs,
        "outputDir": str(output_dir),
    }
    (req_dir / "request.json").write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    return hydrate_studio_request(req_dir)


def _inspect_transcript_progress(conv_id: str) -> dict[str, Any]:
    """Read live progress from the Antigravity conversation transcript (never fails)."""
    info: dict[str, Any] = {
        "has_running_task": False,
        "waiting_approval": False,
        "recently_active": False,
        "live_step": "",
        "final_agent_text": "",
        "agent_finished": False,
    }
    if not conv_id:
        return info
    brain_root = Path.home() / ".gemini" / "antigravity" / "brain"
    tpath = brain_root / conv_id / ".system_generated" / "logs" / "transcript.jsonl"
    if not tpath.exists():
        return info
    try:
        mtime_age = time.time() - tpath.stat().st_mtime
        info["recently_active"] = mtime_age < 90.0

        lines = [ln for ln in tpath.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
        running_tasks: set[str] = set()
        last_tool_summary = ""
        last_planner_content = ""
        last_planner_had_tools = False
        waiting = False

        for ln in lines:
            try:
                obj = json.loads(ln)
            except Exception:
                continue
            stype = obj.get("type", "")
            status = obj.get("status", "")
            content = str(obj.get("content") or "")

            if status in ("WAITING", "PENDING", "AWAITING_APPROVAL"):
                waiting = True
            else:
                waiting = False

            if stype == "GENERIC" and status == "RUNNING":
                m_idx = f"task-{obj.get('step_index')}"
                running_tasks.add(m_idx)
            elif stype == "SYSTEM_MESSAGE":
                for tid in list(running_tasks):
                    if f"/{tid}" in content and ("finished with result" in content or "was canceled" in content):
                        running_tasks.discard(tid)
            elif stype == "PLANNER_RESPONSE":
                tcalls = obj.get("tool_calls") or []
                last_planner_had_tools = len(tcalls) > 0
                if tcalls:
                    for tc in tcalls:
                        args = tc.get("args") or {}
                        tsum = str(args.get("toolSummary") or "").strip().strip('"')
                        if tsum:
                            last_tool_summary = tsum
                if content.strip():
                    last_planner_content = content.strip()

        info["has_running_task"] = len(running_tasks) > 0
        info["waiting_approval"] = waiting
        info["live_step"] = last_tool_summary or (last_planner_content[:180] if last_planner_content else "")
        if not running_tasks and not waiting and not last_planner_had_tools and last_planner_content:
            info["agent_finished"] = True
            info["final_agent_text"] = last_planner_content
    except Exception:
        pass
    return info


def hydrate_studio_request(req_dir: Path, refresh_live: bool = True) -> dict[str, Any]:
    meta_path = req_dir / "request.json"
    record = json.loads(meta_path.read_text(encoding="utf-8"))
    req_id = record["requestId"]

    output_dir = req_dir / "output"
    outputs: list[dict[str, Any]] = []
    preview_url: str | None = None
    result_text: str | None = None

    if output_dir.exists():
        rt = output_dir / "result.txt"
        if rt.exists():
            try:
                result_text = rt.read_text(encoding="utf-8", errors="replace").strip()
            except Exception:
                pass

        for p in sorted(output_dir.rglob("*")):
            if not p.is_file() or p.name == "result.txt" or p.name.startswith("_"):
                continue
            rel = p.relative_to(output_dir).as_posix()
            st_stat = p.stat()
            mtime_v = int(st_stat.st_mtime)
            url = f"/api/corel-studio/requests/{req_id}/output/{rel}?v={mtime_v}"
            is_img = p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}
            if p.name.lower() == "preview.png":
                preview_url = url
            outputs.append(
                {
                    "name": rel,
                    "isImage": is_img,
                    "sizeKb": round(st_stat.st_size / 1024, 1),
                    "url": url,
                }
            )

    # Always refresh live state until output/result.txt exists (because Antigravity
    # momentarily reports RUN_STATE_IDLE while waiting on background GPU tasks!)
    if refresh_live and record.get("conversationId") and not result_text:
        try:
            res = _call_antigravity_rpc("GetConversation", {"conversationId": record["conversationId"]}, timeout=6)
            conv = res.get("conversation", res)
            st = conv.get("state", {})
            record["runState"] = st.get("runState", record.get("runState", "RUN_STATE_RUNNING"))
            if st.get("summary"):
                record["summary"] = st["summary"]
            meta_path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    prog = _inspect_transcript_progress(record.get("conversationId", ""))

    # Compute accurate user-facing status
    if result_text:
        studio_status = "completed"
    elif prog["waiting_approval"]:
        studio_status = "waiting_approval"
    elif (
        record.get("runState") == "RUN_STATE_RUNNING"
        or prog["has_running_task"]
        or (prog["recently_active"] and not prog["agent_finished"])
    ):
        studio_status = "running"
    elif prog["agent_finished"] or record.get("runState") == "RUN_STATE_IDLE":
        studio_status = "completed"
        if not result_text and prog["final_agent_text"]:
            result_text = prog["final_agent_text"]
    else:
        studio_status = "running"

    record["studioStatus"] = studio_status
    record["liveStep"] = prog["live_step"]
    record["previewUrl"] = preview_url
    record["resultText"] = result_text
    record["outputs"] = outputs
    record["hasZip"] = len(outputs) > 0
    return record


def list_studio_requests(limit: int = 30) -> list[dict[str, Any]]:
    if not COREL_STUDIO_DIR.exists():
        return []
    dirs = sorted(
        [d for d in COREL_STUDIO_DIR.iterdir() if d.is_dir() and (d / "request.json").exists()],
        key=lambda d: d.stat().st_mtime,
        reverse=True,
    )[:limit]
    items = [hydrate_studio_request(d, refresh_live=True) for d in dirs]
    items.reverse()
    return items


def build_request_zip(req_id: str) -> bytes | None:
    req_dir = COREL_STUDIO_DIR / req_id
    out_dir = req_dir / "output"
    if not out_dir.exists():
        return None
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(out_dir.rglob("*")):
            if p.is_file() and not p.name.startswith("_"):
                zf.write(p, arcname=p.relative_to(out_dir).as_posix())
    return buf.getvalue()

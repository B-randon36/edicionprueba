"""
Motor local de Super-Resolución IA basado en Upscayl (`upscayl-ncnn` + Vulkan GPU).
Corre directamente en la GPU local (ej. NVIDIA RTX 3060 12 GB) usando ~1-2 GB de VRAM
solo durante el escalado (0 MB en reposo) y libera toda la memoria al terminar.

Uso CLI:
  python -m backend.upscayl_engine status
  python -m backend.upscayl_engine setup
  python -m backend.upscayl_engine upscale entrada.jpg salida.png --model ultrasharp-4x --scale 4
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image

BACKEND_DIR = Path(__file__).resolve().parent
UPSCAYL_DIR = BACKEND_DIR / "upscayl"
UPSCAYL_MODELS_DIR = UPSCAYL_DIR / "models"

UPSCAYL_BIN_RELEASE_URL = (
    "https://github.com/upscayl/upscayl-ncnn/releases/download/"
    "20251207-174704/upscayl-bin-20251207-174704-windows.zip"
)
UPSCAYL_MODELS_RAW_BASE = (
    "https://raw.githubusercontent.com/upscayl/upscayl/main/resources/models"
)

UPSCAYL_MODELS: List[Dict[str, str]] = [
    {
        "id": "upscayl-standard-4x",
        "nombre": "Estándar (Fotos y Afiches)",
        "descripcion": "Equilibrado para fotos de WhatsApp, flyers y gigantografías.",
    },
    {
        "id": "ultrasharp-4x",
        "nombre": "UltraSharp (Letreros y Productos)",
        "descripcion": "Máxima nitidez en bordes, cajas, textos y productos de imprenta.",
    },
    {
        "id": "digital-art-4x",
        "nombre": "Arte Digital / Logos / Flyers",
        "descripcion": "Limpia bloques JPEG en ilustraciones, dibujos y colores planos.",
    },
    {
        "id": "remacri-4x",
        "nombre": "Remacri (Texturas Naturales)",
        "descripcion": "Realza piel, madera y telas con aspecto fotográfico natural.",
    },
    {
        "id": "upscayl-lite-4x",
        "nombre": "Rápido (Lite)",
        "descripcion": "Escalado ultrarrápido ideal para pruebas o imágenes muy grandes.",
    },
]

DEFAULT_UPSCAYL_MODEL = "upscayl-standard-4x"


def find_upscayl_binary() -> Optional[Path]:
    """Busca `upscayl-bin.exe` dentro de `backend/upscayl/` (raíz o subcarpetas del zip)."""
    if not UPSCAYL_DIR.exists():
        return None
    direct = UPSCAYL_DIR / "upscayl-bin.exe"
    if direct.is_file():
        return direct
    for candidate in UPSCAYL_DIR.rglob("upscayl-bin.exe"):
        if candidate.is_file():
            return candidate
    return None


def list_installed_models() -> List[Dict[str, Any]]:
    """Lista todos los modelos del catálogo indicando cuáles están descargados."""
    result: List[Dict[str, Any]] = []
    for item in UPSCAYL_MODELS:
        mid = item["id"]
        installed = (
            (UPSCAYL_MODELS_DIR / f"{mid}.param").is_file()
            and (UPSCAYL_MODELS_DIR / f"{mid}.bin").is_file()
        )
        result.append({**item, "instalado": installed})
    return result


def get_upscayl_status() -> Dict[str, Any]:
    """Devuelve estado del motor Upscayl NCNN Vulkan y modelos disponibles."""
    bin_path = find_upscayl_binary()
    models = list_installed_models()
    installed_ids = [m["id"] for m in models if m["instalado"]]
    ready = bool(bin_path and installed_ids)
    return {
        "disponible": ready,
        "motor": "Upscayl NCNN (Vulkan GPU)" if ready else "Real-ESRGAN ONNX (CPU respaldo)",
        "binario": str(bin_path) if bin_path else "",
        "carpeta_modelos": str(UPSCAYL_MODELS_DIR),
        "modelos": models,
        "modelos_instalados": installed_ids,
        "modelo_default": DEFAULT_UPSCAYL_MODEL
        if DEFAULT_UPSCAYL_MODEL in installed_ids
        else (installed_ids[0] if installed_ids else DEFAULT_UPSCAYL_MODEL),
    }


def _resolve_model(model_id: Optional[str]) -> Optional[str]:
    installed = [m["id"] for m in list_installed_models() if m["instalado"]]
    if not installed:
        return None
    if model_id and model_id in installed:
        return model_id
    if DEFAULT_UPSCAYL_MODEL in installed:
        return DEFAULT_UPSCAYL_MODEL
    return installed[0]


def upscale_file_upscayl(
    input_path: str | Path,
    output_path: str | Path,
    *,
    scale: int = 4,
    model: str = DEFAULT_UPSCAYL_MODEL,
    tile_size: int = 0,
    max_edge: int = 8192,
    timeout_sec: int = 180,
) -> Dict[str, Any]:
    """
    Escala o restaura una imagen en disco usando `upscayl-bin.exe` sobre Vulkan GPU.
    Preserva transparencia RGBA (PNG) y controla tamaño final máximo (`max_edge`).
    """
    bin_path = find_upscayl_binary()
    resolved_model = _resolve_model(model)
    if not bin_path or not resolved_model:
        raise RuntimeError(
            "Upscayl NCNN no está instalado aún. Ejecuta: "
            "python -m backend.upscayl_engine setup"
        )

    src = Path(input_path).resolve()
    dst = Path(output_path).resolve()
    dst.parent.mkdir(parents=True, exist_ok=True)

    with Image.open(src) as im_in:
        orig_w, orig_h = im_in.size
        has_alpha = im_in.mode in ("RGBA", "LA") or ("transparency" in im_in.info)

    factor = scale if scale in (1, 2, 4) else 4
    target_w = orig_w * factor
    target_h = orig_h * factor
    if max(target_w, target_h) > max_edge:
        ratio = max_edge / float(max(orig_w, orig_h))
        target_w = max(1, int(round(orig_w * ratio)))
        target_h = max(1, int(round(orig_h * ratio)))

    with tempfile.TemporaryDirectory(prefix="upscayl_") as tmp:
        tmp_dir = Path(tmp)
        work_in = tmp_dir / "in.png"
        work_out = tmp_dir / "out.png"

        # Evitar explosión de tamaño intermedio en imágenes ya gigantes (>2400px en entrada)
        max_in_side = 2400
        with Image.open(src) as im_work:
            im_conv = im_work.convert("RGBA" if has_alpha else "RGB")
            if max(im_conv.size) > max_in_side:
                s_pre = max_in_side / float(max(im_conv.size))
                im_conv = im_conv.resize(
                    (max(16, int(round(im_conv.width * s_pre))), max(16, int(round(im_conv.height * s_pre)))),
                    Image.Resampling.LANCZOS,
                )
            im_conv.save(work_in, format="PNG")

        cmd = [
            str(bin_path),
            "-i",
            str(work_in),
            "-o",
            str(work_out),
            "-m",
            str(UPSCAYL_MODELS_DIR),
            "-n",
            resolved_model,
            "-s",
            "4",
            "-f",
            "png",
        ]
        if tile_size > 0:
            cmd.extend(["-t", str(int(tile_size))])

        proc = subprocess.run(
            cmd,
            cwd=str(bin_path.parent),
            capture_output=True,
            text=True,
            timeout=timeout_sec,
        )
        if proc.returncode != 0 or not work_out.is_file():
            err_tail = ((proc.stderr or "") + "\n" + (proc.stdout or "")).strip()[-400:]
            raise RuntimeError(f"upscayl-bin falló (código {proc.returncode}): {err_tail}")

        with Image.open(work_out) as im_out:
            im_final = im_out.convert("RGBA" if has_alpha else "RGB")
            if im_final.size != (target_w, target_h):
                im_final = im_final.resize((target_w, target_h), Image.Resampling.LANCZOS)
            im_final.save(dst, format="PNG", dpi=(300, 300))

    return {
        "ok": True,
        "engine": "upscayl-ncnn",
        "model": resolved_model,
        "scale": factor,
        "input_size": [orig_w, orig_h],
        "output_size": [target_w, target_h],
        "output": str(dst),
    }


def upscale_pil_upscayl(
    img: Image.Image,
    *,
    scale: int = 2,
    model: str = DEFAULT_UPSCAYL_MODEL,
    max_edge: int = 8192,
    tile_size: int = 0,
) -> Optional[Image.Image]:
    """
    Escala/restaura un objeto PIL.Image con Upscayl Vulkan GPU.
    Devuelve `None` si Upscayl no está instalado o falla, permitiendo fallback seguro a ONNX CPU.
    """
    if not find_upscayl_binary() or not _resolve_model(model):
        return None

    has_alpha = img.mode in ("RGBA", "LA") or ("transparency" in img.info)
    try:
        with tempfile.TemporaryDirectory(prefix="upscayl_pil_") as tmp:
            tmp_dir = Path(tmp)
            in_p = tmp_dir / "src.png"
            out_p = tmp_dir / "dst.png"
            img.convert("RGBA" if has_alpha else "RGB").save(in_p, format="PNG")
            upscale_file_upscayl(
                in_p,
                out_p,
                scale=scale,
                model=model,
                max_edge=max_edge,
                tile_size=tile_size,
            )
            with Image.open(out_p) as res:
                return res.copy()
    except Exception:
        return None


def setup_upscayl(models: Optional[List[str]] = None) -> Dict[str, Any]:
    """Descarga el binario oficial `upscayl-ncnn` para Windows y los modelos seleccionados."""
    UPSCAYL_DIR.mkdir(parents=True, exist_ok=True)
    UPSCAYL_MODELS_DIR.mkdir(parents=True, exist_ok=True)

    if not find_upscayl_binary():
        zip_path = UPSCAYL_DIR / "upscayl-bin-win.zip"
        urllib.request.urlretrieve(UPSCAYL_BIN_RELEASE_URL, zip_path)
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(UPSCAYL_DIR)
        zip_path.unlink(missing_ok=True)

    target_models = models or [m["id"] for m in UPSCAYL_MODELS]
    for mid in target_models:
        for ext in ("param", "bin"):
            dst = UPSCAYL_MODELS_DIR / f"{mid}.{ext}"
            if not dst.is_file():
                url = f"{UPSCAYL_MODELS_RAW_BASE}/{mid}.{ext}"
                urllib.request.urlretrieve(url, dst)

    return get_upscayl_status()


def main() -> None:
    parser = argparse.ArgumentParser(description="Motor local Upscayl NCNN (Vulkan GPU) para Letreros Pro.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status")
    p_setup = sub.add_parser("setup")
    p_setup.add_argument("--models", nargs="*", default=None)

    p_up = sub.add_parser("upscale")
    p_up.add_argument("input")
    p_up.add_argument("output")
    p_up.add_argument("--model", default=DEFAULT_UPSCAYL_MODEL)
    p_up.add_argument("--scale", type=int, default=4, choices=[1, 2, 4])
    p_up.add_argument("--max-edge", type=int, default=8192)
    p_up.add_argument("--tile", type=int, default=0)

    args = parser.parse_args()
    if args.cmd == "status":
        print(json.dumps(get_upscayl_status(), indent=2, ensure_ascii=False))
    elif args.cmd == "setup":
        print(json.dumps(setup_upscayl(args.models), indent=2, ensure_ascii=False))
    elif args.cmd == "upscale":
        print(
            json.dumps(
                upscale_file_upscayl(
                    args.input,
                    args.output,
                    scale=args.scale,
                    model=args.model,
                    max_edge=args.max_edge,
                    tile_size=args.tile,
                ),
                indent=2,
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    main()

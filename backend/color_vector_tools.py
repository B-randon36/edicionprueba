"""
Herramientas de Recoloreado Inteligente y Vectorización por Colores para CorelDRAW.

1. recolor_layer_rgba:
   Cambia el color de una capa PNG RGBA (fondos con brillos, cintas metálicas, banners, objetos)
   a cualquier color HEX objetivo conservando luces, sombras, textura metálica y canal alfa.
2. shift_color_range_rgba:
   Reemplazo selectivo de un rango de color (ej. cambiar solo el dorado a azul sin tocar el negro).
3. vectorize_layer_to_svg:
   Vectoriza gráficos/logos/adornos planos a curvas Bezier reales en SVG agrupadas por color
   (eliminando el fondo transparente) para que en CorelDRAW se cambie el color en 1 clic.

Uso CLI:
  python -m backend.color_vector_tools recolor <in.png> <out.png> --hex "#1D4ED8" [--strength 1.0]
  python -m backend.color_vector_tools replace-color <in.png> <out.png> --from "#D4AF37" --to "#1D4ED8" [--tolerance 30]
  python -m backend.color_vector_tools vectorize <in.png> <out.svg> [--max-colors 6]
"""

from __future__ import annotations

import argparse
import colorsys
import io
import json
import math
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from html import escape
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image


def parse_hex(hex_color: str) -> tuple[int, int, int]:
    s = (hex_color or "#000000").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) != 6:
        raise ValueError(f"Color HEX inválido: {hex_color!r}")
    return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)


def _normalize_hex(color_str: str) -> str:
    c = (color_str or "#000000").strip()
    if c.startswith("#") and len(c) == 7:
        return c.upper()
    if c.startswith("#") and len(c) == 4:
        return ("#" + "".join(ch * 2 for ch in c[1:])).upper()
    m = re.match(r"rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)", c, re.I)
    if m:
        return "#{:02X}{:02X}{:02X}".format(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return "#000000"


def _load_rgba(img_or_path: Image.Image | str | Path) -> Image.Image:
    if isinstance(img_or_path, Image.Image):
        return img_or_path.convert("RGBA")
    return Image.open(Path(img_or_path)).convert("RGBA")


def recolor_layer_rgba(
    img_or_path: Image.Image | str | Path,
    target_hex: str,
    *,
    strength: float = 1.0,
    saturation_scale: float = 1.0,
    preserve_neutrals: bool = True,
) -> Image.Image:
    """
    Recolorea una capa RGBA hacia `target_hex` preservando brillos especulares (blancos),
    sombras profundas (negros), textura metálica y transparencia original.
    Soporta tanto colores vivos (azul, rosa, rojo, verde) como tonos neutros/plateados.
    """
    rgba = _load_rgba(img_or_path)
    arr = np.array(rgba, dtype=np.uint8)
    rgb = arr[:, :, :3]
    alpha = arr[:, :, 3]

    tr, tg, tb = parse_hex(target_hex)
    th, ts, tv = colorsys.rgb_to_hsv(tr / 255.0, tg / 255.0, tb / 255.0)

    # OpenCV HSV: H in [0..179], S in [0..255], V in [0..255]
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV).astype(np.float32)
    h_src = hsv[:, :, 0]
    s_src = hsv[:, :, 1] / 255.0
    v_src = hsv[:, :, 2] / 255.0

    strength = float(np.clip(strength, 0.0, 1.0))

    # Peso de coloración: si preserve_neutrals=True, los blancos puros (baja S y alta V)
    # y negros profundos (baja V) conservan su aspecto natural sin ensuciarse.
    if preserve_neutrals:
        chroma_weight = np.clip((s_src - 0.04) / 0.16, 0.0, 1.0)
        dark_weight = np.clip((v_src - 0.05) / 0.14, 0.0, 1.0)
        # También permitir teñir tonos medios neutros si la imagen completa es gris/plateada
        if float(np.percentile(s_src[alpha > 20], 90)) < 0.12 if np.any(alpha > 20) else False:
            # Imagen casi en escala de grises: teñir tonos medios preservando blancos y negros
            highlight_guard = np.clip((0.97 - v_src) / 0.18, 0.0, 1.0)
            pixel_w = dark_weight * highlight_guard * strength
            s_target_map = np.clip(ts * saturation_scale * (0.45 + 0.55 * highlight_guard), 0.0, 1.0)
        else:
            pixel_w = chroma_weight * dark_weight * strength
            if ts < 0.08:
                # Objetivo plateado/gris/negro: desaturar limpio conservando brillos metálicos
                s_target_map = s_src * (ts / 0.08) * 0.25
            else:
                # Escalar saturación suavemente preservando variación metálica original
                s_ref = max(0.25, float(np.percentile(s_src[alpha > 20], 85))) if np.any(alpha > 20) else 0.7
                s_norm = np.clip(s_src / s_ref, 0.0, 1.25)
                s_target_map = np.clip(s_norm * ts * saturation_scale, 0.0, 1.0)
    else:
        pixel_w = np.full_like(s_src, strength)
        s_target_map = np.clip(s_src * (ts / max(0.15, float(np.mean(s_src)))) * saturation_scale, 0.0, 1.0)

    # Mezcla de tono circular hacia th (0..179)
    h_tgt_cv = th * 180.0
    h_new = np.where(pixel_w > 0.01, h_tgt_cv, h_src)
    s_new = s_src * (1.0 - pixel_w) + s_target_map * pixel_w

    # Ajuste suave de brillo cuando el color destino es significativamente más oscuro/claro
    # (ej. dorado claro -> azul marino o plateado brillante), manteniendo siempre reflejos
    lum_shift = np.clip(0.72 + 0.28 * tv, 0.72, 1.08)
    v_new = np.clip(v_src * (1.0 - 0.35 * pixel_w + 0.35 * pixel_w * lum_shift), 0.0, 1.0)

    hsv_out = np.stack(
        [
            np.clip(h_new, 0.0, 179.0),
            np.clip(s_new * 255.0, 0.0, 255.0),
            np.clip(v_new * 255.0, 0.0, 255.0),
        ],
        axis=2,
    ).astype(np.uint8)

    rgb_out = cv2.cvtColor(hsv_out, cv2.COLOR_HSV2RGB)
    out = np.dstack([rgb_out, alpha])
    return Image.fromarray(out, mode="RGBA")


def shift_color_range_rgba(
    img_or_path: Image.Image | str | Path,
    source_hex: str,
    target_hex: str,
    *,
    hue_tolerance_deg: float = 34.0,
    min_saturation: float = 0.14,
    strength: float = 1.0,
) -> Image.Image:
    """
    Reemplaza SOLO los píxeles cercanos a `source_hex` por `target_hex`,
    dejando intactos el resto de colores, sombras negras, brillos blancos y transparencia.
    Ej: cambiar solo el cordón/franja dorada de un birrete negro a azul rey.
    """
    rgba = _load_rgba(img_or_path)
    arr = np.array(rgba, dtype=np.uint8)
    rgb = arr[:, :, :3]
    alpha = arr[:, :, 3]

    sr, sg, sb = parse_hex(source_hex)
    tr, tg, tb = parse_hex(target_hex)
    sh, ss, _ = colorsys.rgb_to_hsv(sr / 255.0, sg / 255.0, sb / 255.0)
    th, ts, tv = colorsys.rgb_to_hsv(tr / 255.0, tg / 255.0, tb / 255.0)

    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV).astype(np.float32)
    h_deg = hsv[:, :, 0] * 2.0  # 0..358
    s_src = hsv[:, :, 1] / 255.0
    v_src = hsv[:, :, 2] / 255.0

    sh_deg = sh * 360.0
    diff = np.abs(h_deg - sh_deg)
    hue_dist = np.minimum(diff, 360.0 - diff)

    tol = max(6.0, float(hue_tolerance_deg))
    # Transición suave coseno dentro de la tolerancia
    hue_w = np.where(
        hue_dist <= tol,
        0.5 * (1.0 + np.cos(np.pi * hue_dist / tol)),
        0.0,
    )
    sat_w = np.clip((s_src - min_saturation * 0.6) / max(0.05, min_saturation * 0.8), 0.0, 1.0)
    val_w = np.clip((v_src - 0.08) / 0.15, 0.0, 1.0)
    mask_w = np.clip(hue_w * sat_w * val_w * float(np.clip(strength, 0.0, 1.0)), 0.0, 1.0)

    # Recoloreado completo y mezcla suave por máscara
    recolored = np.array(recolor_layer_rgba(rgba, target_hex, strength=1.0), dtype=np.float32)[:, :, :3]
    blended_rgb = (rgb.astype(np.float32) * (1.0 - mask_w[:, :, None]) + recolored * mask_w[:, :, None])
    out = np.dstack([np.clip(blended_rgb, 0, 255).astype(np.uint8), alpha])
    return Image.fromarray(out, mode="RGBA")


def _pick_unused_key_color(rgb_arr: np.ndarray) -> tuple[int, int, int]:
    """Elige un color chroma-key garantizado lejos de los píxeles visibles de la imagen."""
    candidates = [
        (255, 0, 255),
        (0, 255, 0),
        (0, 255, 255),
        (255, 0, 128),
        (128, 255, 0),
    ]
    flat = rgb_arr.reshape(-1, 3)
    step = max(1, len(flat) // 4000)
    sample = flat[::step].astype(np.int32)
    if sample.size == 0:
        return candidates[0]
    best_c = candidates[0]
    best_min_dist = -1.0
    for c in candidates:
        dists = np.linalg.norm(sample - np.array(c, dtype=np.int32), axis=1)
        min_d = float(np.min(dists))
        if min_d > best_min_dist:
            best_min_dist = min_d
            best_c = c
    return best_c


def vectorize_layer_to_svg(
    img_or_path: Image.Image | str | Path,
    output_svg_path: str | Path,
    *,
    max_colors: int = 6,
    width_mm: float | None = None,
    height_mm: float | None = None,
    filter_speckle: int = 6,
) -> dict[str, Any]:
    """
    Convierte una capa RGBA gráfica (logo, cinta plana, marco, ícono, adorno) en un SVG
    de curvas Bezier reales agrupadas por color (`<g id="Color_...">`), eliminando las áreas
    transparentes para importar directo en CorelDRAW con colores editables en 1 clic.
    """
    import vtracer

    rgba = _load_rgba(img_or_path)
    w, h = rgba.size
    arr = np.array(rgba, dtype=np.uint8)
    alpha = arr[:, :, 3]
    visible_rgb = arr[:, :, :3]

    # Componer sobre color chroma-key ausente en la imagen para que vtracer trace solo lo opaco
    key_rgb = _pick_unused_key_color(visible_rgb[alpha > 40] if np.any(alpha > 40) else visible_rgb)
    key_hex = "#{:02X}{:02X}{:02X}".format(*key_rgb)

    bg = np.zeros((h, w, 3), dtype=np.uint8)
    bg[:, :] = key_rgb
    a_f = (alpha.astype(np.float32) / 255.0)[:, :, None]
    comp = np.where(alpha[:, :, None] >= 96, visible_rgb, bg).astype(np.uint8)

    # Suavizado suave que respeta bordes para curvas Bezier más limpias
    bgr = cv2.cvtColor(comp, cv2.COLOR_RGB2BGR)
    bgr_smooth = cv2.bilateralFilter(bgr, d=5, sigmaColor=22, sigmaSpace=22)
    # Restaurar key_rgb exacto en zonas transparentes
    rgb_smooth = cv2.cvtColor(bgr_smooth, cv2.COLOR_BGR2RGB)
    rgb_smooth[alpha < 96] = key_rgb

    buf = io.BytesIO()
    Image.fromarray(rgb_smooth, mode="RGB").save(buf, format="PNG")
    png_bytes = buf.getvalue()

    cfg = vtracer.Config(
        clustering="color-cluster",
        hierarchical="stacked",
        mode="spline",
        filter_speckle=max(2, int(filter_speckle)),
        color_precision=6,
        layer_difference=18,
        corner_threshold=55,
        length_threshold=4.0,
        max_iterations=10,
        splice_threshold=45,
        path_precision=2,
        max_colors=max(2, min(16, int(max_colors))) + 1,  # +1 para el color chroma-key que luego se descarta
        optimize=1,
    )
    raw_svg = vtracer.convert_bytes(png_bytes, config=cfg, format="png")

    root = ET.fromstring(raw_svg)
    paths_by_color: dict[str, list[str]] = defaultdict(list)

    def _dist_to_key(hex_c: str) -> float:
        r, g, b = parse_hex(hex_c)
        return math.sqrt((r - key_rgb[0]) ** 2 + (g - key_rgb[1]) ** 2 + (b - key_rgb[2]) ** 2)

    for elem in root.iter():
        if elem.tag.split("}")[-1] != "path":
            continue
        d_attr = elem.attrib.get("d", "").strip()
        if not d_attr:
            continue
        fill = _normalize_hex(elem.attrib.get("fill", "#000000"))
        if _dist_to_key(fill) < 42.0:
            continue  # Descartar el fondo chroma-key transparente
        tf = elem.attrib.get("transform", "").strip()
        tf_part = f' transform="{escape(tf)}"' if tf else ""
        paths_by_color[fill].append(f'<path d="{escape(d_attr)}" fill="{fill}"{tf_part} />')

    colors_sorted = sorted(paths_by_color.keys(), key=lambda c: -len(paths_by_color[c]))
    groups_xml: list[str] = []
    layers_summary: list[dict[str, Any]] = []
    for idx, chex in enumerate(colors_sorted, start=1):
        gid = f"Color_{idx}_{chex[1:]}"
        trazos = paths_by_color[chex]
        groups_xml.append(f'  <g id="{gid}">\n    ' + "\n    ".join(trazos) + "\n  </g>")
        layers_summary.append({"id": gid, "hex": chex, "paths": len(trazos)})

    w_attr = f"{width_mm:.2f}mm" if width_mm else f"{w}px"
    h_attr = f"{height_mm:.2f}mm" if height_mm else f"{h}px"
    svg_final = (
        '<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w_attr}" height="{h_attr}" viewBox="0 0 {w} {h}">\n'
        + "\n".join(groups_xml)
        + "\n</svg>\n"
    )

    out_path = Path(output_svg_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg_final, encoding="utf-8")

    return {
        "svg_path": str(out_path.resolve()),
        "width_px": w,
        "height_px": h,
        "key_discarded": key_hex,
        "color_layers": layers_summary,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Recoloreado inteligente y vectorización SVG para CorelDRAW.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_rec = sub.add_parser("recolor", help="Cambiar color principal de una capa PNG RGBA conservando brillos y alfa.")
    p_rec.add_argument("input")
    p_rec.add_argument("output")
    p_rec.add_argument("--hex", required=True, help="Color destino HEX (ej. #1D4ED8)")
    p_rec.add_argument("--strength", type=float, default=1.0)
    p_rec.add_argument("--sat", type=float, default=1.0)

    p_rep = sub.add_parser("replace-color", help="Reemplazar solo un rango de color por otro conservando lo demás.")
    p_rep.add_argument("input")
    p_rep.add_argument("output")
    p_rep.add_argument("--from", dest="src_hex", required=True)
    p_rep.add_argument("--to", dest="dst_hex", required=True)
    p_rep.add_argument("--tolerance", type=float, default=34.0)
    p_rep.add_argument("--strength", type=float, default=1.0)

    p_vec = sub.add_parser("vectorize", help="Vectorizar capa RGBA a SVG editable por colores para CorelDRAW.")
    p_vec.add_argument("input")
    p_vec.add_argument("output")
    p_vec.add_argument("--max-colors", type=int, default=6)
    p_vec.add_argument("--width-mm", type=float, default=None)
    p_vec.add_argument("--height-mm", type=float, default=None)

    args = parser.parse_args()
    if args.cmd == "recolor":
        res_img = recolor_layer_rgba(args.input, args.hex, strength=args.strength, saturation_scale=args.sat)
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        res_img.save(out, format="PNG")
        print(json.dumps({"ok": True, "output": str(out.resolve()), "hex": args.hex}, ensure_ascii=False))
    elif args.cmd == "replace-color":
        res_img = shift_color_range_rgba(
            args.input, args.src_hex, args.dst_hex, hue_tolerance_deg=args.tolerance, strength=args.strength
        )
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        res_img.save(out, format="PNG")
        print(
            json.dumps(
                {"ok": True, "output": str(out.resolve()), "from": args.src_hex, "to": args.dst_hex},
                ensure_ascii=False,
            )
        )
    elif args.cmd == "vectorize":
        info = vectorize_layer_to_svg(
            args.input,
            args.output,
            max_colors=args.max_colors,
            width_mm=args.width_mm,
            height_mm=args.height_mm,
        )
        print(json.dumps({"ok": True, **info}, ensure_ascii=False))


if __name__ == "__main__":
    main()

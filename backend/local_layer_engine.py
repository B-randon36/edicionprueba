"""
Motor 100% Local (Offline en CPU) de Vectorización y Desglose por Capas para CorelDRAW.
No requiere Canva, ni internet, ni consume cuota externa.

Modos disponibles:
1. vectorizar_por_colores:
   Convierte logos, letreros limpios, placas y señalética en curvas vectoriales puras (Bezier)
   agrupadas en capas CorelDRAW por color (<g id="Capa_Color_...">), con medidas exactas en cm.
2. desglosar_textos_objetos_fondo:
   Detecta textos con RapidOCR, borra los textos originales del fondo (inpainting OpenCV),
   opcionalmente separa objetos principales y arma un SVG/PDF con capas editables:
   - Fondo_Limpio
   - Objetos_Recortados
   - Textos_Editables (<text> editables listos para Ctrl+Q en CorelDRAW)
3. svg_a_pdf_bytes:
   Convierte cualquier SVG vectorial con medidas en 'cm' a PDF vectorial de tamaño físico exacto.
"""

import base64
import io
import math
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from html import escape
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
import pymupdf
import vtracer
from PIL import Image

from backend.image_processor import abrir_imagen_corregida, imagen_a_png_bytes, quitar_fondo_pil

_OCR_ENGINE = None


def _get_ocr_engine():
    global _OCR_ENGINE
    if _OCR_ENGINE is None:
        from rapidocr_onnxruntime import RapidOCR
        _OCR_ENGINE = RapidOCR()
    return _OCR_ENGINE


def _fmt_cm(val: float) -> str:
    val = max(1.0, round(float(val), 2))
    return f"{int(val)}cm" if float(val).is_integer() else f"{val:.2f}".rstrip("0").rstrip(".") + "cm"


def _calcular_medidas_cm(
    img_w: int,
    img_h: int,
    ancho_cm: Optional[float] = None,
    alto_cm: Optional[float] = None,
) -> Tuple[float, float]:
    ratio = img_w / float(max(1, img_h))
    if ancho_cm and ancho_cm > 0 and alto_cm and alto_cm > 0:
        return float(ancho_cm), float(alto_cm)
    if ancho_cm and ancho_cm > 0:
        return float(ancho_cm), round(float(ancho_cm) / max(0.05, ratio), 2)
    if alto_cm and alto_cm > 0:
        return round(float(alto_cm) * ratio, 2), float(alto_cm)
    # Por defecto: lado mayor = 100 cm respetando proporción real
    if img_w >= img_h:
        return 100.0, round(100.0 / max(0.05, ratio), 2)
    return round(100.0 * ratio, 2), 100.0


def _normalizar_hex(color_str: str) -> str:
    c = (color_str or "#000000").strip()
    if c.startswith("#") and len(c) == 7:
        return c.upper()
    if c.startswith("#") and len(c) == 4:
        return ("#" + "".join(ch * 2 for ch in c[1:])).upper()
    m = re.match(r"rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)", c, re.I)
    if m:
        return "#{:02X}{:02X}{:02X}".format(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return "#000000"


def _color_hex_desde_rgb(rgb: Tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(
        max(0, min(255, int(rgb[0]))),
        max(0, min(255, int(rgb[1]))),
        max(0, min(255, int(rgb[2]))),
    )


def _preparar_imagen_trabajo(image_bytes: bytes, max_lado: int = 1500) -> Image.Image:
    img = abrir_imagen_corregida(image_bytes)
    if img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGB")
    w, h = img.size
    if max(w, h) > max_lado:
        esc = max_lado / float(max(w, h))
        img = img.resize(
            (max(16, int(round(w * esc))), max(16, int(round(h * esc)))),
            Image.Resampling.LANCZOS,
        )
    return img


def vectorizar_por_colores(
    image_bytes: bytes,
    ancho_cm: Optional[float] = None,
    alto_cm: Optional[float] = None,
    max_colores: int = 6,
    excluir_fondo: bool = False,
) -> Dict[str, Any]:
    """
    Vectoriza una imagen en curvas Bezier reales y agrupa cada color en una capa <g> separada
    lista para CorelDRAW y plotter de corte de vinil.
    """
    max_colores = max(2, min(16, int(max_colores or 6)))
    img = _preparar_imagen_trabajo(image_bytes, max_lado=1400)
    w, h = img.size
    out_w_cm, out_h_cm = _calcular_medidas_cm(w, h, ancho_cm, alto_cm)

    # Detectar color dominante de los bordes para identificar la capa de fondo
    rgb_arr = np.array(img.convert("RGB"))
    bordes = np.concatenate(
        [rgb_arr[0, :, :], rgb_arr[h - 1, :, :], rgb_arr[:, 0, :], rgb_arr[:, w - 1, :]],
        axis=0,
    )
    bg_rgb = tuple(int(round(v)) for v in np.median(bordes, axis=0))

    # Suavizado ligero previo para curvas más limpias en logos y fotos limpias
    bgr_suave = cv2.bilateralFilter(
        cv2.cvtColor(rgb_arr, cv2.COLOR_RGB2BGR), d=5, sigmaColor=24, sigmaSpace=24
    )
    img_suave = Image.fromarray(cv2.cvtColor(bgr_suave, cv2.COLOR_BGR2RGB))
    if img.mode == "RGBA":
        r, g, b = img_suave.split()
        img_suave = Image.merge("RGBA", (r, g, b, img.split()[3]))

    png_bytes = imagen_a_png_bytes(img_suave)

    cfg = vtracer.Config(
        clustering="color-cluster",
        hierarchical="stacked",
        mode="spline",
        filter_speckle=6,
        color_precision=6,
        layer_difference=18,
        corner_threshold=55,
        length_threshold=4.0,
        max_iterations=10,
        splice_threshold=45,
        path_precision=2,
        max_colors=max_colores,
        optimize=1,
    )
    raw_svg = vtracer.convert_bytes(png_bytes, config=cfg, format="png")

    # Agrupar trazos <path> por color HEX en capas limpias para CorelDRAW
    root = ET.fromstring(raw_svg)
    rutas_por_color: Dict[str, List[str]] = defaultdict(list)

    for el in root.iter():
        tag = el.tag.split("}")[-1]
        if tag != "path":
            continue
        d_attr = el.attrib.get("d", "").strip()
        if not d_attr:
            continue
        fill = _normalizar_hex(el.attrib.get("fill", "#000000"))
        transform = el.attrib.get("transform", "").strip()
        t_part = f' transform="{escape(transform)}"' if transform else ""
        rutas_por_color[fill].append(f'<path d="{escape(d_attr)}" fill="{fill}"{t_part} />')

    def _dist_rgb(hex_c: str, ref_rgb: Tuple[int, int, int]) -> float:
        r = int(hex_c[1:3], 16)
        g = int(hex_c[3:5], 16)
        b = int(hex_c[5:7], 16)
        return math.sqrt((r - ref_rgb[0]) ** 2 + (g - ref_rgb[1]) ** 2 + (b - ref_rgb[2]) ** 2)

    # Ordenar colores: primero el más cercano al fondo, luego por cantidad de trazos
    colores_ordenados = sorted(
        rutas_por_color.keys(),
        key=lambda c: (0 if _dist_rgb(c, bg_rgb) < 42 else 1, -len(rutas_por_color[c])),
    )

    color_fondo_detectado = colores_ordenados[0] if colores_ordenados and _dist_rgb(colores_ordenados[0], bg_rgb) < 45 else None

    grupos_xml: List[str] = []
    capas_info: List[Dict[str, Any]] = []
    idx_color = 1

    for color_hex in colores_ordenados:
        trazos = rutas_por_color[color_hex]
        es_fondo = color_hex == color_fondo_detectado
        if es_fondo and excluir_fondo:
            continue
        if es_fondo:
            layer_id = f"Fondo_{color_hex[1:]}"
            etiqueta = f"Fondo ({color_hex})"
        else:
            layer_id = f"Capa_Color_{idx_color}_{color_hex[1:]}"
            etiqueta = f"Color {idx_color} ({color_hex})"
            idx_color += 1

        grupos_xml.append(f'  <g id="{layer_id}">\n    ' + "\n    ".join(trazos) + "\n  </g>")
        capas_info.append(
            {
                "id": layer_id,
                "nombre": etiqueta,
                "color": color_hex,
                "trazos": len(trazos),
                "es_fondo": es_fondo,
            }
        )

    svg_final = (
        '<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{_fmt_cm(out_w_cm)}" height="{_fmt_cm(out_h_cm)}" viewBox="0 0 {w} {h}">\n'
        + "\n".join(grupos_xml)
        + "\n</svg>\n"
    )

    return {
        "modo": "vector_colores",
        "svg": svg_final,
        "ancho_cm": out_w_cm,
        "alto_cm": out_h_cm,
        "ancho_px": w,
        "alto_px": h,
        "capas": capas_info,
        "textos_detectados": [],
    }


def _estimar_color_texto(rgb_arr: np.ndarray, x0: int, y0: int, x1: int, y1: int) -> str:
    """Estima el color real de la letra comparando el interior de la caja contra su borde inmediato."""
    h, w = rgb_arr.shape[:2]
    pad = 8
    ox0, oy0 = max(0, x0 - pad), max(0, y0 - pad)
    ox1, oy1 = min(w, x1 + pad), min(h, y1 + pad)

    exterior = rgb_arr[oy0:oy1, ox0:ox1]
    interior = rgb_arr[max(0, y0) : min(h, y1), max(0, x0) : min(w, x1)]
    if interior.size == 0 or exterior.size == 0:
        return "#FFFFFF"

    # Muestrear borde exterior como fondo local alrededor de la palabra
    anillo = np.concatenate(
        [
            exterior[0, :, :],
            exterior[-1, :, :],
            exterior[:, 0, :],
            exterior[:, -1, :],
        ],
        axis=0,
    )
    bg_local = np.median(anillo, axis=0).astype(np.float32)

    pix_in = interior.reshape(-1, 3).astype(np.float32)
    dists = np.linalg.norm(pix_in - bg_local, axis=1)
    umbral = np.percentile(dists, 75)
    letras = pix_in[dists >= max(25.0, umbral)]
    if len(letras) < 5:
        lum_bg = 0.299 * bg_local[0] + 0.587 * bg_local[1] + 0.114 * bg_local[2]
        return "#FFFFFF" if lum_bg < 135 else "#111111"

    fg = np.median(letras, axis=0)
    return _color_hex_desde_rgb((int(round(fg[0])), int(round(fg[1])), int(round(fg[2]))))


def desglosar_textos_objetos_fondo(
    image_bytes: bytes,
    ancho_cm: Optional[float] = None,
    alto_cm: Optional[float] = None,
    separar_objetos: bool = True,
    textos_editados: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Separa una imagen en 3 capas independientes listas para CorelDRAW (SVG y PDF):
    1. Fondo_Limpio (con los textos originales borrados por inpainting OpenCV).
    2. Objetos_Recortados (gráficos/elementos principales sin texto, opcional).
    3. Textos_Editables (etiquetas <text> reales editables y convertibles a curvas con Ctrl+Q).
    """
    img = _preparar_imagen_trabajo(image_bytes, max_lado=1500)
    rgb_img = img.convert("RGB")
    w, h = rgb_img.size
    out_w_cm, out_h_cm = _calcular_medidas_cm(w, h, ancho_cm, alto_cm)

    rgb_arr = np.array(rgb_img)
    bgr_arr = cv2.cvtColor(rgb_arr, cv2.COLOR_RGB2BGR)

    ocr = _get_ocr_engine()
    ocr_res, _ = ocr(rgb_arr)

    text_mask = np.zeros((h, w), dtype=np.uint8)
    textos_info: List[Dict[str, Any]] = []

    for idx, item in enumerate(ocr_res or []):
        poly, texto, score = item[0], str(item[1] or "").strip(), float(item[2])
        if not texto or score < 0.45:
            continue
        pts = np.array(poly, dtype=np.int32)
        x0 = max(0, int(np.min(pts[:, 0])))
        y0 = max(0, int(np.min(pts[:, 1])))
        x1 = min(w, int(np.max(pts[:, 0])))
        y1 = min(h, int(np.max(pts[:, 1])))
        bw = max(8, x1 - x0)
        bh = max(8, y1 - y0)

        color_txt = _estimar_color_texto(rgb_arr, x0, y0, x1, y1)
        # Marcar máscara del texto para borrarlo limpiamente del fondo
        cv2.fillPoly(text_mask, [pts], 255)

        # Permitir texto/color editado por el usuario si se re-exporta
        if textos_editados and idx < len(textos_editados):
            override = textos_editados[idx]
            texto = str(override.get("texto", texto))
            color_txt = _normalizar_hex(override.get("color", color_txt))

        # Calcular tamaño tipográfico que encaje con el ancho y alto originales
        font_size_h = bh * 0.86
        est_w = max(1.0, len(texto) * font_size_h * 0.56)
        font_size = font_size_h if est_w <= bw * 1.12 else font_size_h * ((bw * 1.05) / est_w)
        font_size = round(max(12.0, font_size), 1)

        cx = round((x0 + x1) / 2.0, 1)
        # Coordenada de línea base exacta (compatible con CorelDRAW sin depender de dominant-baseline)
        cy_base = round((y0 + y1) / 2.0 + font_size * 0.34, 1)

        textos_info.append(
            {
                "id": idx + 1,
                "texto": texto,
                "color": color_txt,
                "x": cx,
                "y": cy_base,
                "font_size": font_size,
                "confianza": round(score, 2),
                "bbox": [x0, y0, x1, y1],
            }
        )

    # Dilatar ligeramente la máscara de texto y limpiar el fondo con Inpainting
    if np.any(text_mask > 0):
        k_dil = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
        mask_dil = cv2.dilate(text_mask, k_dil, iterations=1)
        bgr_sin_texto = cv2.inpaint(bgr_arr, mask_dil, inpaintRadius=7, flags=cv2.INPAINT_TELEA)
    else:
        bgr_sin_texto = bgr_arr.copy()

    pil_sin_texto = Image.fromarray(cv2.cvtColor(bgr_sin_texto, cv2.COLOR_BGR2RGB))

    # Opcional: separar los objetos/gráficos principales en una capa transparente independiente
    objeto_b64 = ""
    fondo_final_pil = pil_sin_texto

    if separar_objetos:
        try:
            recorte_obj = quitar_fondo_pil(pil_sin_texto, modo="ia_alta_precision", tolerancia=30)
            alfa = np.array(recorte_obj.split()[3])
            area_obj = float(np.count_nonzero(alfa > 120)) / float(max(1, w * h))
            # Solo separar capa de objeto si cubre entre 3% y 82% del lienzo (no es todo el fondo)
            if 0.03 <= area_obj <= 0.82:
                objeto_b64 = "data:image/png;base64," + base64.b64encode(
                    imagen_a_png_bytes(recorte_obj)
                ).decode("ascii")
                # Rellenar el hueco del objeto en el fondo limpio
                obj_mask = (alfa > 90).astype(np.uint8) * 255
                k_obj = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
                obj_mask_dil = cv2.dilate(obj_mask, k_obj, iterations=1)
                bgr_fondo_limpio = cv2.inpaint(
                    bgr_sin_texto, obj_mask_dil, inpaintRadius=9, flags=cv2.INPAINT_TELEA
                )
                fondo_final_pil = Image.fromarray(cv2.cvtColor(bgr_fondo_limpio, cv2.COLOR_BGR2RGB))
        except Exception:
            objeto_b64 = ""

    fondo_b64 = "data:image/png;base64," + base64.b64encode(
        imagen_a_png_bytes(fondo_final_pil)
    ).decode("ascii")

    # Armar capas limpias del SVG
    capas_xml: List[str] = []
    capas_xml.append(
        f'  <g id="Fondo_Limpio">\n'
        f'    <image x="0" y="0" width="{w}" height="{h}" preserveAspectRatio="none" href="{fondo_b64}" xlink:href="{fondo_b64}" />\n'
        f'  </g>'
    )

    if objeto_b64:
        capas_xml.append(
            f'  <g id="Objetos_Recortados">\n'
            f'    <image x="0" y="0" width="{w}" height="{h}" preserveAspectRatio="none" href="{objeto_b64}" xlink:href="{objeto_b64}" />\n'
            f'  </g>'
        )
    else:
        capas_xml.append('  <g id="Objetos_Recortados"></g>')

    textos_xml = []
    for t in textos_info:
        if not t["texto"].strip():
            continue
        textos_xml.append(
            f'<text x="{t["x"]}" y="{t["y"]}" fill="{t["color"]}" '
            f'font-family="Arial Black" font-size="{t["font_size"]}" font-weight="bold" '
            f'text-anchor="middle">{escape(t["texto"])}</text>'
        )

    if textos_xml:
        capas_xml.append('  <g id="Textos_Editables">\n    ' + "\n    ".join(textos_xml) + "\n  </g>")
    else:
        capas_xml.append('  <g id="Textos_Editables"></g>')

    svg_final = (
        '<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{_fmt_cm(out_w_cm)}" height="{_fmt_cm(out_h_cm)}" viewBox="0 0 {w} {h}">\n'
        + "\n".join(capas_xml)
        + "\n</svg>\n"
    )

    capas_resumen = [
        {"id": "Fondo_Limpio", "nombre": "Fondo limpio (sin textos)", "color": "#1E293B", "trazos": 1},
    ]
    if objeto_b64:
        capas_resumen.append(
            {"id": "Objetos_Recortados", "nombre": "Objetos / gráficos separados", "color": "#0EA5E9", "trazos": 1}
        )
    capas_resumen.append(
        {
            "id": "Textos_Editables",
            "nombre": f"Textos editables ({len(textos_info)} bloques)",
            "color": "#10B981",
            "trazos": len(textos_info),
        }
    )

    return {
        "modo": "capas_texto_fondo",
        "svg": svg_final,
        "ancho_cm": out_w_cm,
        "alto_cm": out_h_cm,
        "ancho_px": w,
        "alto_px": h,
        "capas": capas_resumen,
        "textos_detectados": textos_info,
        "tiene_objetos": bool(objeto_b64),
    }


def svg_a_pdf_bytes(svg_xml: str) -> bytes:
    """
    Convierte un SVG con dimensiones físicas en 'cm' a un PDF vectorial con exactamente
    la misma medida en cm, compatible con CorelDRAW.
    """
    svg_bytes = svg_xml.encode("utf-8")
    doc = pymupdf.open(stream=svg_bytes, filetype="svg")
    try:
        return doc.convert_to_pdf()
    finally:
        doc.close()

"""
Módulo de procesamiento rápido de imágenes en CPU para imprenta y gigantografías:
- Recorte automático de fondo con rembg.
- Escalado de alta calidad (x2 / x4) con reducción de ruido + enfoque suave (OpenCV + Pillow).
- Conversión a CMYK a 300 DPI (TIFF LZW o JPEG CMYK) lista para CorelDRAW / plotter.
- Extracción de ADN visual (3-4 colores dominantes en HEX y proporción física).
"""

import io
import math
from typing import Dict, Any, List, Tuple, Optional
import numpy as np
import cv2
from PIL import Image, ImageOps, ImageFilter
from backend.config import MODELS_DIR
from backend.upscayl_engine import (
    DEFAULT_UPSCAYL_MODEL,
    get_upscayl_status,
    upscale_pil_upscayl,
)

_REMBG_SESSIONS: Dict[str, Any] = {}
_ESRGAN_SESSION = None
_LAST_UPSCALE_META: Dict[str, str] = {"motor": "Clásico", "modelo": ""}


def obtener_ultimo_motor_upscale() -> Dict[str, str]:
    return dict(_LAST_UPSCALE_META)


def _get_rembg_session(model_name: str = "isnet-general-use"):
    if model_name in _REMBG_SESSIONS:
        return _REMBG_SESSIONS[model_name]
    from rembg import new_session
    for candidato in (model_name, "u2net", "u2netp"):
        try:
            sess = new_session(candidato)
            _REMBG_SESSIONS[model_name] = sess
            return sess
        except Exception:
            continue
    raise RuntimeError("No se pudo cargar ningún modelo de rembg.")


def abrir_imagen_corregida(image_bytes: bytes) -> Image.Image:
    img = Image.open(io.BytesIO(image_bytes))
    img = ImageOps.exif_transpose(img)
    return img


def _limpiar_halo_alfa(rgba: Image.Image, fuerza: int = 32) -> Image.Image:
    """Elimina halos semitransparentes grises/sucios alrededor de los bordes recortados."""
    arr = np.array(rgba.convert("RGBA"), dtype=np.uint8)
    alpha = arr[:, :, 3]

    # Endurecer ligeramente bordes muy tenues según la fuerza (10..80)
    umbral_bajo = max(8, min(65, int(fuerza * 0.75)))
    umbral_alto = max(umbral_bajo + 30, 235)

    alpha_f = alpha.astype(np.float32)
    alpha_norm = np.clip((alpha_f - umbral_bajo) / float(umbral_alto - umbral_bajo), 0.0, 1.0)
    alpha_clean = (alpha_norm * 255.0).astype(np.uint8)

    # Erosión mínima de 1 px solo cuando fuerza > 45 para cortar halos rebeldes
    if fuerza >= 48:
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        alpha_clean = cv2.erode(alpha_clean, kernel, iterations=1)
        alpha_clean = cv2.GaussianBlur(alpha_clean, (3, 3), 0.5)

    arr[:, :, 3] = alpha_clean
    return Image.fromarray(arr, mode="RGBA")


def _quitar_fondo_color_solido(img: Image.Image, tolerancia: int = 32) -> Image.Image:
    """
    Recorte ultra limpio para LOGOS, textos o gráficos sobre fondo uniforme
    (ej. fondo blanco, verde, negro o azul). Detecta el color dominante del borde
    y elimina el fondo conectado con antialiasing suave y sin halos.
    """
    rgba = img.convert("RGBA")
    arr = np.array(rgba)
    h, w = arr.shape[:2]
    rgb = arr[:, :, :3]

    # Muestrear bordes de la imagen (esquinas + franja exterior) para detectar color exacto de fondo
    borde_pixeles = np.concatenate(
        [
            rgb[0, :, :],
            rgb[h - 1, :, :],
            rgb[:, 0, :],
            rgb[:, w - 1, :],
        ],
        axis=0,
    )
    bg_color = np.median(borde_pixeles, axis=0).astype(np.float32)

    # Distancia perceptual en espacio Lab (mucho más preciso que RGB simple)
    rgb_bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    lab = cv2.cvtColor(rgb_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    bg_patch = np.uint8([[bg_color[::-1]]])
    bg_lab = cv2.cvtColor(bg_patch, cv2.COLOR_BGR2LAB)[0, 0].astype(np.float32)

    dist = np.linalg.norm(lab - bg_lab, axis=2)

    # Umbral adaptable (tolerancia 10..80 -> distancia Lab ~12..68)
    t_core = max(8.0, float(tolerancia) * 0.85)
    t_edge = t_core + 14.0

    # Identificar regiones conectadas al borde exterior que coinciden con el fondo
    candidatos_fondo = (dist <= t_edge).astype(np.uint8)
    num_labels, labels = cv2.connectedComponents(candidatos_fondo, connectivity=8)

    etiquetas_borde = set(np.unique(labels[0, :]).tolist())
    etiquetas_borde.update(np.unique(labels[h - 1, :]).tolist())
    etiquetas_borde.update(np.unique(labels[:, 0]).tolist())
    etiquetas_borde.update(np.unique(labels[:, w - 1]).tolist())
    etiquetas_borde.discard(0)

    mascara_conectada = np.isin(labels, list(etiquetas_borde))

    # También limpiar huecos internos muy exactos del mismo color de fondo (ej. centro de una letra O o asa)
    huecos_exactos = dist <= (t_core * 0.72)
    zona_fondo = mascara_conectada | huecos_exactos

    # Alfa suave en la transición entre t_core y t_edge para bordes vectoriales nítidos
    alpha = np.full((h, w), 255, dtype=np.uint8)
    transicion = np.clip((dist - t_core) / max(1.0, (t_edge - t_core)), 0.0, 1.0)
    alpha_suave = (transicion * 255.0).astype(np.uint8)
    alpha[zona_fondo] = alpha_suave[zona_fondo]
    alpha[zona_fondo & (dist <= t_core)] = 0

    # Combinar con alfa original si ya existía transparencia
    alpha_final = np.minimum(arr[:, :, 3], alpha)
    out = arr.copy()
    out[:, :, 3] = alpha_final
    return Image.fromarray(out, mode="RGBA")


def quitar_fondo_pil(
    img: Image.Image,
    modo: str = "ia_alta_precision",
    tolerancia: int = 32,
) -> Image.Image:
    if modo == "logo_color_solido":
        return _quitar_fondo_color_solido(img, tolerancia=tolerancia)

    from rembg import remove
    rgba = img.convert("RGBA")
    session = _get_rembg_session("isnet-general-use")
    try:
        resultado = remove(rgba, session=session, post_process_mask=True)
    except TypeError:
        resultado = remove(rgba, session=session)

    if not isinstance(resultado, Image.Image):
        resultado = Image.open(io.BytesIO(resultado)).convert("RGBA")
    return _limpiar_halo_alfa(resultado, fuerza=tolerancia)


def _get_esrgan_session():
    global _ESRGAN_SESSION
    if _ESRGAN_SESSION is not None:
        return _ESRGAN_SESSION
    onnx_path = MODELS_DIR / "realesr-general-x4v3.onnx"
    if not onnx_path.exists():
        return None
    try:
        import onnxruntime as ort
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = max(2, min(8, (cv2.getNumberOfCPUs() or 4)))
        _ESRGAN_SESSION = ort.InferenceSession(
            str(onnx_path), sess_options=opts, providers=["CPUExecutionProvider"]
        )
        return _ESRGAN_SESSION
    except Exception:
        return None


def _restaurar_claridad_bgr(arr_bgr: np.ndarray, mejorar_contraste: bool = True) -> np.ndarray:
    """
    Limpia artefactos de compresión JPEG de WhatsApp, recupera contraste local (CLAHE suave)
    y define bordes sin crear halos blancos.
    """
    # 1. Limpieza de bloques JPEG conservando bordes
    clean_bgr = cv2.bilateralFilter(arr_bgr, d=5, sigmaColor=28, sigmaSpace=28)

    # 2. Recuperación suave de contraste y nitidez en canal de luminancia (LAB)
    if mejorar_contraste:
        lab = cv2.cvtColor(clean_bgr, cv2.COLOR_BGR2LAB)
        l_ch, a_ch, b_ch = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=1.55, tileGridSize=(8, 8))
        l_clahe = clahe.apply(l_ch)
        # Mezcla 40% CLAHE + 60% original para aspecto natural de imprenta
        l_mix = cv2.addWeighted(l_ch, 0.60, l_clahe, 0.40, 0)
        clean_bgr = cv2.cvtColor(cv2.merge((l_mix, a_ch, b_ch)), cv2.COLOR_LAB2BGR)

    return clean_bgr


def _superres_realesrgan_x4_rgb(arr_rgb: np.ndarray, tile_size: int = 224, pad: int = 16) -> Optional[np.ndarray]:
    """
    Ejecuta Super-Resolución Neuronal 4x (Real-ESRGAN v3 ONNX) por mosaicos con solapamiento
    para máxima calidad en CPU sin costuras y bajo uso de RAM.
    """
    sess = _get_esrgan_session()
    if sess is None:
        return None

    in_name = sess.get_inputs()[0].name
    h, w = arr_rgb.shape[:2]
    scale = 4
    out_img = np.zeros((h * scale, w * scale, 3), dtype=np.uint8)

    tiles_y = math.ceil(h / float(tile_size))
    tiles_x = math.ceil(w / float(tile_size))

    for ty in range(tiles_y):
        for tx in range(tiles_x):
            y0 = ty * tile_size
            x0 = tx * tile_size
            y1 = min(h, y0 + tile_size)
            x1 = min(w, x0 + tile_size)

            py0 = max(0, y0 - pad)
            px0 = max(0, x0 - pad)
            py1 = min(h, y1 + pad)
            px1 = min(w, x1 + pad)

            patch = arr_rgb[py0:py1, px0:px1, :].astype(np.float32) / 255.0
            # Asegurar dimensiones múltiplos de 4 mediante padding reflectivo
            ph, pw = patch.shape[:2]
            rem_h = (4 - (ph % 4)) % 4
            rem_w = (4 - (pw % 4)) % 4
            if rem_h or rem_w:
                patch = np.pad(patch, ((0, rem_h), (0, rem_w), (0, 0)), mode="reflect")

            chw = np.transpose(patch, (2, 0, 1))[np.newaxis, ...]
            pred = sess.run(None, {in_name: chw})[0][0]
            pred_hwc = np.clip(np.transpose(pred, (1, 2, 0)) * 255.0, 0.0, 255.0).astype(np.uint8)

            # Recortar área central sin el padding para ensamblado sin costuras
            off_y = (y0 - py0) * scale
            off_x = (x0 - px0) * scale
            valid_h = (y1 - y0) * scale
            valid_w = (x1 - x0) * scale

            out_img[y0 * scale : y1 * scale, x0 * scale : x1 * scale, :] = pred_hwc[
                off_y : off_y + valid_h, off_x : off_x + valid_w, :
            ]

    return out_img


def mejorar_resolucion_pil(
    img: Image.Image,
    factor: int = 2,
    mejorar_calidad: bool = True,
    modelo_upscayl: str = DEFAULT_UPSCAYL_MODEL,
) -> Image.Image:
    global _LAST_UPSCALE_META
    if factor not in (1, 2, 4):
        factor = 2

    tiene_alfa = img.mode in ("RGBA", "LA") or ("transparency" in img.info)
    if tiene_alfa:
        rgba = img.convert("RGBA")
        rgb = rgba.convert("RGB")
        alpha = rgba.split()[3]
    else:
        rgb = img.convert("RGB")
        alpha = None

    w, h = rgb.size
    upscayl_ready = get_upscayl_status()["disponible"]
    max_edge_final = 8192 if upscayl_ready else 5200
    target_w = w * factor
    target_h = h * factor
    if max(target_w, target_h) > max_edge_final:
        escala_real = max_edge_final / float(max(w, h))
        target_w = max(1, int(round(w * escala_real)))
        target_h = max(1, int(round(h * escala_real)))

    # 1) Motor principal: Upscayl NCNN (Vulkan GPU en RTX 3060) — 20x-40x más rápido y modelos RRDBNet completos
    if upscayl_ready and (factor in (2, 4) or mejorar_calidad):
        upscayl_res = upscale_pil_upscayl(
            img,
            scale=factor,
            model=modelo_upscayl or DEFAULT_UPSCAYL_MODEL,
            max_edge=max_edge_final,
        )
        if upscayl_res is not None:
            _LAST_UPSCALE_META = {
                "motor": "Upscayl NCNN (Vulkan GPU)",
                "modelo": modelo_upscayl or DEFAULT_UPSCAYL_MODEL,
            }
            # Si el usuario activó realce de contraste/definición adicional, aplicamos un toque suave sin ensuciar
            if mejorar_calidad:
                has_a = upscayl_res.mode == "RGBA"
                if has_a:
                    u_rgb = upscayl_res.convert("RGB")
                    u_a = upscayl_res.split()[3]
                else:
                    u_rgb = upscayl_res.convert("RGB")
                    u_a = None
                u_rgb = u_rgb.filter(ImageFilter.UnsharpMask(radius=0.8, percent=70, threshold=3))
                if u_a is not None:
                    r, g, b = u_rgb.split()
                    return Image.merge("RGBA", (r, g, b, u_a))
                return u_rgb
            return upscayl_res

    arr_rgb = np.array(rgb)

    # 2) Caso x1 sin Upscayl: Restaurar nitidez, contraste y limpiar ruido de WhatsApp sin cambiar tamaño
    if factor == 1 or (target_w, target_h) == (w, h):
        _LAST_UPSCALE_META = {"motor": "Filtro Limpieza HD (CPU)", "modelo": "clahe-bilateral"}
        if mejorar_calidad:
            bgr = cv2.cvtColor(arr_rgb, cv2.COLOR_RGB2BGR)
            bgr_clean = _restaurar_claridad_bgr(bgr, mejorar_contraste=True)
            out_rgb = Image.fromarray(cv2.cvtColor(bgr_clean, cv2.COLOR_BGR2RGB))
            out_rgb = out_rgb.filter(ImageFilter.UnsharpMask(radius=1.3, percent=125, threshold=3))
        else:
            out_rgb = rgb
        if alpha is not None:
            r, g, b = out_rgb.split()
            return Image.merge("RGBA", (r, g, b, alpha))
        return out_rgb

    # 3) Respaldo CPU: Real-ESRGAN ONNX
    max_in_esrgan = 1300
    work_rgb = arr_rgb
    if max(w, h) > max_in_esrgan:
        s_pre = max_in_esrgan / float(max(w, h))
        work_rgb = cv2.resize(
            arr_rgb,
            (max(16, int(round(w * s_pre))), max(16, int(round(h * s_pre)))),
            interpolation=cv2.INTER_AREA,
        )

    sr_x4 = _superres_realesrgan_x4_rgb(work_rgb) if mejorar_calidad else None

    if sr_x4 is not None:
        _LAST_UPSCALE_META = {"motor": "Real-ESRGAN ONNX (CPU)", "modelo": "realesr-general-x4v3"}
        pil_sr = Image.fromarray(sr_x4)
        if pil_sr.size != (target_w, target_h):
            upscaled_rgb = pil_sr.resize((target_w, target_h), Image.Resampling.LANCZOS)
        else:
            upscaled_rgb = pil_sr
        if mejorar_calidad:
            bgr_up = cv2.cvtColor(np.array(upscaled_rgb), cv2.COLOR_RGB2BGR)
            bgr_up = _restaurar_claridad_bgr(bgr_up, mejorar_contraste=True)
            upscaled_rgb = Image.fromarray(cv2.cvtColor(bgr_up, cv2.COLOR_BGR2RGB))
            upscaled_rgb = upscaled_rgb.filter(
                ImageFilter.UnsharpMask(radius=1.1, percent=110, threshold=3)
            )
    else:
        _LAST_UPSCALE_META = {"motor": "Escalado Bicúbico (CPU)", "modelo": "bicubic"}
        arr_bgr = cv2.cvtColor(arr_rgb, cv2.COLOR_RGB2BGR)
        clean_bgr = _restaurar_claridad_bgr(arr_bgr, mejorar_contraste=mejorar_calidad)
        upscaled_bgr = cv2.resize(clean_bgr, (target_w, target_h), interpolation=cv2.INTER_CUBIC)
        upscaled_rgb = Image.fromarray(cv2.cvtColor(upscaled_bgr, cv2.COLOR_BGR2RGB))
        upscaled_rgb = upscaled_rgb.filter(
            ImageFilter.UnsharpMask(radius=1.5, percent=135, threshold=3)
        )

    if alpha is not None:
        alpha_up = alpha.resize((target_w, target_h), Image.Resampling.LANCZOS)
        alpha_up = alpha_up.filter(ImageFilter.GaussianBlur(radius=0.45))
        r, g, b = upscaled_rgb.split()
        return Image.merge("RGBA", (r, g, b, alpha_up))

    return upscaled_rgb


def imagen_a_png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True, dpi=(300, 300))
    return buf.getvalue()


def convertir_a_cmyk_bytes(img: Image.Image, formato: str = "TIFF") -> Tuple[bytes, str, str]:
    # Si tiene transparencia, componer sobre blanco puro para que no salga negro en CMYK
    if img.mode in ("RGBA", "LA") or ("transparency" in img.info):
        rgba = img.convert("RGBA")
        fondo_blanco = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        compuesta = Image.alpha_composite(fondo_blanco, rgba).convert("RGB")
    else:
        compuesta = img.convert("RGB")

    cmyk_img = compuesta.convert("CMYK")
    buf = io.BytesIO()
    fmt_upper = (formato or "TIFF").upper()
    if fmt_upper in ("JPG", "JPEG"):
        cmyk_img.save(buf, format="JPEG", quality=95, subsampling=0, dpi=(300, 300))
        return buf.getvalue(), "image/jpeg", "jpg"
    else:
        cmyk_img.save(buf, format="TIFF", compression="tiff_lzw", dpi=(300, 300))
        return buf.getvalue(), "image/tiff", "tif"


def _luminancia(rgb: Tuple[int, int, int]) -> float:
    r, g, b = rgb
    return 0.299 * r + 0.587 * g + 0.114 * b


def _rgb_to_hex(rgb: Tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(
        max(0, min(255, int(rgb[0]))),
        max(0, min(255, int(rgb[1]))),
        max(0, min(255, int(rgb[2]))),
    )


def _distancia_color(c1: Tuple[int, int, int], c2: Tuple[int, int, int]) -> float:
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(c1, c2)))


def extraer_adn_imagen(image_bytes: bytes) -> Dict[str, Any]:
    img = abrir_imagen_corregida(image_bytes)
    w, h = img.size
    ratio = round(w / float(max(1, h)), 2)

    if ratio >= 2.2:
        etiqueta_prop = f"{ratio}:1 (Horizontal Panorámico)"
        sugerencia_cm = {"ancho_cm": 300, "alto_cm": 100}
    elif ratio >= 1.25:
        etiqueta_prop = f"{ratio}:1 (Horizontal Estándar)"
        sugerencia_cm = {"ancho_cm": 60, "alto_cm": 40}
    elif ratio >= 0.82:
        etiqueta_prop = f"{ratio}:1 (Cuadrado)"
        sugerencia_cm = {"ancho_cm": 60, "alto_cm": 60}
    else:
        etiqueta_prop = f"1:{round(h / float(max(1, w)), 2)} (Vertical)"
        sugerencia_cm = {"ancho_cm": 50, "alto_cm": 80}

    # Reducir a miniatura para extracción instantánea de colores dominantes con K-Means
    rgba = img.convert("RGBA")
    rgba.thumbnail((180, 180), Image.Resampling.BILINEAR)
    arr = np.array(rgba).reshape(-1, 4)
    # Ignorar píxeles transparentes
    opacos = arr[arr[:, 3] > 40][:, :3]
    if len(opacos) < 16:
        opacos = np.array([[17, 17, 17], [255, 255, 255], [212, 175, 55]], dtype=np.uint8)

    muestras = np.float32(opacos)
    k = min(6, len(muestras))
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 25, 1.0)
    _, labels, centers = cv2.kmeans(
        muestras, k, None, criteria, 3, cv2.KMEANS_PP_CENTERS
    )
    counts = np.bincount(labels.flatten(), minlength=k)
    orden = np.argsort(-counts)

    colores_rgb: List[Tuple[int, int, int]] = []
    for idx in orden:
        c = tuple(int(round(v)) for v in centers[idx])
        if all(_distancia_color(c, prev) > 32.0 for prev in colores_rgb):
            colores_rgb.append(c)
        if len(colores_rgb) == 4:
            break

    if not colores_rgb:
        colores_rgb = [(17, 17, 17), (255, 255, 255), (212, 175, 55)]

    fondo_rgb = colores_rgb[0]
    lum_fondo = _luminancia(fondo_rgb)

    # Elegir color de texto con mayor contraste frente al fondo
    if len(colores_rgb) >= 2:
        candidatos_texto = sorted(
            colores_rgb[1:],
            key=lambda c: abs(_luminancia(c) - lum_fondo),
            reverse=True,
        )
        texto_rgb = candidatos_texto[0]
        if abs(_luminancia(texto_rgb) - lum_fondo) < 75:
            texto_rgb = (255, 255, 255) if lum_fondo < 135 else (17, 17, 17)
    else:
        texto_rgb = (255, 255, 255) if lum_fondo < 135 else (17, 17, 17)

    # Elegir color de acento distinto del fondo y del texto
    restantes = [
        c for c in colores_rgb[1:]
        if _distancia_color(c, texto_rgb) > 28 and _distancia_color(c, fondo_rgb) > 35
    ]
    if restantes:
        acento_rgb = restantes[0]
    else:
        acento_rgb = (212, 175, 55) if lum_fondo < 135 else (29, 78, 216)

    paleta_hex = [_rgb_to_hex(c) for c in colores_rgb]
    for extra in (_rgb_to_hex(texto_rgb), _rgb_to_hex(acento_rgb)):
        if extra not in paleta_hex and len(paleta_hex) < 4:
            paleta_hex.append(extra)

    return {
        "ancho_px": w,
        "alto_px": h,
        "proporcion": etiqueta_prop,
        "proporcion_corta": f"{ratio}:1",
        "sugerencia_cm": sugerencia_cm,
        "colores_dominantes": paleta_hex[:4],
        "color_fondo": _rgb_to_hex(fondo_rgb),
        "color_texto": _rgb_to_hex(texto_rgb),
        "color_acento": _rgb_to_hex(acento_rgb),
    }

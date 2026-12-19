"""
Generador vectorial SVG con precisión física en centímetros (cm) para CorelDRAW.
Cumple estrictamente:
- width y height en 'cm' coherentes con viewBox (1 cm = 10 unidades en escala 1:1).
- Capas <g id="...">: Fondo, Decoracion, Texto_Principal, Subtitulo, Contacto,
  Logo, Guia_Margen_Eliminar y Guia_Perforaciones (cuando aplique).
- Textos <text> limpios y editables listos para Ctrl+Q en CorelDRAW.
- Imágenes PNG incrustadas en Base64 cuando se incluye logo.
"""

from html import escape
from typing import Dict, Any

ICONOS_SENALETICA: Dict[str, str] = {
    "flecha_derecha": "M15 42 H62 V24 L90 50 L62 76 V58 H15 Z",
    "flecha_izquierda": "M85 42 H38 V24 L10 50 L38 76 V58 H85 Z",
    "flecha_arriba": "M42 85 V38 H24 L50 10 L76 38 H58 V85 Z",
    "salida": "M18 12 H62 V24 H30 V76 H62 V88 H18 Z M46 44 H74 V32 L92 50 L74 68 V56 H46 Z",
    "extintor": "M42 14 H58 V22 H72 V30 H56 V34 C65 36 70 43 70 52 V84 C70 88 67 90 62 90 H38 C33 90 30 88 30 84 V52 C30 43 35 36 44 34 V22 H42 Z M38 52 V66 H62 V52 Z",
    "wifi": "M50 72 A7 7 0 1 0 50 86 A7 7 0 1 0 50 72 Z M28 58 C40 46 60 46 72 58 L65 65 C57 57 43 57 35 65 Z M14 43 C34 23 66 23 86 43 L79 50 C63 34 37 34 21 50 Z",
    "prohibido": "M50 10 A40 40 0 1 0 50 90 A40 40 0 1 0 50 10 Z M50 22 A28 28 0 0 1 73 66 L34 27 A28 28 0 0 1 50 22 Z M27 34 L66 73 A28 28 0 0 1 27 34 Z",
    "whatsapp": "M50 12 A36 36 0 0 0 19 66 L13 88 L36 82 A36 36 0 1 0 50 12 Z M37 33 C39 33 41 33 42 36 L46 44 C47 46 46 48 44 50 L42 52 C45 58 50 62 56 65 L59 62 C61 60 63 60 65 61 L73 65 C75 66 75 69 74 71 C72 76 66 79 60 78 C46 75 31 61 28 46 C27 40 31 34 37 33 Z",
    "banos": "M30 14 A8 8 0 1 0 30 30 A8 8 0 1 0 30 14 Z M20 34 H40 V60 H35 V88 H25 V60 H20 Z M49 12 H53 V88 H49 Z M70 14 A8 8 0 1 0 70 30 A8 8 0 1 0 70 14 Z M62 34 H78 L86 64 H75 V88 H65 V64 H54 Z",
    "riesgo_electrico": "M56 10 L24 54 H48 L40 90 L76 44 H52 Z",
}


def _fit_font_size(text: str, max_width: float, desired_size: float, min_size: float = 16.0) -> float:
    if not text:
        return desired_size
    approx_char_w = desired_size * 0.58
    est_w = len(text) * approx_char_w
    if est_w <= max_width or est_w <= 0:
        return round(desired_size, 1)
    scaled = desired_size * (max_width / est_w)
    return round(max(min_size, scaled), 1)


def _render_cara(
    offset_x: float,
    vw: float,
    vh: float,
    params: Dict[str, Any],
    lado_soporte: str,
    etiqueta_cara: str = "",
) -> Dict[str, list]:
    layers = {
        "Fondo": [],
        "Decoracion": [],
        "Texto_Principal": [],
        "Subtitulo": [],
        "Contacto": [],
        "Logo": [],
        "Guia_Margen_Eliminar": [],
        "Guia_Perforaciones": [],
    }

    apartado = params.get("apartado", "fachadas")
    variacion = params.get("variacion", "centrado")
    bg = params.get("color_fondo", "#111111")
    fg = params.get("color_texto", "#FFFFFF")
    accent = params.get("color_acento", "#D4AF37")
    font = escape(params.get("tipografia", "Montserrat"))
    titulo = escape((params.get("titulo") or "TU NEGOCIO").strip())
    subtitulo = escape((params.get("subtitulo") or "").strip())
    contacto = escape((params.get("contacto") or "").strip())
    margen_cm = float(params.get("margen_cm", 5.0))
    margen = max(10.0, margen_cm * 10.0)
    marco_tipo = params.get("marco", "simple")
    incluir_guias = bool(params.get("incluir_guias", True))
    perforaciones = bool(params.get("guia_perforaciones", False))
    logo_b64 = params.get("logo_base64") or ""
    logo_pos = params.get("logo_posicion", "izquierda")
    icono_id = params.get("icono_senaletica", "ninguno")
    iniciales = escape((params.get("iniciales") or "LP").strip()[:4])
    contenedor_logo = params.get("contenedor_logo", "circulo")

    # 1. Fondo
    layers["Fondo"].append(
        f'<rect x="{offset_x:.1f}" y="0" width="{vw:.1f}" height="{vh:.1f}" fill="{bg}" />'
    )

    # Ajuste de zona útil por soporte metálico en letreros tipo bandera
    pad_left = margen
    pad_right = margen
    if apartado == "bandera":
        soporte_w = max(35.0, min(80.0, vw * 0.08))
        if lado_soporte == "izquierda":
            layers["Decoracion"].append(
                f'<rect x="{offset_x:.1f}" y="0" width="{soporte_w:.1f}" height="{vh:.1f}" fill="{accent}" fill-opacity="0.25" />'
            )
            if incluir_guias:
                layers["Guia_Margen_Eliminar"].append(
                    f'<line x1="{offset_x + soporte_w:.1f}" y1="0" x2="{offset_x + soporte_w:.1f}" y2="{vh:.1f}" stroke="#FF00FF" stroke-width="3" stroke-dasharray="12,8" />'
                )
            pad_left = max(margen, soporte_w + 25.0)
        else:
            layers["Decoracion"].append(
                f'<rect x="{offset_x + vw - soporte_w:.1f}" y="0" width="{soporte_w:.1f}" height="{vh:.1f}" fill="{accent}" fill-opacity="0.25" />'
            )
            if incluir_guias:
                layers["Guia_Margen_Eliminar"].append(
                    f'<line x1="{offset_x + vw - soporte_w:.1f}" y1="0" x2="{offset_x + vw - soporte_w:.1f}" y2="{vh:.1f}" stroke="#FF00FF" stroke-width="3" stroke-dasharray="12,8" />'
                )
            pad_right = max(margen, soporte_w + 25.0)

    safe_x = offset_x + pad_left
    safe_y = margen
    safe_w = max(60.0, vw - pad_left - pad_right)
    safe_h = max(60.0, vh - 2 * margen)
    min_dim = min(vw, vh)

    # 2. Marcos y decoración según variación / apartado
    stroke_w = max(3.0, round(min_dim * 0.012, 1))
    if variacion == "marco" or (apartado == "placas" and marco_tipo != "ninguno"):
        m_in = margen * 0.75
        layers["Decoracion"].append(
            f'<rect x="{offset_x + m_in:.1f}" y="{m_in:.1f}" width="{vw - 2*m_in:.1f}" height="{vh - 2*m_in:.1f}" fill="none" stroke="{accent}" stroke-width="{stroke_w:.1f}" />'
        )
        if marco_tipo == "doble" or variacion == "marco":
            m_in2 = m_in + stroke_w * 2.8
            layers["Decoracion"].append(
                f'<rect x="{offset_x + m_in2:.1f}" y="{m_in2:.1f}" width="{vw - 2*m_in2:.1f}" height="{vh - 2*m_in2:.1f}" fill="none" stroke="{accent}" stroke-width="{max(2.0, stroke_w*0.5):.1f}" />'
            )

    banda_h = 0.0
    if variacion == "banda" and contacto:
        banda_h = max(70.0, vh * 0.20)
        layers["Decoracion"].append(
            f'<rect x="{offset_x:.1f}" y="{vh - banda_h:.1f}" width="{vw:.1f}" height="{banda_h:.1f}" fill="{accent}" />'
        )

    bloque_izq_w = 0.0
    if variacion == "izquierda":
        bloque_izq_w = max(18.0, vw * 0.035)
        layers["Decoracion"].append(
            f'<rect x="{safe_x:.1f}" y="{safe_y:.1f}" width="{bloque_izq_w:.1f}" height="{safe_h - banda_h*0.6:.1f}" fill="{accent}" />'
        )

    # Caso especial: Apartado 5 - Logotipos Minimalistas (Emblema 100% vectorial)
    if apartado == "logotipos":
        cx = offset_x + vw / 2.0
        emblem_r = min(safe_w, safe_h) * 0.27
        cy = safe_y + emblem_r + safe_h * 0.06
        sw = max(4.0, min_dim * 0.016)

        if contenedor_logo == "cuadrado":
            s = emblem_r * 1.75
            layers["Decoracion"].append(
                f'<rect x="{cx - s/2:.1f}" y="{cy - s/2:.1f}" width="{s:.1f}" height="{s:.1f}" rx="{s*0.14:.1f}" fill="none" stroke="{accent}" stroke-width="{sw:.1f}" />'
            )
        elif contenedor_logo == "hexagono":
            pts = []
            import math
            for i in range(6):
                ang = math.radians(60 * i - 30)
                pts.append(f"{cx + emblem_r * math.cos(ang):.1f},{cy + emblem_r * math.sin(ang):.1f}")
            layers["Decoracion"].append(
                f'<polygon points="{" ".join(pts)}" fill="none" stroke="{accent}" stroke-width="{sw:.1f}" />'
            )
        elif contenedor_logo == "escudo":
            r = emblem_r
            d_path = (
                f"M {cx:.1f} {cy - r:.1f} "
                f"L {cx + r*0.88:.1f} {cy - r*0.65:.1f} "
                f"V {cy + r*0.05:.1f} "
                f"C {cx + r*0.88:.1f} {cy + r*0.62:.1f} {cx + r*0.35:.1f} {cy + r*0.92:.1f} {cx:.1f} {cy + r*1.05:.1f} "
                f"C {cx - r*0.35:.1f} {cy + r*0.92:.1f} {cx - r*0.88:.1f} {cy + r*0.62:.1f} {cx - r*0.88:.1f} {cy + r*0.05:.1f} "
                f"V {cy - r*0.65:.1f} Z"
            )
            layers["Decoracion"].append(
                f'<path d="{d_path}" fill="none" stroke="{accent}" stroke-width="{sw:.1f}" />'
            )
        else:
            layers["Decoracion"].append(
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{emblem_r:.1f}" fill="none" stroke="{accent}" stroke-width="{sw:.1f}" />'
            )

        ini_fs = _fit_font_size(iniciales, emblem_r * 1.45, emblem_r * 0.92, 24.0)
        layers["Logo"].append(
            f'<text x="{cx:.1f}" y="{cy + ini_fs*0.35:.1f}" fill="{accent}" font-family="{font}" font-size="{ini_fs:.1f}" font-weight="bold" text-anchor="middle">{iniciales}</text>'
        )

        t_fs = _fit_font_size(titulo, safe_w * 0.9, min_dim * 0.12, 22.0)
        ty = cy + emblem_r + t_fs * 1.25
        layers["Texto_Principal"].append(
            f'<text x="{cx:.1f}" y="{ty:.1f}" fill="{fg}" font-family="{font}" font-size="{t_fs:.1f}" font-weight="bold" text-anchor="middle">{titulo}</text>'
        )
        if subtitulo:
            s_fs = _fit_font_size(subtitulo, safe_w * 0.85, t_fs * 0.48, 16.0)
            layers["Subtitulo"].append(
                f'<text x="{cx:.1f}" y="{ty + s_fs*1.4:.1f}" fill="{accent}" font-family="{font}" font-size="{s_fs:.1f}" font-weight="normal" text-anchor="middle">{subtitulo}</text>'
            )
        if contacto:
            c_fs = _fit_font_size(contacto, safe_w * 0.85, t_fs * 0.38, 14.0)
            cy_c = vh - banda_h * 0.35 if banda_h > 0 else vh - safe_y * 1.2
            c_color = bg if banda_h > 0 else fg
            layers["Contacto"].append(
                f'<text x="{cx:.1f}" y="{cy_c:.1f}" fill="{c_color}" font-family="{font}" font-size="{c_fs:.1f}" font-weight="bold" text-anchor="middle">{contacto}</text>'
            )
    else:
        # Layout general para Fachadas, Bandera, Placas y Señalética
        content_x = safe_x + (bloque_izq_w + 28.0 if bloque_izq_w > 0 else 0.0)
        content_w = safe_w - (bloque_izq_w + 28.0 if bloque_izq_w > 0 else 0.0)
        content_y = safe_y
        content_h = safe_h - (banda_h * 0.85 if banda_h > 0 else 0.0)

        has_visual = bool(logo_b64) or (apartado == "senaletica" and icono_id in ICONOS_SENALETICA)
        if has_visual:
            icon_box = min(content_w * 0.28, content_h * 0.52)
            if logo_pos == "arriba" or vw < vh * 0.95:
                ix = content_x + (content_w - icon_box) / 2.0
                iy = content_y + content_h * 0.04
                content_y = iy + icon_box + content_h * 0.06
                content_h = max(50.0, content_h - icon_box - content_h * 0.1)
            elif logo_pos == "derecha":
                ix = content_x + content_w - icon_box - 10.0
                iy = content_y + (content_h - icon_box) / 2.0
                content_w = max(60.0, content_w - icon_box - 35.0)
            else:
                ix = content_x + 10.0
                iy = content_y + (content_h - icon_box) / 2.0
                content_x += icon_box + 35.0
                content_w = max(60.0, content_w - icon_box - 35.0)

            if logo_b64:
                layers["Logo"].append(
                    f'<image x="{ix:.1f}" y="{iy:.1f}" width="{icon_box:.1f}" height="{icon_box:.1f}" preserveAspectRatio="xMidYMid meet" href="{logo_b64}" xlink:href="{logo_b64}" />'
                )
            elif apartado == "senaletica" and icono_id in ICONOS_SENALETICA:
                scale_i = icon_box / 100.0
                layers["Logo"].append(
                    f'<g transform="translate({ix:.1f},{iy:.1f}) scale({scale_i:.3f})"><path d="{ICONOS_SENALETICA[icono_id]}" fill="{fg}" /></g>'
                )

        align_left = variacion == "izquierda"
        anchor = "start" if align_left else "middle"
        tx = content_x if align_left else content_x + content_w / 2.0

        desired_title = min(content_h * 0.44, min_dim * 0.26)
        t_fs = _fit_font_size(titulo, content_w * 0.95, desired_title, 22.0)
        s_fs = _fit_font_size(subtitulo, content_w * 0.92, t_fs * 0.44, 16.0) if subtitulo else 0.0
        c_fs = _fit_font_size(contacto, safe_w * 0.90, max(20.0, t_fs * 0.36), 14.0) if contacto else 0.0

        center_y = content_y + content_h * 0.46
        if subtitulo:
            title_y = center_y - s_fs * 0.35
        else:
            title_y = center_y + t_fs * 0.32

        layers["Texto_Principal"].append(
            f'<text x="{tx:.1f}" y="{title_y:.1f}" fill="{fg}" font-family="{font}" font-size="{t_fs:.1f}" font-weight="bold" text-anchor="{anchor}">{titulo}</text>'
        )

        if variacion == "centrado":
            line_w = min(content_w * 0.38, 360.0)
            ly = title_y + max(18.0, t_fs * 0.26)
            layers["Decoracion"].append(
                f'<line x1="{tx - line_w/2:.1f}" y1="{ly:.1f}" x2="{tx + line_w/2:.1f}" y2="{ly:.1f}" stroke="{accent}" stroke-width="{max(3.0, stroke_w):.1f}" />'
            )
            sub_y = ly + s_fs * 1.15
        else:
            sub_y = title_y + s_fs * 1.28

        if subtitulo:
            sub_color = fg if apartado == "senaletica" else accent
            layers["Subtitulo"].append(
                f'<text x="{tx:.1f}" y="{sub_y:.1f}" fill="{sub_color}" font-family="{font}" font-size="{s_fs:.1f}" font-weight="bold" text-anchor="{anchor}">{subtitulo}</text>'
            )

        if contacto:
            if banda_h > 0:
                cx_c = offset_x + vw / 2.0
                cy_c = vh - banda_h / 2.0 + c_fs * 0.35
                layers["Contacto"].append(
                    f'<text x="{cx_c:.1f}" y="{cy_c:.1f}" fill="{bg}" font-family="{font}" font-size="{c_fs:.1f}" font-weight="bold" text-anchor="middle">{contacto}</text>'
                )
            else:
                cy_c = safe_y + safe_h - c_fs * 0.25
                layers["Contacto"].append(
                    f'<text x="{tx:.1f}" y="{cy_c:.1f}" fill="{fg}" font-family="{font}" font-size="{c_fs:.1f}" font-weight="bold" text-anchor="{anchor}">{contacto}</text>'
                )

    # 3. Guías de margen para bastidor / ojales / corte
    if incluir_guias:
        layers["Guia_Margen_Eliminar"].append(
            f'<rect x="{offset_x + margen:.1f}" y="{margen:.1f}" width="{max(10.0, vw - 2*margen):.1f}" height="{max(10.0, vh - 2*margen):.1f}" fill="none" stroke="#00FFFF" stroke-width="2" stroke-dasharray="15,10" />'
        )
        if etiqueta_cara:
            layers["Guia_Margen_Eliminar"].append(
                f'<text x="{offset_x + margen + 10:.1f}" y="{max(22.0, margen - 10):.1f}" fill="#00FFFF" font-family="Arial" font-size="20" font-weight="bold">{escape(etiqueta_cara)}</text>'
            )

    # 4. Guías de perforación (Placas: 4 círculos a 2.5 cm = 25 unidades del borde)
    if apartado == "placas" and perforaciones:
        offset_p = 25.0  # 2.5 cm exactos
        radio_p = 4.0    # 0.8 cm diámetro para perno distanciador estándar
        for px, py in [
            (offset_x + offset_p, offset_p),
            (offset_x + vw - offset_p, offset_p),
            (offset_x + offset_p, vh - offset_p),
            (offset_x + vw - offset_p, vh - offset_p),
        ]:
            layers["Guia_Perforaciones"].append(
                f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{radio_p:.1f}" fill="none" stroke="#FF0055" stroke-width="2" />'
            )

    return layers


def generar_svg_coreldraw(params: Dict[str, Any]) -> str:
    ancho_cm = max(5.0, float(params.get("ancho_cm", 300.0)))
    alto_cm = max(5.0, float(params.get("alto_cm", 100.0)))
    escala = params.get("escala", "1:1")
    apartado = params.get("apartado", "fachadas")
    doble_cara = bool(params.get("doble_cara", False)) and apartado == "bandera"
    lado_soporte = params.get("lado_soporte", "izquierda")

    factor_escala = 0.1 if escala == "1:10" else 1.0

    vw_single = ancho_cm * 10.0
    vh = alto_cm * 10.0

    if doble_cara:
        gap_cm = 10.0
        gap_units = gap_cm * 10.0
        total_w_cm = (ancho_cm * 2.0 + gap_cm) * factor_escala
        total_h_cm = alto_cm * factor_escala
        total_vw = vw_single * 2.0 + gap_units

        cara_a = _render_cara(0.0, vw_single, vh, params, lado_soporte, "CARA A")
        lado_opuesto = "derecha" if lado_soporte == "izquierda" else "izquierda"
        cara_b = _render_cara(vw_single + gap_units, vw_single, vh, params, lado_opuesto, "CARA B (ESPEJO SOPORTE)")

        merged = {k: cara_a[k] + cara_b[k] for k in cara_a}
    else:
        total_w_cm = ancho_cm * factor_escala
        total_h_cm = alto_cm * factor_escala
        total_vw = vw_single
        merged = _render_cara(0.0, vw_single, vh, params, lado_soporte)

    def _fmt_cm(val: float) -> str:
        return f"{int(val)}cm" if float(val).is_integer() else f"{val:.2f}".rstrip("0").rstrip(".") + "cm"

    w_attr = _fmt_cm(total_w_cm)
    h_attr = _fmt_cm(total_h_cm)

    orden_capas = [
        "Fondo",
        "Decoracion",
        "Texto_Principal",
        "Subtitulo",
        "Contacto",
        "Logo",
        "Guia_Margen_Eliminar",
        "Guia_Perforaciones",
    ]

    grupos_xml = []
    for layer_id in orden_capas:
        items = merged.get(layer_id, [])
        if layer_id == "Guia_Perforaciones" and not items and apartado != "placas":
            continue
        inner = "\n    ".join(items)
        if inner:
            grupos_xml.append(f'  <g id="{layer_id}">\n    {inner}\n  </g>')
        else:
            grupos_xml.append(f'  <g id="{layer_id}"></g>')

    svg = (
        '<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{w_attr}" height="{h_attr}" viewBox="0 0 {total_vw:.0f} {vh:.0f}">\n'
        + "\n".join(grupos_xml)
        + "\n</svg>\n"
    )
    return svg

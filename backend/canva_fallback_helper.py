r"""
Utilidad local rápida para el Modo Respaldo Sin Créditos de Canva (Canva Free fallback).
Permite recortar objetos, escudos, fotos enmarcadas (rectangulares, circulares o hexagonales) o mascotas
desde la imagen original en alta definición para subirlos como capas independientes movibles en Canva.

Uso recomendado (evita problemas de comillas en PowerShell):
  .\venv\Scripts\python.exe -m backend.canva_fallback_helper "<ruta_origen>" "<carpeta_salida>" --json-file "<ruta_cajas.json>"
"""

import json
import sys
from pathlib import Path
from typing import List, Dict, Any

from PIL import Image, ImageDraw

from backend.image_processor import abrir_imagen_corregida, quitar_fondo_pil, imagen_a_png_bytes


def _aplicar_mascara_geometrica(recorte: Image.Image, tipo_mascara: str) -> Image.Image:
    rgba = recorte.convert("RGBA")
    w, h = rgba.size
    mask = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(mask)
    if tipo_mascara == "hexagono":
        pts = [
            (w * 0.50, 2),
            (w - 2, h * 0.255),
            (w - 2, h * 0.745),
            (w * 0.50, h - 2),
            (2, h * 0.745),
            (2, h * 0.255),
        ]
        draw.polygon(pts, fill=255)
    elif tipo_mascara == "circulo":
        draw.ellipse((2, 2, w - 3, h - 3), fill=255)
    else:
        return rgba
    rgba.putalpha(mask)
    return rgba


def extraer_recortes_capas(
    ruta_origen: Path,
    carpeta_salida: Path,
    cajas: List[Dict[str, Any]],
) -> Dict[str, Any]:
    raw = ruta_origen.read_bytes()
    img = abrir_imagen_corregida(raw)
    w, h = img.size
    carpeta_salida.mkdir(parents=True, exist_ok=True)

    resultados = []
    for idx, item in enumerate(cajas):
        cid = str(item.get("id") or f"objeto_{idx+1}")
        box = item.get("box") or [0, 0, w, h]
        escala_1000 = bool(item.get("escala_1000", False))
        mascara = str(item.get("mascara") or "").lower().strip()
        usar_qf = bool(item.get("quitar_fondo", mascara not in ("rect", "hexagono", "circulo")))
        modo_qf = str(item.get("modo_recorte") or "ia_alta_precision")

        if escala_1000:
            x1 = int(round(float(box[0]) * w / 1000.0))
            y1 = int(round(float(box[1]) * h / 1000.0))
            x2 = int(round(float(box[2]) * w / 1000.0))
            y2 = int(round(float(box[3]) * h / 1000.0))
        else:
            x1, y1, x2, y2 = [int(round(float(v))) for v in box]

        x1 = max(0, min(w - 2, x1))
        y1 = max(0, min(h - 2, y1))
        x2 = max(x1 + 2, min(w, x2))
        y2 = max(y1 + 2, min(h, y2))

        recorte = img.crop((x1, y1, x2, y2))
        if mascara in ("hexagono", "circulo"):
            recorte = _aplicar_mascara_geometrica(recorte, mascara)
        elif mascara == "solido":
            recorte = quitar_fondo_pil(recorte, modo="logo_color_solido", tolerancia=30)
        elif usar_qf and mascara != "rect":
            recorte = quitar_fondo_pil(recorte, modo=modo_qf, tolerancia=30)

        out_path = carpeta_salida / f"{ruta_origen.stem}_capa_{cid}.png"
        out_path.write_bytes(imagen_a_png_bytes(recorte))
        resultados.append(
            {
                "id": cid,
                "path": str(out_path),
                "left": x1,
                "top": y1,
                "width": x2 - x1,
                "height": y2 - y1,
            }
        )

    return {"width": w, "height": h, "capas": resultados}


def extraer_locators_texto(ruta_output_txt: Path) -> List[Dict[str, Any]]:
    primera_linea = ruta_output_txt.read_text(encoding="utf-8").splitlines()[0]
    data = json.loads(primera_linea)
    elems = ((data.get("document") or {}).get("page") or {}).get("elements") or []
    return [
        {"locator_id": e.get("locator_id"), "top": e.get("top"), "left": e.get("left")}
        for e in elems
        if e.get("type") == "text"
    ]


def main() -> None:
    if len(sys.argv) >= 3 and sys.argv[1] == "--extract-texts":
        res = extraer_locators_texto(Path(sys.argv[2]))
        print(json.dumps(res, ensure_ascii=False))
        return
    if len(sys.argv) < 4:
        print(json.dumps({"error": "Uso: python -m backend.canva_fallback_helper <origen> <carpeta> (--json-file <archivo.json> | <json>)"}))
        sys.exit(1)
    ruta_origen = Path(sys.argv[1])
    carpeta_salida = Path(sys.argv[2])
    if sys.argv[3] == "--json-file" and len(sys.argv) >= 5:
        cajas = json.loads(Path(sys.argv[4]).read_text(encoding="utf-8"))
    else:
        cajas = json.loads(sys.argv[3])
    res = extraer_recortes_capas(ruta_origen, carpeta_salida, cajas)
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()

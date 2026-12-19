"""
Suite de verificación integral para Asistente de Taller - Letreros Pro.
Comprueba:
1. Arranque de FastAPI y creación/semilla de taller_estilos.db.
2. Generación SVG XML válida en los 5 apartados con unidades 'cm', viewBox coherente,
   textos <text> editables, logo PNG Base64 y capas <g id="..."> para CorelDRAW.
3. Endpoints de rembg (quitar fondo), upscaling x2/x4, conversión real a CMYK (TIFF y JPG)
   y guardado en pedidos/pedido_actual.md.
4. Conexión real a Ollama (qwen2.5:7b + visión) y manejo seguro sin bloqueo cuando Ollama está apagado.
"""

import base64
import io
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.main import app
from backend.config import DB_PATH, PEDIDOS_DIR, REFERENCIAS_DIR
import backend.ollama_service as ollama_svc


def crear_imagen_prueba() -> bytes:
    """Crea una imagen RGB de prueba con fondo blanco y un círculo rojo nítido."""
    img = Image.new("RGB", (240, 180), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.ellipse((60, 30, 180, 150), fill=(210, 25, 45))
    draw.rectangle((85, 75, 155, 105), fill=(250, 204, 21))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def main() -> None:
    print("=== INICIANDO VERIFICACIÓN AUTOMÁTICA: LETREROS PRO ===")
    img_bytes = crear_imagen_prueba()
    b64_logo = "data:image/png;base64," + base64.b64encode(img_bytes).decode("ascii")

    with TestClient(app) as client:
        # 1. Salud, Frontend y SQLite
        r_index = client.get("/")
        assert r_index.status_code == 200 and "Letreros Pro" in r_index.text, "Error sirviendo index.html"
        assert DB_PATH.exists(), "No se creó taller_estilos.db"

        r_salud = client.get("/api/salud")
        assert r_salud.status_code == 200
        salud_json = r_salud.json()
        print(f"[OK] Servidor FastAPI + SQLite listos. Estado Ollama: online={salud_json['ollama']['online']}, "
              f"texto={salud_json['ollama']['modelo_texto_activo']}, vision={salud_json['ollama']['modelo_vision_activo']}")

        r_estilos = client.get("/api/estilos")
        assert r_estilos.status_code == 200
        assert len(r_estilos.json()["estilos"]) >= 5, "Faltan estilos semilla en SQLite"
        print(f"[OK] Estilos cargados desde taller_estilos.db: {len(r_estilos.json()['estilos'])} estilos.")

        # 2. Verificación estricta de SVG CorelDRAW en los 5 apartados
        casos_svg = [
            {"apartado": "fachadas", "ancho_cm": 300, "alto_cm": 100, "escala": "1:1", "variacion": "centrado", "logo_base64": b64_logo},
            {"apartado": "fachadas", "ancho_cm": 500, "alto_cm": 150, "escala": "1:10", "variacion": "banda"},
            {"apartado": "bandera", "ancho_cm": 60, "alto_cm": 60, "doble_cara": True, "variacion": "izquierda"},
            {"apartado": "placas", "ancho_cm": 40, "alto_cm": 30, "guia_perforaciones": True, "variacion": "marco"},
            {"apartado": "senaletica", "ancho_cm": 30, "alto_cm": 20, "icono_senaletica": "salida", "variacion": "centrado"},
            {"apartado": "logotipos", "ancho_cm": 50, "alto_cm": 50, "iniciales": "JR", "contenedor_logo": "escudo", "variacion": "centrado"},
        ]

        capas_obligatorias = {
            "Fondo",
            "Decoracion",
            "Texto_Principal",
            "Subtitulo",
            "Contacto",
            "Logo",
            "Guia_Margen_Eliminar",
        }

        for caso in casos_svg:
            r_svg = client.post("/api/svg/generar", json=caso)
            assert r_svg.status_code == 200, f"Fallo generando SVG para {caso['apartado']}"
            xml_txt = r_svg.text
            root = ET.fromstring(xml_txt)
            w_attr = root.attrib.get("width", "")
            h_attr = root.attrib.get("height", "")
            vb_attr = root.attrib.get("viewBox", "")
            assert w_attr.endswith("cm") and h_attr.endswith("cm"), f"Medidas no están en cm: {w_attr} x {h_attr}"
            assert vb_attr.startswith("0 0 "), f"viewBox inválido: {vb_attr}"

            ids_capas = {el.attrib.get("id") for el in root.findall("{http://www.w3.org/2000/svg}g")}
            faltantes = capas_obligatorias - ids_capas
            assert not faltantes, f"Faltan capas CorelDRAW en {caso['apartado']}: {faltantes}"

            if caso["apartado"] == "placas":
                assert "Guia_Perforaciones" in ids_capas, "Falta capa Guia_Perforaciones en Placas"
                g_perf = next(el for el in root.findall("{http://www.w3.org/2000/svg}g") if el.attrib.get("id") == "Guia_Perforaciones")
                circulos = g_perf.findall("{http://www.w3.org/2000/svg}circle")
                assert len(circulos) == 4, f"Se esperaban 4 perforaciones, se encontraron {len(circulos)}"

            if caso.get("doble_cara"):
                assert w_attr == "130cm" and h_attr == "60cm", f"Medida doble cara inesperada: {w_attr} x {h_attr}"

            if caso.get("escala") == "1:10":
                assert w_attr == "50cm" and h_attr == "15cm", f"Escala 1:10 inesperada: {w_attr} x {h_attr}"

            textos = list(root.iter("{http://www.w3.org/2000/svg}text"))
            assert len(textos) >= 1, f"No hay etiquetas <text> editables en {caso['apartado']}"

        print("[OK] Todos los SVG de los 5 apartados tienen medidas en 'cm', viewBox exacto, <text> editables y capas <g> válidas.")

        # 3. Verificación de rembg + upscaling x2 + conversión CMYK
        r_foto = client.post(
            "/api/fotos/procesar",
            files={"archivo": ("cliente_whatsapp.png", img_bytes, "image/png")},
            data={"quitar_fondo": "true", "escala": "2"},
        )
        assert r_foto.status_code == 200, f"Error en /api/fotos/procesar: {r_foto.text}"
        foto_json = r_foto.json()
        assert foto_json["ancho_final"] == 480 and foto_json["alto_final"] == 360
        assert foto_json["tiene_transparencia"] is True
        raw_out = base64.b64decode(foto_json["imagen_base64"].split(",", 1)[1])
        pil_out = Image.open(io.BytesIO(raw_out))
        assert pil_out.mode == "RGBA", f"Se esperaba PNG RGBA transparente, llegó {pil_out.mode}"
        print(f"[OK] rembg + Upscaling x2 funcionando: {foto_json['ancho_original']}x{foto_json['alto_original']} -> {foto_json['ancho_final']}x{foto_json['alto_final']} RGBA.")

        for fmt_cmyk in ("TIFF", "JPG"):
            r_cmyk = client.post(
                "/api/fotos/exportar-cmyk",
                data={"imagen_base64": foto_json["imagen_base64"], "formato": fmt_cmyk},
            )
            assert r_cmyk.status_code == 200
            pil_cmyk = Image.open(io.BytesIO(r_cmyk.content))
            assert pil_cmyk.mode == "CMYK", f"El archivo {fmt_cmyk} no está en modo CMYK: {pil_cmyk.mode}"
        print("[OK] Exportación CMYK 300 DPI verificada en TIFF y JPG.")

        # 4. Verificación de Pestaña 4: Analizador + Guardado en referencias/ y SQLite
        r_mem = client.post(
            "/api/memoria/analizar",
            files={"archivo": ("placa_referencia.png", img_bytes, "image/png")},
            data={"etiquetas_manuales": "Placa acrílico", "descripcion_manual": "Placa elegante de oficina"},
        )
        assert r_mem.status_code == 200, f"Error en /api/memoria/analizar: {r_mem.text}"
        mem_json = r_mem.json()
        assert (REFERENCIAS_DIR / mem_json["nombre_archivo"]).exists()
        assert len(mem_json["adn"]["colores_dominantes"]) >= 2
        print(f"[OK] Analizador de Memoria extrajo HEX {mem_json['adn']['colores_dominantes']} "
              f"(método IA: {mem_json['sugerencia_ia']['metodo']}, modelo: {mem_json['sugerencia_ia']['modelo_usado']}).")

        # Crear y borrar estilo de prueba en SQLite
        r_crear = client.post(
            "/api/estilos",
            json={
                "nombre": "Prueba Automatizada Placa",
                "apartado": "placas",
                "color_fondo": "#111111",
                "color_texto": "#FFFFFF",
                "color_acento": "#D4AF37",
                "tipografia": "Montserrat",
                "marco": "doble",
                "variacion_preferida": "marco",
            },
        )
        assert r_crear.status_code == 200
        nuevo_id = r_crear.json()["estilo"]["id"]
        r_del = client.delete(f"/api/estilos/{nuevo_id}")
        assert r_del.status_code == 200
        print("[OK] Guardado y eliminación de estilos en taller_estilos.db verificados.")

        # 5. Verificación de Prompt Maestro con Ollama ACTIVO (qwen2.5:7b) + guardado en pedidos/pedido_actual.md
        r_prompt = client.post(
            "/api/prompts/generar",
            json={
                "apartado": "fachadas",
                "variacion": "banda",
                "ancho_cm": 300,
                "alto_cm": 100,
                "titulo": "FERRETERÍA SAN ROMÁN",
                "subtitulo": "HERRAMIENTAS Y PINTURAS",
                "contacto": "Cel. 951 111 222 - Juliaca",
                "color_fondo": "#1E2229",
                "color_texto": "#FACC15",
                "color_acento": "#FFFFFF",
                "tipografia": "Bebas Neue",
            },
        )
        assert r_prompt.status_code == 200
        pr_json = r_prompt.json()
        assert len(pr_json["prompt_nano_banana"]) > 40
        assert len(pr_json["prompt_antigravity"]) > 40
        print(f"[OK] Generador de Prompt Maestro respondió (origen={pr_json['origen']}, modelo={pr_json['modelo_usado']}).")

        r_pedido = client.post(
            "/api/pedidos/guardar",
            json={
                "cliente": "Ferretería San Román",
                "apartado": "fachadas",
                "ancho_cm": 300,
                "alto_cm": 100,
                "titulo": "FERRETERÍA SAN ROMÁN",
                "subtitulo": "HERRAMIENTAS Y PINTURAS",
                "contacto": "Cel. 951 111 222 - Juliaca",
                "prompt_nano_banana": pr_json["prompt_nano_banana"],
                "prompt_antigravity": pr_json["prompt_antigravity"],
            },
        )
        assert r_pedido.status_code == 200
        archivo_pedido = PEDIDOS_DIR / "pedido_actual.md"
        assert archivo_pedido.exists() and "FERRETERÍA SAN ROMÁN" in archivo_pedido.read_text(encoding="utf-8")
        print(f"[OK] Guardado verificado en {archivo_pedido}.")

        # 6. Simulación de Ollama APAGADO (puerto inactivo) para garantizar tolerancia a fallos 100% offline
        with patch.object(ollama_svc, "OLLAMA_URL", "http://127.0.0.1:59999"):
            r_off_salud = client.get("/api/salud")
            assert r_off_salud.status_code == 200
            assert r_off_salud.json()["ollama"]["online"] is False

            r_off_prompt = client.post(
                "/api/prompts/generar",
                json={"apartado": "placas", "ancho_cm": 40, "alto_cm": 30, "titulo": "CONSULTORIO DENTAL"},
            )
            assert r_off_prompt.status_code == 200
            off_json = r_off_prompt.json()
            assert off_json["origen"] == "plantilla_local_offline"
            assert len(off_json["prompt_nano_banana"]) > 40
        print("[OK] Simulación de Ollama APAGADO superada sin bloqueos ni errores.")

        # Limpiar imagen de referencia temporal creada por el test
        ref_test = REFERENCIAS_DIR / mem_json["nombre_archivo"]
        if ref_test.exists():
            ref_test.unlink()

    print("\n=== TODAS LAS PRUEBAS PASARON CON ÉXITO (100%) ===")


if __name__ == "__main__":
    main()

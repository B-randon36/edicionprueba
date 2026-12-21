import os
from pathlib import Path
try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(*_args, **_kwargs):  # type: ignore[misc]
        return False

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

FRONTEND_DIR = BASE_DIR / "frontend"
MODELS_DIR = BASE_DIR / "backend" / "models"
PEDIDOS_DIR = BASE_DIR / "pedidos"
CANVA_DIR = PEDIDOS_DIR / "canva"
IA_GENERADAS_DIR = PEDIDOS_DIR / "ia_generadas"
COREL_STUDIO_DIR = PEDIDOS_DIR / "corel_studio"
REFERENCIAS_DIR = BASE_DIR / "referencias"
DB_PATH = BASE_DIR / "taller_estilos.db"

MODELS_DIR.mkdir(parents=True, exist_ok=True)
PEDIDOS_DIR.mkdir(parents=True, exist_ok=True)
CANVA_DIR.mkdir(parents=True, exist_ok=True)
IA_GENERADAS_DIR.mkdir(parents=True, exist_ok=True)
COREL_STUDIO_DIR.mkdir(parents=True, exist_ok=True)
REFERENCIAS_DIR.mkdir(parents=True, exist_ok=True)

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
OLLAMA_VISION_MODEL = os.getenv("OLLAMA_VISION_MODEL", "qwen2.5vl:7b")
OLLAMA_VISION_FALLBACK = os.getenv("OLLAMA_VISION_FALLBACK", "qwen2.5vl:3b")

HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "8000"))

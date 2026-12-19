r"""
Subida paralela ultrarrápida de múltiples capas PNG/JPG a URLs de Canva (`create-upload-url`).
Sube hasta 8 archivos simultáneamente usando `curl.exe` en paralelo (~2 seg en vez de 20+ seg).

Uso:
  .\venv\Scripts\python.exe -m backend.canva_parallel_upload --json-file "<lista_uploads.json>"

Formato de <lista_uploads.json>:
  [{"name": "tacho_azul", "file": "D:\\...\\capa.png", "url": "https://www.canva.com/..."}, ...]
Salida JSON:
  {"tacho_azul": "MAHd...", ...}
"""

import concurrent.futures
import json
import subprocess
import sys
from pathlib import Path
from typing import Dict, Any, List


def _subir_uno(item: Dict[str, Any]) -> tuple[str, Any]:
    name = str(item.get("name") or "file")
    fpath = str(item.get("file") or "")
    url = str(item.get("url") or "")
    cmd = [
        "curl.exe",
        "-sS",
        "-X",
        "POST",
        "-H",
        "Content-Type: application/octet-stream",
        "--data-binary",
        f"@{fpath}",
        url,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
    if proc.returncode != 0:
        return name, {"error": proc.stderr.strip() or f"curl exit {proc.returncode}"}
    try:
        parsed = json.loads(proc.stdout.strip())
        return name, parsed.get("mediaId") or parsed
    except Exception:
        return name, {"raw": proc.stdout.strip()}


def subir_lote_paralelo(items: List[Dict[str, Any]]) -> Dict[str, Any]:
    resultados: Dict[str, Any] = {}
    max_workers = min(8, max(1, len(items)))
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as ex:
        futuros = [ex.submit(_subir_uno, it) for it in items]
        for fut in concurrent.futures.as_completed(futuros):
            k, v = fut.result()
            resultados[k] = v
    return resultados


def main() -> None:
    if len(sys.argv) < 3 or sys.argv[1] != "--json-file":
        print(json.dumps({"error": "Uso: python -m backend.canva_parallel_upload --json-file <archivo.json>"}))
        sys.exit(1)
    items = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    res = subir_lote_paralelo(items)
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()

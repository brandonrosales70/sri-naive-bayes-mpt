"""Arranque del Sistema de predicción del nivel de riesgo de incidentes (SRI) con Waitress.
Uso (desde la carpeta raíz del proyecto, con el entorno virtual activo):  python servir.py
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from waitress import serve  # noqa: E402
from erp import create_app  # noqa: E402

if __name__ == "__main__":
    app = create_app()  # lee .env y crea data/runtime si no existe
    host = os.environ.get("SRI_HOST", "127.0.0.1")
    puerto = int(os.environ.get("SRI_PUERTO", 8080))
    print(f"SRI en ejecución: abra http://{'localhost' if host in ('127.0.0.1', '0.0.0.0') else host}:{puerto}/  (Ctrl+C para detener)")
    serve(app, host=host, port=puerto, threads=8)

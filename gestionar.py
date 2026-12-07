"""Comandos de administración del SRI (equivalen a 'flask --app erp ...').
Uso:
  python gestionar.py generar-dominios data/raw/dataset_incidentes_mpt_tarma_ampliado.xlsx
  python gestionar.py crear-usuario jefe.informatica "Jefe de la Oficina de Informática" JEFE
  python gestionar.py crear-usuario tecnico.agt01 "Técnico de soporte AGT-01" TECNICO
"""
import sys
from pathlib import Path

import os

os.environ.setdefault("FLASK_SKIP_DOTENV", "1")  # el .env lo lee erp/config.py
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from flask.cli import FlaskGroup  # noqa: E402
from erp import create_app  # noqa: E402

cli = FlaskGroup(create_app=create_app, add_default_commands=False, add_version_option=False,
                 help="Comandos de administración del SRI")

if __name__ == "__main__":
    cli()

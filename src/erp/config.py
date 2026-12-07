"""Configuración leída del entorno: rutas y credenciales fuera del código (RNF-06, RNF-08)."""
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]  # carpeta raíz del proyecto (contiene src/, config/, data/)


def _carga_env(ruta=".env"):
    p = Path(ruta)
    if p.exists():
        for linea in p.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if linea and not linea.startswith("#") and "=" in linea:
                k, v = linea.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def _ruta(valor):
    """Las rutas relativas se interpretan desde la raíz del proyecto, no desde la carpeta actual."""
    p = Path(valor)
    return (p if p.is_absolute() else RAIZ / p).resolve()


class Config:
    def __init__(self, **sobre):
        _carga_env(os.environ.get("SRI_ENV", RAIZ / ".env"))
        # Si se pasa SRI_DATOS explícito (pruebas), las demás rutas se derivan de él y no del .env
        env = {} if "SRI_DATOS" in sobre else os.environ
        leer = lambda k, defecto: sobre.get(k, env.get(k, defecto))
        base = _ruta(sobre.get("SRI_DATOS", os.environ.get("SRI_DATOS", "data/runtime")))
        self.DATOS = base
        self.BD = _ruta(leer("SRI_BD", base / "sri.db"))
        self.MODELOS = _ruta(leer("SRI_MODELOS", base / "modelos"))
        self.REGISTROS = _ruta(leer("SRI_REGISTROS", base / "registros"))
        self.LOG = _ruta(leer("SRI_LOG", base / "logs" / "sri.log"))
        self.DOMINIOS = _ruta(sobre.get("SRI_DOMINIOS", os.environ.get("SRI_DOMINIOS", "config/dominios.json")))
        self.HORAS_TOKEN = int(sobre.get("SRI_HORAS_TOKEN", os.environ.get("SRI_HORAS_TOKEN", 8)))
        for d in (self.DATOS, self.MODELOS, self.REGISTROS, self.LOG.parent):
            Path(d).mkdir(parents=True, exist_ok=True)

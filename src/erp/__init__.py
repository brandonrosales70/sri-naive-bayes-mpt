"""Sistema de predicción del nivel de riesgo de incidentes (SRI) - Municipalidad Provincial de Tarma."""
import json, logging, threading
import click
import pandas as pd
from flask import Flask, send_from_directory
from .config import Config
from .db import inicializar
from .servicio import ServicioRegistro, ServicioModelo, ServicioPrediccion
from .auth import crear_usuario


def create_app(**sobre):
    cfg = Config(**sobre)
    app = Flask(__name__, static_folder="static")
    con = inicializar(cfg.BD)
    smod = ServicioModelo(con, cfg)
    app.config.update(CFG=cfg, CON=con, SREG=ServicioRegistro(con, cfg), SMOD=smod,
                      SPRED=ServicioPrediccion(con, cfg, smod), MAX_CONTENT_LENGTH=20 * 1024 * 1024)
    lg = logging.getLogger("sri"); lg.setLevel(logging.INFO)
    if not any(isinstance(h, logging.FileHandler) and h.baseFilename == str(cfg.LOG) for h in lg.handlers):
        h = logging.FileHandler(cfg.LOG, encoding="utf-8")
        h.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s", "%Y-%m-%d %H:%M:%S"))
        lg.addHandler(h)
    from .api import bp
    app.register_blueprint(bp)
    cerrojo = threading.RLock()  # SQLite admite un único escritor: las solicitudes que usan la BD se atienden en serie

    @app.before_request
    def _tomar():
        from flask import request, g
        if request.path.startswith("/api/"):
            cerrojo.acquire(); g.cerrojo = True

    @app.teardown_request
    def _soltar(exc):
        from flask import g
        if g.pop("cerrojo", False):
            cerrojo.release()

    @app.get("/")
    def inicio():
        return send_from_directory(app.static_folder, "index.html")

    @app.cli.command("crear-usuario")
    @click.argument("usuario")
    @click.argument("nombre")
    @click.argument("rol")
    @click.password_option(prompt="Contraseña", confirmation_prompt="Repita la contraseña")
    def _crear(usuario, nombre, rol, password):
        """Crea un usuario TECNICO o JEFE."""
        crear_usuario(con, usuario, nombre, rol.upper(), password); click.echo(f"Usuario {usuario} creado")

    @app.cli.command("generar-dominios")
    @click.argument("libro")
    def _dominios(libro):
        """Genera config/dominios.json desde las hojas dim_* del libro institucional."""
        click.echo(generar_dominios(libro, cfg.DOMINIOS))

    return app


def generar_dominios(libro, destino):
    x = pd.read_excel(libro, sheet_name=None)
    dom = {}
    for col in ["tipo_equipo", "procesador", "condicion", "sistema", "area", "canal", "alcance_usuarios",
                "impacto", "urgencia", "dia_semana", "franja_horaria", "nivel_riesgo"]:
        dom[col] = [str(v) for v in x[f"dim_{col}"][col].tolist()]
    dom.update({"mes": [str(i) for i in range(1, 13)], "semana_mes": [str(i) for i in range(1, 6)],
                "fin_de_semana": ["0", "1"], "feriado": ["0", "1"], "cierre_mes": ["0", "1"],
                "conjunto": ["entrenamiento", "validacion", "prueba"],
                "tipo_incidente": [str(v) for v in x["dim_tipo_incidente"]["tipo_incidente"]]})
    open(destino, "w", encoding="utf-8").write(json.dumps(dom, ensure_ascii=False, indent=1))
    return f"{len(dom)} dominios escritos en {destino}"

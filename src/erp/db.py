"""Base de datos SQLite (Capítulo 5, modelo lógico de datos)."""
import sqlite3

ESQUEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS usuario (
  id_usuario      INTEGER PRIMARY KEY AUTOINCREMENT,
  nombre_usuario  TEXT NOT NULL UNIQUE,
  nombre          TEXT NOT NULL,
  rol             TEXT NOT NULL CHECK (rol IN ('TECNICO','JEFE')),
  hash_contrasena TEXT NOT NULL,
  activo          INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS sesion (
  token       TEXT PRIMARY KEY,
  id_usuario  INTEGER NOT NULL REFERENCES usuario(id_usuario),
  emitido     TEXT NOT NULL,
  expira      TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS carga_registro (
  id_carga      INTEGER PRIMARY KEY AUTOINCREMENT,
  fecha_hora    TEXT NOT NULL,
  id_usuario    INTEGER NOT NULL REFERENCES usuario(id_usuario),
  archivo       TEXT NOT NULL,
  hash_sha256   TEXT NOT NULL,
  n_registros   INTEGER NOT NULL,
  valido        INTEGER NOT NULL,
  observaciones TEXT
);
CREATE TABLE IF NOT EXISTS incidente_historico (
  id_incidente    TEXT PRIMARY KEY,
  id_carga        INTEGER NOT NULL REFERENCES carga_registro(id_carga),
  fecha_registro  TEXT NOT NULL,
  area            TEXT NOT NULL,
  sistema         TEXT NOT NULL,
  tipo_incidente  TEXT NOT NULL,
  franja_horaria  TEXT NOT NULL,
  nivel_riesgo    TEXT NOT NULL,
  conjunto        TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS asunto (
  asunto_limpio   TEXT PRIMARY KEY,
  tipo_incidente  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS feriado (
  fecha TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS version_modelo (
  id_version          INTEGER PRIMARY KEY AUTOINCREMENT,
  id_carga            INTEGER NOT NULL REFERENCES carga_registro(id_carga),
  fecha_entrenamiento TEXT NOT NULL,
  alpha               REAL NOT NULL,
  estado              TEXT NOT NULL CHECK (estado IN ('CANDIDATA','ACTIVA','RECHAZADA','RETIRADA')),
  ruta_archivo        TEXT NOT NULL,
  id_usuario          INTEGER NOT NULL REFERENCES usuario(id_usuario)
);
CREATE TABLE IF NOT EXISTS metricas (
  id_version        INTEGER PRIMARY KEY REFERENCES version_modelo(id_version),
  exactitud         REAL NOT NULL,
  f1_macro          REAL NOT NULL,
  sensibilidad_alto REAL NOT NULL,
  log_loss          REAL NOT NULL,
  f1_validacion     REAL NOT NULL,
  detalle_json      TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ticket (
  id_ticket        TEXT PRIMARY KEY,
  fecha_registro   TEXT NOT NULL,
  id_tecnico       INTEGER NOT NULL REFERENCES usuario(id_usuario),
  tipo_equipo TEXT NOT NULL, procesador TEXT NOT NULL, condicion TEXT NOT NULL,
  sistema TEXT NOT NULL, area TEXT NOT NULL, canal TEXT NOT NULL,
  alcance_usuarios TEXT NOT NULL, impacto TEXT NOT NULL, urgencia TEXT NOT NULL,
  asunto_limpio    TEXT NOT NULL,
  estado           TEXT NOT NULL CHECK (estado IN ('ABIERTO','CERRADO')) DEFAULT 'ABIERTO',
  nivel_registrado TEXT CHECK (nivel_registrado IN ('Alto','Medio','Bajo')),
  fecha_cierre     TEXT
);
CREATE TABLE IF NOT EXISTS prediccion (
  id_prediccion  INTEGER PRIMARY KEY AUTOINCREMENT,
  id_ticket      TEXT REFERENCES ticket(id_ticket),
  id_version     INTEGER NOT NULL REFERENCES version_modelo(id_version),
  id_usuario     INTEGER NOT NULL REFERENCES usuario(id_usuario),
  fecha_hora     TEXT NOT NULL,
  nivel_predicho TEXT NOT NULL,
  p_alto REAL NOT NULL, p_medio REAL NOT NULL, p_bajo REAL NOT NULL,
  alerta         INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS auditoria (
  id_auditoria   INTEGER PRIMARY KEY AUTOINCREMENT,
  id_prediccion  INTEGER NOT NULL UNIQUE REFERENCES prediccion(id_prediccion),
  fecha_hora     TEXT NOT NULL,
  id_usuario     INTEGER NOT NULL REFERENCES usuario(id_usuario),
  entrada_json   TEXT NOT NULL,
  resultado_json TEXT NOT NULL,
  id_version     INTEGER NOT NULL REFERENCES version_modelo(id_version)
);
CREATE INDEX IF NOT EXISTS ix_hist_fecha ON incidente_historico(fecha_registro);
CREATE INDEX IF NOT EXISTS ix_ticket_tecnico ON ticket(id_tecnico, estado);
"""


def conectar(ruta):
    con = sqlite3.connect(str(ruta), check_same_thread=False, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")
    return con


def inicializar(ruta):
    con = conectar(ruta)
    con.executescript(ESQUEMA)
    con.commit()
    return con

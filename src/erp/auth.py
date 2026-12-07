"""Autenticación por token y control de acceso por rol (RNF-06)."""
import secrets
from datetime import datetime, timedelta
from functools import wraps
from flask import request, g, jsonify, current_app
from werkzeug.security import generate_password_hash, check_password_hash


def crear_usuario(con, nombre_usuario, nombre, rol, contrasena):
    con.execute("INSERT INTO usuario (nombre_usuario, nombre, rol, hash_contrasena) VALUES (?,?,?,?)",
                (nombre_usuario, nombre, rol, generate_password_hash(contrasena)))
    con.commit()


def autenticar(con, nombre_usuario, contrasena, horas):
    u = con.execute("SELECT * FROM usuario WHERE nombre_usuario=? AND activo=1", (nombre_usuario,)).fetchone()
    if u is None or not check_password_hash(u["hash_contrasena"], contrasena):
        return None
    token = secrets.token_urlsafe(32)
    ahora = datetime.now()
    con.execute("INSERT INTO sesion VALUES (?,?,?,?)", (token, u["id_usuario"], ahora.isoformat(timespec="seconds"),
                                                       (ahora + timedelta(hours=horas)).isoformat(timespec="seconds")))
    con.commit()
    return {"token": token, "rol": u["rol"], "nombre": u["nombre"], "id_usuario": u["id_usuario"]}


def requiere(*roles):
    def deco(f):
        @wraps(f)
        def envoltura(*a, **k):
            cab = request.headers.get("Authorization", "")
            token = cab[7:] if cab.startswith("Bearer ") else None
            con = current_app.config["CON"]
            fila = con.execute("SELECT u.* , s.expira FROM sesion s JOIN usuario u USING(id_usuario) WHERE s.token=?",
                               (token,)).fetchone() if token else None
            if fila is None or fila["expira"] < datetime.now().isoformat(timespec="seconds"):
                return jsonify({"mensaje": "No autorizado: token ausente, inválido o vencido"}), 401
            if roles and fila["rol"] not in roles:
                return jsonify({"mensaje": "Prohibido: el rol " + fila["rol"] + " no puede ejecutar esta operación"}), 403
            g.usuario = dict(fila)
            return f(*a, **k)
        return envoltura
    return deco

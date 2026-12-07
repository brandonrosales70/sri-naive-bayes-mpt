"""API REST interna (Capítulo 3, Figura 2; RF-06). Todas las respuestas son JSON."""
import io, tempfile, os
from flask import Blueprint, request, jsonify, g, current_app, send_file
from openpyxl import Workbook
from .auth import requiere, autenticar
from .servicio import ErrorValidacion

bp = Blueprint("api", __name__, url_prefix="/api")


def S(nombre):
    return current_app.config[nombre]


@bp.errorhandler(ErrorValidacion)
def _err(e):
    return jsonify(e.detalle), e.codigo


@bp.post("/sesion")
def sesion():
    d = request.get_json(silent=True) or {}
    r = autenticar(S("CON"), d.get("usuario", ""), d.get("contrasena", ""), S("CFG").HORAS_TOKEN)
    return (jsonify(r), 200) if r else (jsonify({"mensaje": "Usuario o contraseña incorrectos"}), 401)


@bp.post("/cargar")
@requiere("JEFE")
def cargar():
    f = request.files.get("archivo")
    if f is None:
        raise ErrorValidacion({"mensaje": "Adjunte el archivo del registro"})
    with tempfile.TemporaryDirectory() as tmp:
        ruta = os.path.join(tmp, os.path.basename(f.filename))
        f.save(ruta)
        id_carga, r = S("SREG").cargar(ruta, os.path.basename(f.filename), g.usuario["id_usuario"])
    return jsonify(dict(r.a_dict(), id_carga=id_carga)), (200 if r.es_valido() else 422)


@bp.get("/perfil")
@requiere("JEFE")
def perfil():
    a = request.args
    return jsonify(S("SREG").perfil(a.get("desde", "2000-01-01"), a.get("hasta", "2100-12-31"), a.get("dimension", "area")))


@bp.post("/reentrenar")
@requiere("JEFE")
def reentrenar():
    return jsonify(S("SMOD").entrenar(g.usuario["id_usuario"]))


@bp.get("/metricas")
@requiere("JEFE")
def metricas():
    v = request.args.get("version", type=int)
    r = S("SMOD").metricas(v)
    return (jsonify(r), 200) if r or v is None else (jsonify({"mensaje": f"No existe la versión {v}"}), 404)


@bp.post("/predecir")
@requiere("TECNICO", "JEFE")
def predecir():
    d = request.get_json(silent=True)
    if not isinstance(d, dict):
        raise ErrorValidacion({"mensaje": "El cuerpo debe ser un objeto JSON con los 20 campos"})
    return jsonify(S("SPRED").predecir(d, g.usuario["id_usuario"], d.get("id_ticket")))


@bp.post("/tickets")
@requiere("TECNICO", "JEFE")
def tickets():
    d = request.get_json(silent=True) or {}
    return jsonify(S("SPRED").registrar_ticket(d, g.usuario["id_usuario"])), 201


@bp.post("/tickets/<id_ticket>/cerrar")
@requiere("TECNICO", "JEFE")
def cerrar(id_ticket):
    d = request.get_json(silent=True) or {}
    S("SPRED").cerrar_ticket(id_ticket, d.get("nivel_registrado"), g.usuario["id_usuario"])
    return jsonify({"mensaje": f"Ticket {id_ticket} cerrado"})


@bp.get("/bandeja")
@requiere("TECNICO", "JEFE")
def bandeja():
    return jsonify(S("SPRED").bandeja(g.usuario["id_usuario"]))


@bp.get("/catalogos")
@requiere("TECNICO", "JEFE")
def catalogos():
    dom = S("SREG").validador.diccionario
    asuntos = [r[0] for r in S("CON").execute("SELECT asunto_limpio FROM asunto ORDER BY asunto_limpio")]
    return jsonify({k: dom[k] for k in ["tipo_equipo", "procesador", "condicion", "sistema", "area", "canal",
                                         "alcance_usuarios", "impacto", "urgencia"]} | {"asunto_limpio": asuntos})


@bp.get("/reportes/predicciones")
@requiere("JEFE")
def exportar():
    a = request.args
    filas = S("SPRED").auditoria.predicciones_periodo(a.get("desde", "2000-01-01"), a.get("hasta", "2100-12-31"))
    wb = Workbook(); ws = wb.active; ws.title = "predicciones"
    ws.append(["id_ticket", "fecha_hora", "nivel_predicho", "P(Alto)", "P(Medio)", "P(Bajo)", "nivel_registrado", "version"])
    for f in filas:
        ws.append([f["id_ticket"], f["fecha_hora"], f["nivel_predicho"], round(f["p_alto"], 4), round(f["p_medio"], 4),
                   round(f["p_bajo"], 4), f["nivel_registrado"], f["id_version"]])
    buf = io.BytesIO(); wb.save(buf); buf.seek(0)
    return send_file(buf, as_attachment=True, download_name="predicciones.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@bp.get("/trazabilidad/<id_ticket>")
@requiere("JEFE")
def trazabilidad(id_ticket):
    r = S("SPRED").auditoria.consultar_por_ticket(id_ticket)
    return (jsonify(r), 200) if r else (jsonify({"mensaje": f"No hay predicciones para {id_ticket}"}), 404)

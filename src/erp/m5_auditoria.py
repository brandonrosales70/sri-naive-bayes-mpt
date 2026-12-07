"""Módulo M5: registro de auditoría y consultas de trazabilidad (RF-09, RF-10)."""
import json


class RegistroAuditoria:
    def __init__(self, con):
        self.con = con

    def registrar(self, id_prediccion, fecha_hora, id_usuario, entrada, resultado, id_version):
        self.con.execute("INSERT INTO auditoria (id_prediccion, fecha_hora, id_usuario, entrada_json, resultado_json, id_version) "
                         "VALUES (?,?,?,?,?,?)", (id_prediccion, fecha_hora, id_usuario,
                                                   json.dumps(entrada, ensure_ascii=False), json.dumps(resultado, ensure_ascii=False), id_version))

    def consultar_por_ticket(self, id_ticket):
        filas = self.con.execute(
            "SELECT a.fecha_hora, u.nombre_usuario, u.nombre, a.entrada_json, a.resultado_json, a.id_version "
            "FROM auditoria a JOIN prediccion p ON p.id_prediccion = a.id_prediccion JOIN usuario u ON u.id_usuario = a.id_usuario "
            "WHERE p.id_ticket = ? ORDER BY a.fecha_hora", (id_ticket,)).fetchall()
        return [{"fecha_hora": f["fecha_hora"], "usuario": f["nombre_usuario"], "nombre": f["nombre"],
                 "entrada": json.loads(f["entrada_json"]), "resultado": json.loads(f["resultado_json"]),
                 "version": f["id_version"]} for f in filas]

    def predicciones_periodo(self, desde, hasta):
        return self.con.execute(
            "SELECT p.id_ticket, p.fecha_hora, p.nivel_predicho, p.p_alto, p.p_medio, p.p_bajo, t.nivel_registrado, p.id_version "
            "FROM prediccion p LEFT JOIN ticket t ON t.id_ticket = p.id_ticket "
            "WHERE substr(p.fecha_hora,1,10) BETWEEN ? AND ? ORDER BY p.fecha_hora", (desde, hasta)).fetchall()

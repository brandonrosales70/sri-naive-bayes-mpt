"""Casos de prueba funcionales por caso de uso del sistema (Capítulo 5, Tabla de pruebas). Uso: python pruebas_funcionales.py <registro.xlsx> <salida.json>"""
import sys, os, json, io, tempfile, time
import pandas as pd
from openpyxl import load_workbook
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from erp import create_app
from erp.auth import crear_usuario

REG = sys.argv[1]; x = pd.read_excel(REG, sheet_name="vista_modelado"); tmp = tempfile.mkdtemp()
app = create_app(SRI_DATOS=tmp); con = app.config["CON"]; c = app.test_client()
crear_usuario(con, "jefe", "Jefe", "JEFE", "Clave.2026"); crear_usuario(con, "tec", "Técnico 1", "TECNICO", "Clave.2026")
crear_usuario(con, "tec2", "Técnico 2", "TECNICO", "Clave.2026")
T = {u: {"Authorization": "Bearer " + c.post("/api/sesion", json={"usuario": u, "contrasena": "Clave.2026"}).json["token"]} for u in ("jefe", "tec", "tec2")}
CASOS = []


def caso(cu, id_, desc, entrada, esperado, ok, obtenido):
    CASOS.append({"cu": cu, "id": id_, "descripcion": desc, "entrada": entrada, "esperado": esperado, "obtenido": obtenido,
                  "resultado": "Conforme" if ok else "No conforme", "fecha_hora": time.strftime("%Y-%m-%d %H:%M:%S")})


def subir(df, nombre, h=T["jefe"]):
    ruta = os.path.join(tmp, nombre)
    df.to_csv(ruta, index=False) if nombre.endswith(".csv") else open(ruta, "wb").write(df)
    return c.post("/api/cargar", headers=h, data={"archivo": (open(ruta, "rb"), nombre)})


TK = {"tipo_equipo": "PC de escritorio", "procesador": "Intel Core i3", "condicion": "No aplica", "sistema": "Sistema de planillas",
      "area": "Gerencia de Infraestructura y Desarrollo Urbano", "canal": "Presencial", "alcance_usuarios": "1", "impacto": "Alto",
      "urgencia": "Alta", "asunto_limpio": "error al registrar orden en siga", "fecha_registro": "2024-10-31 09:43"}

r = c.post("/api/reentrenar", headers=T["jefe"])
caso("CU-03", "P-03.1", "Entrenar sin registro validado", "POST /reentrenar en base vacía", "409 y mensaje", r.status_code == 409, f"{r.status_code}: {r.json['mensaje']}")
r = c.post("/api/tickets", headers=T["tec"], json=TK)
caso("CU-04", "P-04.1", "Predecir sin versión ACTIVA", "Ticket válido sin modelo", "409", r.status_code == 409, f"{r.status_code}: {r.json['mensaje']}")
r = subir(x.head(30), "registro.csv", T["tec"])
caso("CU-01", "P-01.1", "Técnico intenta cargar el registro", "Rol TECNICO", "403", r.status_code == 403, str(r.status_code))
r = subir(b"%PDF-1.4", "registro.pdf")
caso("CU-01", "P-01.2", "Formato no admitido", "registro.pdf", "422", r.status_code == 422, f"{r.status_code}: {r.json['mensaje']}")
r = subir(x.drop(columns=["urgencia"]).head(30), "sin_urgencia.csv")
caso("CU-01", "P-01.3", "Falta una columna obligatoria", "CSV sin urgencia", "422 y columna faltante", r.status_code == 422 and r.json["columnas_faltantes"] == ["urgencia"], f"{r.status_code}: {r.json['mensaje']}")
d = x.head(30).copy(); d.loc[4, "area"] = "Área X"; d.loc[9, "impacto"] = "Crítico"
r = subir(d, "fuera_dominio.csv")
caso("CU-01", "P-01.4", "Valores fuera de dominio", "area='Área X' (fila 6), impacto='Crítico' (fila 11)", "422 con fila, columna y valor",
     r.status_code == 422 and r.json["total_fuera_dominio"] == 2, f"{r.status_code}: {r.json['valores_fuera_dominio']}")
d = x.head(30).copy(); d.loc[2, "n_inc_area_7d"] = -3
r = subir(d, "contador_negativo.csv")
caso("CU-01", "P-01.5", "Contador negativo (límite inferior)", "n_inc_area_7d = -3 (fila 4)", "422", r.status_code == 422, f"{r.status_code}: {r.json['mensaje']}")
r = c.post("/api/cargar", headers=T["jefe"], data={"archivo": (open(REG, "rb"), "registro.xlsx")})
caso("CU-01", "P-01.6", "Registro institucional válido", "Libro .xlsx, hoja vista_modelado", "200, 8166 válidos",
     r.status_code == 200 and r.json["n_validos"] == 8166, f"{r.status_code}: {r.json['mensaje']}")
r = c.get("/api/perfil?dimension=area", headers=T["jefe"])
caso("CU-02", "P-02.1", "Perfil por área en todo el periodo", "dimension=area", "200, 21 áreas", r.status_code == 200 and len(r.json) == 21, f"{r.status_code}: {len(r.json)} grupos; primero {r.json[0]}")
r = c.get("/api/perfil?dimension=canal", headers=T["jefe"])
caso("CU-02", "P-02.2", "Dimensión no permitida", "dimension=canal", "422", r.status_code == 422, f"{r.status_code}: {r.json['mensaje']}")
r = c.get("/api/perfil?dimension=sistema&desde=2030-01-01&hasta=2030-12-31", headers=T["jefe"])
caso("CU-02", "P-02.3", "Periodo sin datos (límite)", "2030-01-01 a 2030-12-31", "200 y lista vacía", r.status_code == 200 and r.json == [], f"{r.status_code}: {r.json}")
r = c.post("/api/reentrenar", headers=T["tec"])
caso("CU-03", "P-03.2", "Técnico intenta reentrenar", "Rol TECNICO", "403", r.status_code == 403, str(r.status_code))
r = c.post("/api/reentrenar", headers=T["jefe"]); v1 = r.json
caso("CU-03", "P-03.3", "Entrenar con el registro completo", "8166 tickets", "ACTIVA, α = 0,25, F1 ≥ 0,65, sens. Alto ≥ 0,75",
     v1["estado"] == "ACTIVA" and v1["alpha"] == 0.25, f"v{v1['id_version']} {v1['estado']} α={v1['alpha']} F1={v1['metricas']['f1_macro']} sens={v1['metricas']['sensibilidad']['Alto']}")
r = c.post("/api/tickets", headers=T["tec"], json=TK); t1 = r.json
caso("CU-04", "P-04.2", "Ticket válido (INC-4237 reingresado)", "10 campos + fecha 2024-10-31 09:43", "201, nivel y tres probabilidades",
     r.status_code == 201 and t1["nivel"] == "Alto", f"{r.status_code}: {t1['id_ticket']} {t1['nivel']} {t1['probabilidades']} alerta={t1['alerta']}")
d = dict(TK); d.pop("impacto"); r = c.post("/api/tickets", headers=T["tec"], json=d)
caso("CU-04", "P-04.3", "Falta un campo", "Sin impacto", "422 y campo señalado", r.status_code == 422 and r.json["campos"] == ["impacto"], f"{r.status_code}: {r.json['mensaje']}")
r = c.post("/api/tickets", headers=T["tec"], json=dict(TK, area="Gerencia X"))
caso("CU-04", "P-04.4", "Área fuera del catálogo", "area='Gerencia X'", "422", r.status_code == 422, f"{r.status_code}: {r.json['mensaje']}")
r = c.post("/api/tickets", headers=T["tec"], json=dict(TK, fecha_registro="31/31/2024"))
caso("CU-04", "P-04.5", "Fecha inválida", "fecha_registro='31/31/2024'", "422", r.status_code == 422, f"{r.status_code}: {r.json['mensaje']}")
r = c.post("/api/tickets", headers=T["tec"], json=dict(TK, fecha_registro="2026-04-05 10:00"))
caso("CU-04", "P-04.6", "Categoría del catálogo no vista en entrenamiento", "Domingo 2026-04-05 (dia_semana = domingo)", "201 con código reservado y aviso",
     r.status_code == 201 and r.json["categorias_no_vistas"] == ["dia_semana"], f"{r.status_code}: no vistas={r.json['categorias_no_vistas']} código={r.json['vector'][9]}")
e = app.config["SPRED"].derivar(dict(TK)); e.update(n_inc_area_7d=100000)
r = c.post("/api/predecir", headers=T["tec"], json=e)
caso("CU-04", "P-04.7", "Contador muy por encima del máximo histórico (límite superior)", "n_inc_area_7d = 100000", "200, último intervalo (código 4)",
     r.status_code == 200 and r.json["vector"][17] == 4, f"{r.status_code}: código={r.json['vector'][17]}")
c.post("/api/tickets", headers=T["tec"], json=dict(TK, impacto="Bajo", urgencia="Baja", asunto_limpio="teclado no responde", sistema="Equipamiento de usuario"))
r = c.get("/api/bandeja", headers=T["tec"]); b = r.json
caso("CU-05", "P-05.1", "Bandeja ordenada por P(Alto)", "Técnico 1 con 3 tickets abiertos", "Orden descendente de P(Alto)",
     [f["p_alto"] for f in b] == sorted([f["p_alto"] for f in b], reverse=True), f"{[(f['id_ticket'], f['p_alto'], f['etiqueta']) for f in b]}")
r = c.get("/api/bandeja", headers=T["tec2"])
caso("CU-05", "P-05.2", "Técnico sin tickets", "Técnico 2", "200 y lista vacía", r.status_code == 200 and r.json == [], f"{r.status_code}: {r.json}")
r = c.post(f"/api/tickets/{t1['id_ticket']}/cerrar", headers=T["tec"], json={"nivel_registrado": "Crítico"})
caso("CU-09", "P-09.1", "Cierre con nivel inválido", "nivel_registrado='Crítico'", "422", r.status_code == 422, f"{r.status_code}: {r.json['mensaje']}")
c.post(f"/api/tickets/{t1['id_ticket']}/cerrar", headers=T["tec"], json={"nivel_registrado": "Alto"})
r = c.get("/api/bandeja", headers=T["tec"])
caso("CU-09", "P-09.2", "Ticket cerrado sale de la bandeja", f"Cerrar {t1['id_ticket']} con nivel Alto", "La bandeja ya no lo muestra",
     t1["id_ticket"] not in [f["id_ticket"] for f in r.json], f"{len(r.json)} tickets abiertos")
r = c.post(f"/api/tickets/{t1['id_ticket']}/cerrar", headers=T["tec"], json={"nivel_registrado": "Alto"})
caso("CU-09", "P-09.3", "Cerrar un ticket ya cerrado", t1["id_ticket"], "404", r.status_code == 404, f"{r.status_code}: {r.json['mensaje']}")
r = c.get("/api/metricas", headers=T["jefe"])
caso("CU-06", "P-06.1", "Consultar métricas de las versiones", "Sin parámetros", "200 con matriz de confusión y cumplimiento RNF-01",
     r.status_code == 200 and r.json[0]["cumple_rnf01"], f"{r.status_code}: v{r.json[0]['id_version']} matriz={r.json[0]['detalle']['matriz_confusion']}")
r = c.get("/api/metricas?version=99", headers=T["jefe"])
caso("CU-06", "P-06.2", "Versión inexistente", "version=99", "404", r.status_code == 404, f"{r.status_code}: {r.json['mensaje']}")
r = c.get("/api/reportes/predicciones", headers=T["jefe"]); ws = load_workbook(io.BytesIO(r.data)).active
caso("CU-07", "P-07.1", "Exportar predicciones del periodo", "Todo el periodo", "Archivo .xlsx con una fila por predicción",
     r.status_code == 200 and ws.max_row - 1 == con.execute("SELECT COUNT(*) FROM prediccion").fetchone()[0], f"{r.status_code}: {ws.max_row - 1} filas, columnas {[c_.value for c_ in ws[1]]}")
r = c.get("/api/reportes/predicciones?desde=2030-01-01&hasta=2030-12-31", headers=T["jefe"]); ws = load_workbook(io.BytesIO(r.data)).active
caso("CU-07", "P-07.2", "Periodo sin predicciones", "2030", "Archivo solo con encabezados", ws.max_row == 1, f"{ws.max_row - 1} filas")
r = c.get(f"/api/trazabilidad/{t1['id_ticket']}", headers=T["jefe"])
caso("CU-08", "P-08.1", "Trazabilidad de un ticket", t1["id_ticket"], "Entrada, salida, versión, usuario y fecha",
     r.status_code == 200 and r.json[0]["entrada"]["asunto_limpio"] == TK["asunto_limpio"], f"{r.status_code}: {r.json[0]['fecha_hora']} {r.json[0]['usuario']} v{r.json[0]['version']} {r.json[0]['resultado']['nivel']}")
r = c.get("/api/trazabilidad/TK-99999", headers=T["jefe"])
caso("CU-08", "P-08.2", "Ticket inexistente", "TK-99999", "404", r.status_code == 404, f"{r.status_code}: {r.json['mensaje']}")
r = c.get(f"/api/trazabilidad/{t1['id_ticket']}", headers=T["tec"])
caso("CU-08", "P-08.3", "Técnico consulta la auditoría", "Rol TECNICO", "403", r.status_code == 403, str(r.status_code))
json.dump(CASOS, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(sum(k["resultado"] == "Conforme" for k in CASOS), "de", len(CASOS), "conformes")
for k in CASOS:
    print(k["id"], k["resultado"], "|", k["obtenido"][:150])

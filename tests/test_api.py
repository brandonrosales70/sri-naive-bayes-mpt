"""Pruebas de la API: autenticación, roles y validación de entradas (RNF-06, RF-01, RF-03)."""
import json
import pytest

TICKET = {"tipo_equipo": "PC de escritorio", "procesador": "Intel Core i3", "condicion": "En uso",
          "sistema": "SIAF", "area": "Subgerencia de Recaudaciones", "canal": "Teléfono", "alcance_usuarios": "1",
          "impacto": "Alto", "urgencia": "Alta", "asunto_limpio": "pantalla azul en pc", "fecha_registro": "2026-04-06 09:15"}


def H(t): return {"Authorization": "Bearer " + t}


def test_sin_token_401(app_entrenada):
    _, c, _, _ = app_entrenada
    assert c.get("/api/bandeja").status_code == 401
    assert c.get("/api/bandeja", headers=H("token-falso")).status_code == 401


def test_contrasena_incorrecta_401(app_entrenada):
    _, c, _, _ = app_entrenada
    assert c.post("/api/sesion", json={"usuario": "jefe", "contrasena": "x"}).status_code == 401


def test_tecnico_no_reentrena_403(app_entrenada):
    _, c, tok, _ = app_entrenada
    assert c.post("/api/reentrenar", headers=H(tok["tec"])).status_code == 403
    assert c.get("/api/trazabilidad/TK-00001", headers=H(tok["tec"])).status_code == 403


def test_campo_faltante_422(app_entrenada):
    _, c, tok, _ = app_entrenada
    d = dict(TICKET); d.pop("urgencia")
    r = c.post("/api/tickets", headers=H(tok["tec"]), json=d)
    assert r.status_code == 422 and r.json["campos"] == ["urgencia"]


def test_valor_fuera_de_catalogo_422(app_entrenada):
    _, c, tok, _ = app_entrenada
    r = c.post("/api/tickets", headers=H(tok["tec"]), json=dict(TICKET, sistema="Sistema X"))
    assert r.status_code == 422 and r.json["campos"] == ["sistema"]


def test_contador_negativo_422(app_entrenada):
    app, c, tok, _ = app_entrenada
    d = app.config["SPRED"].derivar(dict(TICKET)); d["n_inc_area_7d"] = -1
    r = c.post("/api/predecir", headers=H(tok["tec"]), json=d)
    assert r.status_code == 422 and r.json["campos"] == ["n_inc_area_7d"]


def test_registro_prediccion_y_auditoria(app_entrenada):
    _, c, tok, _ = app_entrenada
    r = c.post("/api/tickets", headers=H(tok["tec"]), json=TICKET)
    assert r.status_code == 201
    x = r.json
    assert abs(sum(x["probabilidades"].values()) - 100) < 0.2 and x["nivel"] in ("Alto", "Medio", "Bajo")
    assert x["alerta"] == (x["probabilidades"]["Alto"] >= 50)
    t = c.get("/api/trazabilidad/" + x["id_ticket"], headers=H(tok["jefe"]))
    assert t.status_code == 200 and t.json[0]["entrada"] == x["entrada"]


def test_archivo_sin_columna_422(app_entrenada, tmp_path, datos):
    _, c, tok, _ = app_entrenada
    ruta = tmp_path / "incompleto.csv"; datos.drop(columns=["urgencia"]).head(20).to_csv(ruta, index=False)
    r = c.post("/api/cargar", headers=H(tok["jefe"]), data={"archivo": (open(ruta, "rb"), "incompleto.csv")})
    assert r.status_code == 422 and "urgencia" in r.json["columnas_faltantes"]


def test_formato_no_admitido_422(app_entrenada, tmp_path):
    _, c, tok, _ = app_entrenada
    ruta = tmp_path / "registro.pdf"; ruta.write_bytes(b"%PDF-1.4")
    r = c.post("/api/cargar", headers=H(tok["jefe"]), data={"archivo": (open(ruta, "rb"), "registro.pdf")})
    assert r.status_code == 422

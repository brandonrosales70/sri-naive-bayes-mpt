import sys, pathlib, pytest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
RAIZ = pathlib.Path(__file__).resolve().parent.parent
REGISTRO = pathlib.Path(__import__("os").environ.get("SRI_REGISTRO_PRUEBA", RAIZ / "data" / "raw" / "dataset_incidentes_mpt_tarma_ampliado.xlsx"))


@pytest.fixture(scope="session")
def datos():
    import pandas as pd
    if not REGISTRO.exists():
        pytest.skip("Registro institucional no disponible (defina SRI_REGISTRO_PRUEBA)")
    return pd.read_excel(REGISTRO, sheet_name="vista_modelado")


@pytest.fixture(scope="session")
def app_entrenada(tmp_path_factory, datos):
    from erp import create_app
    from erp.auth import crear_usuario
    app = create_app(SRI_DATOS=str(tmp_path_factory.mktemp("sri")))
    con = app.config["CON"]
    crear_usuario(con, "jefe", "Jefe de prueba", "JEFE", "Clave.2026")
    crear_usuario(con, "tec", "Técnico de prueba", "TECNICO", "Clave.2026")
    c = app.test_client()
    tok = {u: c.post("/api/sesion", json={"usuario": u, "contrasena": "Clave.2026"}).json["token"] for u in ("jefe", "tec")}
    c.post("/api/cargar", headers={"Authorization": "Bearer " + tok["jefe"]},
           data={"archivo": (open(REGISTRO, "rb"), "registro.xlsx")})
    r = c.post("/api/reentrenar", headers={"Authorization": "Bearer " + tok["jefe"]}).json
    return app, c, tok, r

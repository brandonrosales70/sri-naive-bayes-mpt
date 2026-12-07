"""Ejecuta el caso real por la interfaz y guarda las capturas (Capítulo 5, apartado 5.6.2)."""
import sys, os, json, time, urllib.request
import pandas as pd
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8080"; OUT = sys.argv[1]; REG = sys.argv[2]; CLAVE = os.environ["SRI_CLAVE_PRUEBA"]  # la define scripts/ejecutar_evidencias.py en cada corrida
RAW = ["tipo_equipo", "procesador", "condicion", "sistema", "area", "canal", "alcance_usuarios", "impacto", "urgencia", "asunto_limpio"]


def api(ruta, datos=None, token=None):
    req = urllib.request.Request(BASE + "/api" + ruta, data=json.dumps(datos).encode() if datos is not None else None,
                                 headers={"Content-Type": "application/json", **({"Authorization": "Bearer " + token} if token else {})})
    return json.loads(urllib.request.urlopen(req).read())


def entrar(pg, u):
    pg.goto(BASE); pg.fill("#usuario", u); pg.fill("#contrasena", CLAVE); pg.click("text=Ingresar"); pg.wait_for_selector("#menu:not([hidden])")


with sync_playwright() as p:
    # Windows: usa Microsoft Edge instalado; Linux: Chrome del sistema si existe; si no, el Chromium de Playwright
    if os.name == "nt":
        b = p.chromium.launch(channel=os.environ.get("SRI_NAVEGADOR", "msedge"))
    elif os.path.exists("/usr/bin/google-chrome"):
        b = p.chromium.launch(executable_path="/usr/bin/google-chrome")
    else:
        b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1280, "height": 760}, accept_downloads=True, locale="es-PE")
    pg.goto(BASE); pg.fill("#usuario", "jefe.informatica"); pg.fill("#contrasena", "clave-incorrecta"); pg.click("text=Ingresar")
    pg.wait_for_selector("#e-sesion:not(:empty)"); pg.screenshot(path=f"{OUT}/01_sesion_error.png")
    entrar(pg, "jefe.informatica")
    pg.click("nav >> text=Cargar registro"); pg.set_input_files("#archivo", REG); pg.click("text=Validar y cargar")
    pg.wait_for_selector("#r-cargar .ok", timeout=60000); pg.screenshot(path=f"{OUT}/02_carga_registro.png")
    pg.click("nav >> text=Perfil histórico"); pg.click("#f-perfil button"); pg.wait_for_selector("#r-perfil table")
    pg.screenshot(path=f"{OUT}/03_perfil_historico.png", full_page=True)
    pg.click("nav >> text=Modelo y métricas"); pg.click("#b-entrenar"); pg.wait_for_selector("#r-modelo .ok", timeout=120000)
    pg.screenshot(path=f"{OUT}/04_entrenamiento_metricas.png")
    # Tickets previos del técnico AGT-01 (registrados por la API con datos reales del conjunto de prueba)
    tok = api("/sesion", {"usuario": "tecnico.agt01", "contrasena": CLAVE})["token"]
    x = pd.read_excel(REG, sheet_name="vista_modelado")
    for inc in ["INC-8124", "INC-8143", "INC-8156", "INC-8158"]:
        f = x[x.id_incidente == inc].iloc[0]
        api("/tickets", {**{c: str(f[c]) for c in RAW}, "fecha_registro": str(f.fecha_registro)}, tok)
    pg.click("#salir"); entrar(pg, "tecnico.agt01")
    f = x[x.id_incidente == "INC-4237"].iloc[0]
    for c in RAW:
        pg.select_option(f"#c-{c}", str(f[c]))
    pg.fill("#c-fecha", pd.Timestamp(f.fecha_registro).strftime("%Y-%m-%dT%H:%M"))
    pg.screenshot(path=f"{OUT}/05_formulario_ticket.png", full_page=True)
    pg.click("text=Registrar y predecir"); pg.wait_for_selector("#r-ticket .resultado")
    pg.screenshot(path=f"{OUT}/06_resultado_prediccion.png", full_page=True)
    pg.click("nav >> text=Bandeja priorizada"); pg.wait_for_selector("#t-bandeja table"); time.sleep(0.3)
    pg.screenshot(path=f"{OUT}/07_bandeja_priorizada.png", full_page=True)
    id_t = pg.inner_text("#t-bandeja tbody tr:first-child td:first-child")
    # CU-09: el técnico cierra TK-00001 (INC-8124) con el nivel registrado en el ticket original
    pg.select_option('select[data-id="TK-00001"]', "Bajo"); pg.click('button.cerrar[data-id="TK-00001"]')
    pg.wait_for_selector("#t-bandeja p.ok"); time.sleep(0.3)
    pg.screenshot(path=f"{OUT}/07b_cierre_ticket.png", full_page=True)
    pg.click("#salir"); entrar(pg, "jefe.informatica")
    pg.click("nav >> text=Trazabilidad y reportes"); pg.fill("#t-id", "TK-00005"); pg.click("#f-traza button")
    pg.wait_for_selector("#r-traza table"); pg.screenshot(path=f"{OUT}/08_trazabilidad.png", full_page=True)
    with pg.expect_download() as d:
        pg.click("text=Descargar .xlsx")
    d.value.save_as(f"{OUT}/predicciones_exportadas.xlsx")
    print("primer ticket de la bandeja:", id_t)
    b.close()

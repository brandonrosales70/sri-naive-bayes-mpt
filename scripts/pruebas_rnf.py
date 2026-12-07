"""Pruebas no funcionales contra el servidor en ejecución (Capítulo 5, apartado 5.6). Uso: python pruebas_rnf.py <registro.xlsx> <salida.json>"""
import sys, json, time, statistics, platform, os, threading, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd, joblib, psutil
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from ai.variables import ENTRADAS, CLASES

BASE = os.environ.get("SRI_URL", "http://127.0.0.1:8080"); CLAVE = os.environ["SRI_CLAVE_PRUEBA"]  # la define scripts/ejecutar_evidencias.py en cada corrida


def llamar(metodo, ruta, datos=None, token=None):
    req = urllib.request.Request(BASE + "/api" + ruta, method=metodo, data=json.dumps(datos).encode() if datos is not None else None,
                                 headers={"Content-Type": "application/json", **({"Authorization": "Bearer " + token} if token else {})})
    t = time.perf_counter()
    try:
        r = urllib.request.urlopen(req); cuerpo = json.loads(r.read()); cod = r.status
    except urllib.error.HTTPError as e:
        cod = e.code; cuerpo = json.loads(e.read() or b"{}")
    return cod, cuerpo, (time.perf_counter() - t) * 1000


def p95(v): return float(np.percentile(v, 95))


x = pd.read_excel(sys.argv[1], sheet_name="vista_modelado"); prueba = x[x.conjunto == "prueba"].reset_index(drop=True)
fila = lambda r: {c: (int(r[c]) if c.startswith("n_inc") else str(r[c])) for c in ENTRADAS}
tok = {u: llamar("POST", "/sesion", {"usuario": u, "contrasena": CLAVE})[1]["token"] for u in ("jefe.informatica", "tecnico.agt02")}
R = {"inicio": time.strftime("%Y-%m-%d %H:%M:%S"), "entorno": {"python": platform.python_version(), "so": platform.platform(),
     "procesador": platform.processor() or platform.machine(), "nucleos": psutil.cpu_count(), "ram_gb": round(psutil.virtual_memory().total / 2**30, 1)}}

# RNF-03: la API devuelve lo mismo que el módulo M3 para los 1186 tickets de prueba
mod = joblib.load(sorted(__import__("glob").glob(os.environ["SRI_MODELOS"] + "/modelo_v*.joblib"))[-1])
p_local = mod["modelo"].predecir_proba(mod["codificador"].transformar(prueba))
dif, lat1, aciertos = 0, [], 0
for i, r in prueba.iterrows():
    cod, c, ms = llamar("POST", "/predecir", fila(r), tok["tecnico.agt02"]); lat1.append(ms)
    esperado = {k: round(float(v) * 100, 1) for k, v in zip(CLASES, p_local[i])}
    dif += int(cod != 200 or c["probabilidades"] != esperado or c["nivel"] != CLASES[int(p_local[i].argmax())])
    aciertos += int(c["nivel"] == r.nivel_riesgo)
R["rnf03"] = {"tickets": len(prueba), "diferencias": dif, "exactitud_api": round(aciertos / len(prueba), 4)}
# RNF-02: un usuario (las 1186 solicitudes anteriores) y 15 usuarios concurrentes (1000 solicitudes)
R["rnf02_un_usuario"] = {"n": len(lat1), "media_ms": round(statistics.mean(lat1), 2), "mediana_ms": round(statistics.median(lat1), 2), "p95_ms": round(p95(lat1), 2), "max_ms": round(max(lat1), 2)}
muestras = [fila(prueba.iloc[i % len(prueba)]) for i in range(1000)]
t0 = time.perf_counter()
with ThreadPoolExecutor(15) as ex:
    res = list(ex.map(lambda d: llamar("POST", "/predecir", d, tok["tecnico.agt02"]), muestras))
dur = time.perf_counter() - t0; lat15 = [m for _, _, m in res]
R["rnf02_15_usuarios"] = {"n": 1000, "errores": sum(c != 200 for c, _, _ in res), "media_ms": round(statistics.mean(lat15), 2),
                          "p95_ms": round(p95(lat15), 2), "max_ms": round(max(lat15), 2), "solicitudes_por_s": round(1000 / dur, 1)}
pid = int(open(os.environ["SRI_PID"]).read())
R["rnf02_memoria_mb"] = round(psutil.Process(pid).memory_info().rss / 2**20, 1)  # memoria residente (Windows y Linux)
# RNF-05: 50 entradas anómalas -> 200 (con categoría reservada) o 422, sin caídas
base = fila(prueba.iloc[0]); casos = []
for c in ENTRADAS:
    d = dict(base); d.pop(c); casos.append(("falta " + c, d))
for c in ["area", "sistema", "asunto_limpio", "tipo_equipo", "canal", "impacto", "urgencia", "franja_horaria", "mes", "dia_semana"]:
    casos.append(("fuera de catálogo " + c, dict(base, **{c: "VALOR_INEXISTENTE"})))
for c in ["n_inc_area_7d", "n_inc_sistema_7d", "n_inc_tipo_30d"]:
    casos += [(c + " negativo", dict(base, **{c: -1})), (c + " decimal", dict(base, **{c: 2.5})), (c + " texto", dict(base, **{c: "diez"}))]
casos += [(c + " muy grande", dict(base, **{c: 100000})) for c in ["n_inc_area_7d", "n_inc_sistema_7d", "n_inc_tipo_30d"]]
casos += [("campo vacío area", dict(base, area="")), ("campo con espacios", dict(base, sistema="   ")), ("cuerpo vacío", {}),
          ("cuerpo lista", [base]), ("cuerpo nulo", None), ("campos extra", dict(base, extra="x")),
          ("mes 13", dict(base, mes="13")), ("fin_de_semana 2", dict(base, fin_de_semana="2"))]
casos = casos[:50]
cods = []
for nombre, d in casos:
    try:
        cod, c, _ = llamar("POST", "/predecir", d, tok["tecnico.agt02"])
    except Exception as e:
        cod = "caída: " + type(e).__name__
    cods.append({"caso": nombre, "codigo": cod})
R["rnf05_anomalos"] = {"n": len(casos), "200": sum(c["codigo"] == 200 for c in cods), "422": sum(c["codigo"] == 422 for c in cods),
                       "otros": [c for c in cods if c["codigo"] not in (200, 422)], "detalle": cods}
# RNF-06: cada endpoint sin token, con token de técnico en rutas del jefe
rutas = [("POST", "/cargar"), ("GET", "/perfil"), ("POST", "/reentrenar"), ("GET", "/metricas"), ("POST", "/predecir"), ("POST", "/tickets"),
         ("POST", "/tickets/TK-00001/cerrar"), ("GET", "/bandeja"), ("GET", "/catalogos"), ("GET", "/reportes/predicciones"), ("GET", "/trazabilidad/TK-00001")]
R["rnf06_sin_token"] = {r: llamar(m, r)[0] for m, r in rutas}
R["rnf06_tecnico_en_rutas_jefe"] = {r: llamar(m, r, None if m == "GET" else {}, tok["tecnico.agt02"])[0] for m, r in rutas
                                    if r in ("/cargar", "/perfil", "/reentrenar", "/metricas", "/reportes/predicciones", "/trazabilidad/TK-00001")}
R["fin"] = time.strftime("%Y-%m-%d %H:%M:%S")
json.dump(R, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in R.items() if k != "rnf05_anomalos"}, ensure_ascii=False, indent=1)); print({k: R["rnf05_anomalos"][k] for k in ("n", "200", "422", "otros")})

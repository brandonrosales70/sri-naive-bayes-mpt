"""Reproducibilidad (RNF-05) y transiciones de estado de VersionModelo con datos reales. Uso: python flujos_estados.py <registro.xlsx> <salida.json>"""
import sys, json, time, tempfile, os, urllib.request
import pandas as pd
BASE = "http://127.0.0.1:8080"; CLAVE = os.environ["SRI_CLAVE_PRUEBA"]  # la define scripts/ejecutar_evidencias.py en cada corrida


def llamar(ruta, datos=None, token=None, archivo=None):
    h = {"Authorization": "Bearer " + token} if token else {}
    if archivo:
        lim = "----sri"; nombre = os.path.basename(archivo)
        cuerpo = (f"--{lim}\r\nContent-Disposition: form-data; name=\"archivo\"; filename=\"{nombre}\"\r\n\r\n").encode() + open(archivo, "rb").read() + f"\r\n--{lim}--\r\n".encode()
        h["Content-Type"] = "multipart/form-data; boundary=" + lim
    else:
        cuerpo = json.dumps(datos).encode() if datos is not None else b"{}"; h["Content-Type"] = "application/json"
    try:
        r = urllib.request.urlopen(urllib.request.Request(BASE + "/api" + ruta, data=cuerpo, headers=h, method="POST")); return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


R = {"inicio": time.strftime("%Y-%m-%d %H:%M:%S")}
tok = llamar("/sesion", {"usuario": "jefe.informatica", "contrasena": CLAVE})[1]["token"]
v2 = llamar("/reentrenar", token=tok)[1]
R["reentrenamiento_mismos_datos"] = {"version": v2["id_version"], "alpha": v2["alpha"], "estado": v2["estado"],
                                     "metricas": {k: v2["metricas"][k] for k in ("exactitud", "f1_macro", "sensibilidad", "log_loss", "f1_validacion")}}
x = pd.read_excel(sys.argv[1], sheet_name="vista_modelado")
sub = x.groupby("conjunto").sample(frac=0.05, random_state=42)
ruta = os.path.join(tempfile.mkdtemp(), "registro_muestra_5pct.csv"); sub.to_csv(ruta, index=False)
c1 = llamar("/cargar", token=tok, archivo=ruta)
v3 = llamar("/reentrenar", token=tok)[1]
R["registro_reducido"] = {"filas": len(sub), "carga": c1[1]["mensaje"], "version": v3["id_version"], "alpha": v3["alpha"], "estado": v3["estado"],
                          "f1_macro": v3["metricas"]["f1_macro"], "sens_alto": v3["metricas"]["sensibilidad"]["Alto"], "n": v3["metricas"]["n"]}
c2 = llamar("/cargar", token=tok, archivo=sys.argv[1])
R["recarga_registro_completo"] = c2[1]["mensaje"]
R["fin"] = time.strftime("%Y-%m-%d %H:%M:%S")
json.dump(R, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1); print(json.dumps(R, ensure_ascii=False, indent=1))

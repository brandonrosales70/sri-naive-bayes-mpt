"""Ejecuta TODAS las pruebas de la tesis (capítulo 5, apartado 5.6) sobre una base nueva y guarda las evidencias.
Funciona igual en Windows y Linux. Uso (desde la raíz del proyecto, con el entorno virtual activo):

    python scripts/ejecutar_evidencias.py data/raw/dataset_incidentes_mpt_tarma_ampliado.xlsx

Pasos: (1) pruebas unitarias y de API con cobertura (pytest), (2) 31 casos funcionales por caso de uso,
(3) corrida paso a paso del capítulo 4 (INC-4237), (4) servidor Waitress en una base temporal,
(5) caso real por la interfaz con capturas (si Playwright está instalado), (6) pruebas no funcionales
RNF-02, RNF-03, RNF-05 y RNF-06, (7) reproducibilidad y estados de la versión del modelo.
Las evidencias quedan en evidencias/AAAAMMDD_HHMMSS/ (carpeta excluida de Git).
"""
import json
import os
import secrets
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PY = sys.executable


def paso(titulo):
    print("\n" + "=" * 70 + f"\n{titulo}\n" + "=" * 70, flush=True)


def correr(args, env, salida=None):
    """Ejecuta un comando, muestra su salida y la guarda en un archivo de texto."""
    r = subprocess.run(args, cwd=RAIZ, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    texto = r.stdout + r.stderr
    print(texto[-4000:])
    if salida:
        Path(salida).write_text(texto, encoding="utf-8")
    return r.returncode


def esperar_servidor(url, segundos=60):
    fin = time.time() + segundos
    while time.time() < fin:
        try:
            urllib.request.urlopen(url, timeout=2)
            return True
        except Exception:
            time.sleep(0.5)
    return False


def api(ruta, token=None, archivo=None):
    h = {"Authorization": "Bearer " + token} if token else {}
    if archivo:
        lim = "----sri"
        cuerpo = (f'--{lim}\r\nContent-Disposition: form-data; name="archivo"; filename="{Path(archivo).name}"\r\n\r\n').encode() \
            + Path(archivo).read_bytes() + f"\r\n--{lim}--\r\n".encode()
        h["Content-Type"] = "multipart/form-data; boundary=" + lim
    else:
        cuerpo = b"{}"; h["Content-Type"] = "application/json"
    r = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8080/api" + ruta, data=cuerpo, headers=h, method="POST"), timeout=600)
    return json.loads(r.read())


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    reg = Path(sys.argv[1]).resolve()
    if not reg.exists():
        sys.exit(f"No se encontró el registro: {reg}")
    out = RAIZ / "evidencias" / time.strftime("%Y%m%d_%H%M%S")
    (out / "capturas").mkdir(parents=True)
    datos = out / "datos_prueba"  # base temporal: no toca data/runtime
    clave = secrets.token_urlsafe(12)  # contraseña de prueba generada en cada corrida, nunca escrita en el código
    env = dict(os.environ, PYTHONUTF8="1", SRI_DATOS=str(datos), SRI_MODELOS=str(datos / "modelos"), SRI_BD=str(datos / "sri.db"),
               SRI_REGISTROS=str(datos / "registros"), SRI_LOG=str(datos / "logs" / "sri.log"),
               SRI_HOST="127.0.0.1", SRI_PUERTO="8080", SRI_CLAVE_PRUEBA=clave, SRI_REGISTRO_PRUEBA=str(reg))
    resumen = {"inicio": time.strftime("%Y-%m-%d %H:%M:%S"), "registro": reg.name}

    paso("1/7 Pruebas unitarias y de API (pytest + cobertura)")
    resumen["pytest_codigo_salida"] = correr([PY, "-m", "pytest", "-v", "--cov=src", "--cov-report=term-missing"], env, out / "pytest.txt")

    paso("2/7 Casos de prueba funcionales por caso de uso")
    resumen["funcionales_codigo_salida"] = correr([PY, "scripts/pruebas_funcionales.py", str(reg), str(out / "funcionales.json")], env, out / "funcionales.txt")

    paso("3/7 Corrida paso a paso del capítulo 4 (INC-4237)")
    resumen["corrida_codigo_salida"] = correr([PY, "scripts/corrida_paso_a_paso.py", str(reg), "INC-4237", str(out / "corrida_INC-4237.json")], env, out / "corrida.txt")

    paso("4/7 Servidor Waitress sobre una base nueva")
    crear = ("import sys; sys.path.insert(0,'src'); import os; from erp import create_app; from erp.auth import crear_usuario\n"
             "a=create_app(); c=a.config['CON']; k=os.environ['SRI_CLAVE_PRUEBA']\n"
             "crear_usuario(c,'jefe.informatica','Jefe de la Oficina de Informática','JEFE',k)\n"
             "crear_usuario(c,'tecnico.agt01','Técnico de soporte AGT-01','TECNICO',k)\n"
             "crear_usuario(c,'tecnico.agt02','Técnico de soporte AGT-02','TECNICO',k)\nprint('3 cuentas de prueba creadas')")
    correr([PY, "-c", crear], env)
    log_srv = open(out / "servidor.txt", "w", encoding="utf-8")
    srv = subprocess.Popen([PY, "servir.py"], cwd=RAIZ, env=env, stdout=log_srv, stderr=subprocess.STDOUT)
    (out / "pid").write_text(str(srv.pid), encoding="utf-8")
    env["SRI_PID"] = str(out / "pid")
    try:
        if not esperar_servidor("http://127.0.0.1:8080/"):
            sys.exit("El servidor no respondió en el puerto 8080 (¿otro programa usa ese puerto?)")
        print("Servidor activo en http://127.0.0.1:8080/")

        paso("5/7 Caso real por la interfaz con capturas (Playwright)")
        try:
            import playwright  # noqa: F401
            resumen["interfaz_codigo_salida"] = correr([PY, "scripts/caso_real_ui.py", str(out / "capturas"), str(reg)], env, out / "interfaz.txt")
        except ImportError:
            print("Playwright no está instalado: se omite este paso (ver requirements-ui.txt). Se carga y entrena por la API.")
            tok = json.loads(urllib.request.urlopen(urllib.request.Request(
                "http://127.0.0.1:8080/api/sesion", data=json.dumps({"usuario": "jefe.informatica", "contrasena": clave}).encode(),
                headers={"Content-Type": "application/json"}, method="POST")).read())["token"]
            print(api("/cargar", tok, reg).get("mensaje")); v = api("/reentrenar", tok)
            print("versión", v["id_version"], v["estado"], "F1-macro", v["metricas"]["f1_macro"])
            resumen["interfaz_codigo_salida"] = "omitido"

        paso("6/7 Pruebas no funcionales (RNF-02, RNF-03, RNF-05, RNF-06)")
        resumen["rnf_codigo_salida"] = correr([PY, "scripts/pruebas_rnf.py", str(reg), str(out / "rnf.json")], env, out / "rnf.txt")

        paso("7/7 Reproducibilidad y estados de la versión del modelo")
        resumen["estados_codigo_salida"] = correr([PY, "scripts/flujos_estados.py", str(reg), str(out / "estados.json")], env, out / "estados.txt")
    finally:
        srv.terminate(); srv.wait(timeout=30); log_srv.close()
        if (datos / "logs" / "sri.log").exists():
            shutil.copy(datos / "logs" / "sri.log", out / "sri.log")
    resumen["fin"] = time.strftime("%Y-%m-%d %H:%M:%S")
    (out / "resumen.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=1), encoding="utf-8")
    paso("Resumen")
    print(json.dumps(resumen, ensure_ascii=False, indent=1))
    print(f"\nEvidencias guardadas en: {out}")


if __name__ == "__main__":
    main()

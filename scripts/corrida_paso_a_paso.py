"""Reproduce, con el mismo código del sistema (M2, M3 y M4), los cálculos del capítulo 4:
selección de alfa, métricas de prueba, línea base y la corrida término a término de un incidente.
Uso: python scripts/corrida_paso_a_paso.py <registro.xlsx> <id_incidente> <salida.json>"""
import sys, json, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
import numpy as np, pandas as pd
from ai.variables import ENTRADAS, NOMINALES, CONTADORES, CLASES, OBJETIVO
from ai.m2_preprocesamiento import Codificador
from ai.m3_modelo import ModeloNBCategorico
from ai.m4_evaluacion import Evaluador

libro, id_inc, salida = sys.argv[1], sys.argv[2], sys.argv[3]
df = pd.read_excel(libro, sheet_name="vista_modelado")
d = {c: df[df.conjunto == c].reset_index(drop=True) for c in ("entrenamiento", "validacion", "prueba")}
ev = Evaluador()
alpha, f1v, traza = ev.seleccionar_alpha(d["entrenamiento"], d["validacion"])
d_final = pd.concat([d["entrenamiento"], d["validacion"]], ignore_index=True)
cod = Codificador().ajustar(d_final)
modelo = ModeloNBCategorico(alpha, cod.n_categorias).entrenar(cod.transformar(d_final), d_final[OBJETIVO])
met = ev.evaluar(modelo, cod, d["prueba"]).a_dict()

# Línea base: clase mayoritaria y probabilidades a priori (sin variables)
y = d["prueba"][OBJETIVO].values
from sklearn.metrics import f1_score, accuracy_score
mayor = d_final[OBJETIVO].value_counts().idxmax()
prior = d_final[OBJETIVO].value_counts(normalize=True)
base = {"clase_mayoritaria": mayor,
        "f1_macro": round(float(f1_score(y, [mayor] * len(y), average="macro")), 4),
        "exactitud": round(float(accuracy_score(y, [mayor] * len(y))), 4),
        "log_loss_priori": round(float(-np.mean(np.log([prior[c] for c in y]))), 4)}

# Línea base 2: regla vigente de la oficina (prioridad ITIL registrada: Alta→Alto, Media→Medio, Baja→Bajo)
from sklearn.metrics import recall_score, confusion_matrix
pr = d["prueba"]["prioridad"].map({"Alta": "Alto", "Media": "Medio", "Baja": "Bajo"})
base["prioridad_itil"] = {"f1_macro": round(float(f1_score(y, pr, average="macro")), 4),
                          "exactitud": round(float(accuracy_score(y, pr)), 4),
                          "sensibilidad": {c: round(float(recall_score(y, pr, labels=[c], average="macro")), 4) for c in CLASES},
                          "matriz_confusion": confusion_matrix(y, pr, labels=CLASES).tolist()}
fila = df[df.id_incidente == id_inc]
x = cod.transformar(fila)[0]
e = modelo.explicar(x)
for t, j in zip(e["terminos"], range(len(ENTRADAS))):
    t["k_j"] = cod.n_categorias[j]
    t["valor"] = str(fila.iloc[0][ENTRADAS[j]])
res = {"alpha": alpha, "f1_validacion": round(f1v, 4), "traza_alpha": traza, "metricas_prueba": met,
       "linea_base": base, "n": {k: len(v) for k, v in d.items()}, "n_categorias": cod.n_categorias,
       "cortes": cod.cortes, "incidente": {"id": id_inc, "real": fila.iloc[0][OBJETIVO], "conjunto": fila.iloc[0]["conjunto"],
       "vector": [int(v) for v in x], "explicacion": e}}
pathlib.Path(salida).write_text(json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
print(json.dumps({k: res[k] for k in ("alpha", "f1_validacion", "linea_base")}, ensure_ascii=False))
print("prueba", met["f1_macro"], met["sensibilidad"], met["exactitud"], met["log_loss"])
print("P", [round(p, 6) for p in e["probabilidades"]], e["nivel"], [round(s, 4) for s in e["puntaje"]])

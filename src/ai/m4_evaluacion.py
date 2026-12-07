"""Módulo M4: selección de alpha y evaluación (RF-04, RF-08; Capítulo 3, apartado 3.2.1)."""
import numpy as np
from dataclasses import dataclass, asdict
from sklearn.metrics import f1_score, accuracy_score, recall_score, precision_score, confusion_matrix
from .variables import CLASES, OBJETIVO, REJILLA_ALPHA, UMBRAL_F1_MACRO, UMBRAL_SENS_ALTO
from .m2_preprocesamiento import Codificador
from .m3_modelo import ModeloNBCategorico


@dataclass
class Metricas:
    exactitud: float
    f1_macro: float
    sensibilidad: dict
    precision: dict
    log_loss: float
    matriz_confusion: list
    f1_validacion: float = 0.0

    def cumple_rnf01(self):
        return self.f1_macro >= UMBRAL_F1_MACRO and self.sensibilidad["Alto"] >= UMBRAL_SENS_ALTO

    def a_dict(self):
        return asdict(self)


class Evaluador:
    def __init__(self, rejilla=None):
        self.rejilla_alpha = list(rejilla or REJILLA_ALPHA)

    def seleccionar_alpha(self, d_ent, d_val):
        """Ecuación 7: alpha* = argmax F1-macro en validación, con el modelo entrenado solo con D_ent."""
        cod = Codificador().ajustar(d_ent)
        Xe, Xv = cod.transformar(d_ent), cod.transformar(d_val)
        traza, mejor = [], None
        for a in self.rejilla_alpha:
            m = ModeloNBCategorico(a, cod.n_categorias).entrenar(Xe, d_ent[OBJETIVO])
            f1 = f1_score(d_val[OBJETIVO], m.predecir(Xv), average="macro")
            traza.append({"alpha": a, "f1_macro_validacion": round(float(f1), 4)})
            if mejor is None or f1 > mejor[1] + 1e-12:
                mejor = (a, float(f1))
        return mejor[0], mejor[1], traza

    def evaluar(self, modelo, cod, d_prueba):
        X = cod.transformar(d_prueba); y = d_prueba[OBJETIVO]
        proba = modelo.predecir_proba(X); pred = modelo.predecir(X)
        return Metricas(
            exactitud=round(float(accuracy_score(y, pred)), 4),
            f1_macro=round(float(f1_score(y, pred, average="macro")), 4),
            sensibilidad={c: round(float(recall_score(y, pred, labels=[c], average="macro")), 4) for c in CLASES},
            precision={c: round(float(precision_score(y, pred, labels=[c], average="macro", zero_division=0)), 4) for c in CLASES},
            # Pérdida logarítmica: -(1/n) * suma ln p(clase real); columnas de proba en el orden Alto, Medio, Bajo
            log_loss=round(float(-np.mean(np.log(np.clip(proba[np.arange(len(y)), [CLASES.index(c) for c in y]], 1e-15, 1)))), 4),
            matriz_confusion=confusion_matrix(y, pred, labels=CLASES).tolist())

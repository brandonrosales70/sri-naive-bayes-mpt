"""Módulo M3: Naive Bayes Categórico con suavizado aditivo (Capítulo 3, Ecuaciones 1, 2 y 6)."""
import numpy as np
from sklearn.naive_bayes import CategoricalNB
from .variables import CLASES, ENTRADAS


class ModeloNBCategorico:
    def __init__(self, alpha, n_categorias):
        self.alpha = alpha
        self.n_categorias = list(n_categorias)
        self.clf = CategoricalNB(alpha=alpha, min_categories=self.n_categorias)

    def entrenar(self, X, y):
        self.clf.fit(X, y)
        self.orden = [list(self.clf.classes_).index(c) for c in CLASES]  # Alto, Medio, Bajo
        return self

    def predecir_proba(self, X):
        """Probabilidades en el orden Alto, Medio, Bajo."""
        return self.clf.predict_proba(X)[:, self.orden]

    def predecir(self, X):
        return np.array(CLASES)[self.predecir_proba(X).argmax(1)]

    def explicar(self, x):
        """Desarrollo término a término de la Ecuación 1 para un vector codificado x (20 enteros)."""
        lp = self.clf.class_log_prior_[self.orden]
        filas = []
        for j, v in enumerate(x):
            lv = self.clf.feature_log_prob_[j][self.orden, int(v)]
            filas.append({"variable": ENTRADAS[j], "codigo": int(v),
                          "conteos": self.clf.category_count_[j][self.orden, int(v)].tolist(),
                          "log_verosimilitud": lv.tolist()})
        puntaje = lp + sum(np.array(f["log_verosimilitud"]) for f in filas)
        p = np.exp(puntaje - puntaje.max()); p = p / p.sum()
        return {"clases": CLASES, "conteo_clase": self.clf.class_count_[self.orden].tolist(),
                "log_priori": lp.tolist(), "terminos": filas, "puntaje": puntaje.tolist(),
                "probabilidades": p.tolist(), "nivel": CLASES[int(p.argmax())]}

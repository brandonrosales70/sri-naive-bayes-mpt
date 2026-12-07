"""Módulo M2: derivación de las 20 variables y codificación (RF-03; Capítulo 4, apartado 4.2.3)."""
import math
import numpy as np
import pandas as pd
from sklearn.preprocessing import OrdinalEncoder, KBinsDiscretizer
from .variables import NOMINALES, CONTADORES, N_INTERVALOS, DIAS


def franja_horaria(hora):
    if 8 <= hora < 10:
        return "Apertura (8-10)"
    if 10 <= hora < 13:
        return "Media mañana (10-13)"
    if 13 <= hora < 16:
        return "Tarde (13-16)"
    if 16 <= hora < 17:
        return "Cierre (16-17)"
    return "Fuera de horario"


def variables_calendario(fecha, feriados):
    """Siete variables derivadas de la fecha y hora de registro (reglas verificadas en el registro)."""
    f = pd.Timestamp(fecha)
    return {
        "dia_semana": DIAS[f.weekday()],
        "franja_horaria": franja_horaria(f.hour),
        "mes": str(f.month),
        "semana_mes": str(math.ceil(f.day / 7)),
        "fin_de_semana": str(int(f.weekday() >= 5)),
        "feriado": str(int(f.strftime("%Y-%m-%d") in feriados)),
        "cierre_mes": str(int(f.day >= 25)),
    }


def contadores(con, fecha, area, sistema, tipo):
    """Incidentes previos del mismo área y sistema (7 días) y del mismo tipo (30 días)."""
    f = pd.Timestamp(fecha)
    t = f.strftime("%Y-%m-%d %H:%M:%S")
    d7 = (f - pd.Timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")
    d30 = (f - pd.Timedelta(days=30)).strftime("%Y-%m-%d %H:%M:%S")
    q = ("SELECT COUNT(*) FROM (SELECT fecha_registro, area, sistema, tipo_incidente FROM incidente_historico "
         "UNION ALL SELECT t.fecha_registro, t.area, t.sistema, COALESCE(a.tipo_incidente,'') FROM ticket t "
         "LEFT JOIN asunto a ON a.asunto_limpio = t.asunto_limpio) WHERE fecha_registro < ? AND fecha_registro >= ? AND {} = ?")
    n_area = con.execute(q.format("area"), (t, d7, area)).fetchone()[0]
    n_sis = con.execute(q.format("sistema"), (t, d7, sistema)).fetchone()[0]
    n_tipo = con.execute(q.format("tipo_incidente"), (t, d30, tipo)).fetchone()[0] if tipo else 0
    return {"n_inc_area_7d": int(n_area), "n_inc_sistema_7d": int(n_sis), "n_inc_tipo_30d": int(n_tipo)}


class Codificador:
    """x1..x17: código ordinal por variable (categoría reservada k_j - 1 para valores no vistos);
    x18..x20: intervalo 0..4 según los cuantiles del conjunto de entrenamiento."""

    def ajustar(self, df):
        self.oe = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1).fit(
            df[NOMINALES].astype(str))
        self.kb = KBinsDiscretizer(n_bins=N_INTERVALOS, encode="ordinal", strategy="quantile",
                                   quantile_method="averaged_inverted_cdf").fit(df[CONTADORES].astype(float))
        self.categorias = {c: list(map(str, cats)) for c, cats in zip(NOMINALES, self.oe.categories_)}
        self.cortes = {c: [float(x) for x in e] for c, e in zip(CONTADORES, self.kb.bin_edges_)}
        self.n_categorias = [len(c) + 1 for c in self.oe.categories_] + [int(n) for n in self.kb.n_bins_]
        return self

    def transformar(self, df):
        a = self.oe.transform(df[NOMINALES].astype(str))
        filas, cols = np.where(a < 0)
        a[filas, cols] = np.array(self.n_categorias[:len(NOMINALES)])[cols] - 1
        b = self.kb.transform(df[CONTADORES].astype(float))
        return np.hstack([a, b]).astype(int)

    def no_vistas(self, df):
        a = self.oe.transform(df[NOMINALES].astype(str))
        return [NOMINALES[j] for j in np.where(a[0] < 0)[0]]

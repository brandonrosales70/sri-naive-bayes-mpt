"""Pruebas unitarias del núcleo (Capítulo 5, apartado 5.6.3)."""
import math
import numpy as np
import pandas as pd
import pytest
from ai.variables import ENTRADAS, CLASES, NOMINALES
from ai.m2_preprocesamiento import franja_horaria, variables_calendario, Codificador
from ai.m3_modelo import ModeloNBCategorico
from ai.m4_evaluacion import Evaluador, Metricas


@pytest.mark.parametrize("hora,esperada", [(7, "Fuera de horario"), (8, "Apertura (8-10)"), (9, "Apertura (8-10)"),
                                           (10, "Media mañana (10-13)"), (12, "Media mañana (10-13)"), (13, "Tarde (13-16)"),
                                           (15, "Tarde (13-16)"), (16, "Cierre (16-17)"), (17, "Fuera de horario")])
def test_franja_horaria_limites(hora, esperada):
    assert franja_horaria(hora) == esperada


def test_variables_calendario():
    v = variables_calendario("2025-07-29 16:40", {"2025-07-29"})
    assert v == {"dia_semana": "martes", "franja_horaria": "Cierre (16-17)", "mes": "7", "semana_mes": "5",
                 "fin_de_semana": "0", "feriado": "1", "cierre_mes": "1"}
    assert variables_calendario("2025-03-07 08:00", set())["semana_mes"] == "1"
    assert variables_calendario("2025-03-08 08:00", set())["semana_mes"] == "2"
    assert variables_calendario("2025-03-08 08:00", set())["fin_de_semana"] == "1"


def test_reglas_derivacion_coinciden_con_registro(datos):
    """Las siete variables de calendario recalculadas desde fecha_registro coinciden con el registro."""
    muestra = datos.sample(500, random_state=42)
    fer = set(pd.to_datetime(datos.loc[datos.feriado.astype(str) == "1", "fecha_registro"]).dt.strftime("%Y-%m-%d"))
    for _, f in muestra.iterrows():
        v = variables_calendario(f.fecha_registro, fer)
        for k, val in v.items():
            assert val == str(f[k]), (f.id_incidente, k, val, f[k])


def test_codificador_categoria_reservada(datos):
    ent = datos[datos.conjunto == "entrenamiento"]
    cod = Codificador().ajustar(ent)
    fila = ent.iloc[[0]].copy(); fila["area"] = "Área inexistente"
    x = cod.transformar(fila)
    j = ENTRADAS.index("area")
    assert x[0, j] == cod.n_categorias[j] - 1 == len(cod.categorias["area"])
    assert cod.no_vistas(fila) == ["area"]


def test_cortes_de_intervalos_son_cuantiles(datos):
    ent = datos[datos.conjunto == "entrenamiento"]
    cod = Codificador().ajustar(ent)
    for c, cortes in cod.cortes.items():
        q = np.percentile(ent[c].astype(float), [0, 20, 40, 60, 80, 100], method="averaged_inverted_cdf")
        assert np.allclose(cortes, q), c


def test_laplace_manual_igual_a_scikit_learn(datos):
    """Ecuación 2 del capítulo 3: (N_jkc + α) / (N_c + α·k_j); Ecuación 1 por suma de logaritmos y softmax."""
    ent = datos[datos.conjunto == "entrenamiento"]
    cod = Codificador().ajustar(ent); X = cod.transformar(ent); y = ent.nivel_riesgo.values
    m = ModeloNBCategorico(0.25, cod.n_categorias).entrenar(X, y)
    x = X[7]
    lp = np.log(np.array([(y == c).sum() for c in CLASES]) / len(y))
    for j in range(len(ENTRADAS)):
        for i, c in enumerate(CLASES):
            n_jkc = ((y == c) & (X[:, j] == x[j])).sum()
            lp[i] += math.log((n_jkc + 0.25) / ((y == c).sum() + 0.25 * cod.n_categorias[j]))
    p = np.exp(lp - lp.max()); p /= p.sum()
    assert np.allclose(p, m.predecir_proba(X[[7]])[0], atol=1e-12)
    e = m.explicar(x)
    assert np.allclose(e["probabilidades"], p) and np.allclose(e["puntaje"], lp)


def test_seleccion_alpha_reproducible(datos):
    d = {c: datos[datos.conjunto == c].reset_index(drop=True) for c in ("entrenamiento", "validacion")}
    a1 = Evaluador().seleccionar_alpha(d["entrenamiento"], d["validacion"])
    a2 = Evaluador().seleccionar_alpha(d["entrenamiento"], d["validacion"])
    assert a1 == a2 and a1[0] == 0.25 and round(a1[1], 4) == 0.7058


def test_regla_de_activacion():
    base = dict(exactitud=0.7, precision={}, log_loss=0.7, matriz_confusion=[])
    assert Metricas(f1_macro=0.65, sensibilidad={"Alto": 0.75}, **base).cumple_rnf01()
    assert not Metricas(f1_macro=0.6499, sensibilidad={"Alto": 0.80}, **base).cumple_rnf01()
    assert not Metricas(f1_macro=0.70, sensibilidad={"Alto": 0.7499}, **base).cumple_rnf01()


def test_metricas_de_la_version_entrenada(app_entrenada):
    _, _, _, r = app_entrenada
    m = r["metricas"]
    assert r["alpha"] == 0.25 and r["estado"] == "ACTIVA"
    assert (m["f1_macro"], m["sensibilidad"]["Alto"], m["exactitud"], m["log_loss"]) == (0.6994, 0.8029, 0.7285, 0.7185)
    assert m["n"] == {"entrenamiento": 5823, "validacion": 1157, "prueba": 1186}

# Formalización del modelo: ecuación → pseudocódigo → código

## 1. Dominios

- Clases: C = {Alto, Medio, Bajo}.
- Entrada: x = (x₁, …, x₂₀), con xⱼ ∈ {0, 1, …, Kⱼ − 1} ⊂ ℤ (código entero de cada variable).
  - x₁ a x₁₇ (nominales): Kⱼ = número de categorías vistas en entrenamiento + 1. El último código (Kⱼ − 1) es la
    categoría reservada para valores no vistos.
  - x₁₈ a x₂₀ (contadores de 7 y 30 días): Kⱼ = 5 intervalos definidos por los cuantiles 0, 20, 40, 60, 80 y 100 %
    del conjunto de entrenamiento.
- Parámetro: α ∈ A = {0,01; 0,05; 0,1; 0,25; 0,5; 1; 2; 5; 10; 20; 50; 100}.
- Datos: D_ent (5823), D_val (1157), D_prueba (1186) según la columna `conjunto`.

## 2. Ecuaciones

Probabilidad a priori y verosimilitud con suavizado aditivo (Laplace):

```
P(c) = N_c / N                                                (a)
P(xⱼ = v | c) = (N_jvc + α) / (N_c + α·Kⱼ)                    (b)
```

Puntaje y decisión (independencia condicional de las variables dada la clase):

```
s_c(x) = log P(c) + Σ_{j=1}^{20} log P(xⱼ | c)                (c)
P(c | x) = exp(s_c(x)) / Σ_k exp(s_k(x))                      (d)
ĉ(x) = argmax_c P(c | x);   alerta ⇔ P(Alto | x) ≥ 0,50       (e)
```

Selección de α y regla de activación (RNF-01):

```
α* = argmax_{α ∈ A} F1_macro(D_val; modelo entrenado con D_ent y α)        (f)
F1_macro = (1/3) Σ_c 2·P_c·R_c / (P_c + R_c)                               (g)
activar ⇔ F1_macro(D_prueba) ≥ 0,65  y  R_Alto(D_prueba) ≥ 0,75           (h)
```

## 3. Pseudocódigo

```
FUNCIÓN Entrenar(D, α):
    cod ← AjustarCodificador(D)                        // M2: categorías y cortes por cuantiles
    X ← Codificar(D, cod);  y ← D.nivel_riesgo
    PARA cada clase c:  N_c ← |{i : yᵢ = c}|
    PARA cada variable j, valor v, clase c:  N_jvc ← |{i : X_ij = v y yᵢ = c}|
    PARA cada j, v, c:  logP[j][c][v] ← log((N_jvc + α) / (N_c + α·Kⱼ))     // (b)
    logPrior[c] ← log(N_c / N)                                              // (a)
    RETORNAR (cod, logPrior, logP)

FUNCIÓN Predecir(modelo, ticket):
    x ← Codificar(DerivarVariables(ticket), modelo.cod)                     // M2
    PARA cada clase c:  s[c] ← logPrior[c] + Σ_j logP[j][c][x_j]            // (c)
    p ← exp(s − max(s)) / Σ exp(s − max(s))                                 // (d), estable
    RETORNAR (argmax p, p, p[Alto] ≥ 0,50)                                  // (e)

FUNCIÓN SeleccionarYActivar(D_ent, D_val, D_prueba):
    PARA cada α en A:  f1[α] ← F1_macro(D_val, Entrenar(D_ent, α))          // (f)
    α* ← argmax f1
    modelo ← Entrenar(D_ent ∪ D_val, α*)
    m ← Métricas(D_prueba, modelo)                                          // (g)
    estado ← ACTIVA si m.F1 ≥ 0,65 y m.R_Alto ≥ 0,75; si no RECHAZADA       // (h)
    RETORNAR (modelo, m, estado)
```

## 4. Correspondencia con el código

| Ecuación / paso | Código |
|---|---|
| Codificación y categoría reservada | `src/ai/m2_preprocesamiento.py` → `Codificador.ajustar`, `Codificador.transformar` |
| Variables de calendario y contadores | `variables_calendario`, `contadores` (consulta SQL de 7 y 30 días) |
| (a), (b) | `src/ai/m3_modelo.py` → `ModeloNBCategorico.entrenar` (`CategoricalNB(alpha, min_categories=Kⱼ)`) |
| (c), (d) | `ModeloNBCategorico.predecir_proba`; desarrollo término a término en `ModeloNBCategorico.explicar` |
| (e) | `src/erp/servicio.py` → `ServicioPrediccion.predecir` (`UMBRAL_ALERTA = 0.50`) |
| (f) | `src/ai/m4_evaluacion.py` → `Evaluador.seleccionar_alpha` |
| (g) | `Evaluador.evaluar` (F1 macro, sensibilidad, precisión, pérdida logarítmica, matriz de confusión) |
| (h) | `Metricas.cumple_rnf01` y `ServicioModelo.entrenar` (estado de `version_modelo`) |

Verificación: `tests/test_nucleo.py` comprueba que (b) calculada a mano coincide con scikit-learn hasta 1e-12 y que
las métricas de prueba son las de la tesis (F1 macro 0,6994; sensibilidad Alto 0,8029).

## 5. Complejidad

Sea n el número de tickets de entrenamiento, d = 20 variables, C = 3 clases y K = máx Kⱼ.

| Operación | Tiempo | Memoria |
|---|---|---|
| Entrenar (conteos (a) y (b)) | O(n·d) | O(d·K·C) para la tabla de probabilidades |
| Predecir un ticket ((c) a (e)) | O(d·C) = 60 sumas, independiente de n | O(d·C) |
| Seleccionar α (f) | O(|A|·(n·d + n_val·d·C)) = 12 entrenamientos | O(d·K·C) |
| Contadores de un ticket | O(log N + m) con el índice `ix_hist_fecha` (m = incidentes en la ventana) | O(1) |

El costo de predicción no crece con el historial, lo que explica tiempos de respuesta de milisegundos (RNF-02).

## 6. Relación con la base de datos

- `incidente_historico` y `asunto` alimentan los contadores de M2 (ventanas de 7 y 30 días antes de la fecha del ticket).
- `version_modelo` guarda α*, el estado de (h) y la ruta del archivo `.joblib` con `cod`, `logPrior` y `logP`.
- `metricas` guarda el resultado de (g) para cada versión.
- `prediccion` guarda p y la alerta de (e); `auditoria` guarda la entrada x y el resultado con la versión y el usuario.

Cada tabla almacena una entrada o salida de una ecuación, así que la documentación y el código se corresponden uno a uno.

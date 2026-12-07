# SRI: Sistema de predicción del nivel de riesgo de incidentes

Modelo de Machine Learning basado en **Naive Bayes** para predecir incidentes en los sistemas informáticos de la
**Municipalidad Provincial de Tarma** (tesis de Brandon Derby Rosales Montes, Universidad Católica Sedes Sapientiae).

Aplicación web que, al registrar un ticket de incidente, predice su nivel de riesgo (Alto, Medio o Bajo) con un
clasificador Naive Bayes categórico, explica la predicción, prioriza la bandeja del técnico y deja trazabilidad de
cada predicción. Metodología de desarrollo: RUP con modelos UML.

| Resultado verificado (conjunto de prueba, 1186 tickets) | Valor |
|---|---|
| F1 macro / exactitud | 0,6994 / 0,7285 |
| Sensibilidad de la clase Alto | 0,8029 |
| Pérdida logarítmica | 0,7185 |
| α seleccionado (validación) | 0,25 |

## 1. Arquitectura

Arquitectura **en capas** (capítulo 5 de la tesis): la interfaz web solo llama a la API REST; la API usa los
servicios; los servicios orquestan los módulos M1 a M5; la capa de datos guarda la base SQLite, los modelos y el log.

```
┌──────────────────────────────────────────────────────────────┐
│ Presentación   src/erp/static/ (HTML5 + CSS3 + JavaScript)   │  navegador del técnico / jefe
├──────────────────────────────────────────────────────────────┤
│ API REST       src/erp/api.py (Flask Blueprint, JSON, token) │  12 rutas /api/...
├──────────────────────────────────────────────────────────────┤
│ Servicios      src/erp/servicio.py                           │  ServicioRegistro, ServicioModelo,
│                src/erp/auth.py, src/erp/m5_auditoria.py      │  ServicioPrediccion, M5 auditoría
├──────────────────────────────────────────────────────────────┤
│ Núcleo IA      src/ai/ (sin Flask, sin BD, sin print)        │  M1 validación, M2 preprocesamiento,
│                                                              │  M3 Naive Bayes, M4 evaluación
├──────────────────────────────────────────────────────────────┤
│ Datos          data/runtime/ (sri.db, modelos/*.joblib,      │  SQLite 3, joblib, log
│                registros/, logs/)  ·  config/dominios.json   │
└──────────────────────────────────────────────────────────────┘
```

Patrones de diseño usados (detalle en [docs/arquitectura.md](docs/arquitectura.md)): capas, *Application Factory*
(`create_app`), *Blueprint* para el enrutamiento, capa de servicios (*Service Layer*) como fachada de M1 a M5,
*Adapter* (`ModeloNBCategorico` envuelve a `CategoricalNB`), *Decorator* (`@requiere` para control de acceso por rol)
y objetos de transferencia de datos (`Metricas`, `ResultadoValidacion`).

## 2. Modelo (núcleo de la solución)

Naive Bayes categórico con suavizado aditivo de Laplace sobre 20 variables conocidas al registrar el ticket
(10 del ticket, 7 de calendario y 3 contadores discretizados en 5 intervalos por cuantiles). Se excluyen 6 campos
por fuga de información (subcategoría, elemento, tipo de incidente, prioridad, reabierto y escalado).

```
P(x_j = v | c) = (N_jvc + α) / (N_c + α·K_j)
ĉ = argmax_c [ log P(c) + Σ_j log P(x_j | c) ]
α* = argmax_α F1-macro(validación),   α ∈ {0,01; 0,05; 0,1; 0,25; 0,5; 1; 2; 5; 10; 20; 50; 100}
```

La formalización completa (ecuación → pseudocódigo → código, complejidad y relación con la base de datos) está en
[docs/formalizacion_naive_bayes.md](docs/formalizacion_naive_bayes.md). Una versión nueva del modelo solo se activa si
cumple el RNF-01: F1 macro ≥ 0,65 y sensibilidad Alto ≥ 0,75.

## 3. Estructura del repositorio

```
sri-naive-bayes-mpt/
├── README.md                  este archivo
├── .gitignore                 excluye .venv, .env, datos institucionales, modelos y evidencias
├── .env.ejemplo               plantilla de configuración (copiar como .env)
├── requirements.txt           dependencias con versión exacta (==)
├── requirements-ui.txt        opcional: Playwright para la prueba automática de la interfaz
├── Dockerfile                 opcional: entorno reconstruible en un contenedor
├── pytest.ini                 configuración de pytest
├── servir.py                  arranque del servidor (Waitress)
├── gestionar.py               comandos: generar-dominios, crear-usuario
├── config/dominios.json       catálogos de valores admitidos (áreas, sistemas, etc.)
├── data/
│   ├── README.md              qué datos van aquí y por qué no se publican
│   ├── raw/                   registro institucional .xlsx (NO se sube a GitHub)
│   └── runtime/               base de datos y modelos que crea la aplicación (NO se sube)
├── docs/                      arquitectura, formalización, pruebas, despliegue y guía de Git
├── notebooks/                 exploración del registro y del parámetro α (Jupyter)
├── src/
│   ├── ai/                    núcleo de IA: variables, M1, M2, M3, M4
│   └── erp/                   sistema web de gestión: app Flask, API, servicios, auth, BD, M5, interfaz
├── tests/                     26 pruebas unitarias y de API (pytest)
└── scripts/                   pruebas funcionales, no funcionales, interfaz y corrida del capítulo 4
```

## 4. Instalación y ejecución (Windows 10/11)

Requisitos: Python 3.13 de 64 bits, Git y el registro institucional
`dataset_incidentes_mpt_tarma_ampliado.xlsx`.

```bat
git clone https://github.com/<usuario>/sri-naive-bayes-mpt.git
cd sri-naive-bayes-mpt
py -3.13 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
copy .env.ejemplo .env
REM copiar el registro en data\raw\dataset_incidentes_mpt_tarma_ampliado.xlsx
python gestionar.py generar-dominios data\raw\dataset_incidentes_mpt_tarma_ampliado.xlsx
python gestionar.py crear-usuario jefe.informatica "Jefe de la Oficina de Informática" JEFE
python gestionar.py crear-usuario tecnico.agt01 "Técnico de soporte AGT-01" TECNICO
python servir.py
```

Luego abra <http://localhost:8080/>. Con el jefe: «Cargar registro» → «Modelo y métricas» → «Reentrenar».
Con el técnico: «Registrar ticket» y «Bandeja priorizada». En Linux use `python3.13 -m venv .venv` y
`source .venv/bin/activate`.

## 5. Pruebas

```bat
python -m pytest -v --cov=src                       REM 26 pruebas unitarias y de API
python scripts\ejecutar_evidencias.py data\raw\dataset_incidentes_mpt_tarma_ampliado.xlsx
```

El segundo comando ejecuta todas las pruebas de la tesis sobre una base temporal y guarda las evidencias en
`evidencias/<fecha_hora>/`. Detalle y resultados esperados en [docs/pruebas.md](docs/pruebas.md).

## 6. Reproducibilidad

- Versiones exactas en `requirements.txt` (verificado con Python 3.13, scikit-learn 1.9.1, NumPy 2.5.5, pandas 3.1.2,
  Flask 3.1.1, Waitress 3.0.2 y SQLite 3).
- `CategoricalNB` es determinista: no usa semilla. La semilla 42 solo se usa para tomar muestras en las pruebas
  (`random_state=42`).
- La partición entrenamiento/validación/prueba (5823/1157/1186) viene fijada en la columna `conjunto` del registro.

## 7. Datos y confidencialidad

El registro de incidentes pertenece a la Municipalidad Provincial de Tarma y no se publica en este repositorio
(ver [data/README.md](data/README.md)). Las contraseñas se guardan solo como hash y nunca se escriben en archivos.

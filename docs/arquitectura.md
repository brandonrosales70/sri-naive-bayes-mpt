# Arquitectura, patrones de diseño y calidad (ISO/IEC 25010)

## 1. Vista de capas y componentes

| Capa | Componente (archivo) | Responsabilidad | Requisitos |
|---|---|---|---|
| Presentación | `src/erp/static/index.html`, `app.js`, `styles.css` | Interfaz de una página: sesión, carga, perfil, modelo, ticket, bandeja, trazabilidad | RF-01 a RF-09, RNF-04 |
| API REST | `src/erp/api.py` (Blueprint `/api`) | 12 rutas JSON; valida la entrada y devuelve 200, 401, 403 o 422 | RNF-03, RNF-05, RNF-06 |
| Servicios | `src/erp/servicio.py` | `ServicioRegistro` (CU-01, CU-02), `ServicioModelo` (CU-03), `ServicioPrediccion` (CU-04, CU-05, CU-09) | RF-01 a RF-09 |
| Seguridad | `src/erp/auth.py` | Hash de contraseñas, token con vencimiento, control de acceso por rol | RNF-06 |
| Núcleo IA | `src/ai/m1_validacion.py` | M1: valida columnas y dominios del registro | RF-01 |
| | `src/ai/m2_preprocesamiento.py` | M2: deriva las 7 variables de calendario y los 3 contadores; codifica las 20 entradas | RF-03 |
| | `src/ai/m3_modelo.py` | M3: Naive Bayes categórico, probabilidades y explicación término a término | RF-05, RF-06 |
| | `src/ai/m4_evaluacion.py` | M4: selección de α y métricas; regla de activación RNF-01 | RF-04, RF-08 |
| Auditoría | `src/erp/m5_auditoria.py` | M5: registro de entrada, resultado, versión y usuario de cada predicción | RF-09 |
| Datos | `src/erp/db.py`, `data/runtime/` | 11 tablas SQLite, modelos `.joblib`, registros cargados, log | RNF-05 |
| Configuración | `src/erp/config.py`, `.env` | Rutas y parámetros fuera del código | RNF-06, RNF-08 |

Regla de dependencia: cada capa solo usa la de abajo. El paquete `src/ai` no importa Flask ni SQLite, no imprime y
no lee archivos de configuración: recibe tablas y devuelve números. Por eso se prueba aislado (`tests/test_nucleo.py`).

## 2. Patrones de diseño

| Patrón | Dónde | Para qué |
|---|---|---|
| Arquitectura en capas | `src/erp` sobre `src/ai` | Probar el núcleo sin la interfaz y atender a varios técnicos desde el navegador |
| Application Factory | `erp.create_app()` | Crear la aplicación con otra configuración (pruebas con base temporal, producción con `.env`) |
| Blueprint / Front Controller | `erp.api.bp` | Concentrar las rutas `/api/...` y el manejo uniforme de errores (`ErrorValidacion` → 422) |
| Service Layer (fachada) | `ServicioRegistro`, `ServicioModelo`, `ServicioPrediccion` | Ocultar a la API el detalle de M1 a M5 y de la base de datos |
| Adapter | `ai.m3_modelo.ModeloNBCategorico` | Adaptar `CategoricalNB` al orden de clases Alto, Medio, Bajo y añadir la explicación; cambiar de variante solo modifica M3 |
| Decorator | `@requiere("JEFE")` en `erp.auth` | Aplicar autenticación y rol a cada ruta sin repetir código |
| Data Transfer Object | `Metricas`, `ResultadoValidacion` (dataclasses) | Mover resultados entre capas en una estructura tipada y serializable |
| Repositorio de auditoría | `erp.m5_auditoria.RegistroAuditoria` | Encapsular las consultas de trazabilidad |
| Máquina de estados | `version_modelo.estado` | CANDIDATA → ACTIVA o RECHAZADA; ACTIVA → RETIRADA cuando otra la reemplaza |

## 3. Correspondencia con ISO/IEC 25010

| Característica (ISO/IEC 25010) | RNF | Cómo se cumple en el código | Cómo se verifica |
|---|---|---|---|
| Adecuación funcional | RNF-01 | `Metricas.cumple_rnf01()` decide si una versión queda ACTIVA | `tests/test_nucleo.py`, `scripts/flujos_estados.py` |
| Eficiencia de desempeño | RNF-02 | Modelo en memoria; predicción O(d·C); servidor Waitress con 8 hilos | `scripts/pruebas_rnf.py` (p95 con 1 y 15 usuarios, memoria) |
| Compatibilidad | RNF-03 | API JSON que usa el mismo M3 que el núcleo | `scripts/pruebas_rnf.py` (0 diferencias en 1186 tickets) |
| Usabilidad (capacidad de interacción en la edición 2023) | RNF-04 | Formulario con listas desplegables; predicción en 3 interacciones | `scripts/caso_real_ui.py` (capturas) |
| Fiabilidad | RNF-05 | Validación de cada campo; categoría reservada para valores no vistos; entrenamiento determinista | `scripts/pruebas_rnf.py` (50 entradas anómalas), `scripts/flujos_estados.py` |
| Seguridad | RNF-06 | Hash de contraseñas (Werkzeug), token con vencimiento, roles, autoría en cada predicción, `.env` fuera de Git | `tests/test_api.py`, `scripts/pruebas_rnf.py` (401/403) |
| Mantenibilidad | RNF-07 | 5 módulos con una responsabilidad cada uno; núcleo sin dependencias de la web | `pytest --cov=src` (cobertura ≥ 70 %) |
| Portabilidad (flexibilidad en la edición 2023) | RNF-08 | Python + Waitress + SQLite funcionan igual en Windows y Linux; versiones exactas | Instalación en Windows siguiendo el README (≤ 15 min) |

Los requisitos se redactaron según ISO/IEC/IEEE 29148 (capítulo 3 de la tesis).

## 4. Modelo de datos

Tablas (`src/erp/db.py`): `usuario`, `sesion`, `carga_registro`, `incidente_historico`, `asunto`, `feriado`,
`version_modelo`, `metricas`, `ticket`, `prediccion`, `auditoria`. Relaciones principales:

```
usuario 1──* sesion
usuario 1──* carga_registro 1──* incidente_historico
carga_registro 1──* version_modelo 1──1 metricas
usuario 1──* ticket 1──* prediccion *──1 version_modelo
prediccion 1──1 auditoria
```

El modelo entrenado no se guarda en la base: se serializa en `data/runtime/modelos/modelo_vN.joblib` y la tabla
`version_modelo` guarda su ruta, α y estado.

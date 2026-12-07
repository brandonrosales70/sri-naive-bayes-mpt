# Carpeta de datos

| Carpeta | Contenido | ¿Se sube a GitHub? |
|---|---|---|
| `raw/` | Registro institucional `dataset_incidentes_mpt_tarma_ampliado.xlsx` (8166 tickets, enero 2024 a marzo 2026) | **No** |
| `runtime/` | Lo que crea la aplicación al ejecutarse: `sri.db`, `modelos/*.joblib`, `registros/`, `logs/sri.log` | **No** |

El registro pertenece a la Municipalidad Provincial de Tarma y contiene información institucional, por eso está
excluido en `.gitignore`. Para ejecutar el sistema, copie el archivo en `data/raw/` con ese nombre.

Hojas que usa el sistema:

- `vista_modelado`: 34 columnas, una fila por incidente, con la columna `conjunto` (entrenamiento, validacion, prueba).
- `dim_*`: catálogos de valores, que `python gestionar.py generar-dominios` convierte en `config/dominios.json`.

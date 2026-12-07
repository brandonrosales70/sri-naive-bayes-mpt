# Manual de despliegue del Sistema de predicción del nivel de riesgo de incidentes (SRI)

Versión del prototipo: 1.0 (7 de diciembre de 2026). Proyecto de tesis de Brandon Derby Rosales Montes (UCSS).

## 1. Requisitos del equipo servidor

| Recurso | Mínimo verificado | Recomendado |
|---|---|---|
| Procesador | 2 núcleos de 64 bits | AMD Ryzen 5 5600GT o equivalente |
| Memoria RAM | 4 GB (el proceso usa 186 MB con 15 usuarios) | 16 GB |
| Disco | 2 GB libres | SSD de 500 GB y disco externo de respaldo |
| Sistema operativo | Windows 10/11 de 64 bits o Linux | Windows 10/11 |
| Red | Red local de la municipalidad, puerto TCP 8080 abierto solo en la LAN | IP fija para el servidor |
| Software | Python 3.13 (probado con 3.13.18) | — |

Los usuarios solo necesitan un navegador actualizado (Chrome, Edge o Firefox); no se instala nada en sus computadoras.

## 2. Instalación (tiempo estimado: 15 minutos)

1. Instale Python 3.13 de 64 bits desde https://www.python.org/downloads/ y marque «Add python.exe to PATH».
2. Clone o copie la carpeta del proyecto `sri-naive-bayes-mpt/` en el servidor, por ejemplo en `D:\SRI\sri-naive-bayes-mpt`.
3. Abra una terminal en esa carpeta y cree el entorno virtual:

   ```
   py -3.13 -m venv .venv
   .venv\Scripts\activate          (Windows)   |   source .venv/bin/activate   (Linux)
   python -m pip install -r requirements.txt
   ```

   `requirements.txt` fija la versión exacta de cada dependencia (Flask 3.1.1, Waitress 3.0.2, scikit-learn 1.9.1, pandas 3.1.2, NumPy 2.5.5, openpyxl 3.1.5, joblib 1.6.0 y sus dependencias transitivas), de modo que el entorno se reconstruye igual en cualquier equipo.

## 3. Configuración fuera del código

Las rutas y parámetros no están escritos en el código: se leen de variables de entorno o del archivo `.env`.

1. Copie `.env.ejemplo` como `.env` y ajuste los valores. Las rutas relativas se toman desde la raíz del proyecto:

   | Variable | Uso | Valor por defecto |
   |---|---|---|
   | SRI_DATOS | Carpeta de datos del sistema (base, modelos, registros, log) | data/runtime |
   | SRI_BD, SRI_MODELOS, SRI_REGISTROS, SRI_LOG | Rutas propias, si se quieren separar | dentro de SRI_DATOS |
   | SRI_DOMINIOS | Catálogos de valores admitidos | config/dominios.json |
   | SRI_HORAS_TOKEN | Duración de la sesión en horas | 8 |
   | SRI_HOST | Interfaz de red: 127.0.0.1 (solo esta PC) o 0.0.0.0 (red local) | 127.0.0.1 |
   | SRI_PUERTO | Puerto HTTP | 8080 |

2. Genere los catálogos desde el libro institucional (hojas `dim_*`):

   ```
   python gestionar.py generar-dominios data\raw\dataset_incidentes_mpt_tarma_ampliado.xlsx
   ```

3. Cree las cuentas. Las contraseñas se piden por teclado y se guardan solo como hash; nunca se escriben en archivos:

   ```
   python gestionar.py crear-usuario jefe "Jefe de la Oficina de Informática" JEFE
   python gestionar.py crear-usuario tec01 "Técnico de soporte 01" TECNICO
   ```

## 4. Puesta en marcha

```
python servir.py
```

El servidor Waitress atiende en `http://localhost:8080/` con 8 hilos; con `SRI_HOST=0.0.0.0` también en `http://<IP-del-servidor>:8080/` para la red local. Para que inicie con Windows, cree una tarea en el Programador de tareas con el disparador «Al iniciar el sistema» y la acción `D:\SRI\sri-naive-bayes-mpt\.venv\Scripts\python.exe servir.py`, iniciada en la carpeta `D:\SRI\sri-naive-bayes-mpt`.

## 5. Primer uso

1. El jefe ingresa con su cuenta, abre «Cargar registro» y sube el libro `.xlsx` (hoja `vista_modelado`) o un `.csv` con las mismas columnas (CU-01).
2. En «Modelo y métricas» pulsa «Reentrenar» (CU-03). Si la versión cumple el RNF-01 queda ACTIVA.
3. Los técnicos ya pueden registrar tickets (CU-04) y ver su bandeja priorizada (CU-05).

## 6. Respaldo y mantenimiento

- Copie diariamente la carpeta `SRI_DATOS` al disco externo de respaldo (base de datos, modelos, registros y log) y pruebe una restauración cada mes (riesgo R-02).
- Cada mes, cargue el registro actualizado y reentrene (CU-01 y CU-03); revise en «Modelo y métricas» que la nueva versión siga cumpliendo el RNF-01.
- Aplique las actualizaciones de seguridad de Python dentro de la serie 3.13; antes de octubre de 2029, fin del soporte de Python 3.13, migre a una versión con soporte y vuelva a ejecutar las pruebas.

## 7. Verificación de la instalación

```
pip install -r requirements.txt
REM el registro debe estar en data\raw\dataset_incidentes_mpt_tarma_ampliado.xlsx (o defina SRI_REGISTRO_PRUEBA)
python -m pytest -v --cov=src
```

El resultado esperado es `26 passed` y una cobertura igual o superior al 70 %. El script `python scripts/ejecutar_evidencias.py <registro.xlsx>` ejecuta todas las pruebas de la tesis y `python scripts/corrida_paso_a_paso.py <registro.xlsx> INC-4237 salida.json` reproduce la ejecución paso a paso del capítulo 4.

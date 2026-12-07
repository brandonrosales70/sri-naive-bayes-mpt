# Pruebas del sistema (capítulo 5, apartado 5.6)

Todas se ejecutan con un solo comando, sobre una base temporal que no toca `data/runtime`:

```bat
python scripts\ejecutar_evidencias.py data\raw\dataset_incidentes_mpt_tarma_ampliado.xlsx
```

| Paso | Script | Qué prueba | Resultado esperado (tesis) |
|---|---|---|---|
| 1 | `pytest` (`tests/`) | 26 pruebas unitarias del núcleo (M2, M3, M4) y de la API (401, 403, 422, auditoría) | 26 passed; cobertura ≥ 70 % (87 %) |
| 2 | `scripts/pruebas_funcionales.py` | 31 casos de prueba por caso de uso (CU-01 a CU-09) | 31 de 31 «Conforme» |
| 3 | `scripts/corrida_paso_a_paso.py` | Cálculos del capítulo 4: traza de α, métricas, línea base y el incidente INC-4237 término a término | α = 0,25; F1 macro 0,6994 |
| 4 | `servir.py` | Arranque del servidor Waitress con 3 cuentas de prueba (contraseña aleatoria en cada corrida) | Responde en el puerto 8080 |
| 5 | `scripts/caso_real_ui.py` | Recorrido del caso real por la interfaz con 9 capturas y el reporte .xlsx (requiere `requirements-ui.txt`) | Capturas 01 a 08 |
| 6 | `scripts/pruebas_rnf.py` | RNF-02 (p95 con 1 y 15 usuarios, memoria), RNF-03 (API = M3), RNF-05 (50 entradas anómalas), RNF-06 (401/403) | p95 ≤ 100 ms y ≤ 1 s; 0 diferencias; 0 caídas |
| 7 | `scripts/flujos_estados.py` | Reentrenamiento con los mismos datos (reproducibilidad) y versión RECHAZADA con un registro reducido al 5 % | Métricas idénticas; estado RECHAZADA |

Las evidencias quedan en `evidencias/AAAAMMDD_HHMMSS/`: `pytest.txt`, `funcionales.json`, `corrida_INC-4237.json`,
`rnf.json`, `estados.json`, `capturas/`, `sri.log` y `resumen.json` (código de salida 0 en cada paso = correcto).

Los tiempos (RNF-02) dependen de la computadora: en la tesis se midieron en un Intel Xeon de 2,30 GHz con 4 núcleos.
En otra PC los valores cambian, pero deben seguir por debajo de los límites.

Solo las pruebas unitarias:

```bat
python -m pytest -v --cov=src --cov-report=term-missing
```

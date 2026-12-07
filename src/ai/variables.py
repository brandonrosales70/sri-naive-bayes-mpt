"""Definición única de las variables del modelo (Capítulo 3, Tabla 17; Capítulo 4, apartado 4.2)."""

NOMINALES = [
    "tipo_equipo", "procesador", "condicion", "sistema", "area", "canal",
    "alcance_usuarios", "impacto", "urgencia", "dia_semana", "franja_horaria",
    "mes", "semana_mes", "fin_de_semana", "feriado", "cierre_mes", "asunto_limpio",
]  # x1 a x17
CONTADORES = ["n_inc_area_7d", "n_inc_sistema_7d", "n_inc_tipo_30d"]  # x18 a x20
ENTRADAS = NOMINALES + CONTADORES  # 20 variables conocidas al registrar el ticket
OBJETIVO = "nivel_riesgo"
CLASES = ["Alto", "Medio", "Bajo"]
EXCLUIDAS = ["subcategoria", "elemento", "tipo_incidente", "prioridad", "reabierto", "escalado"]  # fuga (RT-01)
REJILLA_ALPHA = [0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0, 100.0]
N_INTERVALOS = 5
UMBRAL_F1_MACRO = 0.65      # RNF-01
UMBRAL_SENS_ALTO = 0.75     # RNF-01
UMBRAL_ALERTA = 0.50        # RF-07
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]

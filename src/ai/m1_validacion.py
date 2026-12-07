"""Módulo M1: validación de la estructura y del dominio del registro (RF-01, CU-01)."""
import json
from dataclasses import dataclass, field
import pandas as pd
from .variables import ENTRADAS, OBJETIVO, CONTADORES

COLUMNAS_SOPORTE = ["id_incidente", "fecha_registro", "tipo_incidente", "conjunto"]
HOJA = "vista_modelado"


@dataclass
class ResultadoValidacion:
    n_registros: int = 0
    n_validos: int = 0
    columnas_faltantes: list = field(default_factory=list)
    valores_fuera_dominio: list = field(default_factory=list)  # (fila, columna, valor)
    mensaje: str = ""

    def es_valido(self):
        return not self.columnas_faltantes and not self.valores_fuera_dominio and self.n_validos > 0

    def a_dict(self, max_obs=50):
        return {"valido": self.es_valido(), "n_registros": self.n_registros, "n_validos": self.n_validos,
                "columnas_faltantes": self.columnas_faltantes,
                "valores_fuera_dominio": self.valores_fuera_dominio[:max_obs],
                "total_fuera_dominio": len(self.valores_fuera_dominio), "mensaje": self.mensaje}


class ValidadorRegistro:
    """Comprueba columnas obligatorias y dominios definidos en config/dominios.json."""

    def __init__(self, ruta_dominios):
        self.diccionario = json.loads(open(ruta_dominios, encoding="utf-8").read())

    def leer(self, ruta):
        ruta = str(ruta)
        if ruta.lower().endswith(".csv"):
            return pd.read_csv(ruta)
        if ruta.lower().endswith(".xlsx"):
            return pd.read_excel(ruta, sheet_name=HOJA)
        raise ValueError("Formato no admitido: use .xlsx o .csv")

    def validar(self, df):
        r = ResultadoValidacion(n_registros=len(df))
        requeridas = ENTRADAS + [OBJETIVO] + COLUMNAS_SOPORTE
        r.columnas_faltantes = [c for c in requeridas if c not in df.columns]
        if r.columnas_faltantes:
            r.mensaje = "Falta la columna obligatoria: " + ", ".join(r.columnas_faltantes)
            return r
        malas = set()
        for col, dominio in self.diccionario.items():
            if col not in df.columns:
                continue
            permitidos = set(map(str, dominio))
            serie = df[col].astype(str)
            for i in df.index[~serie.isin(permitidos)]:
                r.valores_fuera_dominio.append((int(i) + 2, col, str(df.at[i, col])))
                malas.add(i)
        for col in CONTADORES:
            num = pd.to_numeric(df[col], errors="coerce")
            for i in df.index[num.isna() | (num < 0) | (num % 1 != 0)]:
                r.valores_fuera_dominio.append((int(i) + 2, col, str(df.at[i, col])))
                malas.add(i)
        fechas = pd.to_datetime(df["fecha_registro"], errors="coerce")
        for i in df.index[fechas.isna()]:
            r.valores_fuera_dominio.append((int(i) + 2, "fecha_registro", str(df.at[i, "fecha_registro"])))
            malas.add(i)
        r.n_validos = len(df) - len(malas)
        r.mensaje = (f"{r.n_validos} registros válidos, 0 observaciones" if r.es_valido()
                     else f"{len(r.valores_fuera_dominio)} valores fuera de dominio en {len(malas)} registros")
        return r

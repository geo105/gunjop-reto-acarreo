"""Perfilado inicial de la tabla ciclos: estructura, nulos, duplicados, categorías y continuidad temporal."""
from pathlib import Path
import numpy as np
import pandas as pd

pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 30)
pd.set_option("display.max_rows", 80)

D = Path(__file__).resolve().parents[1] / "data"
c = pd.read_csv(D / "ciclos.csv.gz", encoding="utf-8")

cols_fecha = ["llega_carguio", "sale_cargado", "llega_descarga", "sale_vacio", "fin"]
for k in cols_fecha:
    c[k] = pd.to_datetime(c[k], format="ISO8601")

print("Dimensiones:", c.shape)
print(c.dtypes.to_string())
print("\nNulos por columna:\n", c.isna().sum().to_string())
print(
    "\nDuplicados ciclo_id:",
    c.ciclo_id.duplicated().sum(),
    "| Filas duplicadas exactas:",
    c.drop(columns="ciclo_id").duplicated().sum(),
)

for col in ["camion", "turno", "pala", "carguio"]:
    print(f"\n{col}:\n", c[col].value_counts(dropna=False).to_string())

print("\nFrentes (top 30):\n", c.frente.value_counts().head(30).to_string())
print("\nDescargas (top 40):\n", c.descarga.value_counts().head(40).to_string())
print(f"\nOperadores distintos: {c.operador.nunique()}")

# Tonelaje e ingeniería inversa de la columna del despacho
c["dif_t"] = c.toneladas_reales - c.toneladas
c["x_inicial"] = (234.954 - c.toneladas) * 10.0
print(
    "\nResumen de tonelajes:\n",
    c[["toneladas", "x_inicial", "toneladas_reales", "dif_t"]]
    .describe(percentiles=[0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99])
    .round(3)
    .to_string(),
)
print("\nRazón total reales / despacho:", round(c.toneladas_reales.sum() / c.toneladas.sum(), 4))

# Tiempos por etapa del ciclo (minutos)
seg_a_min = lambda a, b: (c[b] - c[a]).dt.total_seconds() / 60.0
c["t_carga"] = seg_a_min("llega_carguio", "sale_cargado")
c["t_viaje_c"] = seg_a_min("sale_cargado", "llega_descarga")
c["t_descarga"] = seg_a_min("llega_descarga", "sale_vacio")
c["t_retorno"] = seg_a_min("sale_vacio", "fin")
c["t_ciclo"] = seg_a_min("llega_carguio", "fin")

print(
    "\nTiempos de etapa (min):\n",
    c[["t_carga", "t_viaje_c", "t_descarga", "t_retorno", "t_ciclo"]]
    .describe(percentiles=[0.01, 0.05, 0.5, 0.95, 0.99])
    .round(2)
    .to_string(),
)
for col in ["t_carga", "t_viaje_c", "t_descarga", "t_retorno", "t_ciclo"]:
    print(
        f"{col:12s} -> negativos: {(c[col] < 0).sum()} | ceros: {(c[col] == 0).sum()} | >120 min: {(c[col] > 120).sum()}"
    )

# Continuidad por camión: fin de un ciclo vs llegada_carguio del siguiente
c = c.sort_values(["camion", "llega_carguio"]).reset_index(drop=True)
c["gap_sig"] = (c.groupby("camion").llega_carguio.shift(-1) - c.fin).dt.total_seconds() / 60.0
print(
    "\nHueco entre fin y siguiente llegada (min):\n",
    c.gap_sig.describe(percentiles=[0.01, 0.05, 0.5, 0.95, 0.99]).round(2).to_string(),
)
print("Solapes (<-0.1 min):", (c.gap_sig < -0.1).sum(), "| Huecos >60 min:", (c.gap_sig > 60).sum())

c.to_pickle(D / "ciclos.pkl")

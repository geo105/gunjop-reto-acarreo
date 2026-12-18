"""Perfilado de telemetría: cobertura horaria, salud del caudalímetro por camión,
reinicios del contador acumulado y ralentí ponderado por tiempo real (dt)."""
from pathlib import Path
import numpy as np
import pandas as pd

pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 30)

D = Path(__file__).resolve().parents[1] / "data"
t = pd.read_csv(D / "telemetria.csv.gz", encoding="utf-8")
t["fecha_hora"] = pd.to_datetime(t.fecha_hora, format="ISO8601")
t = t.sort_values(["camion", "fecha_hora"]).reset_index(drop=True)

print("Dimensiones telemetría:", t.shape)
print(t.describe(percentiles=[0.01, 0.5, 0.99]).round(2).to_string())

g = t.groupby("camion")
t["dt"] = g.fecha_hora.diff().dt.total_seconds()
t["dcomb"] = g.combustible.diff()

print("\nIntervalo de muestreo dt (s) por camión:\n", t.groupby("camion").dt.describe(percentiles=[0.5, 0.9, 0.99]).round(1).to_string())
print(
    "\nHuecos >5 min por camión (cantidad y horas totales sin señal):\n",
    t[t.dt > 300].groupby("camion").dt.agg(huecos="count", horas_sin_dato=lambda s: s.sum() / 3600).round(1).to_string(),
)
print(
    "\nContador acumulado 'combustible' (saltos negativos, saltos >20 L y suma neta):\n",
    t.groupby("camion")
    .dcomb.agg(saltos_neg=lambda s: (s < 0).sum(), saltos_gt20=lambda s: (s > 20).sum(), suma_neta="sum")
    .round(1)
    .to_string(),
)

# Salud diaria del caudalímetro (detecta la caída a 0.0 L/h de CA-04 desde el 27-ago)
t["dia"] = t.fecha_hora.dt.date
salud_caudal = (
    t[t.velocidad > 10]
    .groupby(["dia", "camion"])["caudal"]
    .apply(lambda s: (s > 0.5).mean() * 100)
    .unstack()
    .round(0)
)
print("\nSalud diaria del caudalímetro (% de registros en marcha >10 km/h con caudal > 0.5 L/h):\n", salud_caudal.to_string())

# Ralentí correctamente ponderado por tiempo dt (excluyendo huecos > 5 min y días con caudalímetro muerto)
t_ok = t[(t.dt > 0) & (t.dt <= 300)].copy()
t_ok["litros_dt"] = t_ok.caudal.clip(lower=0).fillna(0) * t_ok.dt / 3600.0
t_ok["en_ralenti"] = (t_ok.velocidad < 1.0) & (t_ok.caudal > 0.5)
res_ral = t_ok.groupby("camion").apply(
    lambda x: pd.Series(
        {
            "horas_telemetria": x.dt.sum() / 3600.0,
            "horas_con_caudal_activo": x.loc[x.caudal > 0, "dt"].sum() / 3600.0,
            "pct_tiempo_detenido": 100.0 * x.loc[x.velocidad < 1.0, "dt"].sum() / x.dt.sum(),
            "litros_integrados": x.litros_dt.sum(),
            "litros_ralenti": x.loc[x.en_ralenti, "litros_dt"].sum(),
        }
    ),
    include_groups=False,
)
print("\nCobertura, caudal activo y consumo integrado ponderado por dt:\n", res_ral.round(1).to_string())

t.drop(columns=["dia"]).to_pickle(D / "telemetria.pkl")

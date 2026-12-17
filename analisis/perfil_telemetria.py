import pandas as pd, numpy as np
from pathlib import Path
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 30)
D = Path(__file__).resolve().parents[1] / "data"
t = pd.read_csv(D / "telemetria.csv.gz")
t["fecha_hora"] = pd.to_datetime(t.fecha_hora, format="ISO8601")
t = t.sort_values(["camion", "fecha_hora"]).reset_index(drop=True)
print(t.shape); print(t.describe(percentiles=[.01,.5,.99]).round(2).to_string())
g = t.groupby("camion")
t["dt"] = g.fecha_hora.diff().dt.total_seconds()
t["dcomb"] = g.combustible.diff()
print("\nintervalo de muestreo (s) por camión:\n", t.groupby("camion").dt.describe(percentiles=[.5,.9,.99]).round(1).to_string())
print("\nhuecos >5 min por camión (n, horas totales):\n", t[t.dt>300].groupby("camion").dt.agg(["count", lambda s: s.sum()/3600]).round(1).to_string())
print("\ncombustible: saltos negativos y grandes:\n", t.groupby("camion").dcomb.agg([lambda s:(s<0).sum(), lambda s:(s>20).sum(), "sum"]).round(1).to_string())
print("\nconsumo total contador (L) y horas con dato:\n", g.apply(lambda x: pd.Series({"litros": x.combustible.max()-x.combustible.min(), "horas_cubiertas": x.dt[x.dt<=300].sum()/3600}), include_groups=False).round(0).to_string())
print("\nvelocidad=0 con caudal>0 (ralentí): % de muestras por camión:\n", g.apply(lambda x: ((x.velocidad<1)&(x.caudal>0)).mean()*100, include_groups=False).round(1).to_string())
print("\ncaudal en ralentí (vel<1) y en marcha:\n", t.assign(ral=t.velocidad<1).groupby("ral").caudal.describe(percentiles=[.5,.9]).round(1).to_string())
# cobertura diaria por camión (horas con dato)
t["dia"] = t.fecha_hora.dt.date
cov = t[t.dt<=300].groupby(["camion","dia"]).dt.sum().div(3600).unstack(0).round(1)
print("\nhoras con telemetría por día:\n", cov.to_string())
t.drop(columns=["dia"]).to_parquet(D / "telemetria.parquet") if False else t.drop(columns=["dia"]).to_pickle(D / "telemetria.pkl")

import pandas as pd
import numpy as np
from pathlib import Path
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 30); pd.set_option("display.max_rows", 80)
D = Path(__file__).resolve().parents[1] / "data"
c = pd.read_csv(D / "ciclos.csv.gz", encoding="utf-8")
for _k in ["llega_carguio","sale_cargado","llega_descarga","sale_vacio","fin"]: c[_k] = pd.to_datetime(c[_k], format="ISO8601")
print(c.shape); print(c.dtypes.to_string())
print("\nnulos:\n", c.isna().sum().to_string())
print("\nduplicados ciclo_id:", c.ciclo_id.duplicated().sum(), " filas duplicadas exactas:", c.drop(columns="ciclo_id").duplicated().sum())
for col in ["camion","turno","pala","carguio"]:
    print(f"\n{col}:\n", c[col].value_counts(dropna=False).to_string())
print("\nfrentes top 30:\n", c.frente.value_counts().head(30).to_string())
print("\ndescargas top 40:\n", c.descarga.value_counts().head(40).to_string())
print("\noperadores (n=%d) top 25 / bottom 25:" % c.operador.nunique())
vc = c.operador.value_counts(); print(vc.head(25).to_string()); print(vc.tail(25).to_string())
# tonelaje
c["dif_t"] = c.toneladas_reales - c.toneladas
print("\ntoneladas:\n", c[["toneladas","toneladas_reales","dif_t"]].describe(percentiles=[.01,.05,.25,.5,.75,.95,.99]).to_string())
print("\nrazÃ³n total reales/despacho:", c.toneladas_reales.sum()/c.toneladas.sum())
# tiempos
seg = lambda a,b: (c[b]-c[a]).dt.total_seconds()/60
c["t_carga"] = seg("llega_carguio","sale_cargado"); c["t_viaje_c"] = seg("sale_cargado","llega_descarga")
c["t_descarga"] = seg("llega_descarga","sale_vacio"); c["t_retorno"] = seg("sale_vacio","fin"); c["t_ciclo"] = seg("llega_carguio","fin")
print("\ntiempos (min):\n", c[["t_carga","t_viaje_c","t_descarga","t_retorno","t_ciclo"]].describe(percentiles=[.01,.05,.5,.95,.99]).to_string())
for col in ["t_carga","t_viaje_c","t_descarga","t_retorno","t_ciclo"]:
    print(col, "negativos:", (c[col]<0).sum(), " ceros:", (c[col]==0).sum(), " >120min:", (c[col]>120).sum())
# continuidad por camion: fin de un ciclo vs inicio del siguiente
c = c.sort_values(["camion","llega_carguio"])
c["gap_sig"] = (c.groupby("camion").llega_carguio.shift(-1) - c.fin).dt.total_seconds()/60
print("\ngap entre fin y siguiente llegada (min):\n", c.gap_sig.describe(percentiles=[.01,.05,.5,.95,.99]).to_string())
print("solapes (<-0.1 min):", (c.gap_sig < -0.1).sum(), " gaps >60 min:", (c.gap_sig>60).sum())
print("\nciclos por camiÃ³n y dÃ­a (media):\n", c.groupby(["camion", c.llega_carguio.dt.date]).size().groupby("camion").describe().to_string())
print("\nturno vs hora de llegada:\n", pd.crosstab(c.llega_carguio.dt.hour, c.turno).to_string())
c.to_pickle(D / "ciclos.pkl")


import pandas as pd, numpy as np
from pathlib import Path
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 30); pd.set_option("display.max_rows", 120)
D = Path(__file__).resolve().parents[1] / "data"
c = pd.read_pickle(D / "ciclos.pkl")
c["dif_t"] = c.toneladas_reales - c.toneladas
print("corr despacho vs real:", c[["toneladas","toneladas_reales"]].corr().iloc[0,1])
print("\nvalores más repetidos de 'toneladas' (despacho):\n", c.toneladas.round(1).value_counts().head(10).to_string())
print("\ndespacho por camión:\n", c.groupby("camion").toneladas.describe().round(2).to_string())
agg = lambda g: pd.Series({"n": len(g), "desp_med": g.toneladas.median(), "real_med": g.toneladas_reales.median(),
                           "real_p95": g.toneladas_reales.quantile(.95), "pct_real_gt_250": (g.toneladas_reales>250).mean()*100,
                           "pct_real_lt_200": (g.toneladas_reales<200).mean()*100, "ratio": g.toneladas_reales.sum()/g.toneladas.sum()})
for k in ["pala","camion","turno","carguio"]:
    print(f"\npor {k}:\n", c.groupby(k).apply(agg).round(2).sort_values("real_med", ascending=False).to_string())
op = c.groupby("operador").apply(agg).round(2); op = op[op.n>=40]
print("\npor operador (n>=40), extremos:\n", op.sort_values("real_med").head(8).to_string(), "\n...\n", op.sort_values("real_med").tail(8).to_string())
print("\nreales bajos (<150):", (c.toneladas_reales<150).sum(), " ceros:", (c.toneladas_reales==0).sum())
print(c[c.toneladas_reales<150][["camion","pala","carguio","descarga","toneladas","toneladas_reales","t_carga","t_ciclo"]].head(25).to_string())
print("\nhistograma reales (bins 10 t):\n", pd.cut(c.toneladas_reales, bins=range(0,290,10)).value_counts().sort_index().to_string())
c["dia"] = c.llega_carguio.dt.date
print("\nratio diario (reales/despacho):\n", c.groupby("dia").apply(lambda g: g.toneladas_reales.sum()/g.toneladas.sum()).round(3).describe().to_string())
print("\nreal mediana por semana y pala:\n", c.pivot_table(index=c.llega_carguio.dt.isocalendar().week, columns="pala", values="toneladas_reales", aggfunc="median").round(1).to_string())

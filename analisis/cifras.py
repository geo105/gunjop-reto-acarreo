import pandas as pd, numpy as np
from pathlib import Path
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 30)
D = Path(__file__).resolve().parents[1] / "data"
c = pd.read_pickle(D / "ciclos_tel.pkl")
v = c[c.toneladas.notna() & c.toneladas_reales.notna() & (c.toneladas_reales > 0)]
print("ciclos válidos:", len(v), "de", len(c), "| sin despacho:", c.toneladas.isna().sum(), "| sin sensor:", c.toneladas_reales.isna().sum(), "| sensor=0:", (c.toneladas_reales == 0).sum())
print("centinela 234.954 en despacho:", (c.toneladas.round(3) == 234.954).sum(), "| de esos, sensor 0 o nulo:", ((c.toneladas.round(3) == 234.954) & ((c.toneladas_reales.fillna(0)) < 5)).sum())
print("cuando sensor<5: despacho =\n", c[c.toneladas_reales.fillna(0) < 5].toneladas.round(3).value_counts(dropna=False).head().to_string())
desp, sens = v.toneladas.sum(), v.toneladas_reales.sum()
print(f"\nMES: despacho {desp/1e3:,.1f} kt | sensor {sens/1e3:,.1f} kt | dif {(sens-desp)/1e3:,.1f} kt ({sens/desp-1:+.1%})")
nfr = v[v.pala != "FR01"]; fr = v[v.pala == "FR01"]
print(f"sin FR01: {nfr.toneladas_reales.sum()/nfr.toneladas.sum()-1:+.1%} | FR01: {fr.toneladas_reales.sum()/fr.toneladas.sum()-1:+.1%}")
print("desvío del despacho: std", v.toneladas.std().round(2), " rango p5-p95", v.toneladas.quantile([.05,.95]).round(1).tolist())
print("sensor mediana por camión:", v.groupby("camion").toneladas_reales.median().round(1).to_dict())
print("% cargas > despacho:", (v.toneladas_reales > v.toneladas).mean().round(3))
for thr in [200, 232.7, 250, 254]:
    print(f"% sensor < {thr}" if thr == 200 else f"% sensor > {thr}", round(((v.toneladas_reales < thr) if thr == 200 else (v.toneladas_reales > thr)).mean()*100, 2))
# FR01
c["t_carga"] = (c.sale_cargado - c.llega_carguio).dt.total_seconds()/60
print("\nt_carga mediana por pala:", c.groupby("pala").t_carga.median().round(1).to_dict())
med_flota = nfr.toneladas_reales.median()
deficit = (med_flota - fr.toneladas_reales).clip(lower=0).sum()
tciclo_fr = ((fr.fin - fr.llega_carguio).dt.total_seconds()/60).median()
print(f"FR01: n={len(fr)}, mediana {fr.toneladas_reales.median():.1f} t, <200 t: {(fr.toneladas_reales<200).mean():.1%}, déficit vs mediana flota {med_flota:.1f}: {deficit/1e3:.1f} kt = {deficit/med_flota:.0f} viajes extra ≈ {deficit/med_flota*tciclo_fr/60:.0f} h-camión (ciclo mediano FR01 {tciclo_fr:.1f} min)")
print("FR01 por semana: mediana", fr.groupby(fr.llega_carguio.dt.isocalendar().week).toneladas_reales.median().round(1).to_dict())
print("FR01 por camión <200%:", fr.groupby("camion").apply(lambda g: round((g.toneladas_reales<200).mean()*100,1), include_groups=False).to_dict())
print("FR01 por operador (n>=10) mediana:", fr.groupby("operador").toneladas_reales.agg(["count","median"]).query("count>=10").sort_values("median").round(1).to_string())
# calidad de datos
fr_norm = c.frente.dropna().str.upper().str.replace(r"[\s_]+", "-", regex=True).str.replace(r"^MJ(\d)", r"MJ-\1", regex=True)
print("\nfrentes: nombres distintos", c.frente.nunique(), "-> tras normalizar", fr_norm.nunique())
ds_norm = c.descarga.str.upper().str.replace(r"[\s_]+", "-", regex=True)
print("descargas:", c.descarga.nunique(), "->", ds_norm.nunique())
print("operadores:", c.operador.nunique())

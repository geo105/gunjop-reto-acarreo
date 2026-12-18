"""Resumen consolidado de todas las cifras reportadas en README.md y docs/index.html."""
from pathlib import Path
import numpy as np
import pandas as pd

pd.set_option("display.width", 220)
NOMINAL_T = 234.954

D = Path(__file__).resolve().parents[1] / "data"
c = pd.read_pickle(D / "ciclos_tel.pkl")
c["x_inicial"] = ((NOMINAL_T - c.toneladas) * 10.0).round(1)

v = c[c.toneladas.notna() & c.toneladas_reales.notna() & (c.toneladas_reales > 0)].copy()
print(
    f"Ciclos totales: {len(c)} | Válidos (ambos presentes y sensor > 0): {len(v)} | "
    f"Sin despacho (NULL): {c.toneladas.isna().sum()} | Sin sensor (NULL): {c.toneladas_reales.isna().sum()} | "
    f"Sensor = 0: {(c.toneladas_reales == 0).sum()}"
)

sin_desp_con_carga = c[c.toneladas.isna() & (c.toneladas_reales > 0)]
print(
    f"Viajes con carga real pero despacho NULL: {len(sin_desp_con_carga)} viajes "
    f"({sin_desp_con_carga.toneladas_reales.sum() / 1e3:.2f} kt no registradas en despacho)"
)
print(
    f"Viajes con despacho = {NOMINAL_T} t (cuando X_inicial = 0.0 t): "
    f"{(c.toneladas.round(3) == NOMINAL_T).sum()} viajes"
)

desp, sens = v.toneladas.sum(), v.toneladas_reales.sum()
print(f"\nCONCILIACIÓN MES (n={len(v)}): despacho {desp / 1e3:,.1f} kt | sensor {sens / 1e3:,.1f} kt | brecha {(sens - desp) / 1e3:+,.1f} kt ({sens / desp - 1:+.1%})")
print(f"TOTAL TABLA COMPLETA (n={len(c)}): despacho {c.toneladas.sum() / 1e3:,.1f} kt | sensor {c.toneladas_reales.sum() / 1e3:,.1f} kt | brecha {(c.toneladas_reales.sum() - c.toneladas.sum()) / 1e3:+,.1f} kt")

nfr = v[v.pala != "FR01"]
fr = v[v.pala == "FR01"]
print(f"Sin FR01: {nfr.toneladas_reales.sum() / nfr.toneladas.sum() - 1:+.1%} | Solo FR01: {fr.toneladas_reales.sum() / fr.toneladas.sum() - 1:+.1%}")
print(f"Inversión de ranking en despacho: promedio despacho FR01 = {fr.toneladas.mean():.2f} t vs resto de palas = {nfr.toneladas.mean():.2f} t")

# Política 10/10/20
vr = c.loc[c.toneladas_reales > 0, "toneladas_reales"]
print(
    f"\nPolítica 10/10/20 (nominal {NOMINAL_T} t): media={vr.mean():.2f} t | "
    f">110% ({1.10 * NOMINAL_T:.1f} t)={(vr > 1.10 * NOMINAL_T).mean() * 100:.2f}% | "
    f">120% ({1.20 * NOMINAL_T:.1f} t)={(vr > 1.20 * NOMINAL_T).mean() * 100:.2f}%"
)

# FR01 y chancadoras (tiempo de carguío sobre todos los ciclos de cada pala)
c["t_carga"] = (c.sale_cargado - c.llega_carguio).dt.total_seconds() / 60.0
c["t_descarga"] = (c.sale_vacio - c.llega_descarga).dt.total_seconds() / 60.0
med_flota = nfr.toneladas_reales.median()
deficit = (med_flota - fr.toneladas_reales).clip(lower=0).sum()
tciclo_fr = ((c[c.pala == "FR01"].fin - c[c.pala == "FR01"].llega_carguio).dt.total_seconds() / 60.0).median()
print(
    f"\nFR01: n_concil={len(fr)}, mediana={fr.toneladas_reales.median():.1f} t, <200 t={(fr.toneladas_reales < 200).mean():.1%}, "
    f"t_carga mediano={c[c.pala == 'FR01'].t_carga.median():.1f} min (otras={c[c.pala != 'FR01'].t_carga.median():.1f} min), "
    f"techo teórico si alcanzara {med_flota:.1f} t: {deficit / med_flota:.0f} viajes (≈{deficit / med_flota * tciclo_fr / 60:.0f} h-camión)"
)
for ch in ["CHANCADORA_SUL", "CHANCADORA_OXI"]:
    gch = c[c.descarga == ch]
    print(f"{ch}: n={len(gch)}, t_descarga mediano={gch.t_descarga.median():.2f} min, media={gch.t_descarga.mean():.2f} min, >5 min={(gch.t_descarga > 5).mean():.1%}")

# Calidad de datos
fr_norm = c.frente.dropna().str.upper().str.replace(r"[\s_]+", "-", regex=True).str.replace(r"^MJ(\d)", r"MJ-\1", regex=True)
print(f"\nFrentes distintos: {c.frente.nunique()} -> tras normalizar: {fr_norm.nunique()}")

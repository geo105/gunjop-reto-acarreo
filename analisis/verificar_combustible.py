"""Cruza cada ciclo con su telemetrÃ­a: litros (caudal integrado), distancia y cobertura
en el tramo cargado (sale_cargado -> llega_descarga) y en el retorno vacÃ­o (sale_vacio -> fin)."""
import pandas as pd, numpy as np
from pathlib import Path
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 30)
D = Path(__file__).resolve().parents[1] / "data"
c = pd.read_pickle(D / "ciclos.pkl")
t = pd.read_pickle(D / "telemetria.pkl")
t["camion_n"] = t.camion.str.replace("-", "", regex=False)
t["caudal_c"] = t.caudal.clip(lower=0)  # caudal negativo = ruido

def tramo(cam_t, ini, fin):
    ts = cam_t.ts; i0 = np.searchsorted(ts, ini, "left"); i1 = np.searchsorted(ts, fin, "right")
    if i1 - i0 < 3: return np.nan, np.nan, np.nan
    tt = ts[i0:i1]; q = cam_t.q[i0:i1]; x = cam_t.x[i0:i1]; y = cam_t.y[i0:i1]
    dt = np.diff(tt) / 1e9
    ok = dt <= 60  # no integrar sobre huecos
    litros = np.sum(0.5 * (q[1:] + q[:-1])[ok] * dt[ok]) / 3600
    dist = np.sum(np.hypot(np.diff(x), np.diff(y))[ok]) / 1000
    cobertura = dt[ok].sum() / ((fin - ini) / 1e9)
    return litros, dist, cobertura

class CT: pass
por_cam = {}
for cam, g in t.groupby("camion_n"):
    o = CT(); o.ts = g.fecha_hora.values.astype("datetime64[ns]").astype(np.int64)
    o.q = g.caudal_c.fillna(0).values; o.x = g.x.values; o.y = g.y.values; por_cam[cam] = o

filas = []
for r in c.itertuples():
    o = por_cam.get(r.camion)
    if o is None: filas.append((np.nan,)*6); continue
    a = tramo(o, np.datetime64(r.sale_cargado, "ns").astype(np.int64), np.datetime64(r.llega_descarga, "ns").astype(np.int64))
    b = tramo(o, np.datetime64(r.sale_vacio, "ns").astype(np.int64), np.datetime64(r.fin, "ns").astype(np.int64))
    filas.append(a + b)
f = pd.DataFrame(filas, columns=["l_carg","km_carg","cob_carg","l_vac","km_vac","cob_vac"], index=c.index)
c = pd.concat([c, f], axis=1)
c.to_pickle(D / "ciclos_tel.pkl")
ok = c[(c.cob_carg > .8) & (c.cob_vac > .8) & (c.km_carg > .3) & (c.km_vac > .3) & c.toneladas_reales.between(100, 300)].copy()
print("ciclos con telemetrÃ­a completa en ambos tramos:", len(ok), "de", len(c))
ok["lkm_carg"] = ok.l_carg / ok.km_carg; ok["lkm_vac"] = ok.l_vac / ok.km_vac
print("\nL/km cargado vs vacÃ­o (mediana):", ok.lkm_carg.median().round(2), ok.lkm_vac.median().round(2))
rutas = ok.groupby(["carguio","descarga"]).size().sort_values(ascending=False)
print("\nrutas con mÃ¡s ciclos completos:\n", rutas.head(8).to_string())
import numpy.linalg as la
def ols(df, ycol, xcols):
    X = np.column_stack([np.ones(len(df))] + [df[x].values for x in xcols]); y = df[ycol].values
    b, *_ = la.lstsq(X, y, rcond=None); res = y - X @ b
    s2 = res @ res / (len(y) - X.shape[1]); se = np.sqrt(np.diag(s2 * la.inv(X.T @ X)))
    return pd.DataFrame({"coef": b, "se": se, "t": b / se}, index=["const"] + xcols)
for (cg, ds) in rutas.head(3).index:
    r = ok[(ok.carguio == cg) & (ok.descarga == ds)]
    r = r.assign(min_carg=(r.llega_descarga - r.sale_cargado).dt.total_seconds()/60)
    print(f"\nRuta {cg} -> {ds} (n={len(r)}): litros tramo cargado ~ toneladas_reales + km + minutos")
    print(ols(r, "l_carg", ["toneladas_reales", "km_carg", "min_carg"]).round(4).to_string())
    print("   mismo modelo con toneladas del despacho:")
    print(ols(r.dropna(subset=["toneladas"]), "l_carg", ["toneladas", "km_carg", "min_carg"]).round(4).to_string())
    print("   L/km cargado por tercil de carga real:\n", r.groupby(pd.qcut(r.toneladas_reales, 3)).lkm_carg.median().round(3).to_string())


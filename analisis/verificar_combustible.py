"""Cruza cada ciclo con su telemetría integrando el caudal por regla trapezoidal sobre dt <= 60 s.
Valida físicamente toneladas_reales frente a toneladas del despacho excluyendo viajes con
caudalímetro inoperativo (CA-04 desde el 27-ago: l_carg <= 0.5 L) y controlando por camión."""
from pathlib import Path
import numpy as np
import numpy.linalg as la
import pandas as pd

pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 30)

D = Path(__file__).resolve().parents[1] / "data"
c = pd.read_pickle(D / "ciclos.pkl")
t = pd.read_pickle(D / "telemetria.pkl")
t["camion_n"] = t.camion.str.replace("-", "", regex=False)
t["caudal_c"] = t.caudal.clip(lower=0)  # valores negativos puntuales en CA-13 son ruido de sensor


def integrar_tramo(cam_t, ini: int, fin: int):
    ts = cam_t["ts"]
    i0 = np.searchsorted(ts, ini, "left")
    i1 = np.searchsorted(ts, fin, "right")
    if i1 - i0 < 3 or fin <= ini:
        return np.nan, np.nan, np.nan, 0.0
    tt = ts[i0:i1]
    q = cam_t["q"][i0:i1]
    q_valid = cam_t["q_pos"][i0:i1]
    x = cam_t["x"][i0:i1]
    y = cam_t["y"][i0:i1]
    dt = np.diff(tt) / 1e9
    ok = (dt > 0) & (dt <= 60)  # no interpolar sobre cortes de señal > 60 s
    if not ok.any():
        return np.nan, np.nan, 0.0, 0.0
    litros = float(np.sum(0.5 * (q[1:] + q[:-1])[ok] * dt[ok]) / 3600.0)
    dist_km = float(np.sum(np.hypot(np.diff(x), np.diff(y))[ok]) / 1000.0)
    cobertura = float(dt[ok].sum() / ((fin - ini) / 1e9))
    pct_caudal_activo = float(np.mean(q_valid))
    return litros, dist_km, cobertura, pct_caudal_activo


por_cam = {}
for cam, g in t.groupby("camion_n"):
    por_cam[cam] = {
        "ts": g.fecha_hora.values.astype("datetime64[ns]").astype(np.int64),
        "q": g.caudal_c.fillna(0).values,
        "q_pos": (g.caudal_c.fillna(0).values > 0.1).astype(float),
        "x": g.x.values,
        "y": g.y.values,
    }

filas = []
for r in c.itertuples():
    o = por_cam.get(r.camion)
    if o is None:
        filas.append((np.nan,) * 8)
        continue
    a = integrar_tramo(
        o,
        np.datetime64(r.sale_cargado, "ns").astype(np.int64),
        np.datetime64(r.llega_descarga, "ns").astype(np.int64),
    )
    b = integrar_tramo(
        o,
        np.datetime64(r.sale_vacio, "ns").astype(np.int64),
        np.datetime64(r.fin, "ns").astype(np.int64),
    )
    filas.append(a + b)

cols_tel = [
    "l_carg",
    "km_carg",
    "cob_carg",
    "qact_carg",
    "l_vac",
    "km_vac",
    "cob_vac",
    "qact_vac",
]
c = c.drop(columns=[k for k in cols_tel if k in c.columns])
f = pd.DataFrame(filas, columns=cols_tel, index=c.index)
c = pd.concat([c, f], axis=1)
c.to_pickle(D / "ciclos_tel.pkl")

# Diagnóstico de viajes con telemetría GPS completa pero caudalímetro muerto (CA-04 desde 27-ago)
con_gps = c[(c.cob_carg > 0.8) & (c.km_carg > 0.3) & c.toneladas_reales.between(100, 300)].copy()
caudal_muerto = con_gps[con_gps.l_carg <= 0.5]
print(
    f"Viajes con GPS completo en tramo cargado: {len(con_gps)} | "
    f"Excluidos por caudalímetro muerto (l_carg <= 0.5 L): {len(caudal_muerto)} "
    f"(por camión: {caudal_muerto.camion.value_counts().to_dict()})"
)

ok = con_gps[(con_gps.l_carg > 0.5) & (con_gps.cob_vac > 0.8) & (con_gps.km_vac > 0.3) & (con_gps.l_vac > 0.5)].copy()
print("Ciclos con telemetría y caudalímetro válidos en ambos tramos:", len(ok), "de", len(c))


def ols(df: pd.DataFrame, ycol: str, xcols: list[str]) -> pd.DataFrame:
    X = np.column_stack([np.ones(len(df))] + [df[x].values.astype(float) for x in xcols])
    y = df[ycol].values.astype(float)
    b, *_ = la.lstsq(X, y, rcond=None)
    res = y - X @ b
    s2 = (res @ res) / (len(y) - X.shape[1])
    se = np.sqrt(np.diag(s2 * la.pinv(X.T @ X)))
    return pd.DataFrame({"coef": b, "se": se, "t": b / se}, index=["const"] + xcols)


# Regresión en la ruta principal con y sin efectos fijos de camión
r = con_gps[
    (con_gps.carguio == "TAJO JUSTA")
    & (con_gps.descarga == "BOT-700-DES_RAM_S")
    & (con_gps.l_carg > 0.5)
    & con_gps.toneladas_reales.between(150, 300)
    & con_gps.toneladas.notna()
].copy()
r["min_carg"] = (r.llega_descarga - r.sale_cargado).dt.total_seconds() / 60.0
r["lkm_carg"] = r.l_carg / r.km_carg
dummies = pd.get_dummies(r["camion"], drop_first=True, dtype=float)
r_fe = pd.concat([r, dummies], axis=1)

print(f"\n=== Ruta principal TAJO JUSTA -> BOT-700-DES_RAM_S (n={len(r)}, sin caudalímetro muerto) ===")
print("1) Modelo con efectos fijos por camión usando toneladas_reales (sensor):")
print(ols(r_fe, "l_carg", ["toneladas_reales", "km_carg", "min_carg"] + list(dummies.columns)).round(4).to_string())

print("\n2) Mismo modelo con efectos fijos usando toneladas (despacho = 234.954 - 0.10*X):")
print(ols(r_fe, "l_carg", ["toneladas", "km_carg", "min_carg"] + list(dummies.columns)).round(4).to_string())

print(
    "\n3) Mediana L/km cargado por tercil de toneladas_reales (sensor activo):\n",
    r.groupby(pd.qcut(r.toneladas_reales, 3), observed=True).lkm_carg.median().round(3).to_string(),
)

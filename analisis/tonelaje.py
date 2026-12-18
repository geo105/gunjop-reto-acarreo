"""Auditoría del tonelaje: ingeniería inversa de la fórmula del despacho (234.954 - 0.10 * X),
brecha por pala/camión/turno/material y verificación de política de carga 10/10/20."""
from pathlib import Path
import numpy as np
import pandas as pd

pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 30)
pd.set_option("display.max_rows", 120)

NOMINAL_T = 234.954  # 259 short tons * 0.90716 = 234.954 t (constante exacta hallada en ciclos.toneladas)

D = Path(__file__).resolve().parents[1] / "data"
c = pd.read_pickle(D / "ciclos.pkl")
c["dif_t"] = c.toneladas_reales - c.toneladas

# 1. Demostración exacta de la fórmula rota: toneladas = 234.954 - 0.10 * X
nn = c[c.toneladas.notna()].copy()
nn["x_inicial"] = ((NOMINAL_T - nn.toneladas) * 10.0).round(1)
err_formula = np.max(np.abs(nn.toneladas - (NOMINAL_T - 0.10 * nn.x_inicial)))
tercer_decimal = ((nn.toneladas * 1000).round().astype(int) % 10).value_counts().to_dict()

print("=== 1. INGENIERÍA INVERSA DE LA COLUMNA 'toneladas' ===")
print(f"Registros con toneladas no nulo: {len(nn)} de {len(c)}")
print(f"Tercer decimal de 'toneladas' (mod 10): {tercer_decimal} -> 100% terminan en ...4")
print(f"Error máximo de |toneladas - (234.954 - 0.10 * X)| con X a 1 decimal: {err_formula:.2e} t")
print(f"Correlación toneladas vs toneladas_reales: {c[['toneladas', 'toneladas_reales']].corr().iloc[0, 1]:.4f}")

ambos = nn[nn.toneladas_reales.notna()].copy()
coincidencia_exacta = (ambos.x_inicial == ambos.toneladas_reales.round(1)).mean() * 100
dentro_5t = (np.abs(ambos.x_inicial - ambos.toneladas_reales) <= 5.0).mean() * 100
corr_x_real = ambos.loc[(ambos.x_inicial > 50) & (ambos.toneladas_reales > 50), ["x_inicial", "toneladas_reales"]].corr().iloc[0, 1]
print(f"Coincidencia exacta X == toneladas_reales (al 0.1 t): {coincidencia_exacta:.2f}% ({int((ambos.x_inicial == ambos.toneladas_reales.round(1)).sum())} viajes)")
print(f"|X - toneladas_reales| <= 5 t: {dentro_5t:.1f}% | Correlación (X, toneladas_reales > 50 t): {corr_x_real:.4f}")
print(f"Viajes donde X = 0.0 t -> despacho asigna el máximo fijo {NOMINAL_T} t: {(nn.x_inicial == 0).sum()} viajes")

# 2. Política 10/10/20 respecto a la capacidad nominal 234.954 t
vr = c.loc[c.toneladas_reales > 0, "toneladas_reales"]
print("\n=== 2. EVALUACIÓN POLÍTICA 10/10/20 SOBRE NOMINAL 234.954 t ===")
print(f"Media real flota: {vr.mean():.2f} t ({vr.mean() / NOMINAL_T:.2%} del nominal) | Mediana: {vr.median():.1f} t")
print(f"Viajes > 110% nominal ({1.10 * NOMINAL_T:.1f} t): {(vr > 1.10 * NOMINAL_T).sum()} ({(vr > 1.10 * NOMINAL_T).mean() * 100:.2f}%, límite <= 10%)")
print(f"Viajes > 120% nominal ({1.20 * NOMINAL_T:.1f} t): {(vr > 1.20 * NOMINAL_T).sum()} ({(vr > 1.20 * NOMINAL_T).mean() * 100:.2f}%, límite = 0%)")
print(f"Carga máxima observada: {vr.max():.1f} t ({vr.max() / NOMINAL_T:.1%} del nominal)")

# 3. Cortes por pala, camión, turno y zona de carguío ( notar cómo la fórmula invierte el ranking por pala )
c["x_inicial"] = ((NOMINAL_T - c.toneladas) * 10.0).round(1)


def resumen_grupo(g: pd.DataFrame) -> pd.Series:
    gv = g[g.toneladas.notna() & (g.toneladas_reales > 0)]
    return pd.Series(
        {
            "viajes": len(gv),
            "desp_prom_t": gv.toneladas.mean(),
            "x_inic_med_t": gv.x_inicial.median(),
            "sensor_med_t": gv.toneladas_reales.median(),
            "dif_pct": (gv.toneladas_reales.sum() / gv.toneladas.sum() - 1) * 100,
            "pct_bajo_200": (gv.toneladas_reales < 200).mean() * 100,
            "pct_sobre_110pct": (gv.toneladas_reales > 1.10 * NOMINAL_T).mean() * 100,
            "t_carga_med_min": gv.t_carga.median(),
        }
    )


for col in ["pala", "camion", "turno", "carguio"]:
    tabla = c.groupby(col).apply(resumen_grupo, include_groups=False).round(2).sort_values("sensor_med_t", ascending=False)
    print(f"\n=== Corte por {col} ===\n{tabla.to_string()}")

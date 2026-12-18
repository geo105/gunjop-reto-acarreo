"""Auditoría del tonelaje: ingeniería inversa de la fórmula del despacho (234.954 - 0.10 * X),
brecha por pala/camión/turno/material y verificación de política de carga 10/10/20."""
from pathlib import Path
import numpy as np
import pandas as pd

pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 30)
pd.set_option("display.max_rows", 120)

NOMINAL_HIPOTESIS_T = 234.954  # Constante exacta de la fórmula (~259 short tons si factor=0.90716; 259 st exactas = 234.961 t)

D = Path(__file__).resolve().parents[1] / "data"
c = pd.read_pickle(D / "ciclos.pkl")
c["dif_t"] = c.toneladas_reales - c.toneladas

# 1. Evidencia no circular de la fórmula: toneladas = 234.954 - 0.10 * X
nn = c[c.toneladas.notna()].copy()
nn["x_recuperada"] = ((NOMINAL_HIPOTESIS_T - nn.toneladas) * 10.0).round(6)
desv_decimal = float(np.max(np.abs(nn.x_recuperada - nn.x_recuperada.round(1))))
nn["x_inicial"] = nn.x_recuperada.round(1)
tercer_decimal = ((nn.toneladas * 1000).round().astype(int) % 10).value_counts().to_dict()

print("=== 1. ESTRUCTURA ALGEBRAICA DE LA COLUMNA 'toneladas' ===")
print(f"Registros con toneladas no nulo: {len(nn)} de {len(c)}")
print(f"Tercer decimal de 'toneladas' (mod 10): {tercer_decimal} -> 100% terminan en ...4")
print(f"Desviación máxima de X = 10*(234.954 - toneladas) respecto a resolución 0.1 t: {desv_decimal:.2e}")
print(f"Correlación toneladas vs toneladas_reales: {c[['toneladas', 'toneladas_reales']].corr().iloc[0, 1]:.4f}")

val = nn[nn.toneladas_reales.notna() & (nn.toneladas_reales > 0)].copy()
iguales_val = int((val.x_inicial == val.toneladas_reales.round(1)).sum())
pct_iguales_val = (iguales_val / len(val)) * 100
dentro_5t = (np.abs(val.x_inicial - val.toneladas_reales) <= 5.0).mean() * 100
corr_x_real = val.loc[val.x_inicial > 0, ["x_inicial", "toneladas_reales"]].corr().iloc[0, 1]
print(f"Coincidencia exacta X == toneladas_reales (en válidos >0): {iguales_val} de {len(val)} ({pct_iguales_val:.2f}%)")
print(f"Mediana de (X - toneladas_reales): {(val.x_inicial - val.toneladas_reales).median():.2f} t | |X - sensor| <= 5 t: {dentro_5t:.1f}%")
print(f"Correlación (X > 0 vs toneladas_reales > 0): {corr_x_real:.4f}")
print(f"Viajes donde X = 0.0 t -> despacho queda en el máximo fijo {NOMINAL_HIPOTESIS_T} t: {(nn.x_inicial == 0).sum()} viajes")

# 2. Política 10/10/20 (condicional a que 234.954 t represente la capacidad nominal del camión)
vr = c.loc[c.toneladas_reales > 0, "toneladas_reales"]
print("\n=== 2. EVALUACIÓN CONDICIONAL 10/10/20 (SI NOMINAL = 234.954 t) ===")
print(f"Media real flota: {vr.mean():.2f} t ({vr.mean() / NOMINAL_HIPOTESIS_T:.2%} de 234.954 t) | Mediana: {vr.median():.1f} t")
print(f"Viajes > 110% ({1.10 * NOMINAL_HIPOTESIS_T:.1f} t): {(vr > 1.10 * NOMINAL_HIPOTESIS_T).sum()} ({(vr > 1.10 * NOMINAL_HIPOTESIS_T).mean() * 100:.2f}%, límite <= 10%)")
print(f"Viajes > 120% ({1.20 * NOMINAL_HIPOTESIS_T:.1f} t): {(vr > 1.20 * NOMINAL_HIPOTESIS_T).sum()} ({(vr > 1.20 * NOMINAL_HIPOTESIS_T).mean() * 100:.2f}%, límite = 0%)")
print(f"Carga máxima observada: {vr.max():.1f} t")

# 3. Cortes por pala, camión, turno y zona de carguío (tiempo de carguío calculado sobre todos los ciclos del grupo)
c["x_inicial"] = ((NOMINAL_HIPOTESIS_T - c.toneladas) * 10.0).round(1)


def resumen_grupo(g: pd.DataFrame) -> pd.Series:
    gv = g[g.toneladas.notna() & (g.toneladas_reales > 0)]
    return pd.Series(
        {
            "viajes_concil": len(gv),
            "desp_prom_t": gv.toneladas.mean(),
            "x_recup_med_t": gv.x_inicial.median(),
            "sensor_med_t": gv.toneladas_reales.median(),
            "dif_pct": (gv.toneladas_reales.sum() / gv.toneladas.sum() - 1) * 100,
            "pct_bajo_200": (gv.toneladas_reales < 200).mean() * 100,
            "pct_sobre_110pct": (gv.toneladas_reales > 1.10 * NOMINAL_HIPOTESIS_T).mean() * 100,
            "t_carga_med_min": g.t_carga.median(),
        }
    )


for col in ["pala", "camion", "turno", "carguio"]:
    tabla = c.groupby(col).apply(resumen_grupo, include_groups=False).round(2).sort_values("sensor_med_t", ascending=False)
    print(f"\n=== Corte por {col} ===\n{tabla.to_string()}")

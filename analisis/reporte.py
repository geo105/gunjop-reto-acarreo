"""Genera docs/index.html y docs/kpis.json: reporte ejecutivo + herramienta operativa interactiva.

Importante sobre privacidad de datos:
Todos los gráficos y el simulador interactivo embeben ÚNICAMENTE agregados (conteos por bin de 2 t,
resúmenes por día/turno/pala y salud diaria de sensores). No se serializa ningún registro crudo
individual (evitando arrays bdata de viajes individuales en el HTML público).
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

RAIZ = Path(__file__).resolve().parents[1]
D = RAIZ / "data"
OUT = RAIZ / "docs"
OUT.mkdir(exist_ok=True)

NOMINAL = 234.954       # t: constante exacta de ciclos.toneladas (hipótesis: capacidad nominal ~259 short tons)
BAJO_DEFAULT = 200.0    # t: umbral inicial de alerta de subcarga (editable en vivo en la interfaz)
LIM_110 = round(1.10 * NOMINAL, 1)  # 258.4 t (política 10/10/20: máx 10% de viajes sobre este valor)
LIM_120 = round(1.20 * NOMINAL, 1)  # 281.9 t (política 10/10/20: 0% de viajes sobre este valor)

AZUL = "#1d4ed8"
CELESTE = "#3b82f6"
NARANJA = "#ea580c"
ROJO = "#dc2626"
VERDE = "#15803d"
GRIS = "#6b7280"

c = pd.read_csv(D / "ciclos.csv.gz", encoding="utf-8")
for col_f in ["llega_carguio", "sale_cargado", "llega_descarga", "sale_vacio", "fin"]:
    c[col_f] = pd.to_datetime(c[col_f], format="ISO8601")

c["dia"] = c.llega_carguio.dt.strftime("%Y-%m-%d")
c["t_carga"] = (c.sale_cargado - c.llega_carguio).dt.total_seconds() / 60.0
c["t_descarga"] = (c.sale_vacio - c.llega_descarga).dt.total_seconds() / 60.0
c["t_ciclo"] = (c.fin - c.llega_carguio).dt.total_seconds() / 60.0
c["x_inicial"] = ((NOMINAL - c.toneladas) * 10.0).round(1)

nn = c[c.toneladas.notna()].copy()
ambos = nn[nn.toneladas_reales.notna()].copy()
v = c[c.toneladas.notna() & c.toneladas_reales.notna() & (c.toneladas_reales > 0)].copy()
vr_all = c.loc[c.toneladas_reales > 0, "toneladas_reales"]

desp, sens = float(v.toneladas.sum()), float(v.toneladas_reales.sum())
fr = v[v.pala == "FR01"]
nfr = v[v.pala != "FR01"]
fr_all = c[c.pala == "FR01"]
nfr_all = c[c.pala != "FR01"]
med_flota = float(nfr.toneladas_reales.median())
deficit_fr = float((med_flota - fr.toneladas_reales).clip(lower=0).sum())
sin_desp_real = c[c.toneladas.isna() & (c.toneladas_reales > 0)]

k = {
    "constante_formula_t": NOMINAL,
    "n": int(len(v)),
    "n_total": int(len(c)),
    "n_toneladas_nn": int(len(nn)),
    "n_terminan_en_4": int((((nn.toneladas * 1000).round().astype(int) % 10) == 4).sum()),
    "corr_desp_sens": float(c[["toneladas", "toneladas_reales"]].corr().iloc[0, 1]),
    "pct_x_igual_sensor": float((v.x_inicial == v.toneladas_reales.round(1)).mean()),
    "n_x_igual_sensor": int((v.x_inicial == v.toneladas_reales.round(1)).sum()),
    "n_falso_235": int((nn.x_inicial == 0).sum()),
    "n_sin_despacho_con_carga": int(len(sin_desp_real)),
    "kt_sin_despacho": float(sin_desp_real.toneladas_reales.sum() / 1e3),
    "desp_kt": desp / 1e3,
    "sens_kt": sens / 1e3,
    "dif_kt": (sens - desp) / 1e3,
    "dif_pct": sens / desp - 1.0,
    "pct_sobre_desp": float((v.toneladas_reales > v.toneladas).mean()),
    "desp_p5": float(v.toneladas.quantile(0.05)),
    "desp_p95": float(v.toneladas.quantile(0.95)),
    "sens_med": float(v.toneladas_reales.median()),
    "sens_mean": float(vr_all.mean()),
    "desp_med": float(v.toneladas.median()),
    "x_med": float(nn.x_inicial.median()),
    "pct_110": float((vr_all > 1.10 * NOMINAL).mean()),
    "pct_120": float((vr_all > 1.20 * NOMINAL).mean()),
    "max_real_t": float(vr_all.max()),
    "fr_pct": float(fr.toneladas_reales.sum() / fr.toneladas.sum() - 1.0),
    "fr_bajo": float((fr.toneladas_reales < BAJO_DEFAULT).mean()),
    "fr_med": float(fr.toneladas_reales.median()),
    "fr_desp_mean": float(fr.toneladas.mean()),
    "nfr_desp_mean": float(nfr.toneladas.mean()),
    "fr_n": int(len(fr)),
    "fr_tcarga": float(fr_all.t_carga.median()),
    "otras_tcarga": float(nfr_all.t_carga.median()),
    "nfr_pct": float(nfr.toneladas_reales.sum() / nfr.toneladas.sum() - 1.0),
    "fr_viajes": deficit_fr / med_flota,
    "fr_horas": (deficit_fr / med_flota) * float(fr_all.t_ciclo.median()) / 60.0,
}

figs = []

# 1. Distribución pre-agregada en bins de 2 t (sin serializar viajes crudos)
bins = np.arange(140, 284, 2)
centros = (bins[:-1] + bins[1:]) / 2.0
h_desp, _ = np.histogram(v.toneladas.clip(140, 281.9), bins=bins)
h_sens, _ = np.histogram(v.toneladas_reales.clip(140, 281.9), bins=bins)

f1 = go.Figure()
f1.add_bar(x=centros, y=h_desp, width=1.9, name="Despacho (234,954 − 0,10·X)", marker_color=GRIS, opacity=0.78)
f1.add_bar(x=centros, y=h_sens, width=1.9, name="Sensor de carga (toneladas_reales)", marker_color=AZUL, opacity=0.78)
f1.add_vline(x=NOMINAL, line_dash="dash", line_color=VERDE, line_width=2,
             annotation_text=f"Constante {NOMINAL:.1f} t", annotation_position="top left")
f1.add_vline(x=1.10 * NOMINAL, line_dash="dot", line_color=NARANJA, line_width=2,
             annotation_text=f"110% ({1.10 * NOMINAL:.1f} t)", annotation_position="top right")
f1.update_layout(
    barmode="overlay",
    title="1. Distribución por viaje: el sensor centra en ~236 t (media 234,6 t); el despacho cae a ~211,5 t",
    xaxis_title="Toneladas por viaje (agrupado en intervalos de 2 t)",
    yaxis_title="Cantidad de viajes",
    legend=dict(orientation="h", y=-0.22),
)
figs.append(f1)

# 2. Demostración visual de la fórmula rota: toneladas = 234.954 - 0.10 * X (agregada por tramos de carga)
ambos_pos = ambos[ambos.toneladas_reales > 0].copy()
ambos_pos["bin_x"] = (ambos_pos.x_inicial // 5) * 5 + 2.5
curva_x = (
    ambos_pos.groupby("bin_x")
    .agg(n=("toneladas", "count"), desp_med=("toneladas", "median"), sens_med=("toneladas_reales", "median"))
    .query("n >= 5")
    .reset_index()
)
x_recta = np.linspace(0, 275, 50)
y_recta = NOMINAL - 0.10 * x_recta

f2 = make_subplots(
    rows=1,
    cols=2,
    subplot_titles=(
        "Fórmula exacta hallada: toneladas = 234,954 − 0,10·X",
        "Efecto por pala: a menor carga real, mayor tonelaje despacho",
    ),
    horizontal_spacing=0.12,
)
f2.add_scatter(x=x_recta, y=y_recta, mode="lines", name="Recta 234,954 − 0,10·X",
               line=dict(color=ROJO, width=2, dash="dash"), row=1, col=1)
f2.add_scatter(x=curva_x.bin_x, y=curva_x.desp_med, mode="markers", name="Mediana por tramo de X (n≥5)",
               marker=dict(color=AZUL, size=8), row=1, col=1)
f2.add_scatter(x=[0], y=[NOMINAL], mode="markers+text", name="X = 0 t → 234,954 t (30 viajes)",
               marker=dict(color=NARANJA, size=11, symbol="diamond"),
               text=["X=0 → 234,95 t"], textposition="bottom right", row=1, col=1)

p_inv = v.groupby("pala").agg(
    sens_mean=("toneladas_reales", "mean"),
    desp_mean=("toneladas", "mean"),
    n=("toneladas", "count"),
).reset_index()
f2.add_scatter(
    x=p_inv.sens_mean,
    y=p_inv.desp_mean,
    mode="markers+text",
    text=p_inv.pala,
    textposition="top center",
    marker=dict(color=[NARANJA if p == "FR01" else AZUL for p in p_inv.pala], size=11),
    name="Promedio por pala",
    showlegend=False,
    row=1,
    col=2,
)
f2.update_xaxes(title_text="Lectura inicial recuperada X (t)", row=1, col=1)
f2.update_yaxes(title_text="Toneladas registradas en despacho (t)", row=1, col=1)
f2.update_xaxes(title_text="Carga real promedio por pala (t)", row=1, col=2)
f2.update_yaxes(title_text="Tonelaje acreditado por despacho (t)", row=1, col=2)
f2.update_layout(
    title="2. Causa raíz del r = −0,67: un descuento mal restado al nominal invierte la carga e infla a FR01",
    legend=dict(orientation="h", y=-0.24),
    height=430,
)
figs.append(f2)

# 3. Serie diaria (kt/día)
d = v.groupby("dia").agg(desp=("toneladas", "sum"), sens=("toneladas_reales", "sum")) / 1e3
f3 = go.Figure()
f3.add_scatter(x=d.index, y=d.desp.round(2), name="Despacho reportado", line=dict(color=GRIS, width=2.2))
f3.add_scatter(
    x=d.index,
    y=d.sens.round(2),
    name="Sensor de carga",
    line=dict(color=AZUL, width=2.5),
    fill="tonexty",
    fillcolor="rgba(29,78,216,0.12)",
)
f3.update_layout(
    title="3. Producción diaria (kt/día): la subestimación ocurre los 31 días (+8 % a +14 % diario)",
    yaxis_title="Miles de toneladas (kt)",
    legend=dict(orientation="h", y=-0.22),
)
figs.append(f3)

# 4. Brecha y tiempos de carguío por pala (tcarga sobre todos los ciclos de cada pala)
tcarga_pala = c.groupby("pala")["t_carga"].median()
p = (
    v.groupby("pala")
    .apply(
        lambda g: pd.Series(
            {
                "dif": g.toneladas_reales.sum() / g.toneladas.sum() - 1.0,
                "bajo": (g.toneladas_reales < BAJO_DEFAULT).mean(),
                "n": len(g),
            }
        ),
        include_groups=False,
    )
)
p["tcarga"] = tcarga_pala.reindex(p.index)
p = p.sort_values("dif")
f4 = make_subplots(
    rows=1,
    cols=2,
    subplot_titles=("Brecha real vs despacho (%)", "Mediana de tiempo de carguío (min) y % < 200 t"),
    horizontal_spacing=0.14,
)
f4.add_bar(
    y=p.index,
    x=(p.dif * 100).round(1),
    orientation="h",
    marker_color=[NARANJA if x < 0 else AZUL for x in p.dif],
    text=[f"{x:+.1%}" for x in p.dif],
    textposition="outside",
    showlegend=False,
    row=1,
    col=1,
)
f4.add_bar(
    y=p.index,
    x=p.tcarga.round(1),
    orientation="h",
    name="Carguío mediano (min)",
    marker_color=CELESTE,
    row=1,
    col=2,
)
f4.add_bar(
    y=p.index,
    x=(p.bajo * 100).round(1),
    orientation="h",
    name=f"% viajes < {BAJO_DEFAULT:.0f} t",
    marker_color=NARANJA,
    row=1,
    col=2,
)
f4.update_xaxes(range=[-12, 18], title_text="Diferencia %", row=1, col=1)
f4.update_xaxes(title_text="Minutos / Porcentaje (%)", row=1, col=2)
f4.update_layout(
    title="4. Desempeño por pala: FR01 (ripios) carga menos y tarda casi el doble (9,8 min vs 5,5 min)",
    barmode="group",
    height=460,
    legend=dict(orientation="h", y=-0.2),
)
figs.append(f4)

# 5. Verificación física con combustible (sin caudalímetro muerto) + Salud diaria de instrumentación
tel_path = D / "ciclos_tel.pkl"
raw_tel_path = D / "telemetria.pkl"
if tel_path.exists() and raw_tel_path.exists():
    ct = pd.read_pickle(tel_path)
    rt = pd.read_pickle(raw_tel_path)

    # Panel izquierdo: quintiles de carga en ruta principal con caudalímetro sano (l_carg > 0.5 L)
    r = ct[
        (ct.carguio == "TAJO JUSTA")
        & (ct.descarga == "BOT-700-DES_RAM_S")
        & (ct.cob_carg > 0.8)
        & (ct.km_carg > 0.3)
        & (ct.l_carg > 0.5)
        & ct.toneladas_reales.between(150, 300)
        & ct.toneladas.notna()
    ].copy()
    r["lkm"] = r.l_carg / r.km_carg
    k["n_comb_limpio"] = int(len(r))
    s_q = r.groupby(pd.qcut(r.toneladas_reales, 5), observed=True).agg(
        x=("toneladas_reales", "median"), y=("lkm", "median")
    )
    d_q = r.groupby(pd.qcut(r.toneladas.rank(method="first"), 5), observed=True).agg(
        x=("toneladas", "median"), y=("lkm", "median")
    )

    # Panel derecho: estado diario por camión (0 = sin GPS <6h, 1 = GPS activo pero caudal=0, 2 = GPS + caudal OK)
    rt["dia"] = rt.fecha_hora.dt.strftime("%Y-%m-%d")
    dias_todos = sorted(d.index.tolist())
    cams_todos = sorted(rt.camion.unique().tolist())
    gps_h = (
        rt[(rt.dt > 0) & (rt.dt <= 300)]
        .groupby(["camion", "dia"])["dt"]
        .sum()
        .div(3600.0)
        .unstack(fill_value=0.0)
        .reindex(index=cams_todos, columns=dias_todos, fill_value=0.0)
    )
    q_pct = (
        rt[rt.velocidad > 10]
        .groupby(["camion", "dia"])["caudal"]
        .apply(lambda s: (s > 0.5).mean() * 100.0)
        .unstack(fill_value=0.0)
        .reindex(index=cams_todos, columns=dias_todos, fill_value=0.0)
    )
    estado_mat = np.where(gps_h.values < 6.0, 0, np.where(q_pct.values < 10.0, 1, 2))
    hover_mat = np.empty(estado_mat.shape, dtype=object)
    for ic, cam in enumerate(cams_todos):
        for idia, dia_s in enumerate(dias_todos):
            est_txt = ["Sin GPS / apagón (<6 h)", "Caudalímetro en 0,0 L/h", "Operativo (GPS + caudal)"][estado_mat[ic, idia]]
            hover_mat[ic, idia] = f"{cam} · {dia_s}<br>GPS: {gps_h.values[ic, idia]:.1f} h · Caudal activo: {q_pct.values[ic, idia]:.0f}%<br>{est_txt}"

    f5 = make_subplots(
        rows=1,
        cols=2,
        subplot_titles=(
            f"Combustible L/km vs quintil de carga (n={len(r):,}, caudal sano)",
            "Salud diaria de sensores: apagón GPS (CA-03) y caudal=0 (CA-04)",
        ),
        column_widths=[0.46, 0.54],
        horizontal_spacing=0.12,
    )
    f5.add_scatter(
        x=s_q.x.round(1),
        y=s_q.y.round(3),
        mode="lines+markers",
        name="L/km según sensor (+0,013 L/t, t=3,01)",
        line=dict(color=AZUL, width=3),
        marker=dict(size=8),
        row=1,
        col=1,
    )
    f5.add_scatter(
        x=d_q.x.round(1),
        y=d_q.y.round(3),
        mode="lines+markers",
        name="L/km según despacho (invertido)",
        line=dict(color=GRIS, width=2.5, dash="dot"),
        marker=dict(size=8),
        row=1,
        col=1,
    )
    f5.add_heatmap(
        z=estado_mat,
        x=dias_todos,
        y=cams_todos,
        text=hover_mat,
        hoverinfo="text",
        zmin=0,
        zmax=2,
        showscale=False,
        colorscale=[
            [0.0, "#fee2e2"], [0.33, "#ef4444"],   # 0: Rojo = Apagón GPS (CA-03)
            [0.34, "#fef3c7"], [0.66, "#f59e0b"],  # 1: Ámbar = Caudalímetro muerto en 0 (CA-04 desde 27-ago)
            [0.67, "#dcfce7"], [1.0, "#16a34a"],   # 2: Verde = GPS + Caudal operativos
        ],
        row=1,
        col=2,
    )
    f5.update_xaxes(title_text="Toneladas por viaje (mediana del quintil)", row=1, col=1)
    f5.update_yaxes(title_text="Litros / km en tramo cargado", row=1, col=1)
    f5.update_xaxes(title_text="Día (rojo = sin GPS; ámbar = caudalímetro en 0; verde = OK)", row=1, col=2)
    f5.update_layout(
        title="5. Validación energética independiente y auditoría de instrumentación a bordo",
        height=440,
        legend=dict(orientation="h", y=-0.24),
    )
    figs.append(f5)

for fig in figs:
    fig.update_layout(
        template="plotly_white",
        font=dict(family="Segoe UI, system-ui, Arial", size=13),
        margin=dict(l=58, r=28, t=68, b=64),
    )

# Agregado compacto por Guardia (día + turno + pala) con histograma pre-agregado en bins de 5 t
# para que el usuario final filtre y cambie umbrales en vivo SIN exponer viajes individuales.
bins_sim = np.arange(100, 290, 5)  # 37 bins de 5 t (100..285)
guardias_json = []
for (dia_g, turno_g, pala_g, carg_g), g in c.groupby(["dia", "turno", "pala", "carguio"]):
    gv = g[g.toneladas.notna() & g.toneladas_reales.notna() & (g.toneladas_reales > 0)]
    gr = g[g.toneladas_reales.notna() & (g.toneladas_reales > 0)]
    hist_5t, _ = np.histogram(gr.toneladas_reales.clip(100, 284.9), bins=bins_sim)
    guardias_json.append(
        {
            "d": dia_g,
            "tu": turno_g,
            "p": pala_g,
            "cg": carg_g,
            "nt": int(len(g)),
            "nv": int(len(gv)),
            "nr": int(len(gr)),
            "td": round(float(gv.toneladas.sum()), 1),
            "ts": round(float(gv.toneladas_reales.sum()), 1),
            "ts_all": round(float(gr.toneladas_reales.sum()), 1),
            "med": round(float(gr.toneladas_reales.median()), 1) if len(gr) else 0.0,
            "tc": round(float(g.t_carga.median()), 1),
            "anom": int((g.toneladas.isna() | g.toneladas_reales.isna() | (g.toneladas_reales == 0)).sum()),
            "f235": int((g.toneladas.round(3) == NOMINAL).sum()),
            "h": hist_5t.tolist(),
        }
    )

html_figs = "".join(f'<div class="fig">{fg.to_html(full_html=False, include_plotlyjs=False)}</div>' for fg in figs)
pct = lambda x: f"{x:+.1%}".replace(".", ",")
num = lambda x, d=1: f"{x:,.{d}f}".replace(",", " ").replace(".", ",")

HTML = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Conciliación de Acarreo y Monitor Operativo — Reto GUNJOP</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>
  :root {{ --azul:{AZUL}; --naranja:{NARANJA}; --rojo:{ROJO}; --verde:{VERDE}; --borde:#e5e7eb; --fondo:#f8fafc; }}
  * {{ box-sizing:border-box; }}
  body {{ font-family:'Segoe UI',system-ui,Arial,sans-serif; max-width:1140px; margin:auto; padding:24px 20px 48px; color:#111827; line-height:1.55; background:#ffffff; }}
  header {{ border-bottom:2px solid var(--borde); padding-bottom:14px; margin-bottom:20px; }}
  .tag {{ display:inline-block; background:#dbeafe; color:#1e40af; font-weight:600; font-size:12px; padding:3px 10px; border-radius:999px; margin-bottom:8px; }}
  h1 {{ font-size:28px; line-height:1.22; margin:0 0 6px; color:#0f172a; }}
  h2 {{ font-size:21px; margin:32px 0 12px; color:#0f172a; border-bottom:1px solid var(--borde); padding-bottom:6px; }}
  .sub {{ color:#475569; margin:0; font-size:14.5px; }}
  .resumen {{ background:var(--fondo); border-left:4px solid var(--azul); border-radius:8px; padding:16px 20px; margin:18px 0; }}
  .resumen h2 {{ border:none; margin:0 0 8px; padding:0; font-size:18px; }}
  .resumen ul {{ margin:0; padding-left:20px; }}
  .resumen li {{ margin-bottom:6px; }}
  .formula-box {{ background:#fff7ed; border:1px solid #fed7aa; border-left:4px solid var(--naranja); border-radius:8px; padding:14px 18px; margin:18px 0; font-size:14.5px; }}
  .formula-box code {{ background:#ffedd5; padding:2px 6px; border-radius:4px; font-weight:700; color:#9a3412; }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(210px,1fr)); gap:12px; margin:20px 0; }}
  .k {{ border:1px solid var(--borde); border-radius:10px; padding:14px 16px; background:#fff; box-shadow:0 1px 2px rgba(0,0,0,.03); }}
  .k b {{ display:block; font-size:25px; color:#0f172a; line-height:1.2; margin-bottom:4px; }}
  .k span {{ color:#475569; font-size:13.5px; }}
  .k.alerta b {{ color:var(--naranja); }}
  .k.ok b {{ color:var(--verde); }}
  .fig {{ margin:26px 0; border:1px solid var(--borde); border-radius:10px; padding:10px; background:#fff; }}
  .tool {{ background:var(--fondo); border:1px solid #cbd5e1; border-radius:12px; padding:20px; margin:28px 0; }}
  .tool h2 {{ margin-top:0; border-bottom:none; padding-bottom:0; }}
  .controles {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:12px; margin:14px 0 18px; align-items:end; }}
  .ctrl label {{ display:block; font-size:12.5px; font-weight:600; color:#334155; margin-bottom:4px; }}
  .ctrl select, .ctrl input {{ width:100%; padding:7px 10px; border:1px solid #cbd5e1; border-radius:6px; font-size:13.5px; background:#fff; }}
  .btn {{ background:var(--azul); color:#fff; border:none; border-radius:6px; padding:8px 14px; font-size:13.5px; font-weight:600; cursor:pointer; width:100%; }}
  .btn:hover {{ background:#1e40af; }}
  .badge {{ display:inline-block; padding:2px 8px; border-radius:999px; font-size:12px; font-weight:600; }}
  .b-ok {{ background:#dcfce7; color:#166534; }}
  .b-warn {{ background:#ffedd5; color:#9a3412; }}
  .b-err {{ background:#fee2e2; color:#991b1b; }}
  .tabla-scroll {{ max-height:370px; overflow:auto; border:1px solid var(--borde); border-radius:8px; background:#fff; }}
  table {{ border-collapse:collapse; width:100%; font-size:13.5px; }}
  th {{ position:sticky; top:0; background:#f1f5f9; color:#1e293b; font-weight:600; z-index:1; }}
  td, th {{ border-bottom:1px solid var(--borde); padding:8px 10px; text-align:left; vertical-align:top; }}
  td.num, th.num {{ text-align:right; font-variant-numeric:tabular-nums; }}
  .acc li {{ margin-bottom:10px; }}
  .nota {{ color:#64748b; font-size:12.5px; margin-top:26px; border-top:1px solid var(--borde); padding-top:12px; }}
</style>
</head>
<body>
<header>
  <span class="tag">Reto técnico GUNJOP · Operaciones Mina a Tajo Abierto</span>
  <h1>Una fórmula rota en el despacho borra 198 kt al mes e invierte el ranking de las palas</h1>
  <p class="sub">Flota de 6 camiones de acarreo · 15 ago – 14 sep 2026 · {num(k['n'], 0)} viajes conciliables de {num(k['n_total'], 0)} ciclos registrados y 2,26 M puntos de telemetría</p>
</header>

<div class="resumen">
  <h2>En pocas palabras (resumen ejecutivo)</h2>
  <ul>
    <li><b>El despacho no está usando la carga real:</b> los {num(k['n_toneladas_nn'], 0)} registros con dato en <code>toneladas</code> terminan en <code>4</code> en el tercer decimal y siguen la expresión <code>234,954 − 0,10 × X</code>, que le <b>resta</b> a la constante fija <code>234,954 t</code> el 10&nbsp;% de una variable de carga <code>X</code> (con resolución de 0,1 t, muy cercana al sensor).</li>
    <li><b>El efecto es de +197,8 mil toneladas (+10,8&nbsp;%) en un mes:</b> el despacho reporta <b>{num(k['desp_kt'])} kt</b> (~211,5 t/viaje), mientras los sensores a bordo miden <b>{num(k['sens_kt'])} kt</b> (media {num(k['sens_mean'])} t; mediana {num(k['sens_med'])} t). Si <code>234,954 t</code> corresponde a la capacidad nominal del camión (~259 toneladas cortas), la flota además cumple la regla 10/10/20.</li>
    <li><b>La fórmula oculta el cuello de botella real en FR01 (ripios):</b> como resta <code>0,10 × X</code>, mientras <i>menos</i> carga un camión, <i>más</i> toneladas le acredita el despacho. En <b>FR01</b> la carga mediana real cae a <b>{num(k['fr_med'])} t</b> y el carguío tarda <b>{num(k['fr_tcarga'])} min</b> (casi el doble que los {num(k['otras_tcarga'])} min del resto), pero en el reporte del despacho FR01 figura primera en tonelaje por viaje ({num(k['fr_desp_mean'])} t vs {num(k['nfr_desp_mean'])} t).</li>
    <li><b>El consumo de combustible respalda al sensor:</b> integrando el caudalímetro en la ruta principal (excluyendo sensores inoperativos y controlando por camión), el consumo sube significativamente con la carga del sensor (<code>+0,0134 L/t</code>, <i>t</i> = 3,01) y no con el despacho.</li>
    <li><b>Dos camiones tienen fallas silenciosas de instrumentación:</b> <b>CA-03</b> perdió el 62&nbsp;% de las horas de GPS/telemetría del mes, y el caudalímetro de <b>CA-04</b> murió el 27 de agosto (19 días seguidos marcando <code>0,0 L/h</code> con GPS normal).</li>
  </ul>
</div>

<div class="formula-box">
  <b>Evidencia no circular de la fórmula (<code>toneladas = 234,954 − 0,10 × X</code>):</b>
  el 100&nbsp;% de los {num(k['n_toneladas_nn'], 0)} valores no nulos termina en <code>.xx4</code>, de modo que <code>X = 10 × (234,954 − toneladas)</code> siempre tiene resolución exacta de <code>0,1 t</code>; además, <code>X</code> coincide exactamente al décimo de tonelada con la columna independiente <code>toneladas_reales</code> en <b>{num(k['n_x_igual_sensor'], 0)} viajes válidos ({k['pct_x_igual_sensor']:.1%})</b>, tiene diferencia mediana <code>0,0 t</code> y correlación <b>+0,76</b> (para <code>X &gt; 0</code>). <i>Hipótesis operativa plausible:</i> <code>234,954 t</code> representa el factor nominal configurado (~259 st × 0,90716) y <code>X</code> una primera lectura del pesaje antes del valor final en <code>toneladas_reales</code>. Cuando <code>X = 0,0 t</code> ({k['n_falso_235']} viajes), la fórmula imputa <b>234,954 t</b>; y hay <b>{k['n_sin_despacho_con_carga']} viajes con carga real ({num(k['kt_sin_despacho'], 2)} kt)</b> con despacho en <code>NULL</code>.
</div>

<div class="kpis">
  <div class="k"><b>{num(k['desp_kt'])} kt</b><span>reporta el despacho (~{num(k['desp_med'])} t/viaje)</span></div>
  <div class="k"><b>{num(k['sens_kt'])} kt</b><span>miden los sensores (mediana {num(k['sens_med'])} t)</span></div>
  <div class="k alerta"><b>{num(k['dif_kt'])} kt ({pct(k['dif_pct'])})</b><span>brecha mensual por la fórmula rota</span></div>
  <div class="k ok"><b>1,0 % &gt; 110 % · 0 % &gt; 120 %</b><span>10/10/20 (si nominal = 235 t; editable abajo)</span></div>
</div>

{html_figs}

<div class="tool" id="monitor-operativo">
  <h2>Herramienta operativa: Conciliación y alertas por guardia (Supervisor / Despacho)</h2>
  <p class="sub">Ajuste los parámetros operativos (capacidad nominal, umbral de subcarga por tipo de material o filtros de turno/pala) para identificar guardias críticas y descargar la conciliación lista para seguimiento.</p>
  <div class="controles">
    <div class="ctrl">
      <label for="f-pala">Pala / Cargador</label>
      <select id="f-pala"><option value="TODAS">Todas las palas (9)</option></select>
    </div>
    <div class="ctrl">
      <label for="f-turno">Turno</label>
      <select id="f-turno">
        <option value="TODOS">Ambos turnos (A y B)</option>
        <option value="A">Turno Día (A)</option>
        <option value="B">Turno Noche (B)</option>
      </select>
    </div>
    <div class="ctrl">
      <label for="f-bajo">Alerta subcarga (&lt; t, múltiplos de 5)</label>
      <input type="number" id="f-bajo" value="200" min="150" max="235" step="5">
    </div>
    <div class="ctrl">
      <label for="f-nominal">Capacidad nominal camión (t)</label>
      <input type="number" id="f-nominal" value="235" min="210" max="260" step="1">
    </div>
    <div class="ctrl">
      <label for="f-vista">Agrupar tabla por</label>
      <select id="f-vista">
        <option value="pala">Resumen mensual por Pala</option>
        <option value="guardia">Guardias con alerta (Día · Turno · Pala)</option>
      </select>
    </div>
    <div class="ctrl">
      <button class="btn" id="btn-csv" type="button">Descargar tabla CSV</button>
    </div>
  </div>

  <div class="kpis" id="sim-kpis"></div>

  <div class="tabla-scroll">
    <table id="sim-tabla">
      <thead id="sim-thead"></thead>
      <tbody id="sim-tbody"></tbody>
    </table>
  </div>
</div>

<h2>Qué hacer (plan de acción inmediato)</h2>
<ol class="acc">
  <li><b>Corregir la fórmula del despacho y validar contra balanza de chancadora.</b> Reemplazar la expresión rota <code>234,954 − 0,10 × X</code> en el ETL/sistema de despacho por la medición validada de <code>toneladas_reales</code> (con regla explícita: si <code>toneladas_reales</code> es nulo o &lt; 50 t, marcar viaje para revisión en lugar de imputar <code>234,954 t</code>, y recuperar los {k['n_sin_despacho_con_carga']} viajes con <code>toneladas IS NULL</code> hacia chancadoras). Contrastar una semana de los viajes a <code>CHANCADORA_OXI</code> (998 viajes) y <code>CHANCADORA_SUL</code> (408 viajes) contra el pesómetro de faja para dejar certificado el factor de calibración fino (±1–2&nbsp;%).</li>
  <li><b>Intervenir el frente FR01 (botadero de ripios) separando densidad vs operación.</b> El ripio lixiviado tiene menor densidad aparente y puede llenar la tolva por volumen antes de llegar a 235 t (techo teórico máximo: ~{k['fr_viajes']:.0f} viajes o ≈{k['fr_horas']:.0f} horas-camión al mes si alcanzara {num(med_flota)} t, cifra que debe ajustarse por el factor de llenado volumétrico real del ripio). Sin embargo, el tiempo mediano de carguío de <b>{num(k['fr_tcarga'])} min</b> (vs {num(k['otras_tcarga'])} min en las demás palas) confirma una restricción operativa real en geometría de frente, fragmentación o acoplamiento cargador-camión. Fijar una meta propia para ripios (p. ej., 210–215 t y carguío &lt; 7 min) y controlarla por turno con el monitor superior o la Consulta 3 de <code>sql/conciliacion.sql</code>.</li>
  <li><b>Ordenes de mantenimiento para telemetría de CA-03 y CA-04.</b> Revisar antena/gateway GPS en <b>CA-03</b> (solo 284 h con señal de 744 h del mes, pese a completar 1 567 viajes) y reemplazar/revisar integración CAN/J1939 del sensor de flujo de combustible en <b>CA-04</b> (congelado en <code>0,0 L/h</code> desde el 27 de agosto durante 19 días continuos). La Consulta 4 de <code>sql/conciliacion.sql</code> automatiza ambas alertas cada día.</li>
  <li><b>Estandarizar maestros e integridad en base de datos.</b> Unificar códigos de camión (<code>CA03</code> vs <code>CA-03</code>) y nombres de frente (<code>MJ-764_C1</code> vs <code>MJ-764-C1</code>), descartar el odómetro acumulado <code>combustible</code> para KPIs energéticos (tiene reinicios masivos) y filtrar/limpiar <code>cota</code> antes de cualquier modelo de pendientes.</li>
</ol>

<h2>Resumen de problemas de datos e instrumentación detectados</h2>
<table>
  <tr><th>Hallazgo técnico</th><th>Evidencia en los datos</th><th>Impacto operativo si no se corrige</th></tr>
  <tr><td>Fórmula invertida en <code>ciclos.toneladas</code></td><td>100&nbsp;% de filas cumplen <code>234,954 − 0,10·X</code>; cuando <code>X=0</code> asigna 234,954 t ({k['n_falso_235']} viajes) y deja {k['n_sin_despacho_con_carga']} viajes cargados en <code>NULL</code>.</td><td>Subestima ~198 kt/mes, invierte la correlación (−0,67) y hace que las palas con subcarga parezcan las de mayor tonelaje por viaje.</td></tr>
  <tr><td>Caudalímetro muerto en <code>CA-04</code> desde el 27-ago</td><td>19 días continuos con GPS activo (718 h/mes) pero <code>caudal = 0,0 L/h</code> (986 tramos cargados con 0 L).</td><td>Sesga a la baja cualquier cálculo o regresión de consumo de combustible si solo se filtra por cobertura GPS.</td></tr>
  <tr><td>Apagón parcial de telemetría en <code>CA-03</code></td><td>Solo 284,1 h cubiertas de 744 h (~38&nbsp;% del mes), siendo el 2.º camión con más viajes (1 567).</td><td>Deja a CA-03 fuera del monitoreo de velocidad, ralentí y rutas.</td></tr>
  <tr><td>Reinicios en contador acumulado <code>combustible</code></td><td>Saltos negativos y reinicios (en CA-23 la suma de diferencias da −581 mil L; en CA-01/CA-24 salta a 11,3 M).</td><td>Inutiliza el contador acumulado; el consumo debe medirse integrando <code>caudal</code> sobre <code>dt ≤ 60 s</code>.</td></tr>
  <tr><td>Llaves inconsistentes entre tablas y frentes</td><td><code>CA03</code> en <code>ciclos</code> vs <code>CA-03</code> en <code>telemetria</code>; frentes duplicados (<code>MJ-764_C1</code> / <code>MJ-764-C1</code>).</td><td>Rompe cruces directos SQL y fragmenta reportes por frente de minado.</td></tr>
  <tr><td>Columna <code>cota</code> incompleta y con valores fuera de rango</td><td>100&nbsp;% nula en CA-13 y CA-23 (~64&nbsp;% global) y extremos imposibles (−1 926 m a 2 385 m).</td><td>Impide calcular pendientes reales sin un modelo digital de terreno (MDT) limpio.</td></tr>
</table>

<p class="nota">Generado de forma reproducible por <code>analisis/reporte.py</code> y respaldado por <code>sql/conciliacion.sql</code>. Privacidad: este documento contiene exclusivamente métricas agregadas (ningún registro individual crudo). La evaluación 10/10/20 usa por defecto {num(NOMINAL, 3)} t como capacidad nominal tentativa (editable en el simulador tras confirmar ficha técnica del camión).</p>

<script>
const GUARDIAS = {json.dumps(guardias_json, ensure_ascii=False)};
const BINS_START = 100, BIN_W = 5;

const selPala = document.getElementById('f-pala');
const selTurno = document.getElementById('f-turno');
const inpBajo = document.getElementById('f-bajo');
const inpNom = document.getElementById('f-nominal');
const selVista = document.getElementById('f-vista');
const divKpis = document.getElementById('sim-kpis');
const thead = document.getElementById('sim-thead');
const tbody = document.getElementById('sim-tbody');

const palasUnicas = [...new Set(GUARDIAS.map(g => g.p))].sort();
palasUnicas.forEach(p => {{
  const o = document.createElement('option');
  o.value = p; o.textContent = p === 'FR01' ? 'FR01 (Botadero Ripios)' : p;
  selPala.appendChild(o);
}});

function contarBajo(h, thr) {{
  let s = 0;
  for (let i = 0; i < h.length; i++) {{
    const bEnd = BINS_START + (i + 1) * BIN_W;
    const bStart = BINS_START + i * BIN_W;
    if (bEnd <= thr) s += h[i];
    else if (bStart < thr) s += Math.round(h[i] * (thr - bStart) / BIN_W);
  }}
  return s;
}}

function contarSobre(h, thr) {{
  let s = 0;
  for (let i = 0; i < h.length; i++) {{
    const bStart = BINS_START + i * BIN_W;
    const bEnd = BINS_START + (i + 1) * BIN_W;
    if (bStart >= thr) s += h[i];
    else if (bEnd > thr) s += Math.round(h[i] * (bEnd - thr) / BIN_W);
  }}
  return s;
}}

const fmt = (n, d=1) => n.toLocaleString('es-PE', {{minimumFractionDigits:d, maximumFractionDigits:d}});
let filasActualesCSV = [];

function renderSim() {{
  const pala = selPala.value;
  const turno = selTurno.value;
  const bajo = parseFloat(inpBajo.value) || 200;
  const nom = parseFloat(inpNom.value) || 235;
  const lim110 = 1.10 * nom;
  const lim120 = 1.20 * nom;
  const vista = selVista.value;

  const fil = GUARDIAS.filter(g => (pala === 'TODAS' || g.p === pala) && (turno === 'TODOS' || g.tu === turno));
  let nv = 0, nr = 0, td = 0, ts = 0, nBajo = 0, n110 = 0, n120 = 0, nAnom = 0;
  fil.forEach(g => {{
    nv += g.nv; nr += g.nr; td += g.td; ts += g.ts; nAnom += g.anom;
    nBajo += contarBajo(g.h, bajo);
    n110 += contarSobre(g.h, lim110);
    n120 += contarSobre(g.h, lim120);
  }});
  const difKt = (ts - td) / 1000;
  const difPct = td > 0 ? ((ts / td - 1) * 100) : 0;
  const pctBajo = nr > 0 ? (100 * nBajo / nr) : 0;
  const pct110 = nr > 0 ? (100 * n110 / nr) : 0;
  const pct120 = nr > 0 ? (100 * n120 / nr) : 0;
  const cumple101020 = (pct110 <= 10.0) && (pct120 < 0.2);

  divKpis.innerHTML = `
    <div class="k"><b>${{fmt(nv,0)}} viajes</b><span>Despacho: ${{fmt(td/1000,1)}} kt · Sensor: ${{fmt(ts/1000,1)}} kt</span></div>
    <div class="k ${{Math.abs(difPct) > 5 ? 'alerta' : ''}}"><b>${{difKt >= 0 ? '+' : ''}}${{fmt(difKt,1)}} kt (${{difPct >= 0 ? '+' : ''}}${{fmt(difPct,1)}}%)</b><span>Brecha Sensor vs Despacho en selección</span></div>
    <div class="k ${{pctBajo > 10 ? 'alerta' : ''}}"><b>${{fmt(nBajo,0)}} viajes (${{fmt(pctBajo,1)}}%)</b><span>En subcarga (&lt; ${{fmt(bajo,0)}} t) · Anómalos/NULL: ${{nAnom}}</span></div>
    <div class="k ${{cumple101020 ? 'ok' : 'alerta'}}"><b>${{cumple101020 ? 'CUMPLE 10/10/20' : 'REVISAR 10/10/20'}}</b><span>&gt;110% (${{fmt(lim110,1)}} t): ${{fmt(pct110,1)}}% · &gt;120%: ${{fmt(pct120,1)}}%</span></div>
  `;

  filasActualesCSV = [];
  if (vista === 'pala') {{
    thead.innerHTML = '<tr><th>Pala</th><th>Zona principal</th><th class="num">Viajes</th><th class="num">Despacho (kt)</th><th class="num">Sensor (kt)</th><th class="num">Brecha (%)</th><th class="num">Subcarga (&lt;' + fmt(bajo,0) + ' t)</th><th class="num">&gt;110% nom</th><th class="num">Carguío med (min)</th><th>Estado operativo</th></tr>';
    const porP = {{}};
    fil.forEach(g => {{
      if (!porP[g.p]) porP[g.p] = {{p:g.p, cg:g.cg, nv:0, nr:0, td:0, ts:0, b:0, s110:0, tcs:[], anom:0}};
      const o = porP[g.p];
      o.nv += g.nv; o.nr += g.nr; o.td += g.td; o.ts += g.ts; o.anom += g.anom;
      o.b += contarBajo(g.h, bajo); o.s110 += contarSobre(g.h, lim110);
      o.tcs.push(g.tc);
    }});
    const arr = Object.values(porP).sort((a,b) => (a.ts/a.td) - (b.ts/b.td));
    filasActualesCSV.push(['pala','carguio','viajes','despacho_kt','sensor_kt','brecha_pct','pct_subcarga','pct_sobre_110','carguio_med_min','estado']);
    tbody.innerHTML = arr.map(o => {{
      const bp = o.td > 0 ? ((o.ts/o.td - 1)*100) : 0;
      const pb = o.nr > 0 ? (100*o.b/o.nr) : 0;
      const p110 = o.nr > 0 ? (100*o.s110/o.nr) : 0;
      const tcm = o.tcs.sort((x,y)=>x-y)[Math.floor(o.tcs.length/2)] || 0;
      let est = '<span class="badge b-ok">Carga OK · Corregir despacho</span>';
      let estTxt = 'Carga OK - Corregir despacho';
      if (pb >= 15 || tcm >= 8.0) {{ est = '<span class="badge b-err">Subcarga + Carguío lento</span>'; estTxt = 'ALERTA Subcarga + Carguio lento'; }}
      else if (p110 > 10) {{ est = '<span class="badge b-warn">Excede 10% sobre 110%</span>'; estTxt = 'Excede 10/10/20'; }}
      filasActualesCSV.push([o.p, o.cg, o.nv, (o.td/1000).toFixed(2), (o.ts/1000).toFixed(2), bp.toFixed(1), pb.toFixed(1), p110.toFixed(1), tcm.toFixed(1), estTxt]);
      return `<tr><td><b>${{o.p}}</b></td><td>${{o.cg}}</td><td class="num">${{fmt(o.nv,0)}}</td><td class="num">${{fmt(o.td/1000,1)}}</td><td class="num">${{fmt(o.ts/1000,1)}}</td><td class="num"><b>${{bp>=0?'+':''}}${{fmt(bp,1)}}%</b></td><td class="num">${{fmt(pb,1)}}%</td><td class="num">${{fmt(p110,1)}}%</td><td class="num">${{fmt(tcm,1)}}</td><td>${{est}}</td></tr>`;
    }}).join('');
  }} else {{
    thead.innerHTML = '<tr><th>Día</th><th>Turno</th><th>Pala</th><th class="num">Viajes</th><th class="num">Mediana real (t)</th><th class="num">Viajes &lt;' + fmt(bajo,0) + ' t</th><th class="num">Viajes &gt;' + fmt(lim110,0) + ' t</th><th class="num">Carguío med (min)</th><th class="num">NULL/0</th><th>Acción sugerida en guardia</th></tr>';
    const filasG = fil.map(g => ({{
      ...g, nb: contarBajo(g.h, bajo), n110: contarSobre(g.h, lim110)
    }})).filter(g => g.nb >= 2 || g.n110 >= 2 || g.anom >= 2).sort((a,b) => (b.nb - a.nb) || b.d.localeCompare(a.d));
    filasActualesCSV.push(['dia','turno','pala','viajes','mediana_real_t','viajes_subcarga','viajes_sobre_110','carguio_med_min','anomalos_null_cero','accion']);
    tbody.innerHTML = filasG.slice(0, 120).map(g => {{
      const pb = g.nr > 0 ? (100*g.nb/g.nr) : 0;
      let acc = '<span class="badge b-warn">Revisar pesaje / NULL</span>';
      let accTxt = 'Revisar pesaje / NULL';
      if (pb >= 25 && g.tc >= 8) {{ acc = '<span class="badge b-err">Inspeccionar frente y carguío</span>'; accTxt = 'Inspeccionar frente y carguio'; }}
      else if (g.nb >= 3) {{ acc = '<span class="badge b-warn">Verificar factor llenado / densidad</span>'; accTxt = 'Verificar llenado / densidad'; }}
      else if (g.n110 >= 2) {{ acc = '<span class="badge b-warn">Controlar pases de cuchara (&gt;110%)</span>'; accTxt = 'Controlar sobrecarga >110%'; }}
      filasActualesCSV.push([g.d, g.tu, g.p, g.nr, g.med.toFixed(1), g.nb, g.n110, g.tc.toFixed(1), g.anom, accTxt]);
      return `<tr><td>${{g.d}}</td><td>${{g.tu}}</td><td><b>${{g.p}}</b></td><td class="num">${{g.nr}}</td><td class="num">${{fmt(g.med,1)}}</td><td class="num"><b>${{g.nb}}</b> (${{fmt(pb,0)}}%)</td><td class="num">${{g.n110}}</td><td class="num">${{fmt(g.tc,1)}}</td><td class="num">${{g.anom}}</td><td>${{acc}}</td></tr>`;
    }}).join('');
  }}
}}

[selPala, selTurno, inpBajo, inpNom, selVista].forEach(el => el.addEventListener('input', renderSim));
document.getElementById('btn-csv').addEventListener('click', () => {{
  const csv = filasActualesCSV.map(r => r.join(',')).join('\\n');
  const blob = new Blob([csv], {{type:'text/csv;charset=utf-8;'}});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `conciliacion_acarreo_${{selVista.value}}.csv`;
  a.click();
}});
renderSim();
</script>
</body>
</html>"""

(OUT / "index.html").write_text(HTML, encoding="utf-8")
(OUT / "kpis.json").write_text(json.dumps(k, indent=2, ensure_ascii=False), encoding="utf-8")
print("Generado:", OUT / "index.html", f"({(OUT / 'index.html').stat().st_size:,} bytes)")
print(json.dumps({x: round(y, 4) if isinstance(y, float) else y for x, y in k.items()}, indent=2))

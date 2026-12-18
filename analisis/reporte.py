"""Genera docs/index.html: el reporte de conciliación despacho vs sensor de carga.
Entrada: data/ciclos.csv.gz (descargar.py) y data/ciclos_tel.pkl (verificar_combustible.py).
Umbrales configurables abajo."""
import json
from pathlib import Path
import numpy as np, pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

RAIZ = Path(__file__).resolve().parents[1]; D = RAIZ / "data"; OUT = RAIZ / "docs"; OUT.mkdir(exist_ok=True)
BAJO, ALTO = 200.0, 250.0   # t: umbrales de carga baja / alta (ajustables por la operación)
AZUL, NARANJA, GRIS = "#2563eb", "#ea580c", "#6b7280"

c = pd.read_csv(D / "ciclos.csv.gz", encoding="utf-8")
for k in ["llega_carguio", "sale_cargado", "llega_descarga", "sale_vacio", "fin"]:
    c[k] = pd.to_datetime(c[k], format="ISO8601")
v = c[c.toneladas.notna() & c.toneladas_reales.notna() & (c.toneladas_reales > 0)].copy()
v["dia"] = v.llega_carguio.dt.date
v["t_carga"] = (v.sale_cargado - v.llega_carguio).dt.total_seconds() / 60

desp, sens = v.toneladas.sum(), v.toneladas_reales.sum()
fr = v[v.pala == "FR01"]; nfr = v[v.pala != "FR01"]
k = {
    "n": len(v), "n_total": len(c), "desp_kt": desp / 1e3, "sens_kt": sens / 1e3, "dif_kt": (sens - desp) / 1e3,
    "dif_pct": sens / desp - 1, "pct_sobre": (v.toneladas_reales > v.toneladas).mean(),
    "desp_p5": v.toneladas.quantile(.05), "desp_p95": v.toneladas.quantile(.95),
    "sens_med": v.toneladas_reales.median(), "desp_med": v.toneladas.median(),
    "fr_pct": fr.toneladas_reales.sum() / fr.toneladas.sum() - 1, "fr_bajo": (fr.toneladas_reales < BAJO).mean(),
    "fr_med": fr.toneladas_reales.median(), "fr_n": len(fr), "fr_tcarga": fr.t_carga.median(),
    "otras_tcarga": nfr.t_carga.median(), "nfr_pct": nfr.toneladas_reales.sum() / nfr.toneladas.sum() - 1,
    "pct_alto": (v.toneladas_reales > ALTO).mean(),
}
med_flota = nfr.toneladas_reales.median()
deficit = (med_flota - fr.toneladas_reales).clip(lower=0).sum()
k["fr_viajes"] = deficit / med_flota
k["fr_horas"] = k["fr_viajes"] * ((fr.fin - fr.llega_carguio).dt.total_seconds() / 60).median() / 60

figs = []
# 1. Distribuciones
f = go.Figure()
f.add_histogram(x=v.toneladas, name="Despacho (lo que se reporta)", marker_color=GRIS, xbins=dict(start=150, end=280, size=2), opacity=.75)
f.add_histogram(x=v.toneladas_reales, name="Sensor de carga del camión", marker_color=AZUL, xbins=dict(start=150, end=280, size=2), opacity=.75)
f.update_layout(barmode="overlay", title="Toneladas por viaje: el despacho pone casi siempre ~211 t; el sensor mide ~236 t",
                xaxis_title="toneladas por viaje", yaxis_title="viajes", legend=dict(orientation="h", y=-0.2))
figs.append(f)
# 2. Diario
d = v.groupby("dia").agg(desp=("toneladas", "sum"), sens=("toneladas_reales", "sum")) / 1e3
f = go.Figure()
f.add_scatter(x=d.index, y=d.desp, name="Despacho", line=dict(color=GRIS, width=2))
f.add_scatter(x=d.index, y=d.sens, name="Sensor", line=dict(color=AZUL, width=2), fill="tonexty", fillcolor="rgba(37,99,235,.12)")
f.update_layout(title="Toneladas movidas por día (kt): la brecha aparece todos los días, no es un evento",
                yaxis_title="kt por día", legend=dict(orientation="h", y=-0.2))
figs.append(f)
# 3. Por pala
p = v.groupby("pala").apply(lambda g: pd.Series({"dif": g.toneladas_reales.sum() / g.toneladas.sum() - 1,
                                                  "bajo": (g.toneladas_reales < BAJO).mean(), "alto": (g.toneladas_reales > ALTO).mean(),
                                                  "n": len(g)}), include_groups=False).sort_values("dif")
f = make_subplots(rows=1, cols=2, subplot_titles=("Sensor vs despacho (%)", f"% de viajes con < {BAJO:.0f} t y > {ALTO:.0f} t"), horizontal_spacing=.15)
f.add_bar(y=p.index, x=p.dif * 100, orientation="h", marker_color=[NARANJA if x < 0 else AZUL for x in p.dif],
          text=[f"{x:+.1%}" for x in p.dif], textposition="outside", showlegend=False, row=1, col=1)
f.add_bar(y=p.index, x=p.bajo * 100, orientation="h", name=f"< {BAJO:.0f} t", marker_color=NARANJA, row=1, col=2)
f.add_bar(y=p.index, x=p.alto * 100, orientation="h", name=f"> {ALTO:.0f} t", marker_color=AZUL, row=1, col=2)
f.update_layout(title="Por pala: en todas el despacho subestima, salvo FR01 (ripios), donde sobrestima", barmode="group",
                height=460, legend=dict(orientation="h", y=-0.15))
figs.append(f)
# 4. Verificación con combustible
tel = D / "ciclos_tel.pkl"
if tel.exists():
    t = pd.read_pickle(tel)
    r = t[(t.carguio == "TAJO JUSTA") & (t.descarga == "BOT-700-DES_RAM_S") & (t.cob_carg > .8) & (t.km_carg > .3)
          & t.toneladas_reales.between(150, 300) & t.toneladas.notna()].copy()
    r["lkm"] = r.l_carg / r.km_carg
    s = r.groupby(pd.qcut(r.toneladas_reales, 5), observed=True).agg(x=("toneladas_reales", "median"), y=("lkm", "median"))
    dd = r.groupby(pd.qcut(r.toneladas.rank(method="first"), 5), observed=True).agg(x=("toneladas", "median"), y=("lkm", "median"))
    f = make_subplots(rows=1, cols=2, subplot_titles=("según el sensor", "según el despacho"), shared_yaxes=True)
    f.add_scatter(x=s.x, y=s.y, mode="lines+markers", line=dict(color=AZUL, width=3), showlegend=False, row=1, col=1)
    f.add_scatter(x=dd.x, y=dd.y, mode="lines+markers", line=dict(color=GRIS, width=3), showlegend=False, row=1, col=2)
    f.update_xaxes(title_text="toneladas (mediana del quintil)"); f.update_yaxes(title_text="litros/km en el tramo cargado", row=1, col=1)
    f.update_layout(title=f"Comprobación independiente: el consumo sube con la carga del sensor, no con la del despacho (Tajo Justa → BOT-700-DES_RAM_S, n={len(r)})")
    figs.append(f)
for f in figs:
    f.update_layout(template="plotly_white", font=dict(family="Segoe UI, Arial", size=13), margin=dict(l=60, r=30, t=70, b=60))

html_figs = "".join(f'<div class="fig">{f.to_html(full_html=False, include_plotlyjs=False)}</div>' for f in figs)
pct = lambda x: f"{x:+.1%}".replace(".", ",")
num = lambda x, d=1: f"{x:,.{d}f}".replace(",", " ").replace(".", ",")
HTML = f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Acarreo: el despacho no mide el tonelaje</title><script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>body{{font-family:'Segoe UI',Arial,sans-serif;max-width:1080px;margin:auto;padding:24px;color:#111827;line-height:1.5}}
h1{{font-size:28px;margin-bottom:4px}}.sub{{color:#4b5563;margin-top:0}}.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin:20px 0}}
.k{{border:1px solid #e5e7eb;border-radius:10px;padding:14px}}.k b{{display:block;font-size:26px}}.k span{{color:#4b5563;font-size:14px}}
.fig{{margin:28px 0}}table{{border-collapse:collapse;width:100%;font-size:14px}}td,th{{border-bottom:1px solid #e5e7eb;padding:8px;text-align:left;vertical-align:top}}
.acc li{{margin-bottom:8px}}.nota{{color:#6b7280;font-size:13px}}
.resumen{{background:#f3f4f6;border-left:4px solid {AZUL};border-radius:8px;padding:14px 18px;margin:18px 0}}.resumen h2{{margin:0 0 6px;font-size:19px}}.resumen li{{margin-bottom:6px}}</style></head><body>
<h1>El despacho no está midiendo las toneladas que mueven los camiones</h1>
<p class="sub">Acarreo, 6 camiones, 15 ago – 14 sep 2026 · {k['n']:,} viajes con despacho y sensor válidos (de {k['n_total']:,})</p>
<div class="resumen"><h2>En pocas palabras</h2><ul>
<li>El despacho anota casi la misma carga en todos los viajes (unas {num(k['desp_med'],0)} t). No la mide.</li>
<li>El sensor de carga de cada camión dice que un viaje típico lleva unas {num(k['sens_med'],0)} t.</li>
<li>En un mes son <b>{num(k['dif_kt'],0)} mil toneladas ({pct(k['dif_pct'])})</b> que no aparecen en el reporte de producción, o bien seis sensores descalibrados en la misma dirección. Con estos datos no se puede saber cuál de los dos números es el correcto; se resuelve comparando una semana contra la balanza de chancadora.</li>
<li>El combustible, que es una fuente independiente, sube cuando el sensor marca más carga y no cuando el despacho marca más. Eso indica que el sensor sí refleja la carga.</li>
<li>En el frente de ripios (pala FR01) pasa lo contrario: los camiones salen con menos carga y el carguío tarda casi el doble.</li></ul></div>
<div class="kpis">
<div class="k"><b>{num(k['desp_kt'])} kt</b><span>reporta el despacho</span></div>
<div class="k"><b>{num(k['sens_kt'])} kt</b><span>miden los sensores de carga</span></div>
<div class="k"><b>{num(k['dif_kt'])} kt ({pct(k['dif_pct'])})</b><span>de diferencia en el mes</span></div>
<div class="k"><b>{k['pct_sobre']:.0%}</b><span>de los viajes llevan más de lo que reporta el despacho</span></div>
</div>
<p><b>Qué pasa.</b> El despacho le asigna a cada viaje casi el mismo valor (entre {num(k['desp_p5'])} y {num(k['desp_p95'])} t en el 90&nbsp;% de los casos): es un factor fijo, no una medición. Los sensores de carga de los camiones marcan una mediana de {num(k['sens_med'])} t, de forma pareja en los 6 camiones, en los dos turnos y todos los días. Resultado: los reportes de producción basados en el despacho subestiman el movimiento en {pct(k['nfr_pct'])} en todas las palas excepto una.</p>
<p><b>La excepción va al revés.</b> En la pala FR01 (botadero de ripios) el despacho acredita más de lo que se carga ({pct(k['fr_pct'])}): la mediana real es {num(k['fr_med'])} t, el {k['fr_bajo']:.0%} de sus {k['fr_n']} viajes sale con menos de {BAJO:.0f} t y el carguío tarda {num(k['fr_tcarga'])} min frente a {num(k['otras_tcarga'])} min en las demás palas. Una parte puede ser normal, porque el ripio es más liviano y el camión se llena de volumen antes de llegar al peso; pero el carguío casi dos veces más largo apunta también a un problema en el frente. Si esos camiones llegaran a la carga típica del resto de la flota serían unos {k['fr_viajes']:.0f} viajes menos al mes (≈{k['fr_horas']:.0f} horas-camión): es un techo, que hay que ajustar con la densidad real del ripio.</p>
{html_figs}
<h2>Qué hacer</h2><ol class="acc">
<li><b>Conciliar antes de corregir.</b> Comparar una semana de toneladas del sensor contra la balanza de chancadora (destinos CHANCADORA_OXI y CHANCADORA_SUL). Si el sensor coincide, reemplazar el factor fijo del despacho por la carga medida del sensor (o, como mínimo, por un factor por pala y material). Si no coincide, recalibrar los sensores: hoy hay dos números de producción y nadie sabe cuál es el bueno.</li>
<li><b>FR01 / ripios.</b> Revisar con el operador del cargador frontal y supervisión por qué sale el {k['fr_bajo']:.0%} de los camiones con menos de {BAJO:.0f} t, teniendo en cuenta que el ripio es más liviano; fijar una meta de carga para ese frente y seguirla por turno con el reporte de este repositorio.</li>
<li><b>Sobrecarga.</b> El {k['pct_alto']:.1%} de los viajes supera {ALTO:.0f} t. Confirmar la capacidad nominal del modelo de camión y aplicar la política de sobrecarga del fabricante (p. ej., 10/10/20) con el umbral correcto; el reporte lo tiene como parámetro.</li>
<li><b>Datos.</b> Ver la tabla siguiente: sin estos arreglos cualquier indicador de la flota sale sesgado.</li></ol>
<h2>Problemas de datos encontrados</h2><table><tr><th>Problema</th><th>Efecto</th></tr>
<tr><td>El camión CA-03 tiene telemetría solo ~38&nbsp;% del mes (284 de 744 h), aunque es de los que más viajes hacen.</td><td>Cualquier análisis de ralentí, velocidad o combustible deja fuera a CA-03. Revisar el equipo GPS/telemetría de ese camión.</td></tr>
<tr><td>El contador acumulado de combustible tiene reinicios y saltos (p. ej., CA-23 suma un descenso neto de 581 mil).</td><td>No sirve para el consumo; usar el caudal integrado (así se hizo aquí).</td></tr>
<tr><td>Los camiones se llaman distinto en cada tabla (<code>CA03</code> en ciclos, <code>CA-03</code> en telemetría).</td><td>Los cruces fallan si no se normaliza.</td></tr>
<tr><td>Un mismo frente aparece con varios nombres (<code>MJ-764_C1</code>, <code>MJ-764-C1</code>; <code>MJ762_C1</code>…).</td><td>Los totales por frente quedan partidos.</td></tr>
<tr><td>Cuando el sensor marca 0 o falta, el despacho a veces registra un valor fijo de 234,954 t.</td><td>Viajes sin carga medida entran al reporte con un tonelaje inventado.</td></tr>
<tr><td>La columna <code>cota</code> falta en ~64&nbsp;% de la telemetría y tiene valores imposibles (−1926 m, 2385 m).</td><td>No se puede usar para pendientes sin limpiarla.</td></tr></table>
<p class="nota">Generado por <code>analisis/reporte.py</code>. Umbrales: carga baja &lt; {BAJO:.0f} t, alta &gt; {ALTO:.0f} t. El análisis no puede saber cuál de los dos números es el verdadero en términos absolutos: demuestra que el despacho no mide la carga y que el sensor sí responde a ella; la calibración absoluta se confirma con la balanza (acción 1).</p>
</body></html>"""
(OUT / "index.html").write_text(HTML, encoding="utf-8")
(OUT / "kpis.json").write_text(json.dumps({x: (float(y) if isinstance(y, (np.floating, float)) else int(y)) for x, y in k.items()}, indent=2), encoding="utf-8")
print("ok", OUT / "index.html"); print(json.dumps({x: round(float(y), 4) for x, y in k.items()}, indent=1))

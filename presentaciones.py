# -*- coding: utf-8 -*-
# =====================================================================================
#  GENERADOR DE PRESENTACIONES (3 decks HTML autocontenidos, offline)
#  AagendAPS — CESFAM Tongoy / PSR Guanaqueros
#
#  1) Informe Ejecutivo           -> salidas/presentaciones/pres_ejecutivo.html
#  2) Dashboard de Gestión (5 estamentos líderes) -> pres_dashboard.html
#  3) Informe de Modelos          -> pres_modelos.html
#
#  Técnicas aplicadas: modelo "aserción-evidencia" (el título es la conclusión, el cuerpo
#  una sola evidencia visual), números grandes, divisores de sección, progresión narrativa,
#  y MODO PRESENTADOR con guión (mensaje clave + guión + tiempo + posibles preguntas).
#  Navegación: →/espacio, ←, Inicio/Fin, F pantalla completa, N notas, O vista general.
#  Imprimible a PDF (una diapositiva por página).
#
#  Solo cifras agregadas (sin RUN ni nombres).
# =====================================================================================
import os, json, base64, datetime as dt
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

OUT = "salidas/presentaciones"
IMG = os.path.join(OUT, "img")
os.makedirs(IMG, exist_ok=True)

C = {"brand": "#0b4ea2", "brand2": "#00857a", "ink": "#16243a", "mut": "#5b6b82",
     "good": "#008a17", "bad": "#ec4647", "warn": "#f2a600", "bg": "#f4f7fb"}
MESES = {1: "Ene", 2: "Feb", 3: "Mar", 4: "Abr", 5: "May", 6: "Jun",
         7: "Jul", 8: "Ago", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dic"}
HOY = dt.date.today().strftime("%d-%m-%Y")

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 17,
                     "axes.edgecolor": "#c9d4e2", "axes.linewidth": 1.0,
                     "axes.grid": True, "grid.alpha": .25, "figure.dpi": 120})


def esn(x):
    try: return f"{int(round(float(x))):,}".replace(",", ".")
    except Exception: return "–"

def esp(x, d=1):
    try: return f"{float(x):.{d}f}".replace(".", ",") + "%"
    except Exception: return "–"


def chart(fig, name):
    fig.tight_layout()
    p = os.path.join(IMG, name)
    fig.savefig(p, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return "data:image/png;base64," + base64.b64encode(open(p, "rb").read()).decode()


# =====================================================================================
#  MOTOR DE SLIDES (CSS + JS)  —  framework común
# =====================================================================================
CSS = r"""
*{margin:0;padding:0;box-sizing:border-box}
:root{--brand:%(brand)s;--brand2:%(brand2)s;--ink:%(ink)s;--mut:%(mut)s;--good:%(good)s;--bad:%(bad)s;--warn:%(warn)s;--bg:%(bg)s;}
html,body{height:100%%;background:#0b1522;font-family:system-ui,-apple-system,'Segoe UI',Roboto,Arial,sans-serif;color:var(--ink);overflow:hidden}
#stage{position:fixed;inset:0;display:flex;align-items:center;justify-content:center}
.slide{position:absolute;width:1280px;height:720px;background:#fff;border-radius:6px;overflow:hidden;
  opacity:0;visibility:hidden;transform:translateY(14px) scale(.985);transition:opacity .4s ease,transform .4s ease;
  box-shadow:0 30px 80px rgba(0,0,0,.45)}
.slide.active{opacity:1;visibility:visible;transform:none}
.slide .pad{position:absolute;inset:0;padding:64px 72px;display:flex;flex-direction:column}
/* barra superior de marca */
.slide .topbar{position:absolute;top:0;left:0;right:0;height:8px;background:linear-gradient(90deg,var(--brand),var(--brand2))}
.eyebrow{font-size:16px;letter-spacing:2px;text-transform:uppercase;color:var(--brand2);font-weight:700}
h1.t{font-size:52px;line-height:1.08;letter-spacing:-.5px;color:var(--ink);margin:6px 0}
h2.t{font-size:38px;line-height:1.12;letter-spacing:-.3px;color:var(--ink);margin:0 0 6px}
.assert{font-size:33px;line-height:1.16;font-weight:700;color:var(--ink);letter-spacing:-.3px;max-width:1040px}
.assert b{color:var(--brand)}
.sub{font-size:21px;color:var(--mut);margin-top:8px;line-height:1.4}
.fill{flex:1;display:flex;align-items:center;justify-content:center;min-height:0}
.fill img{max-width:100%%;max-height:100%%;object-fit:contain;border-radius:10px}
.foot{position:absolute;bottom:22px;left:72px;right:72px;display:flex;justify-content:space-between;
  font-size:13px;color:#9fb0c6;border-top:1px solid #eef2f7;padding-top:9px}
/* portada / divisores */
.cover,.divider{background:linear-gradient(135deg,var(--brand) 0%%,#083a78 55%%,var(--brand2) 130%%);color:#fff}
.cover .pad,.divider .pad{justify-content:center}
.cover h1{color:#fff;font-size:58px}.cover .eyebrow{color:#bcd6f2}
.cover .sub{color:#d7e6f6;font-size:23px}
.cover .meta{margin-top:40px;font-size:17px;color:#cfe0f3;line-height:1.9}
.divider .eyebrow{color:#bcd6f2}.divider h2{color:#fff;font-size:46px}
.divider .num{font-size:120px;font-weight:800;color:rgba(255,255,255,.16);position:absolute;top:40px;right:70px}
/* números grandes */
.bignums{display:flex;gap:26px;flex-wrap:wrap;align-items:stretch;justify-content:center;width:100%%}
.bn{flex:1;min-width:210px;background:var(--bg);border:1px solid #e2eaf4;border-left:6px solid var(--brand);border-radius:16px;padding:26px 24px}
.bn .v{font-size:56px;font-weight:800;color:var(--brand);line-height:1}
.bn.g .v{color:var(--good)}.bn.g{border-left-color:var(--good)}
.bn.r .v{color:var(--bad)}.bn.r{border-left-color:var(--bad)}
.bn.w .v{color:#b67d00}.bn.w{border-left-color:var(--warn)}
.bn .l{font-size:17px;color:var(--mut);margin-top:10px;line-height:1.35}
/* dos columnas */
.cols{display:grid;grid-template-columns:1fr 1fr;gap:30px;flex:1;align-items:center;min-height:0}
.cols.ratio{grid-template-columns:1.25fr .9fr}
.cols img{max-width:100%%;max-height:560px;object-fit:contain;border-radius:10px}
ul.pts{list-style:none;display:flex;flex-direction:column;gap:16px}
ul.pts li{font-size:22px;line-height:1.35;padding-left:34px;position:relative;color:var(--ink)}
ul.pts li::before{content:"";position:absolute;left:0;top:9px;width:16px;height:16px;border-radius:50%%;background:var(--brand2)}
ul.pts li b{color:var(--brand)}
.callout{background:#eef4fb;border:1px solid #cfe0f1;border-left:6px solid var(--brand);border-radius:14px;padding:20px 24px;font-size:21px;line-height:1.4}
.callout.good{background:#eafaf0;border-color:#bfe8cd;border-left-color:var(--good)}
.callout.warn{background:#fff8eb;border-color:#f3e2b8;border-left-color:var(--warn)}
.tag{display:inline-block;background:var(--brand);color:#fff;font-size:14px;font-weight:700;padding:4px 12px;border-radius:999px;letter-spacing:.5px}
table.tb{width:100%%;border-collapse:collapse;font-size:20px}
table.tb th,table.tb td{padding:12px 14px;text-align:center;border-bottom:1px solid #e7eef6}
table.tb th{background:var(--brand);color:#fff}
table.tb td.l{text-align:left;font-weight:600}
table.tb tr.hi{background:#eafaf0}table.tb tr.hi td.l::after{content:" ★";color:var(--good)}
.chip{display:inline-flex;align-items:center;gap:8px;background:#fff;border:1px solid #e2eaf4;border-radius:12px;padding:10px 16px;font-size:18px;font-weight:600;color:var(--ink)}
.chip .d{width:14px;height:14px;border-radius:4px}
/* HUD: progreso, número, controles */
#hud{position:fixed;top:0;left:0;height:4px;background:var(--brand2);width:0;z-index:40;transition:width .3s}
#pg{position:fixed;bottom:14px;right:18px;color:#8fa3bd;font-size:13px;z-index:40;font-variant-numeric:tabular-nums}
#ctl{position:fixed;bottom:12px;left:18px;display:flex;gap:8px;z-index:40}
#ctl button{background:rgba(255,255,255,.1);color:#cfe0f3;border:1px solid rgba(255,255,255,.2);border-radius:8px;
  padding:6px 11px;font-size:13px;cursor:pointer}
#ctl button:hover{background:rgba(255,255,255,.2)}
/* panel de notas del presentador */
#notes{position:fixed;left:0;right:0;bottom:0;max-height:42vh;overflow:auto;background:#0e1b2c;color:#dce6f2;
  border-top:3px solid var(--brand2);padding:20px 26px;transform:translateY(102%%);transition:transform .35s;z-index:50}
#notes.show{transform:none}
#notes h4{color:var(--brand2);font-size:14px;letter-spacing:1px;text-transform:uppercase;margin-bottom:8px}
#notes .nblock{font-size:16px;line-height:1.5;max-width:1100px;margin:0 auto}
#notes .nblock .k{color:#f2a600;font-weight:700}
#notes .nrow{margin:7px 0}
#hint{position:fixed;top:12px;right:16px;color:#7f93ac;font-size:12.5px;z-index:40}
/* overview */
#stage.ov{overflow:auto;display:block;padding:30px;background:#0b1522}
#stage.ov .slide{position:relative;opacity:1;visibility:visible;transform:scale(.33);transform-origin:top left;
  width:1280px;height:720px;margin:-480px -850px -480px 0;display:inline-block;cursor:pointer;box-shadow:0 8px 20px rgba(0,0,0,.4)}
@media print{
  @page{size:1280px 720px;margin:0}
  html,body{overflow:visible;background:#fff}
  #hud,#pg,#ctl,#notes,#hint{display:none}
  #stage{position:static;display:block}
  .slide{position:relative!important;opacity:1!important;visibility:visible!important;transform:none!important;
    width:1280px;height:720px;page-break-after:always;border-radius:0;box-shadow:none}
}
"""

JS = r"""
const slides=[...document.querySelectorAll('.slide')];
let i=0;const hud=document.getElementById('hud'),pg=document.getElementById('pg'),notes=document.getElementById('notes');
const NOTES=%(notes_json)s;
function render(){
  slides.forEach((s,k)=>s.classList.toggle('active',k===i));
  hud.style.width=((i+1)/slides.length*100)+'%%';
  pg.textContent=(i+1)+' / '+slides.length;
  if(notes.classList.contains('show'))fillNotes();
}
function fillNotes(){
  const n=NOTES[i]||{};
  notes.querySelector('.nblock').innerHTML=
    '<h4>Guión del presentador — diapositiva '+(i+1)+'</h4>'+
    (n.key?'<div class="nrow"><span class="k">🎯 Mensaje clave:</span> '+n.key+'</div>':'')+
    (n.script?'<div class="nrow"><span class="k">🗣️ Guión:</span> '+n.script+'</div>':'')+
    (n.time?'<div class="nrow"><span class="k">⏱️ Tiempo sugerido:</span> '+n.time+'</div>':'')+
    (n.q?'<div class="nrow"><span class="k">❓ Posible pregunta:</span> '+n.q+'</div>':'');
}
function go(d){i=Math.max(0,Math.min(slides.length-1,i+d));render();}
function goto(k){i=k;render();}
document.addEventListener('keydown',e=>{
  if(['ArrowRight',' ','PageDown'].includes(e.key)){e.preventDefault();go(1);}
  else if(['ArrowLeft','PageUp'].includes(e.key)){e.preventDefault();go(-1);}
  else if(e.key==='Home'){i=0;render();}
  else if(e.key==='End'){i=slides.length-1;render();}
  else if(e.key.toLowerCase()==='n'){notes.classList.toggle('show');fillNotes();}
  else if(e.key.toLowerCase()==='f'){document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen();}
  else if(e.key.toLowerCase()==='o'){toggleOv();}
});
function toggleOv(){const st=document.getElementById('stage');st.classList.toggle('ov');
  if(!st.classList.contains('ov'))render();}
document.getElementById('stage').addEventListener('click',e=>{
  const st=document.getElementById('stage');
  if(st.classList.contains('ov')){const s=e.target.closest('.slide');if(s){st.classList.remove('ov');goto(slides.indexOf(s));}}
});
document.getElementById('bNext').onclick=()=>go(1);
document.getElementById('bPrev').onclick=()=>go(-1);
document.getElementById('bNotes').onclick=()=>{notes.classList.toggle('show');fillNotes();};
document.getElementById('bFull').onclick=()=>{document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen();};
render();
"""


def deck(title, subtitle_html, accent, slides):
    """slides: list of dict {html, notes:{key,script,time,q}}"""
    css = CSS % C
    # acento por deck
    css += f"\n:root{{--brand:{accent[0]};--brand2:{accent[1]};}}\n"
    body = "".join(f'<section class="slide {s.get("cls","")}">'
                   f'<div class="topbar"></div><div class="pad">{s["html"]}</div></section>'
                   for s in slides)
    notes = json.dumps([s.get("notes", {}) for s in slides], ensure_ascii=False)
    js = JS % {"notes_json": notes}
    return f"""<!DOCTYPE html><html lang="es"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>{css}</style></head><body>
<div id="hud"></div><div id="hint">→ avanzar · N guión · F pantalla · O índice</div>
<div id="stage">{body}</div>
<div id="pg"></div>
<div id="ctl"><button id="bPrev">◀</button><button id="bNext">▶</button>
<button id="bNotes">🗒️ Guión</button><button id="bFull">⛶</button></div>
<div id="notes"><div class="nblock"></div></div>
<script>{js}</script></body></html>"""


def foot(nombre):
    return (f'<div class="foot"><span>Servicio de Salud Coquimbo · CESFAM Tongoy + PSR Guanaqueros</span>'
            f'<span>{nombre} · {HOY}</span></div>')


# =====================================================================================
#  DATOS
# =====================================================================================
def datos_ejecutivo():
    from informe import agregados
    return agregados("salidas")

def datos_estamentos():
    f = pd.ExcelFile("salidas/fusion_oferta_demanda.xlsx").parse("FUSION_PROFESIONAL")
    for c in ["of_Total","of_Asistidas","of_No_Asistidas","of_Citadas","of_Bloqueadas",
              "of_Libres","dem_resueltas","dem_no_show","dem_citas_registradas"]:
        f[c] = pd.to_numeric(f.get(c), errors="coerce").fillna(0)
    g = f.groupby("CATEGORIA").agg(
        citas=("dem_citas_registradas","sum"), res=("dem_resueltas","sum"), ns=("dem_no_show","sum"),
        total=("of_Total","sum"), bloq=("of_Bloqueadas","sum"),
        asi=("of_Asistidas","sum"), noa=("of_No_Asistidas","sum"), cit=("of_Citadas","sum"),
        n=("RUN","nunique"))
    g["inas"] = 100*g["ns"]/g["res"].replace(0,1)
    g["ocup"] = 100*(g["asi"]+g["noa"]+g["cit"])/(g["total"]-g["bloq"]).replace(0,1)
    return g.sort_values("citas", ascending=False)

def datos_modelos():
    R = json.load(open("salidas/modelos/resumen_modelos.json"))
    I = json.load(open("salidas/modelos/_imgs_b64.json"))
    met = pd.read_csv("salidas/modelos/metricas_modelos.csv", index_col=0)
    I = {k: "data:image/png;base64," + v for k, v in I.items()}
    return R, I, met


# =====================================================================================
#  GRÁFICOS para ejecutivo y dashboard
# =====================================================================================
def g_composicion(comp):
    fig, ax = plt.subplots(figsize=(7.4, 6))
    labels = list(comp.keys()); vals = list(comp.values()); tot = sum(vals)
    cols = ["#008a17", "#ec4647", "#3182bd", "#94a3b8", "#f2a600"]
    w, _, at = ax.pie(vals, colors=cols, startangle=90, counterclock=False,
                      wedgeprops=dict(width=.42, edgecolor="white", linewidth=2),
                      autopct=lambda p: f"{p:.0f}%" if p >= 4 else "", pctdistance=.79,
                      textprops=dict(fontsize=16, color="#16243a", weight="bold"))
    ax.legend(w, [f"{l} ({esn(v)})" for l, v in zip(labels, vals)],
              loc="center", fontsize=14, frameon=False, bbox_to_anchor=(.5, .5))
    ax.set(aspect="equal")
    return chart(fig, "exe_comp.png")

def g_proyeccion():
    pm = pd.ExcelFile("salidas/proyeccion_demanda_2027.xlsx").parse("PROY_MENSUAL")
    mes = pm["mes"].astype(str).tolist()
    fig, ax = plt.subplots(figsize=(11.6, 5.6))
    ax.bar(mes, pm["atendidas_esperadas"], color="#008a17", label="Atenciones esperadas")
    ax.bar(mes, pm["no_show_esperado"], bottom=pm["atendidas_esperadas"], color="#ec4647", label="No-show esperado")
    ax.set_ylabel("Citas"); ax.legend(fontsize=14, loc="upper left")
    ax.grid(axis="x", alpha=0)
    for xi, (a, n) in enumerate(zip(pm["atendidas_esperadas"], pm["no_show_esperado"])):
        ax.text(xi, a+n, esn(a+n), ha="center", va="bottom", fontsize=11, color="#16243a")
    return chart(fig, "exe_proy.png")

def g_tasas_edad():
    t = pd.ExcelFile("salidas/fusion_oferta_demanda.xlsx").parse("TASAS_x1000_EDAD")
    fig, ax = plt.subplots(figsize=(11.2, 5.4))
    bars = ax.bar(t["edad_banda"].astype(str), t["citas_x1000"], color="#0b4ea2")
    mx = t["citas_x1000"].idxmax()
    bars[list(t.index).index(mx)].set_color("#00857a")
    ax.set_ylabel("Citas por 1.000 inscritos")
    for b, v in zip(bars, t["citas_x1000"]):
        ax.text(b.get_x()+b.get_width()/2, v, esn(v), ha="center", va="bottom", fontsize=12)
    ax.grid(axis="x", alpha=0)
    return chart(fig, "exe_tasas.png")

def g_ranking_estamentos(g, top5):
    gg = g.head(10)[::-1]
    fig, ax = plt.subplots(figsize=(11.4, 6))
    cols = ["#00857a" if c in top5 else "#c3d2e6" for c in gg.index]
    bars = ax.barh(range(len(gg)), gg["citas"], color=cols)
    ax.set_yticks(range(len(gg))); ax.set_yticklabels(gg.index, fontsize=14)
    for i,(v,c) in enumerate(zip(gg["citas"], cols)):
        ax.text(v, i, " "+esn(v), va="center", fontsize=12,
                color="#16243a", weight="bold" if c=="#00857a" else "normal")
    ax.set_xlabel("Citas registradas"); ax.grid(axis="y", alpha=0)
    ax.set_title("Top-5 (verde) concentra el grueso del registro", fontsize=16, weight="bold")
    return chart(fig, "dsh_rank.png")

def g_barras_estamentos(g5, col, titulo, color, fname, pct=True, ref=None):
    fig, ax = plt.subplots(figsize=(11.4, 5.6))
    bars = ax.bar(g5.index, g5[col], color=color)
    for b, v in zip(bars, g5[col]):
        ax.text(b.get_x()+b.get_width()/2, v, f"{v:.1f}%".replace(".",",") if pct else esn(v),
                ha="center", va="bottom", fontsize=13, weight="bold")
    if ref is not None:
        ax.axhline(ref, ls="--", color="#5b6b82", lw=1.4)
        ax.text(len(g5)-.5, ref, f" prom {ref:.1f}%".replace(".",","), va="bottom", ha="right", fontsize=12, color="#5b6b82")
    if pct: ax.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    ax.set_title(titulo, fontsize=16, weight="bold"); ax.grid(axis="x", alpha=0)
    return chart(fig, fname)


# =====================================================================================
#  DECK 1 — INFORME EJECUTIVO
# =====================================================================================
def build_ejecutivo():
    d = datos_ejecutivo()
    horas_perdidas = d["ns"]
    A = []
    A.append({"cls": "cover", "html": f"""
      <div class="eyebrow">Servicio de Salud Coquimbo</div>
      <h1>Gestión de la agenda en<br>APS: lo que dicen los datos</h1>
      <div class="sub">Informe ejecutivo · CESFAM Tongoy + PSR Guanaqueros</div>
      <div class="meta">Período 2026 &nbsp;·&nbsp; {esn(d['citas'])} citas &nbsp;·&nbsp; {esn(d['n_prof'])} profesionales<br>
      Presenta: _____________________ &nbsp;·&nbsp; {HOY}</div>""",
      "notes": {"key": "Presentar el propósito: ordenar la gestión con evidencia, no con percepciones.",
                "script": "Saluda, preséntate y di en una frase por qué estamos aquí: 'Vamos a ver, con datos reales de 2026, cómo se está usando la agenda y qué podemos mejorar.'",
                "time": "1 min", "q": "'¿De dónde salen estos datos?' → De los reportes oficiales de agenda 2026, anonimizados."}})

    A.append({"html": f"""
      <div class="eyebrow">Hoja de ruta</div>
      <h2 class="t">Qué veremos en 10 minutos</h2>
      <ul class="pts" style="margin-top:20px">
        <li><b>1. El punto de partida</b> — cuántas citas y cómo se reparten.</li>
        <li><b>2. Ocupación de la agenda</b> — cuánta capacidad se aprovecha.</li>
        <li><b>3. Inasistencia</b> — cuántas horas profesionales se pierden.</li>
        <li><b>4. Proyección 2027</b> — qué esperar el próximo año.</li>
        <li><b>5. Qué hacer</b> — acciones concretas para el equipo.</li>
      </ul>{foot('Informe ejecutivo')}""",
      "notes": {"key": "Dar el mapa del recorrido para que la audiencia sepa a dónde vamos.",
                "script": "Enuncia los 5 bloques rápido. Promete que al final habrá acciones concretas, no solo números.",
                "time": "30 s"}})

    A.append({"cls": "divider", "html": """<div class="num">01</div>
      <div class="eyebrow">Primera parte</div><h2 class="t">El punto de partida</h2>
      <div class="sub">¿De qué tamaño es la operación y cómo se reparte?</div>""",
      "notes": {"key": "Marcar cambio de sección.", "script": "Pausa breve. 'Primero, dimensionemos de qué estamos hablando.'", "time": "10 s"}})

    A.append({"html": f"""
      <div class="assert">La agenda 2026 movió <b>{esn(d['citas'])} citas</b>, y ahí hay capacidad que no siempre llega al paciente</div>
      <div class="fill"><div class="bignums">
        <div class="bn"><div class="v">{esn(d['citas'])}</div><div class="l">Citas registradas en el período</div></div>
        <div class="bn g"><div class="v">{esp(d['pct_ocup'],0)}</div><div class="l">Ocupación de los cupos disponibles</div></div>
        <div class="bn r"><div class="v">{esp(d['inas_real'])}</div><div class="l">Inasistencia real (no-show)</div></div>
        <div class="bn w"><div class="v">{esp(d['pct_bloq'],0)}</div><div class="l">Cupos bloqueados</div></div>
      </div></div>{foot('Informe ejecutivo')}""",
      "notes": {"key": "4 números que enmarcan todo el informe.",
                "script": "Lee cada número con una frase. Detente en inasistencia: 'cada punto son horas profesionales que se pierden'. No entres aún en detalle; es el titular.",
                "time": "1,5 min", "q": "'¿Es mucha 15%?' → Es ~1 de cada 7 citas; es el foco de mejora."}})

    A.append({"html": f"""
      <div class="assert">De cada agenda, una parte se atiende, otra se pierde y otra queda sin usar</div>
      <div class="cols ratio"><div><img src="{g_composicion(d['comp'])}" alt="composición"></div>
      <div><ul class="pts">
        <li><b>Verde</b>: cupos que sí se atendieron.</li>
        <li><b>Rojo</b>: inasistencias (el paciente no llegó).</li>
        <li><b>Gris</b>: bloqueados o libres — capacidad que no llegó al paciente.</li>
      </ul><div class="callout" style="margin-top:20px">La torta muestra <b>dónde</b> se va la capacidad: el objetivo es achicar rojo y gris.</div></div></div>
      {foot('Informe ejecutivo')}""",
      "notes": {"key": "La composición de cupos: visión de 'torta' de la capacidad.",
                "script": "Usa la analogía del hotel/restaurante: de las piezas arrendables, cuántas se llenaron. Señala rojo y gris como las oportunidades.",
                "time": "1,5 min"}})

    A.append({"html": f"""
      <div class="assert">La inasistencia se lleva <b>{esn(horas_perdidas)} horas profesionales</b> al año</div>
      <div class="fill"><div class="bignums">
        <div class="bn r"><div class="v">{esp(d['inas_real'])}</div><div class="l">de las citas resueltas terminó en inasistencia</div></div>
        <div class="bn r"><div class="v">{esn(d['ns'])}</div><div class="l">ausencias sobre {esn(d['res'])} citas resueltas</div></div>
        <div class="bn"><div class="v">{d['top_inas'][0][0] if d.get('top_inas') else '–'}</div><div class="l">estamento con mayor inasistencia ({esp(d['top_inas'][0][1]) if d.get('top_inas') else '–'})</div></div>
      </div></div>
      <div class="callout warn">No es un problema del paciente a castigar: es un problema de gestión a anticipar.</div>
      {foot('Informe ejecutivo')}""",
      "notes": {"key": "Traducir el % a algo tangible: horas profesionales perdidas.",
                "script": "Enfatiza el encuadre ético: no se trata de penalizar, sino de anticipar con recordatorios y sobrecupo. Esto baja resistencias del equipo.",
                "time": "1,5 min", "q": "'¿Por qué faltan?' → En la presentación del modelo lo veremos: pesa mucho el tiempo de espera."}})

    A.append({"html": f"""
      <div class="assert">Para 2027 se proyectan <b>{esn(d.get('p_total'))} citas</b>; con recordatorios podríamos recuperar <b>{esn(d.get('recuperables'))} atenciones</b></div>
      <div class="fill"><img src="{g_proyeccion()}" alt="proyección 2027"></div>
      {foot('Informe ejecutivo')}""",
      "notes": {"key": "La proyección da una meta concreta y un premio alcanzable (recuperables).",
                "script": "Explica que es una línea base (2026 reasignado a 2027), no una adivinanza. Resalta el escenario de recordatorios: ~2.460 atenciones recuperables.",
                "time": "1,5 min", "q": "'¿Incluye crecimiento?' → No, es línea base sin tendencia; conservadora a propósito."}})

    A.append({"html": f"""
      <div class="assert">La demanda se concentra en los extremos de la vida: <b>65+</b> y <b>primera infancia</b></div>
      <div class="fill"><img src="{g_tasas_edad()}" alt="tasas por edad"></div>
      {foot('Informe ejecutivo')}""",
      "notes": {"key": "Dónde poner los recursos: adultos mayores e infantil.",
                "script": "Explica 'por 1.000 inscritos' como 'litros por persona': permite comparar grupos de distinto tamaño de forma justa.",
                "time": "1 min"}})

    A.append({"cls": "divider", "html": """<div class="num">05</div>
      <div class="eyebrow">Para cerrar</div><h2 class="t">Qué hacer con esto</h2>
      <div class="sub">Cuatro acciones concretas, de bajo costo</div>""",
      "notes": {"key": "Transición a lo accionable.", "script": "'Los datos solo sirven si cambian algo. Estas son las acciones.'", "time": "10 s"}})

    A.append({"html": f"""
      <h2 class="t">Cuatro acciones concretas</h2>
      <ul class="pts" style="margin-top:14px">
        <li><b>Recordatorios y reconfirmación</b> 24–72 h en las citas de mayor riesgo.</li>
        <li><b>Sobrecupo controlado</b> donde la inasistencia es alta (no en todas las agendas).</li>
        <li><b>Revisar bloqueos y cupos libres</b>: hay capacidad que no está llegando al paciente.</li>
        <li><b>Tablero mensual</b>: medir estos indicadores cada mes para ordenar la gestión.</li>
      </ul>
      <div class="callout good" style="margin-top:22px">Meta 2027 realista: recuperar ~{esn(d.get('recuperables'))} atenciones reduciendo 20% la inasistencia.</div>
      {foot('Informe ejecutivo')}""",
      "notes": {"key": "Las 4 acciones. Es la diapositiva que la jefatura debe recordar.",
                "script": "Lee cada acción y pide un responsable para cada una. Cierra con la meta de atenciones recuperables como compromiso.",
                "time": "2 min", "q": "'¿Con qué recursos?' → Son de bajo costo: recordatorios y reorganización de agenda, no más personal."}})

    A.append({"cls": "cover", "html": f"""
      <div class="eyebrow">Gracias</div>
      <h1>De los datos<br>a las decisiones</h1>
      <div class="sub">¿Dónde partimos? Propongo elegir 1 acción y medirla 90 días.</div>
      <div class="meta">Informe ejecutivo · CESFAM Tongoy + PSR Guanaqueros · {HOY}</div>""",
      "notes": {"key": "Cierre con llamado a la acción y próxima reunión.",
                "script": "Pide un compromiso concreto: elegir UNA acción y revisarla en 90 días. Abre preguntas.",
                "time": "1 min"}})
    return deck("Presentación — Informe Ejecutivo · APS Tongoy/Guanaqueros",
                "", (C["brand"], C["brand2"]), A)


# =====================================================================================
#  DECK 2 — DASHBOARD DE GESTIÓN (5 estamentos líderes)
# =====================================================================================
def build_dashboard():
    g = datos_estamentos()
    top5 = list(g.head(5).index)
    g5 = g.head(5)
    inas_prom = 100 * g["ns"].sum() / g["res"].sum()
    ocup_prom = 100*(g["asi"].sum()+g["noa"].sum()+g["cit"].sum())/(g["total"].sum()-g["bloq"].sum())
    pct5 = 100 * g5["citas"].sum() / g["citas"].sum()
    peor = g5["inas"].idxmax(); mejor = g5["inas"].idxmin()
    A = []
    A.append({"cls": "cover", "html": f"""
      <div class="eyebrow">Servicio de Salud Coquimbo</div>
      <h1>Dashboard de gestión:<br>los 5 estamentos que lideran</h1>
      <div class="sub">Monitoreo de oferta y demanda · CESFAM Tongoy + PSR Guanaqueros</div>
      <div class="meta">Foco: {', '.join(top5)}<br>Presenta: _____________________ · {HOY}</div>""",
      "notes": {"key": "El dashboard es la herramienta de monitoreo; hoy vemos los 5 estamentos que mueven la agenda.",
                "script": "Explica que el dashboard es interactivo y vive aparte; esta presentación destaca lo esencial de los 5 estamentos con más registro.",
                "time": "1 min"}})

    A.append({"html": f"""
      <div class="eyebrow">Para qué sirve</div>
      <h2 class="t">Un tablero para decidir con datos, no con percepción</h2>
      <ul class="pts" style="margin-top:16px">
        <li><b>Ocupación</b>: cuánta capacidad se aprovecha por estamento.</li>
        <li><b>Inasistencia</b>: dónde se pierden más horas profesionales.</li>
        <li><b>Filtros</b> por centro y categoría, y <b>botón Anonimizar</b> para proyectar sin exponer datos.</li>
        <li>Se actualiza cargando los reportes del período — mismo formato cada mes.</li>
      </ul>
      <div class="callout" style="margin-top:18px">Hoy nos concentramos en los <b>5 estamentos líderes</b>, que explican el <b>{esp(pct5,0)}</b> de las citas.</div>
      {foot('Dashboard de gestión')}""",
      "notes": {"key": "Qué es el dashboard y por qué mirar primero a los 5 estamentos.",
                "script": "Menciona el botón Anonimizar (clave para proyectar en reuniones sin exponer RUN/nombres). Justifica el foco en el 80/20: pocos estamentos explican casi todo.",
                "time": "1,5 min"}})

    A.append({"cls": "divider", "html": f"""<div class="num">★</div>
      <div class="eyebrow">El 80/20 de la agenda</div><h2 class="t">Los 5 que mueven todo</h2>
      <div class="sub">{', '.join(top5)}</div>""",
      "notes": {"key": "Divisor: introducir el ranking.", "script": "'Si hay que priorizar, partamos por donde está el volumen.'", "time": "10 s"}})

    A.append({"html": f"""
      <div class="assert">Cinco estamentos concentran el <b>{esp(pct5,0)}</b> de las citas registradas</div>
      <div class="fill"><img src="{g_ranking_estamentos(g, top5)}" alt="ranking estamentos"></div>
      {foot('Dashboard de gestión')}""",
      "notes": {"key": "El ranking justifica el foco: mejorar aquí mueve la aguja global.",
                "script": "Señala las barras verdes (top-5). Mensaje: 'una mejora en estos 5 impacta a casi toda la operación'.",
                "time": "1,5 min"}})

    A.append({"html": f"""
      <div class="assert">La ocupación varía fuerte entre estamentos: hay capacidad ociosa que recuperar</div>
      <div class="fill"><img src="{g_barras_estamentos(g5, 'ocup', 'Ocupación por estamento (top-5)', '#0b4ea2', 'dsh_ocup.png', ref=ocup_prom)}" alt="ocupación"></div>
      {foot('Dashboard de gestión')}""",
      "notes": {"key": "Ocupación por estamento vs promedio.",
                "script": "La línea punteada es el promedio. Las barras bajo la línea tienen capacidad ociosa: ahí conviene revisar agendamiento o bloqueos.",
                "time": "1,5 min", "q": "'¿Ocupación baja = mal profesional?' → No: puede ser bloqueos, cupos de gestión o agenda mal cargada."}})

    A.append({"html": f"""
      <div class="assert"><b>{peor}</b> es el estamento con más inasistencia; <b>{mejor}</b> el más fiel</div>
      <div class="fill"><img src="{g_barras_estamentos(g5, 'inas', 'Inasistencia por estamento (top-5)', '#ec4647', 'dsh_inas.png', ref=inas_prom)}" alt="inasistencia"></div>
      {foot('Dashboard de gestión')}""",
      "notes": {"key": "Dónde priorizar recordatorios/sobrecupo entre los 5.",
                "script": f"Señala {peor} como foco de intervención. Recuerda: la línea punteada es el promedio global ({esp(inas_prom)}).",
                "time": "1,5 min"}})

    filas = "".join(
        f"<tr class='{'hi' if c==mejor else ''}'><td class='l'>{c}</td><td>{esn(g5.loc[c,'citas'])}</td>"
        f"<td>{esp(g5.loc[c,'ocup'],0)}</td><td>{esp(g5.loc[c,'inas'])}</td>"
        f"<td>{esn(g5.loc[c,'n'])}</td></tr>" for c in g5.index)
    A.append({"html": f"""
      <h2 class="t">Los 5 estamentos, en una tabla</h2>
      <div class="fill"><table class="tb" style="font-size:22px">
        <tr><th>Estamento</th><th>Citas</th><th>Ocupación</th><th>Inasistencia</th><th>Profesionales</th></tr>
        {filas}</table></div>
      <div class="callout">★ = estamento más fiel (menor inasistencia) entre los cinco.</div>
      {foot('Dashboard de gestión')}""",
      "notes": {"key": "Vista integrada para la jefatura: comparar los 5 de un vistazo.",
                "script": "Recorre la tabla columna por columna. Invita a leerla como semáforo: alta inasistencia + baja ocupación = prioridad.",
                "time": "1,5 min"}})

    A.append({"html": f"""
      <h2 class="t">Cómo usar el dashboard en la gestión diaria</h2>
      <ul class="pts" style="margin-top:14px">
        <li><b>Cada mes</b>: cargar el reporte y revisar ocupación e inasistencia de los 5.</li>
        <li><b>Reunión de equipo</b>: proyectar con <b>Anonimizar</b> activado.</li>
        <li><b>Acción focalizada</b>: recordatorios donde la inasistencia supera el promedio.</li>
        <li><b>Seguimiento</b>: comparar mes a mes si las acciones mueven los números.</li>
      </ul>
      <div class="callout good" style="margin-top:20px">El dashboard no reemplaza el criterio del equipo: lo ordena y le pone números.</div>
      {foot('Dashboard de gestión')}""",
      "notes": {"key": "Volver operable el dashboard: rutina mensual concreta.",
                "script": "Propón una rutina fija (p.ej. primer lunes de cada mes). La constancia es lo que ordena frente al desorden organizacional.",
                "time": "1,5 min"}})

    A.append({"cls": "cover", "html": f"""
      <div class="eyebrow">Gracias</div><h1>Monitorear para<br>mejorar</h1>
      <div class="sub">Propongo revisar estos 5 estamentos todos los meses.</div>
      <div class="meta">Dashboard de gestión · {HOY}</div>""",
      "notes": {"key": "Cierre: compromiso de monitoreo mensual.", "script": "Pide acordar la periodicidad y el responsable del tablero.", "time": "30 s"}})
    return deck("Presentación — Dashboard de Gestión · APS Tongoy/Guanaqueros",
                "", ("#00857a", "#0b4ea2"), A)


# =====================================================================================
#  DECK 3 — INFORME DE MODELOS
# =====================================================================================
def build_modelos():
    R, I, met = datos_modelos()
    met = met.sort_values("AUC_ROC", ascending=False)
    mejor = met.index[0]
    NOM = {"LogReg": "Regresión Logística", "RandomForest": "Random Forest",
           "HistGBM": "Hist. Gradient Boosting", "XGBoost": "XGBoost"}
    def dec(x, d=2): return f"{float(x):.{d}f}".replace(".", ",")
    J = R.get("jornada", {})
    A = []
    A.append({"cls": "cover", "html": f"""
      <div class="eyebrow">Servicio de Salud Coquimbo · Análisis técnico</div>
      <h1>¿Podemos anticipar<br>quién va a faltar?</h1>
      <div class="sub">Cuatro modelos predictivos de inasistencia, comparados</div>
      <div class="meta">{esn(R['n'])} citas analizadas · inasistencia {esp(R['inas_media']*100 if R['inas_media']<1 else R['inas_media'])}<br>
      Presenta: _____________________ · {HOY}</div>""",
      "notes": {"key": "Encuadre: no es magia ni vigilancia; es anticipar para gestionar mejor.",
                "script": "Abre con la pregunta del título. Aclara desde ya: el modelo apoya la gestión, no juzga a pacientes.",
                "time": "1 min"}})

    A.append({"html": f"""
      <div class="assert">La pregunta de gestión: si supiéramos <b>qué citas tienen más riesgo de falta</b>, podríamos actuar antes</div>
      <ul class="pts" style="margin-top:18px">
        <li>No buscamos adivinar caso a caso: buscamos <b>ordenar el riesgo</b>.</li>
        <li>Con eso se priorizan recordatorios y sobrecupo donde más rinden.</li>
        <li>Para confiar, usamos <b>4 métodos distintos</b> y vemos si coinciden.</li>
      </ul>{foot('Informe de modelos')}""",
      "notes": {"key": "Definir el objetivo correcto: priorizar, no predecir destinos individuales.",
                "script": "Insiste en 'ordenar el riesgo'. Evita prometer exactitud individual; eso previene expectativas erradas.",
                "time": "1 min"}})

    A.append({"html": f"""
      <div class="assert">Un "modelo" es una receta que aprende del pasado para estimar un riesgo</div>
      <div class="cols"><div><ul class="pts">
        <li>Aprende de las citas 2026 (quién asistió y quién no).</li>
        <li>En una cita nueva, estima un <b>% de riesgo de falta</b>.</li>
        <li>No hay que saber matemáticas para usarlo: entrega un número por cita.</li>
      </ul></div>
      <div class="callout">🌦️ Como el <b>pronóstico del tiempo</b>: no asegura que lloverá, pero si dice "80%", llevas paraguas (reconfirmas el cupo).</div></div>
      {foot('Informe de modelos')}""",
      "notes": {"key": "Desmitificar 'modelo' con la analogía del clima.",
                "script": "Usa la analogía del pronóstico. Es la idea que tu equipo debe recordar para no temerle a la palabra 'modelo'.",
                "time": "1 min", "q": "'¿Nos dirá quién va a faltar seguro?' → No; da probabilidades, como el clima."}})

    A.append({"html": f"""
      <div class="assert">Usamos <b>cuatro</b> modelos que razonan distinto, a propósito</div>
      <div class="fill"><table class="tb" style="font-size:19px">
        <tr><th>Modelo</th><th>Qué es (en simple)</th><th>Por qué lo usamos</th></tr>
        <tr><td class="l">Regresión Logística</td><td>Una "ficha de puntos": suma pesos y da un puntaje.</td><td>Simple y transparente; piso mínimo de comparación.</td></tr>
        <tr><td class="l">Random Forest</td><td>Cientos de "árboles" que votan y se promedian. 🌳</td><td>Capta combinaciones que la regresión no ve.</td></tr>
        <tr><td class="l">Hist. Gradient Boosting</td><td>Árboles en cadena: cada uno corrige al anterior. 🎯</td><td>Muy preciso y bien calibrado.</td></tr>
        <tr><td class="l">XGBoost</td><td>La versión más famosa del "corregir en cadena". 🏆</td><td>Estándar de industria: da respaldo externo.</td></tr>
      </table></div>
      <div class="callout">Si <b>cuatro métodos independientes</b> coinciden, el resultado no depende del método: es real.</div>
      {foot('Informe de modelos')}""",
      "notes": {"key": "Presentar los 4 modelos sin jerga y justificar por qué 4.",
                "script": "No te detengas en tecnicismos. La frase de oro: 'cuatro formas distintas de pensar que llegan a lo mismo = confianza'.",
                "time": "2 min", "q": "'¿No basta uno?' → Uno solo podría equivocarse por su método; el acuerdo de varios es la prueba."}})

    A.append({"html": f"""
      <div class="assert">¿Cómo sabemos si un modelo es bueno? Con reglas claras, explicadas en simple</div>
      <div class="cols"><div><ul class="pts">
        <li><b>AUC-ROC</b> (0,5 azar → 1,0 perfecto): ¿le da más riesgo al que falta que al que asiste?</li>
        <li><b>AUC-PR</b>: ¿encuentra a la minoría que falta sin falsas alarmas?</li>
        <li><b>Brier/LogLoss</b> (↓ mejor): ¿se cumple el % que promete?</li>
        <li><b>Validación cruzada</b>: se prueba en citas que no vio.</li>
      </ul></div>
      <div class="callout">👮 AUC-ROC es como un <b>portero con buen ojo</b>: no adivina, pero casi siempre señala bien a quién vigilar. 📚 Validación cruzada = estudiar con unos ejercicios y rendir con otros.</div></div>
      {foot('Informe de modelos')}""",
      "notes": {"key": "Explicar las métricas en lenguaje de todos los días.",
                "script": "Da una analogía por métrica. No leas fórmulas. El objetivo es que entiendan la tabla que viene.",
                "time": "1,5 min"}})

    A.append({"html": f"""
      <div class="assert">Los cuatro modelos aciertan bien y <b>superan claramente al azar</b></div>
      <div class="cols ratio"><div><img src="{I['roc']}" alt="ROC"></div>
      <div><table class="tb" style="font-size:18px">
        <tr><th>Modelo</th><th>AUC-ROC</th></tr>
        {''.join(f"<tr class='{'hi' if m==mejor else ''}'><td class='l'>{NOM.get(m,m)}</td><td><b>{dec(met.loc[m,'AUC_ROC'])}</b></td></tr>" for m in met.index)}
      </table><div class="callout" style="margin-top:16px">El mejor es <b>{NOM.get(mejor,mejor)}</b>, pero todos quedan cerca: la señal es consistente.</div></div></div>
      {foot('Informe de modelos')}""",
      "notes": {"key": "Resultado central de desempeño: todos buenos, ninguno azar.",
                "script": "La curva que más sube y se va a la esquina superior izquierda es mejor. Resalta que las 4 están lejos de la diagonal (azar).",
                "time": "1,5 min"}})

    A.append({"html": f"""
      <div class="assert">La prueba de confianza: los modelos <b>coinciden entre {dec(R['acuerdo_corr_min'])} y {dec(R['acuerdo_corr_max'])}</b></div>
      <div class="cols"><div><img src="{I['acuerdo']}" alt="acuerdo"></div><div><img src="{I['consenso']}" alt="consenso"></div></div>
      <div class="callout good">Al marcar el 20% de mayor riesgo, los 4 coinciden en <b>{esn(R['top20_interseccion'])}</b> de {esn(R['top20_tam'])} citas. El patrón es real, no casualidad del método.</div>
      {foot('Informe de modelos')}""",
      "notes": {"key": "El corazón del informe: el acuerdo valida el hallazgo.",
                "script": "Izquierda: colores verdes = alta coincidencia. Derecha: la barra azul son las citas que los 4 marcan igual. Este es el argumento de credibilidad.",
                "time": "2 min", "q": "'¿Y si se equivocan los 4?' → Posible, pero mucho menos probable que uno solo; por eso usamos varios."}})

    A.append({"html": f"""
      <div class="assert">Lo que más empuja la inasistencia es accionable: <b>tiempo de espera</b> y tipo de prestación</div>
      <div class="fill"><img src="{I['import']}" alt="importancia"></div>
      {foot('Informe de modelos')}""",
      "notes": {"key": "Las variables que pesan son palancas de gestión, no datos fijos.",
                "script": "Destaca el 'tiempo de espera' (lead time): mientras más días entre agendar y atender, más falta. Acortar esperas y reconfirmar citas lejanas baja la inasistencia.",
                "time": "1,5 min"}})

    jn = J.get("Horario normal", {}); je = J.get("Extensión horaria", {}); js = J.get("Sábado (08–14)", {})
    A.append({"html": f"""
      <div class="assert">Se falta más en <b>extensión horaria</b> y <b>sábado</b> que en horario normal</div>
      <div class="cols ratio"><div><img src="{I['t_jornada']}" alt="jornada"></div>
      <div><ul class="pts">
        <li>Horario normal: <b>{esp(jn.get('inas',0)*100)}</b></li>
        <li>Extensión horaria: <b>{esp(je.get('inas',0)*100)}</b></li>
        <li>Sábado (08–14): <b>{esp(js.get('inas',0)*100)}</b></li>
      </ul><div class="callout" style="margin-top:16px">En las jornadas críticas conviene reforzar recordatorios y sobrecupo.</div></div></div>
      {foot('Informe de modelos')}""",
      "notes": {"key": "El patrón temporal por jornada es directamente operable.",
                "script": "Conecta con la realidad del CESFAM: la extensión horaria (tarde) y el sábado tienen más ausencias. Ahí los recordatorios rinden más.",
                "time": "1,5 min"}})

    A.append({"html": f"""
      <div class="assert">Hay controles que casi nadie falla y otros que se fallan mucho</div>
      <div class="cols"><div><img src="{I['ctrl_fiel']}" alt="fieles"></div><div><img src="{I['ctrl_falla']}" alt="falla"></div></div>
      <div class="callout warn">Se excluyeron los <b>cupos de gestión</b> (apoyo telefónico, teleconsulta, visita domiciliaria, comité): ahí el registro no es una cita que el paciente pueda faltar.</div>
      {foot('Informe de modelos')}""",
      "notes": {"key": "Ranking de fidelidad por control clínico, ya depurado de cupos de gestión.",
                "script": "Explica por qué sacamos los cupos de gestión (p.ej. apoyo telefónico registra el llamado, no una cita). Así el ranking compara peras con peras.",
                "time": "1,5 min", "q": "'¿Por qué no está apoyo telefónico?' → Es cupo de gestión; su 100% no es comparable."}})

    A.append({"html": f"""
      <h2 class="t">Qué hacer con el modelo</h2>
      <ul class="pts" style="margin-top:14px">
        <li><b>Priorizar con el consenso</b>: reforzar el ~20% de citas de mayor riesgo.</li>
        <li><b>Recordatorios 24–72 h</b> y reconfirmación en citas de espera larga.</li>
        <li><b>Sobrecupo y lista de rescate</b> en jornadas y controles de alta inasistencia.</li>
        <li><b>Nunca para castigar</b> al paciente: es apoyo a la gestión.</li>
      </ul>{foot('Informe de modelos')}""",
      "notes": {"key": "Bajar el análisis a acciones, con el encuadre ético.",
                "script": "Repite el principio: priorizar, no penalizar. Propón un piloto acotado (un estamento o jornada) para probar los recordatorios dirigidos.",
                "time": "1,5 min"}})

    A.append({"html": f"""
      <h2 class="t">Honestidad sobre los límites</h2>
      <ul class="pts" style="margin-top:14px">
        <li>El modelo da <b>probabilidades</b>, no certezas; apoya, no decide.</li>
        <li>Hay causas que no registramos (transporte, clima, situación social).</li>
        <li>Datos <b>anonimizados</b>; uso interno del establecimiento.</li>
        <li>Todo es <b>reproducible</b>: viene un notebook de Colab para recalcularlo.</li>
      </ul>
      <div class="callout" style="margin-top:18px">Mostrar los límites no debilita el análisis: lo hace más creíble.</div>
      {foot('Informe de modelos')}""",
      "notes": {"key": "La transparencia de límites genera confianza en jefaturas.",
                "script": "No escondas las limitaciones; enúncialas con seguridad. Un equipo que conoce los límites usa mejor la herramienta.",
                "time": "1 min"}})

    A.append({"cls": "cover", "html": f"""
      <div class="eyebrow">Gracias</div><h1>Anticipar,<br>no improvisar</h1>
      <div class="sub">Propongo un piloto de recordatorios dirigidos y medir el impacto.</div>
      <div class="meta">Informe de modelos · {HOY}</div>""",
      "notes": {"key": "Cierre con propuesta concreta de piloto.", "script": "Pide aprobar un piloto acotado con medición antes/después.", "time": "30 s"}})
    return deck("Presentación — Informe de Modelos · APS Tongoy/Guanaqueros",
                "", (C["brand"], "#6d28d9"), A)


# =====================================================================================
#  DECK 4 — PLANIFICADOR DE CUPOS (presentación para el equipo)
# =====================================================================================
def img_plan(name):
    p = os.path.join("salidas/planificador/img", name)
    return "data:image/png;base64," + base64.b64encode(open(p, "rb").read()).decode()


def datos_planificador():
    d = pd.read_parquet("salidas/cupos/base_limpia.parquet")
    d["f_at"] = pd.to_datetime(d["f_at"], errors="coerce")
    d = d[d["f_at"].dt.isocalendar()["year"] == 2026]
    total = len(d)
    nest = d["Categoría"].nunique()
    inas = float(d[d["en_tasa"]]["y_noshow"].mean()) * 100
    return total, nest, inas


def build_planificador():
    total, nest, inas = datos_planificador()
    sc = img_plan("overview.png"); sc_panel = img_plan("panel.png"); sc_chart = img_plan("chart.png")
    A = []
    A.append({"cls": "cover", "html": f"""
      <div class="eyebrow">Servicio de Salud Coquimbo · Herramienta de gestión</div>
      <h1>Planificar los cupos<br>con datos, no a ojo</h1>
      <div class="sub">Un tablero para dimensionar la agenda 2027, semana a semana</div>
      <div class="meta">Base: {esn(total)} citas reales de 2026 · {nest} estamentos<br>
      Presenta: _____________________ · {HOY}</div>""",
      "notes": {"key": "Presentar la herramienta como apoyo para planificar con evidencia, fácil de usar por todos.",
                "script": "Abre con la promesa: 'dejar de adivinar cuántos cupos abrir y empezar a planificarlos con los datos del año pasado'. Tranquiliza: no hay que saber estadística ni computación.",
                "time": "1 min", "q": "'¿Hay que instalar algo?' → No, se abre como una página en el computador, sin internet."}})

    A.append({"html": f"""
      <div class="assert">Hoy los cupos se definen muchas veces <b>por costumbre</b>; eso deja agendas desajustadas</div>
      <ul class="pts" style="margin-top:18px">
        <li>Si se abren <b>pocos</b> cupos, crece la lista de espera.</li>
        <li>Si se abren <b>de más</b> o en la semana equivocada, quedan horas vacías.</li>
        <li>Cada hora mal puesta es una hora de un profesional que no llega al paciente.</li>
      </ul>
      <div class="callout" style="margin-top:18px">La pregunta de fondo: <b>¿cuántos cupos abrir, de cada profesional, cada semana del año?</b></div>
      {foot('Planificador de cupos')}""",
      "notes": {"key": "Instalar el problema: planificar a ojo tiene costo real en ambos sentidos.",
                "script": "Da ejemplos del propio CESFAM (sin culpar a nadie). El punto: no es falta de ganas, es falta de una herramienta que ordene.",
                "time": "1,5 min"}})

    A.append({"html": f"""
      <div class="assert">La idea: un <b>tablero</b> donde mueves perillas y ves al instante el plan de cupos</div>
      <div class="cols"><div><ul class="pts">
        <li>Parte de la <b>demanda real 2026</b>.</li>
        <li>Tú ajustas supuestos (¿más pacientes?, ¿recordatorios?).</li>
        <li>Muestra los cupos a abrir <b>semana a semana</b>.</li>
      </ul></div>
      <div class="callout">🌡️ Como el <b>termostato</b> de la casa: mueves la temperatura y ves el efecto de inmediato, sin saber cómo funciona por dentro.</div></div>
      {foot('Planificador de cupos')}""",
      "notes": {"key": "Desmitificar la herramienta con la analogía del termostato.",
                "script": "Insiste: no hay que entender 'cómo funciona por dentro'; basta mover perillas y mirar. Esa es la idea que baja el miedo del equipo.",
                "time": "1 min"}})

    A.append({"html": f"""
      <div class="assert">Todo cabe en <b>una pantalla</b>, en el computador, sin internet</div>
      <div class="fill"><img src="{sc}" alt="pantalla del planificador"></div>
      {foot('Planificador de cupos')}""",
      "notes": {"key": "Mostrar la herramienta real para que deje de ser abstracta.",
                "script": "Deja que la vean unos segundos. Señala las 4 zonas: perillas a la izquierda, números arriba, gráfico al centro, tabla abajo. Menciona que hay una guía paso a paso.",
                "time": "1 min", "q": "'¿Es difícil de usar?' → Hay una guía con imágenes, sección por sección, para todo el equipo."}})

    A.append({"cls": "divider", "html": """<div class="num">?</div>
      <div class="eyebrow">En simple</div><h2 class="t">Cómo funciona</h2>
      <div class="sub">Tres cosas: el gráfico, las perillas y el Excel</div>""",
      "notes": {"key": "Divisor: pasamos a lo práctico.", "script": "'Veamos las tres partes que hay que entender, nada más.'", "time": "10 s"}})

    A.append({"html": f"""
      <div class="assert">El gráfico compara tu <b>plan 2027</b> con lo que <b>pasó en 2026</b></div>
      <div class="cols ratio"><div><img src="{sc_chart}" alt="gráfico semanal"></div>
      <div><ul class="pts">
        <li><b>Barras grises</b>: lo real de 2026 (el fondo).</li>
        <li><b>Línea azul</b>: tu plan 2027.</li>
        <li>Abajo, cada punto es una <b>semana</b> (S1…S52).</li>
        <li>Los <b>bajones</b> suelen ser feriados o vacaciones.</li>
      </ul></div></div>
      {foot('Planificador de cupos')}""",
      "notes": {"key": "Enseñar a leer el gráfico: 2026 de fondo, 2027 adelante.",
                "script": "La comparación con 2026 es la gracia: no planificas en el vacío, sino mirando lo que de verdad pasó. Señala un valle y explícalo.",
                "time": "1,5 min"}})

    A.append({"html": f"""
      <div class="assert">Las perillas: pocas, claras y <b>sin riesgo</b> de romper nada</div>
      <div class="cols ratio"><div><img src="{sc_panel}" alt="panel de perillas"></div>
      <div><ul class="pts">
        <li><b>Crecimiento</b>: ¿más o menos pacientes que 2026?</li>
        <li><b>Reducción de inasistencia</b>: si hacemos recordatorios.</li>
        <li><b>Sobrecupo</b>: un colchón extra, opcional.</li>
        <li><b>Estamento / prestación</b>: para mirar a un profesional.</li>
      </ul></div></div>
      <div class="callout good">Si te pierdes, el botón <b>"Reiniciar"</b> deja todo como al inicio. Se puede probar sin miedo.</div>
      {foot('Planificador de cupos')}""",
      "notes": {"key": "Mostrar que las perillas son pocas y seguras.",
                "script": "Recorre las perillas sin tecnicismo. Recalca 'Reiniciar': quita el miedo a equivocarse, clave en un equipo con poca práctica digital.",
                "time": "1,5 min"}})

    A.append({"html": f"""
      <div class="assert">La decisión clave: <b>¿reponer las faltas?</b></div>
      <div class="cols"><div><div class="callout"><b>Apagado</b> → abres cupos = demanda.<br>Algunos faltarán y esos cupos quedan vacíos.</div></div>
      <div><div class="callout good"><b>Encendido</b> → abres cupos <b>de más</b> para compensar las faltas y <b>atender a todos</b>.</div></div></div>
      <div class="callout warn" style="margin-top:20px">Hoy falta cerca del <b>{esp(inas)}</b>. Reponer ayuda a no dejar gente sin atención, pero exige tener horas disponibles. Es una decisión de gestión.</div>
      {foot('Planificador de cupos')}""",
      "notes": {"key": "Explicar 'reponer no-show' como una decisión, no un botón técnico.",
                "script": "Da el ejemplo con números redondos: 'si de 100 citados faltan 16, para atender a 100 personas necesito abrir ~119'. Aclara que requiere horas reales disponibles.",
                "time": "1,5 min", "q": "'¿Siempre conviene?' → No: solo si hay dotación para esos cupos extra; si no, genera sobrecarga."}})

    A.append({"html": f"""
      <div class="assert">Del tablero al <b>Excel</b>: un clic entrega el plan a la agenda</div>
      <div class="cols"><div><ul class="pts">
        <li>Botón <b>"Exportar CSV de cupos"</b>.</li>
        <li>Se descarga una planilla que abre en Excel.</li>
        <li>Trae: semana · estamento · prestación · cupos a abrir.</li>
      </ul></div>
      <div class="callout">Eso es lo que recibe quien <b>carga la agenda</b>: ya no un "ponle parecido al año pasado", sino un número por semana.</div></div>
      {foot('Planificador de cupos')}""",
      "notes": {"key": "Cerrar el círculo: la herramienta produce algo que se usa de verdad.",
                "script": "El valor práctico está aquí: el plan baja a una planilla concreta para el agendador. Sin este paso, sería solo un lindo gráfico.",
                "time": "1 min"}})

    A.append({"cls": "divider", "html": """<div class="num">+</div>
      <div class="eyebrow">Segunda pestaña</div><h2 class="t">No solo cuántos: también qué ofertar</h2>
      <div class="sub">La guía de oferta por profesional</div>""",
      "notes": {"key": "Marcar el paso de 'cuántos cupos' a 'qué prestaciones'.",
                "script": "'Ya sabemos cuántos cupos. La segunda pregunta es: ¿de qué?'", "time": "10 s"}})

    A.append({"html": f"""
      <div class="assert">Por cada profesional, la herramienta propone <b>qué prestaciones ofertar</b></div>
      <div class="fill"><img src="{img_plan('oferta_catalogo.png')}" alt="catálogo de oferta"></div>
      {foot('Planificador de cupos')}""",
      "notes": {"key": "Mostrar el catálogo real de oferta.",
                "script": "Explica que, por estamento, ordena las prestaciones según lo realmente hecho en 2026. La columna Clase A/B/C dice qué es base y qué es ocasional.",
                "time": "1 min", "q": "'¿De dónde sale?' → Del mismo registro 2026, ordenado por volumen."}})

    A.append({"html": f"""
      <div class="assert">Cada prestación, ordenada por importancia y <b>para quién</b></div>
      <div class="cols"><div><ul class="pts">
        <li><b>Clase A/B/C</b>: qué asegurar (base) vs. lo ocasional.</li>
        <li><b>Grupo etario</b>: a quién atiende (prioriza 0-4 y 65+, MAIS).</li>
        <li><b>Jornada</b>: dónde se concentra (normal, extensión o sábado).</li>
        <li><b>Per cápita</b>: el peso real de cada grupo en la población.</li>
      </ul></div>
      <div class="callout good">Cada prestación trae una <b>recomendación</b> automática (p. ej. "reforzar recordatorios") y el catálogo se <b>exporta a Excel</b>.</div></div>
      {foot('Planificador de cupos')}""",
      "notes": {"key": "Qué entrega la guía de oferta y cómo baja a la acción.",
                "script": "Recorre las cuatro cosas que muestra. Cierra con la recomendación automática y el export a Excel: es lo que el equipo usa para decidir qué ofertar.",
                "time": "1,5 min"}})

    A.append({"html": f"""
      <h2 class="t">Cómo lo vamos a usar</h2>
      <ul class="pts" style="margin-top:14px">
        <li><b>Una vez al año</b>: planificar los cupos de cada estamento para el año siguiente.</li>
        <li><b>Por profesional</b>: ajustar con el criterio de quien conoce su agenda.</li>
        <li><b>Revisar a mitad de año</b>: si cambió la demanda, reajustar.</li>
        <li><b>Siempre</b>: contrastar con las <b>horas reales disponibles</b> antes de comprometer.</li>
      </ul>
      <div class="callout good" style="margin-top:20px">La herramienta propone; el equipo decide. Ordena la conversación con números.</div>
      {foot('Planificador de cupos')}""",
      "notes": {"key": "Volverlo rutina: cuándo y quién lo usa.",
                "script": "Acuerda un momento del año para planificar (p.ej. noviembre) y quién lo lidera. La herramienta sin rutina no cambia nada.",
                "time": "1,5 min"}})

    A.append({"html": f"""
      <h2 class="t">Honestidad sobre los límites</h2>
      <ul class="pts" style="margin-top:14px">
        <li>Es una <b>línea base</b> (parte del 2026), no una bola de cristal.</li>
        <li>Lo realizado en 2026 <b>no incluye la lista de espera</b>: la necesidad real pudo ser mayor.</li>
        <li>No conoce la <b>dotación</b>: hay que cruzar el plan con las horas disponibles.</li>
        <li>Datos <b>anonimizados</b>, de uso interno del establecimiento.</li>
      </ul>
      <div class="callout" style="margin-top:18px">Decir los límites no la debilita: la hace confiable para decidir.</div>
      {foot('Planificador de cupos')}""",
      "notes": {"key": "Transparencia de límites = confianza.",
                "script": "No la vendas como perfecta. Un equipo que conoce los límites la usa mejor y con más confianza.",
                "time": "1 min"}})

    A.append({"cls": "cover", "html": f"""
      <div class="eyebrow">Gracias</div><h1>Planificar es<br>cuidar las horas</h1>
      <div class="sub">Propongo usarla para dimensionar los cupos 2027 de un estamento piloto.</div>
      <div class="meta">Planificador de cupos · CESFAM Tongoy + PSR Guanaqueros · {HOY}</div>""",
      "notes": {"key": "Cierre con un primer paso concreto y de bajo riesgo.",
                "script": "Pide empezar con UN estamento como piloto para planificar sus cupos 2027 y mostrar el método al resto.",
                "time": "30 s"}})
    return deck("Presentación — Planificador de Cupos · APS Tongoy/Guanaqueros",
                "", (C["brand"], "#0e7490"), A)


# =====================================================================================
def main():
    os.makedirs(OUT, exist_ok=True)
    pairs = [("pres_ejecutivo.html", build_ejecutivo),
             ("pres_dashboard.html", build_dashboard),
             ("pres_modelos.html", build_modelos),
             ("pres_planificador.html", build_planificador)]
    for fn, fx in pairs:
        html = fx()
        with open(os.path.join(OUT, fn), "w", encoding="utf-8") as f:
            f.write(html)
        print(f"  {fn}: {len(html)//1024} KB")
    print("Presentaciones en:", OUT)


if __name__ == "__main__":
    main()

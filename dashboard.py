# -*- coding: utf-8 -*-
# =====================================================================================
#  DASHBOARD DE GESTIÓN APS  —  CESFAM Tongoy + PSR Guanaqueros
#  Genera un HTML autocontenido (Chart.js por CDN) con KPIs, filtros (centro/categoría),
#  gráficos de OFERTA (ocupación), DEMANDA (inasistencia), PROYECCIÓN 2027 y tasas por
#  edad, más una tabla por profesional. Incluye un toggle "Anonimizar" (oculta RUN/nombre)
#  para presentar en pantalla sin exponer datos personales (Ley 19.628 / 20.584).
#
#  Lee las salidas ya generadas por fusionar.py y proyeccion_2027.py:
#     salidas/fusion_oferta_demanda.xlsx   (FUSION_PROFESIONAL, TASAS_x1000_EDAD, ...)
#     salidas/proyeccion_demanda_2027.xlsx (PROY_MENSUAL, ESCENARIOS)
#
#  Uso:
#     python3 dashboard.py --salidas salidas --out salidas/dashboard_gestion.html
# =====================================================================================

import os, json, argparse, base64, mimetypes, datetime as dt
import pandas as pd

# --- Identidad institucional (configurable por CLI) ---------------------------------
MARCA = {
    "servicio": "Servicio de Salud Coquimbo",
    "establecimientos": "CESFAM Tongoy + Posta Salud Rural Guanaqueros",
    "color": "#0b4ea2",    # azul institucional (reemplazable por el oficial)
    "color2": "#00857a",   # verde salud (franja de acento)
    "sigla": "✚",          # placeholder; se reemplaza por el logo con --logo
}


def _oscurecer(hexc, f=0.72):
    h = hexc.lstrip("#")
    r, g, b = (int(h[i:i+2], 16) for i in (0, 2, 4))
    return "#%02x%02x%02x" % (int(r*f), int(g*f), int(b*f))


def _logo_html(path, sigla):
    if path and os.path.isfile(path):
        mt = mimetypes.guess_type(path)[0] or "image/png"
        b64 = base64.b64encode(open(path, "rb").read()).decode()
        return f'<img class="logo-img" src="data:{mt};base64,{b64}" alt="logo institucional">'
    return f'<div class="logo-mono">{sigla}</div>'


def _num(x, d=0):
    try:
        if pd.isna(x):
            return None
    except (TypeError, ValueError):
        pass
    try:
        return round(float(x), d) if d else int(round(float(x)))
    except (TypeError, ValueError):
        return None


def cargar_datos(salidas: str) -> dict:
    fus_path = os.path.join(salidas, "fusion_oferta_demanda.xlsx")
    pro_path = os.path.join(salidas, "proyeccion_demanda_2027.xlsx")
    xf = pd.ExcelFile(fus_path)
    fus = xf.parse("FUSION_PROFESIONAL").fillna("")
    tasas = xf.parse("TASAS_x1000_EDAD") if "TASAS_x1000_EDAD" in xf.sheet_names else None
    cob = xf.parse("COBERTURA") if "COBERTURA" in xf.sheet_names else None

    prof = []
    for _, r in fus.iterrows():
        prof.append({
            "run": str(r.get("RUN", "")),
            "id": str(r.get("ID_PROFESIONAL", "")),
            "nombre": str(r.get("NOMBRE", "")),
            "categoria": str(r.get("CATEGORIA", "")),
            "centro": str(r.get("CENTRO_HOGAR", "")),
            "of_total": _num(r.get("of_Total")),
            "of_asist": _num(r.get("of_Asistidas")),
            "of_noasist": _num(r.get("of_No_Asistidas")),
            "of_citadas": _num(r.get("of_Citadas")),
            "of_bloq": _num(r.get("of_Bloqueadas")),
            "of_libres": _num(r.get("of_Libres")),
            "of_ocup": _num(r.get("of_pct_Ocupacion"), 1),
            "dem_citas": _num(r.get("dem_citas_registradas")),
            "dem_resueltas": _num(r.get("dem_resueltas")),
            "dem_noshow": _num(r.get("dem_no_show")),
            "dem_inasist": _num(r.get("dem_pct_inasistencia_real"), 1),
            "dem_leadP50": _num(r.get("dem_lead_P50"), 1),
        })

    datos = {"generado": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
             "profesionales": prof}

    # Proyección 2027
    if os.path.isfile(pro_path):
        xp = pd.ExcelFile(pro_path)
        pm = xp.parse("PROY_MENSUAL")
        datos["proy_mensual"] = [{
            "mes": str(r["mes"]), "citas": _num(r["citas_proy"]),
            "atendidas": _num(r["atendidas_esperadas"]),
            "noshow": _num(r["no_show_esperado"]),
            "inasist": _num(r["inasistencia_%"], 1),
        } for _, r in pm.iterrows()]
        esc = xp.parse("ESCENARIOS")
        datos["escenarios"] = [{"concepto": str(r["concepto"]),
                                "valor": str(r["valor"]), "nota": str(r["nota"])}
                               for _, r in esc.iterrows()]

    # Tasas por edad
    if tasas is not None:
        datos["tasas_edad"] = [{
            "banda": str(r["edad_banda"]), "poblacion": _num(r["poblacion"]),
            "citas_x1000": _num(r["citas_x1000"], 1),
            "no_show_x1000": _num(r.get("no_show_x1000"), 1),
        } for _, r in tasas.iterrows()]

    if cob is not None:
        datos["cobertura"] = [{"indicador": str(r["indicador"]), "n": _num(r["n"])}
                              for _, r in cob.iterrows()]
    return datos


HTML = r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Dashboard de Gestión APS — Tongoy / Guanaqueros</title>
__CHARTJS__
<style>
:root{--bg:#f9f9f9;--card:#fff;--head:{{BRAND}};--headd:{{BRAND_D}};--brand2:{{BRAND2}};--accent:{{BRAND}};--txt:#191919;--mut:#666666;
--good:#008a17;--bad:#ec4647;--warn:#f2a600;--slate:#475569;--line:#e7e7e7;--radius:12px;--gap:16px;}
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:system-ui,-apple-system,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif;background:var(--bg);color:var(--txt);line-height:1.5;-webkit-font-smoothing:antialiased}
.wrap{max-width:1380px;margin:0 auto;padding:var(--gap)}
.head{background:linear-gradient(135deg,var(--head),var(--headd));color:#fff;padding:16px 22px;border-radius:var(--radius);margin-bottom:var(--gap);display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:14px;border-top:4px solid var(--brand2)}
.brand{display:flex;align-items:center;gap:14px}
.logo-img{height:50px;width:auto;background:#fff;border-radius:8px;padding:4px;object-fit:contain}
.logo-mono{height:50px;width:50px;border-radius:10px;background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.35);display:flex;align-items:center;justify-content:center;font-size:26px;font-weight:700;color:#fff}
.head .eyebrow{font-size:10.5px;letter-spacing:.8px;text-transform:uppercase;color:#cfe0ee;font-weight:600;margin-bottom:2px}
.head h1{font-size:20px;font-weight:700;letter-spacing:-.2px}
.head .sub{font-size:12px;color:#c3d7e8;margin-top:1px}
.filters{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.filters label{font-size:12px;color:#cfe0ee}
.filters select{padding:6px 10px;border:1px solid rgba(255,255,255,.25);border-radius:6px;background:rgba(255,255,255,.12);color:#fff;font-size:13px}
.filters select option{background:var(--head)}
.btn{padding:6px 12px;border:1px solid rgba(255,255,255,.3);border-radius:6px;background:rgba(255,255,255,.12);color:#fff;font-size:12px;cursor:pointer}
.btn.on{background:var(--warn);border-color:var(--warn);color:#2a2000;font-weight:600}
.banner{background:#fff6e5;border:1px solid #f0d58a;color:#7a5b00;font-size:12px;padding:8px 14px;border-radius:8px;margin-bottom:var(--gap)}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:var(--gap);margin-bottom:var(--gap)}
.kpi{background:var(--card);border-radius:var(--radius);padding:16px 18px;box-shadow:0 1px 2px rgba(11,11,11,.06);border:1px solid var(--line)}
.kpi .l{font-size:12px;color:var(--mut);text-transform:uppercase;letter-spacing:.4px}
.kpi .v{font-size:26px;font-weight:720;margin-top:4px}
.kpi .d{font-size:12px;color:var(--mut);margin-top:2px}
.row{display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:var(--gap);margin-bottom:var(--gap)}
.card{background:var(--card);border-radius:var(--radius);padding:16px 18px;box-shadow:0 1px 2px rgba(11,11,11,.06);border:1px solid var(--line)}
.card h3{font-size:14px;font-weight:650;margin-bottom:6px}
.card .note{font-size:11px;color:var(--mut);margin-bottom:10px}
.card canvas{max-height:300px}
details.explain{margin-top:10px;border-top:1px dashed var(--line);padding-top:8px}
details.explain>summary{cursor:pointer;font-size:12px;font-weight:600;color:var(--accent);list-style:none;display:inline-flex;align-items:center;gap:6px}
details.explain>summary::-webkit-details-marker{display:none}
details.explain>summary::before{content:"❔"}
details.explain[open]>summary::before{content:"▾"}
details.explain .body{font-size:12px;color:var(--txt);margin-top:8px}
details.explain .body .q{font-size:10px;text-transform:uppercase;letter-spacing:.4px;color:var(--mut);font-weight:700}
details.explain .body .ana{background:#fff8e1;border:1px solid #f3e4b5;border-radius:6px;padding:6px 9px;display:block;margin-top:5px;color:#4a3a00}
.kpihelp{margin:-6px 0 var(--gap)}
.kpihelp>summary{cursor:pointer;font-size:12.5px;font-weight:600;color:var(--accent);list-style:none}
.kpihelp>summary::-webkit-details-marker{display:none}
.kpihelp>summary::before{content:"❔ "}
.kpihelp .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px;margin-top:10px}
.kpihelp .item{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 12px;font-size:12px}
.kpihelp .item b{color:var(--head)}
.kpihelp .item .ana{color:#4a3a00;background:#fff8e1;border:1px solid #f3e4b5;border-radius:5px;padding:4px 7px;display:block;margin-top:5px}
.secttl{font-size:13px;font-weight:700;color:var(--head);text-transform:uppercase;letter-spacing:.5px;margin:6px 2px 10px;border-left:4px solid var(--accent);padding-left:8px}
.tablecard{background:var(--card);border-radius:var(--radius);padding:16px 18px;box-shadow:0 1px 2px rgba(11,11,11,.06);border:1px solid var(--line);overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:12.5px}
th{text-align:left;padding:9px 10px;border-bottom:2px solid var(--line);color:var(--mut);font-size:11px;text-transform:uppercase;letter-spacing:.4px;cursor:pointer;white-space:nowrap;user-select:none}
th:hover{color:var(--txt)}
td{padding:8px 10px;border-bottom:1px solid #f0f2f5;white-space:nowrap}
tr:hover td{background:#f7fafc}
.r{text-align:right}
.pill{display:inline-block;padding:1px 7px;border-radius:10px;font-size:11px;font-weight:600}
.foot{font-size:11px;color:var(--mut);text-align:center;margin:14px 0}
@media(max-width:760px){.row{grid-template-columns:1fr}.kpis{grid-template-columns:repeat(2,1fr)}}
@media print{body{background:#fff}.filters{display:none}.card,.kpi,.tablecard{box-shadow:none;break-inside:avoid}details.explain,details.kpihelp{open:open}details.explain[open],.kpihelp[open]{display:block}}
</style>
</head>
<body>
<div class="wrap">
  <div class="head">
    <div class="brand">{{LOGO}}<div>
      <div class="eyebrow">{{SERVICIO}} · Atención Primaria</div>
      <h1>Dashboard de Gestión de Agendas</h1>
      <div class="sub">{{ESTABLECIMIENTOS}} · Oferta, Demanda y Proyección 2027</div>
    </div></div>
    <div class="filters">
      <label>Centro <select id="fCentro"></select></label>
      <label>Categoría <select id="fCat"></select></label>
      <button class="btn" id="btnAnon">🔒 Anonimizar</button>
    </div>
  </div>

  <div class="banner">⚠️ Contiene RUN y nombres (Ley 19.628 / 20.584). Use <b>Anonimizar</b> antes de proyectar en pantalla o compartir.</div>

  <div class="kpis" id="kpis"></div>

  <details class="kpihelp"><summary>¿Cómo leer estos números?</summary><div class="grid">
    <div class="item"><b>Cupos disponibles</b> — total de horas ofertadas en el periodo.<span class="ana">🎟️ Las “butacas” totales de la agenda.</span></div>
    <div class="item"><b>% Ocupación</b> — cupos usados o comprometidos sobre los realmente disponibles.<span class="ana">🏨 Ocupación de un hotel: de las piezas arrendables, cuántas se llenaron.</span></div>
    <div class="item"><b>Inasistencia real</b> — de las citas con desenlace, cuántas el paciente no asistió.<span class="ana">🍽️ Reservas que no llegan: la mesa (el cupo) quedó vacía.</span></div>
    <div class="item"><b>Citas registradas</b> — total de citas agendadas en la demanda del periodo.<span class="ana">📋 Todo lo que entró a la agenda, haya asistido o no.</span></div>
    <div class="item"><b>Espera P50 (mediana)</b> — días entre que se agenda la cita y el día de atención. "P50" o "mediana" es el valor del medio: la mitad esperó menos y la mitad más.<span class="ana">📅 Si ordenas a todos por días de espera y miras al que queda justo en el medio de la fila, esa es la mediana. Más robusta que el promedio porque no la distorsionan unos pocos casos extremos.</span></div>
    <div class="item"><b>Por 1.000 inscritos</b> — en vez de cifras totales, se divide por la población para comparar grupos de distinto tamaño de forma justa.<span class="ana">🥤 Como litros por persona en vez de litros totales.</span></div>
  </div></details>

  <div class="secttl">Oferta y demanda (periodo cargado)</div>
  <div class="row">
    <div class="card"><h3>% Ocupación por estamento</h3><div class="note">(Asistidas+No Asistidas+Citadas) / (Total − Bloqueadas) · fuente: reporte de horas</div><canvas id="chOcup"></canvas>
      <details class="explain"><summary>¿Qué significa?</summary><div class="body"><span class="q">Qué mide</span> Qué parte de los cupos realmente disponibles (quitando los bloqueados) se usó o se comprometió con pacientes, por tipo de profesional.<span class="ana">🏨 Como un hotel por especialidad: de las piezas que sí se podían arrendar, cuántas se ocuparon. Las barras más bajas son agendas con capacidad ociosa.</span></div></details></div>
    <div class="card"><h3>Inasistencia real por estamento</h3><div class="note">No-show / citas resueltas · fuente: cupos agendados</div><canvas id="chInas"></canvas>
      <details class="explain"><summary>¿Qué significa?</summary><div class="body"><span class="q">Qué mide</span> De las citas con desenlace, qué porcentaje el paciente no se presentó, por tipo de profesional.<span class="ana">🍽️ Como reservas de restaurante que no llegan: mientras más alta la barra, más mesas (cupos) quedaron vacías en ese estamento.</span></div></details></div>
  </div>
  <div class="row">
    <div class="card"><h3>Composición de la agenda (oferta)</h3><div class="note">Distribución de cupos del reporte de horas</div><canvas id="chComp"></canvas>
      <details class="explain"><summary>¿Qué significa?</summary><div class="body"><span class="q">Qué mide</span> Cómo quedaron repartidos todos los cupos del reporte de horas.<span class="ana">🥧 Como repartir una torta: cuánto se “comió” (asistidas), cuánto se perdió (no-show), cuánto quedó reservado (citadas), guardado sin uso (bloqueadas) o sin repartir (libres).</span></div></details></div>
    <div class="card"><h3>Tasa de uso por 1.000 inscritos (edad)</h3><div class="note">Citas por 1.000 · denominador percápita (establecimiento)</div><canvas id="chEdad"></canvas>
      <details class="explain"><summary>¿Qué significa?</summary><div class="body"><span class="q">Qué mide</span> Cuántas citas genera cada grupo de edad por cada 1.000 personas inscritas (usa la población per cápita como denominador).<span class="ana">🥤 Como medir litros por persona en vez de litros totales: permite comparar grupos de distinto tamaño de forma justa.</span></div></details></div>
  </div>

  <div class="secttl">Proyección de demanda 2027</div>
  <div class="row">
    <div class="card" style="grid-column:1/-1"><h3>Demanda proyectada 2027 por mes</h3><div class="note">Línea base: patrón real 2026 reasignado al calendario 2027 · barra apilada: atendidas esperadas + no-show · no depende de los filtros</div><canvas id="chProy"></canvas>
      <details class="explain"><summary>¿Qué significa?</summary><div class="body"><span class="q">Qué mide</span> Cuántas citas se esperan cada mes en 2027 (verde = atenciones; rojo = inasistencias). El % de inasistencia aparece al pasar el cursor.<span class="ana">📈 Como estimar las ventas del próximo año mirando las del año pasado y ajustando por los días hábiles y feriados que tendrá el año nuevo.</span></div></details></div>
  </div>
  <div class="kpis" id="kpisProy"></div>

  <div class="secttl">Detalle por profesional</div>
  <div class="tablecard"><table id="tabla"><thead></thead><tbody></tbody></table></div>

  <div class="foot">Generado: <span id="gen"></span> · Proyecto integrado AagendAPS · Datos sensibles de uso interno.</div>
</div>

<script>
const DATA = __DATA__;
// Paleta validada (estado/semántica + categórica); verde/rojo pasan separación CVD (ΔE 8,3)
const PAL = {good:'#008a17',bad:'#ec4647',warn:'#f2a600',slate:'#475569',blue:'#2370cd',violet:'#6a4ce2'};
if(window.Chart){
  Chart.defaults.font.family="system-ui,-apple-system,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif";
  Chart.defaults.font.size=12; Chart.defaults.color='#666666'; Chart.defaults.borderColor='#e7e7e7';
}
let anon = false;

const fmt = n => (n==null?'–':Number(n).toLocaleString('es-CL'));
const pct = n => (n==null?'–':Number(n).toFixed(1)+'%');
function centroCorto(c){return c==='POSTA SALUD RURAL GUANAQUEROS'?'PSR Guanaqueros':(c==='CESFAM TONGOY'?'CESFAM Tongoy':c);}

function optionsFor(sel, vals, allLabel){
  sel.innerHTML='';
  const o=document.createElement('option');o.value='all';o.textContent=allLabel;sel.appendChild(o);
  vals.forEach(v=>{const op=document.createElement('option');op.value=v;op.textContent=centroCorto(v);sel.appendChild(op);});
}
const uniq=(arr,k)=>[...new Set(arr.map(d=>d[k]).filter(Boolean))].sort();

function filtered(){
  const c=document.getElementById('fCentro').value, k=document.getElementById('fCat').value;
  return DATA.profesionales.filter(p=>(c==='all'||p.centro===c)&&(k==='all'||p.categoria===k));
}
const sum=(a,f)=>a.reduce((s,x)=>s+(Number(x[f])||0),0);

let charts={};
function mkBar(id,labels,data,label,color,fmtPct){
  if(charts[id])charts[id].destroy();
  const horiz=labels.length>7, base=color||PAL.blue;
  charts[id]=new Chart(document.getElementById(id),{type:'bar',
    data:{labels:labels,datasets:[{label:label,data:data,backgroundColor:base,borderColor:'#fff',borderWidth:1,borderRadius:4,maxBarThickness:44}]},
    options:{responsive:true,maintainAspectRatio:false,indexAxis:horiz?'y':'x',animation:{duration:300},
      plugins:{legend:{display:false},tooltip:{callbacks:{label:c=>fmtPct?(c.parsed[horiz?'x':'y']).toFixed(1).replace('.',',')+'%':fmt(c.parsed[horiz?'x':'y'])}}},
      scales:{x:{beginAtZero:true,grid:{display:horiz,color:'#e7e7e7'},ticks:{callback:v=>fmtPct?v+'%':fmt(v)}},
              y:{beginAtZero:true,grid:{display:!horiz,color:'#e7e7e7'},ticks:{callback:v=>(!horiz&&fmtPct)?v+'%':fmt(v)}}}}});
}

function render(){
  const f=filtered();
  // KPIs oferta/demanda
  const total=sum(f,'of_total'),bloq=sum(f,'of_bloq'),asi=sum(f,'of_asist'),noa=sum(f,'of_noasist'),cit=sum(f,'of_citadas'),lib=sum(f,'of_libres');
  const ocup = (total-bloq)>0 ? 100*(asi+noa+cit)/(total-bloq):null;
  const res=sum(f,'dem_resueltas'),ns=sum(f,'dem_noshow'),demc=sum(f,'dem_citas');
  const inas = res>0?100*ns/res:null;
  document.getElementById('kpis').innerHTML=[
    ['Profesionales',fmt(f.length),''],
    ['Cupos disponibles (oferta)',fmt(total),'% bloqueado '+pct(total>0?100*bloq/total:null)],
    ['% Ocupación',pct(ocup),'cupos usados/comprometidos'],
    ['Inasistencia real',pct(inas),fmt(ns)+' no-show de '+fmt(res)+' resueltas'],
    ['Citas registradas (demanda)',fmt(demc),''],
  ].map(k=>`<div class="kpi"><div class="l">${k[0]}</div><div class="v">${k[1]}</div><div class="d">${k[2]}</div></div>`).join('');

  // Ocupación e inasistencia por estamento
  const cats={};
  f.forEach(p=>{const c=p.categoria||'(s/c)';(cats[c]=cats[c]||{t:0,b:0,a:0,n:0,ci:0,res:0,ns:0});
    cats[c].t+=p.of_total||0;cats[c].b+=p.of_bloq||0;cats[c].a+=p.of_asist||0;cats[c].n+=p.of_noasist||0;cats[c].ci+=p.of_citadas||0;cats[c].res+=p.dem_resueltas||0;cats[c].ns+=p.dem_noshow||0;});
  const catNames=Object.keys(cats).sort((a,b)=>cats[b].t-cats[a].t);
  mkBar('chOcup',catNames,catNames.map(c=>{const x=cats[c];return (x.t-x.b)>0?100*(x.a+x.n+x.ci)/(x.t-x.b):0;}),'% Ocupación',PAL.blue,true);
  mkBar('chInas',catNames,catNames.map(c=>{const x=cats[c];return x.res>0?100*x.ns/x.res:0;}),'% Inasistencia',PAL.bad,true);

  // Composición doughnut
  if(charts.chComp)charts.chComp.destroy();
  charts.chComp=new Chart(document.getElementById('chComp'),{type:'doughnut',
    data:{labels:['Asistidas','No Asistidas','Citadas','Bloqueadas','Libres'],
      datasets:[{data:[asi,noa,cit,bloq,lib],backgroundColor:[PAL.good,PAL.bad,PAL.warn,PAL.slate,PAL.blue],borderColor:'#fff',borderWidth:2}]},
    options:{responsive:true,maintainAspectRatio:false,cutout:'58%',plugins:{legend:{position:'right',labels:{usePointStyle:true,padding:12,font:{size:11}}},
      tooltip:{callbacks:{label:c=>{const t=c.dataset.data.reduce((a,b)=>a+b,0);return `${c.label}: ${fmt(c.parsed)} (${(100*c.parsed/t).toFixed(1)}%)`;}}}}}});

  renderTabla(f);
}

function renderGlobales(){
  // Tasas por edad (global)
  if(DATA.tasas_edad){const t=DATA.tasas_edad;
    mkBar('chEdad',t.map(x=>x.banda),t.map(x=>x.citas_x1000),'Citas/1.000',PAL.violet,false);}
  // Proyección 2027 (global): barra apilada a UN solo eje; el % inasistencia va en el tooltip
  if(DATA.proy_mensual){const pm=DATA.proy_mensual;
    if(charts.chProy)charts.chProy.destroy();
    charts.chProy=new Chart(document.getElementById('chProy'),{type:'bar',data:{labels:pm.map(m=>m.mes),
      datasets:[
        {label:'Atendidas esperadas',data:pm.map(m=>m.atendidas),backgroundColor:PAL.good,stack:'s',borderRadius:3,borderColor:'#fff',borderWidth:{top:2}},
        {label:'No-show esperado',data:pm.map(m=>m.noshow),backgroundColor:PAL.bad,stack:'s',borderRadius:3}
      ]},
      options:{responsive:true,maintainAspectRatio:false,interaction:{mode:'index',intersect:false},animation:{duration:300},
        plugins:{legend:{position:'top',labels:{usePointStyle:true,padding:14}},
          tooltip:{callbacks:{label:c=>`${c.dataset.label}: ${fmt(c.parsed.y)}`,
            footer:it=>{const m=pm[it[0].dataIndex];return 'Inasistencia: '+m.inasist.toFixed(1).replace('.',',')+'%  ·  total '+fmt(m.citas);}}}},
        scales:{x:{stacked:true,grid:{display:false}},y:{stacked:true,beginAtZero:true,grid:{color:'#e7e7e7'},title:{display:true,text:'citas'}}}}});
  }
  // KPIs proyección + escenarios
  if(DATA.escenarios){
    const val=t=>{const e=DATA.escenarios.find(x=>x.concepto.includes(t));return e?e.valor:'–';};
    const tot=DATA.proy_mensual.reduce((s,m)=>s+m.citas,0);
    const ate=DATA.proy_mensual.reduce((s,m)=>s+m.atendidas,0);
    const nsh=DATA.proy_mensual.reduce((s,m)=>s+m.noshow,0);
    document.getElementById('kpisProy').innerHTML=[
      ['Citas proyectadas 2027',fmt(tot),'línea base'],
      ['Atendidas esperadas 2027',fmt(ate),''],
      ['No-show esperado 2027',fmt(nsh),pct(100*nsh/tot)],
      ['Atenciones recuperables',fmt(val('recuperada')),'escenario recordatorios'],
    ].map(k=>`<div class="kpi"><div class="l">${k[0]}</div><div class="v">${k[1]}</div><div class="d">${k[2]}</div></div>`).join('');
  }
}

let sortKey='of_total',sortDir=-1;
const COLS=[
  ['nombre','Profesional','t'],['id','ID',''],['categoria','Categoría','t'],['centro','Centro','c'],
  ['of_total','Cupos','r'],['of_ocup','% Ocup.','rp'],['of_bloq','Bloq.','r'],
  ['dem_citas','Citas','r'],['dem_inasist','% Inasist.','rp'],['dem_leadP50','Espera P50','r']];
function renderTabla(f){
  const th=document.querySelector('#tabla thead'),tb=document.querySelector('#tabla tbody');
  th.innerHTML='<tr>'+COLS.map(c=>`<th data-k="${c[0]}" class="${c[2].includes('r')?'r':''}">${c[1]}${sortKey===c[0]?(sortDir<0?' ▼':' ▲'):''}</th>`).join('')+'</tr>';
  th.querySelectorAll('th').forEach(h=>h.onclick=()=>{const k=h.dataset.k;if(sortKey===k)sortDir*=-1;else{sortKey=k;sortDir=-1;}renderTabla(filtered());});
  const rows=[...f].sort((a,b)=>{let x=a[sortKey],y=b[sortKey];if(typeof x==='string'){x=x||'';y=y||'';return sortDir*x.localeCompare(y);}return sortDir*((x||0)-(y||0));});
  tb.innerHTML=rows.map(p=>'<tr>'+COLS.map(c=>{
    let v=p[c[0]];
    if(anon&&(c[0]==='nombre'))v='—';
    if(anon&&(c[0]==='id'||c[0]==='run'))v='—';
    if(c[0]==='nombre'&&anon)v='<i style="color:#94a3b8">(oculto)</i>';
    if(c[0]==='centro')v=centroCorto(v);
    if(c[2].includes('p'))v=pct(p[c[0]]);
    else if(c[2].includes('r'))v=fmt(p[c[0]]);
    return `<td class="${c[2].includes('r')?'r':''}">${v==null?'–':v}</td>`;}).join('')+'</tr>').join('');
}

function init(){
  document.getElementById('gen').textContent=DATA.generado;
  optionsFor(document.getElementById('fCentro'),uniq(DATA.profesionales,'centro'),'Todos los centros');
  optionsFor(document.getElementById('fCat'),uniq(DATA.profesionales,'categoria'),'Todas las categorías');
  document.getElementById('fCentro').onchange=render;
  document.getElementById('fCat').onchange=render;
  document.getElementById('btnAnon').onclick=function(){anon=!anon;this.classList.toggle('on',anon);this.textContent=anon?'🔓 Mostrar datos':'🔒 Anonimizar';renderTabla(filtered());};
  renderGlobales();render();
}
init();
</script>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser(description="Genera el dashboard de gestión (HTML autocontenido).")
    ap.add_argument("--salidas", default="salidas", help="Carpeta con las salidas del proyecto.")
    ap.add_argument("--out", default=None, help="Ruta del HTML de salida.")
    ap.add_argument("--logo", default=None, help="Ruta a un logo (png/jpg/svg) para la cabecera.")
    ap.add_argument("--marca-servicio", default=MARCA["servicio"], help="Servicio de salud / institución.")
    ap.add_argument("--marca-establecimientos", default=MARCA["establecimientos"], help="Establecimientos.")
    ap.add_argument("--marca-color", default=MARCA["color"], help="Color primario institucional (hex).")
    ap.add_argument("--marca-color2", default=MARCA["color2"], help="Color de acento (hex).")
    args = ap.parse_args()
    datos = cargar_datos(args.salidas)
    out = args.out or os.path.join(args.salidas, "dashboard_gestion.html")

    # Chart.js: incrustar la copia local (100% offline) o, si no está, usar CDN.
    vendor = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor", "chart.umd.min.js")
    if os.path.isfile(vendor):
        with open(vendor, encoding="utf-8") as fh:
            lib = fh.read()
        chart_tag = "<script>\n" + lib + "\n</script>"
    else:
        chart_tag = '<script src="https://cdn.jsdelivr.net/npm/chart.js@4.5.1"></script>'

    html = (HTML.replace("__CHARTJS__", chart_tag)
            .replace("{{BRAND}}", args.marca_color)
            .replace("{{BRAND_D}}", _oscurecer(args.marca_color))
            .replace("{{BRAND2}}", args.marca_color2)
            .replace("{{SERVICIO}}", args.marca_servicio)
            .replace("{{ESTABLECIMIENTOS}}", args.marca_establecimientos)
            .replace("{{LOGO}}", _logo_html(args.logo, MARCA["sigla"]))
            .replace("__DATA__", json.dumps(datos, ensure_ascii=False)))
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(html)
    marca = "logo propio" if args.logo else "placeholder"
    print(f"Dashboard escrito: {out}  ({len(datos['profesionales'])} profesionales · marca: {marca})")


if __name__ == "__main__":
    main()

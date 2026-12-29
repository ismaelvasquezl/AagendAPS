# -*- coding: utf-8 -*-
# =====================================================================================
#  PLANIFICADOR INTERACTIVO DE CUPOS 2027  —  AagendAPS (CESFAM Tongoy / PSR Guanaqueros)
#
#  Dashboard HTML offline (Chart.js vendorizado) para dimensionar cupos por SEMANA del año,
#  por ESTAMENTO y PRESTACIÓN, con lo REALIZADO EN 2026 de fondo (fantasma).
#
#  Lógica: demanda 2026 (patrón semanal) -> proyección 2027, ajustada por:
#    - crecimiento (%), reducción de inasistencia esperada (recordatorios),
#    - política de sobrecupo (reponer no-show) y sobrecupo extra manual.
#  Muestra "cupos a abrir" (bruto) o "atenciones esperadas" (neto). Exporta CSV (abre en Excel).
#
#  Datos anonimizados y agregados (sin RUN ni nombres).
#  Uso: python3 planificador.py
#  Salida: salidas/planificador/planificador_cupos.html
# =====================================================================================
import os, json, datetime as dt
import numpy as np
import pandas as pd

OUT = "salidas/planificador"
os.makedirs(OUT, exist_ok=True)
N_WEEKS = 53
HOY = dt.date.today().strftime("%d-%m-%Y")


def construir_datos(base="salidas/cupos/base_limpia.parquet"):
    d = pd.read_parquet(base)
    d["f_at"] = pd.to_datetime(d["f_at"], errors="coerce")
    iso = d["f_at"].dt.isocalendar()
    d["sem"] = iso["week"].astype("Int64")
    d["anio_iso"] = iso["year"].astype("Int64")
    d = d[(d["anio_iso"] == 2026) & d["sem"].notna()].copy()
    d["sem"] = d["sem"].astype(int).clip(1, N_WEEKS)
    d["Categoría"] = d["Categoría"].fillna("(sin estamento)").astype(str)
    d["Prestación"] = d["Prestación"].fillna("(sin prestación)").astype(str)

    # inasistencia por (estamento, prestación) usando casos en tasa
    tasa = d[d["en_tasa"]].groupby(["Categoría", "Prestación"])["y_noshow"].agg(["mean", "count"])
    # inasistencia de respaldo por estamento (para combos con pocos casos)
    tasa_est = d[d["en_tasa"]].groupby("Categoría")["y_noshow"].mean()
    inas_global = float(d[d["en_tasa"]]["y_noshow"].mean())

    cells = {}
    prest_by_est = {}
    for (est, prest), sub in d.groupby(["Categoría", "Prestación"]):
        w = np.zeros(N_WEEKS, dtype=int)
        vc = sub["sem"].value_counts()
        for s, c in vc.items():
            w[int(s) - 1] = int(c)
        if w.sum() == 0:
            continue
        # inasistencia del combo, con respaldo
        if (est, prest) in tasa.index and tasa.loc[(est, prest), "count"] >= 40:
            inas = float(tasa.loc[(est, prest), "mean"])
        elif est in tasa_est.index and not np.isnan(tasa_est[est]):
            inas = float(tasa_est[est])
        else:
            inas = inas_global
        inas = max(0.0, min(0.6, inas))     # acotar
        cells[f"{est}||{prest}"] = {"w": w.tolist(), "inas": round(inas, 4), "n": int(w.sum())}
        prest_by_est.setdefault(est, []).append(prest)

    # orden de estamentos por volumen
    orden_est = d["Categoría"].value_counts().index.tolist()
    for e in prest_by_est:
        prest_by_est[e] = sorted(prest_by_est[e], key=lambda p: -cells[f"{e}||{p}"]["n"])

    return {
        "weeks": N_WEEKS,
        "estamentos": [e for e in orden_est if e in prest_by_est],
        "prest_by_est": prest_by_est,
        "cells": cells,
        "total2026": int(sum(c["n"] for c in cells.values())),
        "inas_global": round(inas_global, 4),
    }


def render(datos, vendor="vendor/chart.umd.min.js"):
    chartjs = open(vendor, encoding="utf-8").read()
    data_json = json.dumps(datos, ensure_ascii=False)
    html = PAGE.replace("/*__CHARTJS__*/", chartjs).replace("__DATA__", data_json).replace("__HOY__", HOY)
    path = os.path.join(OUT, "planificador_cupos.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path


PAGE = r"""<!DOCTYPE html><html lang="es"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Planificador de Cupos 2027 — APS Tongoy/Guanaqueros</title>
<script>/*__CHARTJS__*/</script>
<style>
:root{--brand:#0b4ea2;--brand2:#00857a;--ink:#16243a;--mut:#5b6b82;--bg:#f4f7fb;--good:#008a17;--bad:#ec4647;--warn:#f2a600;--line:#e2eaf4;--ghost:#c7d2e0;}
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:system-ui,-apple-system,'Segoe UI',Roboto,Arial,sans-serif;background:var(--bg);color:var(--ink);line-height:1.5}
.wrap{max-width:1360px;margin:0 auto;padding:16px}
.head{background:linear-gradient(135deg,var(--brand),var(--brand2));color:#fff;border-radius:14px;padding:18px 24px;border-top:4px solid var(--brand2);margin-bottom:14px}
.head .eyebrow{font-size:11px;letter-spacing:1.5px;text-transform:uppercase;opacity:.85;font-weight:700}
.head h1{font-size:23px;margin-top:2px}
.head .sub{font-size:13px;opacity:.9;margin-top:2px}
.grid{display:grid;grid-template-columns:300px 1fr;gap:14px}
.panel{background:#fff;border:1px solid var(--line);border-radius:14px;padding:16px}
.panel h3{font-size:13px;text-transform:uppercase;letter-spacing:.5px;color:var(--mut);margin-bottom:12px}
.ctl{margin-bottom:16px}
.ctl label{font-size:13px;font-weight:600;display:flex;justify-content:space-between;margin-bottom:6px}
.ctl label .val{color:var(--brand);font-variant-numeric:tabular-nums}
.ctl input[type=range]{width:100%;accent-color:var(--brand)}
.ctl select{width:100%;padding:8px 10px;border:1px solid var(--line);border-radius:8px;font-size:14px;background:#fff}
.seg{display:flex;gap:6px}
.seg button{flex:1;padding:8px;border:1px solid var(--line);background:#fff;border-radius:8px;font-size:12.5px;cursor:pointer;color:var(--mut)}
.seg button.on{background:var(--brand);color:#fff;border-color:var(--brand);font-weight:700}
.switch{display:flex;align-items:center;gap:10px;font-size:13px;cursor:pointer;user-select:none}
.switch input{width:0;height:0;opacity:0;position:absolute}
.switch .tr{width:40px;height:22px;border-radius:999px;background:#cbd5e1;position:relative;transition:.2s;flex:0 0 auto}
.switch .tr::after{content:"";position:absolute;top:2px;left:2px;width:18px;height:18px;border-radius:50%;background:#fff;transition:.2s}
.switch input:checked+.tr{background:var(--good)}
.switch input:checked+.tr::after{transform:translateX(18px)}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:12px}
.kpi{background:#fff;border:1px solid var(--line);border-left:5px solid var(--brand);border-radius:12px;padding:12px 14px}
.kpi .v{font-size:25px;font-weight:800;color:var(--brand);line-height:1}
.kpi.g .v{color:var(--good)}.kpi.g{border-left-color:var(--good)}
.kpi.w .v{color:#b67d00}.kpi.w{border-left-color:var(--warn)}
.kpi .l{font-size:11.5px;color:var(--mut);margin-top:4px}
.chartbox{background:#fff;border:1px solid var(--line);border-radius:14px;padding:14px 16px;margin-bottom:12px}
.chartbox h3{font-size:15px;margin-bottom:4px}
.chartbox .note{font-size:12px;color:var(--mut);margin-bottom:8px}
.btn{background:var(--brand);color:#fff;border:none;border-radius:8px;padding:10px 14px;font-size:13px;font-weight:600;cursor:pointer}
.btn:hover{filter:brightness(1.08)}
.btn.sec{background:#fff;color:var(--brand);border:1px solid var(--brand)}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{padding:8px 10px;border-bottom:1px solid var(--line);text-align:right}
th:first-child,td:first-child{text-align:left}
th{background:#f1f5fb;color:var(--mut);position:sticky;top:0}
.up{color:var(--good)}.down{color:var(--bad)}
.tablewrap{max-height:340px;overflow:auto;border:1px solid var(--line);border-radius:12px}
.foot{font-size:11.5px;color:var(--mut);margin-top:12px;text-align:center}
.legend{display:flex;gap:16px;font-size:12px;color:var(--mut);margin-top:6px}
.legend span{display:inline-flex;align-items:center;gap:6px}
.legend i{width:14px;height:10px;border-radius:2px;display:inline-block}
.alert{font-size:12.5px;padding:8px 12px;border-radius:8px;margin-top:8px;display:none}
.alert.show{display:block}
.alert.warn{background:#fff8eb;border:1px solid #f3e2b8;color:#8a6d00}
@media(max-width:900px){.grid{grid-template-columns:1fr}.kpis{grid-template-columns:1fr 1fr}}
</style></head><body>
<div class="wrap">
<div class="head"><div class="eyebrow">Servicio de Salud Coquimbo · Herramienta de planificación</div>
<h1>Planificador de cupos 2027 — por semana, estamento y prestación</h1>
<div class="sub">CESFAM Tongoy + PSR Guanaqueros · base: demanda real 2026 · __HOY__</div></div>

<div class="grid">
  <div class="panel">
    <h3>Parámetros</h3>
    <div class="ctl"><label>Estamento <span class="val" id="vEst"></span></label>
      <select id="fEst"></select></div>
    <div class="ctl"><label>Prestación</label><select id="fPrest"></select></div>
    <hr style="border:none;border-top:1px solid var(--line);margin:14px 0">
    <div class="ctl"><label>Crecimiento de demanda <span class="val" id="vCrec">0%</span></label>
      <input type="range" id="crec" min="-10" max="30" step="5" value="0"></div>
    <div class="ctl"><label>Reducción de inasistencia (recordatorios) <span class="val" id="vRed">0%</span></label>
      <input type="range" id="red" min="0" max="40" step="5" value="0"></div>
    <div class="ctl"><label>Sobrecupo extra <span class="val" id="vSob">0%</span></label>
      <input type="range" id="sob" min="0" max="30" step="5" value="0"></div>
    <div class="ctl"><label class="switch"><input type="checkbox" id="repo"><span class="tr"></span>
      Reponer no-show (abrir cupos de más)</label>
      <div style="font-size:11px;color:var(--mut);margin-top:5px">Si lo activas, abre cupos extra para
      compensar las faltas y así <b>atender toda la demanda</b>. Apagado: cupos = demanda.</div></div>
    <hr style="border:none;border-top:1px solid var(--line);margin:14px 0">
    <div class="ctl"><label>Mostrar</label><div class="seg" id="metrica">
      <button data-m="cupos" class="on">Cupos a abrir</button>
      <button data-m="atenc">Atenciones esperadas</button></div></div>
    <button class="btn" id="exportar" style="width:100%">⬇️ Exportar CSV de cupos (abre en Excel)</button>
    <button class="btn sec" id="reset" style="width:100%;margin-top:8px">↺ Reiniciar parámetros</button>
  </div>

  <div>
    <div class="kpis">
      <div class="kpi"><div class="v" id="k2027">–</div><div class="l" id="k2027l">Cupos a abrir en el año</div></div>
      <div class="kpi g"><div class="v" id="katen">–</div><div class="l">Atenciones esperadas (año)</div></div>
      <div class="kpi"><div class="v" id="k2026">–</div><div class="l">Realizado 2026 (citas)</div></div>
      <div class="kpi w"><div class="v" id="kinas">–</div><div class="l">Inasistencia aplicada</div></div>
    </div>
    <div class="chartbox">
      <h3 id="chTitle">Cupos por semana — Todos los estamentos</h3>
      <div class="note">Barras grises = realizado 2026 (fondo) · línea azul = planificación 2027 según parámetros.</div>
      <canvas id="chart" height="118"></canvas>
      <div class="legend"><span><i style="background:var(--ghost)"></i> Realizado 2026</span>
        <span><i style="background:var(--brand)"></i> Planificación 2027</span></div>
      <div class="alert warn" id="alertDef">⚠️ Hay semanas donde la planificación 2027 queda por <b>debajo</b> de lo realizado en 2026: revisa si es intencional.</div>
    </div>
    <div class="chartbox">
      <h3>Resumen por estamento (año completo)</h3>
      <div class="note">Cupos a abrir y atenciones esperadas según los parámetros actuales, comparado con 2026.</div>
      <div class="tablewrap"><table id="tabla"><thead><tr><th>Estamento</th><th>Citas 2026</th>
        <th>Cupos 2027</th><th>Atenciones esp.</th><th>Δ vs 2026</th></tr></thead><tbody></tbody></table></div>
    </div>
    <div class="foot">Cifras agregadas y anonimizadas. La planificación reasigna el patrón semanal 2026; es una
      línea base editable, no un pronóstico cerrado. <b>Lo realizado en 2026 no incluye la demanda que nunca
      tuvo cupo</b> (lista de espera): considérala al alza. Esta herramienta no conoce la dotación de horas
      disponible; verifica la factibilidad contra la capacidad real de cada estamento.</div>
  </div>
</div></div>

<script>
const D = __DATA__;
const NW = D.weeks;
const S = {est:"__ALL__", prest:"__ALL__", crec:0, red:0, sob:0, repo:false, metrica:"cupos"};
const $ = id => document.getElementById(id);

// poblar estamentos
const fEst = $("fEst"), fPrest = $("fPrest");
fEst.innerHTML = '<option value="__ALL__">Todos los estamentos</option>' +
  D.estamentos.map(e=>`<option value="${e}">${e}</option>`).join("");
function fillPrest(){
  let opts = '<option value="__ALL__">Todas las prestaciones</option>';
  if(S.est!=="__ALL__"){ (D.prest_by_est[S.est]||[]).forEach(p=>opts+=`<option value="${p}">${p}</option>`); }
  fPrest.innerHTML = opts; fPrest.disabled = (S.est==="__ALL__");
}
// claves de celdas que aplican al filtro
function cellsFiltradas(){
  const ks = [];
  for(const k in D.cells){
    const [e,p] = k.split("||");
    if(S.est!=="__ALL__" && e!==S.est) continue;
    if(S.prest!=="__ALL__" && p!==S.prest) continue;
    ks.push(k);
  }
  return ks;
}
// serie semanal segun parametros
function calcular(){
  const ks = cellsFiltradas();
  const real = new Array(NW).fill(0);     // 2026
  const plan = new Array(NW).fill(0);     // 2027 (cupos o atenciones)
  const demanda = new Array(NW).fill(0);  // demanda 2027
  let inasPond = 0, inasW = 0;
  const cG = 1 + S.crec/100, red = S.red/100, sob = 1 + S.sob/100;
  ks.forEach(k=>{
    const c = D.cells[k];
    const rEff = Math.max(0, c.inas*(1-red));
    const factor = S.repo ? (1/Math.max(0.5, 1-rEff)) : 1;
    for(let w=0; w<NW; w++){
      const citas26 = c.w[w];
      real[w] += citas26;
      const dem = citas26 * cG;
      demanda[w] += dem;
      const cupos = dem * factor * sob;
      const atenc = cupos * (1-rEff);
      plan[w] += (S.metrica==="cupos") ? cupos : atenc;
    }
    inasPond += c.inas*c.n; inasW += c.n;
  });
  const inasMedia = inasW ? inasPond/inasW : D.inas_global;
  return {real, plan, demanda, inasMedia, ks};
}
function fmt(x){return Math.round(x).toLocaleString("es-CL");}

let chart;
function dibujar(){
  const r = calcular();
  // KPIs: totales de año con las formulas (recomputar cupos y atenciones totales)
  let cuposAno=0, atencAno=0, real26=0, inasPond=0, inasW=0;
  const cG=1+S.crec/100, red=S.red/100, sob=1+S.sob/100;
  r.ks.forEach(k=>{const c=D.cells[k];const rEff=Math.max(0,c.inas*(1-red));
    const factor=S.repo?(1/Math.max(0.5,1-rEff)):1;
    const dem=c.n*cG; const cupos=dem*factor*sob; cuposAno+=cupos; atencAno+=cupos*(1-rEff);
    real26+=c.n; inasPond+=c.inas*c.n; inasW+=c.n;});
  const inasMedia = inasW?inasPond/inasW:D.inas_global;
  $("k2027").textContent=fmt(cuposAno);
  $("k2027l").textContent = S.metrica==="cupos" ? "Cupos a abrir en el año" : "Cupos a abrir (base)";
  $("katen").textContent=fmt(atencAno);
  $("k2026").textContent=fmt(real26);
  $("kinas").textContent=(inasMedia*100).toFixed(1).replace(".",",")+"%";
  // alerta deficit
  let def=false; for(let w=0;w<NW;w++){ if(r.real[w]>0 && r.plan[w] < r.real[w]*0.98) def=true; }
  $("alertDef").classList.toggle("show", def && S.metrica==="cupos");
  // titulo
  const t = (S.est==="__ALL__"?"Todos los estamentos":S.est) + (S.prest!=="__ALL__"?" · "+S.prest:"");
  $("chTitle").textContent = (S.metrica==="cupos"?"Cupos a abrir":"Atenciones esperadas")+" por semana — "+t;
  // grafico
  const labels = Array.from({length:NW},(_,i)=>"S"+(i+1));
  const ds = [
    {type:"bar", label:"Realizado 2026", data:r.real, backgroundColor:"rgba(199,210,224,.7)",
     borderWidth:0, order:2, barPercentage:1, categoryPercentage:.96},
    {type:"line", label:"Planificación 2027", data:r.plan.map(x=>Math.round(x)),
     borderColor:"#0b4ea2", backgroundColor:"rgba(11,78,162,.10)", fill:true, tension:.3,
     pointRadius:0, borderWidth:2.5, order:1}
  ];
  if(chart){chart.data.labels=labels;chart.data.datasets=ds;chart.update();}
  else{
    chart=new Chart($("chart"),{data:{labels,datasets:ds},options:{
      responsive:true, maintainAspectRatio:true, interaction:{mode:"index",intersect:false},
      plugins:{legend:{display:false}, tooltip:{callbacks:{
        title:it=>"Semana "+(it[0].dataIndex+1),
        label:ctx=>ctx.dataset.label+": "+fmt(ctx.parsed.y)+" cupos"}}},
      scales:{y:{beginAtZero:true,title:{display:true,text:"Cupos / semana"}},
              x:{ticks:{maxTicksLimit:27,font:{size:10}}}}}});
  }
  // tabla por estamento
  const tb=$("tabla").querySelector("tbody"); let rows="";
  const ests = (S.est==="__ALL__")?D.estamentos:[S.est];
  ests.forEach(e=>{
    let c26=0,cup=0,at=0;
    (D.prest_by_est[e]||[]).forEach(p=>{
      if(S.prest!=="__ALL__" && p!==S.prest) return;
      const c=D.cells[e+"||"+p]; if(!c)return; const rEff=Math.max(0,c.inas*(1-red));
      const factor=S.repo?(1/Math.max(0.5,1-rEff)):1; const dem=c.n*cG; const cupos=dem*factor*sob;
      c26+=c.n; cup+=cupos; at+=cupos*(1-rEff);
    });
    if(c26===0)return;
    const delta=cup-c26, pct=c26?(100*delta/c26):0;
    const cls=delta>=0?"up":"down", sg=delta>=0?"+":"";
    rows+=`<tr><td>${e}</td><td>${fmt(c26)}</td><td>${fmt(cup)}</td><td>${fmt(at)}</td>
      <td class="${cls}">${sg}${fmt(delta)} (${sg}${pct.toFixed(0)}%)</td></tr>`;
  });
  tb.innerHTML=rows;
}

// exportar CSV (semana x estamento x prestacion)
function exportarCSV(){
  const cG=1+S.crec/100, red=S.red/100, sob=1+S.sob/100;
  let out="semana;estamento;prestacion;citas_2026;demanda_2027;cupos_a_abrir;atenciones_esperadas\n";
  cellsFiltradas().forEach(k=>{
    const [e,p]=k.split("||"); const c=D.cells[k]; const rEff=Math.max(0,c.inas*(1-red));
    const factor=S.repo?(1/Math.max(0.5,1-rEff)):1;
    for(let w=0;w<NW;w++){ if(c.w[w]===0 && S.crec===0) {/*igual exportar 0*/}
      const dem=c.w[w]*cG, cupos=dem*factor*sob, at=cupos*(1-rEff);
      out+=`${w+1};${e};${p};${c.w[w]};${dem.toFixed(1)};${Math.round(cupos)};${Math.round(at)}\n`;
    }
  });
  const blob=new Blob(["\ufeff"+out],{type:"text/csv;charset=utf-8"});
  const a=document.createElement("a"); a.href=URL.createObjectURL(blob);
  a.download="cupos_planificados_2027.csv"; a.click(); URL.revokeObjectURL(a.href);
}

// listeners
fEst.onchange=e=>{S.est=e.target.value;S.prest="__ALL__";fillPrest();$("vEst").textContent="";dibujar();};
fPrest.onchange=e=>{S.prest=e.target.value;dibujar();};
$("crec").oninput=e=>{S.crec=+e.target.value;$("vCrec").textContent=(S.crec>0?"+":"")+S.crec+"%";dibujar();};
$("red").oninput=e=>{S.red=+e.target.value;$("vRed").textContent=S.red+"%";dibujar();};
$("sob").oninput=e=>{S.sob=+e.target.value;$("vSob").textContent="+"+S.sob+"%";dibujar();};
$("repo").onchange=e=>{S.repo=e.target.checked;dibujar();};
document.querySelectorAll("#metrica button").forEach(b=>b.onclick=()=>{
  document.querySelectorAll("#metrica button").forEach(x=>x.classList.remove("on"));
  b.classList.add("on"); S.metrica=b.dataset.m; dibujar();});
$("exportar").onclick=exportarCSV;
$("reset").onclick=()=>{S.est="__ALL__";S.prest="__ALL__";S.crec=0;S.red=0;S.sob=0;S.repo=false;S.metrica="cupos";
  fEst.value="__ALL__";$("crec").value=0;$("red").value=0;$("sob").value=0;$("repo").checked=false;
  $("vCrec").textContent="0%";$("vRed").textContent="0%";$("vSob").textContent="0%";
  document.querySelectorAll("#metrica button").forEach((x,i)=>x.classList.toggle("on",i===0));
  fillPrest();dibujar();};

fillPrest(); dibujar();
</script></body></html>"""


if __name__ == "__main__":
    datos = construir_datos()
    print("estamentos:", len(datos["estamentos"]), "| combos:", len(datos["cells"]),
          "| total 2026:", datos["total2026"])
    path = render(datos)
    print("Planificador escrito:", path, f"({os.path.getsize(path)//1024} KB)")

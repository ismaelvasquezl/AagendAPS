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
BANDS = ["0-4", "5-9", "10-14", "15-19", "20-39", "40-64", "65+"]


def clasif_jornada(dow, hora):
    """Clasifica la cita en jornada: normal / extensión horaria / sábado.
    CESFAM Lun-Jue 08-17, Vie 08-16; extensión Lun-Jue 17-20, Vie 16-20; Sábado 08-14."""
    try:
        dow = int(dow); hora = float(hora)
    except Exception:
        return "normal"
    if dow == 5:
        return "sab"
    if dow == 4:
        return "ext" if hora >= 16 else "normal"
    if dow <= 3:
        return "ext" if hora >= 17 else "normal"
    return "normal"  # domingo residual


def poblacion_por_banda(path="salidas/fusion_oferta_demanda.xlsx"):
    try:
        t = pd.ExcelFile(path).parse("TASAS_x1000_EDAD")
        pob = {str(r["edad_banda"]): int(r["poblacion"]) for _, r in t.iterrows()}
    except Exception:
        pob = {}
    return [pob.get(b, 0) for b in BANDS]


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
    d["edad_banda"] = d["edad_banda"].astype(str)
    d["jornada"] = [clasif_jornada(z, h) for z, h in zip(d["dow"], d["hora_n"])]
    JMAP = {"normal": 0, "ext": 1, "sab": 2}

    # inasistencia por (estamento, prestación) usando casos en tasa
    tasa = d[d["en_tasa"]].groupby(["Categoría", "Prestación"])["y_noshow"].agg(["mean", "count"])
    tasa_est = d[d["en_tasa"]].groupby("Categoría")["y_noshow"].mean()
    inas_global = float(d[d["en_tasa"]]["y_noshow"].mean())
    # inasistencia global por jornada (contexto)
    ij = d[d["en_tasa"]].groupby("jornada")["y_noshow"].mean()
    jor_inas = [round(float(ij.get(k, inas_global)), 4) for k in ["normal", "ext", "sab"]]

    cells = {}
    prest_by_est = {}
    for (est, prest), sub in d.groupby(["Categoría", "Prestación"]):
        w = np.zeros(N_WEEKS, dtype=int)
        for s, c in sub["sem"].value_counts().items():
            w[int(s) - 1] = int(c)
        if w.sum() == 0:
            continue
        if (est, prest) in tasa.index and tasa.loc[(est, prest), "count"] >= 40:
            inas = float(tasa.loc[(est, prest), "mean"])
        elif est in tasa_est.index and not np.isnan(tasa_est[est]):
            inas = float(tasa_est[est])
        else:
            inas = inas_global
        inas = max(0.0, min(0.6, inas))
        # perfil etario y de jornada del combo
        edad = [0] * len(BANDS)
        for bnd, c in sub["edad_banda"].value_counts().items():
            if bnd in BANDS:
                edad[BANDS.index(bnd)] = int(c)
        jor = [0, 0, 0]
        for jk, c in sub["jornada"].value_counts().items():
            jor[JMAP.get(jk, 0)] += int(c)
        cells[f"{est}||{prest}"] = {"w": w.tolist(), "inas": round(inas, 4),
                                    "n": int(w.sum()), "edad": edad, "jor": jor}
        prest_by_est.setdefault(est, []).append(prest)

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
        "bands": BANDS,
        "pob_edad": poblacion_por_banda(),
        "jor_inas": jor_inas,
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
.tabs{display:flex;gap:8px;margin-bottom:14px}
.tabs button{padding:10px 18px;border:1px solid var(--line);background:#fff;border-radius:10px;font-size:14px;font-weight:600;color:var(--mut);cursor:pointer}
.tabs button.on{background:var(--brand);color:#fff;border-color:var(--brand)}
.abc{display:inline-block;width:22px;height:22px;line-height:22px;text-align:center;border-radius:6px;font-weight:800;font-size:12px;color:#fff}
.abcA{background:#008a17}.abcB{background:#0b7ab8}.abcC{background:#9aa7b8}
#tablaOferta th,#tablaOferta td{text-align:center;vertical-align:middle}
#tablaOferta th:first-child,#tablaOferta td:first-child{text-align:left}
td.reco{font-size:11px;color:var(--mut);text-align:left;max-width:210px;white-space:normal;line-height:1.3}
.band-hi{color:var(--good);font-weight:700}
@media(max-width:900px){.grid{grid-template-columns:1fr}.kpis{grid-template-columns:1fr 1fr}
  #ofChartsBox>div{grid-template-columns:1fr!important}}
</style></head><body>
<div class="wrap">
<div class="head"><div class="eyebrow">Servicio de Salud Coquimbo · Herramienta de planificación</div>
<h1>Planificador de cupos 2027 — por semana, estamento y prestación</h1>
<div class="sub">CESFAM Tongoy + PSR Guanaqueros · base: demanda real 2026 · __HOY__</div></div>

<div class="tabs" id="tabs">
  <button data-v="cupos" class="on">📅 Cupos por semana</button>
  <button data-v="oferta">📋 Guía de oferta (qué prestaciones ofertar)</button>
</div>

<div class="grid">
  <div class="panel">
    <h3>Parámetros</h3>
    <div class="ctl"><label>Estamento <span class="val" id="vEst"></span></label>
      <select id="fEst"></select></div>
    <div class="ctl"><label>Prestación</label><select id="fPrest"></select></div>
    <div id="cuposCtl">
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
    </div><!-- /cuposCtl -->
    <div id="ofertaCtl" style="display:none">
      <hr style="border:none;border-top:1px solid var(--line);margin:14px 0">
      <div style="font-size:12.5px;color:var(--mut);line-height:1.5">Esta vista muestra, por estamento,
      <b>qué prestaciones ofertar</b> según lo realizado en 2026, con su grupo etario, jornada e intensidad
      por 1.000 inscritos. Usa el selector <b>Estamento</b> de arriba para ver el catálogo detallado.</div>
      <button class="btn" id="expOferta" style="width:100%;margin-top:12px">⬇️ Exportar catálogo (CSV)</button>
    </div>
  </div>

  <div class="rightcol">
  <div id="viewCupos">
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
  </div><!-- /viewCupos -->

  <div id="viewOferta" style="display:none">
    <div class="kpis">
      <div class="kpi"><div class="v" id="oCitas">–</div><div class="l">Citas 2026 (referencia)</div></div>
      <div class="kpi g"><div class="v" id="oNprest">–</div><div class="l">Prestaciones distintas</div></div>
      <div class="kpi"><div class="v" id="oEdad" style="font-size:20px">–</div><div class="l">Tramo etario principal</div></div>
      <div class="kpi w"><div class="v" id="oJor" style="font-size:20px">–</div><div class="l">Jornada principal</div></div>
    </div>
    <div class="chartbox">
      <h3 id="oTitle">Catálogo de prestaciones — qué ofertar</h3>
      <div class="note" id="oNote"></div>
      <div class="tablewrap" style="max-height:440px"><table id="tablaOferta"><thead></thead><tbody></tbody></table></div>
    </div>
    <div class="chartbox" id="ofChartsBox">
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:18px">
        <div><h3>Demanda por tramo etario</h3>
          <div class="note">Citas 2026 por edad. En <b style="color:#008a17">verde</b>, los grupos prioritarios del modelo MAIS (0-4 y 65+).</div>
          <canvas id="chEdad" height="150"></canvas></div>
        <div><h3>Distribución por jornada</h3>
          <div class="note">Dónde se concentra la demanda. La inasistencia es mayor en extensión y sábado.</div>
          <canvas id="chJor" height="150"></canvas></div>
      </div>
      <div class="alert show" id="oPercap" style="background:#eef4fb;border:1px solid #cfe0f1;color:#16243a;margin-top:14px"></div>
    </div>
    <div class="foot">El catálogo ordena las prestaciones por volumen 2026 y las clasifica <b>A/B/C</b> (Pareto) para
      distinguir la <b>oferta base</b> de la ocasional. El grupo etario y la jornada provienen del uso real 2026.
      La <b>intensidad por 1.000 inscritos</b> (per cápita) ayuda a priorizar según el peso de cada grupo en la
      población. Es una guía de apoyo, no una obligación: contrástala con el criterio clínico y la dotación real.</div>
  </div><!-- /viewOferta -->
  </div><!-- /rightcol -->
</div></div>

<script>
const D = __DATA__;
const NW = D.weeks;
const S = {est:"__ALL__", prest:"__ALL__", crec:0, red:0, sob:0, repo:false, metrica:"cupos", view:"cupos"};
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

// ====================  GUÍA DE OFERTA  ====================
const JLAB=["Normal","Extensión","Sábado"];
let chEdad, chJor;
function ofertaEsts(){ return S.est==="__ALL__"?D.estamentos:[S.est]; }
function sum(a){ return a.reduce((x,y)=>x+y,0); }
function aggEdad(ests){ const e=D.bands.map(()=>0);
  ests.forEach(es=>(D.prest_by_est[es]||[]).forEach(p=>{const c=D.cells[es+"||"+p]; if(c)c.edad.forEach((v,i)=>e[i]+=v);})); return e; }
function aggJor(ests){ const j=[0,0,0];
  ests.forEach(es=>(D.prest_by_est[es]||[]).forEach(p=>{const c=D.cells[es+"||"+p]; if(c)c.jor.forEach((v,i)=>j[i]+=v);})); return j; }
function argmax(a){ let m=0; for(let i=1;i<a.length;i++) if(a[i]>a[m]) m=i; return m; }
function claseABC(pcCum){ return pcCum<=80?"A":pcCum<=95?"B":"C"; }
function reco(clase, inas, banda, jorIdx){
  const t=[clase==="A"?"Oferta base":clase==="B"?"Oferta frecuente":"Ocasional"];
  if(inas>=0.20) t.push("reforzar recordatorios");
  if(banda==="65+"||banda==="0-4") t.push("prioridad MAIS");
  if(jorIdx!==0) t.push("revisar jornada");
  return t.join(" · ");
}
function setView(v){
  S.view=v;
  $("viewCupos").style.display=(v==="cupos")?"":"none";
  $("viewOferta").style.display=(v==="oferta")?"":"none";
  $("cuposCtl").style.display=(v==="cupos")?"":"none";
  $("ofertaCtl").style.display=(v==="oferta")?"":"none";
  document.querySelectorAll("#tabs button").forEach(b=>b.classList.toggle("on",b.dataset.v===v));
  if(v==="oferta"){ fillPrest(); renderOferta(); } else dibujar();
}
function renderOferta(){
  const ests=ofertaEsts();
  const edad=aggEdad(ests), jor=aggJor(ests), edSum=sum(edad)||1;
  const totCitas=ests.reduce((s,es)=>s+(D.prest_by_est[es]||[]).reduce((a,p)=>a+((D.cells[es+"||"+p]||{}).n||0),0),0);
  const nprest=ests.reduce((s,es)=>s+(D.prest_by_est[es]||[]).length,0);
  const bi=argmax(edad), ji=argmax(jor);
  $("oCitas").textContent=fmt(totCitas);
  $("oNprest").textContent=nprest;
  $("oEdad").textContent=totCitas?`${D.bands[bi]} (${Math.round(100*edad[bi]/edSum)}%)`:"–";
  $("oJor").textContent=JLAB[ji];
  const th=$("tablaOferta").querySelector("thead"), tb=$("tablaOferta").querySelector("tbody");
  if(S.est==="__ALL__"){
    th.innerHTML="<tr><th>Estamento</th><th>Citas 2026</th><th>Prestaciones</th><th>Prestación líder</th><th>Tramo etario</th><th>Jornada</th></tr>";
    let rows="";
    D.estamentos.forEach(es=>{
      const ps=D.prest_by_est[es]||[]; const cit=ps.reduce((a,p)=>a+((D.cells[es+"||"+p]||{}).n||0),0);
      const ed=aggEdad([es]), jo=aggJor([es]);
      rows+=`<tr><td>${es}</td><td>${fmt(cit)}</td><td>${ps.length}</td>`+
        `<td style="text-align:left">${ps[0]||"–"}</td><td>${D.bands[argmax(ed)]}</td><td>${JLAB[argmax(jo)]}</td></tr>`;
    });
    tb.innerHTML=rows;
    $("oTitle").textContent="Resumen de oferta por estamento";
    $("oNote").innerHTML="Vista general. <b>Selecciona un estamento</b> (arriba, a la izquierda) para ver su catálogo con clasificación A/B/C y recomendaciones.";
  } else {
    th.innerHTML="<tr><th>Prestación</th><th>Cupos 2026</th><th>% estam.</th><th>Clase</th><th>Grupo etario principal</th><th>Jornada principal</th><th>Inasist.</th><th>Recomendación</th></tr>";
    const ps=(D.prest_by_est[S.est]||[]).map(p=>({p,c:D.cells[S.est+"||"+p]})).filter(x=>x.c);
    const tot=ps.reduce((a,x)=>a+x.c.n,0)||1; ps.sort((a,b)=>b.c.n-a.c.n);
    let cum=0, rows="";
    ps.forEach(({p,c})=>{
      cum+=c.n; const clase=claseABC(100*cum/tot);
      const es2=sum(c.edad)||1, b=argmax(c.edad), bpct=Math.round(100*c.edad[b]/es2);
      const js2=sum(c.jor)||1, j=argmax(c.jor), jpct=Math.round(100*c.jor[j]/js2);
      const banda=D.bands[b], prio=(banda==="65+"||banda==="0-4");
      rows+=`<tr><td style="text-align:left">${p}</td><td>${fmt(c.n)}</td><td>${Math.round(100*c.n/tot)}%</td>`+
        `<td><span class="abc abc${clase}">${clase}</span></td>`+
        `<td class="${prio?'band-hi':''}" style="text-align:left">${banda} (${bpct}%)</td>`+
        `<td>${JLAB[j]} (${jpct}%)</td><td>${(c.inas*100).toFixed(1).replace(".",",")}%</td>`+
        `<td class="reco">${reco(clase,c.inas,banda,j)}</td></tr>`;
    });
    tb.innerHTML=rows;
    $("oTitle").textContent="Catálogo de prestaciones — "+S.est;
    $("oNote").innerHTML="Ordenadas por volumen 2026. <b>Clase A</b> = oferta base (hasta 80% del volumen) · <b>B</b> = frecuente · <b>C</b> = ocasional.";
  }
  // per cápita (intensidad por 1.000 inscritos)
  const tasas=D.bands.map((b,i)=> D.pob_edad[i]? edad[i]/D.pob_edad[i]*1000 : 0);
  const top=[...tasas.keys()].sort((a,b)=>tasas[b]-tasas[a]).slice(0,3);
  $("oPercap").innerHTML="📊 <b>Intensidad de uso por 1.000 inscritos</b> (per cápita): "+
    top.map(i=>`${D.bands[i]} = <b>${fmt(tasas[i])}</b>`).join(" · ")+
    ". Indica el peso real de cada grupo en la población; útil para priorizar qué ofertar.";
  drawEdad(edad); drawJor(jor);
}
function drawEdad(edad){
  const cols=D.bands.map(b=>(b==="0-4"||b==="65+")?"#008a17":"#0b4ea2");
  if(chEdad){chEdad.data.labels=D.bands;chEdad.data.datasets[0].data=edad;chEdad.data.datasets[0].backgroundColor=cols;chEdad.update();}
  else chEdad=new Chart($("chEdad"),{type:"bar",data:{labels:D.bands,datasets:[{data:edad,backgroundColor:cols}]},
    options:{plugins:{legend:{display:false},tooltip:{callbacks:{label:c=>fmt(c.parsed.y)+" citas"}}},
      scales:{y:{beginAtZero:true,title:{display:true,text:"Citas 2026"}}}}});
}
function drawJor(jor){
  if(chJor){chJor.data.datasets[0].data=jor;chJor.update();}
  else chJor=new Chart($("chJor"),{type:"bar",data:{labels:JLAB,datasets:[{data:jor,backgroundColor:["#0b4ea2","#f2a600","#ec4647"]}]},
    options:{plugins:{legend:{display:false},tooltip:{callbacks:{label:c=>fmt(c.parsed.y)+" citas"}}},
      scales:{y:{beginAtZero:true,title:{display:true,text:"Citas 2026"}}}}});
}
function exportarOferta(){
  let out="estamento;prestacion;cupos_2026;pct_estamento;clase_abc;grupo_etario;pct_grupo;jornada;pct_jornada;inasistencia_pct;recomendacion\n";
  ofertaEsts().forEach(es=>{
    const ps=(D.prest_by_est[es]||[]).map(p=>({p,c:D.cells[es+"||"+p]})).filter(x=>x.c);
    const tot=ps.reduce((a,x)=>a+x.c.n,0)||1; ps.sort((a,b)=>b.c.n-a.c.n); let cum=0;
    ps.forEach(({p,c})=>{cum+=c.n; const clase=claseABC(100*cum/tot);
      const es2=sum(c.edad)||1,b=argmax(c.edad), js2=sum(c.jor)||1,j=argmax(c.jor), banda=D.bands[b];
      out+=`${es};${p};${c.n};${Math.round(100*c.n/tot)};${clase};${banda};${Math.round(100*c.edad[b]/es2)};${JLAB[j]};${Math.round(100*c.jor[j]/js2)};${(c.inas*100).toFixed(1)};${reco(clase,c.inas,banda,j)}\n`;
    });
  });
  const blob=new Blob(["\ufeff"+out],{type:"text/csv;charset=utf-8"});
  const a=document.createElement("a"); a.href=URL.createObjectURL(blob);
  a.download="catalogo_oferta_2027.csv"; a.click(); URL.revokeObjectURL(a.href);
}

// listeners
document.querySelectorAll("#tabs button").forEach(b=>b.onclick=()=>setView(b.dataset.v));
$("expOferta").onclick=exportarOferta;
fEst.onchange=e=>{S.est=e.target.value;S.prest="__ALL__";fillPrest();$("vEst").textContent="";
  if(S.view==="oferta") renderOferta(); else dibujar();};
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

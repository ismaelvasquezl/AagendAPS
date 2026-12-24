# -*- coding: utf-8 -*-
# =====================================================================================
#  INFORME EJECUTIVO + GLOSARIO  —  AagendAPS (CESFAM Tongoy / PSR Guanaqueros)
#
#  Genera un HTML imprimible (a PDF desde el navegador) con:
#   - Resumen ejecutivo y hallazgos clave.
#   - Descripción de CADA resultado: qué mide (técnico) + ANALOGÍA simple + nuestro
#     resultado + qué hacer con él.
#   - Glosario de términos estadísticos (definición técnica + analogía).
#   - Metodología y límites honestos.
#
#  Usa SOLO cifras AGREGADAS (sin RUN ni nombres): es seguro versionar/compartir.
#  Lee las salidas de fusionar.py y proyeccion_2027.py.
#
#  Uso:  python3 informe.py --salidas salidas --out salidas/informe_ejecutivo.html
# =====================================================================================

import os, argparse, base64, mimetypes, datetime as dt
import pandas as pd

MARCA = {
    "servicio": "Servicio de Salud Coquimbo",
    "establecimientos": "CESFAM Tongoy + Posta de Salud Rural Guanaqueros",
    "color": "#0b4ea2", "color2": "#00857a", "sigla": "✚",
}


def _oscurecer(hexc, f=0.72):
    h = hexc.lstrip("#"); r, g, b = (int(h[i:i+2], 16) for i in (0, 2, 4))
    return "#%02x%02x%02x" % (int(r*f), int(g*f), int(b*f))


def _logo_html(path, sigla):
    if path and os.path.isfile(path):
        mt = mimetypes.guess_type(path)[0] or "image/png"
        b64 = base64.b64encode(open(path, "rb").read()).decode()
        return f'<img class="logo-img" src="data:{mt};base64,{b64}" alt="logo institucional">'
    return f'<div class="logo-mono">{sigla}</div>'


def esn(x):
    try: return f"{int(round(float(x))):,}".replace(",", ".")
    except (TypeError, ValueError): return "–"

def esp(x, d=1):
    try: return f"{float(x):.{d}f}".replace(".", ",") + "%"
    except (TypeError, ValueError): return "–"


def agregados(salidas: str) -> dict:
    fus = pd.ExcelFile(os.path.join(salidas, "fusion_oferta_demanda.xlsx"))
    f = fus.parse("FUSION_PROFESIONAL")
    for c in ["of_Total","of_Asistidas","of_No_Asistidas","of_Citadas","of_Bloqueadas",
              "of_Libres","dem_resueltas","dem_no_show","dem_citas_registradas"]:
        f[c] = pd.to_numeric(f.get(c), errors="coerce").fillna(0)

    total = f["of_Total"].sum(); bloq = f["of_Bloqueadas"].sum()
    asi = f["of_Asistidas"].sum(); noa = f["of_No_Asistidas"].sum()
    cit = f["of_Citadas"].sum(); lib = f["of_Libres"].sum()
    res = f["dem_resueltas"].sum(); ns = f["dem_no_show"].sum()
    citas = f["dem_citas_registradas"].sum()

    # inasistencia por categoría (demanda)
    g = f.groupby("CATEGORIA").agg(res=("dem_resueltas","sum"), ns=("dem_no_show","sum"))
    g = g[g["res"] >= 100]
    g["inas"] = 100 * g["ns"] / g["res"]
    g = g.sort_values("inas", ascending=False)
    top_inas = [(i, g.loc[i, "inas"]) for i in g.head(3).index]
    bot_inas = [(i, g.loc[i, "inas"]) for i in g.tail(3).index][::-1]

    d = {
        "n_prof": int(f["RUN"].nunique()),
        "total_cupos": total, "pct_bloq": 100*bloq/total if total else 0,
        "pct_ocup": 100*(asi+noa+cit)/(total-bloq) if (total-bloq) else 0,
        "pct_libres": 100*lib/(total-bloq) if (total-bloq) else 0,
        "comp": {"Asistidas": asi, "No Asistidas": noa, "Citadas": cit,
                 "Bloqueadas": bloq, "Libres": lib},
        "citas": citas, "res": res, "ns": ns,
        "inas_real": 100*ns/res if res else 0,
        "top_inas": top_inas, "bot_inas": bot_inas,
    }

    # tasas por edad
    if "TASAS_x1000_EDAD" in fus.sheet_names:
        t = fus.parse("TASAS_x1000_EDAD").set_index("edad_banda")["citas_x1000"]
        d["tasa_65"] = t.get("65+"); d["tasa_04"] = t.get("0-4")
        d["tasa_2039"] = t.get("20-39")

    # proyección 2027
    pro_path = os.path.join(salidas, "proyeccion_demanda_2027.xlsx")
    if os.path.isfile(pro_path):
        xp = pd.ExcelFile(pro_path)
        pm = xp.parse("PROY_MENSUAL")
        d["p_total"] = pm["citas_proy"].sum()
        d["p_atend"] = pm["atendidas_esperadas"].sum()
        d["p_ns"] = pm["no_show_esperado"].sum()
        esc = xp.parse("ESCENARIOS")
        rec = esc[esc["concepto"].str.contains("recuperada", case=False, na=False)]
        d["recuperables"] = pd.to_numeric(rec["valor"], errors="coerce").dropna()
        d["recuperables"] = int(d["recuperables"].iloc[0]) if len(d["recuperables"]) else None
        d["mes_peak"] = pm.loc[pm["citas_proy"].idxmax(), "mes"]
        d["mes_bajo"] = pm.loc[pm["citas_proy"].idxmin(), "mes"]

    # métricas del modelo
    val_path = os.path.join(salidas, "cupos", "validaciones_resumen.csv")
    if os.path.isfile(val_path):
        v = pd.read_csv(val_path)
        def auc(valida):
            r = v[(v["validacion"].str.startswith(valida)) & (v["modelo"] == "HistGBM")]
            return r["AUC_ROC"].iloc[0] if len(r) else "–"
        d["auc_kfold"] = auc("1."); d["auc_wf"] = auc("2."); d["auc_seg"] = auc("3.")
        perm = v[v["validacion"].str.startswith("4.")]
        d["auc_base"] = perm["AUC_PR"].iloc[0].replace("base=", "") if len(perm) else "–"
        d["pval"] = perm["F1@.5"].iloc[0].replace("p_azar=", "") if len(perm) else "–"
    return d


def tarjeta_resultado(titulo, mide, analogia, resultado, accion):
    return f"""
    <div class="res">
      <h3>{titulo}</h3>
      <div class="grid4">
        <div><span class="lbl">¿Qué mide?</span><p>{mide}</p></div>
        <div><span class="lbl">Analogía</span><p class="ana">{analogia}</p></div>
        <div><span class="lbl">Nuestro resultado</span><p class="rp">{resultado}</p></div>
        <div><span class="lbl">Qué hacer</span><p>{accion}</p></div>
      </div>
    </div>"""


def glos(term, tecnico, analogia):
    return f"""<div class="gloss"><dt>{term}</dt>
      <dd><span class="lbl">Definición</span> {tecnico}<br>
      <span class="lbl">Analogía</span> <span class="ana">{analogia}</span></dd></div>"""


def construir_html(d: dict) -> str:
    hoy = dt.date.today().strftime("%d-%m-%Y")
    comp = d["comp"]; tot_comp = sum(comp.values())
    comp_bars = "".join(
        f'<div class="bar"><span>{k}</span><div class="track"><div style="width:{100*v/tot_comp:.0f}%"></div></div>'
        f'<b>{esn(v)} ({esp(100*v/tot_comp)})</b></div>' for k, v in comp.items())

    top = "; ".join(f"{c} ({esp(x)})" for c, x in d.get("top_inas", []))
    bot = "; ".join(f"{c} ({esp(x)})" for c, x in d.get("bot_inas", []))

    resultados = "".join([
        tarjeta_resultado(
            "% Ocupación de la agenda",
            "Qué parte de los cupos realmente disponibles (quitando los bloqueados) se usó "
            "o se comprometió con pacientes.",
            "Es como un <b>hotel</b>: de las piezas que sí se podían arrendar, cuántas se "
            "ocuparon. Un hotel con 65% de ocupación tiene aún piezas vacías que podría llenar.",
            f"<b>{esp(d['pct_ocup'])}</b> de ocupación global. Un <b>{esp(d['pct_bloq'])}</b> "
            f"de los cupos está bloqueado y un <b>{esp(d['pct_libres'])}</b> quedó libre.",
            "Revisar agendas con mucho bloqueo o muchos cupos libres: ahí hay capacidad "
            "que no está llegando a los pacientes."),
        tarjeta_resultado(
            "Inasistencia real (no-show)",
            "De las citas que ya tuvieron desenlace (el paciente vino o no), qué porcentaje "
            "el paciente NO se presentó.",
            "Como una <b>reserva de restaurante</b> que no llega: la mesa se preparó, pero "
            "nadie se sentó. Ese cupo se perdió y otro paciente pudo haberlo usado.",
            f"<b>{esp(d['inas_real'])}</b> de inasistencia global ({esn(d['ns'])} ausencias de "
            f"{esn(d['res'])} citas resueltas). Más alta en {top}; más baja en {bot}.",
            "Priorizar recordatorios y reconfirmación en los estamentos de mayor inasistencia."),
        tarjeta_resultado(
            "Modelo predictivo de inasistencia",
            "Un <b>modelo predictivo</b> es una receta que aprende de los datos del pasado (quién "
            "asistió y quién no) para estimar, en cada cita nueva, la probabilidad de que el paciente "
            "no asista. No hay que saber matemáticas para usarlo: entrega un % de riesgo por cita.",
            "Como el <b>pronóstico del tiempo</b>: no asegura que lloverá, pero dice "
            "\"80% de probabilidad\", y uno decide si llevar paraguas (reconfirmar el cupo).",
            f"Capacidad de distinguir quién faltará: <b>AUC {str(d.get('auc_kfold','–')).split('±')[0]}</b> "
            f"(0,5 sería azar; 1,0 perfecto). Supera a una regla simple (AUC {d.get('auc_base','–')}) "
            f"y no es casualidad (p={d.get('pval','–')}). El principal predictor es el tiempo de espera.",
            "Usar la probabilidad para reconfirmar o sobre-agendar (overbooking) los cupos "
            "de mayor riesgo, sin castigar al paciente."),
        tarjeta_resultado(
            "Proyección de demanda 2027",
            "Estimación de cuántas citas se agendarán en 2027, repartidas por mes, "
            "reusando el patrón real de 2026 sobre el calendario 2027.",
            "Como estimar las <b>ventas del próximo año</b> mirando las del año pasado y "
            "ajustando por los días hábiles y feriados que tendrá el año nuevo.",
            f"<b>{esn(d.get('p_total'))}</b> citas proyectadas; <b>{esn(d.get('p_atend'))}</b> "
            f"atenciones esperadas y <b>{esn(d.get('p_ns'))}</b> inasistencias. Mes más alto: "
            f"{d.get('mes_peak','–')}; más bajo: {d.get('mes_bajo','–')}.",
            "Planificar dotación y campañas por mes. Con recordatorios se podrían recuperar "
            f"~<b>{esn(d.get('recuperables'))}</b> atenciones al año."),
        tarjeta_resultado(
            "Tasa de uso por 1.000 inscritos",
            "Cuántas citas genera cada grupo de edad por cada 1.000 personas inscritas, "
            "usando la población per cápita como denominador.",
            "Como medir <b>litros por persona</b> en vez de litros totales: permite comparar "
            "grupos de distinto tamaño de forma justa.",
            f"Mayor intensidad de uso en <b>65+</b> ({esn(d.get('tasa_65'))}/1.000) y "
            f"<b>0-4</b> ({esn(d.get('tasa_04'))}/1.000): adultos mayores y primera infancia.",
            "Dimensionar la oferta de crónicos (65+) e infantil, coherente con el modelo MAIS."),
    ])

    glosario = "".join([
        glos("Promedio (media)", "Suma de los valores dividida por su cantidad.",
             "El \"typical\": si 5 agendas tienen 10, 20, 30, 40 y 50 cupos, el promedio es 30."),
        glos("Mediana (P50)", "El valor del medio: la mitad de los casos está por debajo y la mitad por encima.",
             "Si ordenas a los pacientes por días de espera, la mediana es el que queda justo al medio de la fila."),
        glos("Percentil 90 (P90)", "El valor bajo el cual queda el 90% de los casos.",
             "El P90 de espera es \"casi el peor caso habitual\": solo 1 de cada 10 esperó más que eso."),
        glos("Porcentaje / proporción", "Parte de un total expresada sobre 100.",
             "De cada 100 citas, cuántas fueron inasistencia."),
        glos("Tasa por 1.000", "Eventos por cada 1.000 personas de la población.",
             "Permite comparar centros o grupos de distinto tamaño, como \"goles por partido\" en vez de goles totales."),
        glos("Intervalo de confianza 95% (IC95%)", "Rango en el que, con 95% de confianza, está el valor real.",
             "Como el margen de error de una encuesta: \"15% ± 1 punto\". No es un número exacto, es un rango creíble."),
        glos("Bootstrap", "Técnica que remuestrea los datos muchas veces para estimar la incertidumbre (el IC).",
             "Como repetir la encuesta mil veces con los mismos encuestados para ver cuánto baila el resultado."),
        glos("AUC-ROC", "Probabilidad de que el modelo le dé mayor riesgo a quien falta que a quien asiste. 0,5=azar; 1,0=perfecto.",
             "Si tomas al azar un ausente y un asistente, ¿cuántas veces el modelo acierta quién es quién? 0,82 = 82%."),
        glos("AUC-PR", "Rendimiento del modelo enfocado en detectar el evento poco frecuente (la inasistencia).",
             "Como un detector de metales: importa cuántas alarmas eran de verdad oro, no solo cuántas veces sonó."),
        glos("Brier / LogLoss", "Miden qué tan bien calibradas y acertadas son las probabilidades (más bajo = mejor).",
             "No basta decir \"80%\": si dices 80% debe cumplirse ~80% de las veces. Esto lo califica."),
        glos("Calibración", "Qué tan cerca están las probabilidades predichas de la realidad observada.",
             "Si el pronóstico dice 30% de lluvia, debería llover ~3 de cada 10 de esos días."),
        glos("Validación cruzada (k-fold)", "Se parte la data en k trozos, se entrena en unos y se prueba en otros, rotando.",
             "Como estudiar con unas preguntas y rendir con otras distintas, varias veces, para no \"memorizar\"."),
        glos("Walk-forward (validación temporal)", "Entrenar con el pasado y probar con el futuro, imitando el uso real.",
             "Predecir octubre-diciembre habiendo visto solo enero-septiembre: como se usará de verdad."),
        glos("Test de permutación / p-valor", "Compara el modelo contra resultados al azar; el p-valor es la probabilidad de que lo observado sea casualidad.",
             "Si barajas las respuestas 200 veces y el modelo real casi nunca es superado, no fue suerte (p pequeño)."),
        glos("Línea base (baseline)", "Un método simple de referencia para saber si el modelo aporta.",
             "El \"ranking de la casa\": si tu modelo no le gana a una regla obvia, no vale la pena."),
        glos("Lead time (tiempo de espera)", "Días entre que se agenda la cita y la fecha de atención.",
             "Mientras más lejos la cita, más fácil olvidarla: como una invitación para dentro de dos meses."),
        glos("Overbooking (sobre-agenda)", "Agendar algo más de la capacidad, anticipando que algunos faltarán.",
             "Como las aerolíneas: venden un par de asientos extra porque saben que algunos no se presentan."),
        glos("Estacionalidad", "Patrones que se repiten por época del año o día de la semana.",
             "Como el helado: se vende más en verano. La agenda también tiene sus meses y días peak."),
        glos("MAE / RMSE / WAPE", "Miden el error del pronóstico de demanda (más bajo = mejor).",
             "Qué tan lejos quedó la predicción de lo que de verdad pasó, en promedio."),
        glos("Dígito verificador (módulo 11)", "Cálculo que valida que un RUN esté bien formado.",
             "El último dígito del RUN es un \"candado\": si no calza, el RUN probablemente tiene un error de tipeo."),
    ])

    return TEMPLATE.replace("{{FECHA}}", hoy)\
        .replace("{{N_PROF}}", esn(d["n_prof"]))\
        .replace("{{TOTAL_CUPOS}}", esn(d["total_cupos"]))\
        .replace("{{PCT_OCUP}}", esp(d["pct_ocup"]))\
        .replace("{{INAS_REAL}}", esp(d["inas_real"]))\
        .replace("{{CITAS}}", esn(d["citas"]))\
        .replace("{{P_TOTAL}}", esn(d.get("p_total")))\
        .replace("{{P_NS}}", esn(d.get("p_ns")))\
        .replace("{{RECUP}}", esn(d.get("recuperables")))\
        .replace("{{AUC}}", str(d.get("auc_kfold", "–")).split("±")[0])\
        .replace("{{COMP_BARS}}", comp_bars)\
        .replace("{{RESULTADOS}}", resultados)\
        .replace("{{GLOSARIO}}", glosario)


TEMPLATE = r"""<!DOCTYPE html>
<html lang="es"><head><meta charset="UTF-8">
<title>Informe Ejecutivo · Gestión de Agendas APS</title>
<style>
:root{--head:{{BRAND}};--brand2:{{BRAND2}};--accent:{{BRAND}};--txt:#191919;--mut:#5b6775;--pos:#1b9e77;--neg:#d64550;--warn:#e0a500;--line:#e2e8f0;}
*{box-sizing:border-box}
body{font-family:system-ui,'Segoe UI',-apple-system,Roboto,sans-serif;color:var(--txt);line-height:1.55;margin:0;background:#f4f6f9}
.page{max-width:900px;margin:0 auto;background:#fff;padding:40px 48px;box-shadow:0 1px 6px rgba(0,0,0,.08);border-top:5px solid var(--brand2)}
.masthead{display:flex;align-items:center;gap:14px;margin-bottom:12px}
.masthead .eyebrow{font-size:10.5px;letter-spacing:.7px;text-transform:uppercase;color:var(--head);font-weight:700;margin-bottom:5px}
.logo-img{height:48px;width:auto;object-fit:contain}
.logo-mono{height:48px;width:48px;border-radius:9px;background:var(--head);color:#fff;display:flex;align-items:center;justify-content:center;font-size:25px;font-weight:700}
h1{font-size:25px;color:var(--head);margin:0 0 2px}
h2{font-size:18px;color:var(--head);border-left:5px solid var(--accent);padding-left:10px;margin:34px 0 14px}
h3{font-size:15px;color:var(--head);margin:0 0 10px}
.sub{color:var(--mut);font-size:13px;margin-bottom:18px}
.tag{display:inline-block;background:#eef4fa;color:var(--accent);font-size:11px;font-weight:600;padding:2px 9px;border-radius:10px;margin-bottom:14px}
.exec{background:#f7fafc;border:1px solid var(--line);border-radius:10px;padding:18px 20px;margin:10px 0 6px}
.kpis{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin:16px 0}
.kpi{background:#fff;border:1px solid var(--line);border-radius:9px;padding:12px}
.kpi .v{font-size:21px;font-weight:720;color:var(--head)}
.kpi .l{font-size:10.5px;color:var(--mut);text-transform:uppercase;letter-spacing:.3px}
ul.key{margin:8px 0 0;padding-left:0;list-style:none}
ul.key li{padding:6px 0 6px 26px;position:relative;border-bottom:1px dashed var(--line)}
ul.key li:before{content:"▸";position:absolute;left:6px;color:var(--accent);font-weight:700}
.res{border:1px solid var(--line);border-radius:10px;padding:16px 18px;margin:14px 0;break-inside:avoid}
.grid4{display:grid;grid-template-columns:1fr 1fr;gap:10px 22px}
.grid4 p{margin:2px 0 0;font-size:13px}
.lbl{font-size:10.5px;color:var(--mut);text-transform:uppercase;letter-spacing:.4px;font-weight:700}
.ana{color:#4a3a00}
p.ana{background:#fff8e1;border-radius:6px;padding:6px 9px}
p.rp{background:#eef7f2;border-radius:6px;padding:6px 9px;font-weight:600}
.bar{display:grid;grid-template-columns:120px 1fr 150px;align-items:center;gap:10px;margin:5px 0;font-size:12.5px}
.bar .track{background:#eef2f6;border-radius:5px;height:14px;overflow:hidden}
.bar .track div{background:var(--accent);height:100%}
.gloss{break-inside:avoid;border-bottom:1px solid var(--line);padding:9px 0}
dt{font-weight:700;color:var(--head);font-size:14px}
dd{margin:3px 0 0;font-size:13px}
.note{background:#fff6e5;border:1px solid #f0d58a;color:#7a5b00;font-size:12.5px;padding:10px 14px;border-radius:8px;margin:14px 0}
.foot{margin-top:28px;border-top:1px solid var(--line);padding-top:12px;color:var(--mut);font-size:11px}
@media print{body{background:#fff}.page{box-shadow:none;max-width:none;padding:0 6mm}h2{break-after:avoid}@page{margin:14mm}}
</style></head>
<body><div class="page">
<div class="masthead">{{LOGO}}<div><div class="eyebrow">{{SERVICIO}} · Atención Primaria</div><div class="tag">INFORME EJECUTIVO · USO INTERNO</div></div></div>
<h1>Gestión de Agendas en Atención Primaria</h1>
<div class="sub">{{ESTABLECIMIENTOS}} · Oferta, demanda e inasistencia · Emitido {{FECHA}}</div>

<div class="exec">
<h3>Resumen ejecutivo</h3>
<p>Se integraron tres fuentes de datos —la <b>oferta</b> de horas, la <b>demanda</b> real de
citas y la <b>población</b> inscrita (per cápita)— en un solo tablero y modelo para apoyar la
planificación de las agendas. El análisis cubre {{N_PROF}} profesionales y permite ver, por
centro y por estamento, cuánta agenda se ocupa, cuánta se pierde por inasistencia y cuánta
demanda se espera en 2027.</p>
<ul class="key">
<li>La agenda disponible se ocupa en un <b>{{PCT_OCUP}}</b>: hay capacidad que todavía no llega al paciente.</li>
<li>La inasistencia real (el paciente no llega) es de <b>{{INAS_REAL}}</b> sobre las citas con desenlace.</li>
<li>Un modelo predictivo anticipa qué citas tienen alto riesgo de inasistencia (calidad buena, AUC {{AUC}}).</li>
<li>Para 2027 se proyectan <b>{{P_TOTAL}}</b> citas; con recordatorios se podrían <b>recuperar ~{{RECUP}}</b> atenciones hoy perdidas.</li>
</ul>
</div>

<div class="kpis">
<div class="kpi"><div class="v">{{N_PROF}}</div><div class="l">Profesionales</div></div>
<div class="kpi"><div class="v">{{TOTAL_CUPOS}}</div><div class="l">Cupos disponibles</div></div>
<div class="kpi"><div class="v">{{PCT_OCUP}}</div><div class="l">% Ocupación</div></div>
<div class="kpi"><div class="v">{{INAS_REAL}}</div><div class="l">Inasistencia real</div></div>
<div class="kpi"><div class="v">{{CITAS}}</div><div class="l">Citas registradas</div></div>
</div>

<h2>Cómo leer cada resultado</h2>
<p class="sub">Cada indicador explicado en lenguaje técnico y con una analogía simple, para que cualquier integrante del equipo lo interprete.</p>
{{RESULTADOS}}

<h2>Composición de la agenda (oferta)</h2>
<p class="sub">En qué estado quedaron los cupos del reporte de horas.</p>
{{COMP_BARS}}

<h2>Glosario de términos estadísticos</h2>
<p class="sub">Definición técnica + analogía para lectura rápida.</p>
<dl>{{GLOSARIO}}</dl>

<h2>Metodología y límites honestos</h2>
<ul class="key">
<li><b>Oferta</b>: reporte "Hora Profesional v/s Pacientes Atendidos" (cupos disponibles, bloqueados, libres).</li>
<li><b>Demanda</b>: "Listado de cupos agendados" (citas registradas y su desenlace). Son citas registradas, <b>no</b> la demanda insatisfecha ni la lista de espera.</li>
<li><b>Inasistencia</b>: se calcula solo sobre citas con desenlace (asistió / no se presentó); los cupos sin cierre no entran en la tasa.</li>
<li><b>Proyección 2027</b>: línea base que reasigna el patrón real 2026 al calendario 2027 (feriados incluidos). No asume crecimiento salvo que se le indique una meta.</li>
<li><b>Per cápita</b>: a nivel establecimiento (incluye el sector Guanaqueros); no existe per cápita propio de Guanaqueros.</li>
<li>Las diferencias entre oferta y demanda se auditan, no se fuerzan a cuadrar: provienen de extractos distintos.</li>
</ul>

<div class="note">⚠️ <b>Confidencialidad.</b> Este informe usa solo cifras agregadas. Las bases de origen contienen RUN y nombres (Ley 19.628 y Ley 20.584): manéjelas con reserva y anonimice antes de compartir resultados individualizados.</div>

<div class="foot">Proyecto integrado AagendAPS · Generado automáticamente desde los datos del periodo cargado · {{FECHA}}</div>
</div></body></html>
"""


def main():
    ap = argparse.ArgumentParser(description="Genera el informe ejecutivo + glosario (HTML).")
    ap.add_argument("--salidas", default="salidas")
    ap.add_argument("--out", default=None)
    ap.add_argument("--logo", default=None, help="Ruta a un logo (png/jpg/svg) para la cabecera.")
    ap.add_argument("--marca-servicio", default=MARCA["servicio"])
    ap.add_argument("--marca-establecimientos", default=MARCA["establecimientos"])
    ap.add_argument("--marca-color", default=MARCA["color"])
    ap.add_argument("--marca-color2", default=MARCA["color2"])
    a = ap.parse_args()
    d = agregados(a.salidas)
    out = a.out or os.path.join(a.salidas, "informe_ejecutivo.html")
    html = (construir_html(d)
            .replace("{{BRAND}}", a.marca_color)
            .replace("{{BRAND2}}", a.marca_color2)
            .replace("{{SERVICIO}}", a.marca_servicio)
            .replace("{{ESTABLECIMIENTOS}}", a.marca_establecimientos)
            .replace("{{LOGO}}", _logo_html(a.logo, MARCA["sigla"])))
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(html)
    print(f"Informe escrito: {out}  (marca: {'logo propio' if a.logo else 'placeholder'})")


if __name__ == "__main__":
    main()

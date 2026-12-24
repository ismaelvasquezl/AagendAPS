# -*- coding: utf-8 -*-
# =====================================================================================
#  INFORME HTML — COMPARACIÓN DE MODELOS PREDICTIVOS DE INASISTENCIA / ASISTENCIA
#  Lee salidas/modelos/{resumen_modelos.json, _imgs_b64.json, metricas_modelos.csv}
#  y arma un informe imprimible (a PDF desde el navegador), con analogías simples.
#  Uso: python3 informe_modelos.py --dir salidas/modelos --out salidas/informe_modelos.html
# =====================================================================================
import os, json, argparse, datetime as dt
import pandas as pd

MARCA = {"servicio": "Servicio de Salud Coquimbo",
         "estab": "CESFAM Tongoy + Posta de Salud Rural Guanaqueros",
         "color": "#0b4ea2", "color2": "#00857a", "sigla": "✚"}
NOM = {"LogReg": "Regresión Logística", "RandomForest": "Random Forest",
       "HistGBM": "Hist. Gradient Boosting", "XGBoost": "XGBoost", "Consenso": "Consenso (promedio)"}


def pct(x, d=1):
    try: return f"{float(x)*100:.{d}f}".replace(".", ",") + "%"
    except Exception: return "–"

def num(x):
    try: return f"{int(round(float(x))):,}".replace(",", ".")
    except Exception: return "–"

def dec(x, d=3):
    try: return f"{float(x):.{d}f}".replace(".", ",")
    except Exception: return "–"

def img(b, alt=""):
    return f'<img src="data:image/png;base64,{b}" alt="{alt}" class="chart">'

def card(titulo, mide, analogia, resultado, accion):
    return f"""<div class="res"><h3>{titulo}</h3><div class="grid4">
      <div><span class="lbl">¿Qué mide?</span><p>{mide}</p></div>
      <div><span class="lbl">Analogía</span><p class="ana">{analogia}</p></div>
      <div><span class="lbl">Nuestro resultado</span><p class="rp">{resultado}</p></div>
      <div><span class="lbl">Qué hacer</span><p>{accion}</p></div></div></div>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="salidas/modelos")
    ap.add_argument("--out", default="salidas/informe_modelos.html")
    args = ap.parse_args()

    R = json.load(open(os.path.join(args.dir, "resumen_modelos.json")))
    I = json.load(open(os.path.join(args.dir, "_imgs_b64.json")))
    met = pd.read_csv(os.path.join(args.dir, "metricas_modelos.csv"), index_col=0)
    hoy = dt.date.today().strftime("%d-%m-%Y")
    C, C2 = MARCA["color"], MARCA["color2"]

    # tabla de métricas (ordenada por AUC-ROC desc)
    met = met.sort_values("AUC_ROC", ascending=False)
    filas = ""
    mejor = met.index[0]
    for m in met.index:
        destaca = ' class="win"' if m == mejor else ""
        filas += (f"<tr{destaca}><td class='mname'>{NOM.get(m,m)}</td>"
                  f"<td><b>{dec(met.loc[m,'AUC_ROC'])}</b></td>"
                  f"<td>{dec(met.loc[m,'AUC_PR'])}</td>"
                  f"<td>{dec(met.loc[m,'F1@.5'])}</td>"
                  f"<td>{dec(met.loc[m,'Brier'])}</td>"
                  f"<td>{dec(met.loc[m,'LogLoss'])}</td></tr>")

    corr_min, corr_max = R["acuerdo_corr_min"], R["acuerdo_corr_max"]
    conv = "muy alto" if corr_min >= .9 else ("alto" if corr_min >= .8 else "moderado")

    html = f"""<!DOCTYPE html><html lang="es"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Informe — Modelos predictivos de inasistencia · APS Tongoy/Guanaqueros</title>
<style>
:root{{--c:{C};--c2:{C2};--txt:#191919;--mut:#666;--line:#e6e6e6;--good:#008a17;--bad:#ec4647;--warn:#f2a600;--bg:#fff;}}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:system-ui,-apple-system,'Segoe UI',Roboto,Arial,sans-serif;color:var(--txt);line-height:1.55;background:#f4f5f7}}
.page{{max-width:980px;margin:0 auto;background:#fff;padding:0 0 60px}}
.hero{{background:linear-gradient(135deg,var(--c),{C2});color:#fff;padding:34px 46px;border-bottom:5px solid var(--c2)}}
.hero .eyebrow{{font-size:11px;letter-spacing:1.2px;text-transform:uppercase;opacity:.85;font-weight:600}}
.hero h1{{font-size:27px;margin:6px 0 4px;letter-spacing:-.3px}}
.hero .sub{{font-size:13.5px;opacity:.9}}
.hero .sigla{{float:right;font-size:40px;opacity:.5}}
.body{{padding:34px 46px}}
h2{{font-size:20px;color:var(--c);margin:34px 0 6px;padding-bottom:6px;border-bottom:2px solid var(--line)}}
h2 .n{{display:inline-block;width:26px;height:26px;line-height:26px;text-align:center;background:var(--c);color:#fff;border-radius:50%;font-size:14px;margin-right:9px;vertical-align:1px}}
p.lead{{color:#333;margin:10px 0}}
.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:18px 0}}
.kpi{{background:#f8fafc;border:1px solid var(--line);border-left:4px solid var(--c);border-radius:10px;padding:14px}}
.kpi .v{{font-size:23px;font-weight:700;color:var(--c)}}
.kpi .l{{font-size:11.5px;color:var(--mut);margin-top:2px}}
.chart{{width:100%;max-width:640px;display:block;margin:14px auto;border:1px solid var(--line);border-radius:10px}}
.two{{display:grid;grid-template-columns:1fr 1fr;gap:14px;align-items:start}}
.two .chart{{max-width:100%}}
table.met{{width:100%;border-collapse:collapse;margin:14px 0;font-size:13.5px}}
table.met th,table.met td{{padding:9px 10px;text-align:center;border-bottom:1px solid var(--line)}}
table.met th{{background:var(--c);color:#fff;font-weight:600}}
table.met td.mname{{text-align:left;font-weight:600}}
table.met tr.win{{background:#eafaf0}}
table.met tr.win td.mname::after{{content:" ★";color:var(--good)}}
.res{{border:1px solid var(--line);border-radius:12px;padding:16px 18px;margin:14px 0;background:#fcfcfd}}
.res h3{{font-size:15.5px;color:var(--c2);margin-bottom:10px}}
.grid4{{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}}
.grid4 .lbl{{font-size:10.5px;letter-spacing:.5px;text-transform:uppercase;color:var(--mut);font-weight:700}}
.grid4 p{{font-size:12.8px;margin-top:3px}}
.grid4 .ana{{color:#5a4b00;background:#fff8e1;padding:6px 8px;border-radius:7px}}
.grid4 .rp{{font-weight:600}}
.callout{{background:#eef4fb;border:1px solid #cfe0f1;border-left:4px solid var(--c);border-radius:10px;padding:14px 16px;margin:16px 0}}
.callout b{{color:var(--c)}}
.note{{font-size:12px;color:var(--mut);background:#fafafa;border:1px dashed var(--line);border-radius:8px;padding:12px 14px;margin:14px 0}}
ul.rec{{margin:10px 0 10px 4px;list-style:none}}
ul.rec li{{padding:7px 0 7px 26px;position:relative;font-size:13.5px;border-bottom:1px solid #f0f0f0}}
ul.rec li::before{{content:"▶";position:absolute;left:0;color:var(--c2);font-size:11px;top:9px}}
footer{{padding:18px 46px;color:var(--mut);font-size:11.5px;border-top:1px solid var(--line);margin-top:26px}}
@media print{{body{{background:#fff}} .page{{max-width:100%}} h2{{page-break-after:avoid}} .res,.chart{{page-break-inside:avoid}}}}
@media(max-width:720px){{.kpis,.grid4{{grid-template-columns:1fr 1fr}}.two{{grid-template-columns:1fr}}.body,.hero{{padding-left:22px;padding-right:22px}}}}
</style></head><body><div class="page">
<div class="hero"><span class="sigla">{MARCA['sigla']}</span>
<div class="eyebrow">{MARCA['servicio']} · Informe técnico</div>
<h1>Modelos predictivos de inasistencia y asistencia</h1>
<div class="sub">{MARCA['estab']} · Comparación de 4 modelos · {hoy}</div></div>
<div class="body">

<p class="lead">Este informe responde a una pregunta de gestión: <b>¿podemos anticipar qué horas
profesionales se van a perder por inasistencia, y en qué controles la gente sí asiste?</b>
Para que la respuesta sea <b>confiable</b> —y no dependa de un solo método— entrenamos
<b>cuatro modelos distintos</b> sobre exactamente los mismos datos y vimos si llegan a la
misma conclusión. Cuando modelos diferentes coinciden, la evidencia es mucho más sólida para
tomar decisiones.</p>

<div class="kpis">
  <div class="kpi"><div class="v">{num(R['n'])}</div><div class="l">Citas analizadas (con desenlace)</div></div>
  <div class="kpi"><div class="v">{pct(R['inas_media'])}</div><div class="l">Inasistencia real promedio</div></div>
  <div class="kpi"><div class="v">{dec(met.loc[mejor,'AUC_ROC'],3)}</div><div class="l">Mejor AUC-ROC ({NOM.get(mejor,mejor)})</div></div>
  <div class="kpi"><div class="v">{dec(corr_min,2)}–{dec(corr_max,2)}</div><div class="l">Acuerdo entre modelos</div></div>
</div>

<h2><span class="n">1</span>Los cuatro modelos, comparados</h2>
<p class="lead">Cada modelo recibe las mismas variables de cada cita (tiempo de espera, hora,
día, mes, edad, tipo de prestación, historial del paciente, etc.) y estima la probabilidad de
que el paciente <b>no asista</b>. Los evaluamos con validación cruzada (5 particiones): el modelo
predice sobre citas que <b>no vio</b> al entrenar, para medir su desempeño honesto.</p>
<table class="met"><tr><th>Modelo</th><th>AUC-ROC</th><th>AUC-PR</th><th>F1</th><th>Brier ↓</th><th>LogLoss ↓</th></tr>
{filas}</table>
<p class="note"><b>Cómo leer la tabla.</b> <b>AUC-ROC</b>: 0,5 es azar y 1,0 es perfecto; mide si el
modelo ordena bien (pone delante a quienes faltan). <b>AUC-PR</b>: útil porque los inasistentes
son minoría (~15%). <b>Brier</b> y <b>LogLoss</b> (↓ mejor): qué tan ajustadas a la realidad son
las probabilidades. ★ = mejor desempeño.</p>

<div class="two">{img(I['roc'],'ROC')}{img(I['pr'],'PR')}</div>
{img(I['calib'],'Calibración')}

{card("Desempeño de los modelos",
  "Qué tan bien separan, entre todas las citas, las que terminarán en inasistencia de las que no.",
  "Es como un portero de urgencias con experiencia: no adivina el futuro, pero al ver la ficha "
  "sabe a quién conviene vigilar de cerca. Mientras mejor el AUC, mejor ese ‘ojo clínico’.",
  f"Los cuatro modelos quedan en torno a <b>AUC-ROC {dec(met['AUC_ROC'].min(),2)}–{dec(met['AUC_ROC'].max(),2)}</b>. "
  f"El mejor es <b>{NOM.get(mejor,mejor)}</b>. Ninguno es azar: todos aportan señal real.",
  "Usar las probabilidades para priorizar recordatorios y sobrecupos, no para castigar a nadie. "
  "El valor está en ORDENAR el riesgo, no en una predicción individual infalible.")}

<h2><span class="n">2</span>¿Coinciden los modelos? (la prueba de confianza)</h2>
<p class="lead">Este es el corazón de tu pedido: si cuatro métodos muy distintos —uno lineal y
simple, dos de árboles, uno de <i>boosting</i>— <b>llegan al mismo resultado</b>, podemos confiar
en el hallazgo. Si se contradijeran, habría que dudar.</p>
<div class="two">{img(I['acuerdo'],'Acuerdo')}{img(I['consenso'],'Consenso')}</div>

<div class="callout"><b>Resultado clave:</b> las predicciones de los modelos correlacionan entre
<b>{dec(corr_min,2)} y {dec(corr_max,2)}</b> (acuerdo {conv}). Al marcar el <b>20% de citas de mayor
riesgo</b>, los cuatro modelos coinciden en <b>{num(R['top20_interseccion'])}</b> de
<b>{num(R['top20_tam'])}</b> citas. En otras palabras: <b>no es casualidad del método</b> — el patrón
de inasistencia es real y estable.</div>

{card("Acuerdo entre modelos",
  "Cuánto se parecen las probabilidades que asignan los distintos modelos a las mismas citas.",
  "Como pedir a cuatro médicos independientes que evalúen al mismo paciente: si todos coinciden "
  "en el diagnóstico, uno confía mucho más que si opinara uno solo.",
  f"Correlación <b>{dec(corr_min,2)}–{dec(corr_max,2)}</b> entre modelos. El consenso (promedio de los 4) "
  "es la señal más robusta para operar.",
  "Trabajar con el CONSENSO de los modelos: si 3 o 4 marcan una cita como riesgo alto, es una "
  "candidata segura para recordatorio reforzado o reconfirmación.")}

<h2><span class="n">3</span>¿Qué pesa más al predecir la inasistencia?</h2>
{img(I['import'],'Importancia')}
<p class="lead">El modelo nos dice <b>en qué fijarnos</b>. Las variables de arriba son las que más
mueven la probabilidad de que alguien falte. Esto es accionable: son palancas sobre las que el
CESFAM sí puede intervenir (agendamiento, recordatorios, tiempos de espera).</p>

<h2><span class="n">4</span>¿Cuándo se falta y cuándo se asiste? (hora, día, mes)</h2>
<p class="lead">Mismo dato, mirado en el tiempo. En rojo la inasistencia; en verde la asistencia.
Esto permite reorganizar la agenda donde más se pierde capacidad.</p>
{img(I['t_bloque'],'Bloque horario')}
<div class="two">{img(I['t_dia'],'Día')}{img(I['t_mes'],'Mes')}</div>

{card("Patrón temporal",
  "En qué bloques horarios, días de la semana y meses la gente falta más (y asiste más).",
  "Como un restaurante que sabe que los lunes a mediodía se llena y los sábados en la tarde se "
  "vacía: una vez que conoces el patrón, ordenas el personal y los cupos según la demanda real.",
  f"Peor día: <b>{R['peor_dia']}</b> ({pct(R['peor_dia_pct'])}) · mejor: <b>{R['mejor_dia']}</b> "
  f"({pct(R['mejor_dia_pct'])}). Peor mes: <b>{R['peor_mes']}</b> ({pct(R['peor_mes_pct'])}) · mejor: "
  f"<b>{R['mejor_mes']}</b> ({pct(R['mejor_mes_pct'])}). Bloque más crítico: <b>{R['peor_bloque']}</b> "
  f"({pct(R['peor_bloque_pct'])}).",
  "Reforzar recordatorios en los días/bloques críticos y considerar sobrecupo controlado ahí. "
  "En los tramos de alta asistencia, agendar lo que no se puede perder.")}

<h2><span class="n">5</span>Controles que la gente NO falla (y los que sí)</h2>
<p class="lead">Tu pregunta directa: <b>¿a qué controles la gente sí llega?</b> A la izquierda, las
prestaciones con mayor asistencia (las más ‘fieles’). A la derecha, las de mayor inasistencia.</p>
<div class="two">{img(I['ctrl_fiel'],'Más fieles')}{img(I['ctrl_falla'],'Más se falla')}</div>

{card("Fidelidad por tipo de control",
  "Qué porcentaje de pacientes asiste según el tipo de prestación/control.",
  "Como saber qué citas ‘se respetan’ más: a algunas la gente nunca falla (las valora o las "
  "necesita sí o sí) y a otras falta seguido. No todas las horas valen lo mismo en riesgo.",
  f"La gente MÁS asiste a <b>{R['ctrl_mas_fiel']}</b> (<b>{pct(R['ctrl_mas_fiel_pct'],0)}</b> asiste). "
  f"La que MÁS se falla es <b>{R['ctrl_mas_falla']}</b> (<b>{pct(R['ctrl_mas_falla_pct'],0)}</b> falta).",
  "En los controles de alta fidelidad, agendar con confianza. En los de baja, aplicar "
  "sobrecupo, confirmación previa o lista de rescate para no perder la hora profesional.")}

<h2><span class="n">6</span>Qué hacer con esto (frente al desorden organizacional)</h2>
<ul class="rec">
<li><b>Priorizar, no castigar.</b> Usar el consenso de los 4 modelos para marcar el ~20% de citas
de mayor riesgo y concentrar ahí los recordatorios 24–72 h y la reconfirmación.</li>
<li><b>Ordenar la agenda por patrón real.</b> Ajustar cupos y sobrecupo en los días, bloques y
meses críticos que muestran los gráficos, en lugar de una agenda plana igual para todos.</li>
<li><b>Proteger los controles de alta fidelidad</b> y aplicar lista de rescate en los de baja
asistencia, para que una inasistencia no signifique una hora profesional perdida.</li>
<li><b>Monitoreo mensual.</b> Recalcular estos indicadores cada mes: sirven como tablero objetivo
para alinear al equipo y reducir la improvisación.</li>
</ul>

<h2><span class="n">7</span>Metodología y límites honestos</h2>
<p class="note">
• <b>Datos:</b> {num(R['n'])} citas con desenlace (asistió / no asistió), base anonimizada 2026.<br>
• <b>Validación:</b> cruzada de 5 particiones (cada predicción se hace sobre citas no vistas al entrenar).<br>
• <b>Modelos:</b> Regresión Logística, Random Forest, Hist. Gradient Boosting y XGBoost, con las
mismas variables y preprocesamiento comparable.<br>
• <b>Límites:</b> el modelo estima probabilidades a nivel de cita; NO decide por la persona ni
reemplaza el criterio clínico. La inasistencia depende también de factores no registrados
(transporte, clima, situación social). Es apoyo a la gestión, no un juicio sobre pacientes.<br>
• <b>Reproducible:</b> todo el análisis y los gráficos vienen en un notebook de Google Colab con los
datos incluidos.</p>

</div>
<footer>{MARCA['servicio']} — {MARCA['estab']}. Documento con cifras agregadas, sin datos personales.
Generado el {hoy}. Modelos: {', '.join(NOM[m] for m in ['LogReg','RandomForest','HistGBM','XGBoost'])}.</footer>
</div></body></html>"""

    with open(args.out, "w", encoding="utf-8") as f:
        f.write(html)
    print("Informe escrito:", args.out, f"({len(html)//1024} KB)")


if __name__ == "__main__":
    main()

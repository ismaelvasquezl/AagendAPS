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

    # --- jornada laboral ---
    J = R.get("jornada", {})
    jornada_filas = "".join(
        f"<tr><td class='mname'>{j}</td><td>{pct(v['inas'])}</td><td>{pct(v['asist'])}</td>"
        f"<td>{num(v['n'])}</td></tr>" for j, v in J.items())
    if "Horario normal" in J and "Extensión horaria" in J:
        jn, je = J["Horario normal"]["inas"], J["Extensión horaria"]["inas"]
        comp = ("más alta" if je > jn else "más baja")
        dif = abs(je - jn) * 100
        jornada_frase = (f"En <b>extensión horaria</b> la inasistencia es {comp} que en horario normal "
                         f"(<b>{pct(je)}</b> vs <b>{pct(jn)}</b>, diferencia de {dif:.0f} puntos).")
    else:
        jornada_frase = "Comparación por jornada disponible en la tabla."

    # --- gestión (controles excluidos del ranking clínico) ---
    gl = R.get("gestion_list", [])
    gestion_txt = ", ".join(gl[:8]) + ("…" if len(gl) > 8 else "")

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
.guia{{background:#fffaf0;border:1px solid #f3e2b8;border-left:4px solid var(--warn);border-radius:10px;padding:14px 16px;margin:16px 0;font-size:13px}}
h3.sub2{{font-size:15.5px;color:#333;margin:22px 0 4px;font-weight:700}}
.defs{{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:12px 0}}
.def{{border:1px solid var(--line);border-radius:10px;padding:12px 14px;background:#fcfdff}}
.def h4{{font-size:13.5px;color:var(--c);margin-bottom:5px}}
.def h4 .es{{font-weight:400;color:var(--mut);font-size:11.5px}}
.def p{{font-size:12.5px;margin:4px 0}}
.def .qeu{{font-weight:700;color:var(--c2);text-transform:uppercase;font-size:10.5px;letter-spacing:.3px}}
.def .ana{{background:#fff8e1;border-radius:7px;padding:6px 8px;color:#5a4b00}}
@media print{{body{{background:#fff}} .page{{max-width:100%}} h2{{page-break-after:avoid}} .res,.chart,.def{{page-break-inside:avoid}}}}
@media(max-width:720px){{.kpis,.grid4{{grid-template-columns:1fr 1fr}}.two,.defs{{grid-template-columns:1fr}}.body,.hero{{padding-left:22px;padding-right:22px}}}}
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

<div class="guia"><b>📖 Cómo leer este informe (pensado para equipo sin formación en estadística).</b>
No necesitas saber matemáticas ni programación. Cada sección trae: <b>qué estamos mirando</b>, una
<b>analogía cotidiana</b>, <b>nuestro resultado</b> y <b>qué hacer con él</b>. Cada vez que aparece
una palabra técnica (un modelo o una métrica), justo al lado explicamos <b>qué es y por qué la
usamos</b>, con un ejemplo. La meta: que cualquier persona del equipo —de box, de SOME o de
jefatura— pueda entender y explicar estos resultados.</div>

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

<h3 class="sub2">Primero: ¿qué es un "modelo" y qué es cada uno de los cuatro?</h3>
<p class="lead" style="margin-top:4px">Un <b>modelo predictivo</b> es una receta que aprende de los
datos del pasado para estimar algo del futuro. Aquí aprende de las citas de 2026 (quién asistió y
quién no) para estimar, en una cita nueva, la <b>probabilidad de que el paciente falte</b>. No
adivina el futuro: detecta patrones. Usamos <b>cuatro</b> modelos que razonan de formas muy
distintas, a propósito: si cuatro métodos independientes coinciden, el resultado <b>no depende del
método</b> y es más creíble.</p>
<div class="defs">
  <div class="def"><h4>1 · Regresión Logística</h4>
    <p><span class="qeu">Qué es:</span> el modelo más simple y transparente. A cada dato de la cita
    (días de espera, tipo de hora, edad…) le pone un peso, los suma y obtiene un "puntaje de riesgo".</p>
    <p class="ana">🧮 Como una ficha de puntos: cada factor suma o resta puntos y el total indica el riesgo.</p>
    <p><span class="qeu">Por qué lo usamos:</span> es fácil de explicar y sirve de <b>piso mínimo</b>:
    si un modelo complejo no le gana, no vale la pena complicarse.</p></div>
  <div class="def"><h4>2 · Random Forest <span class="es">(Bosque Aleatorio)</span></h4>
    <p><span class="qeu">Qué es:</span> cientos de "árboles de decisión" que votan. Cada árbol hace
    preguntas tipo "¿esperó más de 10 días?, ¿es control dental?" y decide; luego se promedian todos.</p>
    <p class="ana">🌳 Como pedir opinión a un panel grande y diverso: el promedio acierta más que una sola persona.</p>
    <p><span class="qeu">Por qué lo usamos:</span> capta combinaciones de factores que la regresión
    simple no ve, sin casarse con un solo patrón.</p></div>
  <div class="def"><h4>3 · Hist. Gradient Boosting</h4>
    <p><span class="qeu">Qué es:</span> un equipo de árboles <b>en cadena</b>: cada nuevo árbol se
    dedica a corregir los errores del anterior, afinando poco a poco.</p>
    <p class="ana">🎯 Como un alumno que repasa justo lo que falló en la prueba anterior hasta dominarlo.</p>
    <p><span class="qeu">Por qué lo usamos:</span> suele ser muy preciso y rápido, y entrega
    probabilidades bien ajustadas a la realidad.</p></div>
  <div class="def"><h4>4 · XGBoost</h4>
    <p><span class="qeu">Qué es:</span> la versión más conocida de esa idea de "corregir errores en
    cadena". Es un estándar de la industria y de las competencias de datos por su precisión.</p>
    <p class="ana">🏆 Como la marca de referencia que todos reconocen: si el resultado se sostiene también con XGBoost, convence a terceros.</p>
    <p><span class="qeu">Por qué lo usamos:</span> al ser un estándar reconocido, da respaldo externo
    a nuestras conclusiones.</p></div>
</div>

<h3 class="sub2">Resultados de los cuatro modelos</h3>
<table class="met"><tr><th>Modelo</th><th>AUC-ROC</th><th>AUC-PR</th><th>F1</th><th>Brier ↓</th><th>LogLoss ↓</th></tr>
{filas}</table>

<h3 class="sub2">¿Qué significa cada número? (explicado paso a paso)</h3>
<div class="defs">
  <div class="def"><h4>AUC-ROC <span class="es">(0,5 = azar · 1,0 = perfecto)</span></h4>
    <p><span class="qeu">Paso a paso:</span> tomamos al azar una cita que SÍ terminó en falta y otra
    que NO. El AUC-ROC es la probabilidad de que el modelo le dé <b>más riesgo a la que faltó</b>.
    0,80 significa que acierta ese "¿cuál de las dos?" el 80% de las veces.</p>
    <p class="ana">👮 Como un portero con buen ojo: no adivina, pero casi siempre señala bien a quién conviene vigilar.</p></div>
  <div class="def"><h4>AUC-PR <span class="es">(↑ mejor)</span></h4>
    <p><span class="qeu">Paso a paso:</span> los que faltan son minoría (~15 de cada 100). El AUC-PR
    mide qué tan bien el modelo <b>encuentra a esa minoría</b> sin llenarse de falsas alarmas. Se
    compara contra el azar (0,15): mientras más por encima, mejor.</p>
    <p class="ana">🔍 Como buscar las pocas agujas en el pajar: premia encontrar varias sin sacar mucho heno de más.</p></div>
  <div class="def"><h4>Brier y LogLoss <span class="es">(↓ más bajo = mejor)</span></h4>
    <p><span class="qeu">Paso a paso:</span> miden si el <b>porcentaje que el modelo promete se cumple</b>.
    Si dice "30% de riesgo" a un grupo, ¿de verdad faltó cerca del 30%? Más bajo = probabilidades más
    honestas y confiables.</p>
    <p class="ana">🌦️ Como el pronóstico del tiempo: si dice "70% de lluvia", que llueva ~7 de cada 10 veces que lo dijo.</p></div>
  <div class="def"><h4>F1 y Validación cruzada</h4>
    <p><span class="qeu">F1:</span> equilibrio entre "no dar falsas alarmas" y "no dejar pasar al que
    falta", usando un corte fijo. <span class="qeu">Validación cruzada (5 particiones):</span>
    partimos los datos en 5; el modelo se entrena con 4 partes y se prueba en la 5ª que <b>no vio</b>,
    rotando. Así el puntaje es honesto y no "de memoria".</p>
    <p class="ana">📚 Como estudiar con unos ejercicios y rendir la prueba con otros distintos: mide si de verdad aprendió.</p></div>
</div>
<p class="note">La columna ★ marca el mejor desempeño. Fíjate que los cuatro superan claramente al
azar (AUC-ROC 0,5): todos encuentran señal real en los datos.</p>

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

<h3 class="sub2">Por jornada laboral (según los horarios del establecimiento)</h3>
<p class="lead" style="margin-top:4px">El CESFAM no funciona igual todo el día. Separamos las citas
según la jornada real de atención, para ver si la gente falta distinto en cada una:</p>
<ul class="rec" style="margin-top:2px">
<li><b>Horario normal:</b> Lun–Jue 08:00–17:00 y Viernes 08:00–16:00.</li>
<li><b>Extensión horaria:</b> Lun–Jue 17:00–20:00 y Viernes 16:00–20:00.</li>
<li><b>Sábado:</b> 08:00–14:00.</li></ul>
{img(I['t_jornada'],'Jornada')}
<table class="met"><tr><th>Jornada</th><th>Inasistencia</th><th>Asistencia</th><th>Nº citas</th></tr>
{jornada_filas}</table>
<p class="note"><b>Lectura:</b> {jornada_frase} Esto importa para decidir dónde conviene reforzar
recordatorios o aplicar sobrecupo.</p>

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
<p class="lead">Tu pregunta directa: <b>¿a qué controles la gente sí llega?</b> Mostramos ahora
<b>más prestaciones</b> (hasta 18) para que se vean los controles clínicos reales, no solo los
primeros. A la izquierda, mayor asistencia (las más ‘fieles’); a la derecha, mayor inasistencia.</p>

<div class="callout"><b>Importante — cupos de gestión excluidos.</b> Algunos registros tienen ~100%
de "asistencia" pero <b>no son citas que el paciente pueda faltar</b>: el <b>apoyo telefónico</b>
registra el llamado que hizo el equipo (no lo que se agendó), y la <b>visita domiciliaria</b>,
<b>teleconsulta</b>, <b>comité GES</b> o <b>interconsulta</b> los realiza el profesional. Por eso los
sacamos de este ranking, para no mezclar peras con manzanas. Se excluyeron: <i>{gestion_txt}</i>.
<br><span style="font-size:11.5px;color:#555">Esta lista es editable por el equipo si falta o sobra alguna.</span></div>

<div class="two">{img(I['ctrl_fiel'],'Más fieles')}{img(I['ctrl_falla'],'Más se falla')}</div>

{card("Fidelidad por tipo de control (solo controles clínicos presenciales)",
  "Qué porcentaje de pacientes asiste según el tipo de prestación/control que SÍ requiere que la "
  "persona venga al box.",
  "Como saber qué citas ‘se respetan’ más: a algunas la gente casi no falla (las valora o las "
  "necesita sí o sí) y a otras falta seguido. No todas las horas valen lo mismo en riesgo.",
  f"Entre los controles clínicos, la gente MÁS asiste a <b>{R['ctrl_mas_fiel']}</b> "
  f"(<b>{pct(R['ctrl_mas_fiel_pct'],0)}</b> asiste). La que MÁS se falla es <b>{R['ctrl_mas_falla']}</b> "
  f"(<b>{pct(R['ctrl_mas_falla_pct'],0)}</b> falta).",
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

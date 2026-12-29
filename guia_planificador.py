# -*- coding: utf-8 -*-
# =====================================================================================
#  GUÍA DE USO PASO A PASO — Planificador de cupos 2027  (AagendAPS)
#
#  Genera un documento HTML imprimible, pensado para un equipo SIN conocimientos previos
#  de estadística ni de informática: explica sección por sección, define cada variable
#  con palabras simples + ejemplos, e incluye CAPTURAS REALES de la herramienta.
#
#  Uso: python3 guia_planificador.py   (requiere las imágenes en salidas/planificador/img/)
#  Salida: salidas/planificador/guia_uso_planificador.html
# =====================================================================================
import os, base64, datetime as dt

IMG = "salidas/planificador/img"
OUT = "salidas/planificador"
HOY = dt.date.today().strftime("%d-%m-%Y")


def b64(nombre):
    with open(os.path.join(IMG, nombre), "rb") as f:
        return "data:image/png;base64," + base64.b64encode(f.read()).decode()


def build():
    html = TPL
    imgs = {"__ZONAS__": "overview_anotada.png", "__KPIS__": "kpis.png", "__PANEL__": "panel.png",
            "__CHART__": "chart.png", "__TABS__": "tabs.png", "__OCARDS__": "oferta_cards.png",
            "__OCATAL__": "oferta_catalogo.png"}
    for k, fn in imgs.items():
        html = html.replace(k, b64(fn))
    html = html.replace("__HOY__", HOY)
    path = os.path.join(OUT, "guia_uso_planificador.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path


TPL = r"""<!DOCTYPE html><html lang="es"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Guía de uso — Planificador de cupos 2027</title>
<style>
:root{--brand:#0b4ea2;--brand2:#00857a;--ink:#1a2a40;--mut:#5b6b82;--bg:#eef3f9;--line:#dbe6f2;
--tip:#eafaf3;--tipb:#9fe3c4;--ex:#fff7e6;--exb:#f3dca0;--warn:#fdeceb;--warnb:#f3b9b7;}
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:system-ui,-apple-system,'Segoe UI',Roboto,Arial,sans-serif;background:var(--bg);
color:var(--ink);line-height:1.65;font-size:16px}
.page{max-width:900px;margin:0 auto;background:#fff;padding:0 0 40px}
.cover{background:linear-gradient(135deg,var(--brand),var(--brand2));color:#fff;padding:40px 44px;border-bottom:5px solid var(--brand2)}
.cover .eyebrow{font-size:12px;letter-spacing:2px;text-transform:uppercase;opacity:.9;font-weight:700}
.cover h1{font-size:30px;margin:6px 0 4px;line-height:1.15}
.cover .sub{font-size:16px;opacity:.95}
.cover .who{background:rgba(255,255,255,.15);border-radius:10px;padding:12px 16px;margin-top:16px;font-size:14.5px}
.body{padding:28px 44px}
h2{font-size:22px;color:var(--brand);margin:34px 0 10px;padding-top:14px;border-top:2px solid var(--line);display:flex;align-items:center;gap:12px}
h2 .n{background:var(--brand);color:#fff;width:34px;height:34px;border-radius:50%;display:inline-flex;
align-items:center;justify-content:center;font-size:17px;font-weight:800;flex:0 0 auto}
h3{font-size:17px;margin:20px 0 6px;color:var(--ink)}
p{margin:8px 0}
ul,ol{margin:8px 0 8px 24px}li{margin:5px 0}
.lead{font-size:17px;color:var(--mut)}
.shot{border:1px solid var(--line);border-radius:12px;overflow:hidden;margin:16px 0;box-shadow:0 2px 10px rgba(11,78,162,.08)}
.shot img{width:100%;display:block}
.shot .cap{font-size:13px;color:var(--mut);padding:8px 12px;background:#f7fafd;border-top:1px solid var(--line)}
.box{border-radius:10px;padding:12px 16px;margin:12px 0;font-size:15px}
.tip{background:var(--tip);border:1px solid var(--tipb)}
.ex{background:var(--ex);border:1px solid var(--exb)}
.warn{background:var(--warn);border:1px solid var(--warnb)}
.box b.lab{display:block;font-size:12px;letter-spacing:.5px;text-transform:uppercase;margin-bottom:2px}
.zonas{display:grid;grid-template-columns:repeat(2,1fr);gap:10px;margin:14px 0}
.zona{border-radius:10px;padding:10px 14px;color:#fff;font-size:14.5px}
.zona b{display:block;font-size:16px}
.z1{background:#ec4647}.z2{background:#008a17}.z3{background:#0b4ea2}.z4{background:#6d28d9}
table{width:100%;border-collapse:collapse;font-size:14.5px;margin:12px 0}
th,td{padding:10px 12px;border:1px solid var(--line);text-align:left;vertical-align:top}
th{background:#eef4fb;color:var(--brand);font-size:13px;text-transform:uppercase;letter-spacing:.3px}
td.k{font-weight:700;color:var(--ink);white-space:nowrap}
.step{display:flex;gap:14px;margin:12px 0;align-items:flex-start}
.step .b{background:var(--brand2);color:#fff;width:30px;height:30px;border-radius:50%;flex:0 0 auto;
display:flex;align-items:center;justify-content:center;font-weight:800}
.step .t{flex:1}
.toc{background:#f7fafd;border:1px solid var(--line);border-radius:12px;padding:16px 20px;margin:20px 0}
.toc h3{margin:0 0 8px;color:var(--brand)}
.toc ol{margin-left:20px}.toc a{color:var(--ink);text-decoration:none}.toc a:hover{text-decoration:underline}
.key{display:inline-block;background:#eef2f7;border:1px solid #cdd9e8;border-bottom-width:2px;border-radius:5px;
padding:1px 7px;font-size:13px;font-family:ui-monospace,monospace}
.foot{font-size:12.5px;color:var(--mut);padding:18px 44px;border-top:2px solid var(--line);margin-top:20px}
.pill{display:inline-block;background:var(--brand);color:#fff;border-radius:999px;padding:2px 10px;font-size:12px;font-weight:700}
@media print{body{background:#fff}.page{box-shadow:none;max-width:100%}h2{break-after:avoid}
.shot,.box,table,.step{break-inside:avoid}}
@media(max-width:620px){.zonas{grid-template-columns:1fr}.body,.cover,.foot{padding-left:20px;padding-right:20px}}
</style></head><body><div class="page">

<div class="cover">
  <div class="eyebrow">CESFAM Tongoy + PSR Guanaqueros · AagendAPS</div>
  <h1>Guía de uso — Planificador de cupos 2027</h1>
  <div class="sub">Cómo usar la herramienta, paso a paso, sin conocimientos previos.</div>
  <div class="who">👥 <b>¿Para quién es esta guía?</b> Para todo el equipo. No necesitas saber de estadística ni
  ser experto en computación. Vamos a ir despacio, parte por parte, con imágenes de la pantalla real.</div>
</div>

<div class="body">

<div class="toc"><h3>📑 Contenido</h3><ol>
  <li><a href="#s0">¿Qué es esta herramienta y para qué sirve?</a></li>
  <li><a href="#s1">Cómo abrir el archivo (primer paso)</a></li>
  <li><a href="#s2">Las 4 zonas de la pantalla</a></li>
  <li><a href="#s3">Los 4 números de arriba (el resumen)</a></li>
  <li><a href="#s4">El gráfico: cómo leerlo</a></li>
  <li><a href="#s5">Los controles, uno por uno</a></li>
  <li><a href="#s6">Cómo descargar el Excel de cupos</a></li>
  <li><a href="#soferta">La segunda pestaña: Guía de oferta (qué prestaciones ofertar)</a></li>
  <li><a href="#s7">Diccionario de palabras (glosario)</a></li>
  <li><a href="#s8">Ejemplo completo, guiado</a></li>
  <li><a href="#s9">Preguntas frecuentes</a></li>
  <li><a href="#s10">Cuidado de los datos</a></li>
</ol></div>

<h2 id="s0"><span class="n">1</span>¿Qué es esta herramienta y para qué sirve?</h2>
<p class="lead">Es un <b>tablero para planificar cuántas horas (cupos) abrir</b> para cada profesional,
semana a semana, durante el año.</p>
<div class="box tip"><b class="lab">💡 En palabras simples</b>
Imagina el tablero de un auto: tú mueves algunas perillas y al instante ves qué pasa.
Aquí mueves perillas como "¿cuánto crecerá la demanda?" y la herramienta te muestra, al tiro,
cuántos cupos conviene abrir cada semana. Además, <b>deja de fondo lo que realmente ocurrió en 2026</b>,
para que compares tu plan con la realidad del año pasado.</div>
<p>Todo funciona <b>en tu computador, sin internet</b>, y los datos están sumados (no aparecen nombres ni
RUT de pacientes).</p>

<h2 id="s1"><span class="n">2</span>Cómo abrir el archivo (primer paso)</h2>
<div class="step"><div class="b">1</div><div class="t">Busca el archivo <span class="key">planificador_cupos.html</span>
(te lo enviaron o está en una carpeta compartida).</div></div>
<div class="step"><div class="b">2</div><div class="t">Haz <b>doble clic</b> sobre él.</div></div>
<div class="step"><div class="b">3</div><div class="t">Se abrirá solo en tu <b>navegador</b> (Chrome, Edge o el que uses).
No te pedirá instalar nada ni conectarte a internet.</div></div>
<div class="box tip"><b class="lab">💡 ¿Qué es un navegador?</b> Es el programa con el que entras a páginas web
(el de la "e" azul, o el círculo de colores). La herramienta se ve como una página, pero vive en tu computador.</div>
<div class="box warn"><b class="lab">⚠️ Si no se abre</b> Haz clic derecho sobre el archivo → "Abrir con" → elige tu navegador.</div>

<h2 id="s2"><span class="n">3</span>Las 4 zonas de la pantalla</h2>
<p>Cuando se abre, verás 4 zonas. Las marcamos con colores:</p>
<div class="shot"><img src="__ZONAS__" alt="Pantalla con 4 zonas numeradas">
  <div class="cap">Vista general de la herramienta con sus 4 zonas.</div></div>
<div class="zonas">
  <div class="zona z1"><b>1 · Parámetros (izquierda)</b>Las perillas y menús que tú mueves.</div>
  <div class="zona z2"><b>2 · Los números (arriba)</b>El resumen del año según cómo dejaste las perillas.</div>
  <div class="zona z3"><b>3 · El gráfico (centro)</b>Los cupos semana a semana, con 2026 de fondo.</div>
  <div class="zona z4"><b>4 · La tabla (abajo)</b>El detalle por cada profesional (estamento).</div>
</div>
<div class="box tip"><b class="lab">💡 Lo importante</b> Tú trabajas en la <b>zona 1</b> (las perillas).
Las zonas 2, 3 y 4 <b>se actualizan solas</b> cada vez que mueves algo. No tienes que apretar "calcular".</div>

<h2 id="s3"><span class="n">4</span>Los 4 números de arriba (el resumen)</h2>
<div class="shot"><img src="__KPIS__" alt="Los cuatro números del resumen">
  <div class="cap">Los 4 números cambian al mover las perillas.</div></div>
<table><thead><tr><th>Número</th><th>¿Qué significa?</th></tr></thead><tbody>
<tr><td class="k">Cupos a abrir en el año</td><td>Cuántas horas/cupos tendrías que abrir en total en el año, según tu plan.</td></tr>
<tr><td class="k">Atenciones esperadas</td><td>De esos cupos, cuántas personas <b>realmente llegarían</b> (porque siempre hay quien falta).</td></tr>
<tr><td class="k">Realizado 2026</td><td>Cuántas citas hubo <b>de verdad el año pasado</b>. Es tu punto de comparación.</td></tr>
<tr><td class="k">Inasistencia aplicada</td><td>El porcentaje de personas que se espera que <b>no asistan</b> (faltan a la hora).</td></tr>
</tbody></table>
<div class="box ex"><b class="lab">📌 Ejemplo</b> Si dice "Cupos a abrir: 78.092" y "Atenciones esperadas: 65.573",
significa: si abres 78.092 cupos, llegarán alrededor de 65.573 personas, porque el resto falta.</div>

<h2 id="s4"><span class="n">5</span>El gráfico: cómo leerlo</h2>
<div class="shot"><img src="__CHART__" alt="Gráfico de cupos por semana">
  <div class="cap">Cada punto del eje de abajo (S1, S2, S3…) es una semana del año.</div></div>
<ul>
  <li><b>Barras grises (fondo):</b> lo que <b>realmente pasó en 2026</b>.</li>
  <li><b>Línea azul (adelante):</b> tu <b>plan para 2027</b>, según las perillas.</li>
  <li><b>Eje de abajo (S1…S53):</b> las semanas del año. <b>S1</b> = primera semana, <b>S26</b> = mitad de año, etc.</li>
  <li><b>Eje de la izquierda:</b> cuántos cupos por semana.</li>
</ul>
<div class="box tip"><b class="lab">💡 Truco</b> Si pasas el <b>mouse por encima</b> de una semana, aparece un cartelito
con los números exactos de esa semana. Los <b>valles</b> (bajones) suelen ser semanas con feriados o vacaciones.</div>

<h2 id="s5"><span class="n">6</span>Los controles, uno por uno</h2>
<div class="shot"><img src="__PANEL__" alt="Panel de parámetros">
  <div class="cap">El panel de la izquierda: aquí haces todos los cambios.</div></div>

<h3>▸ Estamento <span class="pill">menú</span></h3>
<p>Elige el profesional que quieres mirar (Médico, TENS, Kinesiólogo…) o deja "Todos los estamentos".</p>
<div class="box tip"><b class="lab">💡 ¿Qué es un menú desplegable?</b> Haces clic sobre la cajita y se despliega
una lista. Haces clic en la opción que quieres y la lista se cierra sola.</div>

<h3>▸ Prestación <span class="pill">menú</span></h3>
<p>Dentro del profesional elegido, puedes mirar una atención específica (por ejemplo, un tipo de control)
o dejar "Todas las prestaciones". <i>Se activa solo cuando elegiste un estamento.</i></p>

<h3>▸ Crecimiento de demanda <span class="pill">perilla</span></h3>
<p>¿Esperas <b>más o menos</b> pacientes que el año pasado? Arrástrala a la derecha para subir (+) o a la izquierda para bajar (−).</p>
<div class="box ex"><b class="lab">📌 Ejemplo</b> Si crees que vendrá un 10% más de gente, la pones en <b>+10%</b> y
todos los cupos del plan suben un 10%.</div>

<h3>▸ Reducción de inasistencia (recordatorios) <span class="pill">perilla</span></h3>
<p>Si vas a <b>llamar o mandar mensajes para recordar la hora</b>, esperas que falte menos gente. Esta perilla
representa cuánto crees que bajará la inasistencia gracias a esos recordatorios.</p>
<div class="box ex"><b class="lab">📌 Ejemplo</b> Hoy falta el 16%. Si pones <b>+20%</b> de reducción, la herramienta
asume que con recordatorios faltará un 20% menos (quedaría cerca del 13%).</div>

<h3>▸ Sobrecupo extra <span class="pill">perilla</span></h3>
<p>Un <b>colchón</b> adicional: cuántos cupos de más abrir "por si acaso". Déjalo en 0% si no lo necesitas.</p>

<h3>▸ Reponer no-show <span class="pill">interruptor</span></h3>
<p>"No-show" significa <b>las personas que faltan a la hora</b>. Este interruptor decide la estrategia:</p>
<ul>
  <li><b>Apagado:</b> abres exactamente la demanda. Algunos faltarán, y esos cupos quedan vacíos.</li>
  <li><b>Encendido:</b> abres <b>cupos de más</b> para compensar a los que faltan, y así <b>atender a toda la demanda</b>.</li>
</ul>
<div class="box tip"><b class="lab">💡 ¿Cómo lo muevo?</b> Un interruptor se enciende/apaga con un clic (como la luz).
Verde = encendido.</div>

<h3>▸ Cupos a abrir / Atenciones esperadas <span class="pill">botones</span></h3>
<p>Dos botones para elegir qué dibuja el gráfico:</p>
<ul>
  <li><b>Cupos a abrir:</b> cuántas horas abrir (lo que planificas).</li>
  <li><b>Atenciones esperadas:</b> cuántas personas llegarían de verdad.</li>
</ul>

<h3>▸ Reiniciar parámetros <span class="pill">botón</span></h3>
<p>¿Te perdiste moviendo perillas? Este botón <b>deja todo como al inicio</b>. No se rompe nada: puedes probar sin miedo.</p>

<h2 id="s6"><span class="n">7</span>Cómo descargar el Excel de cupos</h2>
<p>El botón azul <b>"Exportar CSV de cupos"</b> te entrega una planilla con el detalle (semana × estamento × prestación),
lista para abrir en Excel.</p>
<div class="step"><div class="b">1</div><div class="t">Deja las perillas como quieres tu plan.</div></div>
<div class="step"><div class="b">2</div><div class="t">Haz clic en <b>"⬇️ Exportar CSV de cupos (abre en Excel)"</b>.</div></div>
<div class="step"><div class="b">3</div><div class="t">Se descargará un archivo llamado <span class="key">cupos_planificados_2027.csv</span>
(búscalo en tu carpeta de <b>Descargas</b>).</div></div>
<div class="step"><div class="b">4</div><div class="t">Haz <b>doble clic</b> y se abrirá en Excel.</div></div>
<div class="box tip"><b class="lab">💡 ¿Qué es un CSV?</b> Es una planilla simple. Excel la abre igual que cualquier archivo.
Si las columnas se ven juntas, en Excel ve a "Datos → Texto en columnas → separado por punto y coma (;)".</div>
<div class="box ex"><b class="lab">📌 Qué columnas trae</b> Semana · Estamento · Prestación · Citas 2026 ·
Demanda 2027 · Cupos a abrir · Atenciones esperadas.</div>

<h2 id="soferta"><span class="n">8</span>La segunda pestaña: "Guía de oferta" (qué prestaciones ofertar)</h2>
<p class="lead">Arriba hay <b>dos pestañas</b>. Hasta aquí usamos "Cupos por semana" (cuántos cupos abrir).
La pestaña <b>"Guía de oferta"</b> responde otra pregunta: <b>qué prestaciones conviene ofrecer</b> en cada profesional.</p>
<div class="shot"><img src="__TABS__" alt="Las dos pestañas"><div class="cap">Haz clic en la pestaña para cambiar de vista.</div></div>
<div class="step"><div class="b">1</div><div class="t">Haz clic en <b>"Guía de oferta (qué prestaciones ofertar)"</b>.</div></div>
<div class="step"><div class="b">2</div><div class="t">Arriba, en <b>Estamento</b>, elige un profesional (por ejemplo, MEDICO).</div></div>

<h3>Los 4 resúmenes de arriba</h3>
<div class="shot"><img src="__OCARDS__" alt="resúmenes de la guía de oferta"><div class="cap">Un vistazo al profesional elegido.</div></div>
<ul><li><b>Citas 2026</b>: cuánto trabajó ese profesional el año pasado.</li>
<li><b>Prestaciones distintas</b>: cuántos tipos de atención hace.</li>
<li><b>Tramo etario principal</b>: la edad que más atiende.</li>
<li><b>Jornada principal</b>: si trabaja sobre todo en horario normal, extensión o sábado.</li></ul>

<h3>El catálogo de prestaciones</h3>
<p>La tabla ordena las prestaciones de ese profesional, de la que más hace a la que menos. Así se ve, de un vistazo, qué asegurar y qué es ocasional.</p>
<div class="shot"><img src="__OCATAL__" alt="catálogo de prestaciones"><div class="cap">Ejemplo: catálogo del estamento MEDICO.</div></div>
<table><thead><tr><th>Columna</th><th>Qué significa, en simple</th></tr></thead><tbody>
<tr><td class="k">Cupos 2026</td><td>Cuántas veces se hizo esa prestación el año pasado.</td></tr>
<tr><td class="k">% estam.</td><td>Qué parte del trabajo del profesional representa esa prestación.</td></tr>
<tr><td class="k">Clase A / B / C</td><td><b>A</b> = oferta base (lo principal, hay que asegurarlo) · <b>B</b> = frecuente · <b>C</b> = ocasional.</td></tr>
<tr><td class="k">Grupo etario principal</td><td>La edad que más usa esa prestación. En <span style="color:#008a17;font-weight:700">verde</span> cuando es un grupo prioritario del modelo MAIS (niños 0-4 y adultos mayores 65+).</td></tr>
<tr><td class="k">Jornada principal</td><td>Si esa prestación se hace sobre todo en horario normal, extensión o sábado.</td></tr>
<tr><td class="k">Inasistencia</td><td>Cuánta gente falta a esa prestación.</td></tr>
<tr><td class="k">Recomendación</td><td>Una sugerencia automática: "oferta base", "reforzar recordatorios" (si falta mucha gente), "prioridad MAIS", "revisar jornada".</td></tr>
</tbody></table>
<div class="box tip"><b class="lab">💡 Intensidad por 1.000 inscritos (per cápita)</b> Abajo aparece un recuadro con la "intensidad de uso".
Significa cuánto usa cada grupo de edad su atención, <b>ajustado por cuántas personas de esa edad hay inscritas</b>. Sirve para comparar de forma justa: no es lo mismo 100 citas en un grupo grande que en uno pequeño.</div>
<div class="box ex"><b class="lab">📌 Cómo leerlo</b> Si una prestación es <b>Clase A</b>, con grupo <b>65+</b> y recomendación "prioridad MAIS", significa: <b>ofrécela sí o sí</b>, está dirigida a adultos mayores y es prioritaria para el establecimiento.</div>
<div class="step"><div class="b">3</div><div class="t">Para llevar el detalle a Excel, usa el botón <b>"Exportar catálogo (CSV)"</b> del panel izquierdo.</div></div>
<div class="box tip"><b class="lab">💡 Truco</b> Con <b>"Todos los estamentos"</b> ves un resumen de los 15 profesionales; elige uno para ver su catálogo completo.</div>

<h2 id="s7"><span class="n">9</span>Diccionario de palabras (glosario)</h2>
<table><thead><tr><th>Palabra</th><th>Qué significa, en simple</th><th>Ejemplo</th></tr></thead><tbody>
<tr><td class="k">Cupo</td><td>Un espacio de hora para atender a una persona.</td><td>"Abrir 20 cupos de kinesiología el lunes".</td></tr>
<tr><td class="k">Demanda</td><td>Cuánta gente necesita atención.</td><td>Si piden 100 horas, la demanda es 100.</td></tr>
<tr><td class="k">Inasistencia<br>(no-show)</td><td>Las personas que <b>no llegan</b> a su hora agendada.</td><td>De 100 citadas, faltan 16 → 16% de inasistencia.</td></tr>
<tr><td class="k">Atención esperada</td><td>Las personas que sí llegarían (demanda menos los que faltan).</td><td>100 citadas − 16 que faltan = 84 atendidas.</td></tr>
<tr><td class="k">Estamento</td><td>El tipo de profesional.</td><td>Médico, TENS, Enfermera/o, Matrón(a)…</td></tr>
<tr><td class="k">Prestación</td><td>El tipo de atención que se entrega.</td><td>Un control, una curación, una consulta.</td></tr>
<tr><td class="k">Sobrecupo</td><td>Abrir cupos de más, a propósito, para que no queden espacios vacíos.</td><td>Abrir 110 para asegurar 100 atendidos.</td></tr>
<tr><td class="k">Semana ISO</td><td>Una forma estándar de numerar las semanas del año, del 1 al 52 o 53.</td><td>S1 = primera semana de enero.</td></tr>
<tr><td class="k">Proyección</td><td>Una estimación de lo que podría pasar, basada en lo que ya pasó.</td><td>"Si se repite el 2026, en marzo habrá más demanda".</td></tr>
</tbody></table>

<h2 id="s8"><span class="n">10</span>Ejemplo completo, guiado</h2>
<p><b>Objetivo:</b> "Quiero planificar <b>Kinesiología</b>, esperando un <b>10% más</b> de pacientes, y además
vamos a mandar recordatorios."</p>
<div class="step"><div class="b">1</div><div class="t">En <b>Estamento</b>, elige <b>KINESIOLOGO</b>.</div></div>
<div class="step"><div class="b">2</div><div class="t">Arrastra <b>Crecimiento de demanda</b> hasta <b>+10%</b>.</div></div>
<div class="step"><div class="b">3</div><div class="t">Arrastra <b>Reducción de inasistencia</b> hasta, por ejemplo, <b>+15%</b>
(crees que con recordatorios faltará un 15% menos).</div></div>
<div class="step"><div class="b">4</div><div class="t">Si quieres asegurar atender a todos, <b>enciende "Reponer no-show"</b>.</div></div>
<div class="step"><div class="b">5</div><div class="t">Mira los <b>números de arriba</b> y el <b>gráfico</b>: ya tienes tu plan semana a semana.</div></div>
<div class="step"><div class="b">6</div><div class="t">Haz clic en <b>Exportar CSV</b> y entrégaselo al equipo de agenda.</div></div>
<div class="box tip"><b class="lab">💡 Consejo</b> Prueba combinaciones sin miedo. Nada se daña y siempre puedes
apretar <b>"Reiniciar parámetros"</b>.</div>

<h2 id="s9"><span class="n">11</span>Preguntas frecuentes</h2>
<h3>¿Necesito internet?</h3><p>No. Funciona sola en tu computador.</p>
<h3>¿Puedo romper algo?</h3><p>No. Solo mueves perillas en tu pantalla; los datos originales no se tocan.</p>
<h3>¿Por qué el plan abre más cupos que en 2026 si no cambié nada?</h3>
<p>Porque está encendido "Reponer no-show": abre de más para compensar las faltas. Apágalo y verás los cupos iguales a la demanda.</p>
<h3>¿Estos números son una orden?</h3><p>No. Son una <b>base para decidir</b>. Ajústalos con tu criterio clínico
y con las horas de profesionales que realmente tienes disponibles.</p>
<h3>¿Lo realizado en 2026 es toda la demanda que hubo?</h3>
<p>No. Es lo que <b>alcanzó a tener cupo</b>. La gente que quedó en lista de espera no aparece, así que la
necesidad real pudo ser algo mayor.</p>
<h3>¿Para qué sirve la pestaña "Guía de oferta"?</h3>
<p>La pestaña "Cupos por semana" dice <b>cuántos</b> cupos abrir; la "Guía de oferta" dice <b>qué prestaciones</b>
ofrecer en cada profesional, para quién (edad) y en qué jornada. Son dos preguntas distintas y complementarias.</p>

<h2 id="s10"><span class="n">12</span>Cuidado de los datos</h2>
<div class="box warn"><b class="lab">🔒 Privacidad</b> La herramienta usa datos <b>sumados y anonimizados</b>: no muestra
nombres ni RUT. Aun así, es información de gestión del CESFAM: compártela solo con quien corresponda, por los
canales oficiales.</div>

</div>
<div class="foot">Guía de uso del Planificador de cupos 2027 · CESFAM Tongoy + PSR Guanaqueros · Proyecto AagendAPS ·
Generada el __HOY__. Para imprimir: usa <span class="key">Ctrl/Cmd + P</span> en tu navegador.</div>
</div></body></html>"""


if __name__ == "__main__":
    path = build()
    print("Guía escrita:", path, f"({os.path.getsize(path)//1024} KB)")

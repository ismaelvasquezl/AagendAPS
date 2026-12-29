// =====================================================================================
//  CAPTURAS DEL PLANIFICADOR  —  AagendAPS
//
//  Genera las imágenes PNG que usa la guía de uso (guia_planificador.py):
//  vista general, vista general anotada (4 zonas), panel de parámetros, números (KPIs)
//  y el gráfico. Usa el Chromium + Playwright preinstalados.
//
//  Requisito: haber generado antes salidas/planificador/planificador_cupos.html
//             (python3 planificador.py).
//  Uso:  node capturas_planificador.js
//  Salida: salidas/planificador/img/*.png
// =====================================================================================
const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');

const ROOT = __dirname;
const HTML = 'file://' + path.join(ROOT, 'salidas/planificador/planificador_cupos.html');
const DIR = path.join(ROOT, 'salidas/planificador/img');

(async () => {
  if (!fs.existsSync(path.join(ROOT, 'salidas/planificador/planificador_cupos.html'))) {
    console.error('Falta planificador_cupos.html. Corre primero: python3 planificador.py');
    process.exit(1);
  }
  fs.mkdirSync(DIR, { recursive: true });
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1340, height: 980 }, deviceScaleFactor: 1.6 });
  await p.goto(HTML);
  await p.waitForTimeout(900);

  // vista general + elementos
  await p.screenshot({ path: path.join(DIR, 'overview.png') });
  await p.locator('#viewCupos .kpis').screenshot({ path: path.join(DIR, 'kpis.png') });
  await p.locator('.grid > .panel').screenshot({ path: path.join(DIR, 'panel.png') });
  await p.locator('#viewCupos .chartbox').first().screenshot({ path: path.join(DIR, 'chart.png') });

  // vista general anotada: números de zona sobre cada región
  await p.evaluate(() => {
    const add = (el, n, color) => {
      if (!el) return;
      const r = el.getBoundingClientRect();
      const d = document.createElement('div');
      d.textContent = n;
      d.style.cssText = `position:absolute;z-index:9999;left:${window.scrollX + r.left - 14}px;` +
        `top:${window.scrollY + r.top - 14}px;width:40px;height:40px;border-radius:50%;background:${color};` +
        `color:#fff;font:800 22px system-ui;display:flex;align-items:center;justify-content:center;` +
        `border:3px solid #fff;box-shadow:0 2px 8px rgba(0,0,0,.4)`;
      document.body.appendChild(d);
      el.style.outline = '3px solid ' + color;
      el.style.outlineOffset = '2px';
    };
    const boxes = document.querySelectorAll('.chartbox');
    add(document.querySelector('.grid > .panel'), '1', '#ec4647'); // parámetros
    add(document.querySelector('.kpis'), '2', '#008a17');          // números
    add(boxes[0], '3', '#0b4ea2');                                 // gráfico
    add(boxes[1], '4', '#6d28d9');                                 // tabla
  });
  await p.waitForTimeout(300);
  await p.screenshot({ path: path.join(DIR, 'overview_anotada.png') });

  // --- Pestaña "Guía de oferta" (con un estamento seleccionado) ---
  await p.reload();
  await p.waitForTimeout(700);
  await p.locator('#tabs').screenshot({ path: path.join(DIR, 'tabs.png') });
  await p.click('#tabs button[data-v="oferta"]');
  await p.selectOption('#fEst', 'MEDICO');
  await p.waitForTimeout(600);
  await p.locator('#viewOferta .kpis').screenshot({ path: path.join(DIR, 'oferta_cards.png') });
  await p.locator('#viewOferta .chartbox').first().screenshot({ path: path.join(DIR, 'oferta_catalogo.png') });

  console.log('Capturas generadas en', DIR);
  await b.close();
})();

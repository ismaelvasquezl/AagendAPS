# Bitácora del proyecto AagendAPS

Registro de lo construido para analizar las agendas del CESFAM Tongoy y la Posta de
Salud Rural Guanaqueros. **No contiene datos personales** (solo arquitectura y cifras
agregadas); por eso sí se versiona en GitHub.

> **Importante:** los entregables con datos (Excel, CSV, HTML del dashboard y de la
> proyección) **no están en el repositorio**: contienen RUN y nombres (Ley 19.628 /
> 20.584) y el `.gitignore` los excluye. En GitHub solo vive el **código** que los
> genera. Para verlos: descárgalos desde el chat de Claude, o genéralos tú corriendo
> los scripts (ver `README_USO.md`). GitHub tampoco "ejecuta" HTML: solo muestra el
> código fuente.

---

## Qué se construyó (módulos)

| Orden | Script | Rol | Entregable (se genera en `salidas/`, no en GitHub) |
|-------|--------|-----|-----------------------------------------------------|
| 1 | `procesar_agendas.py` | **OFERTA**: consolida "Hora Profesional v/s Pacientes Atendidos" | `consolidado_agendas.xlsx` / `.csv` |
| 2 | `pipeline_cupos.py` | **DEMANDA**: "Listado de cupos agendados", inasistencia y modelo no-show | `salidas/cupos/*` (métricas, modelo, predicciones) |
| 3 | `percapita.py` | **POBLACIÓN**: tasas por 1.000 inscritos | (hojas dentro de la fusión) |
| 4 | `fusionar.py` | **FUSIÓN**: une oferta + demanda por profesional + población | `fusion_oferta_demanda.xlsx` / `.csv` |
| 5 | `proyeccion_2027.py` | **PROYECCIÓN 2027** de demanda | `proyeccion_demanda_2027.xlsx` + CSV |
| 6 | `dashboard.py` | **DASHBOARD** de gestión (HTML interactivo offline) | `dashboard_gestion.html` |

El puente entre oferta y demanda es el mapeo `RUN ↔ ID_PROFESIONAL ↔ CENTRO ↔ categoría`.

---

## Hitos (cronología)

1. **Consolidación de la oferta.** Los reportes `.xls` eran en realidad HTML; se parsean
   por bloque de profesional. Resultado: 158 filas profesional-centro (112 Tongoy + 46
   Guanaqueros), cuadratura de totales OK, control de calidad completo.
2. **Mapeo de categorías e ID.** Se incorporó `categoria_profesional` e `ID_PROFESIONAL`
   (puente con el informe de cupos). Se detectaron 2 agendas de prueba (URGENCIA, PRUEBA).
3. **Proyecto integrado.** Se adaptó el pipeline de demanda para leer la base `.xlsm`
   (78.297 citas), corrigiendo fechas. Demanda: 68.740 citas resueltas, **15,46%
   inasistencia real**. Modelo no-show HistGBM **AUC-ROC ≈ 0,82** (supera a la línea base).
4. **Población (percápita).** 11.445 inscritos. Tasas de uso por 1.000: mayor intensidad
   en 65+ y 0-4.
5. **Fusión.** Tabla única por profesional: 122 profesionales, 116 con oferta y demanda.
   Reconciliación de centro (`CONSULTORIO TONGOY` = `CESFAM TONGOY`).
6. **Proyección 2027.** Reasignando el patrón real 2026 al calendario 2027:
   **80.111 citas** proyectadas, 67.813 atendidas esperadas, 12.298 no-show. Escenario
   recordatorios (−20% inasistencia): recupera ~2.460 atenciones.
7. **Dashboard de gestión.** HTML autocontenido (Chart.js incrustado, offline) con KPIs,
   filtros por centro/categoría, gráficos, tabla por profesional y botón **Anonimizar**.
8. **Comparación de 4 modelos predictivos.** Sobre `base_limpia.parquet` (68.740 citas
   modelables) se entrenan y comparan **Regresión Logística, Random Forest, HistGradientBoosting
   y XGBoost** (validación cruzada 5-fold). AUC-ROC 0,78–0,83 (XGBoost mejor: 0,827; HistGBM 0,824
   ≈ al 0,82 del pipeline original → consistente). **Acuerdo entre modelos 0,80–0,98**: el patrón
   de inasistencia es real y estable, no artefacto de un método. Entregables: `informe_modelos.html`
   y `Modelos_Inasistencia_APS_Colab.ipynb` (notebook reproducible con datos anonimizados incluidos).
9. **Jornadas laborales.** Clasificación por jornada institucional — Horario normal (Lun-Jue
   08-17, Vie 08-16), Extensión horaria (Lun-Jue 17-20, Vie 16-20) y Sábado (08-14). Inasistencia:
   **normal 14,8% · extensión 20,8% · sábado 24,6%** (extensión y sábado concentran más ausencias).
10. **Controles vs cupos de gestión.** El ranking de fidelidad por prestación ahora muestra hasta 18
    y **excluye los cupos de gestión** (apoyo telefónico, teleconsulta, visita domiciliaria, comité
    GES, interconsulta, ronda, campaña): ahí el registro ≠ agendamiento, por lo que su ~100% no es
    comparable. Lista `GESTION_KW` editable en `analisis_modelos.py`.
11. **Redacción para público no técnico.** Por requerimiento del establecimiento (conocimiento nulo
    en bioestadística), todos los informes, el dashboard y el Colab explican **qué es cada modelo y
    por qué se usa**, y **cada métrica paso a paso** (AUC-ROC, AUC-PR, Brier, LogLoss, validación
    cruzada) con analogías cotidianas.

### Módulos agregados en esta actualización
| Script | Rol | Entregable (en `salidas/`, no en GitHub) |
|--------|-----|-------------------------------------------|
| `analisis_modelos.py` | Entrena/compara 4 modelos + análisis temporal, jornada y controles; gráficos PNG | `salidas/modelos/*` |
| `informe_modelos.py` | Informe HTML pedagógico de la comparación de modelos | `informe_modelos.html` |
| `gen_colab.py` | Genera notebook de Colab con datos anonimizados incluidos | `Modelos_Inasistencia_APS_Colab.ipynb` |
| `presentaciones.py` | Genera 4 presentaciones HTML offline (deck slides) con modo presentador | `salidas/presentaciones/pres_*.html` |
| `planificador.py` | Dashboard interactivo de planificación de cupos 2027 por semana/estamento/prestación | `salidas/planificador/planificador_cupos.html` |
| `guia_planificador.py` | Guía de uso paso a paso del planificador (imprimible, con capturas reales) | `salidas/planificador/guia_uso_planificador.html` |

12. **Presentaciones (4 decks HTML).** Motor de slides autocontenido (sin dependencias): navegación
    por teclado, barra de progreso, vista índice, exportable a PDF y **modo presentador con guión**
    (mensaje clave + guión + tiempo + posibles preguntas por diapositiva). Técnicas aplicadas:
    aserción-evidencia (título = conclusión), números grandes, divisores de sección y narrativa.
    (a) **Ejecutivo** — para jefaturas; (b) **Dashboard** — foco en los 5 estamentos que lideran el
    registro (Médico, TENS, Kinesiólogo, Enfermera/o, Matrón/a); (c) **Modelos** — nivel científico
    explicado en simple; (d) **Planificador** — presenta la herramienta de cupos al equipo (analogías,
    captura real, decisión de reponer no-show, **pestaña Guía de oferta** y uso en la gestión; 15
    diapositivas). Comando: `python3 presentaciones.py`.
13. **Planificador de cupos 2027 (dashboard interactivo).** Dimensiona cupos por **semana ISO del año**,
    estamento y prestación, con lo **realizado en 2026 de fondo** (fantasma). Parámetros en vivo:
    crecimiento de demanda, reducción de inasistencia (recordatorios), sobrecupo y política "reponer
    no-show" (cupos brutos vs netos). Alterna cupos a abrir / atenciones esperadas, resumen por
    estamento y **exportación CSV** (semana×estamento×prestación) que abre en Excel. Chart.js
    vendorizado, offline. Base: patrón semanal de demanda 2026 (línea base, no pronóstico cerrado;
    el realizado 2026 no incluye lista de espera). Comando: `python3 planificador.py`.
    - **Pestaña "Guía de oferta" (qué prestaciones ofertar).** Por categoría profesional, catálogo de
      prestaciones con volumen 2026, **clasificación A/B/C (Pareto)** (oferta base vs. ocasional),
      **grupo etario principal** (resalta prioridad MAIS: 0-4 y 65+), **jornada** donde se concentra,
      inasistencia, **intensidad por 1.000 inscritos (per cápita)** y una recomendación por regla
      (recordatorios si inasistencia ≥20%, prioridad MAIS, revisar jornada). Gráficos de demanda por
      tramo etario y por jornada. Exporta `catalogo_oferta_2027.csv`.
14. **Guía de uso del planificador (pedagógica).** Documento HTML imprimible pensado para un equipo
    **sin conocimientos de estadística ni de informática**: cómo abrir el archivo, las 4 zonas de la
    pantalla, significado de cada número y cada control con ejemplos, **la pestaña Guía de oferta**
    (catálogo por estamento, clase A/B/C, edad, jornada, per cápita), cómo exportar a Excel, glosario
    de palabras y un ejemplo guiado. Incrusta **capturas reales** (incl. una vista anotada). Requiere
    generar antes las imágenes del planificador. Comando: `python3 guia_planificador.py`.

---

## Cómo reproducir todo (resumen)

Requiere Python y los archivos de entrada en `entradas/`. Detalle en `README_USO.md`.

```bash
pip install pandas openpyxl beautifulsoup4 numpy scikit-learn joblib pyarrow matplotlib xgboost

# 1) Oferta + Demanda + Población + Fusión
python3 fusionar.py --ty entradas/TY.xls --gnq entradas/GNQ.xls \
  --cupos entradas/cupos.xlsm --mapeo entradas/mapeo.csv \
  --percapita entradas/percapita.xlsx --con-modelado --out-dir salidas

# 2) Proyección 2027
python3 proyeccion_2027.py --cupos entradas/cupos.xlsm --mapeo entradas/mapeo.csv \
  --percapita entradas/percapita.xlsx --out-dir salidas

# 3) Dashboard + informe ejecutivo
python3 dashboard.py --salidas salidas --out salidas/dashboard_gestion.html
python3 informe.py --salidas salidas --out salidas/informe_ejecutivo.html

# 4) Comparación de 4 modelos + informe + notebook de Colab
python3 analisis_modelos.py --base salidas/cupos/base_limpia.parquet --out salidas/modelos
python3 informe_modelos.py --dir salidas/modelos --out salidas/informe_modelos.html
python3 gen_colab.py --base salidas/cupos/base_limpia.parquet \
  --out salidas/Modelos_Inasistencia_APS_Colab.ipynb

# 5) Presentaciones (3 decks HTML: ejecutivo, dashboard, modelos)
python3 presentaciones.py

# 6) Planificador interactivo de cupos 2027
python3 planificador.py

# 7) Capturas + guía de uso paso a paso del planificador
node capturas_planificador.js
python3 guia_planificador.py
```

Los resultados aparecen en `salidas/`. El dashboard se abre en el navegador.

---

## Privacidad
Los Excel/CSV/HTML contienen RUN y nombres. No subirlos a GitHub ni compartirlos sin
anonimizar. El dashboard trae un botón **Anonimizar** para presentar en pantalla.

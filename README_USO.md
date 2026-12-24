# Consolidador "Hora Profesional v/s Pacientes Atendidos" (APS / MAIS)

Transforma los reportes individualizados por funcionario (uno por establecimiento)
en una base de datos consolidada, normalizada y con control de calidad.

> **Datos sensibles.** Los archivos de entrada y las salidas contienen RUN y nombres
> (Ley 19.628 y Ley 20.584). No los suba a este repositorio ni los comparta sin
> anonimizar. El `.gitignore` ya excluye `entradas/` y `salidas/`.

---

## 0. Mapa del proyecto (integrado OFERTA + DEMANDA + POBLACIÓN)

Tres fuentes complementarias del CESFAM Tongoy / PSR Guanaqueros, unidas en un solo flujo:

| Script | Rol | Fuente |
|--------|-----|--------|
| `procesar_agendas.py` | **OFERTA**: cupos disponibles/bloqueados/libres, % ocupación | "Hora Profesional v/s Pacientes Atendidos" (.xls) |
| `pipeline_cupos.py`   | **DEMANDA**: citas, inasistencia real (no-show), modelo predictivo, demanda diaria | "Listado de cupos agendados" (.xlsm) |
| `percapita.py`        | **POBLACIÓN**: denominador para tasas por 1.000 inscritos | "Percápita por sexo y edad" (.xlsx) |
| `fusionar.py`         | **ORQUESTADOR**: corre los tres y produce la tabla única por profesional + tasas | — |

El puente entre OFERTA y DEMANDA es el **mapeo** `RUN ↔ ID_PROFESIONAL ↔ CENTRO ↔ categoría`.
Cada script corre también por separado. Ver §9 para el flujo integrado.

## 1. Requisitos

- Python 3.10+
- Núcleo (OFERTA): `pandas`, `openpyxl`, `beautifulsoup4`
- Demanda/modelado (`pipeline_cupos.py`): `numpy`, `scikit-learn`, `joblib`; opcionales `pyarrow` (parquet), `lightgbm`, `prophet`

```bash
pip install pandas openpyxl beautifulsoup4 numpy scikit-learn joblib pyarrow
# opcionales para mejor modelo / pronóstico:
pip install lightgbm prophet
```

---

## 2. Uso periódico (cada mes / periodo) — 5 pasos

1. **Descargar** desde el sistema el reporte *Hora Profesional v/s Pacientes Atendidos*
   de cada establecimiento (Tongoy y Guanaqueros). Guárdelos en la carpeta `entradas/`.
   Los archivos llegan como `.xls` pero son HTML: **no los abra y vuelva a guardar en Excel**,
   déjelos tal cual se descargan.
2. **Revisar `CONFIG`** al inicio de `procesar_agendas.py`: que cada ruta en `ENTRADAS`
   apunte al archivo correcto y que la etiqueta `centro` sea la que usted quiere.
   (Normalmente no cambia de un mes a otro.)
3. **Ejecutar**:
   ```bash
   python3 procesar_agendas.py
   ```
   Si el periodo no viene en el archivo, indíquelo:
   ```bash
   python3 procesar_agendas.py --periodo-inicio 2026-01-01 --periodo-fin 2026-01-31
   ```
4. **Revisar la consola**: verifique el bloque *RESUMEN CONTROL DE CALIDAD*
   (cuadratura OK por centro, RUN inválidos, duplicados, diferencias de totales).
5. **Tomar los entregables** de `salidas/`:
   - `consolidado_agendas.xlsx` (8 hojas)
   - `consolidado_agendas.csv` (UTF-8, para base de datos / Power BI)
   y abra la hoja **CONTROL_CALIDAD** antes de usar los datos.

> También puede pasar las rutas por línea de comandos sin tocar `CONFIG`
> (en el mismo orden que `ENTRADAS`):
> ```bash
> python3 procesar_agendas.py \
>   --ruta entradas/TY_....xls \
>   --ruta entradas/GNQ_....xls
> ```

---

## 3. Entregables (hojas del Excel)

| Hoja              | Contenido                                                             |
|-------------------|-----------------------------------------------------------------------|
| `CONSOLIDADO`     | Tabla ancha, 1 fila por profesional/centro (uso directo en Excel).    |
| `FACT_AGENDA`     | Hechos en formato largo: 1 fila por profesional × estado.             |
| `DIM_PROFESIONAL` | Catálogo de profesionales (RUN único) + `id_profesional` + `categoria_profesional`. |
| `DIM_CENTRO`      | Catálogo de establecimientos.                                         |
| `DIM_ESTADO_CITA` | Catálogo de los 5 estados de cita.                                    |
| `DIM_PERIODO`     | Periodo del reporte (año, mes, fechas).                               |
| `INDICADORES`     | Indicadores de gestión calculados (ver §5).                           |
| `CONTROL_CALIDAD` | Trazabilidad completa (ver §6).                                       |

---

## 4. Modelo relacional (3FN) — claves e integridad

```
DIM_CENTRO            DIM_PERIODO              DIM_ESTADO_CITA
-----------           -----------              ---------------
PK id_centro          PK id_periodo            PK id_estado
   nombre_centro         anio                     nombre_estado
                         mes
                         fecha_inicio
                         fecha_fin

DIM_PROFESIONAL
---------------
PK RUN
   id_profesional          (llave puente con "Listado de cupos agendados"; vacía si no hay mapeo)
   nombre
   categoria_profesional   (vacía; se completa con tabla de mapeo, ver §7)

FACT_AGENDA  (grano: periodo × centro × profesional × estado)
-----------
FK id_periodo  -> DIM_PERIODO.id_periodo
FK id_centro   -> DIM_CENTRO.id_centro
FK RUN         -> DIM_PROFESIONAL.RUN
FK id_estado   -> DIM_ESTADO_CITA.id_estado
   cantidad
PK compuesta: (id_periodo, id_centro, RUN, id_estado)
```

**Restricciones de integridad**
- `cantidad >= 0` en `FACT_AGENDA`.
- `RUN` único en `DIM_PROFESIONAL` (un profesional, una fila; aunque atienda en 2 centros).
- Todo `RUN` / `id_centro` / `id_estado` / `id_periodo` de `FACT_AGENDA` debe existir
  en su dimensión (integridad referencial).
- `Total Citas Disponibles` del consolidado = suma de los 5 estados (se recalcula; si
  el total original difiere, se reporta en CONTROL_CALIDAD, **no** se sobrescribe en silencio).
- Un `RUN` puede repetirse en `FACT_AGENDA` entre distintos centros (es correcto);
  se controla que **no** se repita dentro del mismo centro+periodo (duplicado).

---

## 5. Indicadores (hoja INDICADORES)

Todos controlan división por cero (si el denominador es 0, el indicador queda vacío).

| Indicador                 | Fórmula                                             | Lee |
|---------------------------|-----------------------------------------------------|-----|
| **% Asistencia**          | Asistidas / (Asistidas + No Asistidas)              | De las citas efectivamente gestionadas (el paciente vino o no), cuántas se cumplieron. |
| **% Ocupación**           | (Asistidas + No Asistidas + Citadas) / (Total − Bloqueadas) | Qué parte de los cupos **disponibles** (descontando los bloqueados) se usó o comprometió. |
| **% Ausentismo**          | No Asistidas / (Asistidas + No Asistidas)           | Inasistencia del paciente (NSP). Complemento de % Asistencia. |
| **% Horas Bloqueadas**    | Bloqueadas / Total                                  | Proporción de la agenda cerrada/bloqueada. |
| **% Disponibilidad Libre**| Libres / (Total − Bloqueadas)                       | Cupos aún libres sobre la agenda realmente disponible. |

---

## 6. Hoja CONTROL_CALIDAD

Incluye, por sección:
1. Filas leídas y descartadas por archivo/centro + total consolidado.
2. **Cuadratura por centro**: suma de totales original vs. recalculada (debe decir *SÍ*).
3. Nombre de centro: etiqueta usada vs. el texto exacto del archivo.
4. RUN con dígito verificador inválido (módulo 11) — se **conservan**, no se eliminan.
5. RUN *placeholder* / agendas no asociadas a un profesional real (ej. `00000000-0`).
6. Duplicados RUN+CENTRO (según la política configurada).
7. Diferencias de total original vs. recalculado.
8. Conflictos de nombre para un mismo RUN.
9. Valores nulos / `-` convertidos a 0 (con muestra).
10. Estado del mapeo: RUN con/sin categoría y con/sin `ID_PROFESIONAL`.
11. Agendas de prueba / no productivas (categoría `PRUEBA*`, ej. URGENCIA y PRUEBA).

---

## 7. Categoría profesional e ID_PROFESIONAL (tabla de mapeo)

El reporte **no trae** la categoría. Se incorpora con una tabla de mapeo por RUN,
que además puede traer el `ID_PROFESIONAL` (la llave del informe
*"Listado de cupos agendados"*), de modo que ambos reportes se puedan cruzar.

1. Prepare un CSV `entradas/mapeo_categorias.csv`. El separador puede ser `,` o `;`
   (se autodetecta) y la codificación UTF-8. Cabecera reconocida (sin distinguir
   mayúsculas), con `ID_PROFESIONAL` opcional:
   ```csv
   RUN;nombre;categoria_profesional;ID_PROFESIONAL
   17452117-4;RENE ZAMBRA ALLENDE;MEDICO;P-000011
   13214639-K;AIDA GUERRERO CLAVIJO;ASISTENTE SOCIAL;P-000020
   ...
   ```
   Puede partir de la plantilla `mapeo_categorias_PLANTILLA.csv` que el script deja en
   `salidas/` (trae todos los RUN y nombres). Valores `#N/D`, `N/D`, `-` se tratan como vacío.
2. Deje la ruta en `CONFIG["MAPEO_CATEGORIAS"]` (ya viene apuntada) o pásela por
   línea de comandos con `--mapeo RUTA`.
3. Vuelva a ejecutar `python3 procesar_agendas.py`.

Efecto: `DIM_PROFESIONAL` rellena `categoria_profesional` e `id_profesional` por *left join*
sobre el RUN, y la hoja `INDICADORES` agrega las columnas `CATEGORIA` e `ID_PROFESIONAL`
(para analizar por categoría y para el cruce). El mapeo se mantiene de un mes a otro;
solo se agregan los RUN nuevos. Como RUN es la clave, la categoría se propaga a todos
los centros donde atiende el profesional.

> **Cruce con "Listado de cupos agendados".** Si ese informe se consolida con su
> `ID_PROFESIONAL` como llave, puede unirlo a esta base por `ID_PROFESIONAL`
> (o por RUN usando `DIM_PROFESIONAL` como puente RUN ↔ ID_PROFESIONAL).
> Los RUN sin `ID_PROFESIONAL` (`#N/D`) quedan listados en CONTROL_CALIDAD §10
> para completarlos manualmente.

---

## 8. Opciones de configuración (`CONFIG`)

| Clave                 | Descripción |
|-----------------------|-------------|
| `ENTRADAS`            | Lista de `{ruta, centro}` a procesar. |
| `SALIDA_DIR`          | Carpeta de salida. |
| `PERIODO_INICIO/FIN`  | `None` = autodetectar del archivo; o fije `AAAA-MM-DD`. |
| `POLITICA_DUPLICADOS` | `"reportar"` (defecto, no consolida) o `"sumar"` (suma estados por RUN+CENTRO). |
| `MAPEO_CATEGORIAS`    | Ruta al CSV RUN→categoría/ID_PROFESIONAL (`,` o `;`), o `None`. También `--mapeo RUTA`. |

---

## 9. Flujo integrado (OFERTA + DEMANDA + POBLACIÓN) — `fusionar.py`

Un solo comando corre los tres módulos y produce la base fusionada:

```bash
python3 fusionar.py \
  --ty      entradas/TY_HORA_PROFESIONAL_VS_PACIENTE_ATENTIDO.xls \
  --gnq     entradas/GNQ_HORA_PROFESIONAL_VS_PACIENTE_ATENTIDO.xls \
  --cupos   entradas/BBDD_cupos.xlsm \
  --mapeo   entradas/mapeo_categorias.csv \
  --percapita entradas/Percapita_por_sexo_y_edad.xlsx \
  --con-modelado \
  --out-dir salidas
```

- `--percapita` es opcional (agrega población y tasas por 1.000).
- `--con-modelado` corre además el modelo de inasistencia (más lento). Sin él, igual
  se calcula la inasistencia real descriptiva.

Produce en `salidas/`:
- `consolidado_agendas.xlsx` / `.csv` — OFERTA (ver §3).
- `cupos/` — todas las salidas de DEMANDA (auditoría, métricas por estamento/día/bloque/mes,
  `validaciones_resumen.csv`, `modelo_noshow_*.joblib`, `predicciones_ausencia.csv`,
  `demanda_diaria.csv`, `base_limpia.csv/.parquet`, `manifest.json`).
- `fusion_oferta_demanda.xlsx` / `.csv` — la FUSIÓN (hojas descritas abajo).

### Hojas de `fusion_oferta_demanda.xlsx`
- **FUSION_PROFESIONAL**: una fila por profesional (RUN), con lado OFERTA (`of_*`) y lado
  DEMANDA (`dem_*`), más chequeo de reconciliación (`chk_*`) y banderas de cobertura.
- **COBERTURA**: cuántos profesionales están en oferta, en demanda, en ambos, sin ID.
- **POBLACION_EDAD_SEXO** / **RESUMEN_POBLACION**: población inscrita (percápita).
- **TASAS_x1000_EDAD**: tasa de uso de la agenda por 1.000 inscritos, por banda etaria.

### Reconciliación de centros
El reporte de horas usa `CONSULTORIO TONGOY`; el mapeo/cupos usa `CESFAM TONGOY`. Es el
mismo establecimiento: `fusionar.py` lo unifica a un **nombre canónico** (`CESFAM TONGOY`).
Guanaqueros es sector dependiente; el percápita es a nivel establecimiento (no hay per
cápita propio de Guanaqueros), por eso las tasas por 1.000 son a nivel establecimiento.

### Lecturas honestas (de la fuente, no inventadas)
- La base de cupos son **citas registradas**, no la oferta total: por sí sola NO permite
  ocupación ni cupos libres. Esa pieza la aporta `procesar_agendas.py` (OFERTA); por eso
  la fusión es necesaria para tener el cuadro completo.
- `of_No_Asistidas` (oferta) y `dem_no_show` (demanda) miden inasistencia desde dos
  extractos distintos; la columna `chk_dif_inasist` muestra la diferencia para auditarla,
  no se fuerza a cuadrar.
- "Citas por 1.000 inscritos" es una **tasa de uso** (las citas son eventos; la población,
  personas), no una cobertura de personas distintas.

## 10. Uso periódico del flujo integrado (resumen)
1. Deja en `entradas/` los 3 reportes del mes (horas TY, horas GNQ, cupos) y el mapeo.
2. Actualiza el mapeo con los RUN/ID nuevos del mes (ver §7).
3. Corre `python3 fusionar.py ...` (comando de §9).
4. Revisa la hoja COBERTURA y los `chk_*` de FUSION_PROFESIONAL.
5. Usa `fusion_oferta_demanda.csv` en Power BI y los CSV de `cupos/` para el detalle.

---

## 11. Proyección de demanda 2027 — `proyeccion_2027.py`

Proyecta la demanda 2027 reasignando el **patrón real 2026** al calendario 2027.

```bash
python3 proyeccion_2027.py \
  --cupos     entradas/BBDD_cupos.xlsm \
  --mapeo     entradas/mapeo_categorias.csv \
  --percapita entradas/Percapita_por_sexo_y_edad.xlsx \
  --factor-crecimiento 1.0 \
  --reduccion-noshow 0.20 \
  --out-dir salidas
```

Método: promedio de citas por **día operativo** según (mes × día de semana) en 2026
(excluye feriados 2026) → se aplica al calendario 2027 (feriados chilenos 2027 en 0) →
se desagrega por categoría/dispositivo con la mezcla real 2026 y por edad con las tasas
por 1.000 inscritos → se aplica la inasistencia observada (atendidas vs. no-show).

Salida `proyeccion_demanda_2027.xlsx`:
- **SUPUESTOS**: método y límites honestos (es línea base, no pronóstico con tendencia).
- **PROY_MENSUAL**: citas, atendidas esperadas y no-show esperado por mes (+ CSV).
- **PROY_CATEGORIA** / **PROY_DISPOSITIVO**: lo mismo por estamento y por centro.
- **PROY_EDAD**: demanda esperada por banda etaria (tasa de uso 2026 × población). Nota:
  es el **perfil estructural** (suma = base 2026) y puede diferir del total mensual, que
  está reproyectado al calendario 2027 (que tiene más días operativos que el 2026 truncado).
- **ESCENARIOS**: base vs. recordatorios (reduce no-show); muestra capacidad recuperada.
- **PROY_DIARIA_2027**: calendario diario con la citas proyectada por día.

Parámetros clave:
- `--factor-crecimiento` (default 1.0 = sin crecimiento): úselo solo si la dirección fija
  una meta (p. ej. 1.03 = +3%). No se inventa tendencia.
- `--reduccion-noshow` (default 0.20): reducción relativa del no-show del escenario de
  recordatorios.
- Feriados 2027: lista `FERIADOS_2027` editable dentro del script (verificar movibles).

> Es una proyección de citas **agendadas**, no de demanda insatisfecha / lista de espera.
> La población per cápita es a nivel establecimiento (incluye el sector Guanaqueros).

---

## 12. Dashboard de gestión — `dashboard.py`

Genera un **HTML autocontenido** (Chart.js incrustado, 100% offline) que se abre en el
navegador, sin servidor ni dependencias.

```bash
python3 dashboard.py --salidas salidas --out salidas/dashboard_gestion.html
```

Lee `fusion_oferta_demanda.xlsx` y `proyeccion_demanda_2027.xlsx` (correr antes
`fusionar.py` y `proyeccion_2027.py`). Incluye:
- **KPIs**: profesionales, cupos disponibles, % ocupación, inasistencia real, citas.
- **Filtros**: centro y categoría (actualizan KPIs, gráficos de estamento y tabla).
- **Gráficos**: % ocupación e inasistencia por estamento, composición de la agenda,
  tasa de uso por 1.000 inscritos por edad, y proyección 2027 por mes (atendidas +
  no-show + % inasistencia).
- **Tabla por profesional** ordenable (oferta + demanda).
- **Botón "Anonimizar"**: oculta RUN y nombre para presentar en pantalla o compartir
  sin exponer datos personales (Ley 19.628 / 20.584).

La librería Chart.js va incrustada desde `vendor/chart.umd.min.js` (MIT); si no existe,
`dashboard.py` cae a CDN automáticamente. El HTML generado contiene datos sensibles:
el `.gitignore` lo excluye del repositorio.

**Diseño y accesibilidad.** Cada KPI y gráfico incluye un panel desplegable
*"¿Qué significa?"* con la lectura técnica y una analogía simple. La paleta usa
colores de estado validados para daltonismo (verde=asistencia, rojo=inasistencia,
ámbar=citadas, pizarra=bloqueadas, azul=libres) y todos los estados van con etiqueta,
no solo color. Los gráficos usan un solo eje (sin doble escala). Para exportar a PDF:
abrir en el navegador y usar Imprimir → Guardar como PDF (hay estilos de impresión).

---

## 13. Informe ejecutivo + glosario — `informe.py`

```bash
python3 informe.py --salidas salidas --out salidas/informe_ejecutivo.html
```

Genera un HTML imprimible con resumen ejecutivo, cada resultado explicado en lenguaje
técnico + analogía, glosario estadístico y metodología/límites. Usa solo cifras
**agregadas** (sin RUN/nombres), por lo que es seguro compartir e imprimir a PDF.

---

## 14. Identidad institucional (marca)

Tanto `dashboard.py` como `informe.py` llevan una cabecera con la identidad del
establecimiento. Es **configurable por línea de comandos** (sin tocar el código):

```bash
python3 dashboard.py --salidas salidas \
  --logo entradas/logo_cesfam.png \
  --marca-servicio "Servicio de Salud Coquimbo" \
  --marca-establecimientos "CESFAM Tongoy + PSR Guanaqueros" \
  --marca-color "#0b4ea2" --marca-color2 "#00857a"
```

- `--logo`: ruta a un PNG/JPG/SVG; se **incrusta** en el HTML (queda offline). Sin
  logo se muestra un distintivo genérico (no es un emblema oficial).
- `--marca-color` / `--marca-color2`: color primario (cabecera, títulos, acentos) y
  color de acento (franja superior). Reemplázalos por los hex oficiales.
- `--marca-servicio` / `--marca-establecimientos`: textos de la cabecera.

Los mismos parámetros existen en `informe.py`. Los valores por defecto son una
identidad APS genérica de la Región de Coquimbo; entrega el logo y los colores
oficiales para dejarla exacta.

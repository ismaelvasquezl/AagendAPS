# Consolidador "Hora Profesional v/s Pacientes Atendidos" (APS / MAIS)

Transforma los reportes individualizados por funcionario (uno por establecimiento)
en una base de datos consolidada, normalizada y con control de calidad.

> **Datos sensibles.** Los archivos de entrada y las salidas contienen RUN y nombres
> (Ley 19.628 y Ley 20.584). No los suba a este repositorio ni los comparta sin
> anonimizar. El `.gitignore` ya excluye `entradas/` y `salidas/`.

---

## 1. Requisitos

- Python 3.10+
- Paquetes: `pandas`, `openpyxl`, `beautifulsoup4`

```bash
pip install pandas openpyxl beautifulsoup4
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
| `DIM_PROFESIONAL` | Catálogo de profesionales (RUN único) + `categoria_profesional`.      |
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
10. Estado del mapeo de categorías profesionales.

---

## 7. Agregar la categoría profesional (sin rehacer el proceso)

El reporte **no trae** la categoría. Para incorporarla:

1. Cree un CSV `entradas/mapeo_categorias.csv` (UTF-8) con cabecera:
   ```csv
   RUN,categoria_profesional
   17452117-4,Médico
   13214639-K,Enfermera/o
   ...
   ```
   Puede partir de la plantilla `mapeo_categorias_PLANTILLA.csv` que el script deja en
   `salidas/` (ya viene con todos los RUN y nombres; solo complete la 3ª columna).
   Categorías sugeridas: Médico, Enfermera/o, Matrón/a, Nutricionista, Psicólogo/a,
   Kinesiólogo/a, TENS, Odontólogo/a, Asistente Social, etc.
2. Deje la ruta en `CONFIG["MAPEO_CATEGORIAS"]` (ya viene apuntada a ese archivo).
3. Vuelva a ejecutar `python3 procesar_agendas.py`.

La columna `categoria_profesional` de `DIM_PROFESIONAL` se rellena por *left join* sobre
el RUN. El archivo de mapeo se mantiene de un mes a otro; solo se agregan los RUN nuevos.
Como RUN es la clave, la categoría se propaga a todos los centros donde atiende el profesional.

---

## 8. Opciones de configuración (`CONFIG`)

| Clave                 | Descripción |
|-----------------------|-------------|
| `ENTRADAS`            | Lista de `{ruta, centro}` a procesar. |
| `SALIDA_DIR`          | Carpeta de salida. |
| `PERIODO_INICIO/FIN`  | `None` = autodetectar del archivo; o fije `AAAA-MM-DD`. |
| `POLITICA_DUPLICADOS` | `"reportar"` (defecto, no consolida) o `"sumar"` (suma estados por RUN+CENTRO). |
| `MAPEO_CATEGORIAS`    | Ruta al CSV RUN→categoría, o `None`. |

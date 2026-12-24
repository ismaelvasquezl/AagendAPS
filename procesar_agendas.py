# -*- coding: utf-8 -*-
"""
========================================================================
 CONSOLIDADOR — "Hora Profesional v/s Pacientes Atendidos" (APS / MAIS)
========================================================================
Transforma los reportes individualizados por funcionario (exportados como
.xls pero que en realidad son HTML) de uno o varios establecimientos en:

  1. Una tabla CONSOLIDADA (formato ancho, una fila por profesional/centro).
  2. Un modelo relacional normalizado (3FN): DIM_CENTRO, DIM_PROFESIONAL,
     DIM_ESTADO_CITA, DIM_PERIODO y FACT_AGENDA (formato largo).
  3. Una vista de INDICADORES de gestión APS.
  4. Una hoja de CONTROL_CALIDAD con toda la trazabilidad.

Salidas: un Excel multi-hoja + un CSV UTF-8 del consolidado.

El script es REUTILIZABLE: cada mes/periodo basta con volver a apuntar a los
archivos nuevos (por CONFIG al inicio o por argumentos de línea de comandos),
sin tocar el código.

Datos sensibles (RUN y nombres): Ley 19.628 y Ley 20.584. Los entregables
contienen datos personales; manéjelos con cuidado y anonimícelos antes de
compartirlos fuera del equipo tratante.

Autor: Ingeniería de datos APS. Uso interno CESFAM.
========================================================================
"""

from __future__ import annotations

import argparse
import logging
import os
import re
import sys
from dataclasses import dataclass, field
from datetime import date, datetime

import pandas as pd
from bs4 import BeautifulSoup

# ======================================================================
# 1) CONFIGURACIÓN  (editar aquí si no se usan argumentos de línea de comandos)
# ======================================================================

CONFIG = {
    # Lista de establecimientos a procesar en esta corrida.
    #   ruta          : archivo .xls (HTML) descargado del sistema.
    #   centro        : etiqueta EXACTA que debe quedar en la columna CENTRO.
    "ENTRADAS": [
        {
            "ruta": "entradas/TY_HORA_PROFESIONAL_VS_PACIENTE_ATENTIDO.xls",
            "centro": "CONSULTORIO TONGOY",
        },
        {
            "ruta": "entradas/GNQ_HORA_PROFESIONAL_VS_PACIENTE_ATENTIDO.xls",
            "centro": "POSTA SALUD RURAL GUANAQUEROS",
        },
    ],

    # Carpeta donde se escriben los entregables.
    "SALIDA_DIR": "salidas",

    # Nombres de archivos de salida.
    "SALIDA_XLSX": "consolidado_agendas.xlsx",
    "SALIDA_CSV": "consolidado_agendas.csv",

    # Periodo. Dejar en None para AUTODETECTAR desde el encabezado del reporte
    #   ("Fecha : 01/01/2026 al 22/12/2026"). Si no se detecta, se exige
    #   indicarlo por parámetro (--periodo-inicio / --periodo-fin).
    "PERIODO_INICIO": None,   # ej. "2026-01-01"
    "PERIODO_FIN": None,      # ej. "2026-12-22"

    # Política ante RUN+CENTRO duplicados (un profesional con varias agendas):
    #   "reportar"  -> NO consolida; deja las filas separadas y las lista en QC (DEFECTO).
    #   "sumar"     -> suma los estados por RUN+CENTRO en una sola fila.
    "POLITICA_DUPLICADOS": "reportar",

    # (Opcional) Tabla de mapeo RUN -> categoría profesional (+ ID_PROFESIONAL).
    # Si el archivo existe, se usa para rellenar DIM_PROFESIONAL SIN rehacer el proceso.
    # Separador autodetectado (',' o ';'). Cabecera flexible; columnas reconocidas:
    #   RUN, categoria_profesional, ID_PROFESIONAL (esta última opcional).
    #   Ej:  17452117-4;Médico;P-000011
    # ID_PROFESIONAL es la llave del informe "Listado de cupos agendados": permite
    # cruzar ambos reportes. Valores "#N/D", "N/D", "-" se tratan como vacío.
    # Dejar en None para no aplicar mapeo.
    "MAPEO_CATEGORIAS": "entradas/mapeo_categorias.csv",
}

# Marcadores de valor nulo que pueden venir en la tabla de mapeo.
NULOS_MAPEO = {"", "#N/D", "N/D", "#N/A", "N/A", "NAN", "NA", "-", "--"}

# Categorías que identifican agendas de prueba / no productivas.
PREFIJOS_PRUEBA = ("PRUEBA",)

# --- Constantes de dominio (no cambian entre periodos) ---------------

# Estados de cita, en el orden del reporte. El primero es el TOTAL original.
ESTADO_TOTAL = "Total Citas Disponibles"
ESTADOS = ["No Asistidas", "Asistidas", "Citadas", "Bloqueadas", "Libres"]
FILAS_BLOQUE = [ESTADO_TOTAL] + ESTADOS  # las 6 filas de cada bloque

# Orden EXACTO de columnas del consolidado ancho.
COLS_CONSOLIDADO = [
    "CENTRO", "RUN", "NOMBRE", "Total Citas Disponibles",
    "No Asistidas", "Asistidas", "Citadas", "Bloqueadas", "Libres",
]

# RUN marcador de agendas que NO corresponden a un profesional real
# (p. ej. "00000000-0 URGENCIA URGENCIA ...").
RUN_PLACEHOLDER = {"00000000-0"}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("agendas")


# ======================================================================
# 2) ESTRUCTURAS AUXILIARES
# ======================================================================

@dataclass
class Registro:
    """Un bloque leído del reporte (un profesional en un centro)."""
    centro: str
    run_crudo: str
    nombre_crudo: str
    run: str = ""
    nombre: str = ""
    run_valido: bool | None = None
    es_placeholder: bool = False
    # valores por estado (enteros ya limpios)
    valores: dict = field(default_factory=dict)
    total_original: int = 0
    total_recalculado: int = 0
    # trazabilidad de limpieza
    nulos_convertidos: list = field(default_factory=list)


@dataclass
class QC:
    """Acumulador de métricas de control de calidad."""
    filas_por_archivo: dict = field(default_factory=dict)       # centro -> bloques leídos
    descartadas_por_archivo: dict = field(default_factory=dict) # centro -> filas descartadas
    run_invalidos: list = field(default_factory=list)           # (centro, run, nombre)
    run_placeholder: list = field(default_factory=list)         # (centro, run, nombre)
    duplicados: list = field(default_factory=list)              # (centro, run, nombre, veces)
    dif_totales: list = field(default_factory=list)             # (centro, run, orig, recalc, dif)
    nulos_a_cero: list = field(default_factory=list)            # (centro, run, estado, valor_original)
    conflictos_nombre: list = field(default_factory=list)       # (run, nombre_a, nombre_b)
    centro_nombre_original: dict = field(default_factory=dict)  # etiqueta_usada -> nombre_en_archivo
    cuadratura_centro: list = field(default_factory=list)       # (centro, suma_orig, suma_recalc, ok)
    categorias_mapeadas: tuple | None = None                    # (con_categoria, sin_categoria)
    ids_mapeados: tuple | None = None                           # (con_id, sin_id)
    agendas_prueba: list = field(default_factory=list)          # (run, nombre, categoria)


# ======================================================================
# 3) FUNCIONES DE LIMPIEZA Y VALIDACIÓN
# ======================================================================

# Separa "17.452.117-4 (R.U.N.)- RENE ZAMBRA ALLENDE" en RUN y NOMBRE.
# Tolerante a variaciones de puntos/espacios en "(R.U.N.)" y al separador "-".
_RE_HEADER = re.compile(
    r"^\s*(?P<run>.*?)\s*\(\s*R\.?\s*U\.?\s*N\.?\s*\)\s*-?\s*(?P<nombre>.*?)\s*$",
    re.IGNORECASE,
)


def separar_run_nombre(texto: str) -> tuple[str, str]:
    """Devuelve (run_crudo, nombre_crudo) desde el encabezado del bloque."""
    m = _RE_HEADER.match(texto or "")
    if not m:
        return "", (texto or "").strip()
    return m.group("run").strip(), m.group("nombre").strip()


def normalizar_run(run_crudo: str) -> str:
    """Normaliza a formato sin puntos, con guion y K mayúscula. Ej: 17452117-4."""
    if not run_crudo:
        return ""
    s = run_crudo.upper()
    s = re.sub(r"[^0-9K]", "", s)          # deja solo dígitos y K
    if len(s) < 2:
        return s
    cuerpo, dv = s[:-1], s[-1]
    return f"{cuerpo}-{dv}"


def dv_modulo11(cuerpo: str) -> str:
    """Calcula el dígito verificador (módulo 11) de un cuerpo de RUN."""
    suma, factor = 0, 2
    for d in reversed(cuerpo):
        suma += int(d) * factor
        factor = 2 if factor == 7 else factor + 1
    resto = 11 - (suma % 11)
    if resto == 11:
        return "0"
    if resto == 10:
        return "K"
    return str(resto)


def validar_run(run_norm: str) -> bool:
    """Valida el dígito verificador del RUN ya normalizado (cuerpo-DV)."""
    if not run_norm or "-" not in run_norm:
        return False
    cuerpo, dv = run_norm.split("-", 1)
    if not cuerpo.isdigit() or len(dv) != 1:
        return False
    return dv_modulo11(cuerpo) == dv.upper()


def normalizar_nombre(nombre_crudo: str) -> str:
    """Mayúsculas, sin espacios dobles ni bordes; conserva tildes y Ñ."""
    s = (nombre_crudo or "").strip().upper()
    s = re.sub(r"\s+", " ", s)
    return s


def _limpiar_valor_mapeo(x) -> str:
    """Normaliza un valor de la tabla de mapeo; '#N/D', '-', etc. -> ''."""
    s = str(x).strip()
    return "" if s.upper() in NULOS_MAPEO else s


def cargar_mapeo(ruta: str):
    """
    Lee la tabla de mapeo RUN -> (categoría, id_profesional).
    - Autodetecta el separador (',' o ';').
    - Reconoce columnas por nombre, sin distinguir mayúsculas: 'RUN',
      'categoria_profesional', 'ID_PROFESIONAL' (esta última opcional).
    Devuelve (mapa_categoria, mapa_id) con el RUN normalizado como llave,
    o (None, None) si el archivo no tiene las columnas mínimas.
    """
    try:
        mp = pd.read_csv(ruta, sep=None, engine="python",
                         dtype=str, encoding="utf-8-sig").fillna("")
    except UnicodeDecodeError:
        mp = pd.read_csv(ruta, sep=None, engine="python",
                         dtype=str, encoding="latin-1").fillna("")
    # localizar columnas por nombre (case-insensitive)
    cols = {c.strip().lower(): c for c in mp.columns}
    col_run = cols.get("run")
    col_cat = cols.get("categoria_profesional") or cols.get("categoria")
    col_id = cols.get("id_profesional") or cols.get("id")
    if not col_run or not col_cat:
        log.warning("El mapeo %s no tiene columnas 'RUN' y 'categoria_profesional'; se omite.",
                    ruta)
        return None, None
    mp["_run"] = mp[col_run].map(normalizar_run)
    mapa_cat = {r: _limpiar_valor_mapeo(c)
                for r, c in zip(mp["_run"], mp[col_cat]) if r}
    if col_id:
        mapa_id = {r: _limpiar_valor_mapeo(i)
                   for r, i in zip(mp["_run"], mp[col_id]) if r}
    else:
        mapa_id = {}
    return mapa_cat, mapa_id


def a_entero(valor, trazar: list, ctx: tuple) -> int:
    """
    Convierte a entero. Vacío, '-', None o NaN -> 0 (y lo registra en 'trazar').
    Elimina separadores de miles ('.') y cualquier caracter no numérico.
    """
    original = valor
    if valor is None:
        trazar.append((*ctx, repr(original)))
        return 0
    s = str(valor).strip()
    if s == "" or s in {"-", "--"} or s.lower() == "nan":
        trazar.append((*ctx, repr(original)))
        return 0
    limpio = re.sub(r"[^\d-]", "", s)  # quita '.', '%', espacios, etc.
    if limpio in {"", "-"}:
        trazar.append((*ctx, repr(original)))
        return 0
    try:
        return int(limpio)
    except ValueError:
        trazar.append((*ctx, repr(original)))
        return 0


# ======================================================================
# 4) LECTURA Y PARSEO DEL REPORTE (HTML con extensión .xls)
# ======================================================================

_RE_ESRUN = re.compile(r"\(\s*R\.?\s*U\.?\s*N\.?\s*\)", re.IGNORECASE)
_RE_FECHA = re.compile(r"(\d{2}/\d{2}/\d{4})\s*al\s*(\d{2}/\d{2}/\d{4})", re.IGNORECASE)


def leer_html(ruta: str) -> BeautifulSoup:
    """Lee el archivo tolerando BOM y lo entrega como árbol BeautifulSoup."""
    with open(ruta, "r", encoding="utf-8-sig", errors="replace") as fh:
        return BeautifulSoup(fh.read(), "html.parser")


def detectar_periodo(soup: BeautifulSoup) -> tuple[date, date] | None:
    """Extrae (fecha_inicio, fecha_fin) del encabezado 'Fecha: dd/mm/aaaa al dd/mm/aaaa'."""
    texto = " ".join(s.strip() for s in soup.stripped_strings)
    m = _RE_FECHA.search(texto)
    if not m:
        return None
    ini = datetime.strptime(m.group(1), "%d/%m/%Y").date()
    fin = datetime.strptime(m.group(2), "%d/%m/%Y").date()
    return ini, fin


def detectar_centro_en_archivo(soup: BeautifulSoup) -> str:
    """Devuelve el nombre de centro tal como aparece en el archivo (encabezado 'Centro:')."""
    strings = [s.strip() for s in soup.stripped_strings]
    for i, s in enumerate(strings):
        if s.lower() == "centro":
            # patrón: 'Centro' ':' '<nombre>'
            for j in range(i + 1, min(i + 4, len(strings))):
                if strings[j] != ":":
                    return strings[j]
    return ""


def parsear_bloques(soup: BeautifulSoup, centro: str, qc: QC) -> list[Registro]:
    """
    Recorre el documento en orden y arma un Registro por cada bloque
    'XXXX (R.U.N.)- NOMBRE' seguido de sus 6 filas de estado.
    Excluye encabezados repetidos, totales y filas vacías (solo captura bloques válidos).
    """
    strings = [re.sub(r"\s+", " ", str(s)).strip() for s in soup.stripped_strings]
    registros: list[Registro] = []
    leidos = 0
    descartados = 0
    actual: Registro | None = None

    i = 0
    while i < len(strings):
        s = strings[i]
        if _RE_ESRUN.search(s):
            # Nuevo bloque de profesional
            run_crudo, nombre_crudo = separar_run_nombre(s)
            actual = Registro(centro=centro, run_crudo=run_crudo, nombre_crudo=nombre_crudo)
            registros.append(actual)
            leidos += 1
        elif actual is not None and s in FILAS_BLOQUE:
            # El valor (conteo) es la cadena inmediatamente siguiente; luego viene el %.
            valor = strings[i + 1] if i + 1 < len(strings) else None
            entero = a_entero(valor, actual.nulos_convertidos, (centro, actual.run_crudo, s))
            if s == ESTADO_TOTAL:
                actual.total_original = entero
            else:
                actual.valores[s] = entero
            i += 1  # saltar el valor consumido
        i += 1

    # Completar/limpiar cada registro
    for r in registros:
        r.run = normalizar_run(r.run_crudo)
        r.nombre = normalizar_nombre(r.nombre_crudo)
        r.run_valido = validar_run(r.run)
        r.es_placeholder = r.run in RUN_PLACEHOLDER
        # asegurar los 5 estados presentes (si faltara alguno -> 0 trazado)
        for e in ESTADOS:
            if e not in r.valores:
                a_entero(None, r.nulos_convertidos, (r.centro, r.run_crudo, e))
                r.valores[e] = 0
        r.total_recalculado = sum(r.valores[e] for e in ESTADOS)

    qc.filas_por_archivo[centro] = leidos
    qc.descartadas_por_archivo[centro] = descartados
    log.info("  %s: %d bloques de profesional leídos.", centro, leidos)
    return registros


# ======================================================================
# 5) CONSTRUCCIÓN DE TABLAS
# ======================================================================

def aplicar_duplicados(registros: list[Registro], politica: str, qc: QC) -> list[Registro]:
    """Detecta duplicados RUN+CENTRO. Reporta siempre; consolida solo si política='sumar'."""
    from collections import defaultdict
    grupos = defaultdict(list)
    for r in registros:
        grupos[(r.centro, r.run)].append(r)

    for (centro, run), items in grupos.items():
        if len(items) > 1:
            qc.duplicados.append((centro, run, items[0].nombre, len(items)))

    if politica != "sumar":
        return registros  # dejar separados (defecto)

    # Consolidar sumando estados por RUN+CENTRO
    consolidados = []
    for (centro, run), items in grupos.items():
        if len(items) == 1:
            consolidados.append(items[0])
            continue
        base = items[0]
        for e in ESTADOS:
            base.valores[e] = sum(it.valores[e] for it in items)
        base.total_original = sum(it.total_original for it in items)
        base.total_recalculado = sum(base.valores[e] for e in ESTADOS)
        for it in items[1:]:
            base.nulos_convertidos.extend(it.nulos_convertidos)
        consolidados.append(base)
    return consolidados


def construir_consolidado(registros: list[Registro], qc: QC) -> pd.DataFrame:
    """Tabla ancha en el orden exacto solicitado + registro de QC por fila."""
    filas = []
    for r in registros:
        # QC: RUN inválido / placeholder / diferencia de totales
        if r.es_placeholder:
            qc.run_placeholder.append((r.centro, r.run, r.nombre))
        elif not r.run_valido:
            qc.run_invalidos.append((r.centro, r.run, r.nombre))
        if r.total_original != r.total_recalculado:
            qc.dif_totales.append(
                (r.centro, r.run, r.total_original, r.total_recalculado,
                 r.total_original - r.total_recalculado)
            )
        for (c, run, estado, valor) in r.nulos_convertidos:
            qc.nulos_a_cero.append((c, run, estado, valor))

        filas.append({
            "CENTRO": r.centro,
            "RUN": r.run,
            "NOMBRE": r.nombre,
            # Total recalculado = suma de los 5 estados (fuente de verdad).
            "Total Citas Disponibles": r.total_recalculado,
            "No Asistidas": r.valores["No Asistidas"],
            "Asistidas": r.valores["Asistidas"],
            "Citadas": r.valores["Citadas"],
            "Bloqueadas": r.valores["Bloqueadas"],
            "Libres": r.valores["Libres"],
        })
    df = pd.DataFrame(filas, columns=COLS_CONSOLIDADO)
    df = df.sort_values(["CENTRO", "NOMBRE"], kind="stable").reset_index(drop=True)
    return df


def construir_dimensiones_y_fact(df: pd.DataFrame, periodo: dict, qc: QC):
    """Genera DIM_CENTRO, DIM_PROFESIONAL, DIM_ESTADO_CITA, DIM_PERIODO y FACT_AGENDA (largo)."""
    # DIM_CENTRO
    centros = sorted(df["CENTRO"].unique())
    dim_centro = pd.DataFrame(
        {"id_centro": range(1, len(centros) + 1), "nombre_centro": centros}
    )
    mapa_centro = dict(zip(dim_centro["nombre_centro"], dim_centro["id_centro"]))

    # DIM_PROFESIONAL (RUN único). categoria_profesional queda vacía a propósito.
    prof = df[["RUN", "NOMBRE"]].drop_duplicates()
    # Detectar conflictos de nombre para un mismo RUN
    for run, grp in prof.groupby("RUN"):
        nombres = grp["NOMBRE"].unique()
        if len(nombres) > 1:
            qc.conflictos_nombre.append((run, nombres[0], " | ".join(nombres[1:])))
    dim_prof = (
        prof.groupby("RUN", as_index=False)
        .agg(nombre=("NOMBRE", "first"))
        .sort_values("RUN")
        .reset_index(drop=True)
    )
    dim_prof["id_profesional"] = ""         # llave puente con "Listado de cupos agendados"
    dim_prof["categoria_profesional"] = ""  # columna lista para completar después

    # (Opcional) rellenar categoría e id_profesional desde la tabla de mapeo.
    ruta_mapeo = CONFIG.get("MAPEO_CATEGORIAS")
    if ruta_mapeo and os.path.isfile(ruta_mapeo):
        mapa_cat, mapa_id = cargar_mapeo(ruta_mapeo)
        if mapa_cat is not None:
            dim_prof["categoria_profesional"] = dim_prof["RUN"].map(mapa_cat).fillna("")
            dim_prof["id_profesional"] = dim_prof["RUN"].map(mapa_id).fillna("")
            con_cat = int((dim_prof["categoria_profesional"] != "").sum())
            con_id = int((dim_prof["id_profesional"] != "").sum())
            n = len(dim_prof)
            qc.categorias_mapeadas = (con_cat, n - con_cat)
            qc.ids_mapeados = (con_id, n - con_id)
            # Agendas de prueba (según categoría)
            for _, r in dim_prof.iterrows():
                if str(r["categoria_profesional"]).upper().startswith(PREFIJOS_PRUEBA):
                    qc.agendas_prueba.append((r["RUN"], r["nombre"], r["categoria_profesional"]))
            log.info("Mapeo aplicado desde %s: %d/%d con categoría, %d/%d con ID_PROFESIONAL, "
                     "%d agenda(s) de prueba.",
                     ruta_mapeo, con_cat, n, con_id, n, len(qc.agendas_prueba))

    # Orden de columnas de DIM_PROFESIONAL
    dim_prof = dim_prof[["RUN", "id_profesional", "nombre", "categoria_profesional"]]

    # DIM_ESTADO_CITA (los 5 estados que componen la agenda)
    dim_estado = pd.DataFrame(
        {"id_estado": range(1, len(ESTADOS) + 1), "nombre_estado": ESTADOS}
    )
    mapa_estado = dict(zip(dim_estado["nombre_estado"], dim_estado["id_estado"]))

    # DIM_PERIODO
    dim_periodo = pd.DataFrame([{
        "id_periodo": periodo["id_periodo"],
        "anio": periodo["anio"],
        "mes": periodo["mes"],
        "fecha_inicio": periodo["fecha_inicio"],
        "fecha_fin": periodo["fecha_fin"],
    }])

    # FACT_AGENDA (formato largo)
    largo = df.melt(
        id_vars=["CENTRO", "RUN"],
        value_vars=ESTADOS,
        var_name="nombre_estado",
        value_name="cantidad",
    )
    largo["id_periodo"] = periodo["id_periodo"]
    largo["id_centro"] = largo["CENTRO"].map(mapa_centro)
    largo["id_estado"] = largo["nombre_estado"].map(mapa_estado)
    fact = largo[["id_periodo", "id_centro", "RUN", "id_estado", "cantidad"]].copy()
    fact = fact.sort_values(["id_centro", "RUN", "id_estado"]).reset_index(drop=True)

    return dim_centro, dim_prof, dim_estado, dim_periodo, fact


def construir_indicadores(df: pd.DataFrame, dim_prof: pd.DataFrame) -> pd.DataFrame:
    """Indicadores de gestión APS, con control de divisiones por cero.

    Se enriquece con categoria_profesional e id_profesional (desde DIM_PROFESIONAL)
    para permitir análisis por categoría y el cruce con el informe de cupos agendados.
    """
    def pct(num, den):
        return round(100.0 * num / den, 2) if den else None

    cat_por_run = dict(zip(dim_prof["RUN"], dim_prof["categoria_profesional"]))
    id_por_run = dict(zip(dim_prof["RUN"], dim_prof["id_profesional"]))

    filas = []
    for _, r in df.iterrows():
        na, asi = r["No Asistidas"], r["Asistidas"]
        cit, blo, lib = r["Citadas"], r["Bloqueadas"], r["Libres"]
        total = r["Total Citas Disponibles"]
        gestionadas = asi + na            # base de asistencia/ausentismo
        base_ocup = total - blo           # cupos efectivamente disponibles (sin bloqueos)
        filas.append({
            "CENTRO": r["CENTRO"],
            "RUN": r["RUN"],
            "ID_PROFESIONAL": id_por_run.get(r["RUN"], ""),
            "NOMBRE": r["NOMBRE"],
            "CATEGORIA": cat_por_run.get(r["RUN"], ""),
            "Total": total,
            "% Asistencia": pct(asi, gestionadas),
            "% Ocupacion": pct(asi + na + cit, base_ocup),
            "% Ausentismo": pct(na, gestionadas),
            "% Horas Bloqueadas": pct(blo, total),
            "% Disponibilidad Libre": pct(lib, base_ocup),
        })
    return pd.DataFrame(filas)


def construir_control_calidad(df: pd.DataFrame, originales: dict, qc: QC) -> pd.DataFrame:
    """Hoja CONTROL_CALIDAD: métricas, hallazgos y cuadratura por centro."""
    bloques = []

    def seccion(titulo, filas):
        bloques.append({"SECCION": titulo, "DETALLE": "", "VALOR": ""})
        for det, val in filas:
            bloques.append({"SECCION": "", "DETALLE": str(det), "VALOR": str(val)})
        bloques.append({"SECCION": "", "DETALLE": "", "VALOR": ""})

    # Resumen de lectura
    seccion("1) FILAS LEÍDAS Y DESCARTADAS POR ARCHIVO/CENTRO",
            [(f"{c}  (leídas)", n) for c, n in qc.filas_por_archivo.items()]
            + [(f"{c}  (descartadas)", qc.descartadas_por_archivo.get(c, 0))
               for c in qc.filas_por_archivo]
            + [("TOTAL filas en consolidado", len(df))])

    # Cuadratura: suma por centro recalculada vs total original del archivo
    cuad = []
    for centro, so, sr in qc.cuadratura_centro:
        cuad.append((f"{centro}  suma TOTAL original", so))
        cuad.append((f"{centro}  suma TOTAL recalculada", sr))
        cuad.append((f"{centro}  cuadra", "SÍ" if so == sr else "NO ⚠"))
    seccion("2) CUADRATURA POR CENTRO (suma original vs recalculada)", cuad)

    # Nombre de centro: etiqueta usada vs texto del archivo
    seccion("3) NOMBRE DE CENTRO (etiqueta usada vs archivo original)",
            [(f"{etq}", f"archivo dice: '{orig}'")
             for etq, orig in qc.centro_nombre_original.items()])

    # RUN inválidos
    seccion("4) RUN CON DÍGITO VERIFICADOR INVÁLIDO (se conservan, no se eliminan)",
            [(f"{c} | {run}", nom) for (c, run, nom) in qc.run_invalidos] or [("(ninguno)", "")])

    # RUN placeholder (agendas no asociadas a un profesional real)
    seccion("5) RUN PLACEHOLDER / AGENDA NO-PROFESIONAL (revisar manualmente)",
            [(f"{c} | {run}", nom) for (c, run, nom) in qc.run_placeholder] or [("(ninguno)", "")])

    # Duplicados RUN+CENTRO
    seccion("6) DUPLICADOS RUN+CENTRO (política: %s)" % CONFIG["POLITICA_DUPLICADOS"],
            [(f"{c} | {run} | {nom}", f"{veces} veces")
             for (c, run, nom, veces) in qc.duplicados] or [("(ninguno)", "")])

    # Diferencias de total original vs recalculado
    seccion("7) DIFERENCIAS TOTAL ORIGINAL vs RECALCULADO (no se sobrescriben en silencio)",
            [(f"{c} | {run}", f"orig={o} recalc={rc} dif={d}")
             for (c, run, o, rc, d) in qc.dif_totales] or [("(ninguna)", "")])

    # Conflictos de nombre para un mismo RUN
    seccion("8) CONFLICTOS DE NOMBRE PARA UN MISMO RUN",
            [(run, f"'{a}' vs '{b}'") for (run, a, b) in qc.conflictos_nombre]
            or [("(ninguno)", "")])

    # Mapeo de categorías profesionales e ID_PROFESIONAL
    if qc.categorias_mapeadas is not None:
        con, sin = qc.categorias_mapeadas
        filas_map = [("RUN con categoría asignada", con),
                     ("RUN sin categoría (pendiente)", sin)]
        if qc.ids_mapeados is not None:
            cid, sid = qc.ids_mapeados
            filas_map += [("RUN con ID_PROFESIONAL (puente cupos agendados)", cid),
                          ("RUN sin ID_PROFESIONAL", sid)]
        seccion("10) MAPEO CATEGORÍA / ID_PROFESIONAL (RUN -> categoría, id)", filas_map)
        # Agendas de prueba detectadas por categoría
        seccion("11) AGENDAS DE PRUEBA / NO PRODUCTIVAS (categoría PRUEBA*)",
                [(f"{run} | {nom}", cat) for (run, nom, cat) in qc.agendas_prueba]
                or [("(ninguna)", "")])
    else:
        seccion("10) MAPEO CATEGORÍA / ID_PROFESIONAL",
                [("No se aplicó tabla de mapeo", "categoria_profesional e id_profesional quedan vacíos")])

    # Nulos convertidos a 0
    muestra = qc.nulos_a_cero[:50]
    seccion("9) VALORES NULOS/'-' CONVERTIDOS A 0  (total=%d; muestra máx 50)" % len(qc.nulos_a_cero),
            [(f"{c} | {run} | {estado}", f"valor original={val}")
             for (c, run, estado, val) in muestra] or [("(ninguno)", "")])

    return pd.DataFrame(bloques, columns=["SECCION", "DETALLE", "VALOR"])


# ======================================================================
# 6) ESCRITURA DE ENTREGABLES
# ======================================================================

def escribir_excel(ruta, hojas: dict):
    """Escribe todas las hojas en un Excel y ajusta anchos de columna."""
    with pd.ExcelWriter(ruta, engine="openpyxl") as xw:
        for nombre, dfh in hojas.items():
            dfh.to_excel(xw, sheet_name=nombre[:31], index=False)
        # Ajuste simple de ancho
        for nombre, dfh in hojas.items():
            ws = xw.sheets[nombre[:31]]
            for col_idx, col in enumerate(dfh.columns, start=1):
                largo_max = dfh[col].astype(str).str.len().max()
                largo_max = 0 if pd.isna(largo_max) else int(largo_max)
                ancho = max(len(str(col)), largo_max) + 2
                ws.column_dimensions[ws.cell(row=1, column=col_idx).column_letter].width = min(ancho, 60)
    log.info("Excel escrito: %s", ruta)


def escribir_csv(ruta, df: pd.DataFrame):
    df.to_csv(ruta, index=False, encoding="utf-8-sig")  # BOM para Excel/Power BI
    log.info("CSV escrito: %s", ruta)


# ======================================================================
# 7) ORQUESTACIÓN
# ======================================================================

def resolver_periodo(args, periodos_detectados: list[tuple[date, date]]) -> dict:
    """Determina el periodo final (parámetro > autodetección) y arma DIM_PERIODO."""
    ini = fin = None
    if args.periodo_inicio and args.periodo_fin:
        ini = datetime.strptime(args.periodo_inicio, "%Y-%m-%d").date()
        fin = datetime.strptime(args.periodo_fin, "%Y-%m-%d").date()
    elif CONFIG["PERIODO_INICIO"] and CONFIG["PERIODO_FIN"]:
        ini = datetime.strptime(CONFIG["PERIODO_INICIO"], "%Y-%m-%d").date()
        fin = datetime.strptime(CONFIG["PERIODO_FIN"], "%Y-%m-%d").date()
    elif periodos_detectados:
        # Usa el rango más amplio detectado entre los archivos
        inis = [p[0] for p in periodos_detectados]
        fins = [p[1] for p in periodos_detectados]
        ini, fin = min(inis), max(fins)
        log.info("Periodo autodetectado: %s al %s", ini, fin)
    else:
        log.error("No se pudo detectar el periodo y no se entregó por parámetro.")
        raise SystemExit(
            "Indique el periodo con --periodo-inicio AAAA-MM-DD --periodo-fin AAAA-MM-DD"
        )

    # mes: si inicio y fin caen en el mismo mes/año -> ese mes; si es un rango -> None
    mismo_mes = (ini.year == fin.year and ini.month == fin.month)
    mes = ini.month if mismo_mes else None
    id_periodo = f"{ini.year}{ini.month:02d}" if mismo_mes else f"{ini:%Y%m%d}_{fin:%Y%m%d}"
    if not mismo_mes:
        log.warning("El periodo abarca varios meses (%s a %s): 'mes' queda nulo en DIM_PERIODO.",
                    ini, fin)
    return {
        "id_periodo": id_periodo,
        "anio": ini.year,
        "mes": mes,
        "fecha_inicio": ini.isoformat(),
        "fecha_fin": fin.isoformat(),
    }


def generar_tablas(args):
    """
    Lee las entradas de CONFIG, construye y devuelve todas las tablas EN MEMORIA.
    Reutilizable desde otros scripts (p. ej. fusionar.py) sin escribir archivos.
    Devuelve: (tablas: dict[str, DataFrame], periodo: dict, qc: QC, df_cons: DataFrame)
    """
    qc = QC()
    entradas = CONFIG["ENTRADAS"]

    # Permitir sobreescribir rutas por CLI (misma cantidad y orden que CONFIG)
    if getattr(args, "rutas", None):
        if len(args.rutas) != len(entradas):
            raise SystemExit(
                f"--ruta se pasó {len(args.rutas)} vez/veces; se esperaban {len(entradas)} "
                f"(una por entrada en CONFIG['ENTRADAS'])."
            )
        for e, ruta in zip(entradas, args.rutas):
            e["ruta"] = ruta

    todos: list[Registro] = []
    periodos: list[tuple[date, date]] = []

    for e in entradas:
        ruta, centro = e["ruta"], e["centro"]
        if not os.path.isfile(ruta):
            raise SystemExit(f"No existe el archivo de entrada: {ruta}")
        log.info("Leyendo %s  ->  CENTRO='%s'", ruta, centro)
        soup = leer_html(ruta)

        # Periodo y nombre de centro originales
        p = detectar_periodo(soup)
        if p:
            periodos.append(p)
        nombre_arch = detectar_centro_en_archivo(soup)
        qc.centro_nombre_original[centro] = nombre_arch or "(no detectado)"

        registros = parsear_bloques(soup, centro, qc)

        # Cuadratura por centro: suma de totales original vs recalculado
        suma_orig = sum(r.total_original for r in registros)
        suma_recalc = sum(r.total_recalculado for r in registros)
        qc.cuadratura_centro.append((centro, suma_orig, suma_recalc))

        todos.extend(registros)

    # Duplicados RUN+CENTRO
    todos = aplicar_duplicados(todos, CONFIG["POLITICA_DUPLICADOS"], qc)

    # Tablas
    df_cons = construir_consolidado(todos, qc)
    periodo = resolver_periodo(args, periodos)
    dim_centro, dim_prof, dim_estado, dim_periodo, fact = \
        construir_dimensiones_y_fact(df_cons, periodo, qc)
    df_ind = construir_indicadores(df_cons, dim_prof)
    df_qc = construir_control_calidad(df_cons, {}, qc)

    tablas = {
        "CONSOLIDADO": df_cons,
        "FACT_AGENDA": fact,
        "DIM_PROFESIONAL": dim_prof,
        "DIM_CENTRO": dim_centro,
        "DIM_ESTADO_CITA": dim_estado,
        "DIM_PERIODO": dim_periodo,
        "INDICADORES": df_ind,
        "CONTROL_CALIDAD": df_qc,
    }
    return tablas, periodo, qc, df_cons


def procesar(args) -> None:
    tablas, periodo, qc, df_cons = generar_tablas(args)

    # Salidas
    os.makedirs(CONFIG["SALIDA_DIR"], exist_ok=True)
    ruta_xlsx = os.path.join(CONFIG["SALIDA_DIR"], CONFIG["SALIDA_XLSX"])
    ruta_csv = os.path.join(CONFIG["SALIDA_DIR"], CONFIG["SALIDA_CSV"])

    escribir_excel(ruta_xlsx, tablas)
    escribir_csv(ruta_csv, df_cons)

    # --- Vista previa por consola (primeras 10 filas + QC resumido) ---
    pd.set_option("display.width", 200)
    pd.set_option("display.max_columns", 20)
    print("\n================ CONSOLIDADO (primeras 10 filas) ================")
    print(df_cons.head(10).to_string(index=False))
    print("\n================ RESUMEN CONTROL DE CALIDAD ================")
    print(f"Filas por centro      : {qc.filas_por_archivo}")
    print(f"Total filas consolidado: {len(df_cons)}")
    print(f"RUN inválidos (DV)    : {len(qc.run_invalidos)}")
    print(f"RUN placeholder       : {len(qc.run_placeholder)}  -> {qc.run_placeholder}")
    print(f"Duplicados RUN+CENTRO : {len(qc.duplicados)}")
    print(f"Dif. totales          : {len(qc.dif_totales)}")
    print(f"Conflictos de nombre  : {len(qc.conflictos_nombre)}")
    print(f"Nulos/'-' -> 0        : {len(qc.nulos_a_cero)}")
    print(f"Categorías mapeadas   : {qc.categorias_mapeadas}  (con/sin)")
    print(f"ID_PROFESIONAL mapeados: {qc.ids_mapeados}  (con/sin)")
    print(f"Agendas de prueba     : {len(qc.agendas_prueba)} -> {[a[0] for a in qc.agendas_prueba]}")
    for centro, so, sr in qc.cuadratura_centro:
        print(f"Cuadratura {centro}: orig={so} recalc={sr} -> {'OK' if so==sr else 'DESCUADRE'}")
    print(f"Periodo               : {periodo}")
    print(f"\nEntregables:\n  - {ruta_xlsx}\n  - {ruta_csv}")


def construir_argumentos() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Consolida reportes 'Hora Profesional v/s Pacientes Atendidos' (APS)."
    )
    p.add_argument("--ruta", dest="rutas", action="append",
                   help="Ruta de archivo de entrada (repetir una vez por entrada en CONFIG).")
    p.add_argument("--periodo-inicio", dest="periodo_inicio",
                   help="Fecha inicio AAAA-MM-DD (si no, se autodetecta del archivo).")
    p.add_argument("--periodo-fin", dest="periodo_fin",
                   help="Fecha fin AAAA-MM-DD (si no, se autodetecta del archivo).")
    p.add_argument("--salida-dir", dest="salida_dir",
                   help="Carpeta de salida (sobrescribe CONFIG).")
    p.add_argument("--mapeo", dest="mapeo",
                   help="Ruta al CSV de mapeo RUN->categoría/ID_PROFESIONAL (sobrescribe CONFIG).")
    args = p.parse_args()
    if args.salida_dir:
        CONFIG["SALIDA_DIR"] = args.salida_dir
    if args.mapeo:
        CONFIG["MAPEO_CATEGORIAS"] = args.mapeo
    return args


if __name__ == "__main__":
    try:
        procesar(construir_argumentos())
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001
        log.exception("Error no controlado durante el proceso.")
        sys.exit(1)

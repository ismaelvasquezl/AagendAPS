# -*- coding: utf-8 -*-
# =====================================================================================
#  PROYECCIÓN DE DEMANDA 2027  —  CESFAM Tongoy + PSR Guanaqueros
#
#  Método (transparente y sin inventar crecimiento):
#   1. Se toma la demanda REAL 2026 (citas agendadas, fecha de atención <= corte).
#   2. Se calcula el PROMEDIO de citas por DÍA OPERATIVO según (mes × día de semana),
#      excluyendo feriados 2026. Usar promedios -y no totales- corrige que diciembre
#      2026 venga truncado y respeta la estructura semanal/estacional real.
#   3. Se reconstruye el CALENDARIO 2027 (cada fecha con su mes y día de semana) y se
#      predice cada día con el promedio histórico de ese (mes, día de semana),
#      poniendo 0 en los feriados chilenos 2027.
#   4. El total diario se desagrega por CATEGORÍA y DISPOSITIVO con la mezcla real 2026
#      (participación por mes), y por EDAD usando las tasas de uso por 1.000 inscritos
#      (percápita). Se aplica la INASISTENCIA observada para separar atendidas vs. no-show.
#   5. Escenarios: base y "recordatorios" (reducción del no-show) con capacidad recuperada.
#
#  SUPUESTO CENTRAL (editable): en ausencia de una población 2027 distinta o de una meta
#  de crecimiento acordada, la proyección asume que la INTENSIDAD de uso de 2026 se
#  mantiene en 2027, reasignada al calendario real 2027. Es una línea base, no un pronóstico
#  con tendencia. Cámbielo con --factor-crecimiento si la dirección define una meta.
#
#  Datos sensibles: la proyección trabaja a nivel agregado; no expone RUN ni nombres.
# =====================================================================================

import os, argparse, logging
import numpy as np
import pandas as pd

import pipeline_cupos as dem
import percapita as pc

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s | %(levelname)-7s | PROY2027 | %(message)s",
                    datefmt="%H:%M:%S")
log = logging.getLogger("proy2027")

MESES = {1:"Ene",2:"Feb",3:"Mar",4:"Abr",5:"May",6:"Jun",
         7:"Jul",8:"Ago",9:"Sep",10:"Oct",11:"Nov",12:"Dic"}

# Feriados Chile 2027 (EDITABLE: verificar fechas movibles e irrenunciables).
#   Movibles/por verificar: Pueblos Indígenas (solsticio), San Pedro y San Pablo,
#   Encuentro de Dos Mundos. Semana Santa 2027: Domingo de Resurrección = 28-03-2027.
FERIADOS_2027 = [
    "2027-01-01",  # Año Nuevo
    "2027-03-26",  # Viernes Santo
    "2027-03-27",  # Sábado Santo
    "2027-05-01",  # Día del Trabajo
    "2027-05-21",  # Glorias Navales
    "2027-06-21",  # Día Nacional de los Pueblos Indígenas (EDITABLE)
    "2027-06-28",  # San Pedro y San Pablo (movido; EDITABLE)
    "2027-07-16",  # Virgen del Carmen
    "2027-08-15",  # Asunción de la Virgen
    "2027-09-18",  # Independencia Nacional
    "2027-09-19",  # Glorias del Ejército
    "2027-10-11",  # Encuentro de Dos Mundos (movido; EDITABLE)
    "2027-10-31",  # Día de las Iglesias Evangélicas
    "2027-11-01",  # Día de Todos los Santos
    "2027-12-08",  # Inmaculada Concepción
    "2027-12-25",  # Navidad
]


# =====================================================================================
#  1) Serie realizada 2026 y promedios por (mes, día de semana)
# =====================================================================================
def serie_realizada_2026(df: pd.DataFrame, feriados_2026) -> pd.Series:
    """Citas por día (demanda agendada) del año 2026 hasta el corte, con días sin citas
    completados en 0 dentro del rango observado y excluyendo feriados 2026."""
    r = df[(df["f_at"].dt.year == 2026) & (~df["futura"])]
    serie = r.groupby(r["f_at"].dt.normalize()).size().rename("citas")
    rango = pd.date_range(serie.index.min(), serie.index.max(), freq="D")
    serie = serie.reindex(rango, fill_value=0)
    fer = set(pd.to_datetime(list(feriados_2026)).normalize())
    serie = serie[~serie.index.normalize().isin(fer)]
    return serie


def promedios_mes_dow(serie: pd.Series):
    """Promedio de citas por día operativo según (mes, día de semana), mes y global."""
    df = serie.to_frame()
    df["mes"] = df.index.month
    df["dow"] = df.index.dayofweek
    media_md = df.groupby(["mes", "dow"])["citas"].mean()
    media_mes = df.groupby("mes")["citas"].mean()
    media_glob = df["citas"].mean()
    return media_md, media_mes, media_glob


# =====================================================================================
#  2) Calendario 2027 y predicción diaria
# =====================================================================================
def proyeccion_diaria_2027(media_md, media_mes, media_glob, factor=1.0) -> pd.DataFrame:
    fechas = pd.date_range("2027-01-01", "2027-12-31", freq="D")
    fer = set(pd.to_datetime(FERIADOS_2027).normalize())
    filas = []
    for d in fechas:
        m, dow = d.month, d.dayofweek
        if d.normalize() in fer:
            pred = 0.0
        elif (m, dow) in media_md.index:
            pred = media_md.loc[(m, dow)]
        elif m in media_mes.index:
            pred = media_mes.loc[m]
        else:
            pred = media_glob
        filas.append({"fecha": d.date(), "mes": m, "mes_nom": MESES[m],
                      "dow": dow, "feriado": int(d.normalize() in fer),
                      "citas_proy": round(pred * factor, 2)})
    return pd.DataFrame(filas)


# =====================================================================================
#  3) Desagregación por categoría / dispositivo y aplicación de inasistencia
# =====================================================================================
def _share_por_grupo_mes(df, grupo):
    r = df[(df["f_at"].dt.year == 2026) & (~df["futura"])].copy()
    r["mes"] = r["f_at"].dt.month
    tab = r.groupby(["mes", grupo]).size().rename("n").reset_index()
    tot = r.groupby("mes").size().rename("tot")
    tab = tab.merge(tot, on="mes")
    tab["share"] = tab["n"] / tab["tot"]
    return tab


def _inasistencia_por_mes(df):
    g = df[df["en_tasa"]].groupby(df["f_at"].dt.month)["y_noshow"].mean()
    return g  # proporción (0-1)


def _inasistencia_por_grupo(df, grupo):
    g = df[df["en_tasa"]].groupby(grupo)["y_noshow"].mean()
    return g


def proy_mensual(proy_dia: pd.DataFrame, inasist_mes: pd.Series) -> pd.DataFrame:
    g = proy_dia.groupby(["mes", "mes_nom"]).agg(
        dias_operativos=("citas_proy", lambda s: int((s > 0).sum())),
        citas_proy=("citas_proy", "sum")).reset_index()
    g["citas_proy"] = g["citas_proy"].round(0).astype(int)
    g["inasistencia_%"] = g["mes"].map((inasist_mes * 100).round(1))
    g["no_show_esperado"] = (g["citas_proy"] * g["mes"].map(inasist_mes)).round(0).astype(int)
    g["atendidas_esperadas"] = (g["citas_proy"] - g["no_show_esperado"]).astype(int)
    return g.drop(columns="mes_nom").rename(columns={"mes": "mes_n"}).assign(
        mes=lambda d: d["mes_n"].map(MESES))[
        ["mes_n", "mes", "dias_operativos", "citas_proy", "inasistencia_%",
         "atendidas_esperadas", "no_show_esperado"]]


def proy_por_grupo(df, proy_mes: pd.DataFrame, grupo, inasist_grupo: pd.Series) -> pd.DataFrame:
    share = _share_por_grupo_mes(df, grupo)
    base = proy_mes[["mes_n", "citas_proy"]].rename(columns={"citas_proy": "citas_mes"})
    j = share.merge(base, left_on="mes", right_on="mes_n", how="left")
    j["citas_proy"] = (j["share"] * j["citas_mes"])
    out = j.groupby(grupo)["citas_proy"].sum().round(0).astype(int).reset_index()
    out["inasistencia_%"] = out[grupo].map((inasist_grupo * 100).round(1))
    out["no_show_esperado"] = (out["citas_proy"] * out[grupo].map(inasist_grupo)).round(0).astype(int)
    out["atendidas_esperadas"] = (out["citas_proy"] - out["no_show_esperado"]).astype(int)
    return out.sort_values("citas_proy", ascending=False).reset_index(drop=True)


# =====================================================================================
#  4) Proyección por edad usando tasas por 1.000 inscritos (percápita)
# =====================================================================================
def proy_por_edad(df, pob: pd.DataFrame, factor=1.0) -> pd.DataFrame:
    tasas = pc.tasas_por_1000(df, pob)  # usa toda la base (patrón de uso)
    out = tasas[["edad_banda", "poblacion", "citas_x1000"]].copy()
    # demanda esperada 2027 = tasa de uso (por 1.000) * población / 1.000
    out["citas_proy_2027"] = (out["citas_x1000"] * out["poblacion"] / 1000.0 * factor).round(0).astype(int)
    return out


# =====================================================================================
#  5) Escenarios
# =====================================================================================
def escenarios(total_citas, total_noshow, reduccion_noshow=0.20) -> pd.DataFrame:
    recuperadas = round(total_noshow * reduccion_noshow)
    filas = [
        ("Base — citas proyectadas 2027", total_citas, ""),
        ("Base — atendidas esperadas", total_citas - total_noshow, ""),
        ("Base — inasistencias (no-show) esperadas", total_noshow,
         f"{100*total_noshow/total_citas:.1f}% de las citas"),
        (f"Escenario recordatorios — reduce no-show {int(reduccion_noshow*100)}%",
         "", "intervención: recordatorios 24-72 h + reconfirmación de alto riesgo"),
        ("  Inasistencias esperadas con intervención", total_noshow - recuperadas, ""),
        ("  Atenciones recuperadas (capacidad liberada)", recuperadas,
         "cupos que pasarían de perdidos a atendidos"),
        ("  Atendidas esperadas con intervención", total_citas - total_noshow + recuperadas, ""),
    ]
    return pd.DataFrame(filas, columns=["concepto", "valor", "nota"])


def supuestos_df(args, total, inasist_glob):
    filas = [
        ("Método", "Reasignación del patrón real 2026 al calendario 2027 (mes × día de semana)"),
        ("Base de demanda", "Citas agendadas 2026 (fecha atención <= corte), días operativos"),
        ("Crecimiento aplicado", f"x{args.factor_crecimiento} (1.0 = sin crecimiento; editable con --factor-crecimiento)"),
        ("Feriados 2027", "Lista editable en proyeccion_2027.py (verificar fechas movibles)"),
        ("Inasistencia global 2026", f"{inasist_glob*100:.1f}% (aplicada por mes/categoría)"),
        ("Citas proyectadas 2027 (base)", f"{total:,}".replace(",", ".")),
        ("Población (percápita)", "Nivel establecimiento (incluye sector Guanaqueros)"),
        ("Límite honesto", "Proyección de citas AGENDADAS, no de demanda insatisfecha ni lista de espera"),
        ("Límite honesto", "Sin población 2027 distinta ni meta: es línea base, no pronóstico con tendencia"),
    ]
    return pd.DataFrame(filas, columns=["supuesto", "detalle"])


# =====================================================================================
#  ORQUESTADOR
# =====================================================================================
def main():
    p = argparse.ArgumentParser(description="Proyección de demanda 2027 (APS Tongoy/Guanaqueros).")
    p.add_argument("--cupos", required=True, help="Base de cupos agendados (.xlsm/.xlsx/.csv).")
    p.add_argument("--mapeo", required=True, help="Mapeo ID_PROFESIONAL->CENTRO (csv/tsv).")
    p.add_argument("--percapita", help="Percápita por sexo y edad (.xlsx) para proyección por edad.")
    p.add_argument("--factor-crecimiento", type=float, default=1.0,
                   help="Multiplicador de crecimiento (1.0 = sin crecimiento; 1.03 = +3%).")
    p.add_argument("--reduccion-noshow", type=float, default=0.20,
                   help="Escenario: reducción relativa del no-show por recordatorios (0.20 = 20%).")
    p.add_argument("--out-dir", default="salidas", help="Carpeta de salida.")
    args = p.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)

    # Datos (reutiliza el pipeline de demanda, sin modelado)
    dem.CONFIG["csv_cupos"] = args.cupos
    dem.CONFIG["csv_mapeo"] = args.mapeo
    log.info("Cargando y limpiando la base de cupos...")
    df, mp = dem.cargar()
    df = dem.limpiar(df, mp)

    # 1-2) patrón 2026 -> calendario 2027
    serie = serie_realizada_2026(df, dem.CONFIG["feriados_2026"])
    media_md, media_mes, media_glob = promedios_mes_dow(serie)
    proy_dia = proyeccion_diaria_2027(media_md, media_mes, media_glob, factor=args.factor_crecimiento)

    # 3) mensual + categoría + dispositivo
    inasist_mes = _inasistencia_por_mes(df)
    inasist_glob = df[df["en_tasa"]]["y_noshow"].mean()
    pm = proy_mensual(proy_dia, inasist_mes)
    pm_for_grupo = pm[["mes_n", "citas_proy"]].copy()

    pcat = proy_por_grupo(df, pm_for_grupo, "Categoría", _inasistencia_por_grupo(df, "Categoría"))
    pdis = proy_por_grupo(df, pm_for_grupo, "dispositivo", _inasistencia_por_grupo(df, "dispositivo"))

    total = int(pm["citas_proy"].sum())
    total_noshow = int(pm["no_show_esperado"].sum())

    # 4) por edad (percápita)
    hojas = {}
    if args.percapita:
        pob = pc.cargar_percapita(args.percapita)
        hojas["PROY_EDAD"] = proy_por_edad(df, pob, factor=args.factor_crecimiento)

    # 5) escenarios + supuestos
    esc = escenarios(total, total_noshow, reduccion_noshow=args.reduccion_noshow)
    sup = supuestos_df(args, total, inasist_glob)

    hojas = {"SUPUESTOS": sup, "PROY_MENSUAL": pm, "PROY_CATEGORIA": pcat,
             "PROY_DISPOSITIVO": pdis, **hojas, "ESCENARIOS": esc,
             "PROY_DIARIA_2027": proy_dia}

    ruta_xlsx = os.path.join(args.out_dir, "proyeccion_demanda_2027.xlsx")
    dem_escribir_excel(ruta_xlsx, hojas)
    pm.to_csv(os.path.join(args.out_dir, "proyeccion_2027_mensual.csv"),
              index=False, encoding="utf-8-sig")

    # Vista previa
    pd.set_option("display.width", 200); pd.set_option("display.max_columns", 20)
    print("\n================ PROYECCIÓN MENSUAL 2027 ================")
    print(pm.to_string(index=False))
    print(f"\nTOTAL 2027 (base): {total:,} citas | atendidas esperadas "
          f"{total-total_noshow:,} | no-show esperado {total_noshow:,}".replace(",", "."))
    print("\n================ POR CATEGORÍA (top) ================")
    print(pcat.head(10).to_string(index=False))
    print("\n================ ESCENARIOS ================")
    print(esc.to_string(index=False))
    print(f"\nEntregable: {ruta_xlsx}")


def dem_escribir_excel(ruta, hojas):
    """Escritura con autoajuste (reutiliza el escritor de procesar_agendas)."""
    import procesar_agendas as ofer
    ofer.escribir_excel(ruta, hojas)


if __name__ == "__main__":
    main()

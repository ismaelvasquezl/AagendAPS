# -*- coding: utf-8 -*-
# =====================================================================================
#  PERCÁPITA (población inscrita validada) — denominador poblacional del proyecto
#  Fuente: "Percapita Validado por sexo y edad 2026-2027 - CESFAM Tongoy".
#
#  La población per cápita es a NIVEL ESTABLECIMIENTO (CESFAM Tongoy, que incluye el
#  sector dependiente Posta de Salud Rural Guanaqueros): no existe per cápita propio de
#  Guanaqueros. Por eso las tasas por 1.000 inscritos se calculan a nivel establecimiento.
#
#  Entrega:
#   - POBLACION_EDAD_SEXO: población por edad (año) y sexo, ya limpia.
#   - Bandas etarias homologadas a las del pipeline de cupos (0-4 ... 65+).
#   - tasas_por_1000(): cruza DEMANDA (citas) con población -> tasa de uso por 1.000.
# =====================================================================================

import os, re
import numpy as np
import pandas as pd

# Bandas etarias homologadas con pipeline_cupos.limpiar() (edad_banda)
EDAD_BINS = [-1, 4, 9, 14, 19, 39, 64, 120]
EDAD_LABS = ["0-4", "5-9", "10-14", "15-19", "20-39", "40-64", "65+"]

_RE_BANDA = re.compile(r"^\s*(\d+)\s*-\s*(\d+)\s*$")


def cargar_percapita(ruta: str, hoja: str | None = None) -> pd.DataFrame:
    """
    Lee el percápita por sexo y edad y devuelve una tabla limpia:
    columnas [edad, Femenino, Masculino, Indefinido, Sin_Inf, Total, edad_banda].
    Descarta la fila 'Sin dato' y la fila 'TOTAL'. La banda 100-999 se toma como edad 100 (100+).
    """
    xls = pd.ExcelFile(ruta, engine="openpyxl")
    hoja = hoja or xls.sheet_names[0]
    raw = xls.parse(hoja, header=None, dtype=object)

    filas = []
    for _, r in raw.iterrows():
        inf = "" if pd.isna(r.iloc[0]) else str(r.iloc[0]).strip()
        m = _RE_BANDA.match(inf)
        if not m:
            continue  # salta título, cabecera, 'Sin dato' y 'TOTAL'
        edad = int(m.group(1))

        def gi(x):
            try:
                return int(float(x))
            except (ValueError, TypeError):
                return 0
        filas.append({
            "edad": edad,
            "Femenino": gi(r.iloc[2]),
            "Masculino": gi(r.iloc[3]),
            "Indefinido": gi(r.iloc[4]),
            "Sin_Inf": gi(r.iloc[5]),
            "Total": gi(r.iloc[6]),
        })
    pob = pd.DataFrame(filas)
    pob["edad_banda"] = pd.cut(pob["edad"], EDAD_BINS, labels=EDAD_LABS)
    return pob


def resumen_poblacion(pob: pd.DataFrame) -> pd.DataFrame:
    """Totales de población por sexo y total establecimiento."""
    filas = [
        ("Población inscrita (Total)", int(pob["Total"].sum())),
        ("Femenino", int(pob["Femenino"].sum())),
        ("Masculino", int(pob["Masculino"].sum())),
        ("Indefinido", int(pob["Indefinido"].sum())),
        ("Sin información", int(pob["Sin_Inf"].sum())),
    ]
    return pd.DataFrame(filas, columns=["grupo", "inscritos"])


def poblacion_por_banda(pob: pd.DataFrame) -> pd.DataFrame:
    """Población agregada por banda etaria (denominador para tasas por grupo)."""
    g = (pob.groupby("edad_banda", observed=True)
            .agg(poblacion=("Total", "sum"),
                 pob_femenino=("Femenino", "sum"),
                 pob_masculino=("Masculino", "sum"))
            .reset_index())
    return g


def tasas_por_1000(df_cupos: pd.DataFrame, pob: pd.DataFrame) -> pd.DataFrame:
    """
    Cruza la DEMANDA (citas de la base de cupos) con la POBLACIÓN inscrita, por banda
    etaria, y entrega tasas de uso por 1.000 inscritos (nivel establecimiento).

    Nota metodológica: las citas son eventos (un inscrito puede tener varias), mientras
    la población cuenta personas. 'Citas por 1.000' es, por tanto, una tasa de USO
    (intensidad de uso de la agenda), no una cobertura de personas distintas.
    """
    d = df_cupos.copy()
    # citas por banda (todas las registradas) y resueltas/no-show (universo de tasas)
    d["_res"] = d["en_tasa"].astype(int)
    d["_ns"] = ((d["desenlace"] == "no_show") & d["en_tasa"]).astype(int)
    d["_asi"] = ((d["desenlace"] == "asistio") & d["en_tasa"]).astype(int)
    uso = (d.groupby("edad_banda", observed=True)
             .agg(citas_registradas=("edad_banda", "size"),
                  citas_resueltas=("_res", "sum"),
                  asistidas=("_asi", "sum"),
                  no_show=("_ns", "sum"))
             .reset_index())
    base = poblacion_por_banda(pob).merge(uso, on="edad_banda", how="left")
    for c in ["citas_registradas", "citas_resueltas", "asistidas", "no_show"]:
        base[c] = base[c].fillna(0).astype(int)

    def tasa(num, den):
        return round(1000.0 * num / den, 1) if den else None
    base["citas_x1000"] = base.apply(lambda r: tasa(r.citas_registradas, r.poblacion), axis=1)
    base["asistidas_x1000"] = base.apply(lambda r: tasa(r.asistidas, r.poblacion), axis=1)
    base["no_show_x1000"] = base.apply(lambda r: tasa(r.no_show, r.poblacion), axis=1)
    base["pct_inasistencia"] = base.apply(
        lambda r: round(100.0 * r.no_show / r.citas_resueltas, 2) if r.citas_resueltas else None,
        axis=1)
    return base


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description="Inspección rápida del percápita.")
    p.add_argument("--percapita", required=True)
    a = p.parse_args()
    pob = cargar_percapita(a.percapita)
    print(resumen_poblacion(pob).to_string(index=False))
    print("\nPoblación por banda etaria:\n", poblacion_por_banda(pob).to_string(index=False))

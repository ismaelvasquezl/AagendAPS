# -*- coding: utf-8 -*-
# =====================================================================================
#  FUSIÓN OFERTA + DEMANDA  —  Proyecto integrado AagendAPS
#  Une, por profesional, los dos reportes del CESFAM Tongoy / PSR Guanaqueros:
#
#    OFERTA   (procesar_agendas.py) : "Hora Profesional v/s Pacientes Atendidos"
#             -> cupos disponibles, bloqueados, libres, % ocupación.
#    DEMANDA  (pipeline_cupos.py)   : "Listado de cupos agendados"
#             -> citas registradas, inasistencia real (no-show), lead time.
#
#  Puente: mapeo  RUN <-> ID_PROFESIONAL <-> CENTRO <-> categoría.
#  Resultado: una tabla única por profesional (y por centro-hogar) con ambos lados,
#  más chequeos de reconciliación. Entregable Excel + CSV.
#
#  Datos sensibles (RUN/nombres): Ley 19.628 / 20.584. Anonimizar antes de compartir.
# =====================================================================================

import os, argparse, logging
from argparse import Namespace
import pandas as pd

import procesar_agendas as ofer
import pipeline_cupos as dem
import percapita as pc

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s | %(levelname)-7s | FUSION | %(message)s",
                    datefmt="%H:%M:%S")
log = logging.getLogger("fusion")

# --- Nombre canónico de centro (reconcilia ambos reportes) ---------------------------
# El reporte de horas usa "CONSULTORIO TONGOY"; el mapeo/cupos usa "CESFAM TONGOY".
# Es el mismo establecimiento -> se unifica.
CENTRO_CANON = {
    "CONSULTORIO TONGOY": "CESFAM TONGOY",
    "CESFAM TONGOY": "CESFAM TONGOY",
    "POSTA SALUD RURAL GUANAQUEROS": "POSTA SALUD RURAL GUANAQUEROS",
    "POSTA DE SALUD RURAL GUANAQUEROS": "POSTA SALUD RURAL GUANAQUEROS",
    "PRUEBA AVIS": "PRUEBA AVIS",
}


def canon(nombre_centro: str) -> str:
    return CENTRO_CANON.get(str(nombre_centro).strip().upper(), str(nombre_centro).strip())


def _pct(num, den):
    return round(100.0 * num / den, 2) if den else None


# =====================================================================================
#  1) OFERTA  (reporte de horas) agregada por profesional (RUN)
# =====================================================================================
def oferta_por_run(df_cons: pd.DataFrame) -> pd.DataFrame:
    d = df_cons.copy()
    d["CENTRO_CANON"] = d["CENTRO"].map(canon)
    agg = (d.groupby("RUN", as_index=False)
             .agg(of_Total=("Total Citas Disponibles", "sum"),
                  of_No_Asistidas=("No Asistidas", "sum"),
                  of_Asistidas=("Asistidas", "sum"),
                  of_Citadas=("Citadas", "sum"),
                  of_Bloqueadas=("Bloqueadas", "sum"),
                  of_Libres=("Libres", "sum"),
                  of_centros=("CENTRO_CANON", lambda s: " + ".join(sorted(set(s))))))
    # Indicadores de oferta (recalculados sobre la suma)
    agg["of_pct_Ocupacion"] = agg.apply(
        lambda r: _pct(r.of_Asistidas + r.of_No_Asistidas + r.of_Citadas,
                       r.of_Total - r.of_Bloqueadas), axis=1)
    agg["of_pct_Ausentismo"] = agg.apply(
        lambda r: _pct(r.of_No_Asistidas, r.of_Asistidas + r.of_No_Asistidas), axis=1)
    agg["of_pct_Bloqueadas"] = agg.apply(
        lambda r: _pct(r.of_Bloqueadas, r.of_Total), axis=1)
    agg["of_pct_Libres"] = agg.apply(
        lambda r: _pct(r.of_Libres, r.of_Total - r.of_Bloqueadas), axis=1)
    return agg


# =====================================================================================
#  2) DEMANDA (cupos agendados) agregada por profesional (ID_PROFESIONAL)
# =====================================================================================
def demanda_por_id(df_cupos: pd.DataFrame) -> pd.DataFrame:
    d = df_cupos.copy()
    d["_asistio"] = ((d["desenlace"] == "asistio") & d["en_tasa"]).astype(int)
    d["_noshow"] = ((d["desenlace"] == "no_show") & d["en_tasa"]).astype(int)
    d["_sincierre"] = (d["desenlace"] == "sin_cierre").astype(int)
    d["_nocentro"] = (d["desenlace"] == "no_concretado_centro").astype(int)
    d["_lead_res"] = d["lead_time"].where(d["en_tasa"])

    agg = (d.groupby("ID_PROFESIONAL", as_index=False)
             .agg(dem_citas_registradas=("ID_PROFESIONAL", "size"),
                  dem_resueltas=("en_tasa", "sum"),
                  dem_asistio=("_asistio", "sum"),
                  dem_no_show=("_noshow", "sum"),
                  dem_pendientes_sin_cierre=("_sincierre", "sum"),
                  dem_no_concretado_centro=("_nocentro", "sum"),
                  dem_lead_P50=("_lead_res", "median"),
                  dem_lead_P90=("_lead_res", lambda s: round(s.quantile(0.9), 1) if s.notna().any() else None),
                  dem_dispositivo_cupos=("dispositivo", lambda s: " + ".join(sorted(set(s))))))
    agg["dem_resueltas"] = agg["dem_resueltas"].astype(int)
    agg["dem_pct_inasistencia_real"] = agg.apply(
        lambda r: _pct(r.dem_no_show, r.dem_resueltas), axis=1)
    agg["dem_lead_P50"] = agg["dem_lead_P50"].round(1)
    return agg


# =====================================================================================
#  3) FUSIÓN sobre el maestro de profesionales (mapeo = puente)
# =====================================================================================
def construir_fusion(df_cons, df_cupos, ruta_mapeo):
    # Maestro desde el mapeo (RUN, nombre, categoría, ID_PROFESIONAL, CENTRO)
    mp = dem._leer_mapeo(ruta_mapeo)
    # columnas (case-insensitive)
    cols = {c.lower(): c for c in mp.columns}
    mp = mp.rename(columns={cols.get("run", "RUN"): "RUN",
                            cols.get("nombre", "nombre"): "NOMBRE",
                            cols.get("categoria_profesional", "categoria_profesional"): "CATEGORIA",
                            cols.get("id_profesional", "ID_PROFESIONAL"): "ID_PROFESIONAL",
                            cols.get("centro", "CENTRO"): "CENTRO_HOGAR"})
    mp["RUN"] = mp["RUN"].map(ofer.normalizar_run)
    mp["NOMBRE"] = mp["NOMBRE"].map(ofer.normalizar_nombre)
    mp["ID_PROFESIONAL"] = mp["ID_PROFESIONAL"].replace(
        {k: "" for k in dem_na_values()}, regex=False)
    mp["CENTRO_HOGAR"] = mp["CENTRO_HOGAR"].map(canon)
    master = mp[["RUN", "ID_PROFESIONAL", "NOMBRE", "CATEGORIA", "CENTRO_HOGAR"]].drop_duplicates("RUN")

    ofer_run = oferta_por_run(df_cons)
    dem_id = demanda_por_id(df_cupos)

    fus = master.merge(ofer_run, on="RUN", how="left")
    # unir demanda por ID_PROFESIONAL (solo donde hay ID)
    fus = fus.merge(dem_id, on="ID_PROFESIONAL", how="left")

    # Banderas de cobertura
    fus["en_oferta"] = fus["of_Total"].notna()
    fus["en_demanda"] = fus["dem_citas_registradas"].notna()
    fus["sin_ID_PROFESIONAL"] = fus["ID_PROFESIONAL"].eq("")

    # Chequeo de reconciliación: inasistencia de oferta (No Asistidas) vs demanda (no_show)
    fus["chk_inasist_oferta"] = fus["of_No_Asistidas"]
    fus["chk_inasist_demanda"] = fus["dem_no_show"]
    fus["chk_dif_inasist"] = fus["of_No_Asistidas"].fillna(0) - fus["dem_no_show"].fillna(0)

    # Orden de columnas
    orden = ["RUN", "ID_PROFESIONAL", "NOMBRE", "CATEGORIA", "CENTRO_HOGAR",
             "of_centros", "of_Total", "of_Asistidas", "of_No_Asistidas", "of_Citadas",
             "of_Bloqueadas", "of_Libres", "of_pct_Ocupacion", "of_pct_Ausentismo",
             "of_pct_Bloqueadas", "of_pct_Libres",
             "dem_dispositivo_cupos", "dem_citas_registradas", "dem_resueltas",
             "dem_asistio", "dem_no_show", "dem_pct_inasistencia_real",
             "dem_pendientes_sin_cierre", "dem_no_concretado_centro",
             "dem_lead_P50", "dem_lead_P90",
             "chk_inasist_oferta", "chk_inasist_demanda", "chk_dif_inasist",
             "en_oferta", "en_demanda", "sin_ID_PROFESIONAL"]
    fus = fus[[c for c in orden if c in fus.columns]]
    fus = fus.sort_values(["CENTRO_HOGAR", "CATEGORIA", "NOMBRE"]).reset_index(drop=True)
    return fus


def dem_na_values():
    return {"#N/D", "N/D", "#N/A", "N/A", "", "-", "--"}


def resumen_cobertura(fus: pd.DataFrame) -> pd.DataFrame:
    filas = [
        ("Profesionales en el mapeo (maestro)", len(fus)),
        ("Con OFERTA (reporte de horas)", int(fus["en_oferta"].sum())),
        ("Con DEMANDA (cupos agendados)", int(fus["en_demanda"].sum())),
        ("En AMBOS (oferta y demanda)", int((fus["en_oferta"] & fus["en_demanda"]).sum())),
        ("Solo OFERTA (sin citas en cupos)", int((fus["en_oferta"] & ~fus["en_demanda"]).sum())),
        ("Solo DEMANDA (sin agenda en horas)", int((~fus["en_oferta"] & fus["en_demanda"]).sum())),
        ("Sin ID_PROFESIONAL (no cruzan con cupos)", int(fus["sin_ID_PROFESIONAL"].sum())),
    ]
    return pd.DataFrame(filas, columns=["indicador", "n"])


# =====================================================================================
#  ORQUESTADOR DEL PROYECTO INTEGRADO
# =====================================================================================
def main():
    p = argparse.ArgumentParser(description="Fusión OFERTA+DEMANDA (proyecto integrado APS).")
    p.add_argument("--ty", required=True, help="Reporte horas CONSULTORIO TONGOY (.xls).")
    p.add_argument("--gnq", required=True, help="Reporte horas PSR GUANAQUEROS (.xls).")
    p.add_argument("--cupos", required=True, help="Base de cupos agendados (.xlsm/.xlsx/.csv).")
    p.add_argument("--mapeo", required=True, help="Mapeo RUN/ID_PROFESIONAL/CENTRO (csv/tsv).")
    p.add_argument("--percapita", help="Percápita por sexo y edad (.xlsx) para tasas por 1.000 (opcional).")
    p.add_argument("--out-dir", default="salidas", help="Carpeta de salida.")
    p.add_argument("--con-modelado", action="store_true",
                   help="Corre además el modelado ML del pipeline de demanda (más lento).")
    args = p.parse_args()

    out = args.out_dir
    os.makedirs(out, exist_ok=True)

    # ---- 1) OFERTA: reporte de horas -> tablas en memoria + Excel propio -------------
    log.info("Paso 1/3 · OFERTA (reporte de horas)")
    ofer.CONFIG["ENTRADAS"] = [
        {"ruta": args.ty, "centro": "CONSULTORIO TONGOY"},
        {"ruta": args.gnq, "centro": "POSTA SALUD RURAL GUANAQUEROS"},
    ]
    ofer.CONFIG["MAPEO_CATEGORIAS"] = args.mapeo
    ofer.CONFIG["SALIDA_DIR"] = out
    tablas, periodo, qc, df_cons = ofer.generar_tablas(
        Namespace(rutas=None, periodo_inicio=None, periodo_fin=None))
    ofer.escribir_excel(os.path.join(out, ofer.CONFIG["SALIDA_XLSX"]), tablas)
    ofer.escribir_csv(os.path.join(out, ofer.CONFIG["SALIDA_CSV"]), df_cons)
    log.info("OFERTA lista: %d profesionales-centro. Periodo %s a %s.",
             len(df_cons), periodo["fecha_inicio"], periodo["fecha_fin"])

    # ---- 2) DEMANDA: cupos agendados -> base limpia (+ ML opcional) -------------------
    log.info("Paso 2/3 · DEMANDA (cupos agendados)")
    dem.CONFIG["csv_cupos"] = args.cupos
    dem.CONFIG["csv_mapeo"] = args.mapeo
    dem.CONFIG["out_dir"] = os.path.join(out, "cupos")
    dem.CONFIG["hacer_modelado"] = bool(args.con_modelado)
    df_cupos = dem.ejecutar()
    log.info("DEMANDA lista: %d citas limpias.", len(df_cupos))

    # ---- 3) FUSIÓN -------------------------------------------------------------------
    log.info("Paso 3/3 · FUSIÓN OFERTA+DEMANDA por profesional")
    fus = construir_fusion(df_cons, df_cupos, args.mapeo)
    cob = resumen_cobertura(fus)

    hojas_fusion = {"FUSION_PROFESIONAL": fus, "COBERTURA": cob}

    # ---- 4) PERCÁPITA (opcional): población + tasas por 1.000 inscritos --------------
    tasas = None
    if args.percapita:
        log.info("Paso 4 · PERCÁPITA (población y tasas por 1.000)")
        pob = pc.cargar_percapita(args.percapita)
        tasas = pc.tasas_por_1000(df_cupos, pob)
        hojas_fusion["POBLACION_EDAD_SEXO"] = pob
        hojas_fusion["RESUMEN_POBLACION"] = pc.resumen_poblacion(pob)
        hojas_fusion["TASAS_x1000_EDAD"] = tasas

    ruta_xlsx = os.path.join(out, "fusion_oferta_demanda.xlsx")
    ruta_csv = os.path.join(out, "fusion_oferta_demanda.csv")
    ofer.escribir_excel(ruta_xlsx, hojas_fusion)
    fus.to_csv(ruta_csv, index=False, encoding="utf-8-sig")

    # ---- Vista previa ----------------------------------------------------------------
    pd.set_option("display.width", 220); pd.set_option("display.max_columns", 40)
    print("\n================ FUSIÓN (primeras 10 filas, columnas clave) ================")
    cols_prev = ["NOMBRE", "CATEGORIA", "CENTRO_HOGAR", "of_Total", "of_pct_Ocupacion",
                 "of_pct_Ausentismo", "dem_citas_registradas", "dem_pct_inasistencia_real",
                 "dem_lead_P50"]
    print(fus[cols_prev].head(10).to_string(index=False))
    print("\n================ COBERTURA ================")
    print(cob.to_string(index=False))
    if tasas is not None:
        print("\n================ TASAS DE USO POR 1.000 INSCRITOS (por edad) ================")
        print(tasas[["edad_banda", "poblacion", "citas_registradas", "citas_x1000",
                     "no_show_x1000", "pct_inasistencia"]].to_string(index=False))
    print(f"\nEntregables de la fusión:\n  - {ruta_xlsx}\n  - {ruta_csv}")
    print(f"\nTodo el proyecto integrado quedó en: ./{out}/")


if __name__ == "__main__":
    main()

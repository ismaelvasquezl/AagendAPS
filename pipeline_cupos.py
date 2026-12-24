# -*- coding: utf-8 -*-
# =====================================================================================
#  PIPELINE AGENDAS APS  —  CESFAM Tongoy + Posta de Salud Rural Guanaqueros
#  Fuente: AVIS-Latam "Listado de cupos agendados" (anonimizado) + mapeo ID->Centro
#  Lado DEMANDA (citas registradas + inasistencia/no-show).
#
#  Adaptado para el PROYECTO INTEGRADO AagendAPS:
#   - Lector robusto: acepta la base en .xlsm/.xlsx (hoja 'Export') o .csv, y normaliza
#     las fechas vengan como ISO (2026-01-02 00:00:00) o como texto dd-mm-aaaa.
#   - Rutas y periodo parametrizables por CONFIG o por línea de comandos.
#   - Importable: cargar() y limpiar() se reutilizan desde fusionar.py.
#   - Dependencias opcionales (lightgbm, prophet, pyarrow) degradan con aviso.
#
#  LÍMITES HONESTOS (de la fuente, no inventados):
#   - Esta base son CITAS REGISTRADAS, no la oferta total. NO permite calcular
#     ocupación / cupos libres / bloqueados: para eso está el reporte "Horas
#     Profesional v/s Pacientes Atendidos" (procesar_agendas.py), que el proyecto
#     integra en fusionar.py.
#   - Guanaqueros es SECTOR dependiente de Tongoy; el per cápita es a nivel
#     establecimiento (no existe per cápita propio de Guanaqueros).
# =====================================================================================

import os, sys, json, hashlib, warnings, argparse, datetime as dt
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")

# ------------------------- PARÁMETROS EDITABLES --------------------------------------
CONFIG = {
    # Base de cupos: .xlsm/.xlsx (hoja 'Export') o .csv (sep ';').
    "csv_cupos":  "entradas/BBDD_cupos.xlsm",
    "hoja_cupos": "Export",
    # Mapeo ID_PROFESIONAL -> CENTRO (y RUN, categoría). Separador/encoding autodetectados.
    "csv_mapeo":  "entradas/mapeo_categorias.csv",
    "out_dir":    "salidas/cupos",
    "sep_cupos":  ";",   "enc_cupos": "utf-8-sig",

    # Corte temporal: todo lo posterior es futuro/pendiente.
    "fecha_corte": "2026-12-21",

    # MAPEO DE ESTADOS -> clase (confirmado por el establecimiento).
    "estados_asistio":   ["VISITADO", "EN ESPERA", "EN CONSULTA"],
    "estados_noshow":    ["NO PRESENTADO"],
    "estados_no_concretado_centro": ["NO ATENDIDO"],
    "estados_sin_cierre": ["CITADO", ""],
    "estado_vacio_literal": "",

    # Exclusiones.
    "centros_excluir": ["PRUEBA AVIS"],
    "excluir_futuras_de_tasas": True,

    # Privacidad.
    "drop_nota": True,
    "supresion_n_min": 5,

    # Modelado.
    "seed": 42,
    "cv_splits": 5, "cv_repeats": 2,
    "n_bootstrap": 1000,
    "n_perm": 200,
    "top_prestaciones": 15,
    "usar_lightgbm": True,
    "usar_prophet": True,
    "hacer_modelado": True,     # permite saltar la parte ML (p. ej. desde la fusión)

    # Feriados Chile 2026 (EDITABLE: verificar fechas movibles).
    "feriados_2026": [
        "2026-01-01","2026-04-03","2026-04-04","2026-05-01","2026-05-21","2026-06-21",
        "2026-06-29","2026-07-16","2026-08-15","2026-09-18","2026-09-19","2026-10-12",
        "2026-10-31","2026-11-01","2026-12-08","2026-12-25",
    ],
}
rng = np.random.default_rng(CONFIG["seed"])

def log(msg): print(msg, flush=True)
def es_num(x):
    try: return f"{int(round(x)):,}".replace(",", ".")
    except Exception: return str(x)
def es_pct(x, d=1):
    try: return f"{x:.{d}f}".replace(".", ",") + "%"
    except Exception: return str(x)

# =====================================================================================
#  SECCIÓN 0 — CARGA, VALIDACIÓN Y AUDITORÍA
# =====================================================================================
COLS_ESPERADAS = ["Número","Fecha","Hora","Estado","ID_PROFESIONAL","Categoría",
                  "Prestación","Sector","Edad_(u)","Edad","Tipo Doc.","Nota",
                  "ID_EMISOR","Fecha Emisión"]


def _norm_fecha(serie: pd.Series) -> pd.Series:
    """Normaliza fechas a texto dd-mm-aaaa, vengan como datetime real, ISO
    (2026-01-02 00:00:00) o texto dd-mm-aaaa. Lo no parseable queda como ''."""
    if pd.api.types.is_datetime64_any_dtype(serie):
        f = pd.to_datetime(serie, errors="coerce")
    else:
        f = pd.to_datetime(serie, errors="coerce", dayfirst=True)
    return f.dt.strftime("%d-%m-%Y").fillna("")


def _col_a_texto(s: pd.Series) -> pd.Series:
    """Convierte una columna no-fecha a texto limpio; enteros disfrazados de float
    (13.0 -> '13'); NaN/NaT -> ''. Evita corromper fechas leídas como serie Excel."""
    if pd.api.types.is_float_dtype(s):
        return s.map(lambda x: "" if pd.isna(x)
                     else (str(int(x)) if float(x).is_integer() else str(x)))
    return s.astype(str).where(s.notna(), "").replace({"nan": "", "NaT": ""}).str.strip()


def _leer_base(ruta: str) -> pd.DataFrame:
    """Lee la base de cupos desde .xlsm/.xlsx (hoja CONFIG['hoja_cupos']) o .csv.
    En Excel se leen los tipos naturales (las fechas quedan como fecha real) y luego
    se pasan a texto SOLO las columnas no-fecha, para no romper las fechas."""
    ext = os.path.splitext(ruta)[1].lower()
    if ext in (".xlsm", ".xlsx", ".xls"):
        df = pd.read_excel(ruta, sheet_name=CONFIG["hoja_cupos"], engine="openpyxl")
        df.columns = [str(c).strip() for c in df.columns]
        for c in df.columns:
            if c in ("Fecha", "Fecha Emisión"):
                continue  # se normalizan en cargar()
            df[c] = _col_a_texto(df[c])
    else:
        df = pd.read_csv(ruta, sep=CONFIG["sep_cupos"], dtype=str,
                         encoding=CONFIG["enc_cupos"], keep_default_na=False)
        df.columns = [str(c).strip() for c in df.columns]
    return df


def _leer_mapeo(ruta: str) -> pd.DataFrame:
    """Lee el mapeo autodetectando separador (',', ';' o tab) y encoding (utf-8 / latin-1)."""
    for enc in ("utf-8-sig", "latin-1"):
        try:
            mp = pd.read_csv(ruta, sep=None, engine="python", dtype=str,
                             encoding=enc, keep_default_na=False)
            break
        except UnicodeDecodeError:
            continue
    mp.columns = [str(c).strip() for c in mp.columns]
    return mp


def cargar():
    df = _leer_base(CONFIG["csv_cupos"])
    faltan = [c for c in COLS_ESPERADAS if c not in df.columns]
    if faltan:
        raise ValueError(f"Faltan columnas esperadas en la base: {faltan}\n"
                         f"Columnas encontradas: {list(df.columns)}")
    # Normalizar fechas (acepta ISO o dd-mm-aaaa)
    df["Fecha"] = _norm_fecha(df["Fecha"])
    df["Fecha Emisión"] = _norm_fecha(df["Fecha Emisión"])
    # Hora como texto HH:MM
    df["Hora"] = df["Hora"].astype(str).str.strip()

    mp = _leer_mapeo(CONFIG["csv_mapeo"])
    for c in ("ID_PROFESIONAL", "CENTRO"):
        if c not in mp.columns:
            raise ValueError(f"El mapeo debe tener la columna '{c}'. Tiene: {list(mp.columns)}")
    return df, mp


def _na(s): return s.isin(["", "--", "nan", "NaN"])


def auditoria(df):
    log("\n" + "="*78 + "\n  SECCIÓN 0 · AUDITORÍA DE CALIDAD\n" + "="*78)
    log(f"Registros: {es_num(len(df))} | Columnas: {len(df.columns)}")
    filas = []
    for c in df.columns:
        n = int(_na(df[c]).sum())
        filas.append([c, n, round(100*n/len(df),1), int(df[c].nunique())])
    q = pd.DataFrame(filas, columns=["columna","nulos","nulos_%","cardinalidad"])
    log("\nCompletitud y cardinalidad por columna:\n" + q.to_string(index=False))
    log(f"\nFilas duplicadas exactas: {int(df.duplicated().sum())}")
    fa = pd.to_datetime(df["Fecha"], format="%d-%m-%Y", errors="coerce")
    fe = pd.to_datetime(df["Fecha Emisión"], format="%d-%m-%Y", errors="coerce")
    lead = (fa - fe).dt.days
    log(f"Fecha atención: {fa.min().date()} a {fa.max().date()} | nulos {int(fa.isna().sum())}")
    log(f"Fecha emisión : {fe.min().date()} a {fe.max().date()} | nulos {int(fe.isna().sum())}")
    log(f"Lead time (días): min {lead.min()} · P50 {lead.median()} · P90 {lead.quantile(.9)} · max {lead.max()}")
    log(f"Coherencia atención<emisión (imposible): {int((lead<0).sum())} filas")
    eu = pd.to_numeric(df["Edad_(u)"], errors="coerce")
    log(f"Edad: min {eu.min()} · max {eu.max()} · nulos {int(eu.isna().sum())} · >=110 {int((eu>=110).sum())}")
    log("\nEstado (conteo):\n" + df["Estado"].replace({"":"(vacío)"}).value_counts().to_string())
    nota = df.loc[~_na(df["Nota"]), "Nota"]
    sens = nota.str.contains(r"VIH|psiqui|suicid|VIF|violencia|abuso|depres|droga|alcohol|aborto",
                             case=False, regex=True).sum()
    nom = nota.str.contains(r"\b(se[ñn]ora?|sr\.?|sra\.?|don|do[ñn]a)\s+[A-ZÁÉÍÓÚ]", case=False, regex=True).sum()
    log(f"\n[Gobernanza] Notas con texto: {es_num(len(nota))} | con término clínico sensible: {int(sens)} "
        f"| con nombre de persona: {int(nom)}  -> la nota NO debe contener dato clínico/sensible.")
    q.to_csv(os.path.join(CONFIG["out_dir"], "auditoria_columnas.csv"), index=False)

# =====================================================================================
#  SECCIÓN 1 — LIMPIEZA, VARIABLES DERIVADAS Y MÉTRICAS DESCRIPTIVAS
# =====================================================================================
def limpiar(df, mp):
    log("\n" + "="*78 + "\n  SECCIÓN 1 · LIMPIEZA Y VARIABLES DERIVADAS\n" + "="*78)
    df = df.copy()
    mp2 = mp[~mp["ID_PROFESIONAL"].isin(["#N/D",""])]
    pid2c = dict(zip(mp2["ID_PROFESIONAL"], mp2["CENTRO"]))
    df["dispositivo"] = df["ID_PROFESIONAL"].map(pid2c).fillna("(sin mapeo)")
    sin = df["dispositivo"].eq("(sin mapeo)").sum()
    if sin: log(f"AVISO: {es_num(sin)} registros sin dispositivo (ID no está en el mapeo).")
    n0 = len(df)
    df = df[~df["dispositivo"].isin(CONFIG["centros_excluir"])].copy()
    log(f"Excluidos registros de prueba: {es_num(n0-len(df))}")
    df["f_at"] = pd.to_datetime(df["Fecha"], format="%d-%m-%Y", errors="coerce")
    df["f_em"] = pd.to_datetime(df["Fecha Emisión"], format="%d-%m-%Y", errors="coerce")
    df["lead_time"] = (df["f_at"] - df["f_em"]).dt.days.clip(lower=0)
    df["hora_n"] = pd.to_numeric(df["Hora"].str.slice(0,2), errors="coerce")
    df["dow"] = df["f_at"].dt.dayofweek
    df["mes"] = df["f_at"].dt.month
    df["finde"] = df["dow"].isin([5,6]).astype(int)
    fer = set(pd.to_datetime(CONFIG["feriados_2026"]).date)
    df["feriado"] = df["f_at"].dt.date.isin(fer).astype(int)
    bins = [0,9,11,13,15,17,24]; labs = ["<09","09-11","11-13","13-15","15-17","17+"]
    df["bloque"] = pd.cut(df["hora_n"], bins=bins, labels=labs, right=False)
    df["edad"] = pd.to_numeric(df["Edad_(u)"], errors="coerce")
    df["edad_banda"] = pd.cut(df["edad"], [-1,4,9,14,19,39,64,120],
                              labels=["0-4","5-9","10-14","15-19","20-39","40-64","65+"])
    df["paciente"] = df["Tipo Doc."]
    df["sector_informado"] = (~_na(df["Sector"])).astype(int)
    df["prest_top"] = df["Prestación"].where(
        df["Prestación"].isin(df["Prestación"].value_counts().head(CONFIG["top_prestaciones"]).index), "OTRA")
    def clasif(e):
        if e in CONFIG["estados_asistio"]: return "asistio"
        if e in CONFIG["estados_noshow"]:  return "no_show"
        if e in CONFIG["estados_no_concretado_centro"]: return "no_concretado_centro"
        return "sin_cierre"
    df["desenlace"] = df["Estado"].map(clasif)
    corte = pd.Timestamp(CONFIG["fecha_corte"])
    df["futura"] = df["f_at"] > corte
    resuelto = df["desenlace"].isin(["asistio","no_show"])
    if CONFIG["excluir_futuras_de_tasas"]:
        resuelto &= ~df["futura"]
    df["en_tasa"] = resuelto
    df["y_noshow"] = np.where(df["en_tasa"], (df["desenlace"]=="no_show").astype(int), np.nan)
    df = df.sort_values(["paciente","f_at","Hora"]).reset_index(drop=True)
    res = df["en_tasa"].astype(int)
    ns  = (df["desenlace"].eq("no_show") & df["en_tasa"]).astype(int)
    df["prev_resueltas"] = res.groupby(df["paciente"]).cumsum() - res
    df["prev_noshow"]    = ns.groupby(df["paciente"]).cumsum() - ns
    df["prev_noshow_rate"] = np.where(df["prev_resueltas"]>0, df["prev_noshow"]/df["prev_resueltas"], np.nan)
    df["primera_cita"] = (df["prev_resueltas"]==0).astype(int)
    log(f"Universo de tasas (resueltas pasadas): {es_num(int(df['en_tasa'].sum()))} citas")
    log("Desenlace (conteo):\n" + df["desenlace"].value_counts().to_string())
    return df


def _boot_ci(flags, n_boot, seed):
    a = np.asarray(flags, float); a = a[~np.isnan(a)]
    if len(a)==0: return (np.nan, np.nan, np.nan, 0)
    r = np.random.default_rng(seed)
    bs = r.choice(a, size=(n_boot, len(a)), replace=True).mean(axis=1)
    return (100*a.mean(), 100*np.quantile(bs,.025), 100*np.quantile(bs,.975), len(a))


def metricas(df, by, nombre):
    rows = []
    it = [("TOTAL", df)] if by is None else df.groupby(by, observed=True)
    for key, g in it:
        tasa, lo, hi, n = _boot_ci(g["y_noshow"].values, CONFIG["n_bootstrap"], CONFIG["seed"])
        if n < CONFIG["supresion_n_min"]:
            continue
        lead = g.loc[g["en_tasa"],"lead_time"]
        key_t = key if not isinstance(key, tuple) else " | ".join(map(str,key))
        rows.append({
            "segmento": key_t, "citas_resueltas": n,
            "inasistencia_%": round(tasa,2), "IC95_inf": round(lo,2), "IC95_sup": round(hi,2),
            "lead_P50": lead.median(), "lead_P90": round(lead.quantile(.9),1),
            "no_concretado_centro": int((g["desenlace"]=="no_concretado_centro").sum()),
            "sin_cierre": int((g["desenlace"]=="sin_cierre").sum()),
        })
    out = pd.DataFrame(rows).sort_values("citas_resueltas", ascending=False)
    path = os.path.join(CONFIG["out_dir"], f"metricas_{nombre}.csv")
    out.to_csv(path, index=False)
    log(f"\n[Métricas · {nombre}]\n" + out.head(20).to_string(index=False))
    return out


def descriptivo(df):
    log("\n" + "="*78 + "\n  SECCIÓN 1 · MÉTRICAS DESCRIPTIVAS (3 vistas)\n" + "="*78)
    metricas(df, None, "total")
    metricas(df, ["Categoría"], "estamento")
    metricas(df, ["dispositivo"], "dispositivo")
    metricas(df, ["dispositivo","Categoría"], "dispositivo_estamento")
    metricas(df, ["dow"], "dia_semana")
    metricas(df, ["bloque"], "bloque_horario")
    metricas(df, ["mes"], "mes")

# =====================================================================================
#  SECCIÓN 2 y 3 — MODELO DE INASISTENCIA + VALIDACIONES
# =====================================================================================
FEATS_NUM = ["lead_time","hora_n","dow","mes","finde","feriado","edad",
             "prev_resueltas","prev_noshow_rate","primera_cita","sector_informado"]
FEATS_CAT = ["Categoría","dispositivo","prest_top","edad_banda","bloque"]


def _prep_xy(df):
    d = df[df["en_tasa"]].copy()
    d["prev_noshow_rate"] = d["prev_noshow_rate"].fillna(-1)
    X = d[FEATS_NUM + FEATS_CAT].copy()
    for c in FEATS_NUM:
        X[c] = pd.to_numeric(X[c], errors="coerce")
        X[c] = X[c].fillna(X[c].median())
    for c in FEATS_CAT: X[c] = X[c].astype(str)
    y = d["y_noshow"].astype(int).values
    return d, X, y


def _models():
    from sklearn.pipeline import Pipeline
    from sklearn.compose import ColumnTransformer
    from sklearn.preprocessing import OneHotEncoder, StandardScaler
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import HistGradientBoostingClassifier
    def _ohe(dense):
        try: return OneHotEncoder(handle_unknown="ignore", sparse_output=not dense)
        except TypeError: return OneHotEncoder(handle_unknown="ignore", sparse=not dense)
    pre_lin = ColumnTransformer([("num", StandardScaler(), FEATS_NUM), ("cat", _ohe(False), FEATS_CAT)])
    pre_tree = ColumnTransformer([("num","passthrough",FEATS_NUM),
                                  ("cat", _ohe(True), FEATS_CAT)])
    m = {
        "LogReg": Pipeline([("prep",pre_lin),
                 ("clf",LogisticRegression(max_iter=2000, class_weight="balanced", C=1.0))]),
        "HistGBM": Pipeline([("prep",pre_tree),
                 ("clf",HistGradientBoostingClassifier(random_state=CONFIG["seed"],
                        learning_rate=0.06, max_iter=400, l2_regularization=1.0))]),
    }
    if CONFIG["usar_lightgbm"]:
        try:
            from lightgbm import LGBMClassifier
            m["LightGBM"] = Pipeline([("prep",pre_tree),
                 ("clf",LGBMClassifier(random_state=CONFIG["seed"], n_estimators=500,
                        learning_rate=0.05, num_leaves=48, class_weight="balanced", verbose=-1))])
        except Exception as e:
            log(f"(LightGBM no disponible: {e})")
    return m


def _scores(y, p):
    from sklearn.metrics import (roc_auc_score, average_precision_score, f1_score,
                                 brier_score_loss, log_loss)
    thr = 0.5
    return {"AUC_ROC":roc_auc_score(y,p), "AUC_PR":average_precision_score(y,p),
            "F1@.5":f1_score(y,(p>=thr).astype(int)), "Brier":brier_score_loss(y,p),
            "LogLoss":log_loss(y,np.clip(p,1e-6,1-1e-6))}


def modelar_validar(df):
    log("\n" + "="*78 + "\n  SECCIÓN 2-3 · MODELO DE INASISTENCIA + VALIDACIONES\n" + "="*78)
    from sklearn.model_selection import RepeatedStratifiedKFold
    d, X, y = _prep_xy(df)
    log(f"Casos modelables: {es_num(len(y))} | inasistencia media: {es_pct(100*y.mean())}")
    modelos = _models()
    resumen = []

    rskf = RepeatedStratifiedKFold(n_splits=CONFIG["cv_splits"],
            n_repeats=CONFIG["cv_repeats"], random_state=CONFIG["seed"])
    for nombre, modelo in modelos.items():
        met = {k:[] for k in ["AUC_ROC","AUC_PR","F1@.5","Brier","LogLoss"]}
        for tr, te in rskf.split(X, y):
            modelo.fit(X.iloc[tr], y[tr])
            p = modelo.predict_proba(X.iloc[te])[:,1]
            for k,v in _scores(y[te], p).items(): met[k].append(v)
        row = {"validacion":"1.KFold estratif. repetido","modelo":nombre}
        for k,v in met.items(): row[k]=f"{np.mean(v):.3f}±{np.std(v):.3f}"
        resumen.append(row); log(f"  [KFold] {nombre}: " +
            " ".join(f"{k}={np.mean(v):.3f}" for k,v in met.items()))

    tr = d["f_at"] < "2026-10-01"; te = ~tr
    for nombre, modelo in modelos.items():
        modelo.fit(X[tr.values], y[tr.values])
        p = modelo.predict_proba(X[te.values])[:,1]
        s = _scores(y[te.values], p)
        resumen.append({"validacion":"2.Walk-forward (oct-dic)","modelo":nombre,
                        **{k:f"{v:.3f}" for k,v in s.items()}})
        log(f"  [Temporal] {nombre}: " + " ".join(f"{k}={v:.3f}" for k,v in s.items()))

    es_t = d["dispositivo"].str.contains("TONGOY"); es_g = d["dispositivo"].str.contains("GUANAQ")
    if es_g.sum() >= 30 and es_t.sum() >= 100:
        for nombre, modelo in modelos.items():
            modelo.fit(X[es_t.values], y[es_t.values])
            p = modelo.predict_proba(X[es_g.values])[:,1]
            s = _scores(y[es_g.values], p)
            resumen.append({"validacion":"3.Train Tongoy/Test Guanaqueros","modelo":nombre,
                            **{k:f"{v:.3f}" for k,v in s.items()}})
            log(f"  [Segmento TY->GNQ] {nombre}: " + " ".join(f"{k}={v:.3f}" for k,v in s.items()))

    from sklearn.metrics import roc_auc_score
    base_name = "HistGBM" if "HistGBM" in modelos else list(modelos)[0]
    modelo = modelos[base_name]; modelo.fit(X[tr.values], y[tr.values])
    p_te = modelo.predict_proba(X[te.values])[:,1]; y_te = y[te.values]
    base_tab = d[tr].groupby(["Categoría","bloque"], observed=True)["y_noshow"].mean()
    glob = y[tr.values].mean()
    key = list(zip(d.loc[te,"Categoría"], d.loc[te,"bloque"]))
    p_base = np.array([base_tab.get(k, glob) for k in key])
    auc_m, auc_b = roc_auc_score(y_te,p_te), roc_auc_score(y_te,p_base)
    r = np.random.default_rng(CONFIG["seed"])
    null = [roc_auc_score(r.permutation(y_te), p_te) for _ in range(CONFIG["n_perm"])]
    pval = (1 + np.sum(np.array(null) >= auc_m)) / (1 + CONFIG["n_perm"])
    log(f"\n  [Permutación/Base] {base_name} AUC={auc_m:.3f} vs línea base(hist)={auc_b:.3f} "
        f"| p(azar)={pval:.3g}")
    resumen.append({"validacion":"4.Permutación vs azar/base","modelo":base_name,
                    "AUC_ROC":f"{auc_m:.3f}","AUC_PR":f"base={auc_b:.3f}",
                    "F1@.5":f"p_azar={pval:.3g}","Brier":"-","LogLoss":"-"})
    try:
        from sklearn.calibration import calibration_curve
        frac, mean_p = calibration_curve(y_te, p_te, n_bins=10, strategy="quantile")
        cal = pd.DataFrame({"prob_pred":np.round(mean_p,3),"frac_real":np.round(frac,3)})
        cal.to_csv(os.path.join(CONFIG["out_dir"],"calibracion.csv"), index=False)
        log("  [Calibración] (prob_pred vs frac_real):\n" + cal.to_string(index=False))
    except Exception as e:
        log(f"  (calibración omitida: {e})")

    res = pd.DataFrame(resumen)
    res.to_csv(os.path.join(CONFIG["out_dir"],"validaciones_resumen.csv"), index=False)
    log("\n[Resumen de validaciones] -> %s/validaciones_resumen.csv" % CONFIG["out_dir"])

    pred = d.loc[te, ["paciente","f_at","Categoría","dispositivo","bloque","lead_time"]].copy()
    pred["prob_inasistencia"] = np.round(p_te,4); pred["y_real"] = y_te
    pred.to_csv(os.path.join(CONFIG["out_dir"],"predicciones_ausencia.csv"), index=False)
    modelo_full = modelos[base_name]; modelo_full.fit(X, y)
    try:
        import joblib
        joblib.dump({"modelo":modelo_full,"feats_num":FEATS_NUM,"feats_cat":FEATS_CAT,
                     "seed":CONFIG["seed"],"fecha":str(dt.date.today())},
                    os.path.join(CONFIG["out_dir"], f"modelo_noshow_{base_name}.joblib"))
    except Exception as e:
        log(f"(no se pudo guardar el modelo: {e})")
    try:
        from sklearn.inspection import permutation_importance
        imp = permutation_importance(modelo, X[te.values], y_te, n_repeats=5,
                                     random_state=CONFIG["seed"], scoring="roc_auc")
        names = FEATS_NUM + FEATS_CAT
        pi = pd.DataFrame({"variable":names,"importancia":np.round(imp.importances_mean,4)}
                          ).sort_values("importancia",ascending=False)
        pi.to_csv(os.path.join(CONFIG["out_dir"],"importancia_variables.csv"), index=False)
        log("\n[Importancia por permutación - top 8]\n" + pi.head(8).to_string(index=False))
    except Exception as e:
        log(f"(importancia omitida: {e})")
    return res

# =====================================================================================
#  SECCIÓN 4 — LECTURA CONDUCTUAL (hipótesis, con nivel de evidencia)
# =====================================================================================
def conductual(df):
    log("\n" + "="*78 + "\n  SECCIÓN 4 · LECTURA CONDUCTUAL (hipótesis a contrastar)\n" + "="*78)
    d = df[df["en_tasa"]]
    by_lead = d.assign(b=pd.cut(d["lead_time"],[-1,0,2,7,14,30,999],
              labels=["mismo día","1-2","3-7","8-14","15-30","30+"])).groupby("b",observed=True)["y_noshow"].mean()*100
    log("Inasistencia por lead time (días de espera):")
    for k,v in by_lead.items(): log(f"   {str(k):10s} {es_pct(v)}")
    log("[Evidencia media] A mayor lead time, mayor inasistencia: consistente con brecha")
    log("  intención-acción y olvido (memoria prospectiva). Intervención: recordatorios")
    log("  escalonados 24-72 h y reconfirmación de cupos de alto riesgo (P(ausencia) alta).")
    log("[Evidencia media] Historia previa de inasistencia predice la siguiente: el pasado")
    log("  conductual es la señal individual más fuerte -> overbooking controlado por riesgo.")

# =====================================================================================
#  SECCIÓN 5 — PRONÓSTICO DE DEMANDA (línea base; Prophet opcional)
# =====================================================================================
def demanda(df):
    log("\n" + "="*78 + "\n  SECCIÓN 5 · DEMANDA DIARIA (línea base estacional)\n" + "="*78)
    d = df[~df["futura"]].copy()
    serie = d.groupby(d["f_at"].dt.date).size().rename("citas")
    serie.index = pd.to_datetime(serie.index)
    serie = serie.asfreq("D", fill_value=0)
    test = serie.iloc[-42:]
    base = serie.shift(7).iloc[-42:]
    err = (test - base).dropna()
    mae = err.abs().mean(); rmse = np.sqrt((err**2).mean())
    wape = 100*err.abs().sum()/test.loc[err.index].sum()
    log(f"Serie diaria: {serie.index.min().date()} a {serie.index.max().date()} "
        f"| media {serie.mean():.1f} citas/día")
    log(f"Línea base estacional (s=7) en últimas 6 semanas: MAE={mae:.1f} RMSE={rmse:.1f} WAPE={es_pct(wape)}")
    serie.to_frame().to_csv(os.path.join(CONFIG["out_dir"],"demanda_diaria.csv"))
    if CONFIG["usar_prophet"]:
        try:
            from prophet import Prophet
            dfp = serie.reset_index(); dfp.columns=["ds","y"]
            m = Prophet(weekly_seasonality=True, yearly_seasonality=True, daily_seasonality=False)
            m.add_country_holidays(country_name="CL"); m.fit(dfp.iloc[:-42])
            fc = m.predict(dfp[["ds"]].iloc[-42:])
            e = (dfp["y"].iloc[-42:].values - fc["yhat"].values)
            log(f"Prophet en mismas 6 semanas: MAE={np.abs(e).mean():.1f} "
                f"RMSE={np.sqrt((e**2).mean()):.1f} (comparar con la línea base de arriba)")
        except Exception as e:
            log(f"(Prophet no disponible/omitido: {e})")

# =====================================================================================
#  SECCIÓN 6 — EXPORTACIÓN Y MANIFEST
# =====================================================================================
def exportar(df):
    log("\n" + "="*78 + "\n  SECCIÓN 6 · EXPORTACIÓN\n" + "="*78)
    cols = ["Número","f_at","f_em","Hora","hora_n","bloque","dow","mes","finde","feriado",
            "Estado","desenlace","en_tasa","y_noshow","ID_PROFESIONAL","dispositivo",
            "Categoría","prest_top","Prestación","Sector","sector_informado",
            "edad","edad_banda","paciente","lead_time","prev_resueltas","prev_noshow_rate",
            "primera_cita","futura"]
    base = df[cols].copy()
    base.to_csv(os.path.join(CONFIG["out_dir"],"base_limpia.csv"), index=False, encoding="utf-8-sig")
    try:
        base.to_parquet(os.path.join(CONFIG["out_dir"],"base_limpia.parquet"), index=False)
    except Exception as e:
        log(f"(parquet omitido, falta pyarrow: {e})")
    man = {"generado": str(dt.datetime.now()), "n_registros": int(len(df)),
           "config": {k:v for k,v in CONFIG.items() if k!="feriados_2026"}, "archivos": {}}
    for f in sorted(os.listdir(CONFIG["out_dir"])):
        p = os.path.join(CONFIG["out_dir"], f)
        if os.path.isfile(p):
            man["archivos"][f] = hashlib.sha256(open(p,"rb").read()).hexdigest()[:16]
    json.dump(man, open(os.path.join(CONFIG["out_dir"],"manifest.json"),"w"),
              ensure_ascii=False, indent=2)
    log("Exportado a ./%s/ : %s" % (CONFIG["out_dir"], ", ".join(man["archivos"])))

# =====================================================================================
#  ORQUESTADOR
# =====================================================================================
def ejecutar():
    """Corre todo el pipeline de demanda y devuelve el DataFrame limpio (por cita)."""
    os.makedirs(CONFIG["out_dir"], exist_ok=True)
    df, mp = cargar()
    auditoria(df)
    df = limpiar(df, mp)
    descriptivo(df)
    if CONFIG["hacer_modelado"]:
        modelar_validar(df)
    conductual(df)
    demanda(df)
    exportar(df)
    log("\n" + "="*78 + "\n  LISTO (demanda). Revisa ./%s/\n" % CONFIG["out_dir"] + "="*78)
    return df


def _args():
    p = argparse.ArgumentParser(description="Pipeline de demanda / inasistencia (cupos agendados).")
    p.add_argument("--cupos", help="Base de cupos (.xlsm/.xlsx/.csv).")
    p.add_argument("--mapeo", help="Mapeo ID_PROFESIONAL->CENTRO (csv/tsv).")
    p.add_argument("--out-dir", dest="out_dir", help="Carpeta de salida.")
    p.add_argument("--fecha-corte", dest="fecha_corte", help="AAAA-MM-DD; futuro = pendiente.")
    p.add_argument("--sin-modelado", action="store_true", help="Salta la parte de modelado ML.")
    a = p.parse_args()
    if a.cupos: CONFIG["csv_cupos"] = a.cupos
    if a.mapeo: CONFIG["csv_mapeo"] = a.mapeo
    if a.out_dir: CONFIG["out_dir"] = a.out_dir
    if a.fecha_corte: CONFIG["fecha_corte"] = a.fecha_corte
    if a.sin_modelado: CONFIG["hacer_modelado"] = False
    return a


if __name__ == "__main__":
    _args()
    ejecutar()

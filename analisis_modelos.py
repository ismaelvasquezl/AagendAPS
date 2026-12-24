# -*- coding: utf-8 -*-
# =====================================================================================
#  ANÁLISIS COMPARADO DE MODELOS PREDICTIVOS DE INASISTENCIA / ASISTENCIA
#  AagendAPS — CESFAM Tongoy / PSR Guanaqueros
#
#  Entrena 4 modelos (Regresión Logística, Random Forest, HistGradientBoosting, XGBoost)
#  sobre LAS MISMAS variables y los compara (si coinciden, el insight es más seguro).
#  Además:
#   - Vista de ASISTENCIA (qué controles la gente "NO falla").
#   - Patrones TEMPORALES de inasistencia y asistencia (hora, día, mes).
#   - Genera gráficos PNG, un informe HTML y los datos para el notebook de Colab.
#
#  Usa SOLO la base ya anonimizada (salidas/cupos/base_limpia.parquet).
#  Salidas en: salidas/modelos/
# =====================================================================================
import os, json, argparse, base64, datetime as dt
import numpy as np
import pandas as pd

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.metrics import (roc_auc_score, average_precision_score, f1_score,
                             brier_score_loss, log_loss, roc_curve, precision_recall_curve)
from sklearn.calibration import calibration_curve
from xgboost import XGBClassifier

SEED = 42
np.random.seed(SEED)

FEATS_NUM = ["lead_time", "hora_n", "dow", "mes", "finde", "feriado", "edad",
             "prev_resueltas", "prev_noshow_rate", "primera_cita", "sector_informado"]
FEATS_CAT = ["Categoría", "dispositivo", "prest_top", "edad_banda", "bloque"]

DIAS = {0: "Lunes", 1: "Martes", 2: "Miércoles", 3: "Jueves", 4: "Viernes", 5: "Sábado", 6: "Domingo"}
MESES = {1: "Ene", 2: "Feb", 3: "Mar", 4: "Abr", 5: "May", 6: "Jun",
         7: "Jul", 8: "Ago", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dic"}

# Jornadas laborales del establecimiento (regla institucional):
#   Lun-Jue: normal 08-17, extensión 17-20 | Viernes: normal 08-16, extensión 16-20
#   Sábado: 08-14 | Domingo: marginal.
def clasif_jornada(dow, hora):
    try:
        dow = int(dow); hora = float(hora)
    except (TypeError, ValueError):
        return "Sin dato"
    if dow == 5:
        return "Sábado (08–14)"
    if dow == 6:
        return "Domingo/otro"
    if dow == 4:                       # viernes
        return "Extensión horaria" if hora >= 16 else "Horario normal"
    return "Extensión horaria" if hora >= 17 else "Horario normal"   # lun-jue

ORDEN_JORNADA = ["Horario normal", "Extensión horaria", "Sábado (08–14)", "Domingo/otro", "Sin dato"]

# Prestaciones de GESTIÓN / no agendables de forma tradicional: lo registrado no es una
# cita que el paciente pueda "faltar" (p.ej. apoyo telefónico registra el llamado hecho,
# la visita domiciliaria la realiza el profesional). LISTA EDITABLE por el equipo.
GESTION_KW = ["APOYO TELEFONICO", "APOYO TELEFÓNICO", "TELECONSULTA", "HOSPITAL DIGITAL",
              "VISITA DOMICILIARIA", "COMITE", "COMITÉ", "INTERCONSULTA", "RONDA",
              "CAMPAÑA", "CAMPANA"]

def es_gestion(prestacion):
    p = str(prestacion).upper()
    return any(k in p for k in GESTION_KW)

# Paleta por modelo (consistente en todos los gráficos)
COL = {"LogReg": "#0b4ea2", "RandomForest": "#00857a",
       "HistGBM": "#f2a600", "XGBoost": "#ec4647"}
NOM = {"LogReg": "Regresión Logística", "RandomForest": "Random Forest",
       "HistGBM": "Hist. Gradient Boosting", "XGBoost": "XGBoost"}
BRAND, BRAND2, GOOD, BAD = "#0b4ea2", "#00857a", "#008a17", "#ec4647"

plt.rcParams.update({
    "figure.dpi": 120, "savefig.dpi": 120, "font.size": 11,
    "axes.grid": True, "grid.alpha": .25,
    "axes.edgecolor": "#bbbbbb", "axes.linewidth": .8,
    "font.family": "DejaVu Sans",
})


def log(m): print(m, flush=True)


# ---------------------------------------------------------------- datos
def cargar(base_path):
    df = pd.read_parquet(base_path)
    d = df[df["en_tasa"]].copy()
    d["prev_noshow_rate"] = d["prev_noshow_rate"].fillna(-1)
    X = d[FEATS_NUM + FEATS_CAT].copy()
    for c in FEATS_NUM:
        X[c] = pd.to_numeric(X[c], errors="coerce")
        X[c] = X[c].fillna(X[c].median())
    for c in FEATS_CAT:
        X[c] = X[c].astype(str)
    y = d["y_noshow"].astype(int).values
    return df, d.reset_index(drop=True), X.reset_index(drop=True), y


def _ohe(dense):
    try:
        return OneHotEncoder(handle_unknown="ignore", sparse_output=not dense)
    except TypeError:
        return OneHotEncoder(handle_unknown="ignore", sparse=not dense)


def modelos():
    pre_lin = ColumnTransformer([("num", StandardScaler(), FEATS_NUM),
                                 ("cat", _ohe(False), FEATS_CAT)])
    pre_tree = ColumnTransformer([("num", "passthrough", FEATS_NUM),
                                  ("cat", _ohe(True), FEATS_CAT)])
    pre_xgb = ColumnTransformer([("num", "passthrough", FEATS_NUM),
                                 ("cat", _ohe(True), FEATS_CAT)])
    return {
        "LogReg": Pipeline([("prep", pre_lin),
                  ("clf", LogisticRegression(max_iter=2000, class_weight="balanced", C=1.0))]),
        "RandomForest": Pipeline([("prep", pre_tree),
                  ("clf", RandomForestClassifier(n_estimators=400, max_depth=18,
                          min_samples_leaf=25, class_weight="balanced_subsample",
                          n_jobs=-1, random_state=SEED))]),
        "HistGBM": Pipeline([("prep", pre_tree),
                  ("clf", HistGradientBoostingClassifier(random_state=SEED,
                          learning_rate=0.06, max_iter=400, l2_regularization=1.0))]),
        "XGBoost": Pipeline([("prep", pre_xgb),
                  ("clf", XGBClassifier(n_estimators=500, learning_rate=0.05, max_depth=5,
                          subsample=0.9, colsample_bytree=0.9, eval_metric="logloss",
                          n_jobs=-1, random_state=SEED))]),
    }


def scores(y, p):
    return {
        "AUC_ROC": roc_auc_score(y, p),
        "AUC_PR": average_precision_score(y, p),
        "F1@.5": f1_score(y, (p >= .5).astype(int)),
        "Brier": brier_score_loss(y, p),
        "LogLoss": log_loss(y, np.clip(p, 1e-6, 1 - 1e-6)),
    }


# ---------------------------------------------------------------- helpers de gráfico
def guardar(fig, path):
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def fmt_pct(ax, axis="y"):
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(PercentFormatter(1.0, decimals=0))


# ---------------------------------------------------------------- MAIN
def main():
    global y_global
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="salidas/cupos/base_limpia.parquet")
    ap.add_argument("--out", default="salidas/modelos")
    ap.add_argument("--folds", type=int, default=5)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    IMG = os.path.join(args.out, "img"); os.makedirs(IMG, exist_ok=True)

    log("Cargando base…")
    df_full, d, X, y = cargar(args.base)
    y_global = y
    log(f"  Casos modelables: {len(y):,} | inasistencia media: {100*y.mean():.2f}%")

    # ---- Entrenamiento + predicciones fuera-de-muestra (OOF, 5-fold) ----
    cv = StratifiedKFold(n_splits=args.folds, shuffle=True, random_state=SEED)
    mods = modelos()
    oof = {}       # probabilidades de no-show, fuera de muestra
    met = {}       # métricas
    for nm, mdl in mods.items():
        log(f"Entrenando {NOM[nm]} ({args.folds}-fold OOF)…")
        p = cross_val_predict(mdl, X, y, cv=cv, method="predict_proba", n_jobs=1)[:, 1]
        oof[nm] = p
        met[nm] = scores(y, p)
        log(f"   AUC-ROC={met[nm]['AUC_ROC']:.3f}  AUC-PR={met[nm]['AUC_PR']:.3f}  "
            f"Brier={met[nm]['Brier']:.3f}")

    met_df = pd.DataFrame(met).T.round(4)
    met_df.index.name = "modelo"
    met_df.to_csv(os.path.join(args.out, "metricas_modelos.csv"))

    # Consenso (promedio de los 4 modelos)
    oof["Consenso"] = np.mean([oof[m] for m in mods], axis=0)
    met["Consenso"] = scores(y, oof["Consenso"])

    imgs = {}

    # ---- 1) Curvas ROC ----
    fig, ax = plt.subplots(figsize=(6.2, 5))
    for nm in mods:
        fpr, tpr, _ = roc_curve(y, oof[nm])
        ax.plot(fpr, tpr, color=COL[nm], lw=2,
                label=f"{NOM[nm]} (AUC {met[nm]['AUC_ROC']:.3f})")
    ax.plot([0, 1], [0, 1], "--", color="#999", lw=1, label="Azar (0.50)")
    ax.set_xlabel("Falsos positivos"); ax.set_ylabel("Verdaderos positivos (sensibilidad)")
    ax.set_title("Curvas ROC — capacidad de distinguir quién faltará", fontweight="bold")
    ax.legend(loc="lower right", fontsize=9)
    imgs["roc"] = guardar(fig, os.path.join(IMG, "roc.png"))

    # ---- 2) Curvas Precision-Recall ----
    base_rate = y.mean()
    fig, ax = plt.subplots(figsize=(6.2, 5))
    for nm in mods:
        pr, rc, _ = precision_recall_curve(y, oof[nm])
        ax.plot(rc, pr, color=COL[nm], lw=2,
                label=f"{NOM[nm]} (AP {met[nm]['AUC_PR']:.3f})")
    ax.axhline(base_rate, ls="--", color="#999", lw=1, label=f"Azar ({base_rate:.2f})")
    ax.set_xlabel("Cobertura (recall)"); ax.set_ylabel("Precisión")
    ax.set_title("Precisión-Cobertura — al priorizar inasistentes", fontweight="bold")
    ax.legend(loc="upper right", fontsize=9)
    imgs["pr"] = guardar(fig, os.path.join(IMG, "pr.png"))

    # ---- 3) Calibración ----
    fig, ax = plt.subplots(figsize=(6.2, 5))
    for nm in mods:
        frac_pos, mean_pred = calibration_curve(y, oof[nm], n_bins=10, strategy="quantile")
        ax.plot(mean_pred, frac_pos, "o-", color=COL[nm], lw=1.8, ms=5, label=NOM[nm])
    ax.plot([0, 1], [0, 1], "--", color="#999", lw=1, label="Calibración perfecta")
    ax.set_xlabel("Probabilidad predicha"); ax.set_ylabel("Inasistencia observada")
    ax.set_title("Calibración — ¿el % predicho se cumple en la realidad?", fontweight="bold")
    ax.legend(loc="upper left", fontsize=9)
    imgs["calib"] = guardar(fig, os.path.join(IMG, "calibracion.png"))

    # ---- 4) Acuerdo entre modelos (correlación de probabilidades) ----
    P = pd.DataFrame({NOM[nm]: oof[nm] for nm in mods})
    corr = P.corr()
    fig, ax = plt.subplots(figsize=(5.6, 4.8))
    im = ax.imshow(corr.values, vmin=0.6, vmax=1.0, cmap="YlGn")
    ax.set_xticks(range(len(corr))); ax.set_yticks(range(len(corr)))
    ax.set_xticklabels(corr.columns, rotation=30, ha="right", fontsize=9)
    ax.set_yticklabels(corr.index, fontsize=9)
    for i in range(len(corr)):
        for j in range(len(corr)):
            ax.text(j, i, f"{corr.values[i,j]:.2f}", ha="center", va="center",
                    color="#111", fontsize=10, fontweight="bold")
    ax.set_title("¿Se parecen los modelos?\nCorrelación de sus predicciones", fontweight="bold", fontsize=11)
    fig.colorbar(im, ax=ax, fraction=.046, pad=.04)
    imgs["acuerdo"] = guardar(fig, os.path.join(IMG, "acuerdo.png"))
    corr.round(3).to_csv(os.path.join(args.out, "acuerdo_correlacion.csv"))

    # ---- 4b) Acuerdo en el "top 20% de mayor riesgo" ----
    k = int(0.20 * len(y))
    top = {nm: set(np.argsort(-oof[nm])[:k]) for nm in mods}
    inter_all = set.intersection(*top.values())
    union_all = set.union(*top.values())
    jacc = len(inter_all) / len(union_all) if union_all else 0
    # cuántos modelos coinciden por cita (0..4) en marcar riesgo alto
    marcas = np.zeros(len(y), dtype=int)
    for nm in mods:
        idx = np.array(sorted(top[nm])); marcas[idx] += 1
    dist = pd.Series(marcas).value_counts().reindex(range(5), fill_value=0)
    fig, ax = plt.subplots(figsize=(6.2, 4.4))
    bars = ax.bar([str(i) for i in range(5)], dist.values,
                  color=["#d9d9d9", "#9ecae1", "#6baed6", "#3182bd", BRAND])
    for b, v in zip(bars, dist.values):
        ax.text(b.get_x()+b.get_width()/2, v, f"{v:,}", ha="center", va="bottom", fontsize=9)
    ax.set_xlabel("Nº de modelos (de 4) que marcan la cita como riesgo alto")
    ax.set_ylabel("Nº de citas")
    ax.set_title("Consenso de riesgo por cita", fontweight="bold")
    imgs["consenso"] = guardar(fig, os.path.join(IMG, "consenso.png"))

    # ---- 5) Importancia de variables (XGBoost, por ganancia) ----
    xgb_full = mods["XGBoost"]; xgb_full.fit(X, y)
    ohe = xgb_full.named_steps["prep"].named_transformers_["cat"]
    names = FEATS_NUM + list(ohe.get_feature_names_out(FEATS_CAT))
    imp = xgb_full.named_steps["clf"].feature_importances_
    imp_s = pd.Series(imp, index=names).sort_values(ascending=False).head(15)[::-1]
    fig, ax = plt.subplots(figsize=(7, 5.5))
    ax.barh(range(len(imp_s)), imp_s.values, color=BRAND)
    ax.set_yticks(range(len(imp_s))); ax.set_yticklabels(imp_s.index, fontsize=8.5)
    ax.set_title("¿Qué pesa más al predecir la inasistencia? (XGBoost)", fontweight="bold")
    ax.set_xlabel("Importancia relativa")
    ax.grid(axis="y", alpha=0)
    imgs["import"] = guardar(fig, os.path.join(IMG, "importancia.png"))
    imp_s[::-1].round(4).to_csv(os.path.join(args.out, "importancia_variables.csv"))

    # ============================= ANÁLISIS TEMPORAL =============================
    d2 = d.copy(); d2["y"] = y
    def tasa_por(col):
        g = d2.groupby(col)["y"].agg(["mean", "count"])
        g["asist"] = 1 - g["mean"]
        return g

    # por bloque horario
    orden_bloque = ["<09", "09-11", "11-13", "13-15", "15-17", "17+"]
    gb = tasa_por("bloque")
    gb = gb.reindex([b for b in orden_bloque if b in gb.index]).dropna(how="all")
    if gb.empty:
        gb = tasa_por("bloque")
    # por día de semana
    gd = tasa_por("dow"); gd.index = [DIAS.get(int(i), i) for i in gd.index]
    # por mes
    gm = tasa_por("mes"); gm = gm.sort_index(); gm.index = [MESES.get(int(i), i) for i in gm.index]

    def grafico_temporal(g, titulo, fname, rot=0):
        fig, ax = plt.subplots(figsize=(7.4, 4.6))
        x = np.arange(len(g))
        ax.bar(x - .2, g["mean"], .4, color=BAD, label="Inasistencia")
        ax.bar(x + .2, g["asist"], .4, color=GOOD, label="Asistencia")
        ax.set_xticks(x); ax.set_xticklabels(g.index, rotation=rot, ha="center" if rot == 0 else "right", fontsize=9)
        fmt_pct(ax)
        ax.set_title(titulo, fontweight="bold")
        ax.legend(loc="center right", fontsize=9)
        for xi, (m, a) in enumerate(zip(g["mean"], g["asist"])):
            ax.text(xi - .2, m, f"{m*100:.0f}", ha="center", va="bottom", fontsize=7.5, color=BAD)
        return guardar(fig, os.path.join(IMG, fname))

    imgs["t_bloque"] = grafico_temporal(gb, "Inasistencia vs asistencia por BLOQUE HORARIO", "t_bloque.png", rot=20)
    imgs["t_dia"] = grafico_temporal(gd, "Inasistencia vs asistencia por DÍA DE SEMANA", "t_dia.png")
    imgs["t_mes"] = grafico_temporal(gm, "Inasistencia vs asistencia por MES", "t_mes.png")
    gb.to_csv(os.path.join(args.out, "temporal_bloque.csv"))
    gd.to_csv(os.path.join(args.out, "temporal_dia.csv"))
    gm.to_csv(os.path.join(args.out, "temporal_mes.csv"))

    # por JORNADA laboral (normal / extensión horaria / sábado)
    d2["jornada"] = [clasif_jornada(dw, h) for dw, h in zip(d2["dow"], d2["hora_n"])]
    gj = tasa_por("jornada")
    gj = gj.reindex([j for j in ORDEN_JORNADA if j in gj.index])
    gj = gj[gj["count"] >= 100]          # omitir jornadas marginales (p.ej. domingo, n≈34)
    fig, ax = plt.subplots(figsize=(7.6, 4.8))
    x = np.arange(len(gj))
    b1 = ax.bar(x - .2, gj["mean"], .4, color=BAD, label="Inasistencia")
    b2 = ax.bar(x + .2, gj["asist"], .4, color=GOOD, label="Asistencia")
    ax.set_xticks(x); ax.set_xticklabels(gj.index, fontsize=9.5)
    fmt_pct(ax)
    ax.set_title("Inasistencia vs asistencia por JORNADA LABORAL", fontweight="bold")
    ax.legend(loc="center right", fontsize=9)
    for xi, (m, c) in enumerate(zip(gj["mean"], gj["count"])):
        ax.text(xi - .2, m, f"{m*100:.0f}%", ha="center", va="bottom", fontsize=8, color=BAD)
        ax.text(xi, -0.02, f"n={int(c):,}", ha="center", va="top", fontsize=7.5,
                color="#666", transform=ax.get_xaxis_transform())
    imgs["t_jornada"] = guardar(fig, os.path.join(IMG, "t_jornada.png"))
    gj.to_csv(os.path.join(args.out, "temporal_jornada.csv"))

    # ============ CONTROLES QUE LA GENTE "NO FALLA" (asistencia por prestación) ============
    gp = d2.groupby("Prestación")["y"].agg(["mean", "count"])
    gp = gp[gp["count"] >= 120].copy()
    gp["asist"] = 1 - gp["mean"]
    gp["tipo"] = ["Gestión / no agendable" if es_gestion(i) else "Clínico presencial" for i in gp.index]
    gp.sort_values("asist", ascending=False).round(4).to_csv(os.path.join(args.out, "controles_fidelidad.csv"))

    # Para el ranking que interesa a gestión: SOLO controles clínicos presenciales (se excluyen
    # los cupos de gestión, donde lo registrado no es una cita que el paciente pueda faltar).
    gc = gp[gp["tipo"] == "Clínico presencial"].copy()
    gp_fiel = gc.sort_values("asist", ascending=False)       # más fieles (no fallan)
    gp_falla = gc.sort_values("mean", ascending=False)       # más fallan
    gestion_list = sorted(gp[gp["tipo"] == "Gestión / no agendable"].index.tolist())

    def barh_controles(g, valcol, titulo, color, fname, n=18):
        gg = g.head(n)[::-1]
        fig, ax = plt.subplots(figsize=(8.8, max(5.2, 0.42 * len(gg) + 1.2)))
        labels = [str(i)[:52] + ("…" if len(str(i)) > 52 else "") for i in gg.index]
        ax.barh(range(len(gg)), gg[valcol], color=color)
        ax.set_yticks(range(len(gg))); ax.set_yticklabels(labels, fontsize=8.3)
        fmt_pct(ax, "x")
        for i, (v, c) in enumerate(zip(gg[valcol], gg["count"])):
            ax.text(v, i, f" {v*100:.0f}% (n={int(c):,})", va="center", fontsize=8)
        ax.set_title(titulo, fontweight="bold")
        ax.grid(axis="y", alpha=0)
        return guardar(fig, os.path.join(IMG, fname))

    imgs["ctrl_fiel"] = barh_controles(gp_fiel, "asist",
        "Controles CLÍNICOS que la gente MÁS asiste (NO falla)", GOOD, "ctrl_fiel.png")
    imgs["ctrl_falla"] = barh_controles(gp_falla, "mean",
        "Controles CLÍNICOS con MÁS inasistencia (más se falla)", BAD, "ctrl_falla.png")

    # resumen numérico para el informe
    resumen = {
        "generado": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "n": int(len(y)), "inas_media": float(y.mean()),
        "metricas": {nm: {k: float(v) for k, v in met[nm].items()} for nm in met},
        "acuerdo_corr_min": float(corr.values[np.triu_indices(len(corr), 1)].min()),
        "acuerdo_corr_max": float(corr.values[np.triu_indices(len(corr), 1)].max()),
        "top20_jaccard": float(jacc),
        "top20_interseccion": int(len(inter_all)), "top20_tam": int(k),
        "peor_dia": gd["mean"].idxmax(), "peor_dia_pct": float(gd["mean"].max()),
        "mejor_dia": gd["mean"].idxmin(), "mejor_dia_pct": float(gd["mean"].min()),
        "peor_mes": gm["mean"].idxmax(), "peor_mes_pct": float(gm["mean"].max()),
        "mejor_mes": gm["mean"].idxmin(), "mejor_mes_pct": float(gm["mean"].min()),
        "peor_bloque": gb["mean"].idxmax(), "peor_bloque_pct": float(gb["mean"].max()),
        "ctrl_mas_fiel": str(gp_fiel.index[0]), "ctrl_mas_fiel_pct": float(gp_fiel["asist"].iloc[0]),
        "ctrl_mas_falla": str(gp_falla.index[0]), "ctrl_mas_falla_pct": float(gp_falla["mean"].iloc[0]),
        "gestion_list": gestion_list,
        "jornada": {j: {"inas": float(gj.loc[j, "mean"]), "asist": float(gj.loc[j, "asist"]),
                        "n": int(gj.loc[j, "count"])} for j in gj.index},
    }
    with open(os.path.join(args.out, "resumen_modelos.json"), "w") as f:
        json.dump(resumen, f, ensure_ascii=False, indent=2)

    # guardar imágenes base64 para el generador del informe/notebook
    with open(os.path.join(args.out, "_imgs_b64.json"), "w") as f:
        json.dump(imgs, f)

    log("\n================ RESUMEN ================")
    log(met_df.to_string())
    log(f"\nAcuerdo entre modelos (correlación): {resumen['acuerdo_corr_min']:.3f}–{resumen['acuerdo_corr_max']:.3f}")
    log(f"Top-20% riesgo: {len(inter_all):,} de {k:,} citas marcadas por los 4 modelos (Jaccard {jacc:.2f})")
    log(f"Peor día: {resumen['peor_dia']} ({resumen['peor_dia_pct']*100:.1f}%) | "
        f"Mejor: {resumen['mejor_dia']} ({resumen['mejor_dia_pct']*100:.1f}%)")
    log(f"Control más fiel: {resumen['ctrl_mas_fiel']} ({resumen['ctrl_mas_fiel_pct']*100:.0f}% asiste)")
    log(f"Control que más se falla: {resumen['ctrl_mas_falla']} ({resumen['ctrl_mas_falla_pct']*100:.0f}% falta)")
    log(f"\nSalidas en: {args.out}")


if __name__ == "__main__":
    y_global = None
    main()

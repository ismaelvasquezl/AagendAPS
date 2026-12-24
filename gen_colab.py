# -*- coding: utf-8 -*-
# =====================================================================================
#  GENERA UN NOTEBOOK DE GOOGLE COLAB (.ipynb) con los datos INCLUIDOS.
#  El notebook reentrena los 4 modelos y vuelve a dibujar todos los gráficos.
#  Datos anonimizados embebidos (sin RUN ni nombres).
#  Uso: python3 gen_colab.py --base salidas/cupos/base_limpia.parquet \
#                            --out salidas/Modelos_Inasistencia_APS_Colab.ipynb
# =====================================================================================
import os, json, base64, argparse

COLS_KEEP = ["lead_time", "hora_n", "dow", "mes", "finde", "feriado", "edad",
             "prev_resueltas", "prev_noshow_rate", "primera_cita", "sector_informado",
             "Categoría", "dispositivo", "prest_top", "edad_banda", "bloque",
             "Prestación", "en_tasa", "y_noshow"]


def code(src):
    return {"cell_type": "code", "metadata": {}, "execution_count": None,
            "outputs": [], "source": src.strip("\n").splitlines(keepends=True)}

def md(src):
    return {"cell_type": "markdown", "metadata": {},
            "source": src.strip("\n").splitlines(keepends=True)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="salidas/cupos/base_limpia.parquet")
    ap.add_argument("--out", default="salidas/Modelos_Inasistencia_APS_Colab.ipynb")
    args = ap.parse_args()

    # --- preparar datos embebidos (solo columnas necesarias, anonimizadas) ---
    import pandas as pd
    df = pd.read_parquet(args.base)
    keep = [c for c in COLS_KEEP if c in df.columns]
    df = df[keep].copy()
    import io
    buf = io.BytesIO()
    df.to_parquet(buf, index=False)
    b64 = base64.b64encode(buf.getvalue()).decode()
    kb = len(b64) // 1024

    cells = []

    cells.append(md(r"""
# 🏥 Modelos predictivos de inasistencia — APS Tongoy / Guanaqueros

**Servicio de Salud Coquimbo · CESFAM Tongoy + PSR Guanaqueros**

Este cuaderno entrena **4 modelos** (Regresión Logística, Random Forest, Hist. Gradient Boosting y XGBoost)
para predecir la **inasistencia** de cada cita, y los compara para ver si **coinciden** (cuando métodos
distintos llegan al mismo resultado, el hallazgo es confiable).

También analiza:
- **Asistencia por tipo de control** — a qué controles la gente *no falla*.
- **Patrones temporales** — inasistencia y asistencia por bloque horario, día y mes.

Los **datos ya vienen incluidos** (anonimizados: sin RUN ni nombres). Solo ejecuta las celdas en orden
(`Entorno de ejecución → Ejecutar todas`).

> Base: datos agregados de citas 2026 con desenlace (asistió / no asistió).
"""))

    cells.append(md("## 1 · Instalar dependencias"))
    cells.append(code(r"""
!pip -q install xgboost >/dev/null 2>&1
import numpy as np, pandas as pd, io, base64
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
print("Listo ✅")
"""))

    cells.append(md("## 2 · Cargar los datos (incluidos en el notebook)"))
    cells.append(code(
        "# Datos anonimizados embebidos (parquet en base64, ~%d KB)\n" % kb +
        "DATA_B64 = \"" + b64 + "\"\n" +
        r"""
df = pd.read_parquet(io.BytesIO(base64.b64decode(DATA_B64)))
print("Filas:", len(df), "| Columnas:", len(df.columns))
df.head()
"""))

    cells.append(md(r"""
## 3 · Preparar variables y definir los 4 modelos

Todos los modelos reciben **exactamente las mismas variables** para que la comparación sea justa.
"""))
    cells.append(code(r"""
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from xgboost import XGBClassifier

SEED = 42
FEATS_NUM = ["lead_time","hora_n","dow","mes","finde","feriado","edad",
             "prev_resueltas","prev_noshow_rate","primera_cita","sector_informado"]
FEATS_CAT = ["Categoría","dispositivo","prest_top","edad_banda","bloque"]

d = df[df["en_tasa"]].copy()
d["prev_noshow_rate"] = d["prev_noshow_rate"].fillna(-1)
X = d[FEATS_NUM + FEATS_CAT].copy()
for c in FEATS_NUM:
    X[c] = pd.to_numeric(X[c], errors="coerce"); X[c] = X[c].fillna(X[c].median())
for c in FEATS_CAT:
    X[c] = X[c].astype(str)
y = d["y_noshow"].astype(int).values
print(f"Casos modelables: {len(y):,} | inasistencia media: {100*y.mean():.2f}%")

def ohe(dense):
    try: return OneHotEncoder(handle_unknown="ignore", sparse_output=not dense)
    except TypeError: return OneHotEncoder(handle_unknown="ignore", sparse=not dense)

pre_lin  = ColumnTransformer([("num",StandardScaler(),FEATS_NUM),("cat",ohe(False),FEATS_CAT)])
pre_tree = ColumnTransformer([("num","passthrough",FEATS_NUM),("cat",ohe(True),FEATS_CAT)])

MODELOS = {
  "Regresión Logística": Pipeline([("prep",pre_lin),
       ("clf",LogisticRegression(max_iter=2000, class_weight="balanced"))]),
  "Random Forest": Pipeline([("prep",pre_tree),
       ("clf",RandomForestClassifier(n_estimators=400, max_depth=18, min_samples_leaf=25,
              class_weight="balanced_subsample", n_jobs=-1, random_state=SEED))]),
  "Hist. Gradient Boosting": Pipeline([("prep",pre_tree),
       ("clf",HistGradientBoostingClassifier(random_state=SEED, learning_rate=0.06,
              max_iter=400, l2_regularization=1.0))]),
  "XGBoost": Pipeline([("prep",pre_tree),
       ("clf",XGBClassifier(n_estimators=500, learning_rate=0.05, max_depth=5,
              subsample=0.9, colsample_bytree=0.9, eval_metric="logloss",
              n_jobs=-1, random_state=SEED))]),
}
COL = {"Regresión Logística":"#0b4ea2","Random Forest":"#00857a",
       "Hist. Gradient Boosting":"#f2a600","XGBoost":"#ec4647"}
print("Modelos definidos:", list(MODELOS))
"""))

    cells.append(md(r"""
## 4 · Entrenar y comparar (validación cruzada 5-fold)

Cada predicción se hace sobre citas que el modelo **no vio** al entrenar (desempeño honesto).
"""))
    cells.append(code(r"""
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.metrics import (roc_auc_score, average_precision_score, f1_score,
                             brier_score_loss, log_loss)

cv = StratifiedKFold(5, shuffle=True, random_state=SEED)
oof, met = {}, {}
for nm, mdl in MODELOS.items():
    print("Entrenando", nm, "…")
    p = cross_val_predict(mdl, X, y, cv=cv, method="predict_proba", n_jobs=1)[:,1]
    oof[nm] = p
    met[nm] = {"AUC_ROC":roc_auc_score(y,p), "AUC_PR":average_precision_score(y,p),
               "F1@.5":f1_score(y,(p>=.5).astype(int)),
               "Brier":brier_score_loss(y,p), "LogLoss":log_loss(y,np.clip(p,1e-6,1-1e-6))}
tabla = pd.DataFrame(met).T.sort_values("AUC_ROC", ascending=False).round(4)
tabla
"""))

    cells.append(md("## 5 · Curvas ROC y Precisión-Cobertura"))
    cells.append(code(r"""
from sklearn.metrics import roc_curve, precision_recall_curve
fig, axes = plt.subplots(1,2, figsize=(13,5))
for nm,p in oof.items():
    fpr,tpr,_ = roc_curve(y,p); axes[0].plot(fpr,tpr,color=COL[nm],lw=2,label=f"{nm} ({met[nm]['AUC_ROC']:.3f})")
axes[0].plot([0,1],[0,1],"--",color="#999"); axes[0].set_title("Curvas ROC"); axes[0].legend(); axes[0].grid(alpha=.3)
axes[0].set_xlabel("Falsos positivos"); axes[0].set_ylabel("Verdaderos positivos")
for nm,p in oof.items():
    pr,rc,_ = precision_recall_curve(y,p); axes[1].plot(rc,pr,color=COL[nm],lw=2,label=f"{nm} ({met[nm]['AUC_PR']:.3f})")
axes[1].axhline(y.mean(),ls="--",color="#999"); axes[1].set_title("Precisión-Cobertura"); axes[1].legend(); axes[1].grid(alpha=.3)
axes[1].set_xlabel("Cobertura"); axes[1].set_ylabel("Precisión")
plt.tight_layout(); plt.show()
"""))

    cells.append(md("## 6 · Calibración (¿el % predicho se cumple?)"))
    cells.append(code(r"""
from sklearn.calibration import calibration_curve
plt.figure(figsize=(6.5,5.5))
for nm,p in oof.items():
    fp,mp = calibration_curve(y,p,n_bins=10,strategy="quantile")
    plt.plot(mp,fp,"o-",color=COL[nm],label=nm)
plt.plot([0,1],[0,1],"--",color="#999",label="Perfecta")
plt.xlabel("Probabilidad predicha"); plt.ylabel("Inasistencia observada")
plt.title("Calibración"); plt.legend(); plt.grid(alpha=.3); plt.show()
"""))

    cells.append(md("## 7 · ¿Coinciden los modelos? (correlación y consenso)"))
    cells.append(code(r"""
P = pd.DataFrame(oof); corr = P.corr()
fig,ax = plt.subplots(figsize=(6,5))
im = ax.imshow(corr.values, vmin=.6, vmax=1, cmap="YlGn")
ax.set_xticks(range(len(corr))); ax.set_yticks(range(len(corr)))
ax.set_xticklabels(corr.columns, rotation=30, ha="right"); ax.set_yticklabels(corr.index)
for i in range(len(corr)):
    for j in range(len(corr)):
        ax.text(j,i,f"{corr.values[i,j]:.2f}",ha="center",va="center",fontweight="bold")
ax.set_title("Correlación entre las predicciones de los modelos"); fig.colorbar(im,fraction=.046,pad=.04)
plt.tight_layout(); plt.show()
print("Acuerdo (correlación): %.3f a %.3f" % (corr.values[np.triu_indices(len(corr),1)].min(),
                                              corr.values[np.triu_indices(len(corr),1)].max()))

# Consenso: cuántos modelos (de 4) marcan cada cita en el 20% de mayor riesgo
k = int(.2*len(y)); marcas = np.zeros(len(y),int)
for nm in MODELOS: marcas[np.argsort(-oof[nm])[:k]] += 1
dist = pd.Series(marcas).value_counts().reindex(range(5),fill_value=0)
plt.figure(figsize=(6.5,4)); plt.bar([str(i) for i in range(5)], dist.values,
    color=["#d9d9d9","#9ecae1","#6baed6","#3182bd","#0b4ea2"])
plt.xlabel("Nº de modelos que marcan la cita como riesgo alto"); plt.ylabel("Nº de citas")
plt.title("Consenso de riesgo por cita"); plt.grid(alpha=.3,axis="y"); plt.show()
"""))

    cells.append(md("## 8 · ¿Qué variables pesan más? (XGBoost)"))
    cells.append(code(r"""
m = MODELOS["XGBoost"].fit(X,y)
oh = m.named_steps["prep"].named_transformers_["cat"]
nombres = FEATS_NUM + list(oh.get_feature_names_out(FEATS_CAT))
imp = pd.Series(m.named_steps["clf"].feature_importances_, index=nombres).sort_values().tail(15)
plt.figure(figsize=(7,6)); plt.barh(range(len(imp)), imp.values, color="#0b4ea2")
plt.yticks(range(len(imp)), imp.index, fontsize=8)
plt.title("Importancia de variables (XGBoost)"); plt.grid(alpha=.3,axis="x"); plt.show()
"""))

    cells.append(md("## 9 · Patrones temporales — inasistencia (rojo) vs asistencia (verde)"))
    cells.append(code(r"""
DIAS={0:"Lun",1:"Mar",2:"Mié",3:"Jue",4:"Vie",5:"Sáb",6:"Dom"}
MESES={1:"Ene",2:"Feb",3:"Mar",4:"Abr",5:"May",6:"Jun",7:"Jul",8:"Ago",9:"Sep",10:"Oct",11:"Nov",12:"Dic"}
d2 = d.copy(); d2["y"]=y
def tasa(col):
    g=d2.groupby(col)["y"].agg(["mean","count"]); g["asist"]=1-g["mean"]; return g
gb=tasa("bloque").reindex(["<09","09-11","11-13","13-15","15-17","17+"]).dropna(how="all")
gd=tasa("dow"); gd.index=[DIAS[int(i)] for i in gd.index]
gm=tasa("mes").sort_index(); gm.index=[MESES[int(i)] for i in gm.index]
fig,ax=plt.subplots(1,3,figsize=(16,4.5))
for a,(g,t) in zip(ax,[(gb,"Bloque horario"),(gd,"Día de semana"),(gm,"Mes")]):
    x=np.arange(len(g)); a.bar(x-.2,g["mean"],.4,color="#ec4647",label="Inasistencia")
    a.bar(x+.2,g["asist"],.4,color="#008a17",label="Asistencia")
    a.set_xticks(x); a.set_xticklabels(g.index,rotation=20); a.set_title(t)
    a.yaxis.set_major_formatter(PercentFormatter(1,decimals=0)); a.grid(alpha=.3,axis="y"); a.legend(fontsize=8)
plt.tight_layout(); plt.show()
"""))

    cells.append(md("## 10 · Controles que la gente NO falla (y los que más se fallan)"))
    cells.append(code(r"""
gp=d2.groupby("Prestación")["y"].agg(["mean","count"]); gp=gp[gp["count"]>=150]; gp["asist"]=1-gp["mean"]
fiel=gp.sort_values("asist",ascending=False).head(10)[::-1]
falla=gp.sort_values("mean",ascending=False).head(10)[::-1]
fig,ax=plt.subplots(1,2,figsize=(16,5.5))
for a,(g,v,t,c) in zip(ax,[(fiel,"asist","MÁS asisten (no fallan)","#008a17"),
                            (falla,"mean","MÁS se fallan","#ec4647")]):
    lab=[str(i)[:42] for i in g.index]; a.barh(range(len(g)),g[v],color=c)
    a.set_yticks(range(len(g))); a.set_yticklabels(lab,fontsize=8)
    a.xaxis.set_major_formatter(PercentFormatter(1,decimals=0)); a.set_title("Controles: "+t); a.grid(alpha=.3,axis="x")
plt.tight_layout(); plt.show()
gp.sort_values("asist",ascending=False).round(3)
"""))

    cells.append(md(r"""
---
### Notas y límites
- Validación cruzada de 5 particiones: el desempeño es sobre citas no vistas al entrenar.
- El modelo estima **probabilidades a nivel de cita**; es apoyo a la gestión, **no** un juicio sobre
  pacientes ni un reemplazo del criterio clínico.
- La inasistencia depende también de factores no registrados (transporte, clima, situación social).
- Datos anonimizados (sin RUN ni nombres). Uso interno del establecimiento.

*Generado por el proyecto AagendAPS.*
"""))

    nb = {"cells": cells,
          "metadata": {"colab": {"provenance": [], "toc_visible": True},
                       "kernelspec": {"name": "python3", "display_name": "Python 3"},
                       "language_info": {"name": "python"}},
          "nbformat": 4, "nbformat_minor": 0}

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(nb, f, ensure_ascii=False)
    print("Notebook escrito:", args.out, f"({os.path.getsize(args.out)//1024} KB, datos {kb} KB)")


if __name__ == "__main__":
    main()

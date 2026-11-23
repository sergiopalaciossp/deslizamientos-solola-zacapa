#!/usr/bin/env python
"""Líneas base con scikit-learn (Random Forest y SVM-RBF) sobre el dataset de 08_build_dataset.py.

Compara tres conjuntos de entrada: solo espectral (6 variables × 209 semanas), solo topografía (PCs) y fusionado.
Evalúa (a) 30 % de retención del sitio de entrenamiento (análogo a la Tabla 1 del artículo) y (b) el sitio de prueba:
 - completo (desbalanceado: lo que verá un mapa real) y
 - balanceado (todos los positivos + igual número de negativos al azar, promedio de 20 repeticiones).
Uso: python scripts/16_baselines_sklearn.py <dataset.npz> <reporte.md>
"""
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from landslide_fusion.metrics import confusion_metrics, iou  # noqa: E402

npz, report = sys.argv[1], sys.argv[2]
d = np.load(npz, allow_pickle=True)
meta = json.loads(Path(npz).with_suffix(".json").read_text())
Xtr, ytr, Xte, yte = d["X_train"], d["y_train"], d["X_test"], d["y_test"]
npc = meta["n_pcs"]
has_mask = meta["mask_channel"]


def views(X):
    spec = X[:, :6, :]
    if has_mask:
        spec = np.concatenate([spec, X[:, -1:, :]], axis=1)
    return {"espectral": spec.reshape(len(X), -1), "topografía": X[:, 6, :npc], "fusionado": X.reshape(len(X), -1)}


def models():
    return {"RF": RandomForestClassifier(n_estimators=300, class_weight="balanced", random_state=0, n_jobs=2),
            "SVM": make_pipeline(StandardScaler(), SVC(kernel="rbf", C=1.0, class_weight="balanced", probability=True, random_state=0))}


def mets(y, p):
    y, p = np.asarray(y), np.asarray(p)
    tp, tn = int(((y == 1) & (p == 1)).sum()), int(((y == 0) & (p == 0)).sum())
    fp, fn = int(((y == 0) & (p == 1)).sum()), int(((y == 1) & (p == 0)).sum())
    m = confusion_metrics(tp, tn, fp, fn)
    # IoU de la clase "deslizamiento" a nivel de objeto = TP / (TP + FP + FN)
    return {k: round(float(m[k]), 3) for k in ("accuracy", "precision", "recall", "f1", "kappa")} | {"iou": round(float(iou(tp, tp + fp + fn)), 3)}


vtr, vte = views(Xtr), views(Xte)
rng = np.random.default_rng(0)
pos, neg = np.flatnonzero(yte == 1), np.flatnonzero(yte == 0)
rows = []
idx_tr, idx_ho = train_test_split(np.arange(len(ytr)), test_size=0.30, stratify=ytr, random_state=0)
for vname in vtr:
    for mname in models():
        # (a) retención 30 % del sitio de entrenamiento
        m = models()[mname].fit(vtr[vname][idx_tr], ytr[idx_tr])
        rows.append((vname, mname, "retención 30 % (sitio de entrenamiento)", mets(ytr[idx_ho], m.predict(vtr[vname][idx_ho])), ""))
        # (b) entrenar con todo el sitio de entrenamiento -> sitio de prueba
        m = models()[mname].fit(vtr[vname], ytr)
        pr = m.predict_proba(vte[vname])[:, 1]
        pred = (pr >= 0.5).astype(int)
        extra = f"AUC-ROC {roc_auc_score(yte, pr):.3f} · AP {average_precision_score(yte, pr):.3f} (base {yte.mean():.3f})"
        rows.append((vname, mname, "sitio de prueba COMPLETO (desbalanceado)", mets(yte, pred), extra))
        accs = []
        for _ in range(20):
            sel = np.r_[pos, rng.choice(neg, size=len(pos), replace=False)]
            accs.append(mets(yte[sel], pred[sel]))
        avg = {k: round(float(np.mean([a[k] for a in accs])), 3) for k in accs[0]}
        rows.append((vname, mname, "sitio de prueba BALANCEADO (×20)", avg, ""))
        print(vname, mname, "ok", flush=True)

lines = ["# Líneas base (scikit-learn)", "", f"Dataset: `{Path(npz).name}` · entrenamiento {meta['train']} (n, positivos) · prueba {meta['test']} · PCs {npc} "
         f"({meta['explained_variance']:.1%} de varianza) · canal de máscara: {has_mask}", "",
         "| Entrada | Modelo | Evaluación | Accuracy | Precision | Recall | F1 | Kappa | IoU | Notas |", "|---|---|---|---|---|---|---|---|---|---|"]
for v, mo, ev, m, ex in rows:
    lines.append(f"| {v} | {mo} | {ev} | {m['accuracy']} | {m['precision']} | {m['recall']} | {m['f1']} | {m['kappa']} | {m['iou']} | {ex} |")
Path(report).write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))

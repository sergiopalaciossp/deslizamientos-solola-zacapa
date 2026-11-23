#!/usr/bin/env python
"""Entrena el LSTM-FCN (hiperparámetros del artículo) y evalúa en el sitio de prueba.

  Adam + OneCycleLR (lr máx. 1e-4), entropía cruzada, L2 (weight_decay), batch 512, 200 épocas,
  división 70/30 del sitio de entrenamiento (artículo §5.2.2). El sitio de prueba es independiente.

ESTADO: no ejecutado en el entorno de desarrollo (sin PyTorch). Probar primero con --smoke.

Uso:
  python scripts/09_train_lstm_fcn.py --data data/interim/dataset.npz --out outputs/run01
  python scripts/09_train_lstm_fcn.py --smoke --epochs 3
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from landslide_fusion.metrics import confusion_metrics  # noqa: E402
from landslide_fusion.model import LSTMFCN  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--data")
ap.add_argument("--out", default="outputs/run")
ap.add_argument("--epochs", type=int, default=200)
ap.add_argument("--batch-size", type=int, default=512)
ap.add_argument("--max-lr", type=float, default=1e-4)
ap.add_argument("--weight-decay", type=float, default=1e-4, help="L2")
ap.add_argument("--smoke", action="store_true", help="datos sintéticos para probar que todo corre")
ap.add_argument("--seed", type=int, default=0)
a = ap.parse_args()

torch.manual_seed(a.seed)
rng = np.random.default_rng(a.seed)
if a.smoke:
    n, C, T = 600, 7, 209
    X = rng.normal(size=(n, C, T)).astype("float32"); y = rng.integers(0, 2, n)
    X[y == 1, 4, 100:120] += 1.5                       # señal sintética (caída de NDVI)
    d = {"X_train": X[:400], "y_train": y[:400], "X_test": X[400:], "y_test": y[400:]}
else:
    d = dict(np.load(a.data, allow_pickle=True))

Xtr, ytr = d["X_train"], d["y_train"]
perm = rng.permutation(len(ytr)); cut = int(0.7 * len(ytr))                # 70/30 como el artículo
tr, va = perm[:cut], perm[cut:]
dev = "cuda" if torch.cuda.is_available() else "cpu"
model = LSTMFCN(in_channels=Xtr.shape[1], seq_len=Xtr.shape[2]).to(dev)
opt = torch.optim.Adam(model.parameters(), lr=a.max_lr, weight_decay=a.weight_decay)
loader = DataLoader(TensorDataset(torch.tensor(Xtr[tr]), torch.tensor(ytr[tr])), batch_size=a.batch_size, shuffle=True)
sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=a.max_lr, epochs=a.epochs, steps_per_epoch=len(loader))
loss_fn = nn.CrossEntropyLoss()


@torch.no_grad()
def proba(X, bs=2048):
    """Probabilidad de la clase 1 (deslizamiento)."""
    model.eval()
    return np.concatenate([torch.softmax(model(torch.tensor(X[i:i + bs]).to(dev)), 1)[:, 1].cpu().numpy()
                           for i in range(0, len(X), bs)])


def evaluate(X, y):
    pr = proba(X)
    p = (pr >= 0.5).astype(int)
    tp, tn = int(((p == 1) & (y == 1)).sum()), int(((p == 0) & (y == 0)).sum())
    fp, fn = int(((p == 1) & (y == 0)).sum()), int(((p == 0) & (y == 1)).sum())
    out = {"tp": tp, "tn": tn, "fp": fp, "fn": fn, **confusion_metrics(tp, tn, fp, fn)}
    if len(set(y.tolist())) == 2:                      # AUC no depende del umbral 0.5 (útil con clases desbalanceadas)
        from sklearn.metrics import average_precision_score, roc_auc_score
        out["auc"] = float(roc_auc_score(y, pr)); out["auc_pr"] = float(average_precision_score(y, pr))
    return out


best, hist = (-1, None), []
for ep in range(a.epochs):
    model.train(); tot = 0.0
    for xb, yb in loader:
        xb, yb = xb.to(dev), yb.to(dev)
        opt.zero_grad(); loss = loss_fn(model(xb), yb); loss.backward(); opt.step(); sched.step()
        tot += loss.item() * len(yb)
    m = evaluate(Xtr[va], ytr[va])
    hist.append({"epoch": ep + 1, "train_loss": tot / len(tr), "val_f1": m["f1"], "val_kappa": m["kappa"]})
    f1v = 0.0 if m["f1"] != m["f1"] else m["f1"]           # NaN (sin positivos predichos) -> 0
    if f1v > best[0]:
        best = (f1v, {k: v.detach().cpu().clone() for k, v in model.state_dict().items()})
    if (ep + 1) % 10 == 0 or ep == 0:
        print(f"época {ep + 1:3d}  pérdida {hist[-1]['train_loss']:.4f}  val F1 {m['f1']:.4f}  kappa {m['kappa']:.4f}")

model.load_state_dict(best[1])
res = {"train_val": evaluate(Xtr[va], ytr[va]), "test_site": evaluate(d["X_test"], d["y_test"])}
out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
torch.save(best[1], out / "model.pt")
if "ids_test" in d:                                    # probabilidades por unidad -> mapa en QGIS (unir por objeto_id)
    import pandas as pd
    pd.DataFrame({"objeto_id": d["ids_test"], "y": d["y_test"], "prob": proba(d["X_test"])}).to_csv(out / "pred_test.csv", index=False)
(out / "metrics.json").write_text(json.dumps({"results": res, "history": hist}, indent=2))
print(json.dumps(res, indent=2))

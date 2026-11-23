#!/usr/bin/env python
"""Series semanales + variables topográficas + etiquetas -> dataset (.npz) para el LSTM-FCN.

Entrenamiento = un departamento (artículo: Sitio I); prueba = el otro (Sitio II).
Escaladores y PCA se ajustan SOLO con el de entrenamiento.

Independiente del sensor: lee cualquier serie semanal con el esquema de docs/02_diccionario_datos.md
(Landsat 8 o Landsat 8+9).

Archivos de entrada
  --series-*  Series209_*.csv(.gz)
  --topo-*    CSV: objeto_id + columnas pendiente,aspecto,radiacion,rugosidad,TPI,TWI,SPI,sombreado
              (media zonal por objeto; el aspecto con media CIRCULAR: fusion.circular_mean_deg)
  --labels-*  CSV: objeto_id,label   (07_label_segments.py)

Uso:
  python scripts/08_build_dataset.py --series-train data/processed/series_semanales/Series209_Zacapa.csv.gz \\
     --topo-train data/interim/topo_Zacapa.csv --labels-train data/interim/labels_Zacapa.csv \\
     --series-test  data/processed/series_semanales/Series209_Solola.csv.gz \\
     --topo-test  data/interim/topo_Solola.csv  --labels-test  data/interim/labels_Solola.csv \\
     --out data/interim/dataset.npz [--layout tiled_single_channel|per_pc_channel] [--mask] [--neg-ratio 1]
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from landslide_fusion.fusion import (  # noqa: E402
    ChannelScaler, TOPO, TopoPCA, fill_missing, fuse, observed_mask, sanitize_indices,
)
from landslide_fusion.weekly import to_tensor  # noqa: E402

ap = argparse.ArgumentParser()
for k in ("series", "topo", "labels"):
    ap.add_argument(f"--{k}-train", required=True)
    ap.add_argument(f"--{k}-test", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--layout", default="tiled_single_channel", choices=["tiled_single_channel", "per_pc_channel"])
ap.add_argument("--mask", action="store_true", help="agrega canal 0/1 de 'había dato' (recomendado con muchos vacíos)")
ap.add_argument("--fill", default="ffill_bfill", choices=["ffill_bfill", "zero"])
ap.add_argument("--neg-ratio", type=float, default=1.0, help="negativos por positivo en ENTRENAMIENTO (artículo: ~1)")
ap.add_argument("--variance", type=float, default=0.90)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--topo-cols", default=",".join(TOPO),
                help="columnas topográficas del CSV, separadas por coma. Con la entrega actual (7 variables, sin radiación): "
                     "slope_mean,aspect_sin,aspect_cos,rough_mean,tpi_mean,hillshade_mean,twi_mean,lnspi_mean")
a = ap.parse_args()
rng = np.random.default_rng(a.seed)
TOPO_COLS = a.topo_cols.split(",")


def load(series, topo, labels):
    s = pd.read_csv(series)
    x, ids = to_tensor(s)
    t = pd.read_csv(topo).set_index("objeto_id").loc[ids, TOPO_COLS].to_numpy(float)
    y = pd.read_csv(labels).set_index("objeto_id").loc[ids, "label"].to_numpy(int)
    return x, t, y, np.array(ids)


xtr, ttr, ytr, idtr = load(a.series_train, a.topo_train, a.labels_train)
xte, tte, yte, idte = load(a.series_test, a.topo_test, a.labels_test)
# unidades planas (aspecto indefinido): se rellena con la mediana del sitio de ENTRENAMIENTO (sin fuga)
_med = np.nanmedian(ttr, axis=0)
ttr, tte = np.where(np.isnan(ttr), _med, ttr), np.where(np.isnan(tte), _med, tte)

# muestreo balanceado solo en entrenamiento
pos = np.flatnonzero(ytr == 1)
neg = np.flatnonzero(ytr == 0)
keep = np.sort(np.r_[pos, rng.choice(neg, size=min(len(neg), int(round(a.neg_ratio * len(pos)))), replace=False)])
xtr, ttr, ytr, idtr = xtr[keep], ttr[keep], ytr[keep], idtr[keep]
print(f"Entrenamiento: {len(pos)} positivos + {len(keep) - len(pos)} negativos · Prueba: {len(yte)} objetos ({int(yte.sum())} positivos)")

xtr, xte = sanitize_indices(xtr), sanitize_indices(xte)
mtr, mte = observed_mask(xtr), observed_mask(xte)
scaler = ChannelScaler().fit(xtr)
xtr, xte = scaler.transform(xtr), scaler.transform(xte)
xtr, xte = fill_missing(xtr, a.fill), fill_missing(xte, a.fill)

pca = TopoPCA(a.variance).fit(ttr)
Xtr = fuse(xtr, pca.transform(ttr), a.layout, mtr if a.mask else None).astype("float32")
Xte = fuse(xte, pca.transform(tte), a.layout, mte if a.mask else None).astype("float32")

Path(a.out).parent.mkdir(parents=True, exist_ok=True)
np.savez_compressed(a.out, X_train=Xtr, y_train=ytr, ids_train=idtr, X_test=Xte, y_test=yte, ids_test=idte)
meta = {"channels": int(Xtr.shape[1]), "T": int(Xtr.shape[2]), "n_pcs": int(pca.n_components_),
        "explained_variance": float(pca.explained_variance_ratio_.sum()), "layout": a.layout,
        "mask_channel": a.mask, "fill": a.fill, "train": [int(len(ytr)), int(ytr.sum())], "test": [int(len(yte)), int(yte.sum())]}
Path(a.out).with_suffix(".json").write_text(json.dumps(meta, indent=2))
print(meta)

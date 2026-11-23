#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
geosense_pipeline.py  (v2, 2026-11-09)
======================================
Componente SIG de GeoSense: mapeo de deslizamientos por objetos (unidades de ladera)
con series Landsat 8+9 (209 semanas, 2022-2025) y topografía, en Sololá y Zacapa.
Réplica reducida de Wen & Teo (2025).

v2 = el script del Anexo A del informe V01 con estos cambios (los cálculos son los mismos):
  * el LSTM-FCN guarda sus corridas cruzadas en resultados/<zac2sol|sol2zac>_<paper|small>[_r0][_sN]/
    (las mismas carpetas que usaba el notebook colab_lstm_fcn.ipynb), así --analizar las encuentra;
  * --config paper|small fija los hiperparámetros de las dos configuraciones del informe;
  * --semilla (repeticiones del LSTM-FCN) y --sin-mascara (variante sin canal de máscara);
  * --analizar ahora también arma la Tabla 2 (validación + prueba), la réplica intradepartamental
    (Tabla 7), las variantes (Tabla 8), los scores LSTM + área para QGIS y un CSV con todo;
  * si falta un insumo opcional (series, inventario), esa parte se salta con un aviso en vez de detenerse.

Carpeta en Google Drive (la misma de las corridas del informe):
    /content/drive/MyDrive/GeoSense_colab/
        datasets_colab/dataset_{Zac2Sol,Sol2Zac}_L8L9_{r45,r0}.npz (+ .json)
        landslide-fusion-guatemala_colab/...           (repositorio: series, inventario, áreas)
        areas_unidades.csv                             (alternativa a las áreas del repositorio)
        resultados/<corrida>/{metrics.json, pred_test.csv}      (LSTM-FCN)
        resultados_informe/                                        (RF, tablas y figuras)

Uso (una celda de Colab por línea):
    !python geosense_pipeline.py --modo cruzado --modelo lstm --config paper
    !python geosense_pipeline.py --modo cruzado --modelo lstm --config small
    !python geosense_pipeline.py --modo cruzado --modelo lstm --config small --etiquetas r0
    !python geosense_pipeline.py --modo cruzado --modelo rf
    !python geosense_pipeline.py --modo intra   --modelo rf
    !python geosense_pipeline.py --modo intra   --modelo lstm --config paper
    !python geosense_pipeline.py --analizar

Entradas del modelo (canales del tensor X, forma N x C x 209)
    0-5 : R, G, B, NIR, NDVI, BSI (z-score con estadísticos del entrenamiento, huecos ffill/bfill)
    6   : componentes principales topográficas repetidas en un canal ("tiled", lectura A del artículo)
    7   : máscara 0/1 de semana observada
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import average_precision_score, roc_auc_score, roc_curve, precision_recall_curve
from sklearn.model_selection import train_test_split

warnings.filterwarnings("ignore", category=RuntimeWarning)   # nanmedian de semanas vacías

# ----------------------------------------------------------------------------------------------
# 0. CONFIGURACIÓN (lo único que normalmente se edita)
# ----------------------------------------------------------------------------------------------
BASE = os.environ.get("GEOSENSE_BASE", "/content/drive/MyDrive/GeoSense_colab")
DIR_DATASETS = "datasets_colab"             # .npz y .json
DIR_RES_LSTM = "resultados"                 # corridas del LSTM-FCN (mismas carpetas que el notebook original)
DIR_RES = "resultados_informe"              # RF, tablas y figuras
REPO = "landslide-fusion-guatemala_colab"   # carpeta del repositorio descomprimido en Drive

DIRECCIONES = {"Zac2Sol": ("Zacapa", "Solola"), "Sol2Zac": ("Solola", "Zacapa")}
DEPTO_DATASET_PRUEBA = {"Solola": "Zac2Sol", "Zacapa": "Sol2Zac"}   # .npz donde el depto es sitio de prueba
NOMBRE_DEPTO = {"Solola": "Sololá", "Zacapa": "Zacapa"}
SPECTRAL = ["R", "G", "B", "NIR", "NDVI", "BSI"]
SEMILLAS = [0, 1, 2, 3, 4]                 # RF: cinco repeticiones
CONFIGS_LSTM = {                           # las dos configuraciones del informe (Sec. 3.6)
    "paper": dict(epochs=200, batch_size=512, max_lr=1e-4),
    "small": dict(epochs=100, batch_size=32, max_lr=1e-3),
}
ETQ_CONFIG = {"paper": "artículo (bs 512, lr 1e-4, 200 ép.)", "small": "pocos datos (bs 32, lr 1e-3, 100 ép.)"}


def ruta(*partes) -> Path:
    return Path(BASE).joinpath(*partes)


def buscar(nombre: str) -> Path:
    """Busca un archivo por nombre en todo BASE."""
    hits = sorted(glob.glob(str(Path(BASE) / "**" / nombre), recursive=True))
    if not hits:
        raise FileNotFoundError(f"No encontré {nombre} dentro de {BASE}")
    return Path(hits[0])


# ----------------------------------------------------------------------------------------------
# 1. MÉTRICAS (Wen & Teo 2025, §2.5; comisión/omisión con la definición estándar)
# ----------------------------------------------------------------------------------------------
def confusion(y, p) -> dict:
    y, p = np.asarray(y).astype(int), np.asarray(p).astype(int)
    tp = int(((p == 1) & (y == 1)).sum()); tn = int(((p == 0) & (y == 0)).sum())
    fp = int(((p == 1) & (y == 0)).sum()); fn = int(((p == 0) & (y == 1)).sum())
    prec = tp / (tp + fp) if tp + fp else float("nan")
    rec = tp / (tp + fn) if tp + fn else float("nan")
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else float("nan")
    den = (tp + fp) * (fp + tn) + (tp + fn) * (fn + tn)
    kappa = 2 * (tp * tn - fn * fp) / den if den else float("nan")
    return {"tp": tp, "tn": tn, "fp": fp, "fn": fn, "accuracy": (tp + tn) / len(y), "precision": prec,
            "recall": rec, "f1": f1, "kappa": kappa, "commission": 1 - prec, "omission": 1 - rec}


def captura_top(y, prob, fracciones=(0.05, 0.10, 0.20)) -> dict:
    """Fracción de positivos dentro del x % de unidades con mayor probabilidad (uso operativo: priorizar)."""
    y = np.asarray(y); orden = np.argsort(-np.asarray(prob), kind="stable")
    out = {}
    for f in fracciones:
        k = int(round(f * len(y)))
        out[f"captura_top{int(f * 100)}"] = float(y[orden[:k]].sum() / max(y.sum(), 1))
    return out


def evaluar_prob(y, prob, umbral=0.5) -> dict:
    y = np.asarray(y).astype(int); prob = np.asarray(prob, float)
    m = confusion(y, prob >= umbral)
    m.update({"auc": float(roc_auc_score(y, prob)), "auc_pr": float(average_precision_score(y, prob)),
              "tasa_base": float(y.mean()), "n": int(len(y)), "positivas": int(y.sum()), **captura_top(y, prob)})
    return m


def bootstrap_ic(y, prob, fn, n=1000, semilla=0, estratificado=True):
    """IC 95 % por remuestreo de unidades (estratificado para conservar el nº de positivos)."""
    rng = np.random.default_rng(semilla); y = np.asarray(y); prob = np.asarray(prob)
    pos, neg = np.flatnonzero(y == 1), np.flatnonzero(y == 0)
    vals = []
    for _ in range(n):
        idx = np.r_[rng.choice(pos, len(pos)), rng.choice(neg, len(neg))] if estratificado else rng.choice(
            len(y), len(y))
        vals.append(fn(y[idx], prob[idx]))
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


# ----------------------------------------------------------------------------------------------
# 1b. PREPARACIÓN OPCIONAL: topografía zonal y etiquetas desde las capas SIG
#     Requiere: !pip install geopandas rasterio   (no se usa en las corridas reportadas).
# ----------------------------------------------------------------------------------------------
def horn(z, res):
    """Pendiente (°) y aspecto (° horario desde el norte; NaN en plano) con el operador de Horn (1981)."""
    p = np.pad(z, 1, mode="edge")
    a, b, c = p[:-2, :-2], p[:-2, 1:-1], p[:-2, 2:]
    d, f = p[1:-1, :-2], p[1:-1, 2:]
    g, h, i = p[2:, :-2], p[2:, 1:-1], p[2:, 2:]
    dzdx = ((c + 2 * f + i) - (a + 2 * d + g)) / (8 * res)
    dzdy = ((g + 2 * h + i) - (a + 2 * b + c)) / (8 * res)
    grad = np.hypot(dzdx, dzdy)
    pend = np.degrees(np.arctan(grad))
    asp = np.where(grad < 1e-9, np.nan, np.degrees(np.arctan2(-dzdx, dzdy)) % 360.0)
    return pend, asp, dzdx, dzdy


def preparar_topografia(dem_tif, unidades, depto, salida, rasters_extra=None, id_campo=None):
    """DEM 15 m + unidades de ladera -> CSV con medias zonales por objeto_id."""
    import geopandas as gpd
    import rasterio
    from rasterio.features import rasterize
    from scipy import ndimage as ndi
    with rasterio.open(dem_tif) as src:
        z = src.read(1, masked=True).filled(np.nan).astype(float); res = src.res[0]; tr, crs = src.transform, src.crs
    pend, asp, dzdx, dzdy = horn(z, res)
    rug = ndi.maximum_filter(np.nan_to_num(z, nan=-1e9), 3) - ndi.minimum_filter(np.nan_to_num(z, nan=1e9), 3)
    rug[~np.isfinite(z)] = np.nan
    ker = np.ones((3, 3)); ker[1, 1] = 0
    zs = ndi.convolve(np.nan_to_num(z), ker, mode="nearest"); zc = ndi.convolve(np.isfinite(z).astype(float), ker,
                                                                                 mode="nearest")
    tpi = z - zs / np.maximum(zc, 1)
    az, alt = np.radians(360 - 315 + 90), np.radians(45)
    som = 255 * np.clip(np.sin(alt) * np.cos(np.radians(pend)) +
                        np.cos(alt) * np.sin(np.radians(pend)) * np.cos(az - np.arctan2(dzdy, -dzdx)), 0, 1)
    u = gpd.read_file(unidades).to_crs(crs).reset_index(drop=True)
    if "objeto_id" not in u:
        u["objeto_id"] = [f"{depto}_{int(v):07d}" for v in (u[id_campo] if id_campo else u.index)]
    lab = rasterize(((g, k + 1) for k, g in enumerate(u.geometry)), out_shape=z.shape, transform=tr, fill=0,
                    dtype="int32")
    capas = {"slope_mean": pend, "rough_mean": rug, "tpi_mean": tpi, "hillshade_mean": som,
             "aspect_sin": np.sin(np.radians(asp)), "aspect_cos": np.cos(np.radians(asp))}
    for nombre, tif in (rasters_extra or {}).items():
        with rasterio.open(tif) as src:
            capas[nombre] = src.read(1, masked=True).filled(np.nan).astype(float)
    n = len(u); L = lab.ravel(); out = pd.DataFrame({"objeto_id": u["objeto_id"]})
    for nombre, arr in capas.items():
        v = arr.ravel(); ok = np.isfinite(v) & (L > 0)
        s = np.bincount(L[ok], weights=v[ok], minlength=n + 1)[1:]; c = np.bincount(L[ok], minlength=n + 1)[1:]
        out[nombre] = np.where(c > 0, s / np.maximum(c, 1), np.nan)
    out.to_csv(salida, index=False)
    return out


def preparar_etiquetas(unidades, inventario_csv, depto, salida, buffer_m=45.0, id_campo=None, limite=None):
    """Etiqueta = 1 si la unidad intersecta >= 1 punto CONRED (2022-2025) con un búfer de `buffer_m`."""
    import geopandas as gpd
    u = gpd.read_file(unidades).to_crs("EPSG:32616").reset_index(drop=True)
    if "objeto_id" not in u:
        u["objeto_id"] = [f"{depto}_{int(v):07d}" for v in (u[id_campo] if id_campo else u.index)]
    ev = pd.read_csv(inventario_csv)
    ev = ev[(ev["departamento"] == depto) & ev["coord_ok"]]
    pts = gpd.GeoDataFrame(ev, geometry=gpd.points_from_xy(ev.lon, ev.lat), crs="EPSG:4326").to_crs("EPSG:32616")
    if limite is not None:
        pts = pts[pts.within(gpd.read_file(limite).to_crs("EPSG:32616").union_all())]
    if buffer_m > 0:
        pts["geometry"] = pts.buffer(buffer_m)
    j = gpd.sjoin(pts, u[["objeto_id", "geometry"]], how="inner", predicate="intersects")
    n = j.groupby("objeto_id").size()
    out = pd.DataFrame({"objeto_id": u["objeto_id"]})
    out["n_eventos"] = out["objeto_id"].map(n).fillna(0).astype(int)
    out["label"] = (out["n_eventos"] > 0).astype(int)
    out.to_csv(salida, index=False)
    print(f"{depto}: {out.label.sum()} unidades positivas de {len(out)} (búfer {buffer_m} m)")
    return out


def etiquetas_desde_npz(etiquetas="r45"):
    """Recupera las etiquetas completas de cada departamento desde los .npz (bloque de prueba)."""
    for depto, dirn in DEPTO_DATASET_PRUEBA.items():
        d, _ = cargar_npz(dirn, etiquetas)
        f = ruta(REPO, "data", "processed", "etiquetas", f"labels_{etiquetas}_{depto}.csv")
        f.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame({"objeto_id": d["ids_test"], "label": d["y_test"].astype(int)}).to_csv(f, index=False)
        print(f"{f.name}: {int(d['y_test'].sum())} positivas de {len(d['y_test'])}")


# ----------------------------------------------------------------------------------------------
# 2. CONSTRUCCIÓN DEL DATASET (equivalente a scripts/08_build_dataset.py --mask)
# ----------------------------------------------------------------------------------------------
def series_a_tensor(csv: Path, n_semanas=209):
    s = pd.read_csv(csv, usecols=["objeto_id", "semana", *SPECTRAL])
    s = s.sort_values(["objeto_id", "semana"])
    ids = s["objeto_id"].drop_duplicates().to_numpy()
    x = s[SPECTRAL].to_numpy(float).reshape(len(ids), n_semanas, 6).transpose(0, 2, 1)
    return x, ids


def rellenar(x):
    """ffill y luego bfill a lo largo del tiempo; unidades sin ningún dato -> 0 (tras el z-score)."""
    N, C, T = x.shape
    ok = ~np.isnan(x[:, 0, :]); t = np.arange(T)[None, :]
    last = np.maximum.accumulate(np.where(ok, t, -1), axis=1)
    nxt = np.minimum.accumulate(np.where(ok, t, T)[:, ::-1], axis=1)[:, ::-1]
    idx = np.clip(np.where(last >= 0, last, nxt), 0, T - 1)
    out = np.take_along_axis(x, idx[:, None, :].repeat(C, axis=1), axis=2)
    out[~ok.any(axis=1)] = 0.0
    return out


class PCATopo:
    """Estandariza la topografía, PCA con >= `var` de varianza, z-score de los PCs. Solo con entrenamiento."""

    def __init__(self, var=0.90):
        self.var = var

    def fit(self, t):
        self.mu, self.sd = np.nanmean(t, 0), np.nanstd(t, 0); self.sd[self.sd == 0] = 1
        z = np.nan_to_num((t - self.mu) / self.sd)
        k = int(np.searchsorted(np.cumsum(PCA().fit(z).explained_variance_ratio_), self.var) + 1)
        self.pca = PCA(n_components=k).fit(z)
        sc = self.pca.transform(z); self.pmu, self.psd = sc.mean(0), sc.std(0); self.psd[self.psd == 0] = 1
        return self

    def transform(self, t):
        return (self.pca.transform(np.nan_to_num((t - self.mu) / self.sd)) - self.pmu) / self.psd


def construir_dataset(serie_tr, topo_tr, etq_tr, serie_te, topo_te, etq_te, topo_cols, salida, semilla=0,
                      neg_ratio=1.0):
    rng = np.random.default_rng(semilla)

    def cargar(serie, topo, etq):
        x, ids = series_a_tensor(serie)
        t = pd.read_csv(topo).set_index("objeto_id").loc[ids, topo_cols].to_numpy(float)
        y = pd.read_csv(etq).set_index("objeto_id").loc[ids, "label"].to_numpy(int)
        return x, t, y, ids

    xtr, ttr, ytr, idtr = cargar(serie_tr, topo_tr, etq_tr)
    xte, tte, yte, idte = cargar(serie_te, topo_te, etq_te)
    pos, neg = np.flatnonzero(ytr == 1), np.flatnonzero(ytr == 0)
    keep = np.sort(np.r_[pos, rng.choice(neg, int(round(neg_ratio * len(pos))), replace=False)])
    xtr, ttr, ytr, idtr = xtr[keep], ttr[keep], ytr[keep], idtr[keep]
    for x in (xtr, xte):                                   # D23: NDVI/BSI en [-1, 1]
        x[:, 4:6] = np.clip(x[:, 4:6], -1, 1)
    mtr, mte = ~np.isnan(xtr[:, 0]), ~np.isnan(xte[:, 0])
    mu = np.nanmean(xtr, axis=(0, 2), keepdims=True); sd = np.nanstd(xtr, axis=(0, 2), keepdims=True); sd[sd == 0] = 1
    xtr, xte = rellenar((xtr - mu) / sd), rellenar((xte - mu) / sd)
    pca = PCATopo().fit(ttr)

    def fusionar(x, pcs, m):
        T = x.shape[2]; k = pcs.shape[1]
        topo = np.tile(pcs, (1, int(np.ceil(T / k))))[:, :T][:, None, :]
        return np.concatenate([x, topo, m[:, None, :].astype(float)], axis=1).astype("float32")

    Xtr, Xte = fusionar(xtr, pca.transform(ttr), mtr), fusionar(xte, pca.transform(tte), mte)
    Path(salida).parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(salida, X_train=Xtr, y_train=ytr, ids_train=idtr, X_test=Xte, y_test=yte, ids_test=idte)
    meta = {"channels": int(Xtr.shape[1]), "T": int(Xtr.shape[2]), "n_pcs": int(pca.pca.n_components_),
            "explained_variance": float(pca.pca.explained_variance_ratio_.sum()), "layout": "tiled_single_channel",
            "mask_channel": True, "fill": "ffill_bfill", "topo_cols": list(topo_cols),
            "train": [int(len(ytr)), int(ytr.sum())], "test": [int(len(yte)), int(yte.sum())]}
    Path(salida).with_suffix(".json").write_text(json.dumps(meta, indent=2))
    print(Path(salida).name, meta)
    return meta


# ----------------------------------------------------------------------------------------------
# 3. LECTURA DE LOS .npz Y VARIANTES DE ENTRADA
# ----------------------------------------------------------------------------------------------
def cargar_npz(direccion: str, etiquetas="r45"):
    f = buscar(f"dataset_{direccion}_L8L9_{etiquetas}.npz")
    d = dict(np.load(f, allow_pickle=True))
    meta = json.loads(f.with_suffix(".json").read_text())
    return d, meta


def variante(X, meta, cual: str):
    """Aplana el tensor (N, C, T) en un vector por unidad para Random Forest.
    espectral : canales 0-5 (+ máscara)   topografia : los k PCs   fusionado : todo."""
    k = int(meta["n_pcs"]); C = X.shape[1]
    esp = [X[:, :6].reshape(len(X), -1)]
    if meta.get("mask_channel", C > 7) and C > 7:
        esp.append(X[:, 7])
    pcs = X[:, 6, :k]                                      # el canal tiled empieza con PC1..PCk
    if cual == "espectral":
        return np.hstack(esp)
    if cual == "topografia":
        return pcs
    if cual == "fusionado":
        return np.hstack(esp + [pcs])
    raise ValueError(cual)


# ----------------------------------------------------------------------------------------------
# 4. MODELOS
# ----------------------------------------------------------------------------------------------
def random_forest(Xtr, ytr, semilla):
    rf = RandomForestClassifier(n_estimators=500, max_features="sqrt", min_samples_leaf=2,
                                n_jobs=-1, random_state=semilla)
    return rf.fit(Xtr, ytr)


def lstm_fcn_entrenar(Xtr, ytr, Xte, epochs=200, batch_size=512, max_lr=1e-4, weight_decay=1e-4, semilla=0):
    """Idéntico a scripts/09_train_lstm_fcn.py: 70/30 dentro del entrenamiento, Adam + OneCycleLR,
    entropía cruzada, se guarda el estado con mejor F1 de validación. Devuelve prob. de la clase 1."""
    import torch
    from torch import nn
    from torch.utils.data import DataLoader, TensorDataset

    class SE(nn.Module):
        def __init__(self, ch, r=16):
            super().__init__()
            h = max(ch // r, 4)
            self.fc = nn.Sequential(nn.Linear(ch, h), nn.ReLU(), nn.Linear(h, ch), nn.Sigmoid())

        def forward(self, x):
            return x * self.fc(x.mean(2)).unsqueeze(2)

    class LSTMFCN(nn.Module):
        def __init__(self, C, T):
            super().__init__()
            self.fcn = nn.Sequential(
                nn.Conv1d(C, 128, 8, padding="same"), nn.BatchNorm1d(128), nn.ReLU(), SE(128),
                nn.Conv1d(128, 256, 5, padding="same"), nn.BatchNorm1d(256), nn.ReLU(), SE(256),
                nn.Conv1d(256, 128, 3, padding="same"), nn.BatchNorm1d(128), nn.ReLU())
            self.lstm = nn.LSTM(T, 100, batch_first=True)    # "dimension shuffle": C pasos de T valores
            self.drop = nn.Dropout(0.8)
            self.head = nn.Linear(128 + 100, 2)

        def forward(self, x):
            a = self.fcn(x).mean(2)
            o, _ = self.lstm(x)
            return self.head(torch.cat([a, self.drop(o[:, -1])], 1))

    torch.manual_seed(semilla); rng = np.random.default_rng(semilla)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    if dev == "cpu":
        print("AVISO: no hay GPU. En Colab: Entorno de ejecución > Cambiar tipo de entorno > GPU T4.")
    perm = rng.permutation(len(ytr)); cut = int(0.7 * len(ytr)); tr, va = perm[:cut], perm[cut:]
    model = LSTMFCN(Xtr.shape[1], Xtr.shape[2]).to(dev)
    opt = torch.optim.Adam(model.parameters(), lr=max_lr, weight_decay=weight_decay)
    dl = DataLoader(TensorDataset(torch.tensor(Xtr[tr]), torch.tensor(ytr[tr]).long()), batch_size=batch_size,
                    shuffle=True)
    sch = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=max_lr, epochs=epochs, steps_per_epoch=len(dl))
    lossf = nn.CrossEntropyLoss()

    @torch.no_grad()
    def prob(X):
        model.eval()
        return np.concatenate([torch.softmax(model(torch.tensor(X[i:i + 2048]).to(dev)), 1)[:, 1].cpu().numpy()
                               for i in range(0, len(X), 2048)])

    mejor = (-1.0, None)
    for ep in range(epochs):
        model.train()
        for xb, yb in dl:
            xb, yb = xb.to(dev), yb.to(dev)
            opt.zero_grad(); lossf(model(xb), yb).backward(); opt.step(); sch.step()
        f1 = confusion(ytr[va], prob(Xtr[va]) >= 0.5)["f1"]
        f1 = -0.5 if np.isnan(f1) else f1
        if f1 > mejor[0]:
            mejor = (f1, {k: v.detach().cpu().clone() for k, v in model.state_dict().items()})
        if (ep + 1) % 10 == 0 or ep == 0:
            print(f"  época {ep + 1:3d}  F1 val {f1:.4f}")
    model.load_state_dict(mejor[1])
    return prob(Xtr[va]), ytr[va], prob(Xte)


# ----------------------------------------------------------------------------------------------
# 5. EXPERIMENTOS
# ----------------------------------------------------------------------------------------------
def particiones(modo: str, etiquetas: str, semilla: int, sin_mascara=False):
    """Devuelve [(nombre, Xtr, ytr, Xte, yte, ids_te, meta)] según el modo."""
    out = []
    if modo == "cruzado":
        for dirn in DIRECCIONES:
            d, meta = cargar_npz(dirn, etiquetas)
            out.append((dirn, d["X_train"], d["y_train"].astype(int), d["X_test"], d["y_test"].astype(int),
                        d["ids_test"], meta))
    elif modo == "intra":
        for depto, dirn in DEPTO_DATASET_PRUEBA.items():
            d, meta = cargar_npz(dirn, etiquetas)
            X, y, ids = d["X_test"], d["y_test"].astype(int), d["ids_test"]
            itr, ite = train_test_split(np.arange(len(y)), test_size=0.30, stratify=y, random_state=semilla)
            rng = np.random.default_rng(semilla)                     # balancear solo el entrenamiento
            p, n = itr[y[itr] == 1], itr[y[itr] == 0]
            itr = np.sort(np.r_[p, rng.choice(n, len(p), replace=False)])
            out.append((f"{depto}_intra", X[itr], y[itr], X[ite], y[ite], ids[ite], meta))
    else:
        raise ValueError(modo)
    if sin_mascara:                                                  # variante de la Tabla 8: quitar el canal 7
        out = [(n, a[:, :7], b, c[:, :7], d, e, {**m, "mask_channel": False}) for n, a, b, c, d, e, m in out]
    return out


def correr_rf(modo="cruzado", etiquetas="r45", variantes=("espectral", "topografia", "fusionado"),
              sin_mascara=False):
    filas = []
    suf = "-sinmascara" if sin_mascara else ""
    for s in SEMILLAS:
        # cruzado: el .npz trae un único muestreo de negativos, así que la semilla solo cambia el bosque.
        # intra: la semilla cambia la partición 70/30, el muestreo de negativos y el bosque.
        for nombre, Xtr, ytr, Xte, yte, ids_te, meta in particiones(modo, etiquetas, s, sin_mascara):
            for v in variantes:
                rf = random_forest(variante(Xtr, meta, v), ytr, s)
                prob = rf.predict_proba(variante(Xte, meta, v))[:, 1]
                m = evaluar_prob(yte, prob)
                m.update({"experimento": nombre, "etiquetas": etiquetas, "entrada": v + suf, "semilla": s,
                          "modelo": "RF"})
                filas.append(m)
                carpeta = ruta(DIR_RES, f"rf_{modo}_{nombre}_{etiquetas}_{v}{suf}_s{s}")
                carpeta.mkdir(parents=True, exist_ok=True)
                pd.DataFrame({"objeto_id": ids_te, "y": yte, "prob": prob}).to_csv(carpeta / "pred_test.csv",
                                                                                   index=False)
                if v == "fusionado" and not sin_mascara:
                    np.save(carpeta / "importancias.npy", rf.feature_importances_)
                print(f"RF {modo:8s} {nombre:12s} {v + suf:10s} s{s} AUC {m['auc']:.3f} AP {m['auc_pr']:.3f} "
                      f"F1 {m['f1']:.3f}")
    df = pd.DataFrame(filas)
    ruta(DIR_RES).mkdir(parents=True, exist_ok=True)
    df.to_csv(ruta(DIR_RES, f"rf_{modo}_{etiquetas}{suf}.csv"), index=False)
    return df


def carpeta_lstm(modo, nombre, config, etiquetas, semilla, sin_mascara) -> Path:
    suf = ("_r0" if etiquetas == "r0" else "") + (f"_s{semilla}" if semilla else "") + \
          ("_sinmascara" if sin_mascara else "")
    if modo == "cruzado":                 # mismas carpetas que colab_lstm_fcn.ipynb: zac2sol_paper, ...
        return ruta(DIR_RES_LSTM, f"{nombre.lower()}_{config}{suf}")
    return ruta(DIR_RES, f"lstm_intra_{nombre}_{config}{suf}")


def correr_lstm(modo="cruzado", etiquetas="r45", config="paper", semilla=0, sin_mascara=False, **kw):
    hp = {**CONFIGS_LSTM[config], **{k: v for k, v in kw.items() if v is not None}}
    filas = []
    for nombre, Xtr, ytr, Xte, yte, ids_te, meta in particiones(modo, etiquetas, semilla, sin_mascara):
        print(f"LSTM-FCN {modo} {nombre} {config} {etiquetas} semilla {semilla} {hp}")
        pv, yv, prob = lstm_fcn_entrenar(Xtr.astype("float32"), ytr, Xte.astype("float32"), semilla=semilla, **hp)
        m = evaluar_prob(yte, prob)
        m.update({"experimento": nombre, "etiquetas": etiquetas, "entrada": "fusionado", "modelo": "LSTM-FCN",
                  "config": config, "semilla": semilla, **hp})
        filas.append(m)
        carpeta = carpeta_lstm(modo, nombre, config, etiquetas, semilla, sin_mascara)
        carpeta.mkdir(parents=True, exist_ok=True)
        pd.DataFrame({"objeto_id": ids_te, "y": yte, "prob": prob}).to_csv(carpeta / "pred_test.csv", index=False)
        (carpeta / "metrics.json").write_text(json.dumps(
            {"test_site": m, "val": evaluar_prob(yv, pv), "hiperparametros": hp}, indent=2, default=float))
        print(f"  -> {carpeta}  AUC prueba {m['auc']:.3f}  AP {m['auc_pr']:.3f}")
    return pd.DataFrame(filas)


# ----------------------------------------------------------------------------------------------
# 6. ANÁLISIS DE LO QUE HAYA EN resultados/ Y resultados_informe/
# ----------------------------------------------------------------------------------------------
PAT_LSTM = re.compile(r"^(zac2sol|sol2zac)_(paper|small)(_r0)?(?:_s(\d+))?(_sinmascara)?$")
DIR_DE = {"zac2sol": "Zac2Sol", "sol2zac": "Sol2Zac"}


def corridas_lstm():
    """Todas las corridas cruzadas del LSTM-FCN en resultados/: [(carpeta, dirección, config, etq, semilla, sm)]."""
    out = []
    for f in sorted(ruta(DIR_RES_LSTM).glob("*/pred_test.csv")):
        m = PAT_LSTM.match(f.parent.name)
        if m:
            out.append((f.parent, DIR_DE[m.group(1)], m.group(2), "r0" if m.group(3) else "r45",
                        int(m.group(4) or 0), bool(m.group(5))))
    return out


def area_por_unidad():
    """Área (ha) de cada unidad de ladera: línea base trivial 'unidad más grande = más riesgo'."""
    try:
        a = pd.concat([pd.read_csv(buscar("Solola_objeto_id_provisional.csv"), usecols=["objeto_id", "area_ha"]),
                       pd.read_csv(buscar("Zacapa_objeto_id.csv"), usecols=["objeto_id", "area_ha"])])
    except FileNotFoundError:
        a = pd.read_csv(buscar("areas_unidades.csv"), usecols=["objeto_id", "area_ha"])
    return a.drop_duplicates("objeto_id").set_index("objeto_id")["area_ha"]


def _metricas_con_ic(y, prob, n_boot):
    m = evaluar_prob(y, prob)
    m["auc_ic"] = bootstrap_ic(y, prob, roc_auc_score, n_boot)
    m["ap_ic"] = bootstrap_ic(y, prob, average_precision_score, n_boot)
    return m


def analizar(n_boot=1000):
    filas, curvas = [], {}
    area = area_por_unidad()
    # --- LSTM-FCN cruzado (Tablas 2 y 3) ---
    for carpeta, dirn, conf, etq, sem, sm in corridas_lstm():
        d = pd.read_csv(carpeta / "pred_test.csv")
        m = _metricas_con_ic(d.y.values, d.prob.values, n_boot)
        m.update({"experimento": dirn if etq == "r45" else f"{dirn} ({etq})", "modelo": "LSTM-FCN",
                  "entrada": "fusionado" + ("-sinmascara" if sm else ""), "config": ETQ_CONFIG[conf],
                  "semilla": sem, "corrida": carpeta.name})
        filas.append(m)
        if etq == "r45" and sem == 0 and not sm:
            curvas[f"LSTM-FCN {'artículo' if conf == 'paper' else 'pocos datos'} {dirn}"] = (d.y.values, d.prob.values)
            if dirn not in [r["experimento"] for r in filas if r["modelo"] == "Área"]:
                pa = area.reindex(d.objeto_id).to_numpy()
                ma = _metricas_con_ic(d.y.values, pa / np.nanmax(pa), n_boot)
                for k in ("precision", "recall", "f1", "kappa", "accuracy", "commission", "omission"):
                    ma[k] = float("nan")                                   # no hay umbral natural
                ma.update({"experimento": dirn, "modelo": "Área", "entrada": "área (ha)", "config": "sin entrenamiento"})
                filas.append(ma); curvas[f"Área {dirn}"] = (d.y.values, pa)
    # --- LSTM-FCN intradepartamental (Tabla 7) ---
    for f in sorted(ruta(DIR_RES).glob("lstm_intra_*/pred_test.csv")):
        d = pd.read_csv(f)
        m = _metricas_con_ic(d.y.values, d.prob.values, n_boot)
        mm = re.match(r"lstm_intra_(\w+?)_intra_(paper|small)(_r0)?", f.parent.name)
        depto, conf, r0 = (mm.groups() if mm else ("?", "paper", None))
        m.update({"experimento": f"{depto}_intra ({'r0' if r0 else 'r45'})", "modelo": "LSTM-FCN",
                  "entrada": "fusionado", "config": ETQ_CONFIG.get(conf, conf), "corrida": f.parent.name})
        filas.append(m)
    # --- Random Forest (Tablas 3, 7 y 8) ---
    for f in sorted(ruta(DIR_RES).glob("rf_*_s0/pred_test.csv")):
        mm = re.match(r"rf_(cruzado|intra)_(.+)_(r45|r0)_([\w\-]+?)_s0$", f.parent.name)
        if not mm:
            continue
        modo, dirn, etq, entrada = mm.groups()
        semillas = sorted(ruta(DIR_RES).glob(f"rf_{modo}_{dirn}_{etq}_{entrada}_s*/pred_test.csv"))
        P = [pd.read_csv(g) for g in semillas]
        if modo == "intra":             # la partición cambia con la semilla: media de las métricas (y su rango)
            ms = [evaluar_prob(p.y, p.prob) for p in P]
            m = {k: float(np.mean([x[k] for x in ms])) for k in ms[0]}
            m.update({"auc_ic": (min(x["auc"] for x in ms), max(x["auc"] for x in ms)),
                      "ap_ic": (min(x["auc_pr"] for x in ms), max(x["auc_pr"] for x in ms))})
            m.update({"experimento": f"{dirn} ({etq})", "modelo": "RF", "entrada": entrada,
                      "config": f"media de {len(P)} particiones (rango)"})
            filas.append(m)
            continue
        d = P[0].copy(); d["prob"] = np.mean([p.prob.values for p in P], axis=0)    # promedio de las semillas
        m = _metricas_con_ic(d.y.values, d.prob.values, n_boot)
        m["sd_auc_semillas"] = float(np.std([roc_auc_score(p.y, p.prob) for p in P]))
        m.update({"experimento": dirn if etq == "r45" else f"{dirn} ({etq})", "modelo": "RF", "entrada": entrada,
                  "config": f"{len(P)} semillas promediadas"})
        filas.append(m)
        if entrada == "fusionado" and etq == "r45":
            curvas[f"RF {dirn}"] = (d.y.values, d.prob.values)
    tabla = pd.DataFrame(filas)
    if len(tabla):
        for c in ("auc_ic", "ap_ic"):
            tabla[c + "_inf"] = [v[0] if isinstance(v, (tuple, list)) else np.nan for v in tabla[c]]
            tabla[c + "_sup"] = [v[1] if isinstance(v, (tuple, list)) else np.nan for v in tabla[c]]
        tabla = tabla.drop(columns=["auc_ic", "ap_ic"])
    ruta(DIR_RES).mkdir(parents=True, exist_ok=True)
    tabla.to_csv(ruta(DIR_RES, "tabla_resumen.csv"), index=False)
    for paso in (lambda: figuras(curvas), tabla_lstm, diagnostico_area, importancias_rf, figura_series,
                 exportar_scores):
        try:
            paso()
        except (FileNotFoundError, KeyError, ValueError, IndexError) as e:
            print(f"AVISO: se omitió {getattr(paso, '__name__', 'figuras')}: {e}")
    compilar_todo()
    return tabla


def tabla_lstm():
    """Tabla 2: LSTM-FCN, validación (30 % balanceado del entrenamiento) y prueba (departamento completo)."""
    filas = []
    for carpeta, dirn, conf, etq, sem, sm in corridas_lstm():
        d = pd.read_csv(carpeta / "pred_test.csv"); te = evaluar_prob(d.y, d.prob)
        va = {}
        mj = carpeta / "metrics.json"
        if mj.exists():
            j = json.loads(mj.read_text())
            va = j.get("val") or j.get("validation") or j.get("val_metrics") or {}
        fila = {"direccion": dirn, "etiquetas": etq, "config": ETQ_CONFIG[conf], "semilla": sem,
                "sin_mascara": sm, "corrida": carpeta.name}
        for k in ("f1", "kappa", "auc"):
            fila[f"val_{k}"] = va.get(k, np.nan)
        for k in ("precision", "recall", "f1", "kappa", "auc", "auc_pr", "tasa_base"):
            fila[f"prueba_{k}"] = te[k]
        filas.append(fila)
    t = pd.DataFrame(filas); t.to_csv(ruta(DIR_RES, "tabla2_lstm_validacion_prueba.csv"), index=False)
    if len(t):   # repeticiones con varias semillas (Tabla 8): media y rango por corrida base
        g = t.groupby(["direccion", "etiquetas", "config", "sin_mascara"])
        r = g.agg(n_semillas=("semilla", "size"), auc_media=("prueba_auc", "mean"), auc_min=("prueba_auc", "min"),
                  auc_max=("prueba_auc", "max"), ap_media=("prueba_auc_pr", "mean")).reset_index()
        r.to_csv(ruta(DIR_RES, "lstm_semillas.csv"), index=False)
    return t


def figuras(curvas):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    for dirn, titulo in (("Zac2Sol", "Zacapa → Sololá"), ("Sol2Zac", "Sololá → Zacapa")):
        sel = {k: v for k, v in curvas.items() if dirn in k}
        if not sel:
            continue
        fig, ax = plt.subplots(1, 3, figsize=(13, 4))
        for nombre, (y, p) in sel.items():
            et = nombre.replace(dirn, "").strip()
            fpr, tpr, _ = roc_curve(y, p); ax[0].plot(fpr, tpr, label=et)
            pr, rc, _ = precision_recall_curve(y, p); ax[1].plot(rc, pr, label=et)
            o = np.argsort(-p, kind="stable"); cap = np.cumsum(y[o]) / y.sum()
            ax[2].plot(np.arange(1, len(y) + 1) / len(y), cap, label=et)
        y0 = next(iter(sel.values()))[0]
        ax[0].plot([0, 1], [0, 1], "k:", lw=1); ax[0].set(xlabel="Tasa de falsos positivos", ylabel="Recall", title="ROC")
        ax[1].axhline(y0.mean(), color="k", ls=":", lw=1)
        ax[1].set(xlabel="Recall", ylabel="Precisión", title="Precisión-recall", ylim=(0, 0.2))
        ax[2].plot([0, 1], [0, 1], "k:", lw=1)
        ax[2].set(xlabel="Fracción de unidades revisadas (de mayor a menor prob.)",
                  ylabel="Fracción de eventos capturados", title="Curva de captura")
        for a in ax:
            a.grid(alpha=.3)
        ax[1].legend(fontsize=8, loc="upper right")
        fig.suptitle(titulo); fig.tight_layout()
        for ext in ("pdf", "png"):
            fig.savefig(ruta(DIR_RES, f"curvas_{dirn}.{ext}"), dpi=150)
        plt.close(fig)


def predicciones(corrida: str) -> pd.DataFrame:
    """pred_test.csv de una corrida LSTM ('zac2sol_paper') o de RF ('rf:Zac2Sol:fusionado')."""
    if corrida.startswith("rf:"):
        _, dirn, entrada = corrida.split(":")
        P = [pd.read_csv(g) for g in sorted(ruta(DIR_RES).glob(f"rf_cruzado_{dirn}_r45_{entrada}_s*/pred_test.csv"))]
        d = P[0].copy(); d["prob"] = np.mean([p.prob.values for p in P], axis=0)
        return d
    return pd.read_csv(ruta(DIR_RES_LSTM, corrida, "pred_test.csv"))


def diagnostico_area():
    """Tabla 5: ¿aporta el modelo algo más allá del tamaño de la unidad? y Tabla 4: tasa por quintil de área."""
    from scipy.stats import rankdata, spearmanr
    area = area_por_unidad(); filas = []
    corridas = {"LSTM-FCN artículo": "{d}_paper", "LSTM-FCN pocos datos": "{d}_small",
                "RF fusionado": "rf:{D}:fusionado", "RF espectral": "rf:{D}:espectral", "RF topografía": "rf:{D}:topografia"}
    for D in DIRECCIONES:
        for nombre, patron in corridas.items():
            try:
                d = predicciones(patron.format(d=D.lower(), D=D))
            except (FileNotFoundError, IndexError):
                continue
            y, p, ar = d.y.values, d.prob.values, area.reindex(d.objeto_id).values
            q = pd.qcut(ar, 5, labels=False)
            ok = [i for i in range(5) if 0 < y[q == i].sum() < (q == i).sum()]
            filas.append({"direccion": D, "corrida": nombre, "auc": roc_auc_score(y, p),
                          "rho_area": spearmanr(p, ar)[0],
                          "auc_estratos_area": np.average([roc_auc_score(y[q == i], p[q == i]) for i in ok],
                                                          weights=[y[q == i].sum() for i in ok]),
                          "auc_area_mas_modelo": roc_auc_score(y, rankdata(p) + rankdata(ar)),
                          "ap_area_mas_modelo": average_precision_score(y, rankdata(p) + rankdata(ar))})
    t = pd.DataFrame(filas); t.to_csv(ruta(DIR_RES, "diagnostico_area.csv"), index=False)
    q_rows = []
    for D, (_, te) in DIRECCIONES.items():
        try:
            d = predicciones(f"{D.lower()}_paper")
        except FileNotFoundError:
            continue
        ar = area.reindex(d.objeto_id).values
        g = pd.DataFrame({"q": pd.qcut(ar, 5, labels=[f"Q{i}" for i in range(1, 6)]), "y": d.y, "a": ar})
        g = g.groupby("q", observed=True).agg(area_min=("a", "min"), area_max=("a", "max"), positivas=("y", "sum"),
                                              unidades=("y", "size"), tasa=("y", "mean")).reset_index()
        g.insert(0, "departamento", te); q_rows.append(g)
    if q_rows:
        pd.concat(q_rows).to_csv(ruta(DIR_RES, "tasa_por_quintil_area.csv"), index=False)
    return t


def importancias_rf(T=209):
    """Importancia de Gini del RF fusionado agregada por canal y por época del año (5 semillas)."""
    filas = []
    for D in DIRECCIONES:
        imps = [np.load(f) for f in sorted(ruta(DIR_RES).glob(f"rf_cruzado_{D}_r45_fusionado_s*/importancias.npy"))]
        if not imps:
            continue
        imp = np.mean(imps, axis=0)
        mes = (pd.Timestamp("2022-01-01") + pd.to_timedelta(np.arange(T) * 7, unit="D")).month
        lluvia = (mes >= 5) & (mes <= 10)
        for c, nom in enumerate(SPECTRAL + ["máscara"]):
            v = imp[c * T:(c + 1) * T]
            filas.append({"direccion": D, "grupo": nom, "importancia": v.sum(),
                          "en_lluvias": v[lluvia].sum() / max(v.sum(), 1e-12)})
        filas.append({"direccion": D, "grupo": "PCs topográficos", "importancia": imp[7 * T:].sum(), "en_lluvias": np.nan})
    t = pd.DataFrame(filas); t.to_csv(ruta(DIR_RES, "importancias_rf.csv"), index=False)
    return t


def figura_series():
    """Figura 2 y Tabla 6: mediana semanal de NDVI/BSI con y sin reporte; contraste espectral estático."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    from scipy.stats import rankdata
    inv = pd.read_csv(buscar("conred_movimientos_masa_2022_2025.csv")); contraste = []; area = area_por_unidad()
    fechas = pd.Timestamp("2022-01-01") + pd.to_timedelta(np.arange(209) * 7, unit="D")
    fig, ax = plt.subplots(3, 2, figsize=(13, 8), sharex=True, gridspec_kw={"height_ratios": [2, 2, 1.2]})
    for j, (depto, dirn) in enumerate((("Solola", "Zac2Sol"), ("Zacapa", "Sol2Zac"))):
        x, ids = series_a_tensor(buscar(f"Series209_{depto}_L8L9.csv.gz"))
        y = predicciones(f"{dirn.lower()}_paper").set_index("objeto_id").loc[ids, "y"].to_numpy()
        for i, (c, nom) in enumerate(((4, "NDVI"), (5, "BSI"))):
            for lab, col, et in ((0, "0.6", "sin reporte"), (1, "C3", "con reporte CONRED")):
                v = x[y == lab, c, :]
                n_ok = (~np.isnan(v)).sum(0)
                with np.errstate(all="ignore"):
                    med = np.where(n_ok >= 5, np.nanmedian(v, 0), np.nan)
                ax[i, j].plot(fechas, med, color=col, lw=1.2, label=et)
            ax[i, j].set_ylabel(nom); ax[i, j].grid(alpha=.3)
        ax[0, j].set_title(NOMBRE_DEPTO[depto]); ax[0, j].legend(fontsize=8)
        for c, nom in ((4, "NDVI"), (5, "BSI")):
            med_u = np.nanmedian(x[:, c, :], axis=1); ok = ~np.isnan(med_u)
            sg = -1 if nom == "NDVI" else 1
            contraste.append({"departamento": depto, "variable": nom,
                              "mediana_con_reporte": float(np.median(med_u[ok & (y == 1)])),
                              "mediana_sin_reporte": float(np.median(med_u[ok & (y == 0)])),
                              "auc_sin_modelo": float(roc_auc_score(y[ok], sg * med_u[ok])),
                              "auc_mas_area": float(roc_auc_score(y[ok], rankdata(sg * med_u[ok])
                                                                  + rankdata(area.reindex(ids[ok]).values)))})
        cov = (~np.isnan(x[:, 0, :])).mean(0)
        ax[2, j].fill_between(fechas, cov, color="C0", alpha=.35, step="mid", label="unidades con dato")
        ev = inv[inv.departamento == depto].groupby("semana").size().reindex(range(1, 210), fill_value=0)
        a2 = ax[2, j].twinx(); a2.bar(fechas, ev.values, width=6, color="C3", alpha=.8); a2.set_ylabel("eventos")
        ax[2, j].set_ylabel("fracción con dato"); ax[2, j].set_ylim(0, 1); ax[2, j].grid(alpha=.3)
    for a in ax.ravel():
        a.xaxis.set_major_locator(mdates.YearLocator()); a.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(ruta(DIR_RES, f"series_y_eventos.{ext}"), dpi=150)
    plt.close(fig)
    pd.DataFrame(contraste).to_csv(ruta(DIR_RES, "contraste_espectral.csv"), index=False)


def exportar_scores():
    """Score LSTM-FCN (artículo) + área por unidad, para los mapas en QGIS. Mayor score = mayor susceptibilidad.
    score_lstm_area = media de los rangos percentiles de la probabilidad y del área (0-1, dentro del depto)."""
    area = area_por_unidad(); partes = []
    for D, (_, te) in DIRECCIONES.items():
        try:
            d = predicciones(f"{D.lower()}_paper")
        except FileNotFoundError:
            continue
        t = pd.DataFrame({"unit_id": d.objeto_id, "departamento": NOMBRE_DEPTO[te], "y_real": d.y.astype(int),
                          "area_ha": area.reindex(d.objeto_id).values.round(4), "prob_lstm": d.prob})
        t["score_lstm_area"] = ((t.prob_lstm.rank(pct=True) + t.area_ha.rank(pct=True)) / 2).round(6)
        t["clase_quintil"] = pd.qcut(t.score_lstm_area.rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
        t = t[["unit_id", "departamento", "score_lstm_area", "y_real", "area_ha", "prob_lstm", "clase_quintil"]]
        t.to_csv(ruta(DIR_RES, f"scores_lstm_area_{te}.csv"), index=False, encoding="utf-8-sig")
        print(f"scores_lstm_area_{te}.csv: {len(t)} unidades, AUC {roc_auc_score(t.y_real, t.score_lstm_area):.3f}")
        partes.append(t)
    if partes:
        pd.concat(partes).to_csv(ruta(DIR_RES, "scores_lstm_area.csv"), index=False, encoding="utf-8-sig")


def compilar_todo():
    """Un solo CSV largo con todas las tablas generadas (una fila por cifra)."""
    tablas = {"Tabla 2 (LSTM validación/prueba)": "tabla2_lstm_validacion_prueba.csv",
              "Tablas 3, 7 y 8 (resumen)": "tabla_resumen.csv", "Tabla 4 (quintiles de área)": "tasa_por_quintil_area.csv",
              "Tabla 5 (diagnóstico de área)": "diagnostico_area.csv", "Tabla 6 (contraste espectral)": "contraste_espectral.csv",
              "Sec. 4.4 (importancias RF)": "importancias_rf.csv", "Tabla 8 (semillas LSTM)": "lstm_semillas.csv"}
    partes = []
    for nombre, f in tablas.items():
        p = ruta(DIR_RES, f)
        if not p.exists():
            continue
        t = pd.read_csv(p)
        claves = [c for c in t.columns if not pd.api.types.is_numeric_dtype(t[c]) or pd.api.types.is_bool_dtype(t[c])
                  or c in ("semilla", "q")]
        num = [c for c in t.columns if c not in claves]
        t["fila"] = range(len(t))
        t["descripcion"] = t[claves].apply(lambda r: " | ".join(str(v) for v in r), axis=1) if claves else ""
        largo = t.melt(id_vars=["fila", "descripcion"], value_vars=num, var_name="metrica", value_name="valor")
        largo.insert(0, "tabla", nombre); partes.append(largo.dropna(subset=["valor"]))
    if partes:
        out = pd.concat(partes, ignore_index=True)
        out.to_csv(ruta(DIR_RES, "resultados_completos.csv"), index=False, encoding="utf-8-sig")
        print(f"resultados_completos.csv: {len(out)} cifras de {len(partes)} tablas")


# ----------------------------------------------------------------------------------------------
# 7. LÍNEA DE COMANDOS
# ----------------------------------------------------------------------------------------------
if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default=BASE, help="carpeta GeoSense_colab en Drive")
    ap.add_argument("--modo", choices=["cruzado", "intra"], default="cruzado")
    ap.add_argument("--modelo", choices=["rf", "lstm"], default="rf")
    ap.add_argument("--etiquetas", choices=["r45", "r0"], default="r45")
    ap.add_argument("--config", choices=list(CONFIGS_LSTM), default="paper", help="LSTM: paper o small")
    ap.add_argument("--epochs", type=int, default=None)
    ap.add_argument("--batch-size", type=int, default=None)
    ap.add_argument("--max-lr", type=float, default=None)
    ap.add_argument("--semilla", type=int, default=0, help="LSTM: semilla (0 = la corrida principal)")
    ap.add_argument("--sin-mascara", action="store_true", help="variante sin el canal 7 (máscara)")
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--analizar", action="store_true", help="solo tablas, IC bootstrap y figuras")
    ap.add_argument("--etiquetas-desde-npz", action="store_true", help="exporta labels_<r>_<depto>.csv desde los .npz")
    ap.add_argument("--construir", action="store_true", help="construir los .npz desde las tablas (ver construir_dataset)")
    ap.add_argument("--topo-cols", default="slope_mean,aspect_sin,aspect_cos,rough_mean,tpi_mean,hillshade_mean,TWI,SPI")
    a, _ = ap.parse_known_args()                        # parse_known_args: también funciona dentro de un notebook
    BASE = a.base
    if a.etiquetas_desde_npz:
        etiquetas_desde_npz(a.etiquetas)
    elif a.construir:
        P = ruta(REPO, "data", "processed"); cols = a.topo_cols.split(",")
        for dirn, (tr, te) in DIRECCIONES.items():
            construir_dataset(P / "series_semanales" / f"Series209_{tr}_L8L9.csv.gz", P / "topografia" / f"topo_{tr}.csv",
                              P / "etiquetas" / f"labels_{a.etiquetas}_{tr}.csv",
                              P / "series_semanales" / f"Series209_{te}_L8L9.csv.gz", P / "topografia" / f"topo_{te}.csv",
                              P / "etiquetas" / f"labels_{a.etiquetas}_{te}.csv", cols,
                              ruta(DIR_DATASETS, f"dataset_{dirn}_L8L9_{a.etiquetas}.npz"))
    elif a.analizar:
        t = analizar(a.n_boot)
        cols = [c for c in ["experimento", "modelo", "entrada", "config", "auc", "auc_pr", "tasa_base", "captura_top10",
                            "f1", "kappa"] if c in t]
        print(t[cols].round(3).to_string())
    elif a.modelo == "rf":
        correr_rf(a.modo, a.etiquetas, sin_mascara=a.sin_mascara)
    else:
        correr_lstm(a.modo, a.etiquetas, a.config, a.semilla, a.sin_mascara,
                    epochs=a.epochs, batch_size=a.batch_size, max_lr=a.max_lr)

"""Fusión de características (Wen & Teo 2025, §2.3 y §5.2.1).

Entrada: series espectrales (N, 6, T) y 8 variables topográficas por objeto (N, 8).
Salida:  tensor fusionado (N, 7, T) [lectura A: los PCs repetidos en 1 canal]
         o (N, 6 + k, T) [lectura B: cada PC repetido en T] + canal opcional de máscara.

Independiente del sensor: funciona igual con series Landsat 8 o Landsat 8+9.
"""
from __future__ import annotations

import numpy as np
from sklearn.decomposition import PCA

SPECTRAL = ["R", "G", "B", "NIR", "NDVI", "BSI"]
TOPO = ["pendiente", "aspecto", "radiacion", "rugosidad", "TPI", "TWI", "SPI", "sombreado"]


def circular_mean_deg(angles_deg: np.ndarray, axis: int = -1) -> np.ndarray:
    """Media circular de ángulos en grados [0, 360). Úsese para el ASPECTO en estadísticas zonales
    (el promedio aritmético de 350° y 10° daría 180°; la media circular da 0°)."""
    a = np.deg2rad(angles_deg)
    return np.rad2deg(np.arctan2(np.nanmean(np.sin(a), axis=axis), np.nanmean(np.cos(a), axis=axis))) % 360


def sanitize_indices(x: np.ndarray, lo: float = -1.0, hi: float = 1.0) -> np.ndarray:
    """Recorta NDVI y BSI (canales 4 y 5) a [-1, 1]. Copia; no modifica el original."""
    y = x.copy()
    y[:, 4:6, :] = np.clip(y[:, 4:6, :], lo, hi)
    return y


def observed_mask(x: np.ndarray) -> np.ndarray:
    """(N, T) True donde hay dato (las 6 variables faltan juntas)."""
    return ~np.isnan(x[:, 0, :])


def fill_missing(x: np.ndarray, method: str = "ffill_bfill") -> np.ndarray:
    """Rellena semanas sin dato. 'ffill_bfill': repite el último valor y rellena el inicio con el primero.
    'zero': ceros (úsese con canal de máscara). Devuelve copia."""
    N, C, T = x.shape
    out = x.copy()
    ok = observed_mask(x)
    if method == "zero":
        return np.nan_to_num(out, nan=0.0)
    if method != "ffill_bfill":
        raise ValueError(method)
    t = np.arange(T)[None, :]
    last = np.maximum.accumulate(np.where(ok, t, -1), axis=1)                    # índice del dato previo
    nxt = np.minimum.accumulate(np.where(ok, t, T)[:, ::-1], axis=1)[:, ::-1]    # índice del dato siguiente
    idx = np.where(last >= 0, last, nxt)
    idx = np.clip(idx, 0, T - 1)
    has_any = ok.any(axis=1)
    out = np.take_along_axis(x, idx[:, None, :].repeat(C, axis=1), axis=2)
    out[~has_any] = 0.0
    return out


class ChannelScaler:
    """z-score por canal ignorando NaN; se ajusta SOLO con el sitio de entrenamiento."""

    def fit(self, x: np.ndarray):
        self.mean_ = np.nanmean(x, axis=(0, 2), keepdims=True)
        self.std_ = np.nanstd(x, axis=(0, 2), keepdims=True)
        self.std_[self.std_ == 0] = 1.0
        return self

    def transform(self, x: np.ndarray) -> np.ndarray:
        return (x - self.mean_) / self.std_


class TopoPCA:
    """Estandariza las variables topográficas y conserva los PCs que explican >= `variance` (artículo: 90 % -> 6 PCs).
    Se ajusta SOLO con el sitio de entrenamiento y se aplica al de prueba."""

    def __init__(self, variance: float = 0.90, n_components: int | None = None):
        self.variance, self.n_components = variance, n_components

    def fit(self, topo: np.ndarray):
        self.mu_ = np.nanmean(topo, axis=0)
        self.sd_ = np.nanstd(topo, axis=0)
        self.sd_[self.sd_ == 0] = 1.0
        z = np.nan_to_num((topo - self.mu_) / self.sd_)
        full = PCA().fit(z)
        k = self.n_components or int(np.searchsorted(np.cumsum(full.explained_variance_ratio_), self.variance) + 1)
        self.pca_ = PCA(n_components=k).fit(z)
        self.explained_variance_ratio_ = self.pca_.explained_variance_ratio_
        sc = self.pca_.transform(z)                      # z-score de los PCs (bloque "ZS" de la Fig. 4)
        self.pc_mu_, self.pc_sd_ = sc.mean(axis=0), sc.std(axis=0)
        self.pc_sd_[self.pc_sd_ == 0] = 1.0
        return self

    @property
    def n_components_(self) -> int:
        return self.pca_.n_components_

    def transform(self, topo: np.ndarray) -> np.ndarray:
        sc = self.pca_.transform(np.nan_to_num((topo - self.mu_) / self.sd_))
        return (sc - self.pc_mu_) / self.pc_sd_


def repeat_pad(pcs: np.ndarray, T: int, layout: str = "tiled_single_channel") -> np.ndarray:
    """PCs (N, k) -> canales topográficos (N, c, T).
    'tiled_single_channel' (lectura A, 1 canal): los k valores se repiten cíclicamente hasta T.
    'per_pc_channel'       (lectura B, k canales): cada PC se repite constante en T."""
    N, k = pcs.shape
    if layout == "tiled_single_channel":
        return np.tile(pcs, (1, int(np.ceil(T / k))))[:, :T][:, None, :]
    if layout == "per_pc_channel":
        return np.repeat(pcs[:, :, None], T, axis=2)
    raise ValueError(layout)


def fuse(series: np.ndarray, pcs: np.ndarray, layout: str = "tiled_single_channel",
         mask: np.ndarray | None = None) -> np.ndarray:
    """(N, 6, T) + PCs (N, k) -> (N, C, T).

    `series` debe estar ya rellenado (sin NaN). Si se pasa `mask` (N, T) con True donde había dato antes de
    rellenar (`observed_mask(serie_original)`), se agrega como canal extra 0/1."""
    N, _, T = series.shape
    parts = [series, repeat_pad(pcs, T, layout)]
    if mask is not None:
        parts.append(mask[:, None, :].astype(series.dtype))
    return np.concatenate(parts, axis=1)

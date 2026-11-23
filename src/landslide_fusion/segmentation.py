"""Segmentación restringida por unidades de ladera (alternativa en Python).

Ruta principal recomendada: GRASS `i.segment` con `bounds=` = unidades de ladera
(ver docs/05_segmentacion_paso_a_paso.md). Este módulo ofrece la ruta equivalente
"segmentar la imagen y cortar por las unidades", útil para pruebas y para quien
no use GRASS. Garantiza que ningún segmento cruza el límite de una unidad.

Trabaja sobre rásters ya alineados a la malla de Landsat (30 m).
"""
from __future__ import annotations

import numpy as np
from skimage.segmentation import felzenszwalb


def segment_image(bands: np.ndarray, scale: float = 50.0, sigma: float = 0.5, min_size: int = 5) -> np.ndarray:
    """Segmentación espectral base (Felzenszwalb) de una imagen (H, W, C) ya normalizada."""
    return felzenszwalb(bands, scale=scale, sigma=sigma, min_size=min_size, channel_axis=-1)


def _compact(lab: np.ndarray, inside: np.ndarray) -> np.ndarray:
    """Etiquetas consecutivas 1..K dentro de la zona; 0 fuera."""
    out = np.zeros_like(lab)
    _, inv = np.unique(lab[inside], return_inverse=True)
    out[inside] = inv + 1
    return out


def constrain_to_units(seg: np.ndarray, units: np.ndarray, min_pixels: int = 11, max_passes: int = 200) -> np.ndarray:
    """Cruza segmentos con unidades de ladera y fusiona fragmentos pequeños.

    seg   : (H, W) etiquetas de segmentación espectral.
    units : (H, W) id entero de unidad de ladera (0 = fuera de la zona).
    min_pixels : tamaño mínimo de segmento (11 px de 30 m ≈ 1 ha). Un fragmento menor se une al vecino
                 de la MISMA unidad con el que comparte más borde; si no tiene vecino (unidad entera menor
                 al mínimo) se conserva.
    Devuelve (H, W) con etiquetas 1..K (0 = fuera). Cada etiqueta pertenece a una sola unidad.
    """
    inside = units != 0
    key = seg.astype(np.int64) * (int(units.max()) + 1) + units.astype(np.int64)
    lab = _compact(np.unique(key, return_inverse=True)[1].reshape(seg.shape), inside)

    for _ in range(max_passes):
        counts = np.bincount(lab.ravel())
        small = np.flatnonzero(counts < min_pixels)
        small = small[(small != 0) & (counts[small] > 0)]
        if small.size == 0:
            break
        pairs = []
        for a, b, ua, ub in (
            (lab[:, :-1], lab[:, 1:], units[:, :-1], units[:, 1:]),
            (lab[:-1, :], lab[1:, :], units[:-1, :], units[1:, :]),
        ):
            m = (a != b) & (ua == ub) & (a > 0) & (b > 0)
            pairs.append(np.stack([a[m], b[m]], 1))
            pairs.append(np.stack([b[m], a[m]], 1))
        pr = np.concatenate(pairs)
        pr = pr[np.isin(pr[:, 0], small)]
        if pr.size == 0:
            break
        u, c = np.unique(pr, axis=0, return_counts=True)
        u = u[np.lexsort((-c, u[:, 0]))]                       # por origen, mayor borde compartido primero
        first = np.r_[True, u[1:, 0] != u[:-1, 0]]
        src, dst = u[first, 0], u[first, 1]
        # evitar que dos fragmentos pequeños se apunten entre sí en el mismo paso: el menor id absorbe al otro
        mutual = np.isin(dst, src) & (dst < src)
        remap = np.arange(counts.size)
        remap[src[~mutual]] = dst[~mutual]
        lab = _compact(remap[lab], inside)
    return lab

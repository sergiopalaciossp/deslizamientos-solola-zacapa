"""Proyección WGS84 (lon/lat) -> GTM (Guatemala Transverse Mercator) sin pyproj.

GTM: Transversal de Mercator, meridiano central −90.5°, factor de escala 0.9998, falso este 500 000 m, falso norte 0,
elipsoide GRS80/WGS84 (la diferencia entre ambos es < 0.1 mm en este rango). Serie de Krüger (orden 4).
"""
from __future__ import annotations

import numpy as np

A_GRS80 = 6378137.0
F_GRS80 = 1 / 298.257222101


def tm_forward(lon, lat, lon0=-90.5, k0=0.9998, fe=500000.0, fn=0.0, a=A_GRS80, f=F_GRS80):
    lon, lat = np.radians(np.asarray(lon, float)), np.radians(np.asarray(lat, float))
    lam = lon - np.radians(lon0)
    n = f / (2 - f)
    A = a / (1 + n) * (1 + n ** 2 / 4 + n ** 4 / 64)
    al = [n / 2 - 2 * n ** 2 / 3 + 5 * n ** 3 / 16 + 41 * n ** 4 / 180,
          13 * n ** 2 / 48 - 3 * n ** 3 / 5 + 557 * n ** 4 / 1440,
          61 * n ** 3 / 240 - 103 * n ** 4 / 140,
          49561 * n ** 4 / 161280]
    c = 2 * np.sqrt(n) / (1 + n)
    t = np.sinh(np.arctanh(np.sin(lat)) - c * np.arctanh(c * np.sin(lat)))
    xi0 = np.arctan2(t, np.cos(lam))
    eta0 = np.arctanh(np.sin(lam) / np.sqrt(1 + t ** 2))
    xi, eta = xi0.copy(), eta0.copy()
    for j, aj in enumerate(al, start=1):
        xi += aj * np.sin(2 * j * xi0) * np.cosh(2 * j * eta0)
        eta += aj * np.cos(2 * j * xi0) * np.sinh(2 * j * eta0)
    return fe + k0 * A * eta, fn + k0 * A * xi

"""Variables topográficas locales a partir de un DEM (numpy puro) y estadísticas zonales por polígono.

Cubre 5 de las 8 variables del artículo (pendiente, aspecto, rugosidad, TPI, sombreado). TWI, SPI y radiación
dependen de la acumulación de flujo / modelo solar: usar los rásteres del equipo (QGIS/GRASS) o ver docs/10_*.
Convenciones: pendiente en grados; aspecto en grados desde el norte, sentido horario, dirección a la que mira la
ladera (NaN en celdas planas o sin dato); rugosidad = máx − mín en 3×3 (definición GDAL); TPI = z − media de los 8
vecinos (GDAL); sombreado = Horn, azimut 315°, altura 45°.
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi


def read_dem(path: str) -> dict:
    """Lee un GeoTIFF Int16/Float32 de una banda con PIL. Devuelve dict(z, x0, y0, res, nodata)."""
    Image.MAX_IMAGE_PIXELS = None
    im = Image.open(path)
    t = im.tag_v2
    z = np.array(im).astype("float64")
    nodata = float(t.get(42113, -32768))
    z[np.isclose(z, nodata) | (z > 1e6) | (z < -1e5)] = np.nan
    sx, sy = t[33550][:2]
    x0, y0 = t[33922][3], t[33922][4]
    return {"z": z, "x0": x0, "y0": y0, "res": float(sx), "res_y": float(sy)}


def _nb(z):
    p = np.pad(z, 1, mode="edge")
    return (p[:-2, :-2], p[:-2, 1:-1], p[:-2, 2:], p[1:-1, :-2], p[1:-1, 2:], p[2:, :-2], p[2:, 1:-1], p[2:, 2:])


def slope_aspect(z: np.ndarray, res: float, eps: float = 1e-9):
    """Horn (1981). Devuelve pendiente (°) y aspecto (° horario desde N; NaN si plano)."""
    a, b, c, d, f, g, h, i = _nb(z)
    dzdx = ((c + 2 * f + i) - (a + 2 * d + g)) / (8 * res)      # + hacia el este
    dzdy = ((g + 2 * h + i) - (a + 2 * b + c)) / (8 * res)      # + hacia el sur (filas crecen al sur)
    slope = np.degrees(np.arctan(np.hypot(dzdx, dzdy)))
    # la ladera mira hacia donde desciende: (-dzdx este, +dzdy norte)
    aspect = np.degrees(np.arctan2(-dzdx, dzdy)) % 360.0
    aspect = np.where(np.hypot(dzdx, dzdy) < eps, np.nan, aspect)
    return slope, aspect


def roughness_tpi(z: np.ndarray):
    valid = np.isfinite(z)
    zf = np.where(valid, z, np.nan)
    mx = ndi.maximum_filter(np.where(valid, z, -np.inf), size=3)
    mn = ndi.minimum_filter(np.where(valid, z, np.inf), size=3)
    rough = np.where(valid, mx - mn, np.nan)
    nb = np.stack(_nb(zf))
    tpi = zf - np.nanmean(nb, axis=0)
    return rough, tpi


def hillshade(z: np.ndarray, res: float, azimuth: float = 315.0, altitude: float = 45.0):
    a, b, c, d, f, g, h, i = _nb(z)
    dzdx = ((c + 2 * f + i) - (a + 2 * d + g)) / (8 * res)
    dzdy = ((g + 2 * h + i) - (a + 2 * b + c)) / (8 * res)
    slope = np.arctan(np.hypot(dzdx, dzdy))
    asp = np.arctan2(dzdy, -dzdx)
    az, alt = np.radians(360.0 - azimuth + 90.0), np.radians(altitude)
    hs = np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - asp)
    return 255.0 * np.clip(hs, 0, 1)


def rasterize_ids(polys_iter, shape, x0, y0, res, ids_to_int=None):
    """Rasteriza polígonos a una imagen int32 (0 = fuera). ``polys_iter`` entrega (id, [polígonos]); el valor
    escrito es ``ids_to_int[id]`` o un contador 1..N. Devuelve (raster, lista_de_ids_en_orden)."""
    img = Image.new("I", (shape[1], shape[0]), 0)
    dr = ImageDraw.Draw(img)
    order = []
    for k, (pid, polys) in enumerate(polys_iter, start=1):
        val = ids_to_int[pid] if ids_to_int is not None else k
        order.append(pid)
        for rings in polys:
            for r, ring in enumerate(rings):
                px = [((x - x0) / res - 0.5, (y0 - y) / res - 0.5) for x, y in ring]   # centro del píxel = entero en PIL
                dr.polygon(px, fill=int(val) if r == 0 else 0)
    return np.array(img, dtype="int32"), order


def zonal_stats(labels: np.ndarray, layers: dict[str, np.ndarray], n: int, circular: tuple[str, ...] = ()):
    """Media por etiqueta (1..n) de cada capa; las capas en ``circular`` (grados) usan media circular
    (sin/cos) y devuelven además ``<nombre>_sin`` y ``<nombre>_cos``. NaN se ignora. Devuelve dict de arrays (n,)."""
    lab = labels.ravel()
    out = {"n_pix": np.bincount(lab, minlength=n + 1)[1:].astype(int)}
    for name, arr in layers.items():
        v = arr.ravel()
        if name in circular:
            rad = np.radians(v)
            for nm, w in ((name + "_sin", np.sin(rad)), (name + "_cos", np.cos(rad))):
                ok = np.isfinite(w) & (lab > 0)
                s = np.bincount(lab[ok], weights=w[ok], minlength=n + 1)[1:]
                c = np.bincount(lab[ok], minlength=n + 1)[1:]
                out[nm] = np.where(c > 0, s / np.maximum(c, 1), np.nan)
            out[name + "_circ_deg"] = np.degrees(np.arctan2(out[name + "_sin"], out[name + "_cos"])) % 360.0
            out[name + "_R"] = np.hypot(out[name + "_sin"], out[name + "_cos"])   # concentración 0..1
        else:
            ok = np.isfinite(v) & (lab > 0)
            s = np.bincount(lab[ok], weights=v[ok], minlength=n + 1)[1:]
            c = np.bincount(lab[ok], minlength=n + 1)[1:]
            out[name + "_mean"] = np.where(c > 0, s / np.maximum(c, 1), np.nan)
            s2 = np.bincount(lab[ok], weights=v[ok] ** 2, minlength=n + 1)[1:]
            m = out[name + "_mean"]
            out[name + "_std"] = np.sqrt(np.maximum(np.where(c > 0, s2 / np.maximum(c, 1) - m ** 2, np.nan), 0))
    return out

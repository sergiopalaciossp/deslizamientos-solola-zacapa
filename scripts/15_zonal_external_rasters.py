#!/usr/bin/env python
"""Estadísticas zonales por unidad de rásteres del equipo (TWI, SPI, pendiente de QGIS/GDAL) + control cruzado con la
pendiente calculada aquí (scripts/14).

Uso: python scripts/15_zonal_external_rasters.py <Solola|Zacapa> <DEM_entorno.tif> <capa .shp|.gpkg> <topo_local.csv.gz> \\
        <TWI.tif> <SPI.tif> <pendiente_qgis.tif> <salida.csv.gz>
Salida: topo_local + twi_mean/std, lnspi_mean/std/max (SPI se transforma con ln porque abarca 0.85 a 1e8),
slopeQGIS_mean, y el reporte de diferencias con la pendiente propia.
Lee los .tif con OpenCV porque son float64 con compresión LZW (Pillow no los abre). pip install opencv-python-headless
"""
import sys
import warnings
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import tifffile

warnings.filterwarnings("ignore")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from landslide_fusion.topo import read_dem, rasterize_ids, slope_aspect, zonal_stats  # noqa: E402
from landslide_fusion.vectorio import iter_gpkg_polygons, iter_shp_polygons  # noqa: E402

depto, dem_p, layer, topo_p, twi_p, spi_p, slp_p, out = sys.argv[1:9]


def read_tif(p):
    with tifffile.TiffFile(p) as tf:
        tags = tf.pages[0].tags
        nod = tags[42113].value if 42113 in tags else None
        tie = tags[33922].value[3:5]
    a = cv2.imread(p, cv2.IMREAD_UNCHANGED).astype("float64")
    bad = ~np.isfinite(a) | (np.abs(a) > 1e30)
    try:
        bad |= np.isclose(a, float(str(nod).strip("\x00")))
    except (TypeError, ValueError):
        pass
    a[bad] = np.nan
    return a, tie


dem = read_dem(dem_p)
z, res = dem["z"], dem["res"]
twi, t1 = read_tif(twi_p)
spi, _ = read_tif(spi_p)
slq, _ = read_tif(slp_p)
assert twi.shape == spi.shape == slq.shape == z.shape, "los rásteres no están en la malla del DEM"
assert np.allclose(t1, (dem["x0"], dem["y0"]), atol=0.01), "esquina distinta a la del DEM"

mine, _ = slope_aspect(z, res)
ok = np.isfinite(mine) & np.isfinite(slq)
d = (mine - slq)[ok]
print(f"Pendiente propia vs QGIS ({ok.sum():,} píxeles): dif media {d.mean():+.4f}°, |dif| mediana {np.median(np.abs(d)):.4f}°, "
      f"p99 {np.percentile(np.abs(d), 99):.3f}°, máx {np.abs(d).max():.3f}°; correlación {np.corrcoef(mine[ok], slq[ok])[0, 1]:.6f}")

it = iter_gpkg_polygons(layer) if layer.endswith(".gpkg") else iter_shp_polygons(layer)
labels, order = rasterize_ids(it, z.shape, dem["x0"], dem["y0"], res)
n = len(order)
lnspi = np.log(spi)
st = zonal_stats(labels, {"twi": twi, "lnspi": lnspi, "slopeQGIS": slq}, n)
df = pd.DataFrame(st).drop(columns=["n_pix"])
# máximo del ln(SPI) (la corriente más fuerte dentro de la unidad)
lab = labels.ravel(); v = lnspi.ravel(); ok2 = np.isfinite(v) & (lab > 0)
mx = np.full(n + 1, -np.inf); np.maximum.at(mx, lab[ok2], v[ok2]); df["lnspi_max"] = np.where(np.isfinite(mx[1:]), mx[1:], np.nan)
topo = pd.read_csv(topo_p)
assert len(topo) == n and (topo.n_pix.values == np.bincount(lab, minlength=n + 1)[1:]).all(), "orden/conteo distinto al de topo_local"
res_df = pd.concat([topo, df], axis=1)
res_df.to_csv(out, index=False, float_format="%.5f")
print(res_df[["twi_mean", "lnspi_mean", "lnspi_max", "slopeQGIS_mean", "slope_mean"]].describe().T[["count", "mean", "min", "max"]].round(3).to_string())
print(f"correlación slope_mean propia vs QGIS por unidad: {res_df.slope_mean.corr(res_df.slopeQGIS_mean):.5f} | NaN en TWI: {res_df.twi_mean.isna().sum()}")
print("->", out)

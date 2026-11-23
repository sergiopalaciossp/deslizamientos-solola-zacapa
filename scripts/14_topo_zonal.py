#!/usr/bin/env python
"""DEM -> 5 variables topográficas locales -> estadísticas zonales por unidad de ladera (o segmento).

Uso: python scripts/14_topo_zonal.py <Solola|Zacapa> <DEM.tif> <capa .shp|.gpkg> <salida.csv.gz>
Salida: una fila por objeto con objeto_id, n_pix, y media/desv. de elevación, pendiente, rugosidad, TPI, sombreado,
y media circular del aspecto (aspect_sin_mean, aspect_cos_mean, aspect_circ_deg, aspect_R).
TWI, SPI y radiación NO se calculan aquí (ver docs/10_*): se unen luego por objeto_id.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from landslide_fusion.topo import hillshade, read_dem, rasterize_ids, roughness_tpi, slope_aspect, zonal_stats  # noqa: E402
from landslide_fusion.vectorio import iter_gpkg_polygons, iter_shp_polygons  # noqa: E402

depto, dem_path, layer, out = sys.argv[1:5]
dem = read_dem(dem_path)
z, res = dem["z"], dem["res"]
print(f"DEM {z.shape}, res {res} m, válido {np.isfinite(z).mean():.1%}, z {np.nanmin(z):.0f}–{np.nanmax(z):.0f}")

slope, aspect = slope_aspect(z, res)
rough, tpi = roughness_tpi(z)
hs = hillshade(z, res)

it = iter_gpkg_polygons(layer) if layer.endswith(".gpkg") else iter_shp_polygons(layer)
labels, order = rasterize_ids(it, z.shape, dem["x0"], dem["y0"], res)
n = len(order)
print(f"{n} objetos rasterizados; píxeles asignados {np.count_nonzero(labels):,}")

st = zonal_stats(labels, {"elev": z, "slope": slope, "rough": rough, "tpi": tpi, "hillshade": hs, "aspect": aspect}, n,
                 circular=("aspect",))
df = pd.DataFrame(st)
if layer.endswith(".gpkg"):
    df.insert(0, "objeto_id", [f"{depto}_{int(i):07d}" for i in order])      # Zacapa: fid con 7 dígitos (verificado)
else:
    df.insert(0, "objeto_id", [f"{depto}_{i:07d}" for i in range(n)])        # Sololá: orden de fila (PROVISIONAL, ver docs/08)
df.to_csv(out, index=False, float_format="%.5f")
print(df.describe().T[["count", "mean", "min", "max"]].round(3).to_string())
print(f"-> {out}")

#!/usr/bin/env python
"""Etiquetas por unidad a partir de los puntos CONRED, SIN geopandas (alternativa ejecutable a 07_label_segments.py).

Método: lon/lat -> GTM (src/landslide_fusion/geo.py) -> píxel del ráster de ids de unidades (DEM con entorno, 15 m).
etiqueta = 1 si la unidad contiene >= --min-events puntos (o, con --radius-m, hay puntos a esa distancia).
OJO: 0 significa "sin reporte CONRED", no "sin deslizamiento".

Uso: python scripts/07b_label_points_raster.py <Solola|Zacapa> <DEM_entorno.tif> <capa .shp|.gpkg> <eventos.csv> <salida.csv> [radius_m=0]
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from landslide_fusion.geo import tm_forward  # noqa: E402
from landslide_fusion.topo import rasterize_ids, read_dem  # noqa: E402
from landslide_fusion.vectorio import iter_gpkg_polygons, iter_shp_polygons  # noqa: E402

depto, dem_p, layer, ev_p, out = sys.argv[1:6]
radius = float(sys.argv[6]) if len(sys.argv) > 6 else 0.0

dem = read_dem(dem_p)
it = iter_gpkg_polygons(layer) if layer.endswith(".gpkg") else iter_shp_polygons(layer)
lab, order = rasterize_ids(it, dem["z"].shape, dem["x0"], dem["y0"], dem["res"])
n = len(order)
ids = [f"{depto}_{int(i):07d}" for i in order] if layer.endswith(".gpkg") else [f"{depto}_{i:07d}" for i in range(n)]

ev = pd.read_csv(ev_p)
ev = ev[(ev.departamento == depto) & ev.coord_ok].copy()
ev["x"], ev["y"] = tm_forward(ev.lon.values, ev.lat.values)
col = np.floor((ev.x - dem["x0"]) / dem["res"]).astype(int)
row = np.floor((dem["y0"] - ev.y) / dem["res"]).astype(int)
H, W = lab.shape
r = int(np.ceil(radius / dem["res"]))
hits = []
for k, (c, rw) in enumerate(zip(col, row)):
    got = set()
    for dr in range(-r, r + 1):
        for dc in range(-r, r + 1):
            if (dr * dr + dc * dc) * dem["res"] ** 2 <= max(radius, 0) ** 2 or (dr == 0 and dc == 0):
                rr, cc = rw + dr, c + dc
                if 0 <= rr < H and 0 <= cc < W and lab[rr, cc] > 0:
                    got.add(int(lab[rr, cc]))
    hits.append(got)
ev["en_unidad"] = [len(h) > 0 for h in hits]
cnt = np.zeros(n + 1, int)
for h in hits:
    for g in h:
        cnt[g] += 1
res = pd.DataFrame({"objeto_id": ids, "n_eventos": cnt[1:]})
res["label"] = (res.n_eventos >= 1).astype(int)
res.to_csv(out, index=False)
area = np.bincount(lab.ravel(), minlength=n + 1)[1:] * dem["res"] ** 2 / 1e4
print(f"{depto}: puntos CONRED válidos {len(ev)} | caen dentro de alguna unidad {ev.en_unidad.sum()} ({ev.en_unidad.mean():.1%}) "
      f"[radio {radius:.0f} m]")
print(f"  unidades positivas: {res.label.sum()} de {n} ({res.label.mean():.2%}) | con >=2 eventos: {(res.n_eventos >= 2).sum()} "
      f"| área mediana positivas {np.median(area[res.label == 1]):.1f} ha vs todas {np.median(area):.1f} ha")
print("  tipos de evento fuera de unidades:", ev[~ev.en_unidad].tipo.value_counts().to_dict())
print("->", out)

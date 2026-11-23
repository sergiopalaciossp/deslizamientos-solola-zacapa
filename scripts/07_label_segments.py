#!/usr/bin/env python
"""Asigna etiquetas a los objetos (unidades de ladera o segmentos) con el inventario de puntos de CONRED.

  etiqueta = 1 si el objeto contiene >= --min-events puntos de movimiento en masa dentro de la ventana;
  etiqueta = 0 en otro caso (OJO: 0 = "sin reporte", no "sin deslizamiento": ver docs/05_*.md).

Requiere geopandas (no se pudo ejecutar en el entorno de desarrollo; probar con una muestra primero).

Uso:
  python scripts/07_label_segments.py --objects data/interim/Zacapa_unidades_fusion_01.gpkg --id-field objeto_id \\
      --events data/processed/inventario/conred_movimientos_masa_2022_2025.csv --departamento Zacapa \\
      --limit data/raw/limites/Zacapa.gpkg --out data/interim/labels_Zacapa.csv
"""
import argparse

import geopandas as gpd
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--objects", required=True, help="capa de polígonos (gpkg/shp) con --id-field")
ap.add_argument("--id-field", default="objeto_id")
ap.add_argument("--events", required=True)
ap.add_argument("--departamento", required=True, help="Solola | Zacapa")
ap.add_argument("--limit", help="límite departamental; descarta puntos fuera (errores de captura)")
ap.add_argument("--min-events", type=int, default=1)
ap.add_argument("--buffer-m", type=float, default=0.0, help="buffer del punto en metros (incertidumbre de GPS)")
ap.add_argument("--out", required=True)
a = ap.parse_args()

obj = gpd.read_file(a.objects)
crs_m = "EPSG:32616"                                    # UTM 16N (metros)
obj = obj.to_crs(crs_m)

ev = pd.read_csv(a.events)
ev = ev[(ev["departamento"] == a.departamento) & ev["coord_ok"]]
pts = gpd.GeoDataFrame(ev, geometry=gpd.points_from_xy(ev["lon"], ev["lat"]), crs="EPSG:4326").to_crs(crs_m)

if a.limit:
    lim = gpd.read_file(a.limit).to_crs(crs_m)
    n0 = len(pts)
    pts = pts[pts.within(lim.unary_union)]
    print(f"Puntos dentro del límite: {len(pts)} de {n0} (el resto se descarta)")
if a.buffer_m > 0:
    pts["geometry"] = pts.buffer(a.buffer_m)

j = gpd.sjoin(pts, obj[[a.id_field, "geometry"]], how="inner", predicate="intersects")
n_ev = j.groupby(a.id_field).size().rename("n_eventos")
out = obj[[a.id_field]].drop_duplicates().merge(n_ev, on=a.id_field, how="left").fillna({"n_eventos": 0})
out["n_eventos"] = out["n_eventos"].astype(int)
out["label"] = (out["n_eventos"] >= a.min_events).astype(int)
out = out.rename(columns={a.id_field: "objeto_id"})
out.to_csv(a.out, index=False)
print(f"{len(out):,} objetos · positivos: {int(out['label'].sum())} · eventos asignados: {int(n_ev.sum())} de {len(pts)}")

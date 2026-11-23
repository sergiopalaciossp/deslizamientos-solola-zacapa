#!/usr/bin/env python
"""Control de calidad de las unidades de ladera (unidades_fusion_01) frente a las series semanales.

Uso: python scripts/12_inspect_units.py <capa .gpkg|.shp> <serie.csv[.gz]> [campo_id]
Reporta CRS, nº de entidades, campos, áreas (ha), partes, y si los objeto_id de la capa coinciden con los de la serie.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from landslide_fusion.vectorio import read_dbf, read_gpkg, read_shp_polygons  # noqa: E402

path, serie = sys.argv[1], sys.argv[2]
idf = sys.argv[3] if len(sys.argv) > 3 else None
if path.endswith(".gpkg"):
    df, info = read_gpkg(path)
    print("GeoPackage:", {k: v for k, v in info.items() if k != "srs"}, "\nCRS:", info["srs"]["srs_name"], info["srs"]["organization"], info["srs"]["organization_coordsys_id"])
    area_ha = df["area_crs2"] / 1e4
    parts = df["n_partes"]
else:
    df = read_dbf(path[:-4] + ".dbf")
    a, parts, bbox = read_shp_polygons(path)
    area_ha = pd.Series(a) / 1e4
    print("Shapefile: n =", len(df), "bbox", [round(v, 1) for v in bbox], "| .prj:", open(path[:-4] + ".prj").read()[:60] if Path(path[:-4] + ".prj").exists() else "SIN .prj")
print("Campos:", list(df.columns))
print("Área (ha): n=%d  min=%.3f  p5=%.2f  mediana=%.2f  media=%.2f  max=%.1f  suma=%.0f  | < 1 ha: %d" % (
    len(area_ha), area_ha.min(), area_ha.quantile(.05), area_ha.median(), area_ha.mean(), area_ha.max(), area_ha.sum(), (area_ha < 1).sum()))
print("Multiparte (>1 parte):", int((pd.Series(parts) > 1).sum()))
s = pd.read_csv(serie, usecols=["objeto_id"])["objeto_id"].drop_duplicates()
print(f"Serie: {len(s)} objeto_id, ejemplo {s.iloc[0]!r} ... {s.iloc[-1]!r}")
cands = [idf] if idf else [c for c in df.columns if df[c].dtype != object or True]
for c in cands:
    v = df[c].dropna()
    inter = len(set(v.astype(str)) & set(s.astype(str)))
    if inter or idf:
        print(f"  campo {c!r}: únicos={v.nunique()}  coinciden con la serie={inter}")

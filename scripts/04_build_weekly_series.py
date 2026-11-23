#!/usr/bin/env python
"""Observaciones por fecha (export de GEE) -> serie semanal de 209 semanas.

Entrada: uno o más CSV con columnas
  objeto_id, fecha (YYYY-MM-DD), R, G, B, NIR, NDVI, BSI, cobertura_valida_pct
(los CSV mensuales exportados desde Google Earth Engine; ADAPTAR los nombres de
columna si el export real difiere -- ver docs/04_plan_de_trabajo.md).

Uso:
  python scripts/04_build_weekly_series.py --depto Solola \\
      --obs "data/raw/gee_monthly/Solola_*.csv" --out data/processed/series_semanales/Series209_Solola.csv.gz \\
      [--ids data/raw/ids_solola.txt]   # lista completa de objeto_id (uno por línea)
"""
import argparse
import glob
import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from landslide_fusion.weekly import build_weekly_series  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--depto", required=True)
ap.add_argument("--obs", required=True, help="glob de CSV de observaciones")
ap.add_argument("--out", required=True)
ap.add_argument("--ids", help="archivo con todos los objeto_id (opcional)")
ap.add_argument("--from-weekly", action="store_true",
                help="la entrada ya es una tabla semanal (formato entregado por el equipo): se usan sus filas "
                     "'observada_semanal' como observaciones. Ojo: el umbral de cobertura se aplica sobre la "
                     "cobertura MEDIA de la semana, no por escena (ver docs/06_adaptar_landsat8_9.md).")
ap.add_argument("--min-cover", type=float, help="sobrescribe weekly_series.min_valid_cover_pct")
ap.add_argument("--index-range", nargs=2, type=float, metavar=("LO", "HI"),
                help="rechaza obs con NDVI/BSI fuera de [LO, HI]; por defecto weekly_series.index_range de params.yaml")
ap.add_argument("--params", default=str(ROOT / "configs" / "params.yaml"))
a = ap.parse_args()

p = yaml.safe_load(open(a.params, encoding="utf-8"))["weekly_series"]
files = sorted(glob.glob(a.obs))
if not files:
    sys.exit(f"Sin archivos para {a.obs}")
obs = pd.concat((pd.read_csv(f) for f in files), ignore_index=True)
ids = [l.strip() for l in open(a.ids)] if a.ids else None
if a.from_weekly:
    ids = ids or sorted(obs["objeto_id"].unique())
    obs = obs[obs["calidad"] == "observada_semanal"].copy()
    obs["fecha"] = obs["fechas_fuente"].str.split(r"[;|]").str[0]
rng = tuple(a.index_range) if a.index_range else (tuple(p["index_range"]) if p.get("index_range") else None)
out = build_weekly_series(
    obs, a.depto, start=p["start"], n_weeks=p["n_weeks"],
    min_cover=a.min_cover if a.min_cover is not None else p["min_valid_cover_pct"],
    max_gap_weeks=p["max_gap_weeks"], objeto_ids=ids, index_range=rng,
)
out.to_csv(a.out, index=False, float_format="%.6f")
print(f"{len(out):,} filas -> {a.out}")

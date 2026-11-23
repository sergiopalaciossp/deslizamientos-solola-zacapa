#!/usr/bin/env python
"""Selecciona (o corrige) los eventos CONRED que conviene digitalizar primero (~50 por departamento).

Criterios de elegibilidad (v2, 2026-11-07):
 1. coordenadas válidas y **dentro de una unidad de ladera con margen** (>= --margin-m del borde del departamento,
    para que la búsqueda de la cicatriz en ~500 m no salga del área de estudio). El filtro anterior (caja envolvente) dejaba
    pasar puntos fuera del polígono departamental;
 2. coordenada NO repetida entre municipios distintos (p. ej. -91.093992, 14.830064 aparece en 4 municipios el mismo día: es una
    coordenada de relleno, no la ubicación real) ni repetida dentro del departamento (se conserva solo el primer evento);
 3. un evento por (fecha, municipio).
Prioridad: tipo más visible a 30 m (DESLIZAMIENTO, FLUJO DE LODO, CAIDA DE ROCAS antes que DERRUMBE) y reparto entre años.

Uso:
  python scripts/13_sample_events_to_digitize.py                       # muestra nueva (50 por departamento)
  python scripts/13_sample_events_to_digitize.py --fix <lista.csv>     # conserva los eventos válidos (mismos evento_id) y
                                                                       # sustituye solo los inválidos
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from landslide_fusion.geo import tm_forward  # noqa: E402
from landslide_fusion.topo import rasterize_ids, read_dem  # noqa: E402
from landslide_fusion.vectorio import iter_gpkg_polygons, iter_shp_polygons  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("n", nargs="?", type=int, default=50)
ap.add_argument("--fix")
ap.add_argument("--margin-m", type=float, default=45.0)
a = ap.parse_args()

UNITS = {"Solola": ("data/raw/dem/DEM_entorno_solola.tif", "data/interim/unidades/Solola_unidades_fusion_01.shp"),
         "Zacapa": ("data/raw/dem/DEM_entorno_zacapa.tif", "data/interim/unidades/Zacapa_unidades_fusion_01.gpkg")}

d = pd.read_csv(ROOT / "data/processed/inventario/conred_movimientos_masa_2022_2025.csv", parse_dates=["fecha"])
d = d[d.coord_ok].copy()
d["x"], d["y"] = tm_forward(d.lon.values, d.lat.values)

# --- 1. dentro de las unidades con margen --------------------------------------------------------------
d["dentro_con_margen"] = False
d["dentro_de_unidad"] = False
for dep, (dem_p, lay) in UNITS.items():
    dem = read_dem(str(ROOT / dem_p))
    it = iter_gpkg_polygons(str(ROOT / lay)) if lay.endswith(".gpkg") else iter_shp_polygons(str(ROOT / lay))
    lab, _ = rasterize_ids(it, dem["z"].shape, dem["x0"], dem["y0"], dem["res"])
    inside = lab > 0
    m = int(round(a.margin_m / dem["res"]))
    core = ndi.binary_erosion(inside, iterations=m, border_value=0)
    sel = d.departamento == dep
    col = np.floor((d.loc[sel, "x"] - dem["x0"]) / dem["res"]).astype(int).to_numpy()
    row = np.floor((dem["y0"] - d.loc[sel, "y"]) / dem["res"]).astype(int).to_numpy()
    ok = (row >= 0) & (row < inside.shape[0]) & (col >= 0) & (col < inside.shape[1])
    di, dc = np.zeros(sel.sum(), bool), np.zeros(sel.sum(), bool)
    di[ok], dc[ok] = inside[row[ok], col[ok]], core[row[ok], col[ok]]
    d.loc[sel, "dentro_de_unidad"], d.loc[sel, "dentro_con_margen"] = di, dc

# --- 2. coordenadas de relleno / repetidas -------------------------------------------------------------
g = d.groupby(["departamento", "lon", "lat"])
d["_muni_en_coord"] = g.municipio.transform("nunique")
d["relleno"] = d._muni_en_coord > 1
d["dia"] = d.fecha.dt.strftime("%Y-%m-%d")
d["anio"] = d.fecha.dt.year
rank = {"DESLIZAMIENTO": 0, "FLUJO DE LODO": 0, "CAIDA DE ROCAS": 0, "DERRUMBE": 1}
d["_t"] = d.tipo.map(rank).fillna(1)


def motivo(r):
    if not r.dentro_de_unidad:
        return "fuera del departamento"
    if not r.dentro_con_margen:
        return f"a menos de {a.margin_m:.0f} m del borde del departamento"
    if r.relleno:
        return "coordenada repetida en municipios distintos (relleno)"
    return ""


d["motivo_exclusion"] = d.apply(motivo, axis=1)
pool = d[d.motivo_exclusion == ""].sort_values(["_t", "fecha"])
pool = pool.drop_duplicates(["departamento", "dia", "municipio"]).drop_duplicates(["departamento", "lon", "lat"])
pool["_o"] = pool.sort_values(["_t", "anio", "fecha"]).groupby(["departamento", "_t", "anio"]).cumcount()
pool = pool.sort_values(["departamento", "_t", "_o", "anio", "fecha"])
cols = ["prioridad", "idinc", "fecha", "semana", "departamento", "municipio", "tipo", "lon", "lat", "coord_ok", "en_bbox_depto", "anio",
        "evento_id", "fecha_img_pre", "fecha_img_post", "fuente_img", "confianza", "digitalizador", "notas"]
EMPTY = ["fecha_img_pre", "fecha_img_post", "fuente_img", "confianza", "digitalizador", "notas"]
dest = ROOT / "data/processed/inventario/eventos_a_digitalizar.csv"

if a.fix:
    cur = pd.read_csv(a.fix, parse_dates=["fecha"])
    cur["idinc"] = cur.idinc.astype(d.idinc.dtype)
    chk = cur[["evento_id", "idinc"]].merge(d[["idinc", "motivo_exclusion", "dentro_de_unidad"]], on="idinc", how="left")
    chk["motivo_exclusion"] = chk.motivo_exclusion.fillna("sin coordenadas válidas")
    # también se invalidan duplicados de coordenada dentro de la propia lista
    bad_ids = set(chk[chk.motivo_exclusion != ""].evento_id)
    out, log = [], []
    for dep, c in cur.groupby("departamento", sort=False):
        c = c.sort_values("prioridad")
        keep_idinc = set(c[~c.evento_id.isin(bad_ids)].idinc)
        cand = pool[(pool.departamento == dep) & ~pool.idinc.isin(set(c.idinc))]
        cand_iter = iter(cand.itertuples())
        for r in c.itertuples():
            if r.evento_id not in bad_ids:
                out.append(pd.Series(r._asdict()).drop("Index"))
                continue
            nw = next(cand_iter)
            row = {k: "" for k in cols}
            row.update({"prioridad": r.prioridad, "idinc": nw.idinc, "fecha": nw.fecha, "semana": nw.semana, "departamento": dep,
                        "municipio": nw.municipio, "tipo": nw.tipo, "lon": nw.lon, "lat": nw.lat, "coord_ok": True,
                        "en_bbox_depto": nw.en_bbox_depto, "anio": nw.anio, "evento_id": r.evento_id})
            row["reemplaza_idinc"] = r.idinc
            row["motivo_reemplazo"] = chk.set_index("evento_id").loc[r.evento_id, "motivo_exclusion"]
            out.append(pd.Series(row))
            log.append((r.evento_id, r.idinc, r.municipio, round(r.lon, 5), round(r.lat, 5), row["motivo_reemplazo"],
                        nw.idinc, nw.municipio, nw.tipo, str(nw.fecha)[:10], round(nw.lon, 5), round(nw.lat, 5)))
    s = pd.DataFrame(out)
    s = s.sort_values(["departamento", "prioridad"], key=lambda c: c.map({"Solola": 0, "Zacapa": 1}) if c.name == "departamento" else c)
    if "reemplaza_idinc" not in s: s["reemplaza_idinc"] = ""
    s[["reemplaza_idinc", "motivo_reemplazo"]] = s[["reemplaza_idinc", "motivo_reemplazo"]].fillna("")
    print(f"Eventos sustituidos: {len(log)}")
    for l in log:
        print("  {} (idinc {}, {}, {},{}) -> {} | NUEVO idinc {}, {}, {}, {}, {},{}".format(l[0], l[1], l[2], l[3], l[4], l[5], *l[6:]))
else:
    parts = [g_.head(a.n) for _, g_ in pool.groupby("departamento")]
    s = pd.concat(parts)
    s.insert(0, "prioridad", s.groupby("departamento").cumcount() + 1)
    for c in EMPTY:
        s[c] = ""
    s["evento_id"] = s.departamento.str[:3].str.upper() + "_" + s.prioridad.astype(str).str.zfill(3)
    s["reemplaza_idinc"], s["motivo_reemplazo"] = "", ""
s = s[[c for c in cols if c in s] + ["reemplaza_idinc", "motivo_reemplazo"]]
s.to_csv(dest, index=False, encoding="utf-8")
print(s.groupby(["departamento", "tipo"]).size().to_string(), f"\n-> {dest} ({len(s)} filas)")

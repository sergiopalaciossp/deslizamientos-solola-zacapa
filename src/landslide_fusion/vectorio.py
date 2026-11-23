"""Lectura mínima de capas de polígonos (GeoPackage y Shapefile) sin GDAL/geopandas.

Solo para inspección y control de calidad (conteos, atributos, áreas, CRS). Para análisis espacial
usar geopandas (ver scripts 07 y siguientes).
"""
from __future__ import annotations

import sqlite3
import struct

import numpy as np
import pandas as pd


def _ring_area(xy: np.ndarray) -> float:
    x, y = xy[:, 0], xy[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def _wkb_area(buf: bytes, off: int = 0):
    """Área (unidades del CRS al cuadrado) y bbox de un Polygon/MultiPolygon WKB. Devuelve (area, bbox, n_partes, off)."""
    bo = "<" if buf[off] == 1 else ">"
    gtype = struct.unpack_from(bo + "I", buf, off + 1)[0]
    off += 5
    base = gtype % 1000
    dim = 2 + (1 if (gtype // 1000) in (1, 3) else 0) + (1 if (gtype // 1000) in (2, 3) else 0)
    if gtype & 0x80000000 or gtype & 0x40000000:   # EWKB flags
        dim = 2 + (1 if gtype & 0x80000000 else 0) + (1 if gtype & 0x40000000 else 0)
        base = gtype & 0xFF
    if base == 3:
        n_rings = struct.unpack_from(bo + "I", buf, off)[0]
        off += 4
        area = 0.0
        bbox = [np.inf, np.inf, -np.inf, -np.inf]
        for r in range(n_rings):
            n = struct.unpack_from(bo + "I", buf, off)[0]
            off += 4
            pts = np.frombuffer(buf, dtype=bo + "f8", count=n * dim, offset=off).reshape(n, dim)[:, :2]
            off += n * dim * 8
            a = abs(_ring_area(pts))
            area += a if r == 0 else -a
            if r == 0:
                bbox = [min(bbox[0], pts[:, 0].min()), min(bbox[1], pts[:, 1].min()),
                        max(bbox[2], pts[:, 0].max()), max(bbox[3], pts[:, 1].max())]
        return area, bbox, 1, off
    if base == 6:
        n = struct.unpack_from(bo + "I", buf, off)[0]
        off += 4
        area, parts = 0.0, 0
        bbox = [np.inf, np.inf, -np.inf, -np.inf]
        for _ in range(n):
            a, b, p, off = _wkb_area(buf, off)
            area += a
            parts += p
            bbox = [min(bbox[0], b[0]), min(bbox[1], b[1]), max(bbox[2], b[2]), max(bbox[3], b[3])]
        return area, bbox, parts, off
    raise ValueError(f"Tipo WKB no soportado: {gtype}")


def read_gpkg(path: str, table: str | None = None) -> tuple[pd.DataFrame, dict]:
    """Atributos + área + bbox por entidad de un GeoPackage. Devuelve (df, info)."""
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    gc = pd.read_sql("select table_name, column_name, geometry_type_name, srs_id from gpkg_geometry_columns", con)
    tname = table or gc.table_name.iloc[0]
    g = gc[gc.table_name == tname].iloc[0]
    srs = pd.read_sql("select srs_name, organization, organization_coordsys_id, definition from gpkg_spatial_ref_sys "
                      f"where srs_id={int(g.srs_id)}", con).iloc[0].to_dict()
    df = pd.read_sql(f'select * from "{tname}"', con)
    con.close()
    areas, boxes, parts = [], [], []
    for blob in df[g.column_name]:
        flags = blob[3]
        env = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[(flags >> 1) & 7]
        a, b, p, _ = _wkb_area(bytes(blob), 8 + env)
        areas.append(a); boxes.append(b); parts.append(p)
    df = df.drop(columns=[g.column_name])
    df["area_crs2"] = areas
    df["n_partes"] = parts
    bb = np.array(boxes)
    info = {"tabla": tname, "geom": g.geometry_type_name, "srs": srs, "n": len(df),
            "bbox": [float(bb[:, 0].min()), float(bb[:, 1].min()), float(bb[:, 2].max()), float(bb[:, 3].max())]}
    return df, info


def read_dbf(path: str) -> pd.DataFrame:
    """Lee un .dbf (dBase III) a DataFrame (texto decodificado en latin-1/cp1252)."""
    with open(path, "rb") as f:
        raw = f.read()
    n, hlen, rlen = struct.unpack_from("<IHH", raw, 4)
    fields, off = [], 32
    while raw[off] != 0x0D:
        name = raw[off:off + 11].split(b"\x00")[0].decode("ascii")
        ftype, flen, fdec = chr(raw[off + 11]), raw[off + 16], raw[off + 17]
        fields.append((name, ftype, flen, fdec))
        off += 32
    rows = []
    for i in range(n):
        rec = raw[hlen + i * rlen: hlen + (i + 1) * rlen]
        if rec[:1] == b"*":
            continue
        pos, row = 1, []
        for name, ftype, flen, fdec in fields:
            v = rec[pos:pos + flen].decode("cp1252", errors="replace").strip()
            pos += flen
            if ftype in "NF":
                try:
                    v = (float(v) if (fdec or "." in v) else int(v)) if v else None
                except ValueError:      # campo desbordado ('*****') o texto
                    v = None
            row.append(v)
        rows.append(row)
    return pd.DataFrame(rows, columns=[f[0] for f in fields])


def read_shp_polygons(path: str) -> tuple[np.ndarray, np.ndarray, list]:
    """Área (con huecos), nº de partes y bbox global de un Shapefile Polygon. Devuelve (areas, parts, bbox)."""
    with open(path, "rb") as f:
        buf = f.read()
    bbox = list(struct.unpack_from("<4d", buf, 36))
    off, areas, nparts = 100, [], []
    while off < len(buf):
        clen = struct.unpack_from(">i", buf, off + 4)[0] * 2
        rec = off + 8
        stype = struct.unpack_from("<i", buf, rec)[0]
        if stype == 0:
            areas.append(np.nan); nparts.append(0)
        else:
            np_, npts = struct.unpack_from("<2i", buf, rec + 36)
            starts = list(struct.unpack_from(f"<{np_}i", buf, rec + 44)) + [npts]
            pts = np.frombuffer(buf, dtype="<f8", count=npts * 2, offset=rec + 44 + 4 * np_).reshape(npts, 2)
            a = 0.0
            for s, e in zip(starts[:-1], starts[1:]):
                ra = _ring_area(pts[s:e])
                a += -ra if ra < 0 else -ra     # anillo exterior horario (<0) suma; huecos antihorarios restan
            areas.append(a); nparts.append(np_)
        off = rec + clen
    return np.array(areas), np.array(nparts), bbox


def _wkb_rings(buf: bytes, off: int = 0):
    """Anillos (lista de arrays Nx2) de un Polygon o MultiPolygon WKB."""
    bo = "<" if buf[off] == 1 else ">"
    gtype = struct.unpack_from(bo + "I", buf, off + 1)[0]
    off += 5
    base = gtype % 1000
    dim = 2 + (1 if (gtype // 1000) in (1, 3) else 0) + (1 if (gtype // 1000) in (2, 3) else 0)
    polys = []
    if base == 3:
        n_rings = struct.unpack_from(bo + "I", buf, off)[0]
        off += 4
        rings = []
        for _ in range(n_rings):
            n = struct.unpack_from(bo + "I", buf, off)[0]
            off += 4
            rings.append(np.frombuffer(buf, dtype=bo + "f8", count=n * dim, offset=off).reshape(n, dim)[:, :2].copy())
            off += n * dim * 8
        return [rings], off
    if base == 6:
        n = struct.unpack_from(bo + "I", buf, off)[0]
        off += 4
        for _ in range(n):
            p, off = _wkb_rings(buf, off)
            polys += p
        return polys, off
    raise ValueError(f"Tipo WKB no soportado: {gtype}")


def iter_gpkg_polygons(path: str, id_col: str = "fid", table: str | None = None):
    """Genera (id, [polígonos]) con cada polígono = [anillo_exterior, huecos...] (arrays Nx2, CRS de la capa)."""
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    gc = pd.read_sql("select table_name, column_name from gpkg_geometry_columns", con)
    t = table or gc.table_name.iloc[0]
    gcol = gc[gc.table_name == t].column_name.iloc[0]
    for fid, blob in con.execute(f'select "{id_col}", "{gcol}" from "{t}"'):
        flags = blob[3]
        env = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[(flags >> 1) & 7]
        polys, _ = _wkb_rings(bytes(blob), 8 + env)
        yield fid, polys
    con.close()


def iter_shp_polygons(path: str):
    """Genera (índice_de_registro, [polígonos]) de un Shapefile Polygon. Anillos exteriores horarios; huecos antihorarios."""
    with open(path, "rb") as f:
        buf = f.read()
    off, i = 100, 0
    while off < len(buf):
        clen = struct.unpack_from(">i", buf, off + 4)[0] * 2
        rec = off + 8
        if struct.unpack_from("<i", buf, rec)[0] != 0:
            np_, npts = struct.unpack_from("<2i", buf, rec + 36)
            starts = list(struct.unpack_from(f"<{np_}i", buf, rec + 44)) + [npts]
            pts = np.frombuffer(buf, dtype="<f8", count=npts * 2, offset=rec + 44 + 4 * np_).reshape(npts, 2)
            polys, cur = [], None
            for s, e in zip(starts[:-1], starts[1:]):
                ring = pts[s:e].copy()
                if _ring_area(ring) < 0:        # horario = exterior
                    cur = [ring]; polys.append(cur)
                elif cur is not None:
                    cur.append(ring)
            yield i, polys
        i += 1
        off = rec + clen

"""Inventario de movimientos en masa a partir de los registros de incidentes de CONRED.

Los CSV de CONRED (2008-2025) varían: separador ';' (2021 usa ','), codificación
latin-1, columnas con nombres distintos entre años y fechas dd/mm/aaaa con o sin
hora. Las coordenadas (LONG, LAT) vienen sin punto decimal real, p. ej.
"-8.981.167" = -89.81167 y "1.560.667" = 15.60667 (se verificó contra las
columnas en grados/min/seg: diferencia 0).

IMPORTANTE: son PUNTOS de incidentes reportados (con fecha y municipio), no
polígonos de deslizamientos: no traen área ni forma. Ver docs/05_*.md.
"""
from __future__ import annotations

import glob
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

MASS_MOVEMENT_PATTERN = "DESLIZ|DERRUMB|FLUJO DE LODO|REPTAC|ALUD|CAIDA DE ROCA|MOVIMIENTO"

# Cajas generosas (lon_min, lon_max, lat_min, lat_max): solo para marcar puntos
# claramente fuera. La prueba definitiva es punto-en-polígono con el límite oficial.
DEPT_BBOX = {
    "SOLOLA": (-91.55, -90.95, 14.45, 15.00),
    "ZACAPA": (-90.05, -88.95, 14.45, 15.35),
}
DEPT_LABEL = {"SOLOLA": "Solola", "ZACAPA": "Zacapa"}


def _norm(s) -> str:
    return unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper().strip()


def decode_coord(value, int_digits: int = 2) -> float:
    """'-8.981.167' -> -89.81167 (los puntos son separadores de miles espurios)."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return np.nan
    t = str(value).strip()
    neg = t.startswith("-")
    digits = t.lstrip("-").replace(".", "").replace(",", "")
    if not digits.isdigit() or len(digits) <= int_digits:
        return np.nan
    v = float(digits[:int_digits] + "." + digits[int_digits:])
    return -v if neg else v


def load_conred(folder: str | Path) -> pd.DataFrame:
    """Lee todos los CSV de CONRED de una carpeta y devuelve una tabla común."""
    frames = []
    for f in sorted(glob.glob(str(Path(folder) / "*.csv"))):
        sep = "," if "2021" in Path(f).name else ";"
        d = pd.read_csv(f, sep=sep, encoding="latin-1", dtype=str, index_col=False)
        d = d.loc[:, ~d.columns.str.startswith("Unnamed")]
        d.columns = [c.replace("�", "n") for c in d.columns]
        d["archivo"] = Path(f).name
        frames.append(d)
    df = pd.concat(frames, ignore_index=True)
    df["dep"] = df["Departamento"].map(_norm)
    df["tipo_inc"] = df["Incidente_Tipo_Incidente"].map(_norm)
    df["fecha"] = pd.to_datetime(df["Fecha_Incidente"], format="mixed", dayfirst=True, errors="coerce")
    df["anio_col"] = pd.to_numeric(df.get("Año"), errors="coerce")
    df["lon"] = df["LONG"].map(decode_coord)
    df["lat"] = df["LAT"].map(decode_coord)
    return df


def select_mass_movements(df: pd.DataFrame, depts=("SOLOLA", "ZACAPA"), start="2022-01-01",
                          end="2026-01-01", week_start="2022-01-01") -> tuple[pd.DataFrame, dict]:
    """Filtra movimientos en masa por departamento y fecha. Devuelve (tabla, resumen)."""
    base = df[df["dep"].isin(depts) & df["tipo_inc"].str.contains(MASS_MOVEMENT_PATTERN, na=False)]
    in_range = (base["fecha"] >= start) & (base["fecha"] < end)
    sin_fecha = base[base["fecha"].isna() & base["anio_col"].between(pd.Timestamp(start).year, pd.Timestamp(end).year - 1)]
    sel = base[in_range].copy()

    sel["coord_ok"] = sel["lon"].between(-92.3, -88.2) & sel["lat"].between(13.7, 18.5)
    sel["en_bbox_depto"] = [
        bool(DEPT_BBOX[d][0] <= x <= DEPT_BBOX[d][1] and DEPT_BBOX[d][2] <= y <= DEPT_BBOX[d][3])
        for d, x, y in zip(sel["dep"], sel["lon"], sel["lat"])
    ]
    sel["semana"] = ((sel["fecha"].dt.normalize() - pd.Timestamp(week_start)).dt.days // 7 + 1).astype(int)
    sel["departamento"] = sel["dep"].map(DEPT_LABEL)
    sel = sel.rename(columns={"IDINC": "idinc", "Municipio": "municipio", "tipo_inc": "tipo"})
    out = sel[["idinc", "fecha", "semana", "departamento", "municipio", "tipo", "lon", "lat",
               "coord_ok", "en_bbox_depto"]].sort_values(["departamento", "fecha"]).reset_index(drop=True)

    summary = {
        "total_movimientos_masa_en_rango": int(len(out)),
        "sin_fecha_legible_con_anio_en_rango": int(len(sin_fecha)),
        "por_departamento_anio": out.groupby(["departamento", out["fecha"].dt.year]).size().unstack(fill_value=0).to_dict("index"),
        "por_tipo": out["tipo"].value_counts().to_dict(),
        "por_mes": {int(k): int(v) for k, v in out.groupby(out["fecha"].dt.month).size().items()},
        "coord_validas": int(out["coord_ok"].sum()),
        "dentro_de_caja_departamento": int((out["coord_ok"] & out["en_bbox_depto"]).sum()),
    }
    return out, summary

"""Construcción de series semanales (209 semanas) por polígono.

Implementa las reglas de la "Ficha de procesamiento de series semanales"
(ver docs/reference/) para replicar la sección 5.2.1 de Wen & Teo (2025):

* Se aceptan observaciones con las 6 variables válidas y cobertura válida
  del polígono >= ``min_cover`` (80 %).
* 209 intervalos de 7 días desde ``start`` (2022-01-01). El último intervalo
  (27-31 dic 2025) tiene solo 5 días.
* Una observación en la semana -> se conserva. Varias (p. ej. Landsat 8 y 9 el mismo día/semana) -> media aritmética.
* Se interpola linealmente (en el índice de semana) hasta ``max_gap_weeks``
  semanas vacías consecutivas entre dos semanas observadas
  (= 28 días máximo entre extremos en la cuadrícula semanal).
* Huecos más largos, y semanas antes del primer / después del último dato,
  quedan vacíos. Los valores interpolados nunca se usan como extremos.

NOTA: el artículo no detalla el método de relleno; la interpolación lineal y
los umbrales (80 %, 28/32 días) son decisiones de esta adaptación
(ver docs/03_decisiones.md).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

VARS = ["R", "G", "B", "NIR", "NDVI", "BSI"]
OBS, INTERP, NONE = "observada_semanal", "interpolada_lineal", "sin_dato"
SEP = "|"   # separador de fechas / satélites cuando una semana tiene varias observaciones (formato del equipo, Landsat 8+9)

OUTPUT_COLUMNS = [
    "departamento", "objeto_id", "semana", "fecha_semanal", *VARS, "calidad",
    "n_observaciones", "cobertura_valida_pct", "fechas_fuente", "satelites_fuente",
    "separacion_extremos_dias", "semana_anterior", "semana_siguiente",
]


def week_index(dates, start: str = "2022-01-01") -> pd.Series:
    """Número de semana (1..n) de cada fecha respecto a ``start``."""
    d = pd.to_datetime(pd.Series(dates))
    return ((d - pd.Timestamp(start)).dt.days // 7 + 1).astype(int)


def week_dates(start: str = "2022-01-01", n_weeks: int = 209) -> pd.DatetimeIndex:
    return pd.Timestamp(start) + pd.to_timedelta(np.arange(n_weeks) * 7, unit="D")


def fill_short_gaps(values: np.ndarray, observed: np.ndarray, max_gap_weeks: int = 3):
    """Interpola linealmente huecos cortos entre semanas observadas.

    Parameters
    ----------
    values : (T, C) array con NaN donde no hay observación.
    observed : (T,) bool, True donde hay observación aceptada.

    Returns
    -------
    filled (T, C), interp (T,) bool, prev (T,) int (-1 si no aplica),
    nxt (T,) int (-1 si no aplica); prev/nxt son índices 0-based de las
    semanas observadas que flanquean cada semana interpolada.
    """
    T = len(observed)
    out = values.copy()
    interp = np.zeros(T, dtype=bool)
    prev = np.full(T, -1, dtype=int)
    nxt = np.full(T, -1, dtype=int)
    idx = np.flatnonzero(observed)
    for a, b in zip(idx[:-1], idx[1:]):
        gap = b - a - 1
        if 1 <= gap <= max_gap_weeks:
            t = (np.arange(a + 1, b) - a) / (b - a)
            out[a + 1:b] = values[a] + t[:, None] * (values[b] - values[a])
            interp[a + 1:b] = True
            prev[a + 1:b] = a
            nxt[a + 1:b] = b
    return out, interp, prev, nxt


def build_weekly_series(
    obs: pd.DataFrame,
    departamento: str,
    start: str = "2022-01-01",
    n_weeks: int = 209,
    min_cover: float = 80.0,
    max_gap_weeks: int = 3,
    objeto_ids=None,
    index_range: tuple[float, float] | None = None,
) -> pd.DataFrame:
    """Convierte observaciones por fecha en la tabla semanal completa.

    ``obs`` debe tener: objeto_id, fecha, R, G, B, NIR, NDVI, BSI,
    cobertura_valida_pct. Pasar ``objeto_ids`` (todos los polígonos de la capa)
    para incluir también polígonos sin ninguna observación aceptada.

    ``index_range`` (opcional, p. ej. ``(-1, 1)``): rechaza observaciones cuyo NDVI o BSI
    quede fuera del rango físico (artefactos de denominador ~0; ver docs/03_decisiones.md D23).
    ``None`` = no filtrar (comportamiento de la Ficha original).
    """
    o = obs.copy()
    ok = o[VARS].notna().all(axis=1) & (o["cobertura_valida_pct"] >= min_cover)
    if index_range is not None:
        lo, hi = index_range
        ok &= o["NDVI"].between(lo, hi) & o["BSI"].between(lo, hi)
    o = o[ok]
    o["semana"] = week_index(o["fecha"], start).values
    o = o[(o["semana"] >= 1) & (o["semana"] <= n_weeks)]
    o["fecha_str"] = pd.to_datetime(o["fecha"]).dt.strftime("%Y-%m-%d")

    g = o.groupby(["objeto_id", "semana"], sort=True)
    wk = g[VARS + ["cobertura_valida_pct"]].mean()
    wk["n_observaciones"] = g.size()
    wk["fechas_fuente"] = g["fecha_str"].agg(lambda s: SEP.join(sorted(set(s))))
    if "satelites_fuente" in o.columns:   # opcional: sensor(es) de cada observación (Landsat 8 / 9)
        wk["satelites_fuente"] = g["satelites_fuente"].agg(
            lambda s: SEP.join(sorted({x for v in s.dropna() for x in str(v).split(SEP)})))
    else:
        wk["satelites_fuente"] = None
    wk = wk.reset_index()

    ids = sorted(objeto_ids) if objeto_ids is not None else sorted(o["objeto_id"].unique())
    pos = {k: i for i, k in enumerate(ids)}
    P, C = len(ids), len(VARS)

    vals = np.full((P, n_weeks, C), np.nan)
    observed = np.zeros((P, n_weeks), dtype=bool)
    nobs = np.zeros((P, n_weeks), dtype=int)
    cover = np.full((P, n_weeks), np.nan)
    src = np.full((P, n_weeks), None, dtype=object)
    sat = np.full((P, n_weeks), None, dtype=object)

    pi = wk["objeto_id"].map(pos).to_numpy()
    ti = wk["semana"].to_numpy() - 1
    vals[pi, ti, :] = wk[VARS].to_numpy()
    observed[pi, ti] = True
    nobs[pi, ti] = wk["n_observaciones"].to_numpy()
    cover[pi, ti] = wk["cobertura_valida_pct"].to_numpy()
    src[pi, ti] = wk["fechas_fuente"].to_numpy()
    sat[pi, ti] = wk["satelites_fuente"].to_numpy()

    interp = np.zeros((P, n_weeks), dtype=bool)
    prev = np.full((P, n_weeks), -1, dtype=int)
    nxt = np.full((P, n_weeks), -1, dtype=int)
    for p in range(P):
        vals[p], interp[p], prev[p], nxt[p] = fill_short_gaps(vals[p], observed[p], max_gap_weeks)

    calidad = np.where(observed, OBS, np.where(interp, INTERP, NONE))
    sep = np.where(interp, (nxt - prev) * 7.0, np.nan)
    sem_prev = np.where(interp, prev + 1.0, np.nan)
    sem_next = np.where(interp, nxt + 1.0, np.nan)

    fechas = week_dates(start, n_weeks).strftime("%Y-%m-%d").to_numpy()
    df = pd.DataFrame({
        "departamento": departamento,
        "objeto_id": np.repeat(ids, n_weeks),
        "semana": np.tile(np.arange(1, n_weeks + 1), P),
        "fecha_semanal": np.tile(fechas, P),
    })
    flat = vals.reshape(P * n_weeks, C)
    for j, name in enumerate(VARS):
        df[name] = flat[:, j]
    df["calidad"] = calidad.ravel()
    df["n_observaciones"] = nobs.ravel()
    df["cobertura_valida_pct"] = cover.ravel()
    df["fechas_fuente"] = src.ravel()
    df["satelites_fuente"] = sat.ravel()
    df["separacion_extremos_dias"] = sep.ravel()
    df["semana_anterior"] = sem_prev.ravel()
    df["semana_siguiente"] = sem_next.ravel()
    return df[OUTPUT_COLUMNS]


def to_tensor(series: pd.DataFrame, n_weeks: int = 209) -> tuple[np.ndarray, list[str]]:
    """Tabla semanal -> array (N, 6, T) con NaN en huecos (entrada del modelo)."""
    ids = series["objeto_id"].drop_duplicates().tolist()
    arr = series.sort_values(["objeto_id", "semana"])[VARS].to_numpy()
    arr = arr.reshape(len(ids), n_weeks, len(VARS)).transpose(0, 2, 1)
    return arr, ids

"""Control de calidad de las series semanales (tabla polígono x semana)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .weekly import VARS, OBS, INTERP, NONE


def summarize_series(df: pd.DataFrame, max_gap_weeks: int = 3) -> dict:
    """Resumen de calidad de una tabla semanal. Devuelve un dict serializable."""
    df = df.sort_values(["objeto_id", "semana"]).reset_index(drop=True)
    has = df["R"].notna()
    ids = df["objeto_id"].nunique()
    per_poly = has.groupby(df["objeto_id"]).sum()

    # longitud máxima de rachas interpoladas
    is_i = (df["calidad"] == INTERP).to_numpy()
    codes = pd.factorize(df["objeto_id"])[0]
    run = mx = 0
    prev = -1
    for g, x in zip(codes, is_i):
        if g != prev:
            run, prev = 0, g
        run = run + 1 if x else 0
        mx = max(mx, run)

    d = pd.to_datetime(df["fecha_semanal"])
    cover_year = has.groupby(d.dt.year).mean()
    cover_month = has.groupby(d.dt.month).mean()
    ok = df[has]
    expected = pd.Timestamp(df["fecha_semanal"].min()) + pd.to_timedelta((df["semana"] - 1) * 7, unit="D")
    src = df.loc[df["calidad"] == OBS, "fechas_fuente"].dropna().str.split(r"[;|]").explode().unique()

    return {
        "poligonos": int(ids),
        "filas": int(len(df)),
        "semanas": int(df["semana"].nunique()),
        "calendario_consistente": bool((d == expected).all()),
        "pct_calidad": df["calidad"].value_counts(normalize=True).round(4).to_dict(),
        "semanas_con_dato_por_poligono": per_poly.describe().round(1).to_dict(),
        "poligonos_sin_ningun_dato": int((per_poly == 0).sum()),
        "poligonos_serie_completa": int((per_poly == df["semana"].nunique()).sum()),
        "max_racha_interpolada": int(mx),
        "max_racha_permitida": max_gap_weeks,
        "pct_con_dato_por_anio": {int(k): round(float(v), 3) for k, v in cover_year.items()},
        "pct_con_dato_por_mes": {int(k): round(float(v), 3) for k, v in cover_month.items()},
        "fechas_fuente_distintas": int(len(src)),
        "NDVI_fuera_de_-1_1": int(((ok["NDVI"] < -1) | (ok["NDVI"] > 1)).sum()),
        "BSI_fuera_de_-1_1": int(((ok["BSI"] < -1) | (ok["BSI"] > 1)).sum()),
        "reflectancias_negativas": {v: int((ok[v] < 0).sum()) for v in ["R", "G", "B", "NIR"]},
        "filas_con_dato": int(len(ok)),
    }


def to_markdown(name: str, s: dict) -> str:
    q = s["pct_calidad"]
    lines = [
        f"## {name}",
        "",
        f"- Polígonos: **{s['poligonos']:,}** · filas: **{s['filas']:,}** · semanas: **{s['semanas']}** "
        f"· calendario consistente: **{s['calendario_consistente']}**",
        f"- Observada: **{q.get(OBS, 0):.1%}** · interpolada: **{q.get(INTERP, 0):.1%}** · sin dato: **{q.get(NONE, 0):.1%}**",
        f"- Semanas con dato por polígono (describe): `{s['semanas_con_dato_por_poligono']}`",
        f"- Polígonos sin ningún dato: **{s['poligonos_sin_ningun_dato']}** · con serie completa: **{s['poligonos_serie_completa']}**",
        f"- Racha máxima interpolada: **{s['max_racha_interpolada']}** (permitido ≤ {s['max_racha_permitida']})",
        f"- Fechas de adquisición distintas usadas: **{s['fechas_fuente_distintas']}**",
        f"- % polígono-semanas con dato por año: `{s['pct_con_dato_por_anio']}`",
        f"- % polígono-semanas con dato por mes: `{s['pct_con_dato_por_mes']}`",
        f"- Filas con dato: {s['filas_con_dato']:,} · NDVI fuera de [-1,1]: **{s['NDVI_fuera_de_-1_1']}** "
        f"· BSI fuera de [-1,1]: **{s['BSI_fuera_de_-1_1']}** · reflectancias < 0: `{s['reflectancias_negativas']}`",
        "",
    ]
    return "\n".join(lines)

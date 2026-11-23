#!/usr/bin/env python
"""Verifica que `build_weekly_series` reproduce las series entregadas.

Toma las filas 'observada_semanal' del CSV entregado como si fueran las
observaciones crudas (fecha = fechas_fuente), vuelve a aplicar las reglas
(filtro 80 %, promedio semanal, interpolación <= 3 semanas) y compara contra
el CSV completo. Si coincide, las reglas documentadas en la Ficha son las que
se aplicaron realmente.

Uso:  python scripts/06_verify_weekly_rebuild.py <serie.csv|.csv.gz> <Departamento> [n_poligonos] [min_cobertura_pct=80]
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from landslide_fusion.weekly import VARS, build_weekly_series  # noqa: E402

# El CSV guarda ~8 cifras significativas: al reconstruir desde valores ya redondeados
# aparecen diferencias de hasta ~7e-8 (p. ej. NDVI ~1.03). Tolerancia: 1e-7.
TOL = 1e-7
path, depto = sys.argv[1], sys.argv[2]
n_poly = int(sys.argv[3]) if len(sys.argv) > 3 and int(sys.argv[3]) > 0 else None
MIN_COVER = float(sys.argv[4]) if len(sys.argv) > 4 else 80.0

ref = pd.read_csv(path)
ids = sorted(ref["objeto_id"].unique())
if n_poly:
    rng = np.random.default_rng(0)
    ids = sorted(rng.choice(ids, size=min(n_poly, len(ids)), replace=False))
    ref = ref[ref["objeto_id"].isin(ids)]
ref = ref.sort_values(["objeto_id", "semana"]).reset_index(drop=True)

raw = ref[ref["calidad"] == "observada_semanal"].copy()
raw["fecha"] = raw["fechas_fuente"].str.split(r"[;|]").str[0]   # 1ª fecha (semanas con 2 escenas ya vienen promediadas)
new = build_weekly_series(raw, depto, objeto_ids=ids, min_cover=MIN_COVER).reset_index(drop=True)

assert len(new) == len(ref), (len(new), len(ref))
checks = {
    "objeto_id/semana/fecha": bool(
        (new[["objeto_id", "semana", "fecha_semanal"]].values == ref[["objeto_id", "semana", "fecha_semanal"]].values).all()
    ),
    "calidad": bool((new["calidad"].values == ref["calidad"].values).all()),
    # las semanas con 2 observaciones (Landsat 8 + 9) ya vienen promediadas: aquí se reconstruyen como 1
    "n_observaciones (donde la entrega tiene <= 1)": bool(
        (new["n_observaciones"].values == np.minimum(ref["n_observaciones"].values, 1)).all()),
}
for c in ["separacion_extremos_dias", "semana_anterior", "semana_siguiente"]:
    checks[c] = bool(np.allclose(new[c], ref[c], equal_nan=True))
maxdiff = {}
for v in VARS:
    maxdiff[v] = float(np.nanmax(np.abs(new[v].values - ref[v].values)))
    checks[f"{v} (|dif|<=1e-7)"] = maxdiff[v] <= TOL and bool((new[v].isna() == ref[v].isna()).all())

for k, v in checks.items():
    print(f"{'OK ' if v else 'FALLA'}  {k}")
print("max |dif| por variable:", {k: f"{x:.2e}" for k, x in maxdiff.items()})
sys.exit(0 if all(checks.values()) else 1)

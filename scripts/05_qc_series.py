#!/usr/bin/env python
"""QC de las series semanales -> reports/qc_series_weekly.md

Uso:  python scripts/05_qc_series.py data/processed/series_semanales/Series209_*.csv.gz
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from landslide_fusion.qc import summarize_series, to_markdown  # noqa: E402

files = sys.argv[1:]
if not files:
    sys.exit(__doc__)

out = ["# QC de series semanales", "", "_Generado por `scripts/05_qc_series.py`._", ""]
for f in files:
    df = pd.read_csv(f, dtype={"departamento": "category", "calidad": "category"})
    out.append(to_markdown(Path(f).name, summarize_series(df)))
dest = Path(__file__).resolve().parents[1] / "reports" / "qc_series_weekly.md"
dest.write_text("\n".join(out), encoding="utf-8")
print(f"Escrito {dest}")

#!/usr/bin/env python
"""Registros de incidentes CONRED -> inventario de movimientos en masa (Sololá, Zacapa, 2022-2025).

Uso:
  python scripts/00_prepare_conred_inventory.py data/raw/conred
Salida:
  data/processed/inventario/conred_movimientos_masa_2022_2025.csv   (sin texto libre ni nombres)
  reports/inventario_conred.md
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from landslide_fusion.inventory import load_conred, select_mass_movements  # noqa: E402

if len(sys.argv) != 2:
    sys.exit(__doc__)

df = load_conred(sys.argv[1])
out, s = select_mass_movements(df)

dest = ROOT / "data" / "processed" / "inventario"
dest.mkdir(parents=True, exist_ok=True)
out.to_csv(dest / "conred_movimientos_masa_2022_2025.csv", index=False, date_format="%Y-%m-%d %H:%M")

rep = [
    "# Inventario CONRED (puntos) — movimientos en masa 2022-2025", "",
    "_Generado por `scripts/00_prepare_conred_inventory.py`._", "",
    f"- Registros CONRED leídos: **{len(df):,}** (2008-2025)",
    f"- Movimientos en masa (deslizamiento, derrumbe, flujo de lodo, caída de rocas) en Sololá y Zacapa, 2022-2025: **{s['total_movimientos_masa_en_rango']}**",
    f"- Con año en rango pero fecha ilegible (no incluidos): **{s['sin_fecha_legible_con_anio_en_rango']}**",
    f"- Por departamento y año: `{s['por_departamento_anio']}`",
    f"- Por tipo: `{s['por_tipo']}`",
    f"- Por mes (1-12): `{s['por_mes']}`",
    f"- Coordenadas válidas (dentro de Guatemala): **{s['coord_validas']}** · dentro de la caja del departamento: **{s['dentro_de_caja_departamento']}**",
    "", "Los puntos fuera de la caja del departamento probablemente son errores de captura; la verificación definitiva es punto-en-polígono con el límite oficial (`07_label_segments.py`).",
]
(ROOT / "reports" / "inventario_conred.md").write_text("\n".join(rep) + "\n", encoding="utf-8")
print("\n".join(rep))

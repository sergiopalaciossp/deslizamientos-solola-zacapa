#!/usr/bin/env python
"""¿Cuánto ruido agregan las observaciones de baja cobertura? (decisión D24/D26)

Para cada observación semanal con cobertura < 80 % compara su NDVI/BSI con el de las semanas
contiguas (±1) del MISMO polígono que sí tienen ≥ 80 %. Si la cobertura baja no importara,
la diferencia sería la misma en todas las clases. El 0.012 de la clase 80-100 % es el piso natural
(cambio real semana a semana + ruido).

Uso: python scripts/11_coverage_vs_noise.py <serie_L8L9_entregada.csv>
"""
import sys

import pandas as pd

df = pd.read_csv(sys.argv[1], usecols=["objeto_id", "semana", "calidad", "NDVI", "BSI", "cobertura_valida_pct"])
ob = df[(df.calidad == "observada_semanal") & df.NDVI.between(-1, 1) & df.BSI.between(-1, 1)].copy()
ob["clase"] = pd.cut(ob.cobertura_valida_pct, [-0.1, 10, 25, 50, 80, 100.1])
print(ob.groupby("clase", observed=True).size().rename("n").to_frame().assign(pct=lambda x: (x.n / len(ob) * 100).round(1)))

hi = ob[ob.cobertura_valida_pct >= 80][["objeto_id", "semana", "NDVI", "BSI"]]
m = pd.concat([ob.merge(hi.assign(semana=hi.semana + k), on=["objeto_id", "semana"], suffixes=("", "_h")) for k in (-1, 1)])
m["dNDVI"] = (m.NDVI - m.NDVI_h).abs()
m["dBSI"] = (m.BSI - m.BSI_h).abs()
m["sesgo_NDVI"] = m.NDVI - m.NDVI_h
q90 = lambda x: x.quantile(0.9)
pd.set_option("display.width", 200)
print(m.groupby("clase", observed=True).agg(
    n=("dNDVI", "size"), dNDVI_mediana=("dNDVI", "median"), dNDVI_p90=("dNDVI", q90),
    dBSI_mediana=("dBSI", "median"), dBSI_p90=("dBSI", q90), sesgo_NDVI=("sesgo_NDVI", "mean")).round(3).to_string())

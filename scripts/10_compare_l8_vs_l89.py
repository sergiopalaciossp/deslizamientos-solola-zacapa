#!/usr/bin/env python
"""Compara la entrega L8+L9 con la solo-L8: umbrales de cobertura, linaje, sesgo L9-L8, rangos.
Uso: python scripts/10_compare_l8_vs_l89.py <Depto> <serie_L8L9.csv> <serie_L8.csv>  (~10 min con Zacapa)"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from landslide_fusion.weekly import build_weekly_series, VARS
name,newp,oldp=sys.argv[1],sys.argv[2],sys.argv[3]
new=pd.read_csv(newp).sort_values(["objeto_id","semana"]).reset_index(drop=True)
old=pd.read_csv(oldp).sort_values(["objeto_id","semana"]).reset_index(drop=True)
ids=sorted(new.objeto_id.unique())
ob=new[new.calidad=="observada_semanal"].copy()
print("=====",name)
# 1) NDVI extremos
v=new.NDVI.dropna(); print("NDVI min/max nuevo:",round(v.min(),2),round(v.max(),2)," fuera[-1,1]:",int(((v<-1)|(v>1)).sum()),"de",len(v),"| BSI fuera:",int(((new.BSI.dropna()<-1)|(new.BSI.dropna()>1)).sum()))
vo=old.NDVI.dropna(); print("  (L8 anterior) NDVI fuera[-1,1]:",int(((vo<-1)|(vo>1)).sum()),"de",len(vo))
low=ob.cobertura_valida_pct<80
print("NDVI fuera[-1,1] en obs con cobertura<80:",int(((ob.NDVI<-1)|(ob.NDVI>1))[low].sum()),"| con cobertura>=80:",int(((ob.NDVI<-1)|(ob.NDVI>1))[~low].sum()))
# 2) umbrales de cobertura
raw=ob.copy(); raw["fecha"]=raw.fechas_fuente.str.split(r"[;|]").str[0]
print("umbral | %sin_dato | semanas con dato/pol (media, mediana) | pol>=104 | pol>=150")
for t in [80,50,0]:
    r=build_weekly_series(raw,name,objeto_ids=ids,min_cover=t)
    g=r.assign(ok=r.R.notna()).groupby("objeto_id").ok.sum()
    print(f"  {t:>3}% | {(r.calidad=='sin_dato').mean():.1%} | {g.mean():.1f}, {g.median():.0f} | {(g>=104).sum()} | {(g>=150).sum()}")
    if t==80: r80=r
# L8 anterior como referencia
g0=old.assign(ok=old.R.notna()).groupby("objeto_id").ok.sum()
print(f"  L8 solo (entrega previa, 80%) | {(old.calidad=='sin_dato').mean():.1%} | {g0.mean():.1f}, {g0.median():.0f} | {(g0>=104).sum()} | {(g0>=150).sum()}")
# 3) cobertura mensual por año (nueva, umbral 80 vs entregada)
d=pd.to_datetime(new.fecha_semanal)
def mat(df): 
    dd=pd.to_datetime(df.fecha_semanal); return (df.R.notna().groupby([dd.dt.year,dd.dt.month]).mean().unstack()*100).round(0).astype(int)
print("cobertura mensual % (entregada):\n",mat(new).to_string()); print("cobertura mensual % (si se aplica 80%):\n",mat(r80).to_string())
# 4) linaje: L8 nuevo vs anterior donde misma semana y misma fecha
o8=old[old.calidad=="observada_semanal"][["objeto_id","semana","fechas_fuente"]+VARS]
n8=ob[(ob.satelites_fuente=="LANDSAT_8")&(ob.cobertura_valida_pct>=80)][["objeto_id","semana","fechas_fuente"]+VARS]
m=o8.merge(n8,on=["objeto_id","semana"],suffixes=("_o","_n"))
same=m.fechas_fuente_o==m.fechas_fuente_n
print(f"linaje L8: obs previas {len(o8):,} | coinciden con una obs L8 nueva (>=80%) {len(m):,} ({len(m)/len(o8):.1%}) | misma fecha {same.mean():.1%}")
mm=m[same]
print("  |dif| máx por variable (misma semana y fecha):",{x:float(np.abs(mm[x+'_o']-mm[x+'_n']).max().round(6)) for x in ["R","NIR","NDVI","BSI"]}, "| mediana NDVI:",float(np.abs(mm.NDVI_o-mm.NDVI_n).median()))
miss=o8.merge(ob[["objeto_id","semana"]],on=["objeto_id","semana"],how="left",indicator=True)
print("  obs previas que ya no están como observadas en la nueva:",int((miss._merge=="left_only").sum()))
# 5) L8 vs L9: pares de semanas adyacentes (una L8, otra L9), cobertura>=80
c=ob[ob.cobertura_valida_pct>=80][["objeto_id","semana","satelites_fuente","NDVI","NIR","R","BSI"]]
a=c[c.satelites_fuente=="LANDSAT_8"]; b=c[c.satelites_fuente=="LANDSAT_9"]
res={}
for k in (1,):
    j1=a.merge(b.assign(semana=b.semana-k),on=["objeto_id","semana"],suffixes=("_8","_9"))
    j2=b.merge(a.assign(semana=a.semana-k),on=["objeto_id","semana"],suffixes=("_9","_8"))
    j=pd.concat([j1,j2])
    for x in ["R","NIR","NDVI","BSI"]:
        dlt=(j[x+"_9"]-j[x+"_8"]); res[x]=(round(dlt.mean(),4),round(dlt.std()/np.sqrt(len(dlt)),4),round(j[x+"_8"].mean(),4))
print(f"L9−L8 en semanas adyacentes (n={len(j):,}): media dif, error estándar, media L8:",res)

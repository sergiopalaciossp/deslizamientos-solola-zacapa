# Adaptación a Landsat 8 + 9

El repositorio se escribió para que **el sensor sea un detalle de la entrada**: desde la tabla de observaciones en adelante nada depende de si vienen de Landsat 8, 9 o ambos.

## Qué cambia cuando lleguen las series 8 + 9
| Paso | Cambio | Dónde |
|---|---|---|
| Exportar escenas / series | Agregar `LANDSAT/LC09/C02/T1_L2` a la colección (ver `gee/README.md`) | GEE |
| Series semanales | **Ninguno en el código.** Si dos escenas caen en la misma semana, `build_weekly_series` las promedia (`n_observaciones` = 2, `fechas_fuente` con ambas separadas por `;` o `|`, y `satelites_fuente`) | `src/landslide_fusion/weekly.py` (probado) |
| Huecos | Revisar `max_gap_weeks` (con 8 días de revisita los huecos serán más cortos; 3 semanas puede seguir bien) | `configs/params.yaml` |
| QC | Volver a correr `make qc`: debería bajar el % sin dato (hoy 77.5 % / 81.0 %) y subir las "fechas distintas" (hoy 98 / 88) | `scripts/05_qc_series.py` |
| Dataset y modelo | Nada: `08_build_dataset.py` y `09_train_lstm_fcn.py` leen el mismo esquema de CSV | — |

## Recomendaciones
- **Conservar la serie solo-L8 como línea base** (`Series209_*_L8.csv.gz`) y comparar L8 vs. L8+L9: es una ablación limpia y publicable.
- **Nombrar** las nuevas series `Series209_<Depto>_L8L9.csv.gz` y registrar en `configs/params.yaml` (`weekly_series.collection`) y en `docs/03_decisiones.md` (D08).
- Si aun con L9 quedan > 50 % de huecos, `08_build_dataset.py --mask` agrega un canal de "hay dato" para que el modelo sepa qué semanas son reales.
- Armonización L8/L9: ambos OLI/OLI-2 en Colección 2 Nivel 2; las diferencias radiométricas son pequeñas, pero conviene verificar que la distribución de reflectancias de ambos sensores (en un mismo polígono y época) coincide antes de mezclar.
- Revisar de nuevo las anomalías de cobertura de Zacapa (2022 y sep–dic 2025) al regenerar.

---

## Resultado de la primera entrega L8 + L9 (2026-11-02)

Entregas: `Solola.csv` y `Zacapa (1).csv` (nuevas); `Zacapa (2).csv` y `Sololá (1).csv` son **duplicados byte a byte de las solo-L8** (mismo md5), no contienen L9. Revisión con `scripts/10_compare_l8_vs_l89.py`.

**Lo bueno**
- **Linaje limpio:** el 95–96 % de las observaciones L8 previas reaparecen idénticas (misma fecha, diferencia máxima 0) y ninguna se perdió.
- **L8 y L9 son compatibles:** en semanas contiguas con ≥ 80 % de cobertura, L9 − L8 = −0.0003 (R), 0.001 (NDVI Sololá), −0.0025 (NDVI Zacapa) y ≤ 0.002 (BSI). No hace falta armonizar para mezclarlos.
- Los huecos bajan, pero **menos de lo que parece** (tabla siguiente).

**Lo que hay que corregir**

| Serie | % sin dato | Semanas con dato / polígono (media · mediana) | Polígonos con ≥ 104 semanas |
|---|---|---|---|
| Sololá solo-L8 (regla 80 %) | 77.5 | 47 · 48 | 57 de 7,431 |
| Sololá L8+L9, **como se entregó** (sin filtro) | 50.2 | 104 · 107 | 4,361 |
| Sololá L8+L9, **con la regla del 80 %** | **59.6** | 84 · 87 | 1,523 |
| Zacapa solo-L8 (regla 80 %) | 81.0 | 40 · 41 | 46 de 19,084 |
| Zacapa L8+L9, como se entregó | 49.7 | 105 · 109 | 11,562 |
| Zacapa L8+L9, **con la regla del 80 %** | **61.2** | 81 · 86 | 5,399 |

1. **No se aplicó la cobertura ≥ 80 %** (el script de GEE exporta con `cobertura_minima_aplicada: 'ninguna'`): 17.7 % (Sololá) y 22.6 % (Zacapa) de las observaciones semanales tienen < 80 %, algunas 0 %. Se aplica en Python (D24). La mejora real es ~18 puntos porcentuales, no ~27.
2. **NDVI/BSI imposibles:** NDVI de −23 a 250 (Sololá) y de −116 a 1302 (Zacapa); 599 y 2,304 filas fuera de [−1, 1] (antes 56 y 71). El enmascarado `|den|≤1e-6` no basta: ocurre con denominadores pequeños pero no nulos, sobre todo en observaciones de baja cobertura. Se rechazan en Python (D23); con 80 % + filtro quedan 0.
3. **Umbral por escena imposible con lo entregado:** los CSV ya vienen agregados por semana, así que el 80 % se evalúa sobre la cobertura media de la semana (D25). Para filtrar por escena hacen falta los CSV mensuales de GEE.
4. **Todavía hay huecos estructurales:** ningún polígono tiene serie completa; mayo–septiembre (lluvias) y 2022 en Zacapa siguen con < 20–30 % de cobertura.

**Se reproduce con:**
```bash
python scripts/04_build_weekly_series.py --depto Solola --from-weekly --obs Solola.csv \
    --out data/processed/series_semanales/Series209_Solola_L8L9.csv.gz
```
(aplica 80 % y NDVI/BSI ∈ [−1, 1] según `configs/params.yaml`; `make verify` cubre las series solo-L8 y `06_verify_weekly_rebuild.py <csv> <Depto> 0 0` reproduce la entrega L8+L9 sin filtros; la única diferencia es el redondeo a 8 cifras del CSV: relativo ≤ 6.3e-8.)

### ¿Fue un problema omitir el 80 % en GEE? (respuesta del equipo: fue a propósito)
No invalida nada —el dato bruto sigue ahí y se puede filtrar después—, pero **sí tiene costo**. `scripts/11_coverage_vs_noise.py` compara cada observación semanal de Sololá con las semanas vecinas (±1) del mismo polígono que tienen ≥ 80 % de cobertura:

| Cobertura de la obs. | % de las obs. | |ΔNDVI| mediana | |ΔNDVI| p90 | |ΔBSI| mediana | Sesgo NDVI |
|---|---|---|---|---|---|
| ≤ 10 % | 4.3 | 0.051 | 0.183 | 0.051 | −0.021 |
| 10–25 % | 3.2 | 0.040 | 0.133 | 0.040 | −0.015 |
| 25–50 % | 4.3 | 0.032 | 0.105 | 0.030 | −0.012 |
| 50–80 % | 5.8 | 0.025 | 0.080 | 0.022 | −0.010 |
| ≥ 80 % (referencia) | 82.4 | 0.012 | 0.033 | 0.012 | 0.000 |

(El 0.012 de la referencia incluye el cambio real semana a semana; lo que importa es la tendencia.) Tres consecuencias: (1) el error crece de forma monótona y con **sesgo sistemático negativo** (la media de pocos píxeles limpios no representa al polígono: bordes de nube, sombras); (2) las obs. de baja cobertura son además los extremos que se usan para interpolar y la fuente de los NDVI imposibles; (3) la mejora que compran es modesta: pasar de 80 % a 50 % baja el sin dato solo ~3 puntos (59.6 → 56.5 % Sololá; 61.2 → 57.6 % Zacapa) y llegar a 0 % agrega otros ~6–8 puntos con las obs. más ruidosas.

**Propuesta (D26):** correr el pipeline con 80 % (Ficha, comparable con el artículo), 50 % y 0 % como ablación, y pasar `cobertura_valida_pct` al modelo como canal (junto con la máscara de observada/interpolada). El filtro de NDVI/BSI ∈ [−1, 1] (D23) conviene aplicarlo siempre.

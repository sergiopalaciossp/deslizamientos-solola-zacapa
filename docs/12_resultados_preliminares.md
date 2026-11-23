# Resultados preliminares (2026-11-05)

**Qué es esto:** primera corrida de punta a punta con datos reales: series L8+L9 (regla 80 %, NDVI/BSI ∈ [−1,1]) + 7 variables topográficas (8 columnas con aspecto en sin/cos) + etiquetas desde puntos CONRED (≤ 45 m). Objetos = unidades de ladera. Líneas base con scikit-learn; el LSTM-FCN está pendiente de correr en Colab (`notebooks/colab_lstm_fcn.ipynb`).
**Cómo se generó:** `07b_label_points_raster.py` → `14_topo_zonal.py` + `15_zonal_external_rasters.py` → `08_build_dataset.py --mask --topo-cols …` → `16_baselines_sklearn.py`. Tablas completas: `reports/baselines_*.md`.

## Datos
| | Sololá | Zacapa |
|---|---|---|
| Unidades | 7,431 | 19,084 |
| Puntos CONRED dentro de alguna unidad | 181 de 196 (92.3 %) | 128 de 138 (92.8 %) |
| Unidades positivas (0 m / 45 m) | 109 / **161** (2.2 %) | 100 / **155** (0.8 %) |
| Superficie mediana de las positivas vs. todas | 18 ha vs 11 ha | 19 ha vs 11.5 ha |
| PCA: componentes para > 90 % de varianza | 4 (92.2 %, entrenando con Zacapa) | 4 (94.5 %, entrenando con Sololá) |

El ~8 % de puntos fuera de las unidades es esperable (borde departamental, error de captura); que **más del 92 % caiga dentro valida la proyección GTM** implementada.

## Líneas base — sitio de prueba completo (desbalanceado, lo que vería un mapa real)
Mejor AUC-ROC y AP por dirección (entrenamiento con ~310 muestras balanceadas):

| Dirección | Entrada | Modelo | AUC-ROC | AP (base) |
|---|---|---|---|---|
| Zacapa → Sololá | fusionado | RF | 0.643 | 0.042 (0.022) |
| Zacapa → Sololá | topografía | SVM | 0.612 | 0.030 (0.022) |
| Sololá → Zacapa | fusionado | SVM | **0.669** | 0.021 (0.008) |
| Sololá → Zacapa | espectral | SVM | 0.649 | 0.026 (0.008) |

Dentro del sitio de entrenamiento (30 % de retención) los modelos llegan a exactitud 0.76–0.81 (F1 ≈ 0.80, IoU ≈ 0.65), cifra **optimista**: las muestras vecinas se parecen, los eventos de una misma tormenta se agrupan y los negativos son unidades al azar.

## Lectura honesta
1. **Entre departamentos hay señal débil**: AUC 0.60–0.67 y AP 2–5 veces la tasa base. Eso es mejor que el azar, pero no es un mapa utilizable; para compararse con el artículo (kappa 0.83, IoU 0.56 en el Sitio II) falta mucho.
2. **Causas probables, por orden:** (a) **solo ~155–161 positivos** frente a 15,110 del artículo; (b) **etiquetas de punto**, no polígonos (una unidad de ~14 ha “positiva” por un punto, y negativas que pueden tener deslizamientos no reportados); (c) **cambio de dominio** entre Zacapa (seco, ~750 m) y Sololá (altiplano, ~2,000 m); (d) **vacíos de las series** (~60 % sin dato) en la época de lluvias; (e) objetos = unidades de ladera completas, no segmentos.
3. **La fusión topografía + espectral ayuda poco con estos datos** (AUC 0.64–0.67 fusionado vs 0.61–0.65 por separado): no se puede afirmar una mejora, a diferencia del artículo (95.05 % vs 86.20 % de deslizamientos detectables).
4. **Qué mejoraría más con poco esfuerzo:** polígonos digitalizados (`09_*`) para limpiar positivos y negativos; validación espacial por bloques en vez de aleatoria; probar `--mask`/cobertura 50 %; y el LSTM-FCN solo aporta si hay más positivos. Con 3 días, presentar esto como **prueba de concepto con limitaciones claras**.

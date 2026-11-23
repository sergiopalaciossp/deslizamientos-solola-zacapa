# Datos

## Incluidos en el repositorio

| Ruta | Contenido |
|---|---|
| `datasets_colab/dataset_{Zac2Sol,Sol2Zac}_L8L9_{r45,r0}.npz` | Tensores listos para los modelos: `X_train`/`X_test` (unidades × 8 canales × 209 semanas), `y_*` (0/1) e `ids_*` (`objeto_id`). Entrenamiento balanceado; prueba = todas las unidades del otro departamento. `r45` = etiqueta con margen de 45 m; `r0` = sin margen |
| `datasets_colab/*.json` | Metadatos de cada tensor: canales, número de componentes topográficos, varianza explicada, relleno y tamaños |
| `areas_unidades.csv` | `objeto_id`, departamento y área (ha) de las 26,515 unidades de ladera (Sololá 7,431 · Zacapa 19,084) |
| `resultados/` | Corridas del LSTM-FCN: `pred_test.csv` (probabilidad por unidad), `metrics.json` y, en las corridas principales, `model.pt` |
| `resultados_informe/` | Random Forest por semilla, tablas del informe, curvas ROC/PR/captura y puntajes LSTM + área por unidad para QGIS |

Canales del tensor: 0–5 = R, G, B, NIR, NDVI y BSI (z-score con estadísticos del entrenamiento, huecos con el último o el siguiente valor observado); 6 = componentes topográficos (PCA) repetidos a lo largo de las 209 posiciones; 7 = máscara 1/0 de semana observada.

## De uso exclusivo del equipo (no se publican)

Por acuerdo con quien proporcionó el DEM, estos archivos solo se comparten dentro del equipo (decisiones D27 y D35 en [`docs/03_decisiones.md`](../docs/03_decisiones.md)). El `.gitignore` bloquea sus extensiones (`*.tif`, `*.shp`, `*.gpkg`, …).

- DEM de 15 m: `DEM_SOLOLA.tif`, `DEM_ZACAPA.tif`, `DEM_entorno_*.tif`
- Unidades de ladera: `Solola_unidades_fusion_01.shp`, `Zacapa_unidades_fusion_01.gpkg`
- Rásteres derivados: `Solola_TWI.tif`, `Solola_SPI.tif`, `Zacapa_TWI.tif`, `Zacapa_SPI.tif` y el resto de capas del proyecto QGIS
- Límites departamentales (`Shape_WGS84`)

El proyecto [`qgis/Fase_1_GIS.qgz`](../qgis/Fase_1_GIS.qgz) solo guarda nombres de capas y estilos; al abrirlo sin estos archivos QGIS las marcará como no disponibles.

## No incluidos en esta versión (se pueden regenerar)

| Archivo esperado | Cómo se obtiene |
|---|---|
| `data/processed/series_semanales/Series209_{Solola,Zacapa}_L8L9.csv.gz` | [`gee/03_series_por_poligono_L8L9.js`](../gee/03_series_por_poligono_L8L9.js) y [`scripts/04_build_weekly_series.py`](../scripts/04_build_weekly_series.py) (requieren las unidades de ladera). Sumas de verificación en [`CHECKSUMS.sha256`](../CHECKSUMS.sha256) |
| `data/processed/topografia/` | [`scripts/14_topo_zonal.py`](../scripts/14_topo_zonal.py) y [`15_zonal_external_rasters.py`](../scripts/15_zonal_external_rasters.py) (requieren el DEM) |
| `data/processed/inventario/conred_movimientos_masa_2022_2025.csv` | [`scripts/00_prepare_conred_inventory.py`](../scripts/00_prepare_conred_inventory.py) a partir de los registros de incidentes de CONRED; resumen en [`reports/inventario_conred.md`](../reports/inventario_conred.md) |
| Etiquetas por unidad (`labels_{r45,r0}_{Solola,Zacapa}.csv`) | `python geosense_pipeline.py --base . --etiquetas-desde-npz` las recupera de los `.npz` (las escribe en `landslide-fusion-guatemala_colab/data/processed/etiquetas/`) |

Sin estos archivos, `python geosense_pipeline.py --base . --analizar` corre completo salvo la figura de series y eventos. Para reconstruir los `.npz` desde cero (`--construir`) hacen falta las series, la topografía y las etiquetas.

# Scripts de Google Earth Engine

| Archivo | Qué hace | Estado |
|---|---|---|
| `01_inventario_y_export_escenas_L8.js` | Script del equipo (copia tal cual, 2026-11-01). Filtra Landsat 8 C2 L2 (2022-2025, nubes < 30 %), aplica máscara QA_PIXEL/QA_RADSAT, convierte a reflectancia y **exporta cada escena como GeoTIFF** (lotes de ≤ 10) + un CSV de inventario de escenas | Usado |
| `03_series_por_poligono_L8L9.js` | **Script del equipo (2026-11-02)**: mezcla `LC08`+`LC09` C2 L2, máscara `QA_PIXEL&63==0` y `QA_RADSAT==0`, NDVI/BSI enmascarados si \|den\|≤1e-6, `reduceRegions` (media) sobre los assets `*_unidades_ladera_v1`, un CSV por mes con `escenas_fuente`, `satelites_fuente` y `cobertura_minima_aplicada:'ninguna'`. **No filtra por cobertura**: se aplica en Python (D24) | Usado (copia tal cual) |
| `02_mosaico_bsi_top30.js` | Mosaico de referencia para la segmentación: media del 30 % de observaciones con mayor BSI (6 bandas, 30 m) | **v2 (2026-11-05): L8+L9, ambos departamentos, exporta mosaico + nº de observaciones. Sin ejecutar** — guía: `docs/11_*` |

## Lo que falta
El script `01` **no calcula las series por polígono** (no hay NDVI/BSI ni medias zonales). La Ficha describe ese paso ("promedio dentro de cada polígono… CSV agrupados por mes"), pero el script que lo hizo no está en el repo. **Ya compartido** como `03_series_por_poligono_L8L9.js` (2026-11-02). Cuando se segmente de nuevo, ese script debe correr con la capa de segmentos (subida como *asset*).

## Cambio mínimo para Landsat 8 + 9
La colección `LANDSAT/LC09/C02/T1_L2` tiene las mismas bandas (`SR_B2…SR_B7`, `QA_PIXEL`, `QA_RADSAT`) y los mismos factores de escala. En el script `01`:

```js
// antes
var catalogo = ee.ImageCollection('LANDSAT/LC08/C02/T1_L2').filterDate(INICIO, FIN_EXCLUSIVO);
// después
var catalogo = ee.ImageCollection('LANDSAT/LC08/C02/T1_L2')
  .merge(ee.ImageCollection('LANDSAT/LC09/C02/T1_L2'))
  .filterDate(INICIO, FIN_EXCLUSIVO);
```
y, en la exportación por escena, `ee.Image('LANDSAT/LC08/C02/T1_L2/' + id)` debe usar la colección correcta de cada escena (`LC08` o `LC09`; el `system:index` empieza con `LC08_` o `LC09_`). Ver `docs/06_adaptar_landsat8_9.md`.

**Recomendación:** en vez de exportar una imagen por escena (≈ 2× más tareas con L9), calcular las medias zonales dentro de GEE con `reduceRegions` y exportar una tabla por mes.

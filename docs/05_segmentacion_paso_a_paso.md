# Del "solo unidades de ladera" a objetos segmentados — paso a paso

## 1. Qué problema hay
Hoy cada objeto de la serie es una **unidad de ladera**: un polígono que sale solo del relieve (cuencas del DEM normal e invertido). Su tamaño medio es ~14 ha ≈ 155 píxeles de Landsat. Un deslizamiento típico ocupa una fracción pequeña de esa ladera, así que **el promedio de la unidad diluye la señal** (cicatriz de suelo desnudo + vegetación sana = valor intermedio).

El artículo segmenta **la imagen** (por color: suelo desnudo vs. vegetación) pero con una regla: **las fronteras de las unidades de ladera son paredes** que ningún segmento puede cruzar. Resultado: cada objeto sigue el relieve *y* lo que se ve en la imagen. Comparación del artículo (§6.1, % de deslizamientos "detectables", IoU > 50 %):

| Segmentación | Todos | > 1 ha |
|---|---|---|
| Solo unidades de ladera (= hoy) | 44.5 % | 69.2 % |
| Solo imagen | 60.4 % | 86.2 % |
| **Imagen + unidades de ladera** | **77.9 %** | **95.1 %** |

## 2. Receta (QGIS + GRASS, como ya trabajan)

**Paso 1 — Imagen de referencia (GEE).** Ejecutar `gee/02_mosaico_bsi_top30.js` por departamento. Da un GeoTIFF de 6 bandas (R, G, B, NIR, NDVI, BSI) a 30 m: por píxel, el promedio del 30 % de observaciones con mayor BSI (la más "suelo desnudo"). Con Landsat 8 + 9, agregar `LC09` en `SENSORES`.

**Paso 2 — Unidades como ráster entero.** En QGIS: *Ráster → Conversión → Rasterizar (vector a ráster)*.
- Capa: `…_unidades_fusion_01`. Campo: un **entero único por unidad** (crear `uid` = `$id + 1` en la calculadora de campos).
- Unidades de salida: *píxeles*, tamaño **30 × 30**, extensión = la del mosaico (**misma malla**, EPSG:32616), nodata = 0.
- Guardar como `unidades_30m.tif`.

**Paso 3 — Segmentar con las unidades como frontera.** *Caja de herramientas → GRASS → Imagery → `i.segment`*:
- Entrada: bandas del mosaico. El artículo pesa BSI y NDVI con 9 y R, G, B, NIR con 1 (eCognition); `i.segment` no tiene pesos por capa, así que **empezar con NDVI + BSI** (llevan ~80 % del peso) y, como variante, las 6 bandas.
- **Raster de límites (`bounds`) = `unidades_30m.tif`**. Así cada segmento queda dentro de una sola unidad.
- Método *region growing*, similitud *euclidean*, **umbral** (`threshold`): empezar con 0.05 y probar 0.02–0.15 (menor = más segmentos); **tamaño mínimo** (`minsize`): 4–11 píxeles (≈ 0.4–1 ha). Los parámetros de eCognition del artículo (scale 0.5, color 0.9…) **no se transfieren** a `i.segment`: hay que calibrar.
- Tip: en cada algoritmo de QGIS, *Ejecutar → Copiar como comando Python* guarda la receta exacta; pegar en `scripts/` para que quede reproducible.

**Paso 4 — A polígonos.** *Poligonizar (ráster a vector)* → capa `…_segmentos`. Agregar `objeto_id` (`Solola_0000000`…) y `area_ha`.

**Paso 5 — Revisar.**
- Tabla de tamaños: mediana y percentil 90 de `area_ha` (objetivo orientativo: mediana de unas pocas hectáreas; una unidad entera como un solo segmento significa que el umbral es muy alto).
- Mirar 10–20 puntos de CONRED sobre la imagen satelital: ¿el segmento que los contiene es razonable?
- Cuando haya polígonos digitalizados (ver `06_inventario_conred.md`) calcular el % con IoU > 50 % y escoger el umbral que lo maximice, como hace el artículo.

**Paso 6 — Recalcular todo lo que depende del objeto.**
1. Subir la capa de segmentos a GEE (*Assets → New → Table upload*, shapefile en .zip).
2. Volver a correr el script de series por polígono (Landsat 8 o 8 + 9) y `scripts/04_build_weekly_series.py` (acepta cualquier capa y cualquier sensor).
3. Variables topográficas por segmento con *Estadísticas zonales*. **Aspecto:** no promediar el ángulo. Crear dos rásters con la calculadora (`sin(radians("aspecto"))` y `cos(radians("aspecto"))`), sacar la media zonal de cada uno y combinar: `aspecto = atan2(media_sin, media_cos)` (en Python: `fusion.circular_mean_deg`).
4. `07_label_segments.py` → `08_build_dataset.py` → `09_train_lstm_fcn.py`.

## 3. Ruta alternativa en Python (sin GRASS)
`src/landslide_fusion/segmentation.py`: `segment_image()` segmenta por color y `constrain_to_units()` corta cada segmento por las unidades y fusiona fragmentos menores de 11 píxeles con el vecino de mayor borde. Probado en datos sintéticos (ningún segmento cruza una unidad); no probado con los rásters reales (requiere `rasterio`).

## 4. Qué NO resuelve
Con píxeles de 30 m los deslizamientos menores de ~1 ha no se pueden delimitar bien (artículo, Tabla 5: ~60 % de detección bajo 1 ha). Los derrumbes de CONRED en carreteras suelen ser más pequeños que eso.

# Especificación a replicar — Wen & Teo (2025)

> Wen, T.-H. & Teo, T.-A. (2025). *An object-based spectral and elevation feature fusion framework for landslide mapping using time-series Landsat-8 imagery.* Geomatics, Natural Hazards and Risk 16(1): 2471014. DOI 10.1080/19475705.2025.2471014 (acceso abierto, CC BY 4.0). PDF en `docs/reference/`.

## Idea central
Mapear deslizamientos **por objetos** (segmentos), no por píxel. Cada segmento lleva una serie temporal semanal espectral (6 variables) + variables topográficas del DEM (comprimidas con PCA). Un LSTM-FCN clasifica cada segmento como deslizamiento / no deslizamiento. Es un método de **mapeo/detección** de deslizamientos ya ocurridos; el propio artículo (§7) indica que no estima probabilidad ni fecha futura.

## Flujo (Fig. 1) y parámetros

| # | Etapa | Detalle del artículo | Ref. | Estado en Guatemala |
|---|-------|----------------------|------|---------------------|
| 1a | Imágenes | Landsat-8 L2 SR (`LANDSAT/LC08/C02/T1_L2`), nubosidad de escena < 30 %, máscara CFMask (QA_PIXEL). 176 imágenes, ene 2015–dic 2018 | §4.1 | ✅ 2022–2025, 88–98 fechas distintas |
| 1b | Bandas | R, G, B, NIR + NDVI + BSI (BSI usa SWIR) | §2.1.1 | ✅ |
| 1c | DEM | LiDAR 5 m (restringido) | §4.2 | ⚠️ DEM de 15 m |
| 1d | Unidades de ladera | Relleno; D8; red de cauces con umbral de acumulación 1000 celdas; cuencas en DEM normal e invertido → poligonizar → unión → eliminar < 1 ha | §2.1.2.1, Fig. 2 | ✅ (7,431 Sololá · 19,084 Zacapa) |
| 1e | 8 variables topográficas | pendiente, aspecto, radiación solar de área, rugosidad, TPI, TWI, SPI, sombreado | §2.1.2.2 | ✅ 7/8 · radiación pendiente |
| 2 | Segmentación | MRS (eCognition) sobre imagen = media del 30 % de píxeles con mayor BSI; las unidades de ladera actúan como frontera. scale 0.5, shape 0.1, color 0.9, compactness 0.1, smoothness 0.9; pesos de capa R,G,B,NIR = 1 y BSI, NDVI = 9 | §2.2, §5.1 | ❌ solo hay unidades de ladera |
| 3a | Series espectrales | media zonal por segmento; remuestreo a 209 semanas → 6 × 209 | §5.2.1 | ✅ (sobre unidades de ladera) |
| 3b | Topografía | 8 variables → PCA (> 90 % varianza = 6 PCs) → "repeat padding" a 1 × 209 | §5.2.1 | ❌ |
| 3c | Fusión | concatenar → serie fusionada **7 × 209** | §5.2.1 | ❌ |
| 4 | Muestras | positivo = segmento con solape > 50 % con el inventario (15,110); negativos = 15,000 al azar; 70/30 → 21,077 / 9,033 | §5.2.2 | ❌ sin inventario |
| 5 | Modelo | LSTM-FCN: FCN 128-256-128 filtros, kernels 8-5-3, BN+ReLU, squeeze-and-excite, GAP; LSTM 1 capa, oculto 100, dropout 0.8; Adam + OneCycleLR (máx. 1e-4), entropía cruzada, L2, batch 512, 200 épocas | §2.4, §5.2.2 | ❌ |
| 6 | Evaluación | accuracy, precision, recall, F1, kappa; por segmento: comisión, omisión, IoU | §2.5 | ✅ `metrics.py` reproduce la Tabla 1 |

## Resultados de referencia (para comparar al final)
- **Tabla 1 (prueba, Sitio I):** accuracy 0.9156 · precision 0.9241 · recall 0.9089 · F1 0.9164 · kappa 0.8313.
- **Tabla 2:** LSTM-FCN fusionado serie 0.9156 vs. espectral serie 0.8793 vs. espectral pre/post 0.7138 (accuracy). SVM y FCN fusionados: 0.9031 y 0.9046.
- **§6.1 (segmentación, % de deslizamientos detectables con IoU > 50 %):** solo unidades de ladera 44.50 % (69.24 % si > 1 ha) · solo espectral 60.39 % (86.20 %) · **fusión 77.89 % (95.05 %)**.
- **Tabla 4 (Sitio II independiente):** fusionado IoU 0.563, comisión 0.341, omisión 0.171 (todos); > 1 ha: IoU 0.568, comisión 0.086, omisión 0.058. Espectral solo: IoU 0.380.
- **Tabla 5:** exactitud por tamaño: < 0.1 ha 60 %, 0.1–1 ha 59.9 %, 1–10 ha 95.4 %, 10–100 ha 98.6 %, > 100 ha 100 %. Con píxel de 30 m, deslizamientos < 1 ha son difíciles.

## Ambigüedades del artículo (decisiones en `03_decisiones.md`)
1. **Forma de la capa topográfica.** §2.3 y la Fig. 4 sugieren C₂ canales (PCs) repetidos a lo largo de T; §5.2.1 dice que los 6 PCs se reordenan en un vector 1 × 209 y que la entrada final es 7 × 209 (coincide con "input channel size = 7"). Se adopta la lectura A (7 canales).
2. **Ecuaciones (7) y (8)** definen comisión = 1 − recall y omisión = 1 − precision: es lo contrario de la definición estándar. Se usa la estándar y se deja un modo `paper_swapped`.
3. **Relleno de huecos.** El artículo dice que "sobremuestreó" a series semanales uniformes sin detallar el método ni cuántos huecos quedaron.
4. **Parámetros de eCognition** (scale 0.5, etc.) no son transferibles 1:1 a otros software de segmentación.
5. **Datos:** Landsat-8 abierto; inventario de Taiwán de dominio público; **el DEM requiere autorización** (restricción de terceros).

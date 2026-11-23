# GeoSense · Mapeo de deslizamientos en Sololá y Zacapa con Landsat 8/9 y topografía

[![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/sergiopalaciossp/GeoSense/blob/main/notebooks/geosense_colab.ipynb)
[![Licencia: MIT](https://img.shields.io/badge/licencia-MIT-blue.svg)](LICENSE)

Réplica adaptada a Guatemala de **Wen & Teo (2025)**: se fusionan series de tiempo de imágenes **Landsat 8 + 9** con variables del **relieve** para identificar, por **unidad de ladera**, dónde se han reportado deslizamientos entre 2022 y 2025. Se compara un **LSTM-FCN** (red neuronal para series de tiempo) con un **Random Forest** como línea base.

Componente SIG del proyecto **GeoSense** (monitoreo de taludes en Guatemala) · Universidad del Valle de Guatemala.

> **En una línea:** dentro de un mismo departamento los modelos ordenan bien las unidades de ladera (AUC ≈ 0.81); al llevar un modelo de un departamento al otro la señal se debilita (AUC 0.59–0.68) y el área de la unidad, por sí sola, rinde parecido. Es una prueba de concepto con limitaciones claras (ver [Conclusiones](#6-conclusiones)).

**Contenido:** [Antecedentes](#1-antecedentes) · [Objetivo](#2-objetivo) · [Datos](#3-datos) · [Metodología](#4-metodología) · [Resultados](#5-resultados-principales) · [Conclusiones](#6-conclusiones) · [Cómo reproducir](#7-cómo-reproducir) · [Estructura](#8-estructura-del-repositorio) · [Equipo y contacto](#9-equipo-y-contacto) · [Licencia](#10-licencia) · [Referencias](#11-referencias)

---

## 1. Antecedentes

Los movimientos en masa (deslizamientos, derrumbes, flujos de lodo y caídas de rocas) se repiten cada temporada de lluvias en Guatemala: de los 338 registrados por CONRED en Sololá y Zacapa entre 2022 y 2025, 301 ocurrieron entre junio y octubre. Wen & Teo (2025) propusieron mapearlos **por objetos** (segmentos del terreno) combinando series de tiempo de Landsat-8 con variables derivadas de un modelo de elevación, y clasificarlos con un LSTM-FCN. Este repositorio adapta ese marco a datos abiertos o disponibles para el equipo en Guatemala: DEM de 15 m, Landsat 8 + 9 y el inventario de incidentes de CONRED (puntos, no polígonos).

## 2. Objetivo

Replicar en Sololá y Zacapa el marco de fusión de información espectral y topográfica de Wen & Teo (2025) y evaluar qué tan bien distingue las unidades de ladera con deslizamientos reportados, tanto **dentro de cada departamento** como al **transferir** el modelo de un departamento al otro.

## 3. Datos

| Insumo | Detalle |
|---|---|
| Unidades de análisis | Unidades de ladera derivadas del DEM de 15 m en QGIS + GRASS: **7,431** en Sololá y **19,084** en Zacapa |
| Imágenes | Landsat 8 y 9, Colección 2, nivel 2 (Google Earth Engine), del 1 de enero de 2022 al 31 de diciembre de 2025; nubes y sombras enmascaradas con `QA_PIXEL`/`QA_RADSAT` y regla de cobertura ≥ 80 % de la unidad |
| Series de tiempo | **209 semanas × 6 variables** por unidad: R, G, B, NIR, NDVI y BSI; huecos de hasta 3 semanas interpolados (aun así ≈ 60 % de las semanas quedan sin dato) |
| Topografía | Pendiente, aspecto (seno y coseno), rugosidad, TPI, sombreado, TWI y ln(SPI) por unidad → PCA ajustada solo con el sitio de entrenamiento: **4 componentes** (92–95 % de la varianza) |
| Etiquetas | Inventario de incidentes de CONRED (338 movimientos en masa 2022–2025, en puntos). Unidad positiva si tiene un punto a ≤ 45 m: **161** en Sololá (2.2 %) y **155** en Zacapa (0.8 %) |

El DEM, las capas de unidades de ladera y los rásteres derivados son de uso exclusivo del equipo y **no se publican**; ver [`data/README.md`](data/README.md).

## 4. Metodología

```mermaid
flowchart LR
    L["Landsat 8 + 9<br/>Earth Engine · 2022–2025"] --> S["Series semanales<br/>209 semanas × 6 variables"]
    D["DEM 15 m<br/>QGIS + GRASS"] --> U["Unidades de ladera<br/>Sololá 7,431 · Zacapa 19,084"]
    D --> T["8 variables topográficas<br/>PCA → 4 componentes"]
    C["Inventario CONRED<br/>puntos 2022–2025"] --> E["Etiqueta por unidad<br/>punto a ≤ 45 m"]
    U --> S
    U --> T
    U --> E
    S --> X["Tensor por unidad<br/>8 canales × 209 semanas"]
    T --> X
    X --> M["Modelos<br/>LSTM-FCN · Random Forest"]
    E --> M
    M --> V["Evaluación<br/>Zacapa → Sololá · Sololá → Zacapa · intra"]
```

1. **Unidades de ladera.** Relleno del DEM, cuencas del relieve normal e invertido y fusión de polígonos menores a 1 ha (QGIS + GRASS; [`docs/08_flujo_qgis_y_datos_base.md`](docs/08_flujo_qgis_y_datos_base.md), [`qgis/`](qgis/)).
2. **Series semanales.** Promedio por unidad de cada escena en Earth Engine ([`gee/03_series_por_poligono_L8L9.js`](gee/03_series_por_poligono_L8L9.js)) y agregación semanal con interpolación en Python ([`scripts/04_build_weekly_series.py`](scripts/04_build_weekly_series.py) a [`06`](scripts/06_verify_weekly_rebuild.py)).
3. **Topografía.** Estadísticas zonales del DEM y de TWI/SPI ([`scripts/14_topo_zonal.py`](scripts/14_topo_zonal.py), [`15`](scripts/15_zonal_external_rasters.py)) y PCA.
4. **Etiquetas.** Puntos de CONRED a unidades con margen de 45 m ([`scripts/07b_label_points_raster.py`](scripts/07b_label_points_raster.py)); variante sin margen (`r0`) como sensibilidad.
5. **Tensor de entrada (8 × 209).** Canales 0–5: variables espectrales con z-score (estadísticos del entrenamiento) y huecos rellenados con el último o el siguiente valor observado; canal 6: los 4 componentes topográficos repetidos a lo largo de las 209 posiciones; canal 7: máscara 1/0 de semana observada.
6. **Entrenamiento y prueba.** Se entrena con una muestra balanceada (cada unidad positiva más una negativa al azar) y se prueba con **todas** las unidades del otro departamento, o con el 30 % reservado en la prueba intradepartamental.
7. **Métricas.** AUC-ROC, precisión promedio (AP), captura en el 10 % superior, F1 y kappa, con IC 95 % por bootstrap estratificado (1,000 réplicas).

Todo el paso 5 en adelante está en un solo script: [`geosense_pipeline.py`](geosense_pipeline.py). Las decisiones de método y sus motivos están en [`docs/03_decisiones.md`](docs/03_decisiones.md).

### Modelos

**Random Forest (línea base).** 500 árboles, `max_features="sqrt"`, `min_samples_leaf=2`. El tensor de cada unidad se aplana en un vector (1,467 valores en la variante fusionada). Se repite con 5 semillas y se reportan tres entradas: solo espectral, solo topografía y fusionada.

**LSTM-FCN** (Karim et al. 2018, 2019), la arquitectura usada por Wen & Teo (2025):

```mermaid
flowchart TB
    IN["Entrada · 8 canales × 209 semanas"]
    subgraph FCN["Rama convolucional · patrones locales en el tiempo"]
        direction TB
        C1["Conv1D · 128 filtros · kernel 8<br/>BatchNorm + ReLU + SE"] --> C2["Conv1D · 256 filtros · kernel 5<br/>BatchNorm + ReLU + SE"]
        C2 --> C3["Conv1D · 128 filtros · kernel 3<br/>BatchNorm + ReLU"]
        C3 --> GAP["Global Average Pooling<br/>128 valores"]
    end
    subgraph REC["Rama recurrente · dimension shuffle"]
        direction TB
        SH["8 pasos, uno por canal,<br/>cada uno con sus 209 semanas"] --> LS["LSTM · 100 unidades"]
        LS --> DO["Dropout 0.8<br/>100 valores"]
    end
    IN --> C1
    IN --> SH
    GAP --> CAT["Concatenación · 228 valores"]
    DO --> CAT
    CAT --> FC["Capa densa · 2 clases + softmax"]
    FC --> OUT["Probabilidad de deslizamiento"]
```

*SE = bloque squeeze-and-excitation, que repondera los filtros según su utilidad.* Entrenamiento: Adam con OneCycleLR, entropía cruzada y weight decay 1e-4; el 30 % del entrenamiento se usa como validación para quedarse con la época de mejor F1. Dos configuraciones: la del **artículo** (batch 512, lr máx. 1e-4, 200 épocas) y una para **pocos datos** (batch 32, lr máx. 1e-3, 100 épocas).

## 5. Resultados principales

### Entre departamentos (entrenar en uno, probar en todas las unidades del otro)

Sitios de prueba: Sololá con 7,431 unidades y 161 positivas (tasa base 2.17 %); Zacapa con 19,084 unidades y 155 positivas (0.81 %). La **AP** de un modelo al azar es igual a la tasa base; **Top 10 %** es la fracción de las unidades positivas que quedan dentro del 10 % de unidades con mayor probabilidad.

| Modelo (entrada) | Zacapa → Sololá: AUC-ROC (IC 95 %) | AP (× tasa base) | Top 10 % | Sololá → Zacapa: AUC-ROC (IC 95 %) | AP (× tasa base) | Top 10 % |
|---|---|---|---|---|---|---|
| **LSTM-FCN** (fusionado, config. del artículo) | 0.676 (0.634–0.718) | 0.063 (2.9×) | 25 % | 0.645 (0.602–0.684) | 0.014 (1.7×) | 18 % |
| Random Forest (fusionado) | 0.617 (0.570–0.662) | 0.038 (1.8×) | 23 % | 0.612 (0.572–0.655) | 0.012 (1.5×) | 19 % |
| Random Forest (solo espectral) | 0.619 (0.573–0.666) | 0.038 (1.8×) | 24 % | 0.616 (0.576–0.659) | 0.013 (1.5×) | 18 % |
| Random Forest (solo topografía) | 0.594 (0.554–0.633) | 0.027 (1.2×) | 10 % | 0.604 (0.564–0.643) | 0.010 (1.3×) | 14 % |
| Solo el área de la unidad (sin entrenar) | 0.685 (0.647–0.720) | 0.047 (2.2×) | 21 % | 0.651 (0.603–0.699) | 0.018 (2.3×) | 25 % |

![Curvas ROC, precisión-recall y de captura, Zacapa → Sololá](resultados_informe/curvas_Zac2Sol.png)

*Curvas de Zacapa → Sololá; las de Sololá → Zacapa están en [`resultados_informe/curvas_Sol2Zac.png`](resultados_informe/curvas_Sol2Zac.png).*

- **Estabilidad del LSTM-FCN.** Con 5 semillas, el AUC medio es 0.673 (0.657–0.694) de Zacapa a Sololá y 0.621 (0.582–0.649) de Sololá a Zacapa.
- **El tamaño de la unidad pesa.** La tasa de unidades con evento sube del quintil de área más pequeño al más grande: de 0.5 % a 4.2 % en Sololá y de 0.5 % a 1.8 % en Zacapa (una unidad grande tiene más probabilidad de contener un punto).
- **El LSTM-FCN aporta algo más que el área.** Comparando solo unidades de tamaño parecido (quintiles de área), su AUC se mantiene en 0.646 y 0.631; y al combinar su puntaje con el área sube a **0.731** (Zacapa → Sololá) y **0.691** (Sololá → Zacapa). Ese puntaje combinado por unidad está en `resultados_informe/scores_lstm_area*.csv` para mapearlo en QGIS.
- **Qué usa el Random Forest.** Los canales espectrales concentran casi toda la importancia (NIR y BSI de Zacapa a Sololá, NDVI de Sololá a Zacapa); los componentes topográficos suman menos del 1 %.

### Dentro de cada departamento (30 % de las unidades reservadas para prueba)

| Modelo (entrada) | Sololá: AUC-ROC | Zacapa: AUC-ROC |
|---|---|---|
| **LSTM-FCN** (fusionado) | 0.809 (IC 95 %: 0.752–0.856) | 0.808 (IC 95 %: 0.755–0.854) |
| Random Forest (fusionado) | 0.774 (rango de 5 particiones: 0.744–0.798) | 0.806 (0.768–0.846) |
| Random Forest (solo espectral) | 0.776 (0.750–0.793) | 0.805 (0.763–0.842) |
| Random Forest (solo topografía) | 0.617 (0.584–0.674) | 0.658 (0.601–0.691) |

Prueba intradepartamental: 2,230 unidades con 48 positivas en Sololá y 5,726 con 47 positivas en Zacapa. Todas las cifras salen de [`resultados_informe/tabla_resumen.csv`](resultados_informe/tabla_resumen.csv) y se regeneran con `python geosense_pipeline.py --base . --analizar`.

## 6. Conclusiones

1. **Dentro de un departamento** el LSTM-FCN y el Random Forest con información espectral ordenan bien las unidades de ladera (AUC 0.77–0.81): sí hay señal en las series de Landsat.
2. **Al transferir entre departamentos** la capacidad cae (AUC 0.59–0.68). Zacapa (valle seco, ≈ 750 m) y Sololá (altiplano, ≈ 2,000 m) son dominios distintos.
3. **El LSTM-FCN es el mejor modelo entrenado** (AUC 0.676 y 0.645 en la corrida principal; en promedio de 5 semillas queda por encima del Random Forest de Zacapa a Sololá y casi empatado en el sentido contrario), pero **no supera con claridad al área de la unidad** (0.685 y 0.651). Combinado con el área sí mejora (0.731 y 0.691): el modelo aporta información complementaria.
4. **La topografía sola es la entrada más débil** y fusionarla con la parte espectral no mejora al Random Forest, a diferencia del artículo original.
5. **Limitaciones principales:** pocos positivos (≈ 160 por departamento frente a 15,110 en el artículo), etiquetas en puntos y no en polígonos, ≈ 60 % de semanas sin dato concentradas en la época de lluvias, y objetos = unidades de ladera completas, sin la segmentación multirresolución del artículo.

**Siguientes pasos:** digitalizar polígonos de eventos para limpiar las etiquetas ([`docs/09_digitalizacion_poligonos.md`](docs/09_digitalizacion_poligonos.md)), validación espacial por bloques y segmentación con las unidades de ladera como frontera ([`docs/05_segmentacion_paso_a_paso.md`](docs/05_segmentacion_paso_a_paso.md)).

## 7. Cómo reproducir

### En Google Colab (recomendado)

Abrir [`notebooks/geosense_colab.ipynb`](notebooks/geosense_colab.ipynb) con el botón **Abrir en Colab** de arriba. El cuaderno clona este repositorio y:

1. regenera tablas, intervalos de confianza y figuras desde las predicciones guardadas (`--analizar`, solo CPU);
2. reentrena el Random Forest (CPU);
3. reentrena el LSTM-FCN (requiere GPU: *Entorno de ejecución → Cambiar tipo de entorno de ejecución → GPU T4*).

### En una computadora

```bash
git clone https://github.com/sergiopalaciossp/GeoSense.git
cd GeoSense
python -m venv .venv && source .venv/bin/activate      # o: conda env create -f environment.yml
pip install -r requirements.txt

python geosense_pipeline.py --base . --analizar                       # tablas, IC bootstrap y figuras
python geosense_pipeline.py --base . --modo cruzado --modelo rf       # Random Forest, 5 semillas
python geosense_pipeline.py --base . --modo intra   --modelo rf
pip install torch                                                     # solo para el LSTM-FCN
python geosense_pipeline.py --base . --modo cruzado --modelo lstm --config paper
python geosense_pipeline.py --base . --modo cruzado --modelo lstm --config small

make test                                                             # pruebas unitarias (21)
```

`--base` indica la carpeta que contiene `datasets_colab/`, `resultados/` y `resultados_informe/` (en Colab con Drive era `/content/drive/MyDrive/GeoSense_colab`). Reentrenar sobrescribe las carpetas de resultados. Con solo el contenido de este repositorio, `--analizar` corre completo salvo la figura de series y eventos, que necesita las series semanales y el inventario de CONRED (ver [`data/README.md`](data/README.md)).

## 8. Estructura del repositorio

```
GeoSense/
├── geosense_pipeline.py     Script principal: datasets, RF, LSTM-FCN, análisis, tablas y figuras
├── datasets_colab/          Tensores listos para el modelo (.npz, 8 × 209 por unidad) y sus metadatos (.json)
├── areas_unidades.csv       Área (ha) de las 26,515 unidades de ladera
├── resultados/              Corridas del LSTM-FCN: predicciones, métricas y pesos (model.pt)
├── resultados_informe/      Random Forest por semilla, tablas del informe, curvas y puntajes para QGIS
├── notebooks/               geosense_colab.ipynb (este repositorio en Colab) y colab_lstm_fcn.ipynb (v1)
├── src/landslide_fusion/    Librería: series semanales, QC, métricas, inventario, fusión, segmentación, topografía
├── scripts/                 Pasos 00–16 de la preparación de datos y líneas base
├── gee/                     Scripts de Google Earth Engine (escenas, mosaico BSI, series por polígono)
├── qgis/                    Proyecto QGIS (sin datos) y lote de relleno del DEM
├── configs/                 Parámetros del artículo y su adaptación
├── reports/                 Reportes de calidad, inventario CONRED y líneas base
├── docs/                    Especificación, decisiones, guías paso a paso, referencias (PDF) y QR del póster
├── data/                    Qué datos no están aquí y cómo obtenerlos
├── tests/                   Pruebas unitarias (pytest)
└── LICENSE · CITATION.cff · requirements.txt · environment.yml · Makefile
```

## 9. Equipo y contacto

**Equipo GeoSense** · Universidad del Valle de Guatemala.
Contacto: Sergio ([@sergiopalaciossp](https://github.com/sergiopalaciossp)) · **sergio.palaciossp9@gmail.com**

El código QR del póster que apunta a este repositorio está en [`docs/poster/`](docs/poster/).

## 10. Licencia

Este repositorio se distribuye bajo la licencia **MIT** ([`LICENSE`](LICENSE)). Material de terceros incluido o usado, con su propia licencia:

- [`docs/reference/Wen_Teo_2025_Fusion_Framework_landslide_mapping.pdf`](docs/reference/Wen_Teo_2025_Fusion_Framework_landslide_mapping.pdf): © 2025 Wen & Teo, publicado por Taylor & Francis bajo **CC BY 4.0**.
- Imágenes Landsat 8 y 9: USGS, de acceso público.
- Inventario de incidentes: CONRED (Coordinadora Nacional para la Reducción de Desastres).

## 11. Referencias

- Wen, T.-H., & Teo, T.-A. (2025). An object-based spectral and elevation feature fusion framework for landslide mapping using time-series Landsat-8 imagery. *Geomatics, Natural Hazards and Risk, 16*(1), 2471014. https://doi.org/10.1080/19475705.2025.2471014
- Karim, F., Majumdar, S., Darabi, H., & Chen, S. (2018). LSTM fully convolutional networks for time series classification. *IEEE Access, 6*, 1662–1669. https://doi.org/10.1109/ACCESS.2017.2779939
- Karim, F., Majumdar, S., Darabi, H., & Harford, S. (2019). Multivariate LSTM-FCNs for time series classification. *Neural Networks, 116*, 237–245. https://doi.org/10.1016/j.neunet.2019.04.014
- Hochreiter, S., & Schmidhuber, J. (1997). Long short-term memory. *Neural Computation, 9*(8), 1735–1780. https://doi.org/10.1162/neco.1997.9.8.1735
- Breiman, L. (2001). Random forests. *Machine Learning, 45*(1), 5–32. https://doi.org/10.1023/A:1010933404324

### Cómo citar este repositorio

Equipo GeoSense (2026). *GeoSense: mapeo de deslizamientos en Sololá y Zacapa con series Landsat 8/9 y topografía* [Software]. Universidad del Valle de Guatemala. https://github.com/sergiopalaciossp/GeoSense (también en [`CITATION.cff`](CITATION.cff)).

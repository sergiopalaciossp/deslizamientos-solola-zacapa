# Qué falta y plan para 3 días (2026-11-02)

Contraste del plan de 4 semanas contra el estado real del repo. ✅ hecho · 🟡 parcial · ❌ no hecho · 👥 equipo · 🤖 Claude.

| Tarea del plan | Estado | Detalle |
|---|---|---|
| **Persona 3** — NDVI, BSI, R, G, B, NIR; remuestreo a 209 semanas | ✅ | Series L8 y L8+L9 (`06_adaptar_*`). Si se segmenta, hay que **volver a correr GEE** sobre los segmentos |
| **Persona 4** — Segmentación multirresolución (eCognition) | ❌ | Receta + alternativa en Python (`05_*`) listas; falta el **mosaico BSI-top-30 %** (`gee/02_*`, nunca ejecutado) |
| **Tú** — consistencia segmentos ↔ unidades; PCA con >90 % de varianza | 🟡 | PCA y escaladores ajustados solo con el sitio de entrenamiento: código listo (`fusion.py`), falta correrlo con topografía real |
| **Semana 3** — medias zonales espectrales | ✅ | A nivel de unidad de ladera |
| Medias zonales topográficas (8 variables) | 🟡 | **5 de 8 listas** (pendiente, aspecto circular, rugosidad, TPI, sombreado) en `data/processed/topografia/`. Faltan **TWI, SPI y radiación** |
| Repeat padding + concatenación (7×209) | ✅ | `fusion.py` + `08_build_dataset.py` (probado; hay que adaptarlo a 5–8 variables reales) |
| Etiquetas (> 50 % de superposición) | 🟡 | Solo puntos CONRED, no polígonos (`06_inventario_conred.md`). Digitalización pendiente (`09_*`) |
| 15,110 positivos + 15,000 negativos, 70/30 | ❌ imposible | Con CONRED hay ≤ 138 (Zacapa) y ≤ 200 (Sololá) puntos → decenas a pocos cientos de objetos positivos |
| LSTM-FCN (128-256-128, SE, LSTM 100, dropout 0.8) | 🟡 | Escrito (`model.py`), **sin ejecutar**: aquí no hay PyTorch ni se puede instalar |
| Entrenamiento (Adam, OneCycleLR, 512, 200 épocas) y evaluación en Sitio II | 🟡 | `09_train_lstm_fcn.py` escrito; hay que correrlo en Colab/GPU |

## Realista para 3 días: una réplica reducida y honesta
Lo que **sí** se puede cerrar: pipeline completo de datos → dataset fusionado → LSTM-FCN entrenado en Zacapa y probado en Sololá (y al revés), con líneas base, **usando unidades de ladera como objetos**. Lo que **no** se puede replicar: la segmentación MRS (sin mosaico ni eCognition en 3 días), ni las cifras del artículo (otro número de positivos y etiquetas de punto). El resultado debe presentarse como *prueba de concepto*, no como réplica numérica.

**Decisión recomendada (a confirmar):** objetos = `unidades_fusion_01`, que es justo la línea base “slope unit only” del artículo. La segmentación queda como trabajo siguiente.

### Día 1
- 👥 Exportar de QGIS los rásteres **TWI y SPI** (y radiación si existe) de ambos departamentos, o el proyecto con ellos (están en `Fase_1_GIS.qgz`: `*_TWI.tif`, `*_SPI.tif`). Verificar el `objeto_id` de Sololá (`08_*`).
- 🤖 Medias zonales de TWI/SPI cuando lleguen; etiquetas por intersección punto–unidad (sin geopandas: proyección GTM + rásters de ids); `08_build_dataset.py` con topografía real; PCA (>90 %).
- 🤖 Líneas base con scikit-learn (SVM / Random Forest) sobre la serie aplanada → ya da un resultado hoy.
### Día 2
- 👥 Colab (GPU) o máquina con PyTorch: correr `09_train_lstm_fcn.py` (Zacapa→Sololá y Sololá→Zacapa); `--smoke` primero. 🤖 Depuro el script con lo que falle.
- 🤖 Ablaciones: solo espectral vs. fusionado; cobertura 80/50/0 % (D26).
### Día 3
- 🤖 Métricas (Accuracy, Precision, Recall, F1, Kappa, IoU), tabla comparable con la Tabla 1 y reporte; 👥 digitalización de polígonos (25 + 25) para validar con IoU.

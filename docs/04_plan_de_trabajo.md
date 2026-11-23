# Plan de trabajo para cerrar hoy

**Meta realista de hoy:** repositorio reproducible hasta las series fusionadas, con el modelo LSTM-FCN escrito (falta ejecutarlo con PyTorch) y la ruta de etiquetas definida con los puntos de CONRED. **Un resultado comparable con el artículo (IoU, kappa) requiere antes segmentar y regenerar las series con Landsat 8 + 9**; no se cierra hoy.

Responsables: 🤖 Claude · 👥 equipo (quien tiene QGIS/GEE/los archivos).

## Hecho (esta sesión)
- [x] Repo, documentación, parámetros, decisiones, QC y pruebas; series verificadas contra los CSV entregados.
- [x] Inventario CONRED procesado (338 puntos) y documentado.
- [x] Código independiente del sensor: series semanales (promedia 2 escenas en una semana), fusión + PCA, dataset, métricas.
- [x] Segmentación: receta paso a paso (`05_*.md`) + ruta alternativa en Python probada con datos sintéticos.
- [x] `gee/02_mosaico_bsi_top30.js`, `07_label_segments.py`, `model.py` y `09_train_lstm_fcn.py` escritos (**sin ejecutar**: requieren GEE / geopandas / PyTorch).

## Por hacer — 👥 equipo
- [ ] Crear el repo en GitHub (`07_guia_github.md`) y subir v0.1.
- [x] Recibido (2026-11-02): límites (Sololá + 22 departamentos), proyecto QGIS, lote de relleno, DEM de Sololá, script de GEE de series.
- [x] Recibido (2026-11-02, tarde): `unidades_fusion_01` de ambos departamentos y DEM de Zacapa (QC en `08_*`).
- [ ] Compartir: *Historial de procesos* de QGIS (parámetros), script Python original de las series; **verificar el `objeto_id` de Sololá en GEE** (ver `08_*`).
- [x] Danilo autoriza compartir el DEM (2026-11-02). Pendiente: atribución y si se publica abierto.
- [x] Generar series Landsat 8 + 9 (entregadas 2026-11-02; revisadas en `06_adaptar_landsat8_9.md`).
- [ ] Confirmar si omitir el filtro de 80 % en GEE fue deliberado y, si se puede, **re-exportar** (o enviar los CSV mensuales) para filtrar por escena; agregar el filtro de NDVI/BSI en el script de GEE.
- [ ] Mosaico BSI top 30 % en GEE y TWI/SPI (+ radiación opcional): `11_guia_mosaico_gee_y_topografia.md`.
- [ ] Segmentación (`05_*.md`, pasos 1–5) y subir los segmentos a GEE.
- [ ] Variables topográficas por objeto (aspecto con sin/cos); decidir radiación (varios días).
- [ ] Digitalizar polígonos de eventos CONRED: 50 por departamento, lista en `data/processed/inventario/eventos_a_digitalizar.csv`, instrucciones en `09_digitalizacion_poligonos.md`.

## Por hacer — 🤖 Claude (cuando lleguen los archivos)
- [ ] Convertir el historial de QGIS en `scripts/01_*.py` / `02_*.py` reproducibles.
- [ ] Adaptar el script de series de GEE a segmentos + L8/L9.
- [ ] Correr `07_label_segments.py` y `08_build_dataset.py` con datos reales; depurar `09_train_lstm_fcn.py` en una máquina con PyTorch.
- [ ] Líneas base (SVM, FCN), ablaciones (solo espectral vs. fusionado; lectura A vs. B), ambos sentidos Zacapa↔Sololá.
- [ ] README final, `make test`/`make verify` en verde, etiqueta `v0.2.0`.

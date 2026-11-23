# Registro de decisiones

Formato: decisión · motivo · estado. **A** = adaptación del equipo (no está en el artículo) · **B** = ambigüedad del artículo · **C** = desvío por datos disponibles.

| ID | Tipo | Decisión | Motivo / nota | Estado |
|---|---|---|---|---|
| D01 | A | Analizar solo Sololá y Zacapa, no todo el país | Menor carga de cómputo; hay antecedentes documentados; permite revisar resultados | Tomada |
| D02 | A | DEM rectangular con entorno alrededor de cada departamento; recorte final al límite departamental | Evita efectos de borde y aportes externos de agua | Tomada |
| D03 | C | DEM de 15 m (artículo: 5 m LiDAR) | Es el DEM disponible (proporcionado por Danilo). Confirmar permiso de redistribución | Tomada · permiso pendiente |
| D04 | C | Umbral de acumulación = 1000 celdas | Valor del artículo, pero con 15 m equivale a 22.5 ha (artículo 2.5 ha). Equivalente ≈ 111 celdas | **Abierta**: prueba de sensibilidad |
| D05 | A | Fusión de polígonos < 1 ha con el vecino de mayor borde común; 5 fragmentos residuales (1,125 m²) excluidos en Sololá | Cumple el área mínima del artículo | Tomada |
| D06 | A | Radiación solar para un solo día (1 de enero), cielo despejado | Tiempo de cómputo en QGIS | **Abierta**: usar varios días o acumulada |
| D07 | A | Series 2022–2025 (artículo: 2015–2018) | Datos recientes y relevantes para Guatemala; inventario debe coincidir con la ventana | Tomada |
| D08 | A | Solo Landsat 8 | Fidelidad al artículo | Reemplazada por D20 (se conserva la serie L8 como línea base) |
| D09 | A | Aceptar observación si las 6 variables son válidas y cobertura del polígono ≥ 80 % | El artículo no lo especifica | Tomada |
| D10 | A/B | Interpolación lineal hasta 3 semanas vacías (28 d entre extremos; la ficha menciona 32 d como límite programado); sin extrapolar | El artículo no detalla el relleno | Tomada · **insuficiente** (77–81 % sin dato) |
| D11 | A | Unidades de ladera como objetos finales, sin nueva segmentación espectral | Alcance de la fase 1 | **Abierta**: implementar MRS con unidades de ladera como frontera |
| D12 | B | Forma de la capa topográfica: lectura A = 6 PCs en "repeat padding" a un único canal (7 × 209) | Coincide con los hiperparámetros reportados ("input channel size = 7") | Propuesta · probar lectura B (12 canales) como ablación |
| D13 | B | Comisión = 1 − precisión; omisión = 1 − recall (definición estándar) | Las Ec. (7)–(8) del artículo están invertidas | Tomada |
| D14 | A | Zacapa = entrenamiento/validación; Sololá = prueba independiente | Áreas análogas a Sitio I/II. Ojo con el cambio de dominio (valle seco vs. altiplano lacustre) | Propuesta · evaluar también el sentido inverso |
| D15 | A | PCA ajustada solo con el sitio de entrenamiento | Evita fuga de información | Propuesta |
| D16 | A | Aspecto: media circular en estadísticas zonales | El promedio aritmético de ángulos es incorrecto | Propuesta |
| D17 | A | NDVI/BSI fuera de [−1, 1]: recortar o recalcular desde medias zonales; enmascarar agua | 56/71 filas fuera de rango; Lago de Atitlán | Propuesta |
| D18 | C | Etiquetas = puntos de incidentes CONRED (338 en 2022-2025), no polígonos | Es el único inventario disponible para la ventana; ver `06_inventario_conred.md` | Tomada · digitalizar polígonos para validar |
| D19 | A | Movimientos en masa = deslizamiento, derrumbe, flujo de lodo, caída de rocas | Tipos de CONRED relacionados con laderas; se excluyen hundimiento y socavamiento | Propuesta |
| D20 | A | Fusionar Landsat 8 + 9 para reducir huecos | Decisión del equipo (2026-11-01); el código es independiente del sensor | Tomada · **generada** (2026-11-02): ver `06_adaptar_landsat8_9.md` |
| D21 | A | Segmentación con `i.segment` (GRASS) usando unidades como `bounds`, empezando con NDVI + BSI | `i.segment` no tiene pesos por capa; eCognition MRS no es abierto | Propuesta |
| D22 | A | Relleno final de huecos: `ffill_bfill` + canal de máscara opcional (`--mask`) | El LSTM-FCN no admite NaN; el artículo no explica su relleno | Propuesta · probar con y sin máscara |
| D23 | A | Rechazar observaciones con NDVI o BSI fuera de [−1, 1] (`weekly_series.index_range`) | La entrega L8+L9 trae NDVI hasta 1302 y −116 (denominador ≈ 0 que el filtro `\|den\|≤1e-6` de GEE no atrapa); contaminan medias e interpolación | Tomada · 0 filas fuera de rango tras filtrar |
| D24 | A | Aplicar la regla de cobertura ≥ 80 % en Python, sobre la entrega L8+L9 (que se exportó con `cobertura_minima_aplicada: 'ninguna'`) | La Ficha exige 80 %; sin él 22 % de las observaciones tenían < 80 % (algunas 0 %) | Tomada · **confirmar con el equipo** que omitirlo en GEE fue deliberado |
| D25 | A | Series L8+L9 con cobertura 80 %: umbral aplicado sobre la cobertura *media* de la semana | Los CSV entregados ya están agregados por semana; el umbral por escena exige los exports mensuales de GEE | Provisional · re-exportar escenas/meses para filtrar por escena |
| D26 | A | El 80 % se mantiene como regla principal; 50 % y 0 % se tratan como ablación (no como sustituto), y la cobertura debe viajar como canal | El equipo omitió el filtro **a propósito** para tener menos nulos. Hallazgo: el ruido crece al bajar la cobertura (|ΔNDVI| mediana 0.012 a ≥ 80 % → 0.051 a ≤ 10 %; sesgo −0.02) y las obs < 50 % dan solo ~9 puntos más de cobertura | Propuesta · ver `06_adaptar_landsat8_9.md` |
| D27 | C | DEM de 15 m y capas de unidades: uso autorizado por Danilo (2026-11-02) con la condición de **compartirse solo dentro del equipo**; van en `data/raw/dem/` y `data/interim/unidades/` (fuera de git, con hash) y el repo de GitHub debe ser privado | Respeta el acuerdo; atribución formal pendiente | Tomada · actualizada por D35 |
| D28 | A | `objeto_id` de Zacapa = `Zacapa_` + `fid` (7 dígitos); el de Sololá = orden de fila de `unidades_fusion_01` | Las capas entregadas no traen `objeto_id`; ver `08_flujo_qgis_y_datos_base.md` | Zacapa y Sololá verificadas (Sololá confirmado por el equipo el 2026-11-08) |
| D29 | A | Digitalizar polígonos de 50 eventos CONRED por departamento (lista priorizada `eventos_a_digitalizar.csv`) para calibrar etiquetas y validar | Los puntos no delimitan el deslizamiento; ver `09_digitalizacion_poligonos.md` | Propuesta |
| D30 | A | Cierre en 3 días: objetos = unidades de ladera (sin segmentación MRS); resultado como prueba de concepto | No hay mosaico ni eCognition a tiempo; es la línea base “slope unit only” del artículo | Propuesta · confirmar con el equipo |
| D31 | A | SPI (A·tanβ) se usa como **ln(SPI)**; se agregan la media y el máximo por unidad | El SPI entregado va de 0.85 a 1.2e8 (cola extrema por los cauces); sin log, la PCA y el escalado quedan dominados por unos pocos valores | Tomada |
| D32 | A | 8 variables topográficas de entrada = pendiente, aspecto (sin y cos de la media circular), rugosidad, TPI, sombreado, TWI, ln(SPI); **sin radiación solar** | El artículo usa 8 (con radiación y aspecto en grados). Aquí se parte el aspecto en sin/cos y falta la radiación | Tomada · desviación documentada |
| D33 | A | Etiquetas: unidad positiva si hay ≥ 1 punto CONRED a ≤ 45 m (3 píxeles) de sus píxeles; variante de 0 m como sensibilidad | Los puntos tienen error de posición; 0 m da 109/100 positivos, 45 m da 161/155 | Propuesta · `07b_label_points_raster.py` |
| D34 | A | En pocos datos (~300 muestras) el LSTM-FCN se prueba con la configuración del artículo **y** con batch 32 / lr máx 1e-3 / 100 épocas | Con batch 512 hay un solo paso por época | Propuesta · notebook Colab |
| D35 | A | Repositorio **público** en GitHub (`sergiopalaciossp/GeoSense`, licencia MIT) **sin** DEM, unidades de ladera, rásteres TWI/SPI ni límites departamentales; esos archivos quedan bloqueados en `.gitignore` | El código QR del póster debe abrir un recurso público; se respeta D27 porque los archivos de uso exclusivo del equipo no se publican | Tomada (2026-11-22) |


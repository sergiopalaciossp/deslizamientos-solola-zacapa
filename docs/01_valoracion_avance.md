# Valoración del avance (2026-11-01)

Revisado: *Avance en GIS – fase 1*, *Ficha de procesamiento de series semanales* y los dos CSV (Sololá, Zacapa). Cifras de los CSV regeneradas con `make qc` (`reports/qc_series_weekly.md`).

> **Actualización (2026-11-01, tarde).** El equipo aportó el inventario CONRED y el script de GEE. P0-1 queda **parcialmente resuelto**: hay 338 puntos de movimientos en masa 2022-2025 (no polígonos; ver `06_inventario_conred.md`). El equipo decidió fusionar Landsat 8 + 9 para atacar los huecos (P1-3); ver `06_adaptar_landsat8_9.md`. El script de GEE entregado exporta escenas pero no calcula las series por polígono (ver `gee/README.md`).

> **Actualización (2026-11-02).** Llegó la primera entrega Landsat 8 + 9. La mejora es real pero menor a la aparente: sin dato baja de 77.5 % → **59.6 %** (Sololá) y de 81.0 % → **61.2 %** (Zacapa) *aplicando la regla del 80 %*; la entrega original (50 %) no la aplicó y contiene NDVI de hasta 1302. Detalle y tabla en `06_adaptar_landsat8_9.md`; decisiones D23–D25.

## Lo que está sólido
- **Pasos 1–8 del DEM siguen la Fig. 2 del artículo** (relleno, D8, acumulación, cuencas normal e invertido, poligonizar, unión, eliminar < 1 ha uniendo con el vecino de mayor borde común) y producen las **8 variables topográficas** del artículo.
- **Series semanales reproducibles.** Se reconstruyeron las 5,541,635 filas aplicando solo las reglas de la Ficha y coinciden (calidad, conteos, semanas vecinas, valores a ≤ 7e-8): `make verify`. Calendario de 209 semanas correcto; racha máxima interpolada = 3; separación máxima entre extremos = 28 días.
- **Delimitación.** Trabajar dos departamentos con DEM rectangular + entorno es razonable. Además encaja con el diseño del artículo: Zacapa (~269,000 ha) ≈ Sitio I de entrenamiento (264,214 ha) y Sololá (~106,000 ha) ≈ Sitio II de prueba (104,191 ha). *(Confirmar con las áreas reales de sus capas.)*

## Brechas, por prioridad

### P0 — bloquean replicar el resultado
1. **No hay inventario de deslizamientos (etiquetas).** Sin él no hay muestras positivas, entrenamiento ni evaluación. El inventario debe caer dentro de la ventana 2022–2025 de la serie.
   - Búsqueda rápida: existe un inventario poligonal del huracán Stan 2005 en la región del Lago de Atitlán (7,779 polígonos, fotos aéreas de 0.5 m; OSF DOI 10.17605/OSF.IO/A8KP3), **pero es de 2005**, anterior a Landsat 8 (2013): sirve para validar susceptibilidad/geomorfología, no para este modelo. El inventario SALaD de la NASA para el huracán Eta (nov 2020) cubre el occidente (lon −91.41 a −90.53, lat 15.35 a 15.72), **no** Sololá ni Zacapa, y es de 2020.
   - Opciones: (a) pedir registros de eventos 2022–2025 a CONRED/INSIVUMEH/MARN/municipalidades y **digitalizar polígonos** sobre imágenes de alta resolución; (b) mover la ventana de la serie a un evento documentado.
   - Expectativa realista: el artículo usó 15,110 positivos; aquí serán decenas o cientos. Hay que planificar aumento de datos o un modelo más pequeño.
2. **La segmentación aún no es la del artículo.** Hoy los objetos son solo unidades de ladera — la línea base "slope unit only" del artículo (44.5 % de deslizamientos detectables; 69.2 % si > 1 ha) frente a 77.9 % / 95.1 % de la fusión espectral + ladera. Falta segmentar la imagen (media del 30 % de píxeles con mayor BSI, 2022–2025) usando las unidades de ladera como frontera. El artículo usó eCognition (licencia); alternativa abierta: GRASS `i.segment` con `bounds=` = unidades de ladera. **Las series deberán recalcularse** sobre los nuevos segmentos; el export de GEE debe aceptar cualquier capa de polígonos.

### P1 — afectan la calidad del modelo
3. **77.5 % (Sololá) y 81.0 % (Zacapa) de polígono-semanas sin dato; ningún polígono tiene la serie completa** (máx. 139 y 125 de 209 semanas con dato). El artículo asume series completas 6 × 209 y no explica el relleno; un LSTM-FCN no admite NaN. Estacionalidad marcada: mayo–octubre (lluvias, cuando ocurren los deslizamientos) tiene 1–14 % de cobertura frente a hasta 70 % en enero (Sololá). Opciones, de menor a mayor esfuerzo: relleno final (hacia adelante/atrás o climatología) **más un canal de máscara**; **añadir Landsat 9** (`LANDSAT/LC09/C02/T1_L2`, misma estructura, disponible todo 2022–2025) que reduce el intervalo de 16 a 8 días; variante con HLS (Landsat + Sentinel-2 armonizados a 30 m).
4. **Posibles huecos de exportación.** Zacapa 2022 tiene 5.7 % de cobertura (2023–2025: 19–26 %) y ago–nov 2022 y sep–dic 2025 ≈ 0 %. Sololá 2025 baja a 15.5 %. Revisar en GEE el número de escenas por mes antes de dar las series por buenas.
5. **Valores fuera de rango.** NDVI fuera de [−1, 1]: 56 filas en Sololá y 71 en Zacapa (hasta ~9.8); BSI fuera de [−1, 1]: 1 y 5; reflectancia de B negativa en 3,135 y 1,270 filas. Pocos, pero distorsionan la normalización. Causa probable: NDVI/BSI por píxel con reflectancias cercanas a 0 (agua/sombra). Recomendación: calcular NDVI/BSI desde las medias zonales de bandas o recortar a [−1, 1], y **enmascarar agua** (Lago de Atitlán): en el artículo los ríos son la principal fuente de falsos positivos.

### P2 — fidelidad al artículo
6. **Radiación solar:** solo 1 de enero, cielo despejado. El artículo usa radiación de área acumulada. Promediar algunos días representativos (p. ej. 80, 172, 266, 355) y ejecutar fuera de la interfaz de QGIS.
7. **Umbral de acumulación 1000 celdas:** con DEM de 5 m (artículo) son 2.5 ha; con 15 m son 22.5 ha → cauces menos detallados. Equivalente físico ≈ 111 celdas. Hacer una prueba de sensibilidad y documentarla (tamaño medio actual ≈ 14 ha por unidad).
8. **Aspecto es circular:** el promedio aritmético de ángulos es incorrecto (350° y 10°). Usar media circular al calcular estadísticas zonales y enmascarar celdas planas.
9. **PCA solo con el sitio de entrenamiento** (Zacapa) y aplicada a Sololá, para evitar fuga de información.

### P3 — reproducibilidad
10. Flujo hecho en la interfaz de QGIS con rutas locales (`C:/Users/...`), acumulaciones de Zacapa guardadas en la carpeta de Sololá, mezcla de `.shp` y `.gpkg`. Convertir a scripts (`processing.run`) y a una estructura de carpetas fija.
11. Falta en el repositorio: capas finales (`unidades_fusion_01`), script de GEE y el script de Python original (aquí se reescribió y se verificó contra sus salidas).

## Nota estratégica para GeoSense
Este método mapea deslizamientos **ya ocurridos** con imágenes ópticas cada ~16 días y casi sin datos en la época de lluvias. Es un buen módulo SIG para inventario y vigilancia periódica; la alerta preventiva depende de la red IoT (lluvia, piezómetros, inclinómetros) del modelo de negocio.

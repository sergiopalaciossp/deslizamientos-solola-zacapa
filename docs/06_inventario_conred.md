# Inventario CONRED: qué es y cómo usarlo

**Fuente:** *Registros de incidentes CONRED* (CSV 2008-2025, ~50,000 registros). Procesado con `scripts/00_prepare_conred_inventory.py` → `data/processed/inventario/conred_movimientos_masa_2022_2025.csv` (solo id, fecha, municipio, tipo y coordenadas; se excluyen texto libre y nombres de quienes reportan). Resumen: `reports/inventario_conred.md`.

## Qué contiene (Sololá + Zacapa, 2022-2025)
- **338 movimientos en masa**: derrumbe 185, deslizamiento 135, flujo de lodo 12, caída de rocas 6. Sololá 200 · Zacapa 138. 334 con coordenadas válidas; **325 dentro de una caja razonable del departamento** (los otros nueve son errores de captura, p. ej. latitud 15.88° con municipio de Sololá).
- Decodificación de coordenadas: `-8.981.167` = −89.81167 (verificada contra las columnas en grados/min/seg: diferencia 0).
- **Estacionalidad:** junio–octubre concentra 301 de 338 (septiembre: 126). Es la época con **1–14 %** de cobertura óptica de Landsat. No es un impedimento (el modelo ve 4 años de serie y la cicatriz suele verse en la temporada seca siguiente) pero explica los huecos de datos en torno a los eventos.
- 63 de las 209 semanas tienen al menos un evento.

## Qué NO es
Son **puntos de incidentes reportados**, no polígonos de deslizamientos: no traen área ni forma. El artículo etiqueta con **polígonos** (positivo = segmento con > 50 % de solape; 15,110 positivos). Consecuencias:

1. **Etiqueta por punto:** objeto positivo = contiene ≥ 1 punto (`07_label_segments.py`). Es una etiqueta distinta a la del artículo: "hubo un incidente reportado aquí", no "este objeto está cubierto por un deslizamiento".
2. **Los negativos son ruidosos:** sin reporte ≠ sin deslizamiento. CONRED registra lo que afecta a personas, caminos o viviendas; el monte sin gente casi no aparece. Los modelos aprenderán en parte "cerca de caminos y poblados".
3. **Pocos positivos:** como máximo 138 (Zacapa) y 200 (Sololá), frente a 15,110. Esperar métricas muy inestables; reportar intervalos y no comparar número a número con la Tabla 1.
4. **Evaluación:** con ~1–3 % de positivos en el sitio de prueba, *accuracy* no sirve; usar precisión/recall de la clase positiva y PR-AUC.
5. **Error de ubicación:** un punto GPS de un técnico puede estar a decenas de metros del deslizamiento; `--buffer-m` en `07_label_segments.py` permite probar 50–100 m.

## Mejoras, por orden de utilidad
1. **Digitalizar polígonos de 50–100 eventos** (los de mayor tamaño) sobre imágenes de alta resolución. Sirve para calibrar la segmentación (IoU como en el artículo) y como conjunto de validación limpio.
2. Pedir a CONRED/INSIVUMEH/municipalidades los **informes de eventos grandes** (tormentas de sep 2022, jun 2024…) con área afectada.
3. Verificar las coordenadas con punto-en-polígono contra los **límites oficiales** (los límites están en GEE; falta el archivo en el repo).
4. Probar también el sentido inverso (entrenar en Sololá, probar en Zacapa) y reportar ambos.

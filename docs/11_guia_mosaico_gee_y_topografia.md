# Guía paso a paso: mosaico BSI/NDVI en Google Earth Engine (GEE) y topografía

**Para quién es:** alguien que nunca ha usado GEE ni conoce el repositorio. Si un paso no se entiende, está mal escrito: avísenme y lo reescribo.
**Qué se logra al terminar:** (1) dos imágenes “mosaico” (Sololá y Zacapa) para segmentar, (2) las 3 variables topográficas que faltan (TWI, SPI, radiación) listas para unirse a las otras 5 que ya calculé.
**Aviso honesto:** el script de GEE (`gee/02_mosaico_bsi_top30.js`, versión 2) **no se ha podido ejecutar todavía** (yo no tengo acceso a GEE). Revisé su sintaxis y su lógica contra el script 03 de ustedes, pero el primer Run puede dar algún error. En la sección A.6 están los errores más probables y qué hacer.

---

## 0. Primero: qué es cada archivo

### Lo que está en el repositorio (carpeta `landslide-fusion-guatemala`)
| Archivo | Qué es | ¿Lo van a usar en esta tarea? |
|---|---|---|
| `gee/01_inventario_y_export_escenas_L8.js` | Script **del equipo**, primera versión: exporta escenas Landsat 8 una por una. | No. Ya quedó atrás. |
| `gee/02_mosaico_bsi_top30.js` | **El script de esta guía.** Hace los 6 pasos del mosaico (colecciones → nubes → NDVI/BSI → top 30 % → promedio → exportar). | **Sí, es el principal.** |
| `gee/03_series_por_poligono_L8L9.js` | Script **del equipo**: calcula las series semanales por unidad de ladera con L8+L9. Ya se usó. | Solo como referencia (mi script copia sus fórmulas). |
| `docs/05_segmentacion_paso_a_paso.md` | Qué hacer **después** con el mosaico (segmentar). | Después. |
| `docs/08_flujo_qgis_y_datos_base.md` | Qué es cada capa de QGIS (`unidades_fusion_01`, DEM, límites…). | Para consultar. |
| `docs/10_plan_3_dias.md` | Qué falta y plan de 3 días. | Para consultar. |
| `scripts/14_topo_zonal.py` | Calcula pendiente, aspecto, rugosidad, TPI y sombreado desde el DEM y los promedia por unidad. **Ya lo corrí.** | No (lo corro yo). |
| `data/processed/topografia/topo_local_Solola.csv.gz`, `…_Zacapa.csv.gz` | Resultado de lo anterior: 1 fila por unidad, 5 variables topográficas. | Son el resultado; no se editan. |
| `data/processed/series_semanales/Series209_*_L8L9.csv.gz` | Series espectrales semanales (L8+L9, regla del 80 %). | No en esta tarea. |
| `qgis/Fase_1_GIS.qgz` | Proyecto QGIS limpio (sin datos): muestra qué capas existen y en qué orden se hicieron. | Solo para saber nombres de capas. |

### Lo que **NO** está en el repositorio (solo en sus computadoras / Drive del equipo, por acuerdo con Danilo)
| Archivo | Qué es |
|---|---|
| `DEM_SOLOLA.tif`, `DEM_ZACAPA.tif` | Modelo de elevación de 15 m, recortado al departamento. |
| `DEM_entorno_*.tif` | Lo mismo con un margen alrededor (para que las cuencas no se corten en el borde). |
| `Solola_unidades_fusion_01.shp`, `Zacapa_unidades_fusion_01.gpkg` | Las unidades de ladera finales (7,431 y 19,084). |
| `Solola_TWI.tif`, `Solola_SPI.tif`, `Zacapa_TWI.tif`, `Zacapa_SPI.tif` | Variables topográficas ya calculadas en QGIS; **las necesito** (sección B). |

### Lo que está en GEE (en la nube, proyecto `round-fold-465914-e6`)
- `solola_limite`, `zacapa_limite`: el contorno de cada departamento (lo usa el script para recortar).
- `solola_unidades_ladera_v1`, `zacapa_unidades_ladera_v1`: las unidades de ladera subidas a GEE (las usa el script 03, **no** el mosaico).

---

## 1. Antes de empezar: qué debe estar listo (marcar ✔)

- [ ] Una cuenta de Google **con acceso a GEE** (la misma con la que se corrió el script 03).
- [ ] Esa cuenta **puede ver los assets** `solola_limite` y `zacapa_limite`. Comprobación: en https://code.earthengine.google.com, pestaña **Assets** (panel izquierdo) → debe aparecer la lista de assets del proyecto `round-fold-465914-e6`. Si no aparece o dice “permiso denegado”, hay que pedir acceso a quien creó el proyecto.
- [ ] Espacio libre en el Google Drive de esa cuenta (cada mosaico pesa decenas de MB; poco, pero verifiquen que no esté lleno).
- [ ] QGIS instalado (lo necesitan para revisar el resultado).
- [ ] **Verificación 0 (5 min): el `objeto_id` de Sololá.** Es la duda pendiente de la capa de unidades. En el Code Editor, script nuevo, pegar y Run:
  ```js
  var o = ee.FeatureCollection('projects/round-fold-465914-e6/assets/solola_unidades_ladera_v1');
  print('Total de unidades', o.size());
  var dos = o.filter(ee.Filter.inList('objeto_id', ['Solola_0000000', 'Solola_0000002']))
    .map(function(f) {
      return ee.Feature(null, {objeto_id: f.get('objeto_id'), area_ha: f.geometry().area(1).divide(10000)});
    });
  print(dos);
  ```
  **Debe salir:** Total = **7431**; `Solola_0000000` ≈ **1.50 ha**; `Solola_0000002` ≈ **6.56 ha** (tolerancia ±0.5 %: GEE mide sobre el elipsoide, QGIS en plano). Si salen otros números, **no sigan etiquetando**: pásenme esa salida.

---

## A. Mosaico en GEE

### A.1 Qué hace el mosaico (en una frase por paso)
| Paso de su plan | Qué significa | Dónde está en el script |
|---|---|---|
| 1. Filtrar colecciones | Tomar **todas** las fotos Landsat 8 y 9 de 2022–2025 que cubren el departamento y que tienen menos de 30 % de nubes. | “1. COLECCIONES” |
| 2. Enmascarar nubes (CFMask) | Cada foto trae una banda de calidad (`QA_PIXEL`) donde un algoritmo ya marcó nube, sombra, nieve, cirros y relleno. Se **borran** esos píxeles (y los saturados, `QA_RADSAT`). | `preparar`: `limpio` |
| 3. Índices | NDVI = (NIR − R)/(NIR + R): vegetación. BSI = ((SWIR1 + R) − (NIR + B))/((SWIR1 + R) + (NIR + B)): suelo desnudo. | `preparar`: `ndvi`, `bsi` |
| 4. Top 30 % del BSI | Para **cada píxel** hay una “línea de tiempo” (p. ej. 150 valores de BSI). Se calcula el valor por encima del cual está el 30 % más alto (**percentil 70**) y se conservan solo esas fechas: los momentos en que ese lugar se vio más desnudo. | `umbral`, `superior` |
| 5. Promedio | Se promedian (R, G, B, NIR, NDVI, BSI) de esas fechas → **una sola imagen**. | `mosaico` |
| 6. Exportar | A Google Drive, 30 m, GeoTIFF. | `Export.image.toDrive` |

Cambios que hice respecto a la versión anterior (para que lo sepan): agrega Landsat 9; usa **las mismas fórmulas y la misma máscara que su script 03**; descarta píxeles con NDVI/BSI fuera de [−1, 1] (decisión D23); nombra las bandas `R,G,B,NIR,NDVI,BSI`; exporta los **dos** departamentos en una sola corrida; y exporta además un segundo archivo `_nobs` con **cuántas observaciones** entraron en cada píxel (sirve para comprobar el mosaico).

### A.2 Pasos
1. Abrir https://code.earthengine.google.com e iniciar sesión con la cuenta del equipo.
2. Panel izquierdo → pestaña **Scripts** → botón rojo **NEW** → **File** → nombre `mosaico_bsi_top30` → **OK**. (Queda un editor en blanco en el centro.)
3. Abrir `gee/02_mosaico_bsi_top30.js` (en GitHub: botón **Raw** o **Copy raw file**) → seleccionar **todo** → copiar → pegar en el editor.
4. **Revisar la sección PARÁMETROS** (arriba). No cambien nada si no saben por qué, salvo si quieren probar con un solo departamento: dejar `var DEPARTAMENTOS = ['Solola'];`.
5. Clic en **Save** (arriba del editor) y luego **Run**.
6. Esperar 1–3 minutos. Mirar la pestaña **Console** (panel derecho). Debe imprimir, por departamento: escenas usadas, escenas de Landsat 9, rango de observaciones por píxel y medias por banda. **Si sale en rojo un error, pasar a A.6.**
7. Mirar el mapa (centro-abajo): debe verse el mosaico en color natural del departamento.
8. Panel derecho → pestaña **Tasks**: aparecen **4 tareas** (Sololá, Sololá_nobs, Zacapa, Zacapa_nobs) con botón **RUN**. Para **cada una**: **RUN** → en la ventana dejar los valores → **RUN** de nuevo. Pasan a “running” (engranaje azul) y luego a “completed” (palomita). Tarda de 5 minutos a 1 hora según la cola.
9. Abrir Google Drive → carpeta **`Mosaico_BSItop30_L89`** → descargar los 4 `.tif` a una carpeta de su computadora (si la carpeta ya tiene archivos con el mismo nombre, Drive agrega “(1)”; borren los viejos).

### A.3 Qué verificar en GEE **antes** de exportar (Console y mapa)
| Qué mirar | Resultado sano | Si no, probable causa |
|---|---|---|
| “escenas usadas (L8 + L9)” | Del orden de **150–250** por departamento (L8 sola daba ~90–100 fechas) | < 60: el rango de fechas o el filtro de nubes está mal; revise `INICIO`, `FIN_EXCLUSIVO`, `MAX_NUBES`. |
| “de ellas Landsat 9” | Un número **grande** (aprox. mitad del total) | **0 → LC09 no se está incluyendo**: revisar que no se haya editado la línea de colecciones. |
| nº de observaciones válidas por píxel (min / media / máx) | **min** ≥ 5 en casi todo el territorio, **media** de unas 40–120 (muchas fechas se pierden por nubes) | media < 20: el departamento queda con muy pocas fechas (zona muy nublada); avisarme. |
| Medias por banda del mosaico | Todas las reflectancias entre 0 y 0.5. Referencia: en las series L8 por unidad, NDVI medio ≈ 0.70 (Sololá) / 0.61 (Zacapa) y BSI medio ≈ −0.16 / −0.08. **El top 30 % debe dar BSI más alto y NDVI algo más bajo que esas medias** (se eligen las fechas más desnudas). | Si el BSI del mosaico sale *más bajo* que esas medias, el orden del filtro está invertido; si NDVI o BSI quedan fuera de [−1, 1], error en las fórmulas. |
| Mapa, capa “mosaico RGB” | Sin agujeros negros grandes, sin “costuras” rectas, sin manchas blancas de nube | Costuras/rectángulos: dos pasadas con condiciones muy distintas; avisarme y vemos. |
| Mapa, capa “nº observaciones” (activarla en **Layers**) | Colores cálidos (rojo→verde) sin bloques cuadrados de valores muy bajos | Bloques cuadrados pobres = una pasada Landsat con pocas escenas. |
| Lago de Atitlán (en Sololá) | Oscuro/azulado; el BSI del agua no es “suelo desnudo” (se enmascarará aguas después) | — |

### A.4 Qué verificar en los archivos descargados (en QGIS)
1. QGIS → menú **Capa** → **Añadir capa** → **Añadir capa ráster…** → elegir `Mosaico_BSItop30_Solola.tif` → **Añadir**.
2. Doble clic en la capa → pestaña **Información**:
   - **CRS:** `EPSG:32616 – WGS 84 / UTM zone 16N` (así lo exporta el script; coincide con lo que usó el equipo antes).
   - **Tamaño del píxel:** `30, −30`.
   - **Bandas:** **6**, con nombres `R, G, B, NIR, NDVI, BSI` (en este orden).
   - **Sin datos (NoData):** `-9999`.
   - **Dimensiones:** Sololá ≈ 1,500–1,700 columnas × 1,300–1,500 filas; Zacapa ≈ 2,600–2,800 × 2,000–2,200 (aprox.; ±10 % es normal).
3. Pestaña **Simbología** → Tipo de renderizado **Color de banda múltiple** → Rojo = banda 1, Verde = banda 2, Azul = banda 3 → Min/Max `0.02` y `0.30` → **Aplicar**. Debe parecerse al mapa de GEE.
4. **Valores:** menú **Procesamiento → Caja de herramientas → “Estadísticas de capa ráster”** (una banda a la vez; probar con la banda 5 NDVI y 6 BSI): mínimo y máximo dentro de **[−1, 1]**, y ningún valor `−9999` contado como dato.
5. **Cobertura:** cargar encima `Solola_unidades_fusion_01.shp` (**Capa → Añadir capa vectorial**). QGIS reproyecta al vuelo; el mosaico debe **cubrir todas las unidades**. Zonas sin color dentro de las unidades = píxeles sin dato: cuenten aproximadamente qué fracción es (debe ser **< 2 %**).
6. Abrir `…_nobs.tif`: banda 1 = nº de observaciones válidas, banda 2 = nº dentro del top 30 % (debe ser ≈ 30 % de la banda 1). Un mínimo de 0 dentro de unidades = hueco.

### A.5 Qué entregarme
Los **4 `.tif`** (zip o enlace de Drive del equipo; no al repositorio) y una captura de pantalla de la Console. Con eso yo hago el control de calidad numérico.

### A.6 Errores probables y qué hacer
| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| `Collection.loadTable: Collection asset 'projects/…solola_limite' not found` | La cuenta no ve el asset. | Pedir permiso de lectura al dueño del proyecto o subir el límite como asset propio (`Limites_solola.shp` está en `data/external/limites/`; GEE: **Assets → NEW → Shape files**). |
| `User memory limit exceeded` / `Computation timed out` | El cálculo del percentil es pesado. | Probar primero con un solo departamento (`['Solola']`). Si persiste, bajar `MAX_NUBES` a 20 y avisarme (partimos el departamento en 4 bloques). |
| `Image.select: Band pattern 'QA_PIXEL' did not match` | Se coló otra colección. | Verificar que las dos colecciones sean `LANDSAT/LC08/C02/T1_L2` y `LANDSAT/LC09/C02/T1_L2` (**Collection 2, Tier 1, Level 2**). |
| `Export.image.toDrive: Invalid CRS` | Texto del CRS mal pegado. | Debe ser exactamente `'EPSG:32616'`. |
| Tarea “failed” en Tasks | Ver el mensaje al pasar el cursor. | Copiar el mensaje y enviármelo. |
| El script corre pero el mapa sale vacío | Fechas o nubes dejan 0 escenas. | Ver “escenas usadas” en la Console. |

Regla para no perderse: **si algo falla 2 veces, no lo sigan intentando; mándenme el mensaje exacto.**

---

## B. Topografía

### B.0 Actualización 2026-11-05
**Recibidos y verificados:** TWI, SPI y pendiente de ambos departamentos. Están en la misma malla que el DEM con entorno (misma esquina y tamaño); mi pendiente de Horn coincide con la de QGIS en **todos** los píxeles (diferencia 0.0000°, correlación 1.000000), lo que valida también el resto de mis cálculos locales. TWI en 1.4–24 (sano). SPI va de 0.85 a 1.2e8 → se usa **ln(SPI)** (D31). Falta solo la radiación (opcional, B.4).

### B.1 Estado
Las 8 variables del artículo y dónde están:

| Variable | Estado |
|---|---|
| Pendiente, aspecto (media circular), rugosidad, TPI, sombreado | ✅ **Listas**: las calculé del DEM y las promedié por unidad (`data/processed/topografia/`). |
| TWI (índice topográfico de humedad) | ❌ Falta. Ya existe en QGIS (`Solola_TWI.tif`, `Zacapa_TWI.tif`). |
| SPI (índice de poder de la corriente) | ❌ Falta. Ya existe en QGIS (`Solola_SPI.tif`, `Zacapa_SPI.tif`). |
| Radiación solar | ❌ No existe. Opcional (ver B.4). |

### B.2 Qué hacer con TWI y SPI (no hay que recalcular nada)
1. En la computadora donde está la carpeta de trabajo de QGIS (la que contiene las subcarpetas `Solola` y `Zacapa`), abrir **`Solola/`** y **`Zacapa/`**.
2. Copiar estos archivos (los `.tif` son la capa; ignoren los `.aux.xml` salvo que quieran copiarlos también):
   - **Imprescindibles:** `Solola_TWI.tif`, `Solola_SPI.tif`, `Zacapa_TWI.tif`, `Zacapa_SPI.tif`.
   - **Para verificar mis cálculos (muy recomendable):** `Solola_pendiente_grados.tif`, `Zacapa_pendiente_grados.tif`.
   - **Opcional:** `*_aspecto_grados.tif`, `*_rugosidad.tif`, `*_TPI.tif`, `*_sombreado.tif`.
3. Subirlos a la carpeta compartida del equipo (**no** a GitHub). Pueden pesar ~100 MB cada uno; compriman en zip.

### B.3 Qué verificar de esos rásteres antes de enviarlos
Doble clic en la capa en QGIS → **Información**:
- **CRS** igual al de las unidades (GTM) y **píxel 15 m**.
- **TWI:** valores típicos entre ~**2 y 25** (sin infinitos). **SPI:** valores ≥ 0; si es `ln(1+A·tanβ)`, entre ~**0 y 15**. Anoten la fórmula/herramienta que usaron (QGIS → **Procesamiento → Historial** muestra el comando exacto; **cópienlo a un `.txt`**: así queda reproducible).
- Ningún valor `NaN`, `inf` o `3.4e38` dentro de los departamentos (si los hay, avisen cuántos).
- Abrir `*_pendiente_grados.tif`: valores 0–70°. Yo la compararé con la mía: deben diferir menos de ~0.01° (misma fórmula de Horn).

### B.4 Radiación solar (opcional — no gasten más de 2 horas)
El artículo usa radiación acumulada. Si no se logra, se continúa con **7 variables** (la PCA absorbe la diferencia) y se documenta como desviación (queda en `docs/03_decisiones.md`).
Si quieren intentarlo: QGIS → **Procesamiento → Caja de herramientas** → buscar **`r.sun.daily`** (proveedor GRASS, el mismo que usaron para el relleno del DEM). Entradas: `elevation` = `DEM_entorno_*` (rellenado), `aspect` = `*_aspecto_GRASS.tif` (la convención de GRASS: grados antihorarios desde el este), `slope` = `*_pendiente_grados.tif`; días: una corrida por cada día representativo (80, 172, 266 y 355) y **promedio** de las cuatro salidas de radiación global. *No pude probar esto en QGIS: si la herramienta rechaza algún parámetro, no insistan, mándenme el mensaje.* Verificación: valores positivos, mayores en laderas orientadas al sur que al norte.

### B.5 Qué entregarme
`*_TWI.tif`, `*_SPI.tif`, `*_pendiente_grados.tif` (y radiación si la hicieron), más el `.txt` con el comando/historial de cada herramienta.

---

## C. Qué pasa después (para que sepan a dónde va esto)
1. Con los mosaicos → **segmentación** (`docs/05_segmentacion_paso_a_paso.md`). *Con solo 3 días probablemente no da tiempo; ver `docs/10_plan_3_dias.md`: la alternativa es usar las unidades de ladera como objetos, y el mosaico queda para la siguiente etapa.*
2. Con TWI/SPI → yo completo las 8 variables por unidad, corro la PCA (> 90 % de varianza), construyo el dataset 7×209 y las etiquetas, y entrenamos.

## D. Checklist final de entrega
- [ ] Verificación 0: salida de `Solola_0000000` y `Solola_0000002` (captura).
- [ ] Console del mosaico (captura) + 4 `.tif`.
- [ ] TWI y SPI de ambos departamentos + pendiente de ambos.
- [ ] Historial/comando de QGIS de TWI y SPI (`.txt`).
- [ ] (Opcional) radiación.

## Glosario mínimo
- **Landsat 8 / 9:** satélites idénticos; cada uno pasa cada 16 días por el mismo lugar, juntos cada 8.
- **Reflectancia de superficie (SR):** cuánta luz refleja el terreno por banda (valores 0–1).
- **CFMask / `QA_PIXEL`:** algoritmo y banda que marcan, píxel a píxel, nubes, sombras, nieve y relleno.
- **Percentil 70:** el valor que supera el 70 % de las observaciones; “por encima” = el 30 % superior.
- **Mosaico / compuesto:** una imagen única construida a partir de muchas fechas.
- **NoData (−9999):** “aquí no hay valor”; no es un número real.
- **CRS:** sistema de coordenadas (GTM para DEM y unidades; UTM 16N para lo que sale de GEE).
- **TWI / SPI / TPI:** índices del terreno: acumulación de humedad / fuerza erosiva del agua / si un punto está más alto o más bajo que sus vecinos.

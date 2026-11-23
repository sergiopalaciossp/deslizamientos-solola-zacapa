# Flujo en QGIS reconstruido y datos base (2026-11-02)

Reconstruido a partir de `qgis/Fase_1_GIS.qgz` (capas y orden), `qgis/Fill_4_DEM.batch` y el PDF *Avance en GIS – fase 1*. El proyecto QGIS **solo guarda las capas, no el historial de procesos**: los parámetros de cada herramienta no están, salvo los del lote de relleno.

## Qué es `unidades_fusion_01`
Es la **capa final de unidades de ladera** (Paso 7 del avance = “eliminar polígonos < 1 ha uniéndolos con el vecino de mayor borde común”, igual que en la Fig. 2 del artículo). “fusion” = fusión de fragmentos pequeños con su vecino; “01” = primera versión. Es la capa que define `objeto_id` en las series semanales (Sololá 7,431; Zacapa 19,084). **Es la capa que falta en el repo** (en `Fase_1_GIS.qgz` solo está referenciada: `Solola/Solola_unidades_fusion_01.shp`, `Zacapa/Zacapa_unidades_fusion_01.gpkg`) y la necesito para: (a) verificar que los `objeto_id` de las series coinciden, (b) calcular estadísticas topográficas por objeto, (c) usarla como frontera de la segmentación (`docs/05_*`).

## Cadena de capas (orden de producción)
| # | Capa | Qué es |
|---|---|---|
| 1 | `DEM_<Depto>`, `DEM_entorno_<depto>` | DEM de 15 m recortado al departamento y con entorno (~1.3–2 km) |
| 2 | `<Depto>_normal_fill` / `_invertido_fill` | Relleno de depresiones (GRASS `r.fill.dir`, ver `Fill_4_DEM.batch`) del DEM normal y del DEM invertido |
| 3 | `<Depto>_normal_cuencas_poligonos`, `_invertido_cuencas_poligonos` | Cuencas por D8 (umbral de acumulación 1000 celdas), vectorizadas |
| 4 | `<Depto>_unidades_union` | Cruce/unión de ambas delimitaciones |
| 5 | `<Depto>_unidades_recortadas` | Recorte al límite departamental |
| 6 | `<Depto>_unidades_simples` | Multipartes → polígonos individuales |
| 7 | **`<Depto>_unidades_fusion_01`** | Fusión de < 1 ha (Sololá: 5 fragmentos residuales excluidos, 1,125 m²; Zacapa: ninguno) |
| 8 | `_pendiente_grados`, `_aspecto_grados`/`_aspecto_GRASS`, `_sombreado`, `_rugosidad`, `_TPI`, `_TWI`, `_SPI` | 7 de las 8 variables topográficas (falta radiación solar) |

## Lote de relleno (`qgis/Fill_4_DEM.batch`)
Cuatro corridas de `grass:r.fill.dir` (formato `grass`, sin `-f`): normal e invertido × Sololá y Zacapa; salidas `*_fill`, `*_dir_fill` (dirección) y `*_problemas`. Se sustituyó la ruta local por `<RUTA_BASE>`.

## DEM (Sololá y Zacapa recibidos)
Danilo autorizó el uso del DEM (2026-11-02). **Condición del equipo: solo se comparte dentro del equipo** → los `.tif` y las capas de unidades quedan fuera de git (`data/raw/dem/`, `data/interim/unidades/`); el repositorio de GitHub debe ser **privado** o, si se hace público, sin esos archivos. Falta la atribución/cita formal de la fuente del DEM.

| Archivo | Tamaño (px) | Resolución | Esquina NW (X, Y m) | Tipo / nodata | Válido | SHA-256 |
|---|---|---|---|---|---|---|
| `DEM_SOLOLA.tif` | 3123 × 2766 | 15 m | 391 560, 1 647 315 | Int16 / −32768 | 52.65 % | `5a8c4876…361e` |
| `DEM_entorno_solola.tif` | 3313 × 2987 | 15 m | 390 307, 1 648 652 | Int16 / −32768 | 94.34 % | `24b54b71…5b54` |
| `DEM_ZACAPA.tif` | 5356 × 4118 | 15 m | 564 495, 1 691 985 | Int16 / −32768 | 53.90 % | `586aa8fe…2e` |
| `DEM_entorno_zacapa.tif` | 5679 × 4354 | 15 m | 561 787, 1 694 162 | Int16 / −32768 | 96.27 % | `2082a3b0…4768` |
| `DEM_Zacapa_entorno_invertido_15m.tif` | 5679 × 4354 | 15 m | 561 787, 1 694 162 | Float32 / 3.4e38 | 96.27 % | `f793b6b9…5909` |

CRS: transversal de Mercator **GTM** (meridiano −90.5°, k = 0.9998, FE 500 000, WGS84), definido por el usuario (sin código EPSG propio; al abrirlo en otro software conviene usar el .prj). Alturas Sololá 648–3532 m (DEM) y 249–3523 m (entorno); Zacapa 81–2869 m (DEM) y 0–2950 m (entorno; el 0 sugiere píxeles de relleno en el borde, revisar). El DEM invertido es el entorno con signo cambiado (−2950…0). Hashes completos en `data/dem_sha256.txt`. Los `.tif` están en `data/raw/dem/` (**fuera de git**; ver `data/README.md`).

## Límites
`data/external/limites/`: `Limites_solola.*` (1 polígono; bbox 391 570–438 401, 1 605 838–1 647 311) y `Limites_departamentos_GT.*` (22 departamentos con atributos `DEPARTAMEN`, `COUNT`, `Incendios`; **incluye Zacapa**, así que no hace falta pedir el límite de Zacapa). Ambos en GTM. **Fuente:** carpeta `Shape_WGS84` (capa `departamentos`) compartida por Danilo (en el proyecto QGIS: `../CICLO 5/GIS/Shape_WGS84/Shape_WGS84/departamentos.shp`). Citar el productor original de la capa antes de publicar.
Los `.qmd` no se incluyeron (solo apuntan a una ruta de red institucional).

## Unidades de ladera recibidas (`unidades_fusion_01`) — control de calidad
`scripts/12_inspect_units.py` (sin GDAL) sobre las capas entregadas el 2026-11-02:

| | Sololá (`.shp`) | Zacapa (`.gpkg`) |
|---|---|---|
| Entidades | **7,431** ✔ (= serie) | **19,084** ✔ (= serie) |
| Área total · mediana · máx. | 103,818 ha · 11.1 ha · 126.8 ha | 269,789 ha · 11.6 ha · 117.4 ha |
| Menores a 1 ha | 0 ✔ | 0 ✔ |
| Multiparte | 0 | 0 |
| CRS | GTM (el `.shp` no traía `.prj`; el bbox coincide con `Limites_solola`, se agregó su `.prj`) | CRS “unnamed” (GTM definido por el usuario) |
| Campos | `fid, DN, fid_2, DN_2, area_ha` | `fid, DN, fid_2, DN_2, area_ha` |

Las capas **no traen el campo `objeto_id`** que usan las series y los *assets* de GEE (`*_unidades_ladera_v1`):
- **Zacapa:** `objeto_id = "Zacapa_" + fid con 7 dígitos` → **19,084 de 19,084 coinciden** con la serie (`data/processed/unidades/Zacapa_objeto_id.csv`).
- **Sololá (verificado 2026-11-08):** la serie usa `Solola_0000000…0007430` (0…7430 consecutivo) y el `fid` de la capa va de 2 a 22 544; el equipo confirmó que el id corresponde al orden de fila de `unidades_fusion_01` (tabla `data/processed/unidades/Solola_objeto_id.csv`, `id_verificado = True`). Comprobación usada: `Solola_0000000` = 1.5037 ha y `Solola_0000002` = 6.5590 ha.
- En ambos, `DN`/`fid_2`/`DN_2` son restos de la poligonización/uniones y no identifican nada: no usarlos como id. Las capas intermedias (`cuencas`, `union`, `recortadas`, `simples`) se recibieron pero no se copiaron al repo (son derivables y pesadas).

## Parámetros del flujo (confirmados por el equipo el 2026-11-05)
| Herramienta (QGIS) | Configuración | Comentario |
|---|---|---|
| Relleno `grass:r.fill.dir` | DEM normal e invertido, ambos departamentos; formato de dirección GRASS | Coincide con `qgis/Fill_4_DEM.batch` |
| `grass:r.watershed` | Entrada: DEM rellenado; **D8 (flujo único, bandera `-s`)**; umbral **1,000 celdas** | A 15 m = 22.5 ha de cuenca exterior mínima. **El artículo usó 1,000 celdas con DEM de 5 m (= 2.5 ha)**: mismo número de celdas, otra superficie física (ver D07/D30 y `01_valoracion_avance.md`, P2-7) |
| Poligonizar (`gdal:polygonize`) | Cuencas ráster, banda 1, campo `DN`, **sin** conectividad de 8 vecinos (= 4) | Explica los campos `DN`/`fid_2`/`DN_2` de las capas |
| Unión | Cuencas normales + cuencas invertidas, por departamento | Igual que el artículo |
| Recortar | Límite del departamento (Sololá o Zacapa) | |
| Multipartes → partes simples | Un polígono por componente | `unidades_simples` (Sololá: 22,544) |
| Cálculo de área | Campo `area_ha` = `area($geometry) / 10000`, coordenadas en metros | Es **área plana en GTM** (no elipsoidal). Verificado: coincide con la geometría a 3e-5 ha |
| Selección y eliminación | Selección `"area_ha" < 1`; *Eliminar polígonos seleccionados* fusionando con el vecino de **borde común más largo** | Igual que el artículo (Fig. 2) |
| Comprobación final | Recalcular `area_ha` y re-seleccionar < 1 ha | Verificado aquí: mínimo 1.012 ha, ninguna < 1 ha |

*(El mensaje del equipo llegó cortado en el segundo “detalle importante”, sobre el umbral; pendiente el resto del texto. Las imágenes mencionadas no llegaron.)*

## `objeto_id` de Sololá: dónde buscar
El script `gee/03_series_por_poligono_L8L9.js` **solo lee** la propiedad `objeto_id` del *asset* (`f.get('objeto_id')`); no dice cómo se creó. Dónde puede estar escrito:
1. **El propio *asset* en GEE:** pestaña **Assets** → clic en `solola_unidades_ladera_v1` → pestaña **Table** (ver las propiedades de cada polígono) y, junto al nombre, **Details** → *Source*/fecha de creación. Comparar con la verificación 0 de `11_guia_*`.
2. **El archivo que se subió a GEE** (shapefile/GeoPackage, p. ej. `Solola_unidades_ladera_v1.*`): abrir su tabla de atributos en QGIS; el campo `objeto_id` se habrá creado con la **calculadora de campos** (expresión del estilo `'Solola_' || lpad(@row_number - 1, 7, '0')` o `$id`). En QGIS: clic derecho en la capa → *Propiedades → Fuente/Campos*; y en *Procesamiento → Historial*.
3. **El historial de procesamiento** (*Procesamiento → Historial*) o un script de Python usado para subir el *asset*.
La salida más rápida es la verificación empírica (áreas de `Solola_0000000` y `Solola_0000002`) o enviarme esa capa.

## Lo que sigue faltando
1. Verificación del id de Sololá (arriba).
2. Resto del texto sobre el umbral de `r.watershed`.
3. Radiación solar acumulada (opcional).
4. Polígonos de eventos digitalizados (`docs/09_digitalizacion_poligonos.md`).
5. Atribución formal del DEM y de `Shape_WGS84`.

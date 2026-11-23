// =====================================================================================
// MOSAICO DE REFERENCIA PARA LA SEGMENTACIÓN  (Wen & Teo 2025, §2.2)
// Landsat 8 + Landsat 9 · 2022-2025 · promedio del 30 % de observaciones con MAYOR BSI, por píxel.
// Salida (por departamento): GeoTIFF de 6 bandas R, G, B, NIR, NDVI, BSI a 30 m
//                            + GeoTIFF de 1 banda con el número de observaciones usadas (diagnóstico).
//
// CÓMO USARLO (guía completa: docs/11_guia_mosaico_gee_y_topografia.md)
//   1. Pegar TODO este archivo en un script nuevo de https://code.earthengine.google.com
//   2. Run. Revisar la consola (Console) y el mapa.
//   3. Pestaña "Tasks" (arriba a la derecha) -> botón RUN de cada tarea -> RUN.
//
// ESTADO: v2 (2026-11-05). Escrito sin acceso a GEE: NO se había ejecutado. La máscara y las fórmulas
// son las mismas que las del script 03 del equipo (series por polígono), para que mosaico y series coincidan.
// =====================================================================================

// ---------- PARÁMETROS (lo único que normalmente se toca) ----------
var DEPARTAMENTOS = ['Solola', 'Zacapa'];              // se exportan los dos; quitar uno si se quiere probar con uno solo
var LIMITES = {
  Solola: 'projects/round-fold-465914-e6/assets/solola_limite',
  Zacapa: 'projects/round-fold-465914-e6/assets/zacapa_limite'
};
var INICIO = '2022-01-01';
var FIN_EXCLUSIVO = '2026-01-01';                      // exclusivo: llega hasta el 31-dic-2025
var MAX_NUBES = 30;                                    // % de nubes de la ESCENA (igual que el script 03)
var PERCENTIL = 70;                                    // top 30 % = valores >= percentil 70
var CARPETA_DRIVE = 'Mosaico_BSItop30_L89';
var CRS_SALIDA = 'EPSG:32616';                         // el mismo que usó el equipo en sus exportaciones
var TRANSFORMACION = [30, 0, 0, 0, -30, 0];           // píxel de 30 m alineado a múltiplos de 30 m
var NODATA = -9999;

// ---------- 1. COLECCIONES: Landsat 8 (LC08) + Landsat 9 (LC09), Colección 2 Nivel 2 ----------
var catalogo = ee.ImageCollection('LANDSAT/LC08/C02/T1_L2')
  .merge(ee.ImageCollection('LANDSAT/LC09/C02/T1_L2'))
  .filterDate(INICIO, FIN_EXCLUSIVO)
  .filter(ee.Filter.lt('CLOUD_COVER', MAX_NUBES));

// ---------- 2 y 3. MÁSCARA DE NUBES (CFMask) + REFLECTANCIA + NDVI + BSI, imagen por imagen ----------
// QA_PIXEL bits 0-5 = relleno, nube dilatada, cirro, nube, sombra de nube, nieve  -> bitwiseAnd(63) debe ser 0
// QA_RADSAT = saturación radiométrica -> debe ser 0
function preparar(img) {
  var limpio = img.select('QA_PIXEL').bitwiseAnd(63).eq(0).and(img.select('QA_RADSAT').eq(0));
  var sr = img.select(['SR_B4', 'SR_B3', 'SR_B2', 'SR_B5', 'SR_B6', 'SR_B7'],
                      ['R', 'G', 'B', 'NIR', 'SWIR1', 'SWIR2'])
    .multiply(0.0000275).add(-0.2).toFloat().updateMask(limpio);       // factores de escala de la Colección 2
  var r = sr.select('R'), b = sr.select('B'), nir = sr.select('NIR'), swir = sr.select('SWIR1');
  var denNDVI = nir.add(r), denBSI = swir.add(r).add(nir).add(b);
  var ndvi = nir.subtract(r).divide(denNDVI).updateMask(denNDVI.abs().gt(1e-6)).rename('NDVI');
  var bsi = swir.add(r).subtract(nir.add(b)).divide(denBSI).updateMask(denBSI.abs().gt(1e-6)).rename('BSI');
  var out = sr.select(['R', 'G', 'B', 'NIR']).addBands(ndvi).addBands(bsi);
  // Fuera de rango físico [-1, 1] (denominadores ~0): se descartan. Decisión D23 del repositorio.
  out = out.updateMask(ndvi.abs().lte(1).and(bsi.abs().lte(1)));
  // Un píxel solo cuenta si las 6 bandas son válidas (misma regla que el script 03)
  out = out.updateMask(out.mask().reduce(ee.Reducer.min()));
  return ee.Image(out.toFloat().copyProperties(img, ['system:time_start', 'SPACECRAFT_ID']));
}

DEPARTAMENTOS.forEach(function(dep, k) {
  var limite = ee.FeatureCollection(LIMITES[dep]);
  var region = limite.geometry();
  var escenas = catalogo.filterBounds(region);
  var coleccion = escenas.map(preparar);

  print(dep + ': escenas usadas (L8 + L9)', escenas.size());
  print(dep + ': de ellas Landsat 9', escenas.filter(ee.Filter.eq('SPACECRAFT_ID', 'LANDSAT_9')).size());

  // ---------- 4. FILTRO DE SUELO DESNUDO: top 30 % del BSI en el tiempo, píxel por píxel ----------
  var umbral = coleccion.select('BSI').reduce(ee.Reducer.percentile([PERCENTIL])).rename('umbral');
  var superior = coleccion.map(function(img) {
    return img.updateMask(img.select('BSI').gte(umbral));
  });

  // ---------- 5. REDUCCIÓN A MOSAICO: promedio de ese 30 % ----------
  var mosaico = superior.mean().select(['R', 'G', 'B', 'NIR', 'NDVI', 'BSI']).clip(region);
  var nObs = coleccion.select('BSI').count().rename('n_obs_validas').clip(region);        // diagnóstico
  var nTop = superior.select('BSI').count().rename('n_obs_top30').clip(region);

  if (k === 0) Map.centerObject(limite, 10);
  Map.addLayer(mosaico, {bands: ['R', 'G', 'B'], min: 0.02, max: 0.30}, dep + ' · mosaico RGB (BSI top 30 %)', k === 0);
  Map.addLayer(mosaico.select('BSI'), {min: -0.3, max: 0.3, palette: ['2c7bb6', 'ffffbf', 'd7191c']}, dep + ' · BSI', false);
  Map.addLayer(mosaico.select('NDVI'), {min: 0, max: 0.9, palette: ['a50026', 'ffffbf', '1a9850']}, dep + ' · NDVI', false);
  Map.addLayer(nObs, {min: 0, max: 150, palette: ['000000', 'ff0000', 'ffff00', '00ff00']}, dep + ' · nº observaciones válidas', false);

  // Estadísticas de control en consola (calculadas a 300 m para que sean rápidas)
  print(dep + ': nº de observaciones válidas por píxel (mín / media / máx)',
    nObs.reduceRegion({reducer: ee.Reducer.minMax().combine(ee.Reducer.mean(), '', true),
                       geometry: region, scale: 300, maxPixels: 1e9, bestEffort: true}));
  print(dep + ': mosaico, media por banda',
    mosaico.reduceRegion({reducer: ee.Reducer.mean(), geometry: region, scale: 300, maxPixels: 1e9, bestEffort: true}));

  // ---------- 6. EXPORTACIÓN a Google Drive, 30 m ----------
  Export.image.toDrive({
    image: mosaico.unmask({value: NODATA, sameFootprint: false}),
    description: 'Mosaico_BSItop30_' + dep,
    folder: CARPETA_DRIVE,
    fileNamePrefix: 'Mosaico_BSItop30_' + dep,
    region: region, crs: CRS_SALIDA, crsTransform: TRANSFORMACION,
    maxPixels: 1e10, fileFormat: 'GeoTIFF', formatOptions: {noData: NODATA}
  });
  Export.image.toDrive({
    image: nObs.addBands(nTop).toFloat().unmask({value: NODATA, sameFootprint: false}),
    description: 'Mosaico_BSItop30_' + dep + '_nobs',
    folder: CARPETA_DRIVE,
    fileNamePrefix: 'Mosaico_BSItop30_' + dep + '_nobs',
    region: region, crs: CRS_SALIDA, crsTransform: TRANSFORMACION,
    maxPixels: 1e10, fileFormat: 'GeoTIFF', formatOptions: {noData: NODATA}
  });
});

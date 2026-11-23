// AUTOMATICALLY GENERATED: location from saved link.
Map.setCenter(264.8, 34.8, 4)

// Limites cargados desde el proyecto de QGIS.
var solola = ee.FeatureCollection('projects/round-fold-465914-e6/assets/solola_limite');
var zacapa = ee.FeatureCollection('projects/round-fold-465914-e6/assets/zacapa_limite');

var INICIO = '2022-01-01';
var FIN_EXCLUSIVO = '2026-01-01';
var MAX_NUBES = 30;
var CARPETA_DRIVE = 'Feria_Landsat8_2022_2025';


var CREAR_TAREAS_IMAGENES = true;
var EXPORTAR_DEPARTAMENTO = 'Solola';
var DESDE = 0;
var CANTIDAD = 1;


var CRS_SALIDA = 'EPSG:32616';
var TRANSFORMACION = [30, 0, 0, 0, -30, 0];

var sitios = [
  {nombre: 'Solola', limite: solola},
  {nombre: 'Zacapa', limite: zacapa}
];

function reflectancia(image) {
  return image.select(
    ['SR_B2', 'SR_B3', 'SR_B4', 'SR_B5', 'SR_B6', 'SR_B7'],
    ['Azul', 'Verde', 'Rojo', 'NIR', 'SWIR1', 'SWIR2']
  ).multiply(0.0000275).add(-0.2).toFloat();
}

function preparar(image) {
  var mascara = image.select('QA_PIXEL').bitwiseAnd(31).eq(0);
  mascara = mascara.and(image.select('QA_PIXEL').bitwiseAnd(1 << 5).eq(0));
  mascara = mascara.and(image.select('QA_RADSAT').eq(0));
  return ee.Image(reflectancia(image).updateMask(mascara)
    .copyProperties(image, ['system:time_start', 'LANDSAT_PRODUCT_ID',
      'CLOUD_COVER', 'WRS_PATH', 'WRS_ROW']));
}

var catalogo = ee.ImageCollection('LANDSAT/LC08/C02/T1_L2')
  .filterDate(INICIO, FIN_EXCLUSIVO);
var inventarios = [];
var colecciones = {};
var visualizacion = {bands: ['Rojo', 'Verde', 'Azul'], min: 0, max: 0.3};

sitios.forEach(function(sitio) {
  var region = sitio.limite.geometry();
  var todas = catalogo.filterBounds(region);
  var candidatas = todas
    .filter(ee.Filter.gte('CLOUD_COVER', 0))
    .filter(ee.Filter.lt('CLOUD_COVER', MAX_NUBES))
    .sort('system:time_start');
  colecciones[sitio.nombre] = candidatas;

  print(sitio.nombre + ': escenas antes del filtro de nubosidad', todas.size());
  print(sitio.nombre + ': escenas con CLOUD_COVER < 30', candidatas.size());
  var conteos = ee.FeatureCollection(ee.List.sequence(2022, 2025).map(function(y) {
    var inicio = ee.Date.fromYMD(ee.Number(y), 1, 1);
    return ee.Feature(null, {
      departamento: sitio.nombre,
      anio: y,
      escenas: candidatas.filterDate(inicio, inicio.advance(1, 'year')).size()
    });
  }));
  print(sitio.nombre + ': conteos por anio', conteos);

  var lista = candidatas.toList(candidatas.size());
  var inventario = ee.FeatureCollection(lista.map(function(item) {
    var img = ee.Image(item);
    return ee.Feature(null, {
      departamento: sitio.nombre,
      imagen_gee: img.id(),
      producto: img.get('LANDSAT_PRODUCT_ID'),
      fecha: img.date().format('YYYY-MM-dd'),
      nubes_escena_pct: img.get('CLOUD_COVER'),
      wrs_path: img.get('WRS_PATH'),
      wrs_row: img.get('WRS_ROW')
    });
  }));
  inventarios.push(inventario);

  Map.addLayer(sitio.limite.style({color: 'FFFF00', fillColor: '00000000'}),
    {}, 'Limite ' + sitio.nombre);

  candidatas.size().evaluate(function(n, error) {
    if (error) { print(sitio.nombre + ': error al consultar', error); return; }
    if (!n) { print(sitio.nombre + ': sin escenas que cumplan el filtro.'); return; }
    var ejemplo = ee.Image(candidatas.sort('CLOUD_COVER').first());
    print(sitio.nombre + ': escena de ejemplo', ejemplo);
    Map.addLayer(reflectancia(ejemplo).clip(region), visualizacion,
      sitio.nombre + ' - antes de mascara', false);
    Map.addLayer(preparar(ejemplo).clip(region), visualizacion,
      sitio.nombre + ' - despues de mascara', false);
  });
});

Map.centerObject(solola, 9);
var inventarioCompleto = inventarios[0].merge(inventarios[1]);
print('Inventario por departamento', inventarioCompleto);
print('Escenas unicas entre ambos departamentos',
  inventarioCompleto.distinct(['imagen_gee']).size());

Export.table.toDrive({
  collection: inventarioCompleto,
  description: 'Inventario_L8_Solola_Zacapa_2022_2025',
  folder: CARPETA_DRIVE,
  fileFormat: 'CSV',
  selectors: ['departamento', 'imagen_gee', 'producto', 'fecha',
    'nubes_escena_pct', 'wrs_path', 'wrs_row']
});

if (CREAR_TAREAS_IMAGENES) {
  if (['Solola', 'Zacapa'].indexOf(EXPORTAR_DEPARTAMENTO) === -1 ||
      DESDE < 0 || CANTIDAD < 1 || CANTIDAD > 10 ||
      DESDE % 1 !== 0 || CANTIDAD % 1 !== 0) {
    throw new Error('Revisar departamento, DESDE entero >= 0 y CANTIDAD entera de 1 a 10.');
  }
  var elegidas = colecciones[EXPORTAR_DEPARTAMENTO];
  var limiteElegido = EXPORTAR_DEPARTAMENTO === 'Solola' ? solola : zacapa;
  elegidas.aggregate_array('system:index').evaluate(function(ids, error) {
    if (error) { print('Error al preparar tareas', error); return; }
    var lote = ids.slice(DESDE, DESDE + CANTIDAD);
    print('Imagenes del lote: ' + EXPORTAR_DEPARTAMENTO, lote);
    lote.forEach(function(id) {
      var image = ee.Image('LANDSAT/LC08/C02/T1_L2/' + id);
      var nombre = EXPORTAR_DEPARTAMENTO + '_' + id;
      var salida = preparar(image).clip(limiteElegido.geometry());
      Export.image.toDrive({
        image: salida.unmask({value: -9999, sameFootprint: false}),
        description: nombre,
        folder: CARPETA_DRIVE,
        fileNamePrefix: nombre,
        region: limiteElegido.geometry(),
        crs: CRS_SALIDA,
        crsTransform: TRANSFORMACION,
        maxPixels: 1e10,
        fileFormat: 'GeoTIFF',
        formatOptions: {cloudOptimized: true, noData: -9999}
      });
    });
  });
}
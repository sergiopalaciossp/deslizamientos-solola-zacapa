// AUTOMATICALLY GENERATED: location from saved link.
Map.setCenter(264.8, 34.8, 4)

var INICIO = '2022-01-01';
var FIN = '2026-01-01';
var CRS = 'EPSG:32616';
var TRANSFORMACION = [30, 0, 0, 0, -30, 0];
var BANDAS = ['R','G','B','NIR','NDVI','BSI'];
var CARPETA = 'Observaciones_L89_20261101';
var CREAR_CSV = false; 
var EXPORTAR_REGISTROS = true;
var sitios = [
  {nombre:'Solola', limite:'projects/round-fold-465914-e6/assets/solola_limite',
   objetos:'projects/round-fold-465914-e6/assets/solola_unidades_ladera_v1'},
  {nombre:'Zacapa', limite:'projects/round-fold-465914-e6/assets/zacapa_limite',
   objetos:'projects/round-fold-465914-e6/assets/zacapa_unidades_ladera_v1'}
];

function preparar(img) {
  var qa = img.select('QA_PIXEL').bitwiseAnd(63).eq(0)
    .and(img.select('QA_RADSAT').eq(0));
  var sr = img.select(['SR_B4','SR_B3','SR_B2','SR_B5','SR_B6','SR_B7'],
    ['R','G','B','NIR','SWIR1','SWIR2'])
    .multiply(0.0000275).add(-0.2).toFloat().updateMask(qa);
  sr = sr.updateMask(sr.mask().reduce(ee.Reducer.min()));
  var r=sr.select('R'),b=sr.select('B'),nir=sr.select('NIR'),swir=sr.select('SWIR1');
  var denNDVI=nir.add(r),denBSI=swir.add(r).add(nir).add(b);
  var ndvi=nir.subtract(r).divide(denNDVI)
    .updateMask(denNDVI.abs().gt(1e-6)).rename('NDVI');
  var bsi=swir.add(r).subtract(nir.add(b)).divide(denBSI)
    .updateMask(denBSI.abs().gt(1e-6)).rename('BSI');
  var out=sr.select(['R','G','B','NIR']).addBands(ndvi).addBands(bsi);
  out=out.updateMask(out.mask().reduce(ee.Reducer.min()));
  return ee.Image(out.toFloat().copyProperties(img,
    ['system:time_start','LANDSAT_PRODUCT_ID','SPACECRAFT_ID','CLOUD_COVER','WRS_PATH','WRS_ROW'])
    .set('escena',img.get('LANDSAT_PRODUCT_ID'))
    .set('fecha',img.date().format('YYYY-MM-dd')));
}
var catalogo=ee.ImageCollection('LANDSAT/LC08/C02/T1_L2')
  .merge(ee.ImageCollection('LANDSAT/LC09/C02/T1_L2'))
  .filterDate(INICIO,FIN).filter(ee.Filter.gte('CLOUD_COVER',0))
  .filter(ee.Filter.lt('CLOUD_COVER',30));

sitios.forEach(function(s) {
  var limite=ee.FeatureCollection(s.limite).geometry();
  var objetos=ee.FeatureCollection(s.objetos).map(function(f) {
    return ee.Feature(f.geometry(),{objeto_id:f.get('objeto_id'),departamento:s.nombre});
  });
  var originales=catalogo.filterBounds(limite);
  var indices=originales.map(preparar);
  print(s.nombre+': objetos',objetos.size());
  print(s.nombre+': IDs distintos',objetos.aggregate_count_distinct('objeto_id'));
  print(s.nombre+': escenas por satelite',originales.aggregate_histogram('SPACECRAFT_ID'));
  print(s.nombre+': total escenas',originales.size());
  print(s.nombre+': fechas distintas',indices.aggregate_count_distinct('fecha'));
  if(CREAR_CSV && EXPORTAR_REGISTROS) {
    Export.table.toDrive({collection:objetos.map(function(f){return f.setGeometry(null);}),
      description:'Registro_L89_'+s.nombre,fileNamePrefix:'Registro_L89_'+s.nombre,
      folder:CARPETA,fileFormat:'CSV',priority:100,selectors:['departamento','objeto_id']});
  }
  for(var year=2022;year<=2025;year++) {
    for(var month=1;month<=12;month++) {
      var inicioMes=ee.Date.fromYMD(year,month,1);
      var mes=indices.filterDate(inicioMes,inicioMes.advance(1,'month'));
      var fechas=ee.List(mes.aggregate_array('fecha')).distinct().sort();
      var observaciones=ee.FeatureCollection(fechas.map(function(fecha) {
        fecha=ee.String(fecha);
        var dia=mes.filter(ee.Filter.eq('fecha',fecha));
        var img=dia.select(BANDAS).mean();
        var valido=img.mask().reduce(ee.Reducer.min());
        var cobertura=valido.unmask({value:0,sameFootprint:false})
          .multiply(100).rename('cobertura_valida_pct');
        var stats=img.addBands(cobertura).reduceRegions({collection:objetos,
          reducer:ee.Reducer.mean(),crs:CRS,crsTransform:TRANSFORMACION,tileScale:4});
        return stats.map(function(f) {
          return f.setGeometry(null).set({fecha:fecha,
            escenas_fuente:ee.List(dia.aggregate_array('escena')).distinct().sort().join('|'),
            satelites_fuente:ee.List(dia.aggregate_array('SPACECRAFT_ID')).distinct().sort().join('|'),
            tipo_objeto:'unidades_ladera',crs:CRS,pixel_m:30,
            cobertura_minima_aplicada:'ninguna'});
        }).filter(ee.Filter.notNull(BANDAS));
      })).flatten();
      var etiqueta=s.nombre+'_'+year+'_'+('0'+month).slice(-2);
      if(CREAR_CSV) {
        Export.table.toDrive({collection:observaciones,
          description:'Obs_L89_'+etiqueta,fileNamePrefix:'Obs_L89_'+etiqueta,
          folder:CARPETA,fileFormat:'CSV',priority:100,
          selectors:['departamento','objeto_id','fecha','R','G','B','NIR','NDVI','BSI',
            'cobertura_valida_pct','escenas_fuente','satelites_fuente','tipo_objeto','crs','pixel_m',
            'cobertura_minima_aplicada']});
      }
    }
  }
});
print('Sin filtro del 80%. Solo se excluyen observaciones sin las seis variables validas.');
print('96 tablas mensuales y 2 registros. No se exportan imagenes TIFF.');
print('Las medias semanales y la interpolacion se calculan despues en Python.');
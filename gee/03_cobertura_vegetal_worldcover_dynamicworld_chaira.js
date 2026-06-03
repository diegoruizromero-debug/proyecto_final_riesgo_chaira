// Proyecto final - Cobertura vegetal ligera para riesgo por incendios
// Cartagena del Chaira, Caqueta
//
// IMPORTANTE:
// No se vectoriza toda la cobertura de 10 m porque eso puede generar error
// de memoria en Earth Engine. En su lugar se crea una grilla territorial y
// cada celda recibe la cobertura dominante y el combustible vegetal promedio.
// Esta salida es mas liviana, funciona en PostGIS y es defendible para un
// prototipo de priorizacion territorial.
//
// Archivo esperado:
// chaira_cobertura_vegetal_worldcover_2021_geojson.geojson

var aoi = ee.Geometry.Rectangle([-75.25, 0.85, -74.25, 1.75]);

Map.centerObject(aoi, 9);
Map.addLayer(aoi, {color: 'white'}, 'AOI Cartagena del Chaira');

// 1. Cobertura base: ESA WorldCover 2021, 10 m.
// Clases:
// 10 arboles, 20 arbustales, 30 herbaceas/pastos, 40 cultivos,
// 50 construido, 60 suelo desnudo, 70 nieve/hielo, 80 agua,
// 90 humedal herbaceo, 95 manglar, 100 musgos/liquenes.
var worldCover = ee.ImageCollection('ESA/WorldCover/v200')
  .first()
  .select('Map')
  .clip(aoi);

Map.addLayer(
  worldCover,
  {
    min: 10,
    max: 100,
    palette: [
      '006400', 'ffbb22', 'ffff4c', 'f096ff', 'fa0000',
      'b4b4b4', 'f0f0f0', '0064c8', '0096a0', '00cf75', 'fae6a0'
    ]
  },
  'ESA WorldCover 2021'
);

// 2. Reclasificacion de combustible vegetal.
// 0: no combustible, 1: bajo, 2: medio, 3: alto.
var combustible = worldCover.remap(
  [10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 100],
  [ 3,  2,  2,  2,  0,  1,  0,  0,  2,  3,   1]
).rename('combustible');

Map.addLayer(
  combustible,
  {
    min: 0,
    max: 3,
    palette: ['f8fafc', 'fde68a', 'fb923c', 'dc2626']
  },
  'Combustible vegetal'
);

// 3. Grilla ligera.
// 0.02 grados son aproximadamente 2 km cerca del ecuador.
// Si aun da error, cambiar paso a 0.03 o 0.05.
var paso = 0.02;
var lonMin = -75.25;
var lonMax = -74.25;
var latMin = 0.85;
var latMax = 1.75;

var lons = ee.List.sequence(lonMin, lonMax - paso, paso);
var lats = ee.List.sequence(latMin, latMax - paso, paso);

var grilla = ee.FeatureCollection(
  lons.map(function(lon) {
    lon = ee.Number(lon);
    return lats.map(function(lat) {
      lat = ee.Number(lat);
      var geom = ee.Geometry.Rectangle([
        lon,
        lat,
        lon.add(paso),
        lat.add(paso)
      ]);
      return ee.Feature(geom.intersection(aoi, 1));
    });
  }).flatten()
).filterBounds(aoi);

Map.addLayer(grilla, {color: '111827'}, 'Grilla de analisis', false);

// 4. Calculo por celda.
// clase_wc: cobertura dominante
// combustible_prom: combustible promedio de la celda
var imagenAnalisis = worldCover.rename('clase_wc').addBands(combustible);

var grillaConDatos = imagenAnalisis.reduceRegions({
  collection: grilla,
  reducer: ee.Reducer.mode().setOutputs(['clase_wc'])
    .combine({
      reducer2: ee.Reducer.mean().setOutputs(['combustible_prom']),
      sharedInputs: false
    }),
  scale: 100,
  tileScale: 4
});

var nombresCobertura = ee.Dictionary({
  '10': 'Bosque / cobertura arborea',
  '20': 'Arbustal',
  '30': 'Herbazal o pastos',
  '40': 'Cultivos',
  '50': 'Construido',
  '60': 'Suelo desnudo o escasa vegetacion',
  '70': 'Nieve o hielo',
  '80': 'Agua',
  '90': 'Humedal herbaceo',
  '95': 'Manglar',
  '100': 'Musgos o liquenes'
});

var grillaFinal = grillaConDatos.map(function(feature) {
  var clase = ee.Number(feature.get('clase_wc')).round();
  var combustibleProm = ee.Number(feature.get('combustible_prom'));
  var nivel = ee.Algorithms.If(
    combustibleProm.gte(2.5),
    'Alto',
    ee.Algorithms.If(
      combustibleProm.gte(1.5),
      'Medio',
      ee.Algorithms.If(combustibleProm.gt(0), 'Bajo', 'No combustible')
    )
  );

  return feature.set({
    clase_wc: clase,
    clase_nombre: nombresCobertura.get(clase.format()),
    combustible_prom: combustibleProm,
    combustible_vegetal: nivel,
    fuente: 'ESA WorldCover v200 2021',
    metodo: 'Grilla 0.02 grados con cobertura dominante y combustible promedio'
  });
}).filter(ee.Filter.notNull(['clase_wc']));

Map.addLayer(
  grillaFinal,
  {},
  'Cobertura vegetal por grilla',
  true
);

// 5. Dynamic World complementario: se visualiza, pero no se exporta como vector
// para evitar archivos pesados. Sirve como soporte metodologico reciente.
var dynamicWorld = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1')
  .filterDate('2025-01-01', '2026-01-01')
  .filterBounds(aoi)
  .select('label')
  .mode()
  .clip(aoi);

Map.addLayer(
  dynamicWorld,
  {
    min: 0,
    max: 8,
    palette: [
      '419bdf', '397d49', '88b053', '7a87c6', 'e49635',
      'dfc35a', 'c4281b', 'a59b8f', 'b39fe1'
    ]
  },
  'Dynamic World clase modal 2025',
  false
);

// 6. Exportaciones ligeras.
Export.table.toDrive({
  collection: grillaFinal,
  description: 'chaira_cobertura_vegetal_worldcover_2021_geojson',
  folder: 'riesgo_chaira_gee',
  fileFormat: 'GeoJSON'
});

Export.image.toDrive({
  image: combustible,
  description: 'chaira_combustible_vegetal_worldcover_2021_tif',
  folder: 'riesgo_chaira_gee',
  region: aoi,
  scale: 100,
  maxPixels: 1e13
});

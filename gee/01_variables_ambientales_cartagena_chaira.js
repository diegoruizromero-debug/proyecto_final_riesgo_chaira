// Proyecto final - Gestion del riesgo territorial
// Cartagena del Chaira, Caqueta
// Script base para Google Earth Engine.
//
// Uso recomendado:
// 1. Abrir https://code.earthengine.google.com/
// 2. Copiar este script.
// 3. Ejecutarlo y revisar capas.
// 4. Exportar GeoJSON/GeoTIFF a Google Drive.
// 5. Cargar resultados en QGIS/PostGIS.
//
// Nota:
// Este AOI es una envolvente provisional. Para la entrega final,
// reemplazarlo por el limite oficial del municipio desde DANE/IGAC.

var aoi = ee.Geometry.Rectangle([-75.25, 0.85, -74.25, 1.75]);

Map.centerObject(aoi, 9);
Map.addLayer(aoi, {color: 'white'}, 'AOI provisional Cartagena del Chaira');

// 1. Deforestacion reciente: Hansen Global Forest Change 2000-2025.
// lossyear = 1 corresponde a 2001, 25 corresponde a 2025.
var hansen = ee.Image('UMD/hansen/global_forest_change_2025_v1_13');
var lossYear = hansen.select('lossyear');
var perdidaBosque2021_2025 = lossYear.gte(21).and(lossYear.lte(25)).selfMask().clip(aoi);

Map.addLayer(
  perdidaBosque2021_2025,
  {palette: ['yellow', 'orange', 'red']},
  'Perdida bosque 2021-2025'
);

var poligonosPerdidaBosque = perdidaBosque2021_2025.reduceToVectors({
  geometry: aoi,
  scale: 30,
  geometryType: 'polygon',
  eightConnected: true,
  labelProperty: 'perdida_bosque',
  maxPixels: 1e13
});

// 2. Focos de calor: FIRMS MODIS.
// Este raster representa pixeles con deteccion de fuego activo.
var fechaInicioFuego = '2025-01-01';
var fechaFinFuego = '2026-05-27';

var firms = ee.ImageCollection('FIRMS')
  .filterDate(fechaInicioFuego, fechaFinFuego)
  .filterBounds(aoi);

var focosCalor = firms.select('T21').max().gt(0).selfMask().clip(aoi);

Map.addLayer(
  focosCalor,
  {palette: ['red']},
  'Focos calor FIRMS'
);

var puntosFocosCalor = focosCalor.reduceToVectors({
  geometry: aoi,
  scale: 1000,
  geometryType: 'centroid',
  eightConnected: true,
  labelProperty: 'foco_calor',
  maxPixels: 1e13
});

// 3. Precipitacion acumulada: CHIRPS Daily.
var fechaInicioLluvia = '2026-04-01';
var fechaFinLluvia = '2026-05-01';

var lluviaAcumulada = ee.ImageCollection('UCSB-CHG/CHIRPS/DAILY')
  .filterDate(fechaInicioLluvia, fechaFinLluvia)
  .filterBounds(aoi)
  .select('precipitation')
  .sum()
  .clip(aoi);

Map.addLayer(
  lluviaAcumulada,
  {
    min: 0,
    max: 400,
    palette: ['white', 'cyan', 'blue', 'purple']
  },
  'Lluvia acumulada CHIRPS'
);

// 4. Pendiente: NASADEM.
var dem = ee.Image('NASA/NASADEM_HGT/001').select('elevation').clip(aoi);
var pendiente = ee.Terrain.slope(dem).clip(aoi);

Map.addLayer(
  pendiente,
  {
    min: 0,
    max: 35,
    palette: ['white', 'yellow', 'orange', 'red']
  },
  'Pendiente NASADEM'
);

// 5. Agua superficial: JRC Global Surface Water.
var agua = ee.Image('JRC/GSW1_4/GlobalSurfaceWater')
  .select('occurrence')
  .gt(50)
  .selfMask()
  .clip(aoi);

Map.addLayer(
  agua,
  {palette: ['0000ff']},
  'Agua superficial JRC > 50%'
);

// 6. Exportaciones sugeridas.
// Los archivos generados sirven como datos reales o semirreales para cargar en QGIS/PostGIS.

Export.table.toDrive({
  collection: poligonosPerdidaBosque,
  description: 'chaira_perdida_bosque_2021_2025_geojson',
  folder: 'riesgo_chaira_gee',
  fileFormat: 'GeoJSON'
});

Export.table.toDrive({
  collection: puntosFocosCalor,
  description: 'chaira_focos_calor_firms_geojson',
  folder: 'riesgo_chaira_gee',
  fileFormat: 'GeoJSON'
});

Export.image.toDrive({
  image: lluviaAcumulada,
  description: 'chaira_lluvia_chirps_abril_2026',
  folder: 'riesgo_chaira_gee',
  region: aoi,
  scale: 5000,
  maxPixels: 1e13
});

Export.image.toDrive({
  image: pendiente,
  description: 'chaira_pendiente_nasadem',
  folder: 'riesgo_chaira_gee',
  region: aoi,
  scale: 30,
  maxPixels: 1e13
});

Export.image.toDrive({
  image: agua,
  description: 'chaira_agua_superficial_jrc',
  folder: 'riesgo_chaira_gee',
  region: aoi,
  scale: 30,
  maxPixels: 1e13
});

// Focos de calor para Cartagena del Chaira desde Google Earth Engine.
// Este script complementa la plataforma de riesgo territorial.
//
// Resultado principal:
// - GeoJSON con puntos derivados de focos de calor FIRMS.
//
// Nota metodologica:
// Los focos de calor son alertas satelitales. No son incendios confirmados
// hasta que se validen con fuente oficial o trabajo de campo.

var aoi = ee.Geometry.Rectangle([-75.25, 0.85, -74.25, 1.75]);

var fechaInicio = '2024-01-01';
var fechaFin = '2026-05-27';

Map.centerObject(aoi, 9);
Map.addLayer(aoi, {color: 'white'}, 'AOI provisional Cartagena del Chaira');

var firms = ee.ImageCollection('FIRMS')
  .filterDate(fechaInicio, fechaFin)
  .filterBounds(aoi);

// T21 representa temperatura de brillo en la deteccion MODIS.
var focos = firms
  .select('T21')
  .max()
  .gt(0)
  .selfMask()
  .clip(aoi);

Map.addLayer(focos, {palette: ['yellow', 'orange', 'red']}, 'Focos calor FIRMS');

var puntos = focos.reduceToVectors({
  geometry: aoi,
  scale: 1000,
  geometryType: 'centroid',
  eightConnected: true,
  labelProperty: 'foco_calor',
  maxPixels: 1e13
});

print('Puntos de focos de calor', puntos.limit(20));
print('Total aproximado', puntos.size());

Export.table.toDrive({
  collection: puntos,
  description: 'chaira_focos_calor_firms_2024_2026_geojson',
  folder: 'riesgo_chaira_gee',
  fileFormat: 'GeoJSON'
});

# Guia de uso de Google Earth Engine para datos reales

## Objetivo

Este bloque sirve para pasar de datos de prueba a insumos reales o derivados de fuentes satelitales. La idea no es afirmar que todos los puntos son eventos confirmados, sino construir alertas territoriales iniciales para apoyar la priorizacion y la verificacion en campo.

## Variables incluidas

| Variable | Fuente | Uso en la plataforma |
| --- | --- | --- |
| Perdida de bosque | Hansen Global Forest Change | Generar alertas de deforestacion. |
| Focos de calor | NASA FIRMS | Generar alertas de incendio o quema. |
| Lluvia acumulada | CHIRPS Daily | Contexto para inundacion o afectaciones por lluvia. |
| Pendiente | NASADEM | Contexto para movimiento en masa y accesibilidad. |
| Agua superficial | JRC Global Surface Water | Cercania a cuerpos de agua y posible exposicion. |

## Procedimiento en Earth Engine

1. Entrar a `https://code.earthengine.google.com/`.
2. Crear un script nuevo.
3. Copiar el contenido de `01_variables_ambientales_cartagena_chaira.js`.
4. Ejecutar el script con `Run`.
5. Revisar que las capas se visualicen en el mapa.
6. Ir a la pestana `Tasks`.
7. Ejecutar las exportaciones a Google Drive.
8. Descargar los archivos exportados a una carpeta del proyecto, por ejemplo:

```text
C:\www-geo\proyecto_final_riesgo_chaira\geodata\gee
```

## Archivos esperados

El script genera exportaciones con nombres parecidos a:

```text
chaira_perdida_bosque_2021_2025_geojson.geojson
chaira_focos_calor_firms_geojson.geojson
chaira_lluvia_chirps_abril_2026.tif
chaira_pendiente_nasadem.tif
chaira_agua_superficial_jrc.tif
```

## Carga en QGIS y PostGIS

1. Abrir QGIS.
2. Cargar los GeoJSON exportados desde Earth Engine.
3. Verificar que se dibujen sobre Cartagena del Chaira.
4. Conectar QGIS a la base PostgreSQL `riesgo_chaira`.
5. Exportar cada capa GeoJSON a PostGIS dentro del esquema `riesgo_chaira`.
6. Usar nombres de tabla de trabajo:

```text
stg_focos_calor_gee
stg_perdida_bosque_gee
```

7. Ejecutar en DBeaver el archivo:

```text
sql/03_carga_datos_reales_gee.sql
```

## Como se convierte en reportes

- Cada foco de calor se convierte en un reporte de tipo `incendio`.
- Cada poligono de perdida de bosque se convierte en un reporte de tipo `deforestacion`, usando el punto interior del poligono como ubicacion principal.
- Las capas raster de lluvia, pendiente y agua quedan como contexto ambiental para justificar el analisis.

## Nota metodologica

Para la entrega se debe explicar que estos datos son alertas derivadas de sensores remotos. Por eso se recomienda usar expresiones como:

- "alerta de posible incendio o quema"
- "zona con perdida de bosque detectada"
- "zona prioritaria para verificacion"

Evitar decir que son eventos oficialmente confirmados, a menos que se use una fuente oficial de eventos verificados.

# Procedimiento para cargar datos reales y obtener resultados

## 1. Preparar la base

En DBeaver, conectado a la base `riesgo_chaira`, ejecutar:

```text
sql/04_contexto_real_y_analisis.sql
```

Este script crea:

- `ctx_geometria`: tabla general para capas reales;
- indices espaciales y alfanumericos;
- campos nuevos en `variable_ambiental`;
- vista `v_contexto_resumen`;
- funcion `fn_actualizar_variables_contexto`;
- vista `v_priorizacion_contexto`.

## 2. Cargar GeoJSON desde la maquina virtual

En la terminal de la VM:

```bash
cd /var/www/html/www-geo/proyecto_final_riesgo_chaira
export DB_HOST=127.0.0.1
export DB_PORT=5432
export DB_NAME=riesgo_chaira
export DB_USER=user
export DB_PASSWORD='user'
python3 scripts/importar_geojson_postgis.py
```

El script carga:

- limite municipal;
- clase de suelo;
- sectores rurales y urbanos;
- vias;
- hidrografia;
- construcciones;
- equipamientos.

## 3. Verificar en DBeaver

Ejecutar:

```sql
SELECT * FROM riesgo_chaira.v_contexto_resumen;
```

Debe aparecer algo parecido a:

```text
vias
hidrografia
construcciones
equipamientos
limite_municipal
```

## 4. Actualizar variables de los reportes

Si se cargan nuevos reportes o nuevas capas, ejecutar:

```sql
SELECT * FROM riesgo_chaira.fn_actualizar_variables_contexto();
```

Esto calcula:

- distancia del reporte al agua;
- distancia a la via mas cercana;
- cantidad de construcciones en 500 m;
- cantidad de equipamientos en 2 km;
- distancia al equipamiento mas cercano;
- clase de suelo.

## 5. Consultar resultados

```sql
SELECT *
FROM riesgo_chaira.v_priorizacion_contexto
ORDER BY indice_riesgo DESC
LIMIT 20;
```

Interpretacion:

- mayor indice: mayor prioridad de revision;
- muchas construcciones cerca: mayor exposicion;
- equipamientos cercanos: posible afectacion de infraestructura social;
- vias lejanas: respuesta mas dificil;
- agua cercana: contexto ambiental relevante.

## 6. Incendios desde Earth Engine

En Google Earth Engine ejecutar:

```text
gee/02_focos_calor_firms_cartagena_chaira.js
```

Exportar el GeoJSON a Drive, descargarlo y cargarlo en PostGIS como una capa de trabajo. Luego se puede usar el script:

```text
sql/03_carga_datos_reales_gee.sql
```

para convertir focos de calor en reportes tipo `incendio`.

## 7. Evidencias para el informe

Pantallazos recomendados:

1. Tabla `ctx_geometria` con capas cargadas.
2. Consulta `v_contexto_resumen`.
3. Consulta `v_priorizacion_contexto`.
4. Mapa del visor con limite, vias, rios/equipamientos y reportes.
5. Earth Engine mostrando focos de calor FIRMS.
6. Resultado de reportes tipo incendio en la plataforma.

## 8. Como entra Turf.js sin reemplazar PostGIS

Turf.js se usa como complemento de lo visto en clase. No reemplaza la base de datos ni las consultas espaciales de PostGIS.

| Componente | Papel en el proyecto |
| --- | --- |
| PostgreSQL/PostGIS | Guarda reportes, usuarios, roles, capas de contexto, variables calculadas e indices espaciales. |
| Flask | Sirve la API que conecta el frontend con PostGIS. |
| Leaflet | Visualiza mapa base, reportes y capas GeoJSON. |
| GeoJSON | Formato liviano para intercambiar capas DANE, OSM y resultados. |
| Turf.js | Calcula analisis espacial rapido en el navegador usando las capas ya cargadas. |
| Google Earth Engine | Procesa variables ambientales satelitales como focos de calor, lluvia, pendiente y perdida de bosque. |

En la interfaz, Turf.js complementa el analisis con:

- buffer de 2 km alrededor de reportes altos o criticos;
- envolvente convexa de reportes prioritarios;
- lineas geodesicas desde reportes hacia el equipamiento mas cercano;
- distancia promedio a equipamientos;
- extension aproximada de los reportes mediante bounding box.

Esto demuestra que la plataforma integra lo trabajado durante el curso: base espacial, servicios/API, visor web, datos abiertos, GeoJSON y analisis espacial en cliente.

-- Proyecto final: carga de datos reales derivados de Google Earth Engine.
-- Ejecutar sobre la base riesgo_chaira, despues de cargar los GeoJSON en PostGIS.
-- Este script NO borra datos. Crea tablas de trabajo y genera reportes derivados.

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE SCHEMA IF NOT EXISTS riesgo_chaira;
SET search_path TO riesgo_chaira, public;

-- 1. Usuario de sistema para identificar reportes derivados de sensores remotos.
INSERT INTO usuario (nombre, correo, rol, activo)
VALUES ('Sistema GEE', 'sistema.gee@riesgo.local', 'administrador', true)
ON CONFLICT (correo) DO NOTHING;

-- 2. Tablas de trabajo.
-- Si importas desde QGIS, puedes exportar los GeoJSON directamente a estas tablas.
CREATE TABLE IF NOT EXISTS stg_focos_calor_gee (
    id bigserial PRIMARY KEY,
    feature_uid text,
    fecha_deteccion date,
    intensidad numeric(12, 3),
    fuente text DEFAULT 'NASA FIRMS - Google Earth Engine',
    geom geometry(Geometry, 4326) NOT NULL
);

CREATE TABLE IF NOT EXISTS stg_perdida_bosque_gee (
    id bigserial PRIMARY KEY,
    feature_uid text,
    anio_perdida integer,
    area_ha numeric(12, 3),
    fuente text DEFAULT 'Hansen Global Forest Change - Google Earth Engine',
    geom geometry(Geometry, 4326) NOT NULL
);

ALTER TABLE stg_focos_calor_gee
    ADD COLUMN IF NOT EXISTS feature_uid text;

ALTER TABLE stg_perdida_bosque_gee
    ADD COLUMN IF NOT EXISTS feature_uid text;

CREATE INDEX IF NOT EXISTS stg_focos_calor_gee_geom_gix
    ON stg_focos_calor_gee USING gist (geom);

CREATE INDEX IF NOT EXISTS stg_perdida_bosque_gee_geom_gix
    ON stg_perdida_bosque_gee USING gist (geom);

CREATE UNIQUE INDEX IF NOT EXISTS stg_focos_calor_gee_feature_uid_uidx
    ON stg_focos_calor_gee (feature_uid);

CREATE UNIQUE INDEX IF NOT EXISTS stg_perdida_bosque_gee_feature_uid_uidx
    ON stg_perdida_bosque_gee (feature_uid);

-- 2.1. Si los GeoJSON ya fueron cargados con scripts/importar_geojson_postgis.py,
-- poblar automaticamente las tablas de trabajo desde ctx_geometria.
INSERT INTO stg_focos_calor_gee (
    feature_uid,
    fecha_deteccion,
    intensidad,
    geom
)
SELECT
    c.feature_uid,
    NULL::date,
    CASE
        WHEN c.propiedades->>'T21' ~ '^[0-9]+(\.[0-9]+)?$' THEN (c.propiedades->>'T21')::numeric
        WHEN c.propiedades->>'count' ~ '^[0-9]+(\.[0-9]+)?$' THEN (c.propiedades->>'count')::numeric
        ELSE NULL::numeric
    END AS intensidad,
    ST_PointOnSurface(ST_MakeValid(c.geom))::geometry(Point, 4326) AS geom
FROM ctx_geometria c
WHERE c.capa IN ('focos_calor_firms', 'focos_calor_firms_2024_2026')
ON CONFLICT (feature_uid) DO UPDATE
SET
    intensidad = EXCLUDED.intensidad,
    geom = EXCLUDED.geom;

INSERT INTO stg_perdida_bosque_gee (
    feature_uid,
    anio_perdida,
    area_ha,
    geom
)
SELECT
    c.feature_uid,
    CASE
        WHEN c.propiedades->>'lossyear' ~ '^[0-9]+$' THEN 2000 + (c.propiedades->>'lossyear')::integer
        WHEN c.propiedades->>'anio_perdida' ~ '^[0-9]+$' THEN (c.propiedades->>'anio_perdida')::integer
        ELSE 2025
    END AS anio_perdida,
    ROUND((
        ST_Area(
            ST_CollectionExtract(ST_MakeValid(c.geom), 3)::geography
        ) / 10000.0
    )::numeric, 3) AS area_ha,
    ST_CollectionExtract(ST_MakeValid(c.geom), 3)::geometry(Geometry, 4326) AS geom
FROM ctx_geometria c
WHERE c.capa = 'perdida_bosque_2021_2025'
  AND NOT ST_IsEmpty(ST_CollectionExtract(ST_MakeValid(c.geom), 3))
ON CONFLICT (feature_uid) DO UPDATE
SET
    anio_perdida = EXCLUDED.anio_perdida,
    area_ha = EXCLUDED.area_ha,
    geom = EXCLUDED.geom;

-- 3. Metadatos de capas usadas.
INSERT INTO capa_ambiental_gee (
    nombre,
    variable,
    fuente,
    periodo,
    descripcion,
    ruta_archivo,
    url_fuente
)
VALUES
    (
        'Focos de calor Cartagena del Chaira',
        'incendios',
        'NASA FIRMS / Google Earth Engine',
        'Periodo exportado desde el script GEE',
        'Puntos derivados de detecciones satelitales de fuego activo para generar alertas iniciales.',
        'geodata/gee/chaira_focos_calor_firms_geojson.geojson',
        'https://firms.modaps.eosdis.nasa.gov/'
    ),
    (
        'Perdida de bosque Cartagena del Chaira',
        'deforestacion',
        'Hansen Global Forest Change / Google Earth Engine',
        '2021-2025',
        'Poligonos derivados de perdida de cobertura boscosa para priorizar revision ambiental.',
        'geodata/gee/chaira_perdida_bosque_2021_2025_geojson.geojson',
        'https://developers.google.com/earth-engine/datasets/catalog/UMD_hansen_global_forest_change_2025_v1_13'
    )
ON CONFLICT DO NOTHING;

-- 4. Convertir focos de calor en reportes de incendio.
-- Evita duplicar reportes si ya existe un incendio a menos de 250 metros.
WITH sistema AS (
    SELECT id_usuario
    FROM usuario
    WHERE correo = 'sistema.gee@riesgo.local'
),
candidatos AS (
    SELECT
        s.id,
        'GEE-FIRMS-' || s.id AS codigo_reporte,
        s.fecha_deteccion,
        ST_PointOnSurface(ST_MakeValid(s.geom))::geometry(Point, 4326) AS geom
    FROM stg_focos_calor_gee s
),
insertados AS (
    INSERT INTO reporte_riesgo (
        id_usuario,
        codigo_reporte,
        titulo,
        descripcion,
        tipo_riesgo,
        severidad,
        estado,
        geom,
        fecha_reporte
    )
    SELECT
        sistema.id_usuario,
        c.codigo_reporte,
        'Alerta satelital de foco de calor',
        'Reporte derivado de una deteccion satelital FIRMS. Requiere verificacion en campo antes de considerarse evento confirmado.',
        'incendio',
        'alta',
        'en_revision',
        c.geom,
        COALESCE(c.fecha_deteccion::timestamp, now())
    FROM candidatos c
    CROSS JOIN sistema
    WHERE NOT EXISTS (
        SELECT 1
        FROM reporte_riesgo r
        WHERE r.tipo_riesgo = 'incendio'
          AND ST_DWithin(r.geom::geography, c.geom::geography, 250)
    )
    ON CONFLICT (codigo_reporte) DO NOTHING
    RETURNING id_reporte, codigo_reporte, geom
)
INSERT INTO variable_ambiental (
    id_reporte,
    distancia_foco_calor_m,
    cantidad_focos_5km,
    indice_ambiental
)
SELECT
    i.id_reporte,
    0,
    (
        SELECT COUNT(*)
        FROM stg_focos_calor_gee f
        WHERE ST_DWithin(f.geom::geography, i.geom::geography, 5000)
    ),
    1.20
FROM insertados i
ON CONFLICT (id_reporte) DO NOTHING;

-- 5. Convertir perdida de bosque en reportes de deforestacion.
-- Cada poligono se representa como un punto interior para poder usar la tabla reporte_riesgo.
WITH sistema AS (
    SELECT id_usuario
    FROM usuario
    WHERE correo = 'sistema.gee@riesgo.local'
),
candidatos AS (
    SELECT
        s.id,
        'GEE-DEF-' || s.id AS codigo_reporte,
        COALESCE(s.anio_perdida, 2025) AS anio_perdida,
        COALESCE(
            s.area_ha,
            ROUND((
                ST_Area(
                    ST_CollectionExtract(ST_MakeValid(s.geom), 3)::geography
                ) / 10000.0
            )::numeric, 3)
        ) AS area_ha,
        ST_PointOnSurface(
            ST_CollectionExtract(ST_MakeValid(s.geom), 3)
        )::geometry(Point, 4326) AS geom
    FROM stg_perdida_bosque_gee s
    WHERE NOT ST_IsEmpty(ST_CollectionExtract(ST_MakeValid(s.geom), 3))
),
insertados AS (
    INSERT INTO reporte_riesgo (
        id_usuario,
        codigo_reporte,
        titulo,
        descripcion,
        tipo_riesgo,
        severidad,
        estado,
        geom
    )
    SELECT
        sistema.id_usuario,
        c.codigo_reporte,
        'Alerta de perdida de bosque',
        'Reporte derivado de perdida de cobertura boscosa en sensores remotos. Requiere revision ambiental y validacion territorial.',
        'deforestacion',
        CASE
            WHEN c.area_ha >= 100 THEN 'critica'
            WHEN c.area_ha >= 30 THEN 'alta'
            WHEN c.area_ha >= 5 THEN 'media'
            ELSE 'baja'
        END,
        'en_revision',
        c.geom
    FROM candidatos c
    CROSS JOIN sistema
    WHERE NOT EXISTS (
        SELECT 1
        FROM reporte_riesgo r
        WHERE r.tipo_riesgo = 'deforestacion'
          AND ST_DWithin(r.geom::geography, c.geom::geography, 500)
    )
    ON CONFLICT (codigo_reporte) DO NOTHING
    RETURNING id_reporte, codigo_reporte, geom
)
INSERT INTO variable_ambiental (
    id_reporte,
    perdida_bosque_anio,
    indice_ambiental
)
SELECT
    i.id_reporte,
    c.anio_perdida,
    CASE
        WHEN c.area_ha >= 100 THEN 1.60
        WHEN c.area_ha >= 30 THEN 1.20
        WHEN c.area_ha >= 5 THEN 0.80
        ELSE 0.40
    END
FROM insertados i
JOIN candidatos c ON i.codigo_reporte = c.codigo_reporte
ON CONFLICT (id_reporte) DO NOTHING;

-- 6. Crear una zona prioritaria inicial con buffers de reportes altos o criticos.
-- Esta zona ayuda a mostrar una salida analitica del sistema, no solo puntos aislados.
WITH reportes_prioritarios AS (
    SELECT geom
    FROM reporte_riesgo
    WHERE severidad IN ('alta', 'critica')
),
zona AS (
    SELECT
        ST_Multi(
            ST_Transform(
                ST_UnaryUnion(
                    ST_Collect(ST_Buffer(ST_Transform(geom, 3857), 2000))
                ),
                4326
            )
        )::geometry(MultiPolygon, 4326) AS geom
    FROM reportes_prioritarios
)
INSERT INTO zona_riesgo (
    nombre,
    nivel_riesgo,
    indice_riesgo,
    criterio,
    geom
)
SELECT
    'Zona prioritaria inicial - reportes altos y criticos',
    'alto',
    2.20,
    'Buffer de 2 km alrededor de reportes con severidad alta o critica, incluyendo alertas satelitales y reportes de usuario.',
    geom
FROM zona
WHERE geom IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM zona_riesgo
      WHERE nombre = 'Zona prioritaria inicial - reportes altos y criticos'
  );

-- 7. Consultas de verificacion.
-- Ejecutalas por separado al finalizar.
-- SELECT COUNT(*) AS total_focos_stage FROM stg_focos_calor_gee;
-- SELECT COUNT(*) AS total_deforestacion_stage FROM stg_perdida_bosque_gee;
-- SELECT tipo_riesgo, estado, COUNT(*) FROM reporte_riesgo GROUP BY tipo_riesgo, estado ORDER BY tipo_riesgo, estado;
-- SELECT * FROM v_reportes_riesgo ORDER BY id_reporte DESC LIMIT 20;
-- SELECT nombre, nivel_riesgo, indice_riesgo FROM zona_riesgo ORDER BY id_zona DESC;

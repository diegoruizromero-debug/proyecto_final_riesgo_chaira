-- Proyecto final: capas reales de contexto y analisis espacial.
-- Ejecutar en la base riesgo_chaira despues de 01_modelo_base_datos_riesgo.sql.
-- Este script no borra reportes. Prepara tablas, indices, vistas y funciones.

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE SCHEMA IF NOT EXISTS riesgo_chaira;
SET search_path TO riesgo_chaira, public;

-- Tabla generica para capas reales: DANE, OSM, GEE u otras fuentes.
CREATE TABLE IF NOT EXISTS ctx_geometria (
    id_contexto bigserial PRIMARY KEY,
    capa varchar(80) NOT NULL,
    fuente_archivo text NOT NULL,
    feature_uid text NOT NULL,
    propiedades jsonb NOT NULL DEFAULT '{}'::jsonb,
    geom geometry(Geometry, 4326) NOT NULL,
    fecha_carga timestamp NOT NULL DEFAULT now(),
    UNIQUE (capa, feature_uid)
);

CREATE INDEX IF NOT EXISTS ctx_geometria_geom_gix
    ON ctx_geometria USING gist (geom);

CREATE INDEX IF NOT EXISTS ctx_geometria_capa_idx
    ON ctx_geometria (capa);

CREATE INDEX IF NOT EXISTS ctx_geometria_propiedades_gin
    ON ctx_geometria USING gin (propiedades);

-- Campos nuevos para variables de contexto territorial.
ALTER TABLE variable_ambiental
    ADD COLUMN IF NOT EXISTS distancia_via_m numeric(12, 2),
    ADD COLUMN IF NOT EXISTS construcciones_500m integer,
    ADD COLUMN IF NOT EXISTS equipamientos_2km integer,
    ADD COLUMN IF NOT EXISTS distancia_equipamiento_m numeric(12, 2),
    ADD COLUMN IF NOT EXISTS clase_suelo varchar(80),
    ADD COLUMN IF NOT EXISTS cobertura_vegetal varchar(120),
    ADD COLUMN IF NOT EXISTS combustible_vegetal varchar(40),
    ADD COLUMN IF NOT EXISTS distancia_perdida_bosque_m numeric(12, 2);

-- Resumen de capas cargadas.
CREATE OR REPLACE VIEW v_contexto_resumen AS
SELECT
    capa,
    COUNT(*) AS total_elementos,
    MIN(fecha_carga) AS primera_carga,
    MAX(fecha_carga) AS ultima_carga
FROM ctx_geometria
GROUP BY capa
ORDER BY capa;

-- Actualiza variables ambientales y de exposicion usando las capas reales.
CREATE OR REPLACE FUNCTION fn_actualizar_variables_contexto()
RETURNS TABLE(reportes_actualizados integer) AS $$
DECLARE
    v_total integer;
BEGIN
    INSERT INTO variable_ambiental (
        id_reporte,
        distancia_agua_m,
        distancia_via_m,
        construcciones_500m,
        equipamientos_2km,
        distancia_equipamiento_m,
        clase_suelo,
        cobertura_vegetal,
        combustible_vegetal,
        distancia_perdida_bosque_m,
        indice_ambiental
    )
    SELECT
        r.id_reporte,
        (
            SELECT ROUND(ST_Distance(r.geom::geography, c.geom::geography)::numeric, 2)
            FROM ctx_geometria c
            WHERE c.capa = 'hidrografia'
            ORDER BY r.geom <-> c.geom
            LIMIT 1
        ) AS distancia_agua_m,
        (
            SELECT ROUND(ST_Distance(r.geom::geography, c.geom::geography)::numeric, 2)
            FROM ctx_geometria c
            WHERE c.capa = 'vias'
            ORDER BY r.geom <-> c.geom
            LIMIT 1
        ) AS distancia_via_m,
        (
            SELECT COUNT(*)::integer
            FROM ctx_geometria c
            WHERE c.capa = 'construcciones'
              AND ST_DWithin(r.geom::geography, c.geom::geography, 500)
        ) AS construcciones_500m,
        (
            SELECT COUNT(*)::integer
            FROM ctx_geometria c
            WHERE c.capa = 'equipamientos'
              AND ST_DWithin(r.geom::geography, c.geom::geography, 2000)
        ) AS equipamientos_2km,
        (
            SELECT ROUND(ST_Distance(r.geom::geography, c.geom::geography)::numeric, 2)
            FROM ctx_geometria c
            WHERE c.capa = 'equipamientos'
            ORDER BY r.geom <-> c.geom
            LIMIT 1
        ) AS distancia_equipamiento_m,
        (
            SELECT COALESCE(
                c.propiedades->>'CLAS_CCNMBR',
                c.propiedades->>'CLASE',
                c.propiedades->>'nombre',
                c.propiedades->>'Nombre',
                c.propiedades->>'MPIO_TIPO'
            )
            FROM ctx_geometria c
            WHERE c.capa IN ('clase_suelo', 'sector_urbano', 'sector_rural')
              AND ST_Intersects(c.geom, r.geom)
            ORDER BY
                CASE c.capa
                    WHEN 'clase_suelo' THEN 1
                    WHEN 'sector_urbano' THEN 2
                    ELSE 3
                END
            LIMIT 1
        ) AS clase_suelo,
        (
            SELECT COALESCE(
                c.propiedades->>'clase_nombre',
                c.propiedades->>'clase_wc',
                c.propiedades->>'Map',
                c.propiedades->>'label'
            )
            FROM ctx_geometria c
            WHERE c.capa = 'cobertura_vegetal'
              AND ST_Intersects(c.geom, r.geom)
            LIMIT 1
        ) AS cobertura_vegetal,
        (
            SELECT COALESCE(
                c.propiedades->>'combustible_vegetal',
                c.propiedades->>'combustible',
                c.propiedades->>'first'
            )
            FROM ctx_geometria c
            WHERE c.capa = 'cobertura_vegetal'
              AND ST_Intersects(c.geom, r.geom)
            LIMIT 1
        ) AS combustible_vegetal,
        (
            SELECT ROUND(ST_Distance(r.geom::geography, c.geom::geography)::numeric, 2)
            FROM ctx_geometria c
            WHERE c.capa = 'perdida_bosque_2021_2025'
            ORDER BY r.geom <-> c.geom
            LIMIT 1
        ) AS distancia_perdida_bosque_m,
        NULL::numeric AS indice_ambiental
    FROM reporte_riesgo r
    ON CONFLICT (id_reporte) DO UPDATE
    SET
        distancia_agua_m = EXCLUDED.distancia_agua_m,
        distancia_via_m = EXCLUDED.distancia_via_m,
        construcciones_500m = EXCLUDED.construcciones_500m,
        equipamientos_2km = EXCLUDED.equipamientos_2km,
        distancia_equipamiento_m = EXCLUDED.distancia_equipamiento_m,
        clase_suelo = EXCLUDED.clase_suelo,
        cobertura_vegetal = EXCLUDED.cobertura_vegetal,
        combustible_vegetal = EXCLUDED.combustible_vegetal,
        distancia_perdida_bosque_m = EXCLUDED.distancia_perdida_bosque_m,
        fecha_calculo = now();

    GET DIAGNOSTICS v_total = ROW_COUNT;
    RETURN QUERY SELECT v_total;
END;
$$ LANGUAGE plpgsql
SET search_path = riesgo_chaira, public;

-- Vista principal enriquecida para la API y el visor.
-- Mantiene las columnas anteriores de v_reportes_riesgo y agrega contexto al final.
CREATE OR REPLACE VIEW v_reportes_riesgo AS
SELECT
    r.id_reporte,
    r.codigo_reporte,
    r.titulo,
    r.tipo_riesgo,
    r.severidad,
    r.estado,
    r.fecha_reporte,
    u.nombre AS usuario_nombre,
    t.nombre AS unidad_territorial,
    c.codigo_predial,
    c.uso_suelo,
    c.personas_expuestas,
    a.distancia_agua_m,
    a.pendiente_grados,
    a.precipitacion_mm,
    a.perdida_bosque_anio,
    a.distancia_foco_calor_m,
    a.cantidad_focos_5km,
    ROUND(
        LEAST(
            3.0,
            fn_calcular_indice_riesgo(
                r.severidad,
                a.distancia_agua_m,
                a.pendiente_grados,
                a.cantidad_focos_5km,
                a.perdida_bosque_anio
            )
            + CASE
                WHEN COALESCE(a.construcciones_500m, 0) >= 50 THEN 0.50
                WHEN COALESCE(a.construcciones_500m, 0) >= 10 THEN 0.30
                WHEN COALESCE(a.construcciones_500m, 0) > 0 THEN 0.15
                ELSE 0
              END
            + CASE
                WHEN COALESCE(a.equipamientos_2km, 0) > 0 THEN 0.20
                ELSE 0
              END
            + CASE
                WHEN a.distancia_via_m IS NOT NULL AND a.distancia_via_m > 5000 THEN 0.25
                ELSE 0
              END
            + CASE
                WHEN lower(COALESCE(a.combustible_vegetal, '')) IN ('alto', '3') THEN 0.45
                WHEN lower(COALESCE(a.combustible_vegetal, '')) IN ('medio', '2') THEN 0.25
                WHEN lower(COALESCE(a.combustible_vegetal, '')) IN ('bajo', '1') THEN 0.10
                ELSE 0
              END
            + CASE
                WHEN a.distancia_perdida_bosque_m IS NOT NULL AND a.distancia_perdida_bosque_m <= 1000 THEN 0.35
                WHEN a.distancia_perdida_bosque_m IS NOT NULL AND a.distancia_perdida_bosque_m <= 3000 THEN 0.20
                ELSE 0
              END
        ),
        3
    ) AS indice_riesgo,
    r.geom,
    a.distancia_via_m,
    a.construcciones_500m,
    a.equipamientos_2km,
    a.distancia_equipamiento_m,
    a.clase_suelo,
    a.cobertura_vegetal,
    a.combustible_vegetal,
    a.distancia_perdida_bosque_m
FROM reporte_riesgo r
LEFT JOIN usuario u ON r.id_usuario = u.id_usuario
LEFT JOIN unidad_territorial t ON r.id_unidad = t.id_unidad
LEFT JOIN info_catastral_basica c ON r.id_reporte = c.id_reporte
LEFT JOIN variable_ambiental a ON r.id_reporte = a.id_reporte;

-- Reportes priorizados con lectura territorial.
CREATE OR REPLACE VIEW v_priorizacion_contexto AS
SELECT
    id_reporte,
    codigo_reporte,
    titulo,
    tipo_riesgo,
    severidad,
    estado,
    indice_riesgo,
    personas_expuestas,
    distancia_agua_m,
    distancia_via_m,
    construcciones_500m,
    equipamientos_2km,
    clase_suelo,
    cobertura_vegetal,
    combustible_vegetal,
    distancia_perdida_bosque_m,
    CASE
        WHEN indice_riesgo >= 2.5 THEN 'Atencion inmediata y verificacion prioritaria'
        WHEN indice_riesgo >= 1.8 THEN 'Revision tecnica prioritaria'
        WHEN indice_riesgo >= 1.0 THEN 'Monitoreo y validacion'
        ELSE 'Seguimiento preventivo'
    END AS recomendacion
FROM v_reportes_riesgo
ORDER BY indice_riesgo DESC, fecha_reporte DESC;

-- Consultas sugeridas:
-- SELECT * FROM v_contexto_resumen;
-- SELECT * FROM fn_actualizar_variables_contexto();
-- SELECT * FROM v_priorizacion_contexto LIMIT 20;

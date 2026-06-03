-- Proyecto final: actualizacion optimizada de contexto por lotes.
-- Ejecutar despues de 01, 03 y 04, cuando ctx_geometria y reporte_riesgo ya tienen datos.
-- Uso recomendado:
--   SELECT * FROM riesgo_chaira.v_contexto_pendiente;
--   SELECT riesgo_chaira.fn_actualizar_variables_contexto_lote(500, true);
-- Repetir la ultima consulta hasta que retorne 0.

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE SCHEMA IF NOT EXISTS riesgo_chaira;
SET search_path TO riesgo_chaira, public;

ALTER TABLE variable_ambiental
    ADD COLUMN IF NOT EXISTS contexto_actualizado boolean NOT NULL DEFAULT false;

CREATE INDEX IF NOT EXISTS variable_ambiental_contexto_actualizado_idx
    ON variable_ambiental (contexto_actualizado);

CREATE INDEX IF NOT EXISTS ctx_geometria_hidrografia_geom_gix
    ON ctx_geometria USING gist (geom)
    WHERE capa = 'hidrografia';

CREATE INDEX IF NOT EXISTS ctx_geometria_vias_geom_gix
    ON ctx_geometria USING gist (geom)
    WHERE capa = 'vias';

CREATE INDEX IF NOT EXISTS ctx_geometria_construcciones_geom_gix
    ON ctx_geometria USING gist (geom)
    WHERE capa = 'construcciones';

CREATE INDEX IF NOT EXISTS ctx_geometria_equipamientos_geom_gix
    ON ctx_geometria USING gist (geom)
    WHERE capa = 'equipamientos';

CREATE INDEX IF NOT EXISTS ctx_geometria_clase_suelo_geom_gix
    ON ctx_geometria USING gist (geom)
    WHERE capa IN ('clase_suelo', 'sector_urbano', 'sector_rural');

CREATE INDEX IF NOT EXISTS ctx_geometria_cobertura_vegetal_geom_gix
    ON ctx_geometria USING gist (geom)
    WHERE capa = 'cobertura_vegetal';

CREATE INDEX IF NOT EXISTS ctx_geometria_perdida_bosque_geom_gix
    ON ctx_geometria USING gist (geom)
    WHERE capa = 'perdida_bosque_2021_2025';

ANALYZE reporte_riesgo;
ANALYZE variable_ambiental;
ANALYZE ctx_geometria;

CREATE OR REPLACE VIEW v_contexto_pendiente AS
SELECT
    COUNT(*) FILTER (
        WHERE COALESCE(a.contexto_actualizado, false) = false
    ) AS reportes_pendientes,
    COUNT(*) FILTER (
        WHERE COALESCE(a.contexto_actualizado, false) = true
    ) AS reportes_con_contexto,
    COUNT(*) AS total_reportes
FROM reporte_riesgo r
LEFT JOIN variable_ambiental a ON r.id_reporte = a.id_reporte;

CREATE OR REPLACE FUNCTION fn_actualizar_variables_contexto_lote(
    p_limite integer DEFAULT 500,
    p_solo_pendientes boolean DEFAULT true
)
RETURNS integer AS $$
DECLARE
    v_total integer;
BEGIN
    WITH objetivo AS (
        SELECT r.id_reporte, r.geom
        FROM reporte_riesgo r
        LEFT JOIN variable_ambiental a ON r.id_reporte = a.id_reporte
        WHERE
            NOT p_solo_pendientes
            OR COALESCE(a.contexto_actualizado, false) = false
        ORDER BY r.id_reporte
        LIMIT p_limite
    ),
    calculo AS (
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
                  AND c.geom && ST_Expand(r.geom, 0.005)
                  AND ST_DWithin(r.geom::geography, c.geom::geography, 500)
            ) AS construcciones_500m,
            (
                SELECT COUNT(*)::integer
                FROM ctx_geometria c
                WHERE c.capa = 'equipamientos'
                  AND c.geom && ST_Expand(r.geom, 0.02)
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
                  AND c.geom && r.geom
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
                  AND c.geom && r.geom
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
                  AND c.geom && r.geom
                  AND ST_Intersects(c.geom, r.geom)
                LIMIT 1
            ) AS combustible_vegetal,
            (
                SELECT ROUND(ST_Distance(r.geom::geography, c.geom::geography)::numeric, 2)
                FROM ctx_geometria c
                WHERE c.capa = 'perdida_bosque_2021_2025'
                ORDER BY r.geom <-> c.geom
                LIMIT 1
            ) AS distancia_perdida_bosque_m
        FROM objetivo r
    )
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
        contexto_actualizado,
        fecha_calculo
    )
    SELECT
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
        true,
        now()
    FROM calculo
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
        contexto_actualizado = true,
        fecha_calculo = now();

    GET DIAGNOSTICS v_total = ROW_COUNT;
    RETURN v_total;
END;
$$ LANGUAGE plpgsql
SET search_path = riesgo_chaira, public;


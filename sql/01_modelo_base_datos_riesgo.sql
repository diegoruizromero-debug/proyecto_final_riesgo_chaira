-- Proyecto final: Gestion del riesgo territorial en Cartagena del Chaira
-- Modelo inicial de base de datos espacial para PostgreSQL/PostGIS.
-- Ejecutar sobre la base de datos del proyecto, no sobre una base de produccion.

CREATE EXTENSION IF NOT EXISTS postgis;

CREATE SCHEMA IF NOT EXISTS riesgo_chaira;
SET search_path TO riesgo_chaira, public;

-- Usuarios de la plataforma.
CREATE TABLE IF NOT EXISTS usuario (
    id_usuario bigserial PRIMARY KEY,
    nombre varchar(120) NOT NULL,
    correo varchar(180) NOT NULL UNIQUE,
    clave_hash text,
    rol varchar(20) NOT NULL DEFAULT 'usuario'
        CHECK (rol IN ('usuario', 'administrador')),
    activo boolean NOT NULL DEFAULT true,
    fecha_registro timestamp NOT NULL DEFAULT now()
);

-- Limites o unidades territoriales: municipio, vereda, centro poblado, zona.
CREATE TABLE IF NOT EXISTS unidad_territorial (
    id_unidad bigserial PRIMARY KEY,
    codigo_dane varchar(20),
    nombre varchar(160) NOT NULL,
    tipo varchar(40) NOT NULL
        CHECK (tipo IN ('municipio', 'vereda', 'centro_poblado', 'zona', 'otro')),
    fuente varchar(160),
    geom geometry(MultiPolygon, 4326) NOT NULL,
    fecha_carga timestamp NOT NULL DEFAULT now()
);

-- Reportes principales de riesgo levantados por usuarios.
CREATE TABLE IF NOT EXISTS reporte_riesgo (
    id_reporte bigserial PRIMARY KEY,
    id_usuario bigint REFERENCES usuario(id_usuario),
    id_unidad bigint REFERENCES unidad_territorial(id_unidad),
    codigo_reporte varchar(40) UNIQUE,
    titulo varchar(180) NOT NULL,
    descripcion text,
    tipo_riesgo varchar(40) NOT NULL
        CHECK (tipo_riesgo IN (
            'inundacion',
            'incendio',
            'deforestacion',
            'erosion',
            'movimiento_masa',
            'ocupacion_vulnerable',
            'contaminacion',
            'otro'
        )),
    severidad varchar(20) NOT NULL DEFAULT 'media'
        CHECK (severidad IN ('baja', 'media', 'alta', 'critica')),
    estado varchar(25) NOT NULL DEFAULT 'registrado'
        CHECK (estado IN ('registrado', 'en_revision', 'validado', 'descartado', 'cerrado')),
    geom geometry(Point, 4326) NOT NULL,
    fecha_reporte timestamp NOT NULL DEFAULT now(),
    fecha_actualizacion timestamp NOT NULL DEFAULT now()
);

-- Informacion catastral basica asociada a un reporte.
-- Para el prototipo puede ser ingresada manualmente por formulario.
CREATE TABLE IF NOT EXISTS info_catastral_basica (
    id_catastral bigserial PRIMARY KEY,
    id_reporte bigint NOT NULL UNIQUE REFERENCES reporte_riesgo(id_reporte) ON DELETE CASCADE,
    codigo_predial varchar(80),
    uso_suelo varchar(80),
    tipo_construccion varchar(80),
    numero_pisos integer CHECK (numero_pisos IS NULL OR numero_pisos >= 0),
    material_predominante varchar(80),
    ocupacion varchar(80),
    personas_expuestas integer CHECK (personas_expuestas IS NULL OR personas_expuestas >= 0),
    estado_predio varchar(80),
    observacion text
);

-- Resultados ambientales calculados desde capas de Earth Engine/PostGIS.
CREATE TABLE IF NOT EXISTS variable_ambiental (
    id_variable bigserial PRIMARY KEY,
    id_reporte bigint NOT NULL UNIQUE REFERENCES reporte_riesgo(id_reporte) ON DELETE CASCADE,
    distancia_agua_m numeric(12, 2),
    pendiente_grados numeric(8, 3),
    precipitacion_mm numeric(10, 2),
    perdida_bosque_anio integer,
    distancia_foco_calor_m numeric(12, 2),
    cantidad_focos_5km integer,
    indice_ambiental numeric(6, 3),
    fecha_calculo timestamp NOT NULL DEFAULT now()
);

-- Metadatos de capas ambientales procesadas o exportadas desde Google Earth Engine.
CREATE TABLE IF NOT EXISTS capa_ambiental_gee (
    id_capa bigserial PRIMARY KEY,
    nombre varchar(160) NOT NULL,
    variable varchar(60) NOT NULL
        CHECK (variable IN ('deforestacion', 'agua', 'precipitacion', 'pendiente', 'incendios', 'otra')),
    fuente varchar(180) NOT NULL,
    periodo varchar(80),
    descripcion text,
    ruta_archivo text,
    url_fuente text,
    geom_cobertura geometry(MultiPolygon, 4326),
    fecha_procesamiento timestamp NOT NULL DEFAULT now()
);

-- Zonas resultado del analisis territorial.
CREATE TABLE IF NOT EXISTS zona_riesgo (
    id_zona bigserial PRIMARY KEY,
    nombre varchar(160),
    nivel_riesgo varchar(20) NOT NULL
        CHECK (nivel_riesgo IN ('bajo', 'medio', 'alto', 'critico')),
    indice_riesgo numeric(6, 3) NOT NULL,
    criterio text,
    geom geometry(MultiPolygon, 4326) NOT NULL,
    fecha_generacion timestamp NOT NULL DEFAULT now()
);

-- Relacion entre zonas generadas y reportes incluidos dentro de ellas.
CREATE TABLE IF NOT EXISTS zona_reporte (
    id_zona bigint NOT NULL REFERENCES zona_riesgo(id_zona) ON DELETE CASCADE,
    id_reporte bigint NOT NULL REFERENCES reporte_riesgo(id_reporte) ON DELETE CASCADE,
    criterio_asignacion varchar(120),
    fecha_asignacion timestamp NOT NULL DEFAULT now(),
    PRIMARY KEY (id_zona, id_reporte)
);

-- Archivos o evidencias asociadas al reporte.
CREATE TABLE IF NOT EXISTS evidencia_reporte (
    id_evidencia bigserial PRIMARY KEY,
    id_reporte bigint NOT NULL REFERENCES reporte_riesgo(id_reporte) ON DELETE CASCADE,
    tipo_archivo varchar(30) DEFAULT 'imagen'
        CHECK (tipo_archivo IN ('imagen', 'documento', 'video', 'otro')),
    ruta_archivo text NOT NULL,
    descripcion text,
    fecha_carga timestamp NOT NULL DEFAULT now()
);

-- Historial de acciones administrativas sobre reportes.
CREATE TABLE IF NOT EXISTS historial_reporte (
    id_historial bigserial PRIMARY KEY,
    id_reporte bigint NOT NULL REFERENCES reporte_riesgo(id_reporte) ON DELETE CASCADE,
    id_admin bigint REFERENCES usuario(id_usuario),
    accion varchar(60) NOT NULL,
    campo_modificado varchar(80),
    valor_anterior text,
    valor_nuevo text,
    observacion text,
    fecha_accion timestamp NOT NULL DEFAULT now()
);

-- Indices espaciales y de consulta.
CREATE INDEX IF NOT EXISTS unidad_territorial_geom_gix
    ON unidad_territorial USING gist (geom);

CREATE INDEX IF NOT EXISTS reporte_riesgo_geom_gix
    ON reporte_riesgo USING gist (geom);

CREATE INDEX IF NOT EXISTS reporte_riesgo_tipo_idx
    ON reporte_riesgo (tipo_riesgo);

CREATE INDEX IF NOT EXISTS reporte_riesgo_estado_idx
    ON reporte_riesgo (estado);

CREATE INDEX IF NOT EXISTS reporte_riesgo_severidad_idx
    ON reporte_riesgo (severidad);

CREATE INDEX IF NOT EXISTS zona_riesgo_geom_gix
    ON zona_riesgo USING gist (geom);

CREATE INDEX IF NOT EXISTS zona_reporte_reporte_idx
    ON zona_reporte (id_reporte);

CREATE INDEX IF NOT EXISTS capa_ambiental_gee_geom_gix
    ON capa_ambiental_gee USING gist (geom_cobertura);

-- Funcion auxiliar para mantener fecha_actualizacion.
CREATE OR REPLACE FUNCTION fn_actualizar_fecha_reporte()
RETURNS trigger AS $$
BEGIN
    NEW.fecha_actualizacion = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_actualizar_fecha_reporte ON reporte_riesgo;
CREATE TRIGGER trg_actualizar_fecha_reporte
BEFORE UPDATE ON reporte_riesgo
FOR EACH ROW
EXECUTE FUNCTION fn_actualizar_fecha_reporte();

-- Funcion simple de prototipo para calcular indice de riesgo.
-- Escala sugerida: 0 bajo, 1 medio, 2 alto, 3 critico.
CREATE OR REPLACE FUNCTION fn_calcular_indice_riesgo(
    p_severidad text,
    p_distancia_agua_m numeric,
    p_pendiente_grados numeric,
    p_cantidad_focos_5km integer,
    p_perdida_bosque_anio integer
)
RETURNS numeric AS $$
DECLARE
    v_indice numeric := 0;
BEGIN
    v_indice := v_indice +
        CASE p_severidad
            WHEN 'baja' THEN 0.25
            WHEN 'media' THEN 0.75
            WHEN 'alta' THEN 1.25
            WHEN 'critica' THEN 1.75
            ELSE 0
        END;

    IF p_distancia_agua_m IS NOT NULL AND p_distancia_agua_m <= 500 THEN
        v_indice := v_indice + 0.50;
    END IF;

    IF p_pendiente_grados IS NOT NULL AND p_pendiente_grados >= 15 THEN
        v_indice := v_indice + 0.35;
    END IF;

    IF p_cantidad_focos_5km IS NOT NULL AND p_cantidad_focos_5km > 0 THEN
        v_indice := v_indice + LEAST(0.60, p_cantidad_focos_5km * 0.10);
    END IF;

    IF p_perdida_bosque_anio IS NOT NULL THEN
        v_indice := v_indice + 0.40;
    END IF;

    RETURN ROUND(LEAST(v_indice, 3.0), 3);
END;
$$ LANGUAGE plpgsql;

-- Vista de consulta para la interfaz web.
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
    fn_calcular_indice_riesgo(
        r.severidad,
        a.distancia_agua_m,
        a.pendiente_grados,
        a.cantidad_focos_5km,
        a.perdida_bosque_anio
    ) AS indice_riesgo,
    r.geom
FROM reporte_riesgo r
LEFT JOIN usuario u ON r.id_usuario = u.id_usuario
LEFT JOIN unidad_territorial t ON r.id_unidad = t.id_unidad
LEFT JOIN info_catastral_basica c ON r.id_reporte = c.id_reporte
LEFT JOIN variable_ambiental a ON r.id_reporte = a.id_reporte;

-- Datos iniciales opcionales para pruebas de roles.
INSERT INTO usuario (nombre, correo, rol)
VALUES
    ('Usuario Demo', 'usuario.demo@riesgo.local', 'usuario'),
    ('Administrador Demo', 'admin.demo@riesgo.local', 'administrador')
ON CONFLICT (correo) DO NOTHING;

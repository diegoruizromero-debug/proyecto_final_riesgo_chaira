-- Datos de prueba para el prototipo de riesgo territorial.
-- Estos datos son sinteticos y sirven para validar la plataforma.
-- No reemplazan datos oficiales de Cartagena del Chaira.

SET search_path TO riesgo_chaira, public;

-- Unidad territorial simplificada para pruebas.
INSERT INTO unidad_territorial (
    codigo_dane,
    nombre,
    tipo,
    fuente,
    geom
)
VALUES (
    '18150',
    'Cartagena del Chaira',
    'municipio',
    'Poligono sintetico de prueba para prototipo',
    ST_Multi(
        ST_GeomFromText(
            'POLYGON((
                -75.25 0.85,
                -74.25 0.85,
                -74.25 1.75,
                -75.25 1.75,
                -75.25 0.85
            ))',
            4326
        )
    )
)
ON CONFLICT DO NOTHING;

-- Usuarios de prueba adicionales.
INSERT INTO usuario (nombre, correo, rol)
VALUES
    ('Lider comunitario rural', 'lider.rural@riesgo.local', 'usuario'),
    ('Tecnico gestion riesgo', 'tecnico.riesgo@riesgo.local', 'administrador')
ON CONFLICT (correo) DO NOTHING;

-- Reportes sinteticos.
WITH u AS (
    SELECT id_usuario, correo
    FROM usuario
),
t AS (
    SELECT id_unidad
    FROM unidad_territorial
    WHERE nombre = 'Cartagena del Chaira'
    LIMIT 1
)
INSERT INTO reporte_riesgo (
    id_usuario,
    id_unidad,
    codigo_reporte,
    titulo,
    descripcion,
    tipo_riesgo,
    severidad,
    estado,
    geom
)
VALUES
    (
        (SELECT id_usuario FROM u WHERE correo = 'usuario.demo@riesgo.local'),
        (SELECT id_unidad FROM t),
        'REP-CHAIRA-001',
        'Posible afectacion por cercania a cauce',
        'Reporte de vivienda rural cercana a zona de inundacion estacional.',
        'inundacion',
        'alta',
        'registrado',
        ST_SetSRID(ST_MakePoint(-74.8460, 1.3350), 4326)
    ),
    (
        (SELECT id_usuario FROM u WHERE correo = 'lider.rural@riesgo.local'),
        (SELECT id_unidad FROM t),
        'REP-CHAIRA-002',
        'Quema o foco de calor cercano a cobertura vegetal',
        'Comunidad reporta humo y posible quema en zona rural.',
        'incendio',
        'critica',
        'en_revision',
        ST_SetSRID(ST_MakePoint(-74.9200, 1.4200), 4326)
    ),
    (
        (SELECT id_usuario FROM u WHERE correo = 'usuario.demo@riesgo.local'),
        (SELECT id_unidad FROM t),
        'REP-CHAIRA-003',
        'Perdida reciente de cobertura boscosa',
        'Zona con cambios visibles de cobertura vegetal y apertura de caminos.',
        'deforestacion',
        'alta',
        'validado',
        ST_SetSRID(ST_MakePoint(-74.7000, 1.2100), 4326)
    ),
    (
        (SELECT id_usuario FROM u WHERE correo = 'lider.rural@riesgo.local'),
        (SELECT id_unidad FROM t),
        'REP-CHAIRA-004',
        'Ocupacion vulnerable en zona rural dispersa',
        'Predio reportado con baja accesibilidad y condiciones vulnerables.',
        'ocupacion_vulnerable',
        'media',
        'registrado',
        ST_SetSRID(ST_MakePoint(-75.0300, 1.1200), 4326)
    )
ON CONFLICT (codigo_reporte) DO NOTHING;

-- Informacion catastral basica sintetica.
INSERT INTO info_catastral_basica (
    id_reporte,
    codigo_predial,
    uso_suelo,
    tipo_construccion,
    numero_pisos,
    material_predominante,
    ocupacion,
    personas_expuestas,
    estado_predio,
    observacion
)
SELECT
    r.id_reporte,
    datos.codigo_predial,
    datos.uso_suelo,
    datos.tipo_construccion,
    datos.numero_pisos,
    datos.material_predominante,
    datos.ocupacion,
    datos.personas_expuestas,
    datos.estado_predio,
    datos.observacion
FROM reporte_riesgo r
JOIN (
    VALUES
        ('REP-CHAIRA-001', '18150-0001-PRUEBA', 'rural residencial', 'vivienda dispersa', 1, 'madera', 'habitado', 5, 'regular', 'Dato de prueba.'),
        ('REP-CHAIRA-002', '18150-0002-PRUEBA', 'rural productivo', 'infraestructura agropecuaria', 1, 'mixto', 'temporal', 2, 'regular', 'Dato de prueba.'),
        ('REP-CHAIRA-003', '18150-0003-PRUEBA', 'rural forestal', 'sin construccion', 0, 'no aplica', 'sin ocupacion permanente', 0, 'no aplica', 'Dato de prueba.'),
        ('REP-CHAIRA-004', '18150-0004-PRUEBA', 'rural residencial', 'vivienda dispersa', 1, 'madera', 'habitado', 4, 'vulnerable', 'Dato de prueba.')
) AS datos(
    codigo_reporte,
    codigo_predial,
    uso_suelo,
    tipo_construccion,
    numero_pisos,
    material_predominante,
    ocupacion,
    personas_expuestas,
    estado_predio,
    observacion
) ON r.codigo_reporte = datos.codigo_reporte
ON CONFLICT (id_reporte) DO NOTHING;

-- Variables ambientales sinteticas.
INSERT INTO variable_ambiental (
    id_reporte,
    distancia_agua_m,
    pendiente_grados,
    precipitacion_mm,
    perdida_bosque_anio,
    distancia_foco_calor_m,
    cantidad_focos_5km,
    indice_ambiental
)
SELECT
    r.id_reporte,
    datos.distancia_agua_m,
    datos.pendiente_grados,
    datos.precipitacion_mm,
    datos.perdida_bosque_anio,
    datos.distancia_foco_calor_m,
    datos.cantidad_focos_5km,
    datos.indice_ambiental
FROM reporte_riesgo r
JOIN (
    VALUES
        ('REP-CHAIRA-001', 180.00, 4.200, 18.50, NULL, 4500.00, 0, 1.20),
        ('REP-CHAIRA-002', 1600.00, 8.500, 6.10, 2023, 220.00, 7, 2.70),
        ('REP-CHAIRA-003', 950.00, 11.300, 9.80, 2024, 1800.00, 2, 2.10),
        ('REP-CHAIRA-004', 720.00, 16.000, 14.20, NULL, 6200.00, 0, 1.35)
) AS datos(
    codigo_reporte,
    distancia_agua_m,
    pendiente_grados,
    precipitacion_mm,
    perdida_bosque_anio,
    distancia_foco_calor_m,
    cantidad_focos_5km,
    indice_ambiental
) ON r.codigo_reporte = datos.codigo_reporte
ON CONFLICT (id_reporte) DO NOTHING;

-- Metadatos de capas ambientales planeadas.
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
        'Perdida de bosque',
        'deforestacion',
        'Hansen Global Forest Change',
        '2000-2025',
        'Capa propuesta para identificar perdida historica de cobertura boscosa.',
        'gee/deforestacion_hansen_cartagena_chaira.geojson',
        'https://storage.googleapis.com/earthenginepartners-hansen/GFC-2025-v1.13/download.html'
    ),
    (
        'Agua superficial',
        'agua',
        'JRC Global Surface Water',
        'historico',
        'Capa propuesta para identificar agua superficial y cercania a cuerpos de agua.',
        'gee/agua_jrc_cartagena_chaira.geojson',
        'https://developers.google.com/earth-engine/datasets/catalog/JRC_GSW1_4_Metadata'
    ),
    (
        'Focos de calor',
        'incendios',
        'FIRMS / VIIRS',
        'reciente',
        'Capa propuesta para analizar focos de calor e incendios.',
        'gee/focos_calor_cartagena_chaira.geojson',
        'https://developers.google.com/earth-engine/datasets/catalog/FIRMS'
    )
ON CONFLICT DO NOTHING;

-- Historial administrativo sintetico.
INSERT INTO historial_reporte (
    id_reporte,
    id_admin,
    accion,
    campo_modificado,
    valor_anterior,
    valor_nuevo,
    observacion
)
SELECT
    r.id_reporte,
    a.id_usuario,
    'validacion inicial',
    'estado',
    'registrado',
    r.estado,
    'Registro de prueba para validar el historial administrativo.'
FROM reporte_riesgo r
CROSS JOIN (
    SELECT id_usuario
    FROM usuario
    WHERE correo = 'admin.demo@riesgo.local'
    LIMIT 1
) a
WHERE r.codigo_reporte IN ('REP-CHAIRA-002', 'REP-CHAIRA-003')
ON CONFLICT DO NOTHING;

-- Consultas sugeridas de verificacion.
-- SELECT COUNT(*) AS total_reportes FROM reporte_riesgo;
-- SELECT tipo_riesgo, COUNT(*) FROM reporte_riesgo GROUP BY tipo_riesgo ORDER BY tipo_riesgo;
-- SELECT * FROM v_reportes_riesgo ORDER BY id_reporte;

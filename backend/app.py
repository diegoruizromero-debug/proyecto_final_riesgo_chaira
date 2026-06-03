import os
from datetime import datetime
from contextlib import closing

from flask import Flask, jsonify, request
from flask_cors import CORS
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
import psycopg2
import psycopg2.extras
from werkzeug.security import check_password_hash, generate_password_hash


DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "5432")),
    "dbname": os.getenv("DB_NAME", "riesgo_chaira"),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD", "postgres"),
}


app = Flask(__name__)
CORS(app)
auth_serializer = URLSafeTimedSerializer(os.getenv("SECRET_KEY", "riesgo-chaira-dev-key"))
AUTH_MAX_AGE_SECONDS = 8 * 60 * 60


def get_connection():
    return psycopg2.connect(**DB_CONFIG)


def row_to_dict(row):
    return dict(row) if row is not None else None


def int_arg(nombre, default, minimo=1, maximo=5000):
    try:
        valor = int(request.args.get(nombre, default))
    except (TypeError, ValueError):
        valor = default
    return max(minimo, min(valor, maximo))


def ensure_demo_passwords(cur):
    demo_users = {
        "usuario.demo@riesgo.local": "usuario123",
        "lider.rural@riesgo.local": "usuario123",
        "admin.demo@riesgo.local": "admin123",
        "tecnico.riesgo@riesgo.local": "admin123",
    }
    for correo, clave in demo_users.items():
        cur.execute(
            """
            UPDATE riesgo_chaira.usuario
            SET clave_hash = %s
            WHERE correo = %s
              AND (clave_hash IS NULL OR clave_hash = '');
            """,
            [generate_password_hash(clave), correo],
        )


def get_current_user(required_role=None):
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return None, (jsonify({"ok": False, "error": "Debe iniciar sesion."}), 401)

    token = auth_header.replace("Bearer ", "", 1).strip()
    try:
        payload = auth_serializer.loads(token, max_age=AUTH_MAX_AGE_SECONDS)
    except SignatureExpired:
        return None, (jsonify({"ok": False, "error": "La sesion expiro. Inicie sesion nuevamente."}), 401)
    except BadSignature:
        return None, (jsonify({"ok": False, "error": "Sesion invalida."}), 401)

    with closing(get_connection()) as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id_usuario, nombre, correo, rol, activo
                FROM riesgo_chaira.usuario
                WHERE id_usuario = %s
                  AND activo = true;
                """,
                [payload.get("id_usuario")],
            )
            user = cur.fetchone()

    if not user:
        return None, (jsonify({"ok": False, "error": "Usuario no encontrado o inactivo."}), 401)

    if required_role and user["rol"] != required_role:
        return None, (jsonify({"ok": False, "error": "No tiene permisos para esta accion."}), 403)

    return row_to_dict(user), None


@app.route("/")
def index():
    return jsonify(
        {
            "nombre": "API Riesgo Territorial Cartagena del Chaira",
            "estado": "activa",
            "rutas": [
                "/api/health",
                "/api/auth/login",
                "/api/reportes",
                "/api/reportes_geojson",
                "/api/resumen",
                "/api/contexto/resumen",
                "/api/admin/usuarios_activos",
                "/api/admin/tendencia_categoria",
            ],
        }
    )


@app.route("/api/health")
def health():
    try:
        with closing(get_connection()) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT current_database(), version();")
                database, version = cur.fetchone()
        return jsonify({"ok": True, "database": database, "version": version})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.route("/api/auth/login", methods=["POST"])
def login():
    data = request.get_json(force=True)
    correo = data.get("correo")
    clave = data.get("clave")

    if not correo or not clave:
        return jsonify({"ok": False, "error": "Correo y contrasena son obligatorios."}), 400

    with closing(get_connection()) as conn:
        with conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                ensure_demo_passwords(cur)
                cur.execute(
                    """
                    SELECT id_usuario, nombre, correo, rol, activo, clave_hash
                    FROM riesgo_chaira.usuario
                    WHERE correo = %s
                    LIMIT 1;
                    """,
                    [correo],
                )
                user = cur.fetchone()

    if not user or not user["activo"] or not user["clave_hash"] or not check_password_hash(user["clave_hash"], clave):
        return jsonify({"ok": False, "error": "Credenciales incorrectas."}), 401

    token = auth_serializer.dumps({"id_usuario": user["id_usuario"], "rol": user["rol"]})
    return jsonify(
        {
            "ok": True,
            "token": token,
            "usuario": {
                "id_usuario": user["id_usuario"],
                "nombre": user["nombre"],
                "correo": user["correo"],
                "rol": user["rol"],
            },
        }
    )


@app.route("/api/reportes")
def reportes():
    tipo = request.args.get("tipo")
    estado = request.args.get("estado")
    severidad = request.args.get("severidad")
    limite = int_arg("limite", 1200)

    filtros = []
    valores = []
    if tipo:
        filtros.append("tipo_riesgo = %s")
        valores.append(tipo)
    if estado:
        filtros.append("estado = %s")
        valores.append(estado)
    if severidad:
        filtros.append("severidad = %s")
        valores.append(severidad)

    where_sql = ""
    if filtros:
        where_sql = "WHERE " + " AND ".join(filtros)

    sql = f"""
        SELECT
            id_reporte,
            codigo_reporte,
            titulo,
            tipo_riesgo,
            severidad,
            estado,
            fecha_reporte,
            usuario_nombre,
            unidad_territorial,
            codigo_predial,
            uso_suelo,
            personas_expuestas,
            distancia_agua_m,
            pendiente_grados,
            precipitacion_mm,
            perdida_bosque_anio,
            distancia_foco_calor_m,
            cantidad_focos_5km,
            distancia_via_m,
            construcciones_500m,
            equipamientos_2km,
            distancia_equipamiento_m,
            clase_suelo,
            cobertura_vegetal,
            combustible_vegetal,
            distancia_perdida_bosque_m,
            indice_riesgo,
            ST_Y(geom) AS latitud,
            ST_X(geom) AS longitud
        FROM riesgo_chaira.v_reportes_riesgo
        {where_sql}
        ORDER BY indice_riesgo DESC NULLS LAST, id_reporte DESC
        LIMIT %s;
    """
    valores.append(limite)

    with closing(get_connection()) as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, valores)
            data = [row_to_dict(row) for row in cur.fetchall()]

    return jsonify(data)


@app.route("/api/reportes", methods=["POST"])
def crear_reporte():
    current_user, auth_error = get_current_user()
    if auth_error:
        return auth_error

    data = request.get_json(force=True)
    requeridos = ["titulo", "tipo_riesgo", "severidad", "latitud", "longitud"]
    faltantes = [campo for campo in requeridos if data.get(campo) in (None, "")]
    if faltantes:
        return jsonify({"ok": False, "error": f"Faltan campos: {', '.join(faltantes)}"}), 400

    codigo_reporte = data.get("codigo_reporte") or f"REP-CHAIRA-{datetime.utcnow():%Y%m%d%H%M%S}"

    with closing(get_connection()) as conn:
        with conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT id_unidad
                    FROM riesgo_chaira.unidad_territorial
                    WHERE nombre = 'Cartagena del Chaira'
                    LIMIT 1;
                    """
                )
                unidad = cur.fetchone()

                cur.execute(
                    """
                    INSERT INTO riesgo_chaira.reporte_riesgo (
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
                    VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s,
                        ST_SetSRID(ST_MakePoint(%s, %s), 4326)
                    )
                    RETURNING id_reporte, codigo_reporte;
                    """,
                    [
                        current_user["id_usuario"],
                        unidad["id_unidad"] if unidad else None,
                        codigo_reporte,
                        data["titulo"],
                        data.get("descripcion"),
                        data["tipo_riesgo"],
                        data["severidad"],
                        data.get("estado", "registrado"),
                        data["longitud"],
                        data["latitud"],
                    ],
                )
                reporte = cur.fetchone()

                cur.execute(
                    """
                    INSERT INTO riesgo_chaira.info_catastral_basica (
                        id_reporte,
                        codigo_predial,
                        uso_suelo,
                        tipo_construccion,
                        personas_expuestas,
                        observacion
                    )
                    VALUES (%s, %s, %s, %s, %s, %s);
                    """,
                    [
                        reporte["id_reporte"],
                        data.get("codigo_predial"),
                        data.get("uso_suelo"),
                        data.get("tipo_construccion"),
                        data.get("personas_expuestas"),
                        data.get("observacion_catastral"),
                    ],
                )

                cur.execute(
                    """
                    INSERT INTO riesgo_chaira.variable_ambiental (
                        id_reporte,
                        distancia_agua_m,
                        pendiente_grados,
                        precipitacion_mm,
                        perdida_bosque_anio,
                        distancia_foco_calor_m,
                        cantidad_focos_5km,
                        indice_ambiental
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
                    """,
                    [
                        reporte["id_reporte"],
                        data.get("distancia_agua_m"),
                        data.get("pendiente_grados"),
                        data.get("precipitacion_mm"),
                        data.get("perdida_bosque_anio"),
                        data.get("distancia_foco_calor_m"),
                        data.get("cantidad_focos_5km"),
                        data.get("indice_ambiental"),
                    ],
                )

    return jsonify({"ok": True, "reporte": row_to_dict(reporte)}), 201


@app.route("/api/reportes/<int:id_reporte>", methods=["PATCH"])
def actualizar_reporte(id_reporte):
    current_user, auth_error = get_current_user(required_role="administrador")
    if auth_error:
        return auth_error

    data = request.get_json(force=True)
    campos_permitidos = ["titulo", "descripcion", "tipo_riesgo", "severidad", "estado"]
    cambios = {campo: data[campo] for campo in campos_permitidos if campo in data}
    if not cambios:
        return jsonify({"ok": False, "error": "No se recibieron campos para actualizar."}), 400

    set_sql = ", ".join([f"{campo} = %s" for campo in cambios])
    valores = list(cambios.values()) + [id_reporte]

    with closing(get_connection()) as conn:
        with conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT *
                    FROM riesgo_chaira.reporte_riesgo
                    WHERE id_reporte = %s;
                    """,
                    [id_reporte],
                )
                anterior = cur.fetchone()
                if not anterior:
                    return jsonify({"ok": False, "error": "Reporte no encontrado."}), 404

                cur.execute(
                    f"""
                    UPDATE riesgo_chaira.reporte_riesgo
                    SET {set_sql}
                    WHERE id_reporte = %s
                    RETURNING id_reporte, codigo_reporte;
                    """,
                    valores,
                )
                actualizado = cur.fetchone()

                for campo, nuevo_valor in cambios.items():
                    cur.execute(
                        """
                        INSERT INTO riesgo_chaira.historial_reporte (
                            id_reporte,
                            id_admin,
                            accion,
                            campo_modificado,
                            valor_anterior,
                            valor_nuevo,
                            observacion
                        )
                        VALUES (%s, %s, 'actualizacion administrativa', %s, %s, %s, %s);
                        """,
                        [
                            id_reporte,
                            current_user["id_usuario"],
                            campo,
                            str(anterior[campo]) if anterior[campo] is not None else None,
                            str(nuevo_valor) if nuevo_valor is not None else None,
                            data.get("observacion_admin", "Cambio realizado desde la interfaz administrativa."),
                        ],
                    )

    return jsonify({"ok": True, "reporte": row_to_dict(actualizado)})


@app.route("/api/reportes/<int:id_reporte>", methods=["DELETE"])
def eliminar_reporte(id_reporte):
    current_user, auth_error = get_current_user(required_role="administrador")
    if auth_error:
        return auth_error

    with closing(get_connection()) as conn:
        with conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    """
                    DELETE FROM riesgo_chaira.reporte_riesgo
                    WHERE id_reporte = %s
                    RETURNING id_reporte, codigo_reporte;
                    """,
                    [id_reporte],
                )
                eliminado = cur.fetchone()

    if not eliminado:
        return jsonify({"ok": False, "error": "Reporte no encontrado."}), 404

    return jsonify({"ok": True, "reporte": row_to_dict(eliminado)})


@app.route("/api/reportes_geojson")
def reportes_geojson():
    tipo = request.args.get("tipo")
    estado = request.args.get("estado")
    severidad = request.args.get("severidad")
    limite = int_arg("limite", 1200)

    filtros = []
    valores = []
    if tipo:
        filtros.append("tipo_riesgo = %s")
        valores.append(tipo)
    if estado:
        filtros.append("estado = %s")
        valores.append(estado)
    if severidad:
        filtros.append("severidad = %s")
        valores.append(severidad)

    where_sql = ""
    if filtros:
        where_sql = "WHERE " + " AND ".join(filtros)

    sql = f"""
        SELECT json_build_object(
            'type', 'FeatureCollection',
            'features', COALESCE(json_agg(feature), '[]'::json)
        )
        FROM (
            SELECT json_build_object(
                'type', 'Feature',
                'geometry', ST_AsGeoJSON(geom)::json,
                'properties', json_build_object(
                    'id_reporte', id_reporte,
                    'codigo_reporte', codigo_reporte,
                    'titulo', titulo,
                    'tipo_riesgo', tipo_riesgo,
                    'severidad', severidad,
                    'estado', estado,
                    'fecha_reporte', fecha_reporte,
                    'usuario_nombre', usuario_nombre,
                    'unidad_territorial', unidad_territorial,
                    'codigo_predial', codigo_predial,
                    'uso_suelo', uso_suelo,
                    'personas_expuestas', personas_expuestas,
                    'distancia_agua_m', distancia_agua_m,
                    'pendiente_grados', pendiente_grados,
                    'precipitacion_mm', precipitacion_mm,
                    'perdida_bosque_anio', perdida_bosque_anio,
                    'distancia_foco_calor_m', distancia_foco_calor_m,
                    'cantidad_focos_5km', cantidad_focos_5km,
                    'distancia_via_m', distancia_via_m,
                    'construcciones_500m', construcciones_500m,
                    'equipamientos_2km', equipamientos_2km,
                    'distancia_equipamiento_m', distancia_equipamiento_m,
                    'clase_suelo', clase_suelo,
                    'cobertura_vegetal', cobertura_vegetal,
                    'combustible_vegetal', combustible_vegetal,
                    'distancia_perdida_bosque_m', distancia_perdida_bosque_m,
                    'indice_riesgo', indice_riesgo
                )
            ) AS feature
            FROM riesgo_chaira.v_reportes_riesgo
            {where_sql}
            ORDER BY indice_riesgo DESC NULLS LAST, id_reporte DESC
            LIMIT %s
        ) features;
    """
    valores.append(limite)

    with closing(get_connection()) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, valores)
            geojson = cur.fetchone()[0]

    return jsonify(geojson)


@app.route("/api/resumen")
def resumen():
    queries = {
        "por_tipo": """
            SELECT tipo_riesgo AS categoria, COUNT(*) AS total
            FROM riesgo_chaira.reporte_riesgo
            GROUP BY tipo_riesgo
            ORDER BY tipo_riesgo;
        """,
        "por_severidad": """
            SELECT severidad AS categoria, COUNT(*) AS total
            FROM riesgo_chaira.reporte_riesgo
            GROUP BY severidad
            ORDER BY severidad;
        """,
        "por_estado": """
            SELECT estado AS categoria, COUNT(*) AS total
            FROM riesgo_chaira.reporte_riesgo
            GROUP BY estado
            ORDER BY estado;
        """,
        "exposicion_estimada": """
            SELECT
                COALESCE(
                    SUM(
                        GREATEST(
                            COALESCE(personas_expuestas, 0),
                            COALESCE(construcciones_500m, 0) * 4
                        )
                    ),
                    0
                )::integer AS total
            FROM riesgo_chaira.v_reportes_riesgo;
        """,
    }

    result = {}
    with closing(get_connection()) as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            for key, sql in queries.items():
                cur.execute(sql)
                if key == "exposicion_estimada":
                    result[key] = cur.fetchone()["total"]
                else:
                    result[key] = [row_to_dict(row) for row in cur.fetchall()]

            cur.execute("SELECT COUNT(*) AS total FROM riesgo_chaira.reporte_riesgo;")
            result["total_reportes"] = cur.fetchone()["total"]

    return jsonify(result)


@app.route("/api/priorizacion")
def priorizacion():
    limite = int_arg("limite", 20, minimo=1, maximo=100)
    sql = """
        SELECT
            p.id_reporte,
            p.codigo_reporte,
            p.titulo,
            p.tipo_riesgo,
            p.severidad,
            p.estado,
            p.indice_riesgo,
            p.personas_expuestas,
            p.distancia_agua_m,
            p.distancia_via_m,
            p.construcciones_500m,
            p.equipamientos_2km,
            p.clase_suelo,
            p.cobertura_vegetal,
            p.combustible_vegetal,
            p.distancia_perdida_bosque_m,
            p.recomendacion,
            GREATEST(
                COALESCE(p.personas_expuestas, 0),
                COALESCE(p.construcciones_500m, 0) * 4
            )::integer AS exposicion_estimada,
            ST_Y(r.geom) AS latitud,
            ST_X(r.geom) AS longitud
        FROM riesgo_chaira.v_priorizacion_contexto p
        JOIN riesgo_chaira.v_reportes_riesgo r ON p.id_reporte = r.id_reporte
        ORDER BY p.indice_riesgo DESC NULLS LAST, p.id_reporte DESC
        LIMIT %s;
    """
    with closing(get_connection()) as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, [limite])
            data = [row_to_dict(row) for row in cur.fetchall()]
    return jsonify(data)


@app.route("/api/contexto/capas")
def contexto_capas():
    capa = request.args.get("capa")
    limite = int_arg("limite", 2000)
    capas_permitidas = {
        "limite_municipal",
        "clase_suelo",
        "sector_rural",
        "sector_urbano",
        "vias",
        "hidrografia",
        "construcciones",
        "equipamientos",
        "focos_calor_firms",
        "focos_calor_firms_2024_2026",
        "perdida_bosque_2021_2025",
        "cobertura_vegetal",
    }
    if capa not in capas_permitidas:
        return jsonify({"ok": False, "error": "Capa no permitida o no especificada."}), 400

    sql = """
        SELECT json_build_object(
            'type', 'FeatureCollection',
            'features', COALESCE(json_agg(feature), '[]'::json)
        )
        FROM (
            SELECT json_build_object(
                'type', 'Feature',
                'geometry', ST_AsGeoJSON(geom)::json,
                'properties', propiedades || jsonb_build_object(
                    'id_contexto', id_contexto,
                    'capa', capa,
                    'fuente_archivo', fuente_archivo
                )
            ) AS feature
            FROM riesgo_chaira.ctx_geometria
            WHERE capa = %s
            ORDER BY id_contexto
            LIMIT %s
        ) features;
    """
    with closing(get_connection()) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, [capa, limite])
            geojson = cur.fetchone()[0]
    return jsonify(geojson)


@app.route("/api/contexto/resumen")
def contexto_resumen():
    try:
        with closing(get_connection()) as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT capa, total_elementos
                    FROM riesgo_chaira.v_contexto_resumen
                    ORDER BY capa;
                    """
                )
                data = [row_to_dict(row) for row in cur.fetchall()]
        return jsonify(data)
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.route("/api/admin/usuarios_activos")
def usuarios_activos():
    current_user, auth_error = get_current_user(required_role="administrador")
    if auth_error:
        return auth_error

    sql = """
        SELECT
            COALESCE(u.nombre, 'Sin usuario') AS usuario,
            COALESCE(u.rol, 'sin_rol') AS rol,
            COUNT(r.id_reporte) AS total_reportes
        FROM riesgo_chaira.reporte_riesgo r
        LEFT JOIN riesgo_chaira.usuario u ON r.id_usuario = u.id_usuario
        GROUP BY u.nombre, u.rol
        ORDER BY total_reportes DESC, usuario;
    """
    with closing(get_connection()) as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql)
            data = [row_to_dict(row) for row in cur.fetchall()]

    return jsonify(data)


@app.route("/api/admin/tendencia_categoria")
def tendencia_categoria():
    current_user, auth_error = get_current_user(required_role="administrador")
    if auth_error:
        return auth_error

    sql = """
        SELECT
            fecha_reporte::date AS fecha,
            tipo_riesgo,
            COUNT(*) AS total
        FROM riesgo_chaira.reporte_riesgo
        GROUP BY fecha_reporte::date, tipo_riesgo
        ORDER BY fecha, tipo_riesgo;
    """
    with closing(get_connection()) as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql)
            data = [row_to_dict(row) for row in cur.fetchall()]

    return jsonify(data)


if __name__ == "__main__":
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", "5000"))
    app.run(host=host, port=port, debug=True)

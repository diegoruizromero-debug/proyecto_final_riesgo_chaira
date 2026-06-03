from flask import Flask, jsonify, request
from flask_cors import CORS
from contextlib import closing
import psycopg2
import psycopg2.extras
from config import DB_CONFIG

app = Flask(__name__)
CORS(app)

def get_connection():
    return psycopg2.connect(**DB_CONFIG)

@app.route("/")
def home():
    return jsonify({
        "mensaje": "GeoRiesgo Chairá API funcionando"
    })

@app.route("/api/test-db", methods=["GET"])
def test_db():
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT PostGIS_Version();")
        version = cur.fetchone()[0]
        cur.close()
        conn.close()

        return jsonify({
            "estado": "conectado",
            "postgis": version
        })

    except Exception as e:
        return jsonify({
            "estado": "error",
            "detalle": str(e)
        }), 500

@app.route("/api/reportes", methods=["POST"])
def crear_reporte():
    data = request.json

    try:
        conn = get_connection()
        cur = conn.cursor()

        tipo_evento = data.get("tipo_evento") or data.get("tipo_riesgo")
        focos_5km = data.get("cantidad_focos_5km") or data.get("focos_5km")
        precipitacion_7d = data.get("precipitacion_mm") or data.get("precipitacion_7d")

        sql = """
        INSERT INTO reportes_incendio (
            titulo,
            tipo_evento,
            severidad,
            fecha_evento,
            vereda_sector,
            personas_expuestas,
            medio_vida_afectado,
            infraestructura_cercana,
            descripcion,
            distancia_agua_m,
            focos_5km,
            precipitacion_7d,
            indice_riesgo,
            prioridad,
            fuente_reporte,
            escenario,
            geom
        )
        VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s,
            ST_SetSRID(ST_MakePoint(%s, %s), 4326)
        )
        RETURNING id_reporte;
        """

        cur.execute(sql, (
            data.get("titulo"),
            tipo_evento,
            data.get("severidad"),
            data.get("fecha_evento") or None,
            data.get("vereda_sector"),
            data.get("personas_expuestas") or 0,
            data.get("medio_vida_afectado"),
            data.get("infraestructura_cercana"),
            data.get("descripcion"),
            data.get("distancia_agua_m") or None,
            focos_5km or None,
            precipitacion_7d or 0,
            data.get("indice_riesgo") or None,
            data.get("prioridad") or None,
            data.get("fuente_reporte") or "real_usuario",
            data.get("escenario") or "operativo",
            data.get("longitud"),
            data.get("latitud")
        ))

        nuevo_id = cur.fetchone()[0]
        conn.commit()

        # Enriquecimiento espacial DSS automático del reporte.
        # Calcula variables territoriales y ambientales a partir del punto reportado.
        try:
            cur.execute("""
                UPDATE reportes_incendio r
                SET
                    distancia_agua_m = (
                        SELECT ROUND(MIN(ST_Distance(r.geom::geography, h.geom::geography)))::integer
                        FROM hidrografia_chaira_clip h
                        WHERE h.geom IS NOT NULL
                    ),
                    distancia_via_m = (
                        SELECT ROUND(MIN(ST_Distance(r.geom::geography, v.geom::geography)))::integer
                        FROM vias_chaira_clip v
                        WHERE v.geom IS NOT NULL
                    ),
                    equipamientos_2km = (
                        SELECT COUNT(*)
                        FROM equipamientos_chaira e
                        WHERE e.geom IS NOT NULL
                        AND ST_DWithin(r.geom::geography, e.geom::geography, 2000)
                    ),
                    construcciones_500m = (
                        SELECT COUNT(*)
                        FROM construcciones_chaira c
                        WHERE c.geom IS NOT NULL
                        AND ST_DWithin(r.geom::geography, c.geom::geography, 500)
                    ),
                    focos_5km = (
                        SELECT COUNT(*)
                        FROM focos_calor_chaira f
                        WHERE f.geom IS NOT NULL
                        AND ST_DWithin(r.geom::geography, f.geom::geography, 5000)
                    ),
                    distancia_perdida_bosque_m = (
                        SELECT ROUND(MIN(ST_Distance(r.geom::geography, p.geom::geography)))::integer
                        FROM perdida_bosque_chaira_clip p
                        WHERE p.geom IS NOT NULL
                    )
                WHERE r.id_reporte = %s;
            """, (nuevo_id,))
            conn.commit()
        except Exception as e:
            conn.rollback()
            print("No se pudo calcular enriquecimiento espacial DSS:", e)

        # Cruce con cobertura vegetal. Primero por intersección directa.
        try:
            cur.execute("""
                UPDATE reportes_incendio r
                SET
                    cobertura_vegetal = c.clase_nombre,
                    combustible_vegetal = c.combustible_vegetal
                FROM cobertura_vegetal_raw c
                WHERE r.id_reporte = %s
                AND r.geom IS NOT NULL
                AND ST_Intersects(r.geom, c.geom);
            """, (nuevo_id,))
            conn.commit()
        except Exception as e:
            conn.rollback()
            print("No se pudo cruzar cobertura vegetal por intersección:", e)

        # Si no intersecta por borde o precisión, usa la cobertura más cercana.
        try:
            cur.execute("""
                UPDATE reportes_incendio r
                SET
                    cobertura_vegetal = c.clase_nombre,
                    combustible_vegetal = c.combustible_vegetal
                FROM cobertura_vegetal_raw c
                WHERE r.id_reporte = %s
                AND r.cobertura_vegetal IS NULL
                AND c.id = (
                    SELECT c2.id
                    FROM cobertura_vegetal_raw c2
                    ORDER BY r.geom <-> c2.geom
                    LIMIT 1
                );
            """, (nuevo_id,))
            conn.commit()
        except Exception as e:
            conn.rollback()
            print("No se pudo asignar cobertura vegetal cercana:", e)

        # Cálculo automático del índice DSS de reporte ciudadano.
        try:
            cur.execute("""
                UPDATE reportes_incendio
                SET indice_riesgo =
                    CASE
                        WHEN severidad = 'critica' THEN 30
                        WHEN severidad = 'alta' THEN 25
                        WHEN severidad = 'media' THEN 15
                        WHEN severidad = 'baja' THEN 5
                        ELSE 0
                    END
                    +
                    CASE
                        WHEN combustible_vegetal = 'Alto' THEN 25
                        WHEN combustible_vegetal = 'Medio' THEN 15
                        WHEN combustible_vegetal = 'No combustible' THEN 0
                        ELSE 5
                    END
                    +
                    CASE
                        WHEN distancia_perdida_bosque_m <= 500 THEN 20
                        WHEN distancia_perdida_bosque_m <= 2000 THEN 10
                        ELSE 0
                    END
                    +
                    CASE
                        WHEN construcciones_500m >= 100 THEN 15
                        WHEN construcciones_500m > 0 THEN 8
                        ELSE 0
                    END
                    +
                    CASE
                        WHEN equipamientos_2km > 0 THEN 10
                        ELSE 0
                    END
                WHERE id_reporte = %s;
            """, (nuevo_id,))

            cur.execute("""
                UPDATE reportes_incendio
                SET indice_riesgo = indice_riesgo + 15
                WHERE id_reporte = %s
                AND combustible_vegetal = 'Alto'
                AND severidad IN ('alta', 'critica');
            """, (nuevo_id,))

            cur.execute("""
                UPDATE reportes_incendio
                SET
                    nivel_riesgo =
                        CASE
                            WHEN indice_riesgo >= 80 THEN 'CRITICO'
                            WHEN indice_riesgo >= 60 THEN 'ALTO'
                            WHEN indice_riesgo >= 35 THEN 'MEDIO'
                            ELSE 'BAJO'
                        END,
                    prioridad =
                        CASE
                            WHEN indice_riesgo >= 80 THEN 'Atención inmediata'
                            WHEN indice_riesgo >= 60 THEN 'Atención prioritaria'
                            WHEN indice_riesgo >= 35 THEN 'Seguimiento preventivo'
                            ELSE 'Monitoreo'
                        END
                WHERE id_reporte = %s;
            """, (nuevo_id,))

            conn.commit()
        except Exception as e:
            conn.rollback()
            print("No se pudo calcular índice DSS del reporte:", e)

        cur.close()
        conn.close()

        return jsonify({
            "mensaje": "Reporte creado",
            "id_reporte": nuevo_id
        })

    except Exception as e:
        print("ERROR CREANDO REPORTE:", e)
        return jsonify({
            "estado": "error",
            "detalle": str(e)
        }), 500

@app.route("/api/reportes", methods=["GET"])
def obtener_reportes():
    try:
        conn = get_connection()
        cur = conn.cursor()

        sql = """
        SELECT
            id_reporte,
            'R-' || id_reporte AS codigo_reporte,
            titulo,
            tipo_evento,
            tipo_evento AS tipo_riesgo,
            severidad,
            estado,
            descripcion,
            personas_expuestas,
            ST_Y(geom) AS latitud,
            ST_X(geom) AS longitud,
            distancia_agua_m,
            distancia_via_m,
            equipamientos_2km,
            construcciones_500m,
            distancia_perdida_bosque_m,
            focos_5km AS cantidad_focos_5km,
            precipitacion_7d AS precipitacion_mm,
            cobertura_vegetal,
            combustible_vegetal,
            nivel_riesgo,
            pendiente AS pendiente_grados,
            indice_riesgo,
            prioridad,
            fuente_reporte,
            escenario
        FROM reportes_incendio
        ORDER BY id_reporte DESC;
        """

        cur.execute(sql)
        rows = cur.fetchall()
        columnas = [desc[0] for desc in cur.description]

        reportes = []
        for row in rows:
            reportes.append(dict(zip(columnas, row)))

        cur.close()
        conn.close()

        return jsonify(reportes)

    except Exception as e:
        return jsonify({
            "error": str(e)
        }), 500

@app.route("/api/reportes_geojson", methods=["GET"])
def reportes_geojson():
    try:
        conn = get_connection()
        cur = conn.cursor()

        sql = """
        SELECT json_build_object(
            'type', 'FeatureCollection',
            'features', COALESCE(json_agg(
                json_build_object(
                    'type', 'Feature',
                    'geometry', ST_AsGeoJSON(geom)::json,
                    'properties', json_build_object(
                        'id_reporte', id_reporte,
                        'codigo_reporte', 'R-' || id_reporte,
                        'titulo', titulo,
                        'tipo_evento', tipo_evento,
                        'tipo_riesgo', tipo_evento,
                        'severidad', severidad,
                        'estado', estado,
                        'descripcion', descripcion,
                        'personas_expuestas', personas_expuestas,
                        'indice_riesgo', indice_riesgo,
                        'distancia_agua_m', distancia_agua_m,
                        'distancia_via_m', distancia_via_m,
                        'equipamientos_2km', equipamientos_2km,
                        'construcciones_500m', construcciones_500m,
                        'distancia_perdida_bosque_m', distancia_perdida_bosque_m,
                        'cantidad_focos_5km', focos_5km,
                        'precipitacion_mm', precipitacion_7d,
                        'cobertura_vegetal', cobertura_vegetal,
                        'combustible_vegetal', combustible_vegetal,
                        'nivel_riesgo', nivel_riesgo,
                        'fuente_reporte', fuente_reporte,
                        'escenario', escenario
                    )
                )
            ), '[]'::json)
        )
        FROM reportes_incendio;
        """

        cur.execute(sql)
        geojson = cur.fetchone()[0]

        cur.close()
        conn.close()

        return jsonify(geojson)

    except Exception as e:
        return jsonify({
            "error": str(e)
        }), 500

@app.route("/api/resumen", methods=["GET"])
def resumen():
    try:
        conn = get_connection()
        cur = conn.cursor()

        cur.execute("SELECT COUNT(*) FROM reportes_incendio;")
        total = cur.fetchone()[0]

        cur.execute("""
            SELECT severidad AS categoria, COUNT(*) AS total
            FROM reportes_incendio
            GROUP BY severidad;
        """)

        por_severidad = []
        for row in cur.fetchall():
            por_severidad.append({
                "categoria": row[0],
                "total": row[1]
            })

        cur.close()
        conn.close()

        return jsonify({
            "total_reportes": total,
            "por_severidad": por_severidad
        })

    except Exception as e:
        return jsonify({
            "error": str(e)
        }), 500

@app.route("/api/priorizacion", methods=["GET"])
def priorizacion():
    try:
        conn = get_connection()
        cur = conn.cursor()

        cur.execute("""
            SELECT
                id_reporte,
                'R-' || id_reporte AS codigo_reporte,
                titulo,
                tipo_evento AS tipo_riesgo,
                severidad,
                personas_expuestas,
                indice_riesgo,
                prioridad,
                ST_Y(geom) AS latitud,
                ST_X(geom) AS longitud
            FROM reportes_incendio
            ORDER BY
                CASE
                    WHEN severidad = 'critica' THEN 4
                    WHEN severidad = 'alta' THEN 3
                    WHEN severidad = 'media' THEN 2
                    WHEN severidad = 'baja' THEN 1
                    ELSE 0
                END DESC,
                personas_expuestas DESC
            LIMIT 20;
        """)

        rows = cur.fetchall()
        columnas = [desc[0] for desc in cur.description]

        datos = [dict(zip(columnas, row)) for row in rows]

        cur.close()
        conn.close()

        return jsonify(datos)

    except Exception as e:
        return jsonify({
            "error": str(e)
        }), 500

@app.route("/api/auth/login", methods=["POST"])
def login():
    data = request.json
    correo = data.get("correo")
    clave = data.get("clave")

    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

        cur.execute("""
            SELECT
                id_usuario,
                nombre,
                correo,
                clave,
                rol,
                activo
            FROM usuarios
            WHERE correo = %s
            LIMIT 1;
        """, (correo,))

        usuario = cur.fetchone()

        cur.close()
        conn.close()

        if not usuario:
            return jsonify({"error": "Usuario no encontrado"}), 401

        if not usuario["activo"]:
            return jsonify({"error": "Usuario inactivo"}), 401

        if usuario["clave"] != clave:
            return jsonify({"error": "Clave incorrecta"}), 401

        return jsonify({
            "token": f"token-{usuario['rol']}-{usuario['id_usuario']}",
            "usuario": {
                "id_usuario": usuario["id_usuario"],
                "nombre": usuario["nombre"],
                "correo": usuario["correo"],
                "rol": usuario["rol"]
            }
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/contexto/resumen", methods=["GET"])
def contexto_resumen():
    return jsonify([])


@app.route("/api/admin/usuarios_activos", methods=["GET"])
def usuarios_activos():
    try:
        conn = get_connection()
        cur = conn.cursor()

        cur.execute("""
            SELECT 'Reportes registrados' AS indicador,
                   COUNT(*)::text AS valor
            FROM reportes_incendio
            WHERE estado='registrado'

            UNION ALL

            SELECT 'Reportes validados',
                   COUNT(*)::text
            FROM reportes_incendio
            WHERE estado='validado'

            UNION ALL

            SELECT 'Personas expuestas',
                   COALESCE(SUM(personas_expuestas),0)::text
            FROM reportes_incendio

            UNION ALL

            SELECT 'Escenarios académicos',
                   COUNT(*)::text
            FROM reportes_incendio
            WHERE fuente_reporte='simulado';
        """)

        rows = cur.fetchall()

        cur.close()
        conn.close()

        return jsonify([
            {
                "usuario": r[0],
                "rol": "",
                "total_reportes": r[1]
            }
            for r in rows
        ])

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/admin/tendencia_categoria", methods=["GET"])
def tendencia_categoria():
    try:
        conn = get_connection()
        cur = conn.cursor()

        cur.execute("""
            SELECT
                COALESCE(nivel_riesgo,'Sin clasificar'),
                COUNT(*) total
            FROM reportes_incendio
            GROUP BY nivel_riesgo
            ORDER BY COUNT(*) DESC;
        """)

        rows = cur.fetchall()

        cur.close()
        conn.close()

        return jsonify([
            {
                "tipo_riesgo": r[0],
                "fecha": "DSS",
                "total": r[1]
            }
            for r in rows
        ])

    except Exception as e:
        return jsonify({"error": str(e)}), 500




@app.route("/api/contexto/capas", methods=["GET"])
def contexto_capas():
    capa = request.args.get("capa")
    limite = request.args.get("limite", 1000)

    try:
        limite = int(limite)
    except:
        limite = 1000

    tablas_permitidas = {
        "focos_calor_firms_2024_2026": "focos_calor",
        "perdida_bosque_2021_2025": "perdida_bosque"
    }

    if capa not in tablas_permitidas:
        return jsonify({
            "type": "FeatureCollection",
            "features": []
        })

    tabla = tablas_permitidas[capa]

    try:
        conn = get_connection()
        cur = conn.cursor()

        sql = f"""
        SELECT json_build_object(
            'type', 'FeatureCollection',
            'features', COALESCE(json_agg(
                json_build_object(
                    'type', 'Feature',
                    'geometry', ST_AsGeoJSON(geom)::json,
                    'properties', to_jsonb(t) - 'geom'
                )
            ), '[]'::json)
        )
        FROM (
            SELECT *
            FROM {tabla}
            WHERE geom IS NOT NULL
            LIMIT %s
        ) AS t;
        """

        cur.execute(sql, (limite,))
        geojson = cur.fetchone()[0]

        cur.close()
        conn.close()

        return jsonify(geojson)

    except Exception as e:
        return jsonify({
            "type": "FeatureCollection",
            "features": [],
            "error": str(e)
        })
@app.route("/api/resumen_dss")
def resumen_dss():

    try:

        with closing(get_connection()) as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:

                cur.execute("""
                    SELECT *
                    FROM resumen_dss_georiesgo;
                """)

                row = cur.fetchone()

        if not row:
            return jsonify({
                "ok": False,
                "error": "No existen datos"
            }), 404

        return jsonify(dict(row))

    except Exception as exc:

        return jsonify({
            "ok": False,
            "error": str(exc)
        }), 500
@app.route("/api/resumen_validacion")
def resumen_validacion():
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cur = conn.cursor()

        cur.execute("""
            SELECT *
            FROM resumen_validacion_reportes;
        """)

        columnas = [desc[0] for desc in cur.description]
        row = cur.fetchone()

        cur.close()
        conn.close()

        if not row:
            return jsonify({"ok": False, "error": "Sin datos"}), 404

        return jsonify(dict(zip(columnas, row)))

    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

@app.route("/api/reportes/<int:id_reporte>", methods=["POST", "OPTIONS"])
def actualizar_reporte(id_reporte):

    if request.method == "OPTIONS":
        return jsonify({"ok": True}), 200

    try:

        data = request.get_json(force=True)

        estado = data.get("estado")
        severidad = data.get("severidad")
        confianza = data.get("confianza")

        conn = psycopg2.connect(**DB_CONFIG)
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

        cur.execute("""
            UPDATE reportes_incendio
            SET
                estado = COALESCE(%s, estado),
                severidad = COALESCE(%s, severidad),
                confianza = COALESCE(%s, confianza)
            WHERE id_reporte = %s
            RETURNING id_reporte, estado, severidad, confianza;
        """, (
            estado,
            severidad,
            confianza,
            id_reporte
        ))

        reporte = cur.fetchone()

        cur.execute("""
            INSERT INTO auditoria_admin (
                id_reporte,
                id_admin,
                accion,
                observacion,
                fecha_accion
            )
            VALUES (%s, %s, %s, %s, NOW());
        """, (
            id_reporte,
            1,
            'validacion administrativa',
            f"Estado: {estado}, Severidad: {severidad}, Confianza: {confianza}"
        ))

        conn.commit()
        cur.close()
        conn.close()

        if not reporte:
            return jsonify({
                "ok": False,
                "error": "Reporte no encontrado"
            }), 404

        return jsonify({
            "ok": True,
            "reporte": dict(reporte)
        })

    except Exception as e:

        return jsonify({
            "ok": False,
            "error": str(e)
        }), 500
@app.route("/api/incendios_validados_geojson", methods=["GET"])
def incendios_validados_geojson():
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cur = conn.cursor()

        cur.execute("""
            SELECT json_build_object(
                'type', 'FeatureCollection',
                'features', COALESCE(json_agg(feature), '[]'::json)
            )
            FROM (
                SELECT json_build_object(
                    'type', 'Feature',
                    'geometry', ST_AsGeoJSON(ST_Force2D(geom))::json,
                    'properties', json_build_object(
                        'id_reporte', id_reporte,
                        'titulo', titulo,
                        'estado', estado,
                        'severidad', severidad,
                        'confianza', confianza,
                        'personas_expuestas', personas_expuestas,
                        'descripcion', descripcion
                    )
                ) AS feature
                FROM reportes_incendio
                WHERE estado = 'validado'
                  AND geom IS NOT NULL
            ) features;
        """)

        geojson = cur.fetchone()[0]

        cur.close()
        conn.close()

        return jsonify(geojson)

    except Exception as e:
        return jsonify({
            "ok": False,
            "error": str(e)
        }), 500





if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)


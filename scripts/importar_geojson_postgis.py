"""Carga GeoJSON reales del proyecto a PostGIS.

Uso dentro de la maquina virtual:

cd /var/www/html/www-geo/proyecto_final_riesgo_chaira
export DB_HOST=127.0.0.1
export DB_PORT=5432
export DB_NAME=riesgo_chaira
export DB_USER=user
export DB_PASSWORD='user'
python3 scripts/importar_geojson_postgis.py

El script no borra reportes. Solo inserta o actualiza capas de contexto
en riesgo_chaira.ctx_geometria.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import psycopg2
import psycopg2.extras


ROOT = Path(__file__).resolve().parents[1]
GEODATA = ROOT / "geodata" / "datos_reales"

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("DB_PORT", "5432")),
    "dbname": os.getenv("DB_NAME", "riesgo_chaira"),
    "user": os.getenv("DB_USER", "user"),
    "password": os.getenv("DB_PASSWORD", "user"),
}

LAYERS = [
    ("limite_municipal", GEODATA / "dane" / "limite_cartagena_chaira_dane_mgn2025.geojson"),
    ("clase_suelo", GEODATA / "dane" / "clase_suelo_cartagena_chaira_dane_mgn2025.geojson"),
    ("sector_rural", GEODATA / "dane" / "sector_rural_cartagena_chaira_dane_mgn2025.geojson"),
    ("sector_urbano", GEODATA / "dane" / "sector_urbano_cartagena_chaira_dane_mgn2025.geojson"),
    ("vias", GEODATA / "osm" / "osm_vias_cartagena_chaira.geojson"),
    ("hidrografia", GEODATA / "osm" / "osm_hidrografia_cartagena_chaira.geojson"),
    ("construcciones", GEODATA / "osm" / "osm_construcciones_cartagena_chaira.geojson"),
    ("equipamientos", GEODATA / "osm" / "osm_equipamientos_cartagena_chaira.geojson"),
    ("focos_calor_firms", GEODATA / "gee" / "chaira_focos_calor_firms_geojson.geojson"),
    ("focos_calor_firms_2024_2026", GEODATA / "gee" / "chaira_focos_calor_firms_2024_2026_geojson.geojson"),
    ("perdida_bosque_2021_2025", GEODATA / "gee" / "chaira_perdida_bosque_2021_2025_geojson.geojson"),
    ("cobertura_vegetal", GEODATA / "gee" / "chaira_cobertura_vegetal_worldcover_2021_geojson.geojson"),
]


def ensure_schema(cur) -> None:
    cur.execute(
        """
        CREATE EXTENSION IF NOT EXISTS postgis;
        CREATE SCHEMA IF NOT EXISTS riesgo_chaira;

        CREATE TABLE IF NOT EXISTS riesgo_chaira.ctx_geometria (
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
            ON riesgo_chaira.ctx_geometria USING gist (geom);

        CREATE INDEX IF NOT EXISTS ctx_geometria_capa_idx
            ON riesgo_chaira.ctx_geometria (capa);

        CREATE INDEX IF NOT EXISTS ctx_geometria_propiedades_gin
            ON riesgo_chaira.ctx_geometria USING gin (propiedades);
        """
    )


def feature_uid(capa: str, index: int, props: dict) -> str:
    for key in ("osm_id", "OBJECTID", "objectid", "id", "fid"):
        value = props.get(key)
        if value not in (None, ""):
            return f"{capa}-{value}"
    return f"{capa}-{index}"


def load_layer(cur, capa: str, path: Path) -> int:
    if not path.exists():
        print(f"No existe: {path}")
        return 0

    data = json.loads(path.read_text(encoding="utf-8"))
    features = data.get("features", [])
    total = 0

    for index, feature in enumerate(features, start=1):
        geom = feature.get("geometry")
        if not geom:
            continue

        props = feature.get("properties") or {}
        uid = feature_uid(capa, index, props)

        cur.execute(
            """
            INSERT INTO riesgo_chaira.ctx_geometria (
                capa,
                fuente_archivo,
                feature_uid,
                propiedades,
                geom,
                fecha_carga
            )
            VALUES (
                %s,
                %s,
                %s,
                %s,
                ST_SetSRID(ST_MakeValid(ST_GeomFromGeoJSON(%s)), 4326),
                now()
            )
            ON CONFLICT (capa, feature_uid) DO UPDATE
            SET
                fuente_archivo = EXCLUDED.fuente_archivo,
                propiedades = EXCLUDED.propiedades,
                geom = EXCLUDED.geom,
                fecha_carga = now();
            """,
            [
                capa,
                str(path.relative_to(ROOT)).replace("\\", "/"),
                uid,
                psycopg2.extras.Json(props),
                json.dumps(geom),
            ],
        )
        total += 1

    return total


def main() -> None:
    with psycopg2.connect(**DB_CONFIG) as conn:
        with conn.cursor() as cur:
            ensure_schema(cur)

            for capa, path in LAYERS:
                total = load_layer(cur, capa, path)
                print(f"{capa}: {total} geometria(s) cargada(s)")

            # Confirma las capas antes de calcular variables de reportes. Asi, si
            # falla la etapa final, no se pierde la carga pesada de GeoJSON.
            conn.commit()
            print("capas de contexto confirmadas en la base de datos")

        with conn.cursor() as cur:
            cur.execute("SET search_path TO riesgo_chaira, public;")
            cur.execute(
                """
                SELECT
                    to_regclass('riesgo_chaira.reporte_riesgo'),
                    to_regclass('riesgo_chaira.variable_ambiental'),
                    to_regprocedure('riesgo_chaira.fn_actualizar_variables_contexto()');
                """
            )
            reporte_table, variable_table, contexto_function = cur.fetchone()

            if not reporte_table or not variable_table or not contexto_function:
                print(
                    "No se actualizaron reportes: falta ejecutar primero "
                    "sql/01_modelo_base_datos_riesgo.sql y despues "
                    "sql/04_contexto_real_y_analisis.sql en la base riesgo_chaira."
                )
            else:
                try:
                    cur.execute("SELECT * FROM riesgo_chaira.fn_actualizar_variables_contexto();")
                    updated = cur.fetchone()[0]
                    print(f"reportes actualizados con contexto: {updated}")
                    conn.commit()
                except psycopg2.Error as exc:
                    conn.rollback()
                    msg = getattr(exc, "pgerror", None) or str(exc)
                    print("No se pudieron actualizar las variables de reportes.")
                    print("La carga de capas reales ya quedo guardada.")
                    print(msg.strip())

        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT capa, COUNT(*)
                FROM riesgo_chaira.ctx_geometria
                GROUP BY capa
                ORDER BY capa;
                """
            )
            print("Resumen de capas:")
            for capa, total in cur.fetchall():
                print(f"  {capa}: {total}")


if __name__ == "__main__":
    main()

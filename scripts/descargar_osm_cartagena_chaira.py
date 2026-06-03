"""Descarga capas OSM para el proyecto de riesgo en Cartagena del Chaira.

Entradas:
- geodata/datos_reales/dane/limite_cartagena_chaira_dane_mgn2025.geojson

Salidas:
- geodata/datos_reales/osm/osm_vias_cartagena_chaira.geojson
- geodata/datos_reales/osm/osm_hidrografia_cartagena_chaira.geojson
- geodata/datos_reales/osm/osm_construcciones_cartagena_chaira.geojson
- geodata/datos_reales/osm/osm_equipamientos_cartagena_chaira.geojson

Nota:
Las capas se descargan por recuadro envolvente. En QGIS se recomienda recortarlas
con el limite municipal DANE para dejarlas exactamente dentro del municipio.
"""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DANE_BOUNDARY = ROOT / "geodata" / "datos_reales" / "dane" / "limite_cartagena_chaira_dane_mgn2025.geojson"
OUT_DIR = ROOT / "geodata" / "datos_reales" / "osm"
OVERPASS_URL = "https://overpass-api.de/api/interpreter"


def iter_coordinate_pairs(value):
    if isinstance(value, list):
        if len(value) >= 2 and all(isinstance(value[i], (int, float)) for i in range(2)):
            yield value[0], value[1]
        else:
            for item in value:
                yield from iter_coordinate_pairs(item)


def bbox_from_geojson(path: Path, margin: float = 0.02) -> tuple[float, float, float, float]:
    data = json.loads(path.read_text(encoding="utf-8"))
    coords = []
    for feature in data.get("features", []):
        geom = feature.get("geometry") or {}
        coords.extend(iter_coordinate_pairs(geom.get("coordinates", [])))

    if not coords:
        raise RuntimeError(f"No se encontraron coordenadas en {path}")

    lons = [lon for lon, _lat in coords]
    lats = [lat for _lon, lat in coords]
    west = min(lons) - margin
    south = min(lats) - margin
    east = max(lons) + margin
    north = max(lats) + margin
    return south, west, north, east


def overpass_query(name: str, bbox: tuple[float, float, float, float]) -> str:
    south, west, north, east = bbox
    box = f"{south},{west},{north},{east}"

    queries = {
        "vias": f"""
            [out:json][timeout:180];
            (
              way["highway"]({box});
            );
            out body geom;
        """,
        "hidrografia": f"""
            [out:json][timeout:180];
            (
              way["waterway"]({box});
              way["natural"="water"]({box});
              way["water"]({box});
            );
            out body geom;
        """,
        "construcciones": f"""
            [out:json][timeout:180];
            (
              way["building"]({box});
            );
            out body geom;
        """,
        "equipamientos": f"""
            [out:json][timeout:180];
            (
              node["amenity"~"school|college|university|hospital|clinic|doctors|fire_station|police|townhall|shelter|community_centre"]({box});
              way["amenity"~"school|college|university|hospital|clinic|doctors|fire_station|police|townhall|shelter|community_centre"]({box});
              node["healthcare"]({box});
              way["healthcare"]({box});
            );
            out body geom;
        """,
    }
    return queries[name]


def request_overpass(query: str) -> dict:
    encoded = urllib.parse.urlencode({"data": query}).encode("utf-8")
    request = urllib.request.Request(OVERPASS_URL, data=encoded)
    request.add_header("User-Agent", "riesgo-chaira-proyecto-final/1.0")
    with urllib.request.urlopen(request, timeout=240) as response:
        return json.loads(response.read().decode("utf-8"))


def is_closed(coords: list[list[float]]) -> bool:
    return len(coords) >= 4 and coords[0] == coords[-1]


def element_to_feature(element: dict) -> dict | None:
    tags = element.get("tags", {})
    properties = {
        "osm_id": element.get("id"),
        "osm_type": element.get("type"),
        **tags,
    }

    if element.get("type") == "node" and "lat" in element and "lon" in element:
        return {
            "type": "Feature",
            "properties": properties,
            "geometry": {
                "type": "Point",
                "coordinates": [element["lon"], element["lat"]],
            },
        }

    geometry = element.get("geometry")
    if not geometry:
        return None

    coords = [[point["lon"], point["lat"]] for point in geometry if "lon" in point and "lat" in point]
    if len(coords) < 2:
        return None

    if tags.get("building") or tags.get("natural") == "water" or tags.get("amenity") or tags.get("healthcare"):
        geom_type = "Polygon" if is_closed(coords) else "LineString"
    else:
        geom_type = "LineString"

    if geom_type == "Polygon":
        coordinates = [coords]
    else:
        coordinates = coords

    return {
        "type": "Feature",
        "properties": properties,
        "geometry": {
            "type": geom_type,
            "coordinates": coordinates,
        },
    }


def save_geojson(name: str, data: dict) -> Path:
    features = []
    for element in data.get("elements", []):
        feature = element_to_feature(element)
        if feature:
            features.append(feature)

    collection = {
        "type": "FeatureCollection",
        "features": features,
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"osm_{name}_cartagena_chaira.geojson"
    out_path.write_text(json.dumps(collection, ensure_ascii=False), encoding="utf-8")
    return out_path


def main() -> None:
    bbox = bbox_from_geojson(DANE_BOUNDARY)
    print(f"BBOX usada por Overpass: {bbox}")

    for name in ["vias", "hidrografia", "construcciones", "equipamientos"]:
        print(f"Descargando {name}...")
        query = overpass_query(name, bbox)
        data = request_overpass(query)
        out_path = save_geojson(name, data)
        total = len(json.loads(out_path.read_text(encoding="utf-8"))["features"])
        print(f"  {out_path.name}: {total} elementos")
        time.sleep(3)


if __name__ == "__main__":
    main()

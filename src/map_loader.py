"""
MAP LOADER MODULE
=================
Loads the street network from OpenStreetMap and prepares it for navigation.

MAIN TASKS:
1. Download map data from OpenStreetMap (OSM)
2. Remove traps (streets you can never get out of again)
3. Convert the geometry to metres, add speed limits and travel times
4. Store the finished result (next start: fractions of a second)

WHAT IS A GRAPH?
    - Nodes: junctions and street ends
    - Edges: the streets between them

    networkx.MultiDiGraph means:
    - Multi: several streets between the same two junctions are possible
    - Di (directed): streets have a direction (important for one-way streets)
"""

import hashlib
import pickle
import random
import re
from pathlib import Path

import networkx as nx

import config
from geo import Projection, line_length

# Increase this when the content of the stored files changes
CACHE_VERSION = 1

# Typical speed in km/h when OSM does not know a speed limit
DEFAULT_SPEED = {
    "motorway": 120, "motorway_link": 60, "trunk": 100, "trunk_link": 50,
    "primary": 50, "primary_link": 50, "secondary": 50, "secondary_link": 50,
    "tertiary": 50, "tertiary_link": 50, "unclassified": 50,
    "residential": 30, "living_street": 7, "busway": 30, "track": 20,
}


def cache_path(city_name, kind, suffix):
    """File name in the data folder, unique per city and network type."""
    key = f"{city_name}|{config.NETWORK_TYPE}|{CACHE_VERSION}"
    slug = re.sub(r"[^a-z0-9]+", "-", city_name.lower()).strip("-")[:40]
    digest = hashlib.sha1(key.encode()).hexdigest()[:8]
    return Path(config.DATA_FOLDER) / f"{slug}-{digest}-{kind}{suffix}"


def setup_osmnx():
    """Imports osmnx only when needed - the import alone takes seconds."""
    import osmnx as ox
    ox.settings.use_cache = config.CACHE_DATA
    ox.settings.cache_folder = config.DATA_FOLDER
    return ox


def load_map(city_name=None):
    """
    Loads a street map.

    RETURNS:
        networkx.MultiDiGraph, or None if loading fails
    """
    city_name = city_name or config.CITY_NAME
    try:
        graph = load_graph(city_name)
    except Exception as error:
        print(f"FEHLER beim Laden der Karte: {error}")
        print("   - Internetverbindung prüfen")
        print("   - Stadtnamen in config.py prüfen (Format: 'Stadt, Land')")
        print("   - Der OpenStreetMap-Server könnte überlastet sein")
        return None

    if config.SHOW_STATISTICS:
        print_map_statistics(graph)
    return graph


def load_graph(city_name):
    """Like load_map(), but errors are raised instead of printed."""
    cached = cache_path(city_name, "graph", ".pickle")
    if config.CACHE_DATA and cached.exists():
        with cached.open("rb") as file:
            return pickle.load(file)

    ox = setup_osmnx()
    raw = ox.graph_from_place(city_name, network_type=config.NETWORK_TYPE, simplify=True)
    graph = prepare_graph(raw)
    graph.graph["city"] = city_name

    if config.CACHE_DATA:
        cached.parent.mkdir(parents=True, exist_ok=True)
        with cached.open("wb") as file:
            pickle.dump(graph, file)
    return graph


def prepare_graph(raw):
    """
    Turns the raw OSM graph into a graph you can drive on.

    NEW ATTRIBUTES:
        Nodes:  px, py            position in metres
        Edges:  coords            course of the street as [(x, y), ...] in metres
                length            length in metres
                speed             speed limit in km/h
                time              travel time in seconds
                street, road      name and street type (always a single text)
                reverse           key of the opposite direction or None
    """
    # Only the largest part in which every junction can be reached from every other.
    # Otherwise you end up in one-way streets that simply stop at the edge of the map.
    biggest = max(nx.strongly_connected_components(raw), key=len)
    graph = raw.subgraph(biggest).copy()

    lats = [d["y"] for _, d in graph.nodes(data=True)]
    lons = [d["x"] for _, d in graph.nodes(data=True)]
    projection = Projection((min(lats) + max(lats)) / 2, (min(lons) + max(lons)) / 2)
    graph.graph["projection"] = projection

    for _, data in graph.nodes(data=True):
        data["px"], data["py"] = projection.to_xy(data["x"], data["y"])

    for u, v, data in graph.edges(data=True):
        if "geometry" in data:
            coords = [projection.to_xy(lon, lat) for lon, lat in data["geometry"].coords]
        else:
            coords = [(graph.nodes[n]["px"], graph.nodes[n]["py"]) for n in (u, v)]

        data["coords"] = coords
        data["length"] = max(line_length(coords), 0.1)
        data["road"] = _first(data.get("highway")) or "unclassified"
        data["street"] = _first(data.get("name")) or ""
        data["speed"] = _parse_speed(data.get("maxspeed"), data["road"])
        data["time"] = data["length"] / (data["speed"] / 3.6)

    for u, v, key, data in graph.edges(keys=True, data=True):
        data["reverse"] = _find_reverse(graph, u, v, key, data)
    return graph


def _first(value):
    """OSM sometimes returns lists (e.g. two street names) - take the first one."""
    return value[0] if isinstance(value, list) else value


def _parse_speed(maxspeed, road):
    """Speed limit in km/h. Understands '50', 'DE:urban', 'walk', '30 mph' and lists."""
    values = maxspeed if isinstance(maxspeed, list) else [maxspeed]
    speeds = []
    for value in values:
        text = str(value or "")
        number = re.match(r"\d+", text)
        if number:
            speeds.append(int(number.group()) * (1.609 if "mph" in text else 1))
        elif text == "walk":
            speeds.append(7)
        elif text.endswith(":urban"):
            speeds.append(50)
    valid = [speed for speed in speeds if speed > 0]
    return round(min(valid)) if valid else DEFAULT_SPEED.get(road, 50)


def _find_reverse(graph, u, v, key, data):
    """Finds the same street in the opposite direction (None for one-way streets)."""
    x, y = data["coords"][len(data["coords"]) // 2]
    for other_key, other in (graph.get_edge_data(v, u) or {}).items():
        if u == v and other_key == key:
            continue
        if len(other["coords"]) != len(data["coords"]):
            continue
        ox_, oy = other["coords"][len(data["coords"]) - 1 - len(data["coords"]) // 2]
        if abs(x - ox_) < 0.5 and abs(y - oy) < 0.5:
            return (v, u, other_key)
    return None


def print_map_statistics(graph):
    """Prints statistics about the loaded map."""
    lengths = [data["length"] for *_, data in graph.edges(data=True)]
    total = sum(lengths)

    print("\n" + "=" * 50)
    print("KARTEN-STATISTIKEN")
    print("=" * 50)
    print(f"- Kreuzungen (Knoten):     {graph.number_of_nodes():,}")
    print(f"- Fahrspuren (Kanten):     {graph.number_of_edges():,}")
    print(f"- Gesamtlänge:             {total / 1000:.2f} km")
    print(f"- Durchschn. Straßenlänge: {total / len(lengths):.0f} m")
    print("=" * 50 + "\n")


def get_random_start_node(graph):
    """Random starting point on the map."""
    return random.choice(list(graph.nodes()))

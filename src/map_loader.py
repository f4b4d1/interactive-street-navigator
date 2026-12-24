"""
MAP LOADER MODUL
================
Lädt das Straßennetz von OpenStreetMap und bereitet es für die Navigation vor.

HAUPTAUFGABEN:
1. Kartendaten von OpenStreetMap (OSM) herunterladen
2. Fallen entfernen (Straßen, aus denen man nie wieder herauskommt)
3. Geometrie in Meter umrechnen, Tempolimits und Fahrzeiten ergänzen
4. Das fertige Ergebnis speichern (nächster Start: Sekundenbruchteile)

WAS IST EIN GRAPH?
    - Knoten (Nodes): Kreuzungen und Straßenenden
    - Kanten (Edges): Straßen dazwischen

    networkx.MultiDiGraph bedeutet:
    - Multi: mehrere Straßen zwischen denselben zwei Kreuzungen möglich
    - Di (directed): Straßen haben eine Richtung (wichtig für Einbahnstraßen)
"""

import hashlib
import pickle
import random
import re
from pathlib import Path

import networkx as nx

import config
from geo import Projection, line_length

# Erhöhen, wenn sich der Inhalt der gespeicherten Dateien ändert
CACHE_VERSION = 1

# Übliche Geschwindigkeit in km/h, wenn OSM kein Tempolimit kennt
DEFAULT_SPEED = {
    "motorway": 120, "motorway_link": 60, "trunk": 100, "trunk_link": 50,
    "primary": 50, "primary_link": 50, "secondary": 50, "secondary_link": 50,
    "tertiary": 50, "tertiary_link": 50, "unclassified": 50,
    "residential": 30, "living_street": 7, "busway": 30,
}


def cache_path(city_name, kind, suffix):
    """Dateiname im data-Ordner, eindeutig pro Stadt und Netzwerk-Typ."""
    key = f"{city_name}|{config.NETWORK_TYPE}|{CACHE_VERSION}"
    slug = re.sub(r"[^a-z0-9]+", "-", city_name.lower()).strip("-")[:40]
    digest = hashlib.sha1(key.encode()).hexdigest()[:8]
    return Path(config.DATA_FOLDER) / f"{slug}-{digest}-{kind}{suffix}"


def setup_osmnx():
    """Importiert osmnx erst bei Bedarf - der Import allein dauert Sekunden."""
    import osmnx as ox
    ox.settings.use_cache = config.CACHE_DATA
    ox.settings.cache_folder = config.DATA_FOLDER
    return ox


def load_map(city_name=None):
    """
    Lädt eine Straßenkarte.

    RÜCKGABE:
        networkx.MultiDiGraph oder None, wenn das Laden fehlschlägt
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
    """Wie load_map(), aber Fehler werden weitergegeben statt ausgegeben."""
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
    Macht aus dem rohen OSM-Graphen einen Graphen, auf dem man fahren kann.

    NEUE ATTRIBUTE:
        Knoten: px, py            Position in Metern
        Kanten: coords            Straßenverlauf als [(x, y), ...] in Metern
                length            Länge in Metern
                speed             Tempolimit in km/h
                time              Fahrzeit in Sekunden
                street, road      Name und Straßentyp (immer ein einzelner Text)
                reverse           Schlüssel der Gegenrichtung oder None
    """
    # Nur der größte Teil, in dem jede Kreuzung von jeder anderen erreichbar ist.
    # Sonst landet man in Einbahnstraßen, die am Kartenrand einfach aufhören.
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
    """OSM liefert manchmal Listen (z.B. zwei Straßennamen) - nimm den ersten."""
    return value[0] if isinstance(value, list) else value


def _parse_speed(maxspeed, road):
    """Tempolimit in km/h. Kennt '50', 'DE:urban', 'walk', '30 mph' und Listen."""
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
    """Findet dieselbe Straße in Gegenrichtung (None bei Einbahnstraßen)."""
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
    """Gibt Statistiken über die geladene Karte aus."""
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
    """Zufälliger Startpunkt auf der Karte."""
    return random.choice(list(graph.nodes()))

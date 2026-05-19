"""
MAP LOADER MODUL
================
Verantwortlich für das Herunterladen und Vorbereiten von Kartendaten.

HAUPTAUFGABEN:
1. Kartendaten von OpenStreetMap (OSM) herunterladen
2. Daten als Graph (Netzwerk) strukturieren
3. Informationen über die Karte bereitstellen
"""

import osmnx as ox
import config


def load_map(city_name=None):
    """
    Lädt eine Straßenkarte von OpenStreetMap.

    PARAMETER:
        city_name (str): Name der Stadt (z.B. "Heidelberg, Germany")
                        Falls None, wird config.CITY_NAME verwendet

    RÜCKGABE:
        graph (networkx.MultiDiGraph): Die Straßenkarte als Graph

    WAS IST EIN GRAPH?
        Ein Graph besteht aus:
        - Knoten (Nodes): Punkte auf der Karte (Kreuzungen, Straßenenden)
        - Kanten (Edges): Verbindungen zwischen Knoten (Straßen)

        Beispiel:
            Kreuzung_A --[Hauptstraße]--> Kreuzung_B

        networkx.MultiDiGraph bedeutet:
        - Multi: Mehrere Straßen zwischen zwei Kreuzungen möglich
        - Di (directed): Straßen haben eine Richtung (wichtig für Einbahnstraßen)
        - Graph: Netzwerk-Struktur
    """

    # Falls keine Stadt angegeben, nutze die aus der Config
    if city_name is None:
        city_name = config.CITY_NAME

    if config.DEBUG_MODE:
        print(f" Lade Karte für: {city_name}")

    try:
        # osmnx Einstellungen
        # use_cache: Soll die Karte lokal gespeichert werden?
        ox.settings.use_cache = config.CACHE_DATA
        ox.settings.cache_folder = config.DATA_FOLDER

        # Prüfe, ob Cache existiert
        import os
        cache_exists = os.path.exists(config.DATA_FOLDER) and len(os.listdir(config.DATA_FOLDER)) > 0

        if config.DEBUG_MODE:
            if cache_exists and config.CACHE_DATA:
                print(f" Pruefe lokalen Cache ({config.DATA_FOLDER})...")
            else:
                print(f" Verbinde zu OpenStreetMap...")

        # Karte herunterladen
        # graph_from_place: Lädt alle Straßen einer Stadt
        # network_type: "drive" = nur Autostraßen
        # simplify: True = Vereinfacht den Graph (entfernt unnötige Zwischenpunkte)
        graph = ox.graph_from_place(
            city_name,
            network_type=config.NETWORK_TYPE,
            simplify=True
        )

        if config.DEBUG_MODE:
            if cache_exists and config.CACHE_DATA:
                print("OK: Karte aus Cache geladen!")
            else:
                print("OK: Karte von OpenStreetMap heruntergeladen!")
                if config.CACHE_DATA:
                    print(f"    Karte wurde in '{config.DATA_FOLDER}' gespeichert")

        # Zeige Statistiken, wenn aktiviert
        if config.SHOW_STATISTICS:
            print_map_statistics(graph)

        return graph

    except Exception as e:
        print(f"FEHLER: FEHLER beim Laden der Karte: {e}")
        print("TIPP: Tipps:")
        print("   - Internetverbindung prüfen")
        print("   - Stadtnamen in config.py überprüfen")
        print("   - OpenStreetMap-Server könnte überlastet sein")
        return None


def print_map_statistics(graph):
    """
    Gibt Statistiken über die geladene Karte aus.

    PARAMETER:
        graph: Der Straßen-Graph

    HILFT BEIM VERSTEHEN:
        - Wie groß ist die Karte?
        - Wie viele Straßen/Kreuzungen gibt es?
    """

    # Anzahl der Knoten (Kreuzungen)
    num_nodes = len(graph.nodes())

    # Anzahl der Kanten (Straßen)
    num_edges = len(graph.edges())

    # Berechne Gesamtlänge aller Straßen
    total_length = 0
    for u, v, data in graph.edges(data=True):
        # Jede Kante hat ein 'length' Attribut in Metern
        if 'length' in data:
            total_length += data['length']

    # Konvertiere in Kilometer
    total_length_km = total_length / 1000

    print("\n" + "="*50)
    print("KARTEN-STATISTIKEN")
    print("="*50)
    print(f"- Kreuzungen (Knoten):     {num_nodes:,}")
    print(f"- Straßenabschnitte:       {num_edges:,}")
    print(f"- Gesamtlänge:             {total_length_km:.2f} km")
    print(f"- Durchschn. Straßenlänge: {(total_length/num_edges):.0f} m")
    print("="*50 + "\n")


def get_random_start_node(graph):
    """
    Gibt einen zufälligen Startpunkt auf der Karte zurück.

    PARAMETER:
        graph: Der Straßen-Graph

    RÜCKGABE:
        node_id: Die ID eines zufälligen Knotens

    WIRD SPÄTER GENUTZT für:
        - Startpunkt der Navigation
        - Test-Szenarien
    """
    import random
    nodes = list(graph.nodes())
    return random.choice(nodes)


# ============================================================================
# TEST-CODE: Wird nur ausgeführt, wenn diese Datei direkt gestartet wird
# ============================================================================

if __name__ == "__main__":
    print(" TEST: map_loader.py wird direkt ausgeführt\n")

    # Lade eine Test-Karte
    test_graph = load_map()

    if test_graph is not None:
        print("OK: Test erfolgreich!")

        # Zeige einen zufälligen Startknoten
        start = get_random_start_node(test_graph)
        print(f" Beispiel-Startpunkt: {start}")

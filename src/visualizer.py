"""
VISUALIZER MODUL
================
Verantwortlich für die grafische Darstellung der Karte.

HAUPTAUFGABEN:
1. Straßenkarte zeichnen
2. Später: Routen hervorheben
3. Später: Animationen für Live-Replay
"""

import matplotlib.pyplot as plt
import osmnx as ox
import config


def show_map(graph, title=None):
    """
    Zeigt die Straßenkarte in einem Fenster an.

    PARAMETER:
        graph (networkx.MultiDiGraph): Die Straßenkarte
        title (str): Titel des Fensters (optional)

    WIE FUNKTIONIERT DAS?
        1. matplotlib erstellt eine "Figure" (das Fenster)
        2. osmnx zeichnet den Graph auf die Figure
        3. Das Fenster wird angezeigt

    KOORDINATENSYSTEM:
        - OSM nutzt GPS-Koordinaten (Längen-/Breitengrad)
        - matplotlib zeichnet diese als X/Y-Punkte
    """

    if graph is None:
        print("FEHLER: Keine Karte zum Anzeigen vorhanden!")
        return

    if config.DEBUG_MODE:
        print(" Visualisiere Karte...")

    # Titel setzen
    if title is None:
        title = f"Straßenkarte: {config.CITY_NAME}"

    # Figure und Axes erstellen
    # Figure = Das gesamte Fenster
    # Axes = Der Zeichenbereich innerhalb des Fensters
    fig, ax = plt.subplots(figsize=config.FIGURE_SIZE)

    # Karte zeichnen mit osmnx
    # plot_graph: Spezialisierte Funktion zum Zeichnen von Straßen-Graphen
    ox.plot_graph(
        graph,
        ax=ax,                                # Wo soll gezeichnet werden?
        node_color=config.COLOR_NODES,        # Farbe der Kreuzungen
        node_size=config.NODE_SIZE,           # Größe der Kreuzungspunkte
        edge_color=config.COLOR_EDGES,        # Farbe der Straßen
        edge_linewidth=0.5,                   # Dicke der Straßenlinien
        bgcolor=config.COLOR_BACKGROUND,      # Hintergrundfarbe
        show=False,                           # Noch nicht anzeigen (erst konfigurieren)
        close=False                           # Fenster nicht automatisch schließen
    )

    # Titel hinzufügen
    ax.set_title(title, fontsize=16, fontweight='bold')

    # Legende vorbereiten (für später)
    # Zeigt an, was die Farben bedeuten
    from matplotlib.lines import Line2D
    legend_elements = [
        Line2D([0], [0], color=config.COLOR_EDGES, linewidth=2, label='Straßen'),
        Line2D([0], [0], marker='o', color='w',
               markerfacecolor=config.COLOR_NODES, markersize=8, label='Kreuzungen')
    ]
    ax.legend(handles=legend_elements, loc='upper right')

    if config.DEBUG_MODE:
        print("OK: Karte wird angezeigt!")
        print("TIPP: Schließe das Fenster, um fortzufahren")

    # Fenster anzeigen
    # plt.show() blockiert das Programm, bis das Fenster geschlossen wird
    plt.tight_layout()  # Optimiert die Darstellung
    plt.show()


def save_map(graph, filename="karte.png"):
    """
    Speichert die Karte als Bilddatei.

    PARAMETER:
        graph: Die Straßenkarte
        filename (str): Name der zu speichernden Datei

    NUTZEN:
        - Karten als Bild exportieren
        - Für Präsentationen oder Dokumentation
    """

    if graph is None:
        print("FEHLER: Keine Karte zum Speichern vorhanden!")
        return

    if config.DEBUG_MODE:
        print(f" Speichere Karte als {filename}...")

    # Karte zeichnen (ohne anzuzeigen)
    fig, ax = ox.plot_graph(
        graph,
        node_color=config.COLOR_NODES,
        node_size=config.NODE_SIZE,
        edge_color=config.COLOR_EDGES,
        edge_linewidth=0.5,
        bgcolor=config.COLOR_BACKGROUND,
        figsize=config.FIGURE_SIZE,
        show=False,
        close=True,
        save=True,
        filepath=filename
    )

    if config.DEBUG_MODE:
        print(f"OK: Karte gespeichert: {filename}")


def highlight_path(graph, path_nodes, color="#FF00FF"):
    """
    Hebt einen Weg auf der Karte farblich hervor.

    PARAMETER:
        graph: Die Straßenkarte
        path_nodes (list): Liste von Knoten-IDs, die den Weg bilden
        color (str): Farbe für den Weg (Hex-Code)

    STATUS: Platzhalter für Phase 4

    SPÄTER WIRD HIER IMPLEMENTIERT:
        - Weg als farbige Linie zeichnen
        - Farbverlauf (Start → Ende)
        - Start- und Endpunkt markieren
    """

    print("WARNUNG: highlight_path() ist noch nicht implementiert")
    print("   → Wird in Phase 4 entwickelt")

    # TODO Phase 4:
    # 1. Kanten zwischen den Knoten finden
    # 2. Diese Kanten farbig zeichnen
    # 3. Start/Ende mit Markern versehen


# ============================================================================
# TEST-CODE
# ============================================================================

if __name__ == "__main__":
    print(" TEST: visualizer.py wird direkt ausgeführt\n")
    print("WARNUNG: Kann nicht alleinstehend getestet werden")
    print("   → Benötigt einen geladenen Graph")
    print("   → Nutze main.py zum Testen")

"""
VISUALIZER MODULE
=================
Responsible for drawing the map.

MAIN TASKS:
1. Draw the street map
2. Save the map as an image

Routes and animations are shown by the 3D view in the browser (server.py and web/).
"""

import matplotlib.pyplot as plt
import osmnx as ox
import config


def show_map(graph, title=None):
    """
    Shows the street map in a window.

    PARAMETERS:
        graph (networkx.MultiDiGraph): The street map
        title (str): Title of the window (optional)

    HOW DOES IT WORK?
        1. matplotlib creates a "figure" (the window)
        2. osmnx draws the graph onto the figure
        3. The window is shown

    COORDINATE SYSTEM:
        - OSM uses GPS coordinates (longitude/latitude)
        - matplotlib draws them as X/Y points
    """

    if graph is None:
        print("FEHLER: Keine Karte zum Anzeigen vorhanden!")
        return

    if config.DEBUG_MODE:
        print(" Visualisiere Karte...")

    # Set the title
    if title is None:
        title = f"Straßenkarte: {config.CITY_NAME}"

    # Create figure and axes
    # Figure = the whole window
    # Axes = the drawing area inside the window
    fig, ax = plt.subplots(figsize=config.FIGURE_SIZE)

    # Draw the map with osmnx
    # plot_graph: specialised function for drawing street graphs
    ox.plot_graph(
        graph,
        ax=ax,                                # where to draw
        node_color=config.COLOR_NODES,        # colour of the junctions
        node_size=config.NODE_SIZE,           # size of the junction dots
        edge_color=config.COLOR_EDGES,        # colour of the streets
        edge_linewidth=0.5,                   # thickness of the street lines
        bgcolor=config.COLOR_BACKGROUND,      # background colour
        show=False,                           # do not show yet (configure first)
        close=False                           # do not close the window automatically
    )

    # Add the title
    ax.set_title(title, fontsize=16, fontweight='bold')

    # Prepare the legend (for later)
    # Shows what the colours mean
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

    # Show the window
    # plt.show() blocks the program until the window is closed
    plt.tight_layout()  # optimises the layout
    plt.show()


def save_map(graph, filename="karte.png"):
    """
    Saves the map as an image file.

    PARAMETERS:
        graph: The street map
        filename (str): Name of the file to save

    USES:
        - Export maps as images
        - For presentations or documentation
    """

    if graph is None:
        print("FEHLER: Keine Karte zum Speichern vorhanden!")
        return

    if config.DEBUG_MODE:
        print(f" Speichere Karte als {filename}...")

    # Draw the map (without showing it)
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


# ============================================================================
# TEST CODE
# ============================================================================

if __name__ == "__main__":
    print(" TEST: visualizer.py wird direkt ausgeführt\n")
    print("WARNUNG: Kann nicht alleinstehend getestet werden")
    print("   → Benötigt einen geladenen Graph")
    print("   → Nutze main.py zum Testen")

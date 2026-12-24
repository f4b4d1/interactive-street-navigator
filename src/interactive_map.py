"""
INTERACTIVE MAP MODUL
=====================
Interaktive Visualisierung mit Tastatursteuerung.

HAUPTAUFGABEN:
1. Karte mit aktuellem Standort anzeigen
2. Tastatureingaben verarbeiten
3. Echtzeit-Visualisierung der Navigation

STEUERUNG:
    ↑ (Pfeil oben)    : Geradeaus fahren
    ← (Pfeil links)   : Links abbiegen
    → (Pfeil rechts)  : Rechts abbiegen
    ↓ (Pfeil unten)   : Umkehren
    Q                 : Beenden
    I                 : Informationen anzeigen
"""

import matplotlib.pyplot as plt
import osmnx as ox
import config
from matplotlib.patches import Circle, FancyArrowPatch
import numpy as np


class InteractiveMap:
    """
    Klasse für interaktive Kartenvisualisierung mit Navigation.

    AUFBAU:
        - Nutzt matplotlib für Darstellung
        - Verbindet Tastatur-Events mit Navigator
        - Aktualisiert Karte in Echtzeit
    """

    def __init__(self, graph, navigator):
        """
        Initialisiert die interaktive Karte.

        PARAMETER:
            graph: Der Straßen-Graph
            navigator: Navigator-Instanz mit aktueller Position
        """
        self.graph = graph
        self.navigator = navigator

        # Matplotlib Figure und Axes erstellen
        self.fig = plt.figure(figsize=config.FIGURE_SIZE)

        # Hauptkarte (nimmt den gesamten Platz ein)
        self.ax = self.fig.add_subplot(111)

        # Zoom-Inset (kleine Ansicht in der oberen rechten Ecke)
        # Position: [left, bottom, width, height] in Prozent der Figure
        self.ax_inset = self.fig.add_axes([0.65, 0.65, 0.3, 0.3])
        self.ax_inset.set_facecolor('#F0F0F0')  # Hellgrauer Hintergrund

        # matplotlib belegt einige Tasten selbst (Pfeil links = "Ansicht zurück").
        # Diese Belegung stört hier und wird entfernt.
        manager = getattr(self.fig.canvas, "manager", None)
        if manager is not None and getattr(manager, "key_press_handler_id", None) is not None:
            self.fig.canvas.mpl_disconnect(manager.key_press_handler_id)

        # Event-Handler für Tasteneingaben registrieren
        # Jedes Mal wenn eine Taste gedrückt wird, wird self.on_key_press aufgerufen
        self.fig.canvas.mpl_connect('key_press_event', self.on_key_press)

        # Das Straßennetz wird nur EINMAL gezeichnet. Alles, was sich pro Schritt
        # ändert (Position, Pfeil, Ausfahrten), merken wir uns zum Wegräumen.
        self.base_drawn = False
        self.moving_parts = []

        if config.DEBUG_MODE:
            print("\nInteraktive Karte initialisiert")
            print("   Steuerung:")
            print("   ↑ = Geradeaus | ← = Links | → = Rechts | ↓ = Zurück")
            print("   I = Info | Q = Beenden\n")


    def draw_base_map(self):
        """
        Zeichnet die Grundkarte (Straßen und Kreuzungen).

        ABLAUF:
            1. Zeichne das Straßennetz (nur beim ersten Mal)
            2. Räume die Markierungen vom letzten Schritt weg
            3. Aktualisiere den Titel
        """

        if not self.base_drawn:
            ox.plot_graph(
                self.graph,
                ax=self.ax,
                node_color=config.COLOR_NODES,
                node_size=config.NODE_SIZE,
                edge_color=config.COLOR_EDGES,
                edge_linewidth=0.5,
                bgcolor=config.COLOR_BACKGROUND,
                show=False,
                close=False
            )
            self.base_drawn = True

        for part in self.moving_parts:
            part.remove()
        self.moving_parts = []

        # Titel mit Statistiken
        stats = self.navigator.get_statistics()
        title = (f"{config.CITY_NAME}\n"
                f"Position: Knoten {self.navigator.current_node} | "
                f"Strecke: {stats['total_distance_km']:.2f} km | "
                f"Kreuzungen: {stats['visited_nodes']}")

        self.ax.set_title(title, fontsize=12, pad=20)


    def draw_position(self):
        """
        Zeichnet die aktuelle Position und Blickrichtung.

        VISUALISIERUNG:
            - Großer roter Kreis = aktuelle Position
            - Pfeil = Blickrichtung
            - Besuchte Knoten werden grün markiert
        """

        # Hole aktuelle Position
        pos = self.navigator.get_current_position()
        node = pos['node']
        coords = pos['coords']
        heading = pos['heading']

        # Hole GPS-Koordinaten des Knotens
        # OSM speichert: node['x'] = Längengrad, node['y'] = Breitengrad
        y = self.graph.nodes[node]['y']  # Breitengrad (Nord-Süd)
        x = self.graph.nodes[node]['x']  # Längengrad (Ost-West)

        # Zeichne besuchte Knoten grün (alle außer der aktuellen Position)
        visited = [self.graph.nodes[n] for n in self.navigator.visited_nodes[:-1]]
        self.moving_parts += self.ax.plot([n['x'] for n in visited], [n['y'] for n in visited],
                                          'o', color='#00FF00', markersize=3, zorder=5)

        # Zeichne aktuelle Position als großen roten Kreis
        self.moving_parts += self.ax.plot(x, y, 'o', color='#FF0000', markersize=7, zorder=10,
                                          markeredgecolor='white', markeredgewidth=2)

        # Zeichne Richtungspfeil
        # Berechne Pfeilendpunkt basierend auf Blickrichtung
        arrow_length = 0.001  # In GPS-Koordinaten (ca. 100m)

        # Konvertiere Kompass-Richtung zu Kartesischen Koordinaten
        # 0° = Nord = +y Richtung
        # 90° = Ost = +x Richtung
        heading_rad = np.radians(heading)
        dx = arrow_length * np.sin(heading_rad)  # Ost-West Komponente
        dy = arrow_length * np.cos(heading_rad)  # Nord-Süd Komponente

        # Zeichne Pfeil
        arrow = FancyArrowPatch(
            (x, y), (x + dx, y + dy),
            arrowstyle='->', mutation_scale=5,
            color='yellow', linewidth=2, zorder=11
        )
        self.moving_parts.append(self.ax.add_patch(arrow))

        # Zeichne verfügbare Richtungen
        self._draw_available_directions()


    def _draw_available_directions(self):
        """
        Zeigt verfügbare Ausfahrten an einer Kreuzung visuell an.

        VISUALISIERUNG:
            - Grüne Linien zu möglichen Zielen
        """

        directions = self.navigator.get_available_directions()
        current = self.navigator.current_node

        cy = self.graph.nodes[current]['y']
        cx = self.graph.nodes[current]['x']

        # Zeige jede verfügbare Richtung
        for direction_name, target_node in directions.items():
            if target_node is not None:
                # Hole Ziel-Koordinaten
                ty = self.graph.nodes[target_node]['y']
                tx = self.graph.nodes[target_node]['x']

                # Zeichne grüne Linie
                self.moving_parts += self.ax.plot([cx, tx], [cy, ty], 'g-',
                                                  linewidth=2, alpha=0.6, zorder=4)


    def draw_zoom_inset(self):
        """
        Zeichnet eine gezoomte Ansicht der aktuellen Position in der Ecke.

        ZWECK:
            Bei großen Karten sind Details nicht erkennbar.
            Diese Inset-Karte zeigt einen Zoom auf die aktuelle Kreuzung.

        VISUALISIERUNG:
            - Zeigt nur die unmittelbare Umgebung (ca. 200m Radius)
            - Aktuelle Position groß und deutlich
            - Verfügbare Richtungen klar beschriftet
            - Richtungspfeil gut sichtbar
        """

        # Lösche alten Inhalt
        self.ax_inset.clear()

        # Hole aktuelle Position
        pos = self.navigator.get_current_position()
        node = pos['node']
        heading = pos['heading']

        y = self.graph.nodes[node]['y']
        x = self.graph.nodes[node]['x']

        # Definiere Zoom-Radius (in GPS-Koordinaten)
        # 0.002° entspricht ca. 200m
        zoom_radius = 0.002

        # Setze Grenzen für gezoomte Ansicht
        self.ax_inset.set_xlim(x - zoom_radius, x + zoom_radius)
        self.ax_inset.set_ylim(y - zoom_radius, y + zoom_radius)

        # Zeichne relevante Straßen im Zoom-Bereich
        # (nur die Kanten, die von aktueller Position ausgehen)
        directions = self.navigator.get_available_directions()
        current = self.navigator.current_node

        cy = self.graph.nodes[current]['y']
        cx = self.graph.nodes[current]['x']

        # Zeichne verfügbare Routen als dicke Linien
        for direction_name, target_node in directions.items():
            if target_node is not None:
                ty = self.graph.nodes[target_node]['y']
                tx = self.graph.nodes[target_node]['x']

                # Farbe je nach Richtung
                color_map = {
                    'straight': '#00AA00',  # Grün
                    'left': '#0066FF',      # Blau
                    'right': '#FF6600',     # Orange
                    'back': '#888888'       # Grau
                }
                color = color_map.get(direction_name, '#000000')

                # Prüfe, ob Zielknoten im Zoom-Bereich liegt
                in_bounds = (x - zoom_radius <= tx <= x + zoom_radius and
                           y - zoom_radius <= ty <= y + zoom_radius)

                # Berechne Richtungsvektor
                dx_full = tx - cx
                dy_full = ty - cy
                length = np.sqrt(dx_full**2 + dy_full**2)

                if length > 0:
                    # Normalisiere Richtung
                    dx_norm = dx_full / length
                    dy_norm = dy_full / length

                    if not in_bounds:
                        # Zielknoten außerhalb: Clippe Linie an Zoom-Grenze
                        # Linie bis 85% des Zoom-Radius (etwas innerhalb)
                        clip_length = zoom_radius * 0.85
                        tx_clipped = cx + dx_norm * clip_length
                        ty_clipped = cy + dy_norm * clip_length

                        # Zeichne geclippte Linie mit gestricheltem Ende
                        self.ax_inset.plot([cx, tx_clipped], [cy, ty_clipped],
                                         color=color, linewidth=4, alpha=0.7,
                                         linestyle='--', zorder=2)

                        # Zeichne Pfeil am Ende (zeigt: Richtung geht weiter)
                        arrow_start = 0.0002
                        arrow_tip = FancyArrowPatch(
                            (tx_clipped - dx_norm * arrow_start, ty_clipped - dy_norm * arrow_start),
                            (tx_clipped, ty_clipped),
                            arrowstyle='->', mutation_scale=20,
                            color=color, linewidth=3, zorder=3
                        )
                        self.ax_inset.add_patch(arrow_tip)

                    else:
                        # Zielknoten ist im Zoom-Bereich: Zeichne normale Linie
                        self.ax_inset.plot([cx, tx], [cy, ty], color=color,
                                         linewidth=4, alpha=0.7, zorder=2)

                        # Zeichne Zielknoten
                        self.ax_inset.plot(tx, ty, 'o', color=color,
                                         markersize=12, zorder=3)

                    # Label am Anfang der Linie (nahe aktueller Position)
                    # So bleibt es immer innerhalb des Zoom-Bereichs
                    label_dist = 0.0004  # Abstand vom Zentrum
                    label_x = cx + dx_norm * label_dist
                    label_y = cy + dy_norm * label_dist

                    # Beschriftung
                    label_map = {
                        'straight': 'GERADEAUS',
                        'left': 'LINKS',
                        'right': 'RECHTS',
                        'back': 'ZURÜCK'
                    }
                    label = label_map.get(direction_name, '?')

                    self.ax_inset.text(label_x, label_y, label, fontsize=9,
                                     color=color, fontweight='bold',
                                     ha='center', va='center',
                                     bbox=dict(boxstyle='round,pad=0.3',
                                             facecolor='white', alpha=0.9,
                                             edgecolor=color, linewidth=1.5),
                                     zorder=4)

        # Zeichne aktuelle Position als großer roter Kreis
        self.ax_inset.plot(x, y, 'o', color='#FF0000', markersize=20, zorder=10,
                         markeredgecolor='white', markeredgewidth=3)

        # Zeichne Richtungspfeil (größer als in Hauptkarte)
        arrow_length = 0.0008
        heading_rad = np.radians(heading)
        dx = arrow_length * np.sin(heading_rad)
        dy = arrow_length * np.cos(heading_rad)

        arrow = FancyArrowPatch(
            (x, y), (x + dx, y + dy),
            arrowstyle='->', mutation_scale=40,
            color='yellow', linewidth=4, zorder=11
        )
        self.ax_inset.add_patch(arrow)

        # Titel für Inset
        self.ax_inset.set_title('Zoom: Aktuelle Kreuzung', fontsize=10, pad=5)

        # Achsen ausblenden (nur die Karte zeigen)
        self.ax_inset.set_xticks([])
        self.ax_inset.set_yticks([])

        # Rahmen um Inset
        for spine in self.ax_inset.spines.values():
            spine.set_edgecolor('black')
            spine.set_linewidth(2)


    def update(self):
        """
        Aktualisiert die gesamte Kartenansicht.

        ABLAUF:
            1. Zeichne Grundkarte neu
            2. Zeichne Position
            3. Zeichne Zoom-Inset
            4. Aktualisiere Anzeige
        """
        self.draw_base_map()
        self.draw_position()

        # Zoom-Inset nur zeichnen, wenn aktiviert
        if config.SHOW_ZOOM_INSET:
            self.draw_zoom_inset()

        self.fig.canvas.draw()  # Wichtig: Aktualisierung erzwingen


    def on_key_press(self, event):
        """
        Event-Handler für Tastatureingaben.

        PARAMETER:
            event: KeyEvent von matplotlib mit event.key = gedrückte Taste

        VERFÜGBARE TASTEN:
            'up'    : Geradeaus
            'left'  : Links
            'right' : Rechts
            'down'  : Zurück
            'q'     : Beenden
            'i'     : Info anzeigen
        """

        key = event.key

        if config.DEBUG_MODE:
            print(f"\n  Taste gedrückt: {key}")

        # Mapping von Tasten zu Richtungen
        key_to_direction = {
            'up': 'straight',
            'left': 'left',
            'right': 'right',
            'down': 'back'
        }

        # Navigation
        if key in key_to_direction:
            direction = key_to_direction[key]
            success = self.navigator.move(direction)

            if success:
                print(f"OK: Bewegung: {direction}")
                self.update()  # Karte neu zeichnen
            else:
                print(f"FEHLER: Bewegung '{direction}' nicht moeglich!")

        # Info anzeigen
        elif key == 'i':
            self._show_info()

        # Beenden
        elif key == 'q':
            print("\nProgramm wird beendet...")
            plt.close(self.fig)

        # Unbekannte Taste
        else:
            if config.DEBUG_MODE:
                print(f"   INFO: Unbekannte Taste (ignoriert)")


    def _show_info(self):
        """
        Zeigt ausführliche Informationen im Terminal an.
        """
        print("\n" + "="*60)
        print("AKTUELLE INFORMATION")
        print("="*60)

        pos = self.navigator.get_current_position()
        stats = self.navigator.get_statistics()
        directions = self.navigator.get_available_directions()

        print(f"Position:")
        print(f"   Knoten-ID: {pos['node']}")
        print(f"   GPS: {pos['coords'][0]:.6f}, {pos['coords'][1]:.6f}")
        print(f"   Blickrichtung: {pos['heading']:.1f}°")

        print(f"\nStatistiken:")
        print(f"   Besuchte Kreuzungen: {stats['visited_nodes']}")
        print(f"   Gefahrene Strecke: {stats['total_distance_km']:.2f} km")

        print(f"\nVerfuegbare Richtungen:")
        for direction, node in directions.items():
            status = f"-> Knoten {node}" if node is not None else "Nicht verfuegbar"
            print(f"   {direction.capitalize():10s}: {status}")

        print("="*60 + "\n")


    def run(self):
        """
        Startet die interaktive Karte.

        ABLAUF:
            1. Zeichne initiale Karte
            2. Zeige Fenster
            3. Warte auf Benutzer-Interaktion
        """

        print("\n" + "="*60)
        print("INTERAKTIVE NAVIGATION GESTARTET")
        print("="*60)
        print("Steuerung:")
        print("  ↑ (Pfeil hoch)  : Geradeaus")
        print("  ← (Pfeil links) : Links abbiegen")
        print("  → (Pfeil rechts): Rechts abbiegen")
        print("  ↓ (Pfeil runter): Umkehren")
        print("  I               : Informationen anzeigen")
        print("  Q               : Beenden")
        print("="*60 + "\n")

        # Zeichne initiale Karte
        self.update()

        # Zeige Fenster (blockiert bis Fenster geschlossen wird)
        plt.show()

        # Nach Schließen: Finale Statistiken
        print("\n" + "="*60)
        print("FINALE STATISTIKEN")
        print("="*60)
        stats = self.navigator.get_statistics()
        print(f"Besuchte Kreuzungen: {stats['visited_nodes']}")
        print(f"Gefahrene Strecke: {stats['total_distance_km']:.2f} km")
        print(f"Durchschn. pro Kreuzung: {stats['total_distance_km']/max(stats['visited_nodes']-1, 1):.2f} km")
        print("="*60 + "\n")


# ============================================================================
# TEST-CODE
# ============================================================================

if __name__ == "__main__":
    print("TEST: interactive_map.py")
    print("⚠️ Kann nicht alleinstehend getestet werden")
    print("   → Benötigt Graph und Navigator")
    print("   → Nutze main.py mit Phase 2")

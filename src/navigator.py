"""
NAVIGATOR MODUL
===============
Verantwortlich für die Navigation auf der Karte.

HAUPTAUFGABEN:
1. Startpunkt setzen und verwalten
2. Bewegungen auf dem Graphen durchführen
3. Mögliche Richtungen an Kreuzungen ermitteln
4. Position des "Autos" tracken

WICHTIGE KONZEPTE:
- current_node: Der aktuelle Knoten (Kreuzung), wo wir uns befinden
- current_edge: Die aktuelle Straße, auf der wir fahren (oder None, wenn an Kreuzung)
- heading: Die Richtung, in die wir schauen (in Grad: 0°=Nord, 90°=Ost, 180°=Süd, 270°=West)
"""

import networkx as nx
import numpy as np
import config


class Navigator:
    """
    Klasse zur Verwaltung der Position und Navigation auf der Karte.

    WARUM EINE KLASSE?
    - Speichert den Zustand (aktuelle Position, Richtung, etc.)
    - Alle Navigationsfunktionen an einem Ort
    - Einfacher zu erweitern (später: Routenhistorie, Statistiken, etc.)
    """

    def __init__(self, graph, start_node=None):
        """
        Initialisiert den Navigator.

        PARAMETER:
            graph: Der Straßen-Graph
            start_node: Startknoten (optional, sonst wird zufälliger gewählt)

        ABLAUF:
            1. Graph speichern
            2. Startpunkt setzen
            3. Bewegungshistorie initialisieren
        """
        self.graph = graph

        # Falls kein Startknoten angegeben, wähle zufälligen
        if start_node is None:
            import random
            start_node = random.choice(list(graph.nodes()))

        self.current_node = start_node  # Aktuelle Position
        self.current_edge = None        # Aktuell befahrene Straße (None = an Kreuzung)
        self.heading = 0.0              # Blickrichtung in Grad (0° = Nord)
        self.total_distance = 0.0       # Gesamt gefahrene Distanz in Metern

        # Historie: Welche Knoten haben wir besucht?
        self.visited_nodes = [start_node]

        if config.DEBUG_MODE:
            print(f"Startpunkt gesetzt: Knoten {start_node}")
            print(f"   GPS: {self._get_node_coords(start_node)}")


    def _get_node_coords(self, node):
        """
        Gibt die GPS-Koordinaten eines Knotens zurück.

        PARAMETER:
            node: Knoten-ID

        RÜCKGABE:
            tuple: (Breitengrad, Längengrad)

        TECHNISCHER HINTERGRUND:
            - OSM speichert für jeden Knoten 'x' (Längengrad) und 'y' (Breitengrad)
            - x = Longitude = Ost-West Position
            - y = Latitude = Nord-Süd Position
        """
        node_data = self.graph.nodes[node]
        return (node_data['y'], node_data['x'])  # (Breitengrad, Längengrad)


    def get_current_position(self):
        """
        Gibt die aktuelle Position zurück.

        RÜCKGABE:
            dict: {
                'node': Aktuelle Knoten-ID,
                'coords': (lat, lon),
                'heading': Richtung in Grad,
                'distance': Gesamt gefahrene Distanz
            }
        """
        return {
            'node': self.current_node,
            'coords': self._get_node_coords(self.current_node),
            'heading': self.heading,
            'distance': self.total_distance
        }


    def get_available_directions(self):
        """
        Ermittelt alle möglichen Fahrtrichtungen von der aktuellen Position.

        RÜCKGABE:
            dict: {
                'straight': Knoten-ID oder None,
                'left': Knoten-ID oder None,
                'right': Knoten-ID oder None,
                'back': Knoten-ID oder None
            }

        ABLAUF:
            1. Finde alle Nachbarknoten (ausgehende Kanten)
            2. Berechne die Richtung zu jedem Nachbarn
            3. Vergleiche mit aktueller Blickrichtung
            4. Klassifiziere als links/rechts/geradeaus/zurück
        """

        # An welcher Kreuzung sind wir?
        current = self.current_node

        # Finde alle Nachbarknoten (wohin können wir fahren?)
        # graph.successors() gibt alle Knoten zurück, zu denen eine ausgehende Kante existiert
        neighbors = list(self.graph.successors(current))

        if config.DEBUG_MODE:
            print(f"\nAnalysiere Kreuzung {current}")
            print(f"   Mögliche Ausfahrten: {len(neighbors)}")

        # Keine Ausfahrten = Sackgasse
        if len(neighbors) == 0:
            return {'straight': None, 'left': None, 'right': None, 'back': None}

        # Berechne Richtungen zu allen Nachbarn
        directions = {}
        for neighbor in neighbors:
            # Berechne Winkel von aktueller Position zum Nachbarn
            angle = self._calculate_bearing(current, neighbor)

            # Relativer Winkel zur aktuellen Blickrichtung
            relative_angle = self._normalize_angle(angle - self.heading)

            directions[neighbor] = {
                'absolute_angle': angle,      # Kompass-Richtung
                'relative_angle': relative_angle  # Relativ zu unserer Blickrichtung
            }

            if config.DEBUG_MODE:
                print(f"   → Knoten {neighbor}: {angle:.1f}° (relativ: {relative_angle:.1f}°)")

        # Klassifiziere Richtungen
        classified = {'straight': None, 'left': None, 'right': None, 'back': None}

        for neighbor, angles in directions.items():
            rel_angle = angles['relative_angle']

            # Geradeaus: -45° bis +45°
            if -45 <= rel_angle <= 45:
                classified['straight'] = neighbor

            # Rechts: 45° bis 135°
            elif 45 < rel_angle <= 135:
                classified['right'] = neighbor

            # Zurück: 135° bis 180° oder -180° bis -135°
            elif rel_angle > 135 or rel_angle < -135:
                classified['back'] = neighbor

            # Links: -135° bis -45°
            else:
                classified['left'] = neighbor

        return classified


    def _calculate_bearing(self, node1, node2):
        """
        Berechnet die Kompass-Richtung von node1 zu node2.

        PARAMETER:
            node1, node2: Knoten-IDs

        RÜCKGABE:
            float: Winkel in Grad (0° = Nord, 90° = Ost, 180° = Süd, 270° = West)

        MATHEMATISCHER HINTERGRUND:
            - Verwendet GPS-Koordinaten (Längen-/Breitengrad)
            - Formel: arctan2(Δlon, Δlat) - berücksichtigt Erdkrümmung vereinfacht
            - arctan2 gibt Werte von -180° bis +180° zurück
            - Wir normalisieren auf 0° bis 360°
        """

        # Hole Koordinaten
        lat1, lon1 = self._get_node_coords(node1)
        lat2, lon2 = self._get_node_coords(node2)

        # Berechne Differenzen
        # Wichtig: Wir müssen Breitengrad-Konvergenz berücksichtigen
        # (Längengrade sind am Äquator weiter auseinander als an den Polen)
        d_lon = lon2 - lon1
        d_lat = lat2 - lat1

        # Korrigiere Längengrad für Breitengrad
        d_lon_corrected = d_lon * np.cos(np.radians((lat1 + lat2) / 2))

        # Berechne Winkel mit arctan2
        # arctan2(x, y) gibt Winkel von y-Achse (Nord) zu Punkt (x, y)
        angle_rad = np.arctan2(d_lon_corrected, d_lat)

        # Konvertiere zu Grad
        angle_deg = np.degrees(angle_rad)

        # Normalisiere auf 0° bis 360°
        if angle_deg < 0:
            angle_deg += 360

        return angle_deg


    def _normalize_angle(self, angle):
        """
        Normalisiert einen Winkel auf -180° bis +180°.

        WARUM?
            Für relative Winkel ist es intuitiver:
            - Positiv = rechts drehen
            - Negativ = links drehen
            - Beispiel: 350° wird zu -10° (kleiner Linksdreh statt großer Rechtsdreh)
        """
        while angle > 180:
            angle -= 360
        while angle < -180:
            angle += 360
        return angle


    def move(self, direction):
        """
        Bewegt den Navigator in eine Richtung.

        PARAMETER:
            direction (str): 'straight', 'left', 'right', oder 'back'

        RÜCKGABE:
            bool: True wenn Bewegung erfolgreich, False wenn nicht möglich

        ABLAUF:
            1. Prüfe, ob Bewegung in diese Richtung möglich ist
            2. Hole Zielknoten
            3. Aktualisiere Position und Blickrichtung
            4. Speichere Historie
            5. Aktualisiere gefahrene Distanz
        """

        # Hole verfügbare Richtungen
        available = self.get_available_directions()

        # Prüfe, ob Bewegung möglich
        if direction not in available or available[direction] is None:
            print(f"FEHLER: Bewegung '{direction}' nicht moeglich!")
            return False

        # Hole Zielknoten
        target_node = available[direction]
        previous_node = self.current_node

        # Berechne Distanz
        edge_data = self.graph.get_edge_data(self.current_node, target_node)
        # edge_data ist ein dict mit allen parallelen Kanten (z.B. Hin- und Rückrichtung)
        # Wir nehmen die erste (Key 0)
        distance = edge_data[0].get('length', 0)  # Länge in Metern

        # Aktualisiere Position
        self.current_node = target_node
        self.heading = self._calculate_bearing(previous_node, target_node)
        self.total_distance += distance
        self.visited_nodes.append(target_node)

        if config.DEBUG_MODE:
            print(f"\nBewegung: {direction}")
            print(f"   Von: {previous_node}")
            print(f"   Nach: {target_node}")
            print(f"   Distanz: {distance:.1f} m")
            print(f"   Neue Richtung: {self.heading:.1f}°")
            print(f"   Gesamt gefahren: {self.total_distance:.1f} m")

        return True


    def remove_last_visited(self):
        """
        Entfernt letzten Knoten aus Historie.

        NUTZEN:
            Sackgassen-Bereinigung: Der Sackgassen-Knoten
            soll nicht in der Route bleiben.

        RÜCKGABE:
            Der entfernte Knoten (oder None wenn Liste zu kurz)

        BEISPIEL:
            visited_nodes = [A, B, C, D]
            remove_last_visited() → Rückgabe: D
            visited_nodes = [A, B, C]
        """
        if len(self.visited_nodes) > 1:
            removed = self.visited_nodes.pop()
            if config.DEBUG_MODE:
                print(f"   Entferne Knoten {removed} aus Historie")
            return removed
        return None


    def get_statistics(self):
        """
        Gibt Statistiken über die bisherige Fahrt zurück.

        RÜCKGABE:
            dict: Verschiedene Statistiken
        """
        return {
            'visited_nodes': len(self.visited_nodes),
            'total_distance_m': self.total_distance,
            'total_distance_km': self.total_distance / 1000,
            'current_position': self.get_current_position()
        }


# ============================================================================
# HILFSFUNKTIONEN
# ============================================================================

def find_nearest_node(graph, lat, lon):
    """
    Findet den nächstgelegenen Knoten zu GPS-Koordinaten.

    NUTZEN:
        Wenn der Benutzer später einen Punkt auf der Karte klickt,
        müssen wir den nächsten Straßenknoten finden.

    PARAMETER:
        graph: Der Straßen-Graph
        lat: Breitengrad
        lon: Längengrad

    RÜCKGABE:
        Knoten-ID des nächstgelegenen Knotens
    """
    import osmnx as ox
    return ox.distance.nearest_nodes(graph, lon, lat)


# ============================================================================
# TEST-CODE
# ============================================================================

if __name__ == "__main__":
    print("TEST: navigator.py")
    print("⚠️ Kann nicht alleinstehend getestet werden")
    print("   → Benötigt einen geladenen Graph")
    print("   → Nutze main.py mit Phase 2")

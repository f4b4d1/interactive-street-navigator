"""
NAVIGATOR MODUL
===============
Das "Gehirn" der Navigation: Welche Straßen gehen von hier ab, und in welche
Richtung liegen sie aus Sicht des Autos?

WICHTIGE KONZEPTE:
- edge:    Eine Fahrtrichtung einer Straße, beschrieben durch (von, nach, key)
- heading: Blickrichtung in Grad (0° = Nord, 90° = Ost, 180° = Süd, 270° = West)
- Exit:    Eine Ausfahrt an einer Kreuzung, relativ zur Blickrichtung

ZWEI TYPISCHE FEHLER, DIE HIER VERMIEDEN WERDEN:
1. Pro Richtung nur EINE Straße merken. An einer Kreuzung mit zwei Straßen
   nach links würde die erste überschrieben und wäre nie befahrbar.
   -> get_exits() liefert deshalb eine Liste mit ALLEN Ausfahrten.
2. Den Winkel per Luftlinie zur nächsten Kreuzung messen. Eine kurvige Straße
   kann nach links abgehen und trotzdem rechts enden.
   -> Gemessen wird auf den ersten bzw. letzten Metern der echten Straße.
"""

import random
from dataclasses import dataclass

import config
from geo import bearing, normalize_angle, point_along

# So viele Meter der Straße zählen für ihre Richtung an der Kreuzung
LOOK_DISTANCE_M = 15


@dataclass(frozen=True)
class Exit:
    """Eine Ausfahrt an einer Kreuzung."""
    edge: tuple        # (von, nach, key)
    angle: float       # relativ zur Blickrichtung: negativ = links, positiv = rechts
    direction: str     # 'left', 'straight', 'right' oder 'back'

    @property
    def target(self):
        return self.edge[1]


def departure_heading(data):
    """Kompass-Richtung, in der eine Straße losgeht."""
    coords = data["coords"]
    return bearing(*coords[0], *point_along(coords, LOOK_DISTANCE_M))


def arrival_heading(data):
    """Kompass-Richtung, in der man am Ende einer Straße ankommt."""
    coords = data["coords"]
    return bearing(*point_along(coords[::-1], LOOK_DISTANCE_M), *coords[-1])


def find_exits(graph, node, heading, arrived_by=None):
    """
    Alle Ausfahrten einer Kreuzung, sortiert von ganz links nach ganz rechts.

    PARAMETER:
        heading:    Blickrichtung beim Ankommen
        arrived_by: Kante, über die wir gekommen sind (für das Erkennen der
                    Wende). None = wir stehen noch am Startpunkt.

    KLASSIFIZIERUNG:
        back      die Straße, aus der wir kommen (= wenden)
        straight  die Ausfahrt, die am wenigsten abknickt (höchstens 45°)
        left      alles links davon
        right     alles rechts davon
    """
    came_from = graph.edges[arrived_by]["reverse"] if arrived_by else None

    candidates = []
    for edge in graph.out_edges(node, keys=True):
        angle = normalize_angle(departure_heading(graph.edges[edge]) - heading)
        candidates.append((angle, edge))
    candidates.sort(key=lambda item: item[0])

    ahead = [item for item in candidates if item[1] != came_from and abs(item[0]) <= 45]
    straight = min(ahead, key=lambda item: abs(item[0]), default=None)

    exits = []
    for angle, edge in candidates:
        if edge == came_from:
            direction = "back"
        elif straight and edge == straight[1]:
            direction = "straight"
        else:
            reference = straight[0] if straight else 0
            direction = "left" if angle < reference else "right"
        exits.append(Exit(edge, angle, direction))
    return exits


def is_dead_end(exits):
    """Sackgasse: Man kann nur noch wenden."""
    return bool(exits) and all(exit_.direction == "back" for exit_ in exits)


class Navigator:
    """Merkt sich Position, Blickrichtung und die bisherige Fahrt."""

    def __init__(self, graph, start_node=None):
        self.graph = graph
        self.current_node = start_node if start_node is not None else random.choice(list(graph))
        self.current_edge = None        # Straße, über die wir gekommen sind
        self.heading = 0.0              # Blickrichtung in Grad
        self.total_distance = 0.0       # gefahrene Meter
        self.visited_nodes = [self.current_node]
        self.path = []                  # alle gefahrenen Kanten

    def _get_node_coords(self, node):
        """GPS-Koordinaten eines Knotens als (Breitengrad, Längengrad)."""
        data = self.graph.nodes[node]
        return data["y"], data["x"]

    def get_current_position(self):
        return {
            "node": self.current_node,
            "coords": self._get_node_coords(self.current_node),
            "heading": self.heading,
            "distance": self.total_distance,
        }

    def get_exits(self):
        """ALLE Ausfahrten der aktuellen Kreuzung, von links nach rechts."""
        return find_exits(self.graph, self.current_node, self.heading, self.current_edge)

    def get_available_directions(self):
        """
        Kurzform für die Pfeiltasten: pro Richtung ein Zielknoten (oder None).
        Gibt es mehrere Straßen in einer Richtung, zählt die deutlichste
        (am nächsten an 90°). Die vollständige Liste liefert get_exits().
        """
        return {name: exit_.target if exit_ else None
                for name, exit_ in self._best_exits().items()}

    def _best_exits(self):
        ideal = {"straight": 0, "left": -90, "right": 90, "back": 180}
        exits = self.get_exits()
        return {
            name: min((e for e in exits if e.direction == name),
                      key=lambda e: abs(normalize_angle(e.angle - ideal[name])), default=None)
            for name in ideal
        }

    def move(self, direction):
        """Fährt nach 'straight', 'left', 'right' oder 'back'. False = geht nicht."""
        chosen = self._best_exits().get(direction)
        if chosen is None:
            return False
        self.drive(chosen.edge)
        return True

    def drive(self, edge):
        """Fährt eine bestimmte Kante entlang bis zur nächsten Kreuzung."""
        if edge[0] != self.current_node:
            raise ValueError(f"Kante {edge} beginnt nicht an Knoten {self.current_node}")
        data = self.graph.edges[edge]
        self.current_node = edge[1]
        self.current_edge = edge
        self.heading = arrival_heading(data)
        self.total_distance += data["length"]
        self.visited_nodes.append(edge[1])
        self.path.append(edge)

        if config.DEBUG_MODE:
            print(f"{data['street'] or data['road']}: {data['length']:.0f} m, "
                  f"Blickrichtung {self.heading:.0f}°")

    def get_statistics(self):
        return {
            "visited_nodes": len(self.visited_nodes),
            "total_distance_m": self.total_distance,
            "total_distance_km": self.total_distance / 1000,
            "current_position": self.get_current_position(),
        }

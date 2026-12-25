"""
NAVIGATOR MODULE
================
The "brain" of the navigation: which streets leave from here, and in which
direction do they lie as seen from the car?

KEY CONCEPTS:
- edge:    One driving direction of a street, described by (from, to, key)
- heading: Viewing direction in degrees (0° = north, 90° = east, 180° = south, 270° = west)
- Exit:    An exit at a junction, relative to the heading

TWO TYPICAL MISTAKES THAT ARE AVOIDED HERE:
1. Remembering only ONE street per direction. At a junction with two streets
   to the left, the first one would be overwritten and could never be driven.
   -> That is why get_exits() returns a list of ALL exits.
2. Measuring the angle as the crow flies to the next junction. A winding street
   can leave to the left and still end up on the right.
   -> The angle is measured on the first or last metres of the real street.
"""

import random
from dataclasses import dataclass

import config
from geo import bearing, normalize_angle, point_along

# This many metres of a street count towards its direction at the junction
LOOK_DISTANCE_M = 15


@dataclass(frozen=True)
class Exit:
    """An exit at a junction."""
    edge: tuple        # (from, to, key)
    angle: float       # relative to the heading: negative = left, positive = right
    direction: str     # 'left', 'straight', 'right' or 'back'

    @property
    def target(self):
        return self.edge[1]


def departure_heading(data):
    """Compass direction in which a street starts."""
    coords = data["coords"]
    return bearing(*coords[0], *point_along(coords, LOOK_DISTANCE_M))


def arrival_heading(data):
    """Compass direction in which you arrive at the end of a street."""
    coords = data["coords"]
    return bearing(*point_along(coords[::-1], LOOK_DISTANCE_M), *coords[-1])


def find_exits(graph, node, heading, arrived_by=None):
    """
    All exits of a junction, sorted from far left to far right.

    PARAMETERS:
        heading:    heading on arrival
        arrived_by: edge we arrived on (to recognise the U-turn).
                    None = we are still at the starting point.

    CLASSIFICATION:
        back      the street we came from (= turn around)
        straight  the exit that bends the least (45° at most)
        left      everything to the left of it
        right     everything to the right of it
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


def best_exit(exits, direction):
    """The clearest exit in a direction ('left' = closest to 90°), or None."""
    ideal = {"straight": 0, "left": -90, "right": 90, "back": 180}[direction]
    return min((e for e in exits if e.direction == direction),
               key=lambda e: abs(normalize_angle(e.angle - ideal)), default=None)


def find_dead_ends(graph):
    """
    All edges that lead into a dead end: whoever takes them can only come back
    the same way. This includes streets that merely branch into dead ends.

    HOW IT WORKS:
        Count for every edge how many ways lead onwards. An edge with none is a
        dead end - and is then no way onwards for the edges before it either.
    """
    onwards = {edge: sum(other != graph.edges[edge]["reverse"]
                         for other in graph.out_edges(edge[1], keys=True))
               for edge in graph.edges(keys=True)}
    queue = [edge for edge, count in onwards.items() if count == 0]
    dead = set(queue)
    while queue:
        edge = queue.pop()
        for before in graph.in_edges(edge[0], keys=True):
            if before in dead or graph.edges[before]["reverse"] == edge:
                continue
            onwards[before] -= 1
            if onwards[before] == 0:
                dead.add(before)
                queue.append(before)
    return dead


class Navigator:
    """Keeps track of position, heading and the drive so far."""

    def __init__(self, graph, start_node=None):
        self.graph = graph
        self.current_node = start_node if start_node is not None else random.choice(list(graph))
        self.current_edge = None        # street we arrived on
        self.heading = 0.0              # heading in degrees
        self.total_distance = 0.0       # metres driven
        self.visited_nodes = [self.current_node]
        self.path = []                  # all edges driven

    def _get_node_coords(self, node):
        """GPS coordinates of a node as (latitude, longitude)."""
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
        """ALL exits of the current junction, from left to right."""
        return find_exits(self.graph, self.current_node, self.heading, self.current_edge)

    def get_available_directions(self):
        """
        Short form for the arrow keys: one destination node per direction (or None).
        If there are several streets in one direction, the clearest one counts
        (closest to 90°). get_exits() returns the complete list.
        """
        return {name: exit_.target if exit_ else None
                for name, exit_ in self._best_exits().items()}

    def _best_exits(self):
        exits = self.get_exits()
        return {name: best_exit(exits, name) for name in ("straight", "left", "right", "back")}

    def move(self, direction):
        """Drives 'straight', 'left', 'right' or 'back'. False = not possible."""
        chosen = self._best_exits().get(direction)
        if chosen is None:
            return False
        self.drive(chosen.edge)
        return True

    def drive(self, edge):
        """Drives along a specific edge to the next junction."""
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

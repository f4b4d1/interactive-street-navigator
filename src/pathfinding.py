"""
PATHFINDING MODUL (Phase 6)
===========================
Vier Algorithmen suchen denselben Weg - und verraten, wie sie dabei vorgehen.

DIE GEMEINSAME IDEE:
    Alle vier führen eine Warteschlange mit entdeckten Kreuzungen und nehmen
    immer die mit der kleinsten Priorität heraus. Nur die Priorität ist anders:

    Dijkstra        bisherige Kosten                 -> breitet sich wie Wasser aus
    A*              bisherige Kosten + Schätzung     -> strebt Richtung Ziel
    Greedy          nur die Schätzung                -> schnell, aber oft Umwege
    Bidirektional   Dijkstra von Start UND Ziel      -> zwei kleine Kreise statt
                                                        eines großen

WAS IST DIE "SCHÄTZUNG" (HEURISTIK)?
    Die Luftlinie zum Ziel. Sie ist nie länger als der echte Weg. Genau
    deshalb findet A* garantiert den besten Weg.
"""

import heapq
import itertools
import math
import time
from dataclasses import dataclass, field

# Ein Höhenmeter bergauf zählt beim flachen Profil so viel wie 40 m Strecke
CLIMB_PENALTY = 40

PROFILES = ("time", "length", "flat")


@dataclass
class SearchResult:
    algorithm: str
    path: list = field(default_factory=list)      # Kanten vom Start zum Ziel
    cost: float = math.inf
    # Kante -> (Schritt, in dem sie entdeckt wurde; Schritt, in dem ihr Ende dran war)
    explored: dict = field(default_factory=dict)
    steps: int = 0                                # untersuchte Kreuzungen
    milliseconds: float = 0.0

    @property
    def found(self):
        return math.isfinite(self.cost)


def edge_cost(data, profile):
    """Kosten einer Kante: Fahrzeit, Strecke oder Strecke plus Steigung."""
    if profile == "time":
        return data["time"]
    if profile == "flat":
        return data["length"] + CLIMB_PENALTY * data.get("ascent", 0.0)
    return data["length"]


def make_heuristic(graph, goal, profile):
    """Untere Schranke für die Restkosten: Luftlinie (bei Zeit: mit Höchsttempo)."""
    gx, gy = graph.nodes[goal]["px"], graph.nodes[goal]["py"]
    scale = 1.0
    if profile == "time":
        fastest = graph.graph.get("max_speed") or max(d["speed"] for *_, d in graph.edges(data=True))
        graph.graph["max_speed"] = fastest
        scale = 3.6 / fastest

    def estimate(node):
        data = graph.nodes[node]
        return math.hypot(data["px"] - gx, data["py"] - gy) * scale
    return estimate


def _search(graph, start, goal, profile, priority, name):
    """Der gemeinsame Kern von Dijkstra, A* und Greedy."""
    result = SearchResult(name)
    costs, came_by, settled_at = {start: 0.0}, {}, {}
    order = itertools.count()                     # Gleichstand: wer zuerst kam
    queue = [(priority(0.0, start), next(order), start)]

    while queue:
        _, _, node = heapq.heappop(queue)
        if node in settled_at:
            continue
        settled_at[node] = len(settled_at)
        if node == goal:
            result.cost = costs[node]
            result.path = _walk_back(came_by, goal)
            break
        for edge in graph.out_edges(node, keys=True):
            target = edge[1]
            result.explored[edge] = settled_at[node]
            if target in settled_at:
                continue
            cost = costs[node] + edge_cost(graph.edges[edge], profile)
            if cost < costs.get(target, math.inf):
                costs[target] = cost
                came_by[target] = edge
                heapq.heappush(queue, (priority(cost, target), next(order), target))

    result.steps = len(settled_at)
    result.explored = _with_end_steps(result.explored, settled_at, result.steps, end=1)
    return result


def _walk_back(came_by, node, forward=True):
    """Verfolgt die gemerkten Kanten bis zum Anfang der Suche zurück."""
    path = []
    while node in came_by:
        edge = came_by[node]
        path.append(edge)
        node = edge[0] if forward else edge[1]
    return path[::-1] if forward else path


def _with_end_steps(explored, settled_at, total, end):
    """Ergänzt pro Kante, wann ihr anderes Ende untersucht wurde (für die Animation)."""
    return {edge: (step, max(step, settled_at.get(edge[end], total)))
            for edge, step in explored.items()}


def dijkstra(graph, start, goal, profile="length"):
    return _search(graph, start, goal, profile, lambda cost, node: cost, "dijkstra")


def astar(graph, start, goal, profile="length"):
    estimate = make_heuristic(graph, goal, profile)
    return _search(graph, start, goal, profile, lambda cost, node: cost + estimate(node), "astar")


def greedy(graph, start, goal, profile="length"):
    estimate = make_heuristic(graph, goal, profile)
    return _search(graph, start, goal, profile, lambda cost, node: estimate(node), "greedy")


def bidirectional(graph, start, goal, profile="length"):
    """
    Dijkstra von beiden Seiten. Die Suche vom Ziel aus läuft die Kanten
    rückwärts. Fertig ist sie nicht beim ersten Treffen, sondern erst, wenn
    kein noch offener Weg besser sein kann als der beste gefundene.
    """
    result = SearchResult("bidirectional")
    if start == goal:
        result.cost, result.steps = 0.0, 1
        return result

    costs = [{start: 0.0}, {goal: 0.0}]
    came_by = [{}, {}]
    settled = [{}, {}]
    explored = [{}, {}]
    order = itertools.count()
    queues = [[(0.0, next(order), start)], [(0.0, next(order), goal)]]
    best, meeting, step = math.inf, None, 0

    while queues[0] and queues[1]:
        if queues[0][0][0] + queues[1][0][0] >= best:
            break
        side = 0 if queues[0][0][0] <= queues[1][0][0] else 1
        cost_here, _, node = heapq.heappop(queues[side])
        if node in settled[side]:
            continue
        settled[side][node] = step
        edges = graph.out_edges(node, keys=True) if side == 0 else graph.in_edges(node, keys=True)
        for edge in edges:
            target = edge[1 - side]
            explored[side][edge] = step
            if target in settled[side]:
                continue
            cost = cost_here + edge_cost(graph.edges[edge], profile)
            if cost < costs[side].get(target, math.inf):
                costs[side][target] = cost
                came_by[side][target] = edge
                heapq.heappush(queues[side], (cost, next(order), target))
            total = costs[side][target] + costs[1 - side].get(target, math.inf)
            if total < best:
                best, meeting = total, target
        step += 1

    result.steps = step
    forward = _with_end_steps(explored[0], settled[0], step, end=1)
    # Vom Ziel aus wird jede Kante rückwärts entdeckt: erst ihr Ende, dann ihr Anfang
    for edge, (near, far) in _with_end_steps(explored[1], settled[1], step, end=0).items():
        forward.setdefault(edge, (far, near))
    result.explored = forward

    if meeting is not None:
        result.cost = best
        result.path = _walk_back(came_by[0], meeting) + _walk_back(came_by[1], meeting, forward=False)
    return result


ALGORITHMS = {
    "dijkstra": dijkstra,
    "astar": astar,
    "bidirectional": bidirectional,
    "greedy": greedy,
}


def find_path(graph, start, goal, algorithm="astar", profile="length"):
    """Startet einen Algorithmus und misst seine Laufzeit."""
    began = time.perf_counter()
    result = ALGORITHMS[algorithm](graph, start, goal, profile)
    result.milliseconds = (time.perf_counter() - began) * 1000
    return result


def reachable(graph, start, max_seconds):
    """
    Wie weit kommt man in einer bestimmten Zeit? (Isochrone)
    RÜCKGABE: {Knoten: Sekunden ab Start}
    """
    times, queue, done = {start: 0.0}, [(0.0, 0, start)], {}
    order = itertools.count(1)
    while queue:
        seconds, _, node = heapq.heappop(queue)
        if node in done:
            continue
        done[node] = seconds
        for _, target, data in graph.out_edges(node, data=True):
            arrival = seconds + data["time"]
            if arrival <= max_seconds and arrival < times.get(target, math.inf):
                times[target] = arrival
                heapq.heappush(queue, (arrival, next(order), target))
    return done

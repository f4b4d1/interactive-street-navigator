"""
PATHFINDING MODULE (phase 6)
============================
Four algorithms look for the same route - and reveal how they go about it.

THE SHARED IDEA:
    All four keep a queue of discovered junctions and always take out the one
    with the smallest priority. Only the priority differs:

    Dijkstra        cost so far                      -> spreads out like water
    A*              cost so far + estimate           -> heads towards the goal
    Greedy          estimate only                    -> fast, but often detours
    Bidirectional   Dijkstra from start AND goal     -> two small circles instead
                                                        of one large one

WHAT IS THE "ESTIMATE" (HEURISTIC)?
    The straight-line distance to the goal. It is never longer than the real
    route. That is exactly why A* is guaranteed to find the best route.
"""

import heapq
import itertools
import math
import time
from dataclasses import dataclass, field

# In the flat profile, one metre of climb counts as much as 40 m of distance
CLIMB_PENALTY = 40

PROFILES = ("time", "length", "flat")


@dataclass
class SearchResult:
    algorithm: str
    path: list = field(default_factory=list)      # edges from start to goal
    cost: float = math.inf
    # edge -> (step in which it was discovered; step in which its end was examined)
    explored: dict = field(default_factory=dict)
    steps: int = 0                                # junctions examined
    milliseconds: float = 0.0

    @property
    def found(self):
        return math.isfinite(self.cost)


def edge_cost(data, profile):
    """Cost of an edge: travel time, distance, or distance plus climb."""
    if profile == "time":
        return data["time"]
    if profile == "flat":
        return data["length"] + CLIMB_PENALTY * data.get("ascent", 0.0)
    return data["length"]


def make_heuristic(graph, goal, profile):
    """Lower bound for the remaining cost: straight line (for time: at top speed)."""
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


def _search(graph, start, goal, profile, blocked, priority, name):
    """The shared core of Dijkstra, A* and greedy. Edges in `blocked` are never used."""
    result = SearchResult(name)
    costs, came_by, settled_at = {start: 0.0}, {}, {}
    order = itertools.count()                     # tie: first come, first served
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
            if edge in blocked:
                continue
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
    """Follows the remembered edges back to where the search began."""
    path = []
    while node in came_by:
        edge = came_by[node]
        path.append(edge)
        node = edge[0] if forward else edge[1]
    return path[::-1] if forward else path


def _with_end_steps(explored, settled_at, total, end):
    """Adds for each edge when its other end was examined (for the animation)."""
    return {edge: (step, max(step, settled_at.get(edge[end], total)))
            for edge, step in explored.items()}


def dijkstra(graph, start, goal, profile="length", blocked=frozenset()):
    return _search(graph, start, goal, profile, blocked, lambda cost, node: cost, "dijkstra")


def astar(graph, start, goal, profile="length", blocked=frozenset()):
    estimate = make_heuristic(graph, goal, profile)
    return _search(graph, start, goal, profile, blocked, lambda cost, node: cost + estimate(node), "astar")


def greedy(graph, start, goal, profile="length", blocked=frozenset()):
    estimate = make_heuristic(graph, goal, profile)
    return _search(graph, start, goal, profile, blocked, lambda cost, node: estimate(node), "greedy")


def bidirectional(graph, start, goal, profile="length", blocked=frozenset()):
    """
    Dijkstra from both sides. The search from the goal follows the edges
    backwards. It is not finished at the first meeting, but only when no route
    that is still open can be better than the best one found.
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
            if edge in blocked:
                continue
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
    # From the goal, every edge is discovered backwards: first its end, then its start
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


def find_path(graph, start, goal, algorithm="astar", profile="length", blocked=frozenset()):
    """Runs an algorithm and measures its running time."""
    began = time.perf_counter()
    result = ALGORITHMS[algorithm](graph, start, goal, profile, blocked)
    result.milliseconds = (time.perf_counter() - began) * 1000
    return result


def reachable(graph, start, max_seconds, blocked=frozenset()):
    """
    How far can you get in a given time? (isochrone)
    RETURNS: {node: seconds from start}
    """
    times, queue, done = {start: 0.0}, [(0.0, 0, start)], {}
    order = itertools.count(1)
    while queue:
        seconds, _, node = heapq.heappop(queue)
        if node in done:
            continue
        done[node] = seconds
        for edge in graph.out_edges(node, keys=True):
            if edge in blocked:
                continue
            target = edge[1]
            arrival = seconds + graph.edges[edge]["time"]
            if arrival <= max_seconds and arrival < times.get(target, math.inf):
                times[target] = arrival
                heapq.heappush(queue, (arrival, next(order), target))
    return done

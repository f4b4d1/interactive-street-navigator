"""
ROAD FILTER MODULE (phase 5)
============================
Avoids certain street types, for example motorways or forest tracks.

THE IDEA:
    Edges of an avoided type are blocked: the search never enters them. All
    algorithms get the same set of blocked edges, so they stay comparable.

WHAT IF THERE IS NO WAY AROUND?
    A destination can lie right on an avoided street. Then the streets that are really
    needed are released again - as few metres of them as possible.
"""

import heapq
import itertools
import math

ROAD_GROUPS = {
    "motorways": {"motorway", "motorway_link", "trunk", "trunk_link"},
    "calm": {"living_street"},
    # Only part of the map if NETWORK_TYPE in config.py is not "drive"
    "tracks": {"track"},
}


def road_types(data):
    """All types of an edge. OSM returns a list if the type changes along the way."""
    value = data.get("highway") or data["road"]
    return set(value) if isinstance(value, list) else {value}


def groups_in(graph):
    """Which groups exist in this city? Only these are offered for avoiding."""
    present = set().union(*(road_types(data) for *_, data in graph.edges(data=True)))
    return [name for name, types in ROAD_GROUPS.items() if types & present]


def blocked_edges(graph, avoid, start, goal=None):
    """
    Edges the search must not use.

    PARAMETERS:
        avoid:  names from ROAD_GROUPS
        goal:   must stay reachable. None = the car only has to be able to leave
                the avoided streets (for the reachability).
    """
    types = set().union(*(ROAD_GROUPS[name] for name in avoid))
    blocked = {(u, v, key) for u, v, key, data in graph.edges(keys=True, data=True)
               if road_types(data) & types}
    return blocked - _unavoidable(graph, blocked, start, goal) if blocked else blocked


def _unavoidable(graph, blocked, start, goal):
    """Dijkstra in which only the metres on blocked edges cost anything."""
    costs, came_by, done = {start: 0.0}, {}, set()
    order = itertools.count()
    queue = [(0.0, next(order), start)]
    while queue:
        cost, _, node = heapq.heappop(queue)
        if node in done:
            continue
        done.add(node)
        edges = list(graph.out_edges(node, keys=True))
        if node == goal or (goal is None and any(edge not in blocked for edge in edges)):
            needed = set()
            while node in came_by:
                needed.add(came_by[node])
                node = came_by[node][0]
            return needed & blocked
        for edge in edges:
            total = cost + (graph.edges[edge]["length"] if edge in blocked else 0.0)
            if total < costs.get(edge[1], math.inf):
                costs[edge[1]] = total
                came_by[edge[1]] = edge
                heapq.heappush(queue, (total, next(order), edge[1]))
    return set()

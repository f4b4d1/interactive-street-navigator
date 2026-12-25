"""
Tests for navigation, commands and pathfinding.
Run:  python -m unittest discover tests
"""

import random
import sys
import unittest
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from commands import CommandError, parse_commands, run_commands  # noqa: E402
from directions import describe_route  # noqa: E402
from geo import bearing, line_length, normalize_angle  # noqa: E402
from map_loader import _find_reverse, _parse_speed  # noqa: E402
from navigator import Navigator, find_dead_ends, find_exits  # noqa: E402
from pathfinding import ALGORITHMS, edge_cost, find_path, reachable  # noqa: E402
from road_filter import blocked_edges, groups_in  # noqa: E402


def build(nodes, streets):
    """Small test map. streets: (from, to, {extras}), extras: oneway, via, name, ..."""
    graph = nx.MultiDiGraph()
    for name, (x, y) in nodes.items():
        graph.add_node(name, px=x, py=y, x=x, y=y)
    for u, v, *rest in streets:
        extra = dict(rest[0]) if rest else {}
        coords = [nodes[u], *extra.pop("via", []), nodes[v]]
        oneway = extra.pop("oneway", False)
        for a, b, line in [(u, v, coords)] + ([] if oneway else [(v, u, coords[::-1])]):
            length = line_length(line)
            data = {"coords": line, "length": length, "speed": 36, "time": length / 10,
                    "street": extra.get("name", f"{u}{v}"), "road": "residential", "ascent": 0.0,
                    **extra}
            graph.add_edge(a, b, **data)
    for u, v, key, data in graph.edges(keys=True, data=True):
        data["reverse"] = _find_reverse(graph, u, v, key, data)
    return graph


#        N
#    W - C - E      plus two streets to the left: W and NW
#        S
CROSS = {"C": (0, 0), "N": (0, 100), "E": (100, 0), "S": (0, -100), "W": (-100, 0), "NW": (-80, 60)}


class NavigationTest(unittest.TestCase):
    def setUp(self):
        self.graph = build(CROSS, [("S", "C"), ("C", "N"), ("C", "E"), ("C", "W"), ("C", "NW")])
        self.nav = Navigator(self.graph, "S")
        self.nav.drive(("S", "C", 0))

    def test_no_exit_is_lost(self):
        """With two streets to the left, the old navigator swallowed one of them."""
        exits = self.nav.get_exits()
        self.assertEqual({e.target for e in exits}, {"N", "E", "S", "W", "NW"})
        self.assertEqual([e.target for e in exits if e.direction == "left"], ["W", "NW"])

    def test_directions(self):
        self.assertEqual(self.nav.get_available_directions(),
                         {"straight": "N", "left": "W", "right": "E", "back": "S"})

    def test_move_updates_state(self):
        self.assertTrue(self.nav.move("right"))
        self.assertEqual(self.nav.current_node, "E")
        self.assertAlmostEqual(self.nav.heading, 90)
        self.assertAlmostEqual(self.nav.total_distance, 200)

    def test_impossible_move(self):
        self.nav.move("right")
        self.assertFalse(self.nav.move("left"))
        self.assertEqual(self.nav.current_node, "E")

    def test_curved_street_uses_its_real_beginning(self):
        """The street starts on the left, but its end lies on the right."""
        nodes = {"S": (0, -100), "C": (0, 0), "N": (0, 100), "X": (100, 20)}
        graph = build(nodes, [("S", "C"), ("C", "N"),
                              ("C", "X", {"via": [(-40, 0), (-40, 150), (100, 150)]})])
        exits = {e.target: e.direction for e in find_exits(graph, "C", 0, ("S", "C", 0))}
        self.assertEqual(exits["X"], "left")

    def test_parallel_streets_are_separate_exits(self):
        nodes = {"S": (0, -100), "C": (0, 0), "N": (0, 100)}
        graph = build(nodes, [("S", "C"), ("C", "N"), ("C", "N", {"via": [(50, 50)]})])
        self.assertEqual(len(find_exits(graph, "C", 0, ("S", "C", 0))), 3)


class GeometryTest(unittest.TestCase):
    def test_angles(self):
        self.assertEqual(normalize_angle(350), -10)
        self.assertEqual(normalize_angle(-190), 170)
        self.assertAlmostEqual(bearing(0, 0, 10, 0), 90)
        self.assertAlmostEqual(bearing(0, 0, 0, -10), 180)

    def test_speed(self):
        self.assertEqual(_parse_speed("30", "primary"), 30)
        self.assertEqual(_parse_speed(["50", "30"], "primary"), 30)
        self.assertEqual(_parse_speed("30 mph", "primary"), 48)
        self.assertEqual(_parse_speed("DE:urban", "residential"), 50)
        self.assertEqual(_parse_speed("0", "residential"), 30)
        self.assertEqual(_parse_speed(None, "residential"), 30)


class CommandTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_commands("links, dann Rechts, 2x geradeaus"),
                         ["left", "right", "straight", "straight"])
        self.assertEqual(parse_commands("3 mal l r"), ["left"] * 3 + ["right"])

    def test_parse_errors(self):
        for text in ("", "hoch", "links 2x", "999999999x links"):
            with self.subTest(text), self.assertRaises(CommandError):
                parse_commands(text)

    def test_drives_to_next_possible_left(self):
        nodes = {"A": (0, 0), "B": (0, 100), "C": (0, 200), "D": (0, 300),
                 "R": (100, 100), "L": (-100, 200)}
        graph = build(nodes, [("A", "B"), ("B", "C"), ("C", "D"), ("B", "R"), ("C", "L")])
        nav = Navigator(graph, "A")
        nav.drive(("A", "B", 0))
        run = run_commands(nav, ["left"])
        self.assertEqual((run.done, run.message), (1, None))
        self.assertEqual(nav.current_node, "L")

    def test_dead_end_turns_around(self):
        """Without any circuit in the network, dead ends cannot be left out."""
        nodes = {"A": (0, 0), "B": (0, 100), "END": (0, 200), "R": (100, 100)}
        graph = build(nodes, [("A", "B"), ("B", "END"), ("B", "R")])
        nav = Navigator(graph, "A")
        nav.drive(("A", "B", 0))
        run = run_commands(nav, ["straight", "left"])
        self.assertEqual((run.done, run.message), (2, None))
        self.assertEqual(nav.visited_nodes, ["A", "B", "END", "B", "R"])

    def test_reports_impossible_command(self):
        nodes = {"A": (0, 0), "B": (0, 100), "L": (-100, 100), "R": (100, 100)}
        nav = Navigator(build(nodes, [("A", "B"), ("B", "L"), ("B", "R")]), "A")
        nav.drive(("A", "B", 0))
        run = run_commands(nav, ["straight"])
        self.assertEqual(run.done, 0)
        self.assertIn("geradeaus", run.message)


class DeadEndTest(unittest.TestCase):
    """
    A block A - B - C - D. From B, a street leads left to X, which only
    branches into the dead ends Y and Z.
    """
    NODES = {"A": (0, 0), "B": (0, 100), "C": (0, 200), "D": (100, 200), "E": (100, 0),
             "X": (-100, 100), "Y": (-200, 100), "Z": (-100, 0), "W": (-100, 200), "V": (-100, 300)}

    def setUp(self):
        self.graph = build(self.NODES, [
            ("A", "B"), ("B", "C"), ("C", "D"), ("D", "E"), ("E", "A"),
            ("B", "X"), ("X", "Y"), ("X", "Z"),
            ("C", "W", {"oneway": True}), ("W", "V", {"oneway": True}), ("V", "D", {"oneway": True})])

    def drive(self, u, v, commands, loop=None):
        nav = Navigator(self.graph, u)
        nav.drive((u, v, 0))
        return nav, run_commands(nav, commands, loop)

    def test_find_dead_ends(self):
        self.assertEqual(find_dead_ends(self.graph), {("B", "X", 0), ("X", "Y", 0), ("X", "Z", 0)})

    def test_turn_into_dead_end_is_left_out(self):
        nav, run = self.drive("A", "B", ["left"])
        self.assertEqual(nav.visited_nodes, ["A", "B", "C", "W"])
        self.assertEqual((run.done, run.skipped, run.message), (1, 1, None))

    def test_dead_end_street_still_counts_as_junction(self):
        nav, _ = self.drive("A", "B", ["straight"])
        self.assertEqual(nav.current_node, "C")

    def test_starting_inside_a_dead_end(self):
        nav, run = self.drive("B", "X", ["right"])
        self.assertEqual(nav.visited_nodes, ["B", "X", "B", "A"])
        self.assertIsNone(run.message)

    def test_loop_stops_at_the_distance(self):
        for commands in (["right"], ["left"], ["straight"], ["back"], ["left", "right", "straight"]):
            with self.subTest(commands):
                nav, run = self.drive("A", "B", commands, 5000)
                driven = nav.total_distance - 100
                self.assertIsNone(run.message)
                self.assertTrue(5000 <= driven < 5000 + 200)
                self.assertGreater(run.done, len(commands))
                for before, after in zip(nav.path, nav.path[1:]):
                    self.assertEqual(before[1], after[0])


class PathfindingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """Random street network with one-way streets, detours and climbs."""
        rng = random.Random(7)
        size = 14
        nodes = {(i, j): (i * 100 + rng.uniform(-30, 30), j * 100 + rng.uniform(-30, 30))
                 for i in range(size) for j in range(size)}
        streets = []
        for i, j in nodes:
            for other in ((i + 1, j), (i, j + 1)):
                if other in nodes and rng.random() < 0.85:
                    streets.append(((i, j), other, {"oneway": rng.random() < 0.2,
                                                    "speed": rng.choice([30, 50, 100]),
                                                    "ascent": rng.uniform(0, 8)}))
        cls.graph = build(nodes, streets)
        for *_, data in cls.graph.edges(data=True):
            data["time"] = data["length"] / (data["speed"] / 3.6)
        cls.pairs = [rng.sample(list(nodes), 2) for _ in range(60)]

    def test_exact_algorithms_match_networkx(self):
        for profile in ("length", "time", "flat"):
            weight = lambda u, v, d, p=profile: min(edge_cost(x, p) for x in d.values())
            for start, goal in self.pairs:
                try:
                    expected = nx.dijkstra_path_length(self.graph, start, goal, weight=weight)
                except nx.NetworkXNoPath:
                    expected = None
                for name in ("dijkstra", "astar", "bidirectional"):
                    result = find_path(self.graph, start, goal, name, profile)
                    with self.subTest(algorithm=name, profile=profile, start=start, goal=goal):
                        if expected is None:
                            self.assertFalse(result.found)
                        else:
                            self.assertAlmostEqual(result.cost, expected, places=6)

    def test_paths_are_connected_and_cost_is_right(self):
        for start, goal in self.pairs:
            for name in ALGORITHMS:
                result = find_path(self.graph, start, goal, name, "length")
                if not result.found:
                    continue
                self.assertEqual((result.path[0][0], result.path[-1][1]), (start, goal))
                for before, after in zip(result.path, result.path[1:]):
                    self.assertEqual(before[1], after[0])
                self.assertAlmostEqual(
                    sum(self.graph.edges[e]["length"] for e in result.path), result.cost)
                self.assertTrue(set(result.path) <= set(result.explored))
                self.assertTrue(all(0 <= step <= result.steps
                                    for pair in result.explored.values() for step in pair))

    def test_start_equals_goal(self):
        for name in ALGORITHMS:
            result = find_path(self.graph, (3, 3), (3, 3), name)
            self.assertEqual((result.path, result.cost), ([], 0))

    def test_reachable_matches_networkx(self):
        weight = lambda u, v, d: min(x["time"] for x in d.values())
        expected = nx.single_source_dijkstra_path_length(self.graph, (5, 5), cutoff=60, weight=weight)
        actual = reachable(self.graph, (5, 5), 60)
        self.assertEqual(set(actual), set(expected))


class RoadFilterTest(unittest.TestCase):
    """A - B is a motorway, A - X - B a detour. GOAL can only be reached by motorway."""
    NODES = {"A": (0, 0), "X": (100, 80), "B": (200, 0), "GOAL": (300, 0)}

    def setUp(self):
        motorway = {"road": "motorway"}
        self.graph = build(self.NODES, [("A", "B", motorway), ("A", "X"), ("X", "B"),
                                        ("B", "GOAL", motorway)])

    def nodes(self, start, goal, avoid, algorithm="astar"):
        blocked = blocked_edges(self.graph, avoid, start, goal)
        result = find_path(self.graph, start, goal, algorithm, "length", blocked)
        return [start] + [edge[1] for edge in result.path]

    def test_all_algorithms_avoid(self):
        for name in ALGORITHMS:
            with self.subTest(name):
                self.assertEqual(self.nodes("A", "B", [], name), ["A", "B"])
                self.assertEqual(self.nodes("A", "B", ["motorways"], name), ["A", "X", "B"])

    def test_only_unavoidable_part_is_released(self):
        for name in ALGORITHMS:
            with self.subTest(name):
                self.assertEqual(self.nodes("A", "GOAL", ["motorways"], name), ["A", "X", "B", "GOAL"])

    def test_type_changes_along_the_street(self):
        self.graph.edges["A", "X", 0]["highway"] = ["residential", "living_street"]
        self.assertEqual(self.nodes("A", "X", ["calm"]), ["A", "B", "X"])

    def test_reachability(self):
        blocked = blocked_edges(self.graph, ["motorways"], "A")
        self.assertEqual(set(reachable(self.graph, "A", 1000, blocked)), {"A", "X", "B"})
        # Starting on the motorway, the car may drive to the next exit
        blocked = blocked_edges(self.graph, ["motorways"], "GOAL")
        self.assertEqual(set(reachable(self.graph, "GOAL", 1000, blocked)), set(self.NODES))

    def test_groups_of_the_city(self):
        self.assertEqual(groups_in(self.graph), ["motorways"])


class DirectionsTest(unittest.TestCase):
    def test_turn_and_goal(self):
        graph = build(CROSS, [("S", "C", {"name": "Südstraße"}), ("C", "N"),
                              ("C", "E", {"name": "Oststraße"})])
        steps = describe_route(graph, [("S", "C", 0), ("C", "E", 0)])
        self.assertEqual([s["text"] for s in steps],
                         ["Losfahren auf Südstraße", "Rechts abbiegen auf Oststraße", "Ziel erreicht"])
        self.assertEqual([s["at"] for s in steps], [0, 100, 200])

    def test_roundabout_counts_exits(self):
        nodes = {"S": (0, -60), "a": (0, -20), "b": (20, 0), "c": (0, 20), "d": (-20, 0),
                 "E": (60, 0), "N": (0, 60), "W": (-60, 0)}
        ring = {"junction": "roundabout", "oneway": True}
        graph = build(nodes, [("S", "a"), ("a", "b", ring), ("b", "c", ring), ("c", "d", ring),
                              ("d", "a", ring), ("b", "E"), ("c", "N", {"name": "Nordstraße"}), ("d", "W")])
        steps = describe_route(graph, [("S", "a", 0), ("a", "b", 0), ("b", "c", 0), ("c", "N", 0)])
        self.assertEqual(steps[1]["text"], "Im Kreisverkehr die 2. Ausfahrt nehmen auf Nordstraße")
        self.assertEqual(len(steps), 3)


if __name__ == "__main__":
    unittest.main()

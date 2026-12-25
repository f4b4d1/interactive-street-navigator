"""
SERVER MODULE
=============
Connects Python (the brain) with the browser (the eyes).

The server runs on this computer only. It delivers the files from web/ and
answers the interface's questions as JSON:

    GET  /api/status       loading progress
    POST /api/load         load another city         {"city"}
    GET  /api/city         street network and exits of all junctions
    GET  /api/terrain      elevation grid  (float32)
    GET  /api/buildings    buildings       (binary format from city.py)
    GET  /api/landcover    land cover      (PNG)
    POST /api/route        find a route              {"start", "goal", "algorithm", "profile", "avoid"}
    POST /api/race         compare all algorithms    {"start", "goal", "profile", "avoid"}
    POST /api/reach        reachability              {"start", "avoid"}
    POST /api/commands     command sequence          {"edge", "text", "loopKm"}

The browser refers to edges by their number (position in the list).
"avoid" is a list of names from ROAD_GROUPS in road_filter.py.
"""

import json
import mimetypes
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import config
from city import height_profile, load_city
from commands import MAX_LOOP_KM, CommandError, parse_commands, run_commands
from directions import describe_route
from navigator import Navigator, arrival_heading, find_exits
from pathfinding import ALGORITHMS, PROFILES, find_path, reachable
from road_filter import ROAD_GROUPS, blocked_edges, groups_in, road_types

MAX_REACH_SECONDS = 30 * 60
MAX_BODY_BYTES = 100_000

# Windows sometimes maps .js to the wrong type, then the browser loads no modules
CONTENT_TYPES = {".js": "text/javascript", ".css": "text/css", ".html": "text/html",
                 ".svg": "image/svg+xml"}


class RequestError(ValueError):
    """Invalid request - the message is shown in the browser."""


class World:
    """The loaded city and all answers derived from it."""

    def __init__(self):
        self.city = None
        self.status = {"state": "loading", "text": "Starte", "progress": 0.0, "city": ""}
        self._loading = threading.Lock()

    # -------------------------------------------------------------- Loading

    def start_loading(self, name):
        """Loads a city in the background. False if a city is already being loaded."""
        if not self._loading.acquire(blocking=False):
            return False
        self._report(name, "Verbinde", 0.0)
        threading.Thread(target=self._load, args=(name,), daemon=True).start()
        return True

    def _report(self, name, text, progress):
        self.status = {"state": "loading", "text": text, "progress": progress, "city": name}

    def _load(self, name):
        try:
            city = load_city(name, lambda text, part: self._report(name, text, part))
            self._report(name, "Straßenschilder aufstellen", 0.9)
            self._index(city)
            self.status = {"state": "ready", "text": "", "progress": 1.0, "city": name}
        except Exception as error:
            print(f"FEHLER: {name} konnte nicht geladen werden ({error})")
            if config.DEBUG_MODE:
                traceback.print_exc()
            self.status = {
                "state": "error", "city": name, "progress": 0.0,
                "canReturn": self.city is not None,
                "text": f"„{name}“ konnte nicht geladen werden. Prüfe die Schreibweise "
                        f"(Stadt, Land) und die Internetverbindung.",
                "detail": str(error)[:300],
            }
        finally:
            self._loading.release()

    def return_to_city(self):
        """After an error, back to the previously loaded city."""
        if self.city and self.status["state"] == "error":
            self.status = {"state": "ready", "text": "", "progress": 1.0, "city": self.city.name}

    def _index(self, city):
        """Numbers nodes and edges and builds the data package for the browser."""
        graph = city.graph
        nodes = list(graph.nodes)
        edges = list(graph.edges(keys=True))
        node_index = {node: i for i, node in enumerate(nodes)}
        edge_index = {edge: i for i, edge in enumerate(edges)}

        packed = []
        for i, edge in enumerate(edges):
            data = graph.edges[edge]
            reverse = edge_index[data["reverse"]] if data["reverse"] else -1
            exits = find_exits(graph, edge[1], arrival_heading(data), edge)
            packed.append({
                "u": node_index[edge[0]], "v": node_index[edge[1]],
                "name": data["street"], "road": data["road"], "speed": data["speed"],
                "length": round(data["length"], 1), "reverse": reverse,
                # The opposite direction has the same shape and is reversed in the browser
                "coords": [] if 0 <= reverse < i else
                          [round(value, 1) for point in data["coords"] for value in point],
                "exits": [[edge_index[e.edge], round(e.angle), e.direction] for e in exits],
            })

        grid = city.grid
        payload = {
            "name": city.name.split(",")[0].strip(),
            "query": city.name,
            "warnings": city.warnings,
            "grid": {"x0": grid.x0, "y0": grid.y0, "cell": grid.cell,
                     "rows": grid.heights.shape[0], "cols": grid.heights.shape[1]},
            "roadGroups": groups_in(graph),
            "hasLandcover": bool(city.landcover_png),
            "nodes": [[round(d["px"], 1), round(d["py"], 1)] for _, d in graph.nodes(data=True)],
            "edges": packed,
        }
        self.city, self.nodes, self.edges = city, nodes, edges
        self.edge_index = edge_index
        self.city_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()

    # ------------------------------------------------------------- Requests

    def _node(self, request, key):
        index = request.get(key)
        if not isinstance(index, int) or not 0 <= index < len(self.nodes):
            raise RequestError(f"Ungültige Kreuzung bei „{key}“.")
        return self.nodes[index]

    @staticmethod
    def _choice(request, key, allowed, default):
        value = request.get(key, default)
        if value not in allowed:
            raise RequestError(f"Unbekannter Wert bei „{key}“.")
        return value

    @staticmethod
    def _avoid(request):
        names = request.get("avoid", [])
        if not isinstance(names, list) or not all(
                isinstance(name, str) and name in ROAD_GROUPS for name in names):
            raise RequestError("Unbekannter Wert bei „avoid“.")
        return names

    def _search(self, start, goal, algorithm, profile, avoid, blocked):
        graph = self.city.graph
        result = find_path(graph, start, goal, algorithm, profile, blocked)
        if not result.found:
            raise RequestError("Zu diesem Ziel führt keine Straße.")
        data = [graph.edges[edge] for edge in result.path]
        unwanted = set().union(*(ROAD_GROUPS[name] for name in avoid))
        return result, {
            "algorithm": algorithm,
            "path": [self.edge_index[edge] for edge in result.path],
            "steps": result.steps,
            "milliseconds": round(result.milliseconds, 2),
            "meters": round(sum(d["length"] for d in data)),
            "seconds": round(sum(d["time"] for d in data)),
            "ascent": round(sum(d["ascent"] for d in data)),
            # Metres on avoided street types for which there was no way around
            "unavoidable": round(sum(d["length"] for d in data if road_types(d) & unwanted)),
            "explored": [[self.edge_index[edge], *steps] for edge, steps in result.explored.items()],
        }

    def route(self, request):
        start, goal = self._node(request, "start"), self._node(request, "goal")
        algorithm = self._choice(request, "algorithm", ALGORITHMS, "astar")
        profile = self._choice(request, "profile", PROFILES, "time")
        avoid = self._avoid(request)
        blocked = blocked_edges(self.city.graph, avoid, start, goal)
        result, answer = self._search(start, goal, algorithm, profile, avoid, blocked)
        answer["directions"] = describe_route(self.city.graph, result.path)
        answer["profile"] = height_profile(self.city.graph, self.city.grid, result.path)
        return answer

    def race(self, request):
        start, goal = self._node(request, "start"), self._node(request, "goal")
        profile = self._choice(request, "profile", PROFILES, "length")
        avoid = self._avoid(request)
        blocked = blocked_edges(self.city.graph, avoid, start, goal)
        return {"results": [self._search(start, goal, name, profile, avoid, blocked)[1]
                            for name in ALGORITHMS]}

    def reach(self, request):
        start = self._node(request, "start")
        blocked = blocked_edges(self.city.graph, self._avoid(request), start)
        times = reachable(self.city.graph, start, MAX_REACH_SECONDS, blocked)
        reached = []
        for i, (u, v, key) in enumerate(self.edges):
            if u in times and (u, v, key) not in blocked:
                begin = times[u]
                reached.append([i, round(begin, 1),
                                round(begin + self.city.graph.edges[u, v, key]["time"], 1)])
        return {"edges": reached, "maxSeconds": MAX_REACH_SECONDS}

    def commands(self, request):
        index = request.get("edge")
        if not isinstance(index, int) or not 0 <= index < len(self.edges):
            raise RequestError("Ungültige Straße.")
        commands = parse_commands(str(request.get("text", "")))
        loop_km = request.get("loopKm")              # None = drive the sequence once
        if loop_km is not None and (type(loop_km) not in (int, float) or not 0 < loop_km <= MAX_LOOP_KM):
            raise RequestError(f"Die Schleife kann höchstens {MAX_LOOP_KM} km lang sein.")

        edge = self.edges[index]
        navigator = Navigator(self.city.graph, edge[0])
        navigator.drive(edge)
        run = run_commands(navigator, commands, loop_km and loop_km * 1000)
        path = navigator.path[1:]
        return {"path": [self.edge_index[e] for e in path], "commands": commands,
                "done": run.done, "skipped": run.skipped, "message": run.message,
                "meters": round(sum(self.city.graph.edges[e]["length"] for e in path))}


class Handler(BaseHTTPRequestHandler):
    world: World
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/status":
            return self._json(self.world.status)
        if path.startswith("/api/"):
            city = self.world.city
            if self.world.status["state"] != "ready" or city is None:
                return self._json({"error": "Die Stadt wird noch geladen."}, 503)
            answers = {
                "/api/city": lambda: (self.world.city_json, "application/json"),
                "/api/terrain": lambda: (city.grid.heights.astype("<f4").tobytes(),
                                         "application/octet-stream"),
                "/api/buildings": lambda: (city.buildings, "application/octet-stream"),
                "/api/landcover": lambda: (city.landcover_png, "image/png"),
            }
            if path in answers:
                return self._send(200, *answers[path]())
            return self._json({"error": "Unbekannte Adresse."}, 404)
        return self._static(path)

    def do_POST(self):
        # Accept JSON only: this way other websites cannot slip in requests
        if self.headers.get_content_type() != "application/json":
            self.close_connection = True
            return self._json({"error": "Nur JSON wird unterstützt."}, 415)
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 <= length <= MAX_BODY_BYTES:
                self.close_connection = True
                raise RequestError("Die Anfrage ist zu groß.")
            request = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(request, dict):
                raise RequestError("Ungültige Anfrage.")
            self._json(self._answer(urlsplit(self.path).path, request))
        except (RequestError, CommandError) as error:
            self._json({"error": str(error)}, 400)
        except ValueError:
            self._json({"error": "Ungültige Anfrage."}, 400)
        except Exception:
            traceback.print_exc()
            self._json({"error": "Interner Fehler, Details stehen im Terminal."}, 500)

    def _answer(self, path, request):
        world = self.world
        if path == "/api/load":
            name = str(request.get("city", "")).strip()[:100]
            if not name:
                raise RequestError("Gib eine Stadt ein, zum Beispiel: Regensburg, Germany.")
            if not world.start_loading(name):
                raise RequestError("Es wird gerade schon eine Stadt geladen.")
            return {"ok": True}
        if path == "/api/return":
            world.return_to_city()
            return {"ok": True}
        actions = {"/api/route": world.route, "/api/race": world.race,
                   "/api/reach": world.reach, "/api/commands": world.commands}
        if path not in actions:
            raise RequestError("Unbekannte Adresse.")
        if world.status["state"] != "ready":
            raise RequestError("Die Stadt wird noch geladen.")
        return actions[path](request)

    def _static(self, path):
        root = Path(config.WEB_FOLDER).resolve()
        file = (root / (path.lstrip("/") or "index.html")).resolve()
        if not file.is_relative_to(root) or not file.is_file():
            return self._send(404, b"Nicht gefunden", "text/plain")
        kind = CONTENT_TYPES.get(file.suffix) or mimetypes.guess_type(file.name)[0]
        self._send(200, file.read_bytes(), kind or "application/octet-stream")

    def _json(self, content, status=200):
        self._send(status, json.dumps(content, ensure_ascii=False).encode(), "application/json")

    def _send(self, status, body, content_type):
        if content_type.startswith("text/") or content_type == "application/json":
            content_type += "; charset=utf-8"
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except ConnectionError:
            pass   # the browser has already left the page

    def log_message(self, format, *args):
        if config.DEBUG_MODE:
            super().log_message(format, *args)


def create_server(city_name, port=None):
    """Starts loading the city and returns the finished server."""
    world = World()
    handler = type("CityHandler", (Handler,), {"world": world})
    server = ThreadingHTTPServer((config.SERVER_HOST, port or config.SERVER_PORT), handler)
    server.world = world
    world.start_loading(city_name)
    return server

"""
CITY DATA MODULE
================
Fetches everything that turns a street network into a city:

    Terrain      elevation model (Terrain Tiles, free to use, no sign-up)
    Buildings    footprints, storeys and roof shapes from OpenStreetMap
    Land cover   forest, meadows and water from OpenStreetMap as a texture

Every part is optional. If a download fails, the city is simply flat or has
no buildings, but you can still drive.
"""

import io
import math
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import numpy as np

import config
from map_loader import cache_path, load_graph, setup_osmnx

TERRAIN_URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
TERRAIN_ZOOM = 12
TILE_SIZE = 256

LANDCOVER_SIZE = 4096      # pixels on the long side
MIN_ROOF_AREA, MAX_ROOF_AREA = 30, 420

GREEN = {
    "landuse": ["forest", "meadow", "grass", "farmland", "orchard", "cemetery", "vineyard",
                "allotments", "recreation_ground", "village_green", "plant_nursery", "basin",
                "reservoir"],
    "natural": ["wood", "water", "scrub", "heath", "grassland"],
    "leisure": ["park", "garden", "pitch", "golf_course"],
    "waterway": ["river", "stream", "riverbank"],
}

LOW_BUILDINGS = {"garage", "garages", "shed", "hut", "allotment_house", "greenhouse", "service",
                 "farm_auxiliary", "kiosk", "container"}
LARGE_BUILDINGS = {"industrial", "commercial", "retail", "warehouse", "supermarket", "hangar"}
TALL_BUILDINGS = {"apartments": 11, "office": 12, "hospital": 15, "school": 9, "church": 14,
                  "hotel": 14, "public": 10, "civic": 10, "cathedral": 22, "university": 12}
ROOFS = {"flat": 0, "gabled": 1, "half-hipped": 1, "gambrel": 1, "saltbox": 1,
         "hipped": 2, "mansard": 2, "pyramidal": 3, "dome": 3, "cone": 3, "skillion": 0}


@dataclass
class HeightGrid:
    """Regular grid of elevations. Row 0 is in the south, column 0 in the west."""
    x0: float
    y0: float
    cell: float
    heights: np.ndarray

    def at(self, x, y):
        """Elevation at arbitrary points (interpolated between the grid points)."""
        rows, cols = self.heights.shape
        fx = np.clip((np.asarray(x) - self.x0) / self.cell, 0, cols - 1.001)
        fy = np.clip((np.asarray(y) - self.y0) / self.cell, 0, rows - 1.001)
        ix, iy = fx.astype(int), fy.astype(int)
        tx, ty = fx - ix, fy - iy
        h = self.heights
        return ((h[iy, ix] * (1 - tx) + h[iy, ix + 1] * tx) * (1 - ty)
                + (h[iy + 1, ix] * (1 - tx) + h[iy + 1, ix + 1] * tx) * ty)


@dataclass
class City:
    name: str
    graph: object
    grid: HeightGrid
    landcover_png: bytes       # red = forest, green = meadow, blue = water
    buildings: bytes           # compact binary format, see _pack_buildings()
    warnings: list


def load_city(name, report=lambda text, fraction: None):
    """Loads a complete city. `report` receives progress messages."""
    warnings = []

    report("Straßennetz laden", 0.05)
    graph = load_graph(name)
    projection = graph.graph["projection"]

    report("Gelände vermessen", 0.35)
    grid = _optional(lambda: _cached_grid(name, graph, projection), warnings,
                     "Höhendaten nicht erreichbar, die Stadt ist flach.") or _flat_grid(graph)
    add_elevation(graph, grid)

    report("Wälder und Gewässer pflanzen", 0.5)
    landcover = _optional(lambda: _cached_bytes(name, "landcover", ".png",
                                                lambda: _render_landcover(name, projection, grid)),
                          warnings, "Wald- und Wasserflächen nicht erreichbar.") or b""

    report("Gebäude hochziehen", 0.7)
    buildings = _optional(lambda: _cached_bytes(name, "buildings", ".bin",
                                                lambda: _load_buildings(name, projection)),
                          warnings, "Gebäude nicht erreichbar.") or _pack_buildings([])

    return City(name, graph, grid, landcover, buildings, warnings)


def _optional(load, warnings, message):
    try:
        return load()
    except Exception as error:
        print(f"HINWEIS: {message} ({error})")
        warnings.append(message)
        return None


def _cached_bytes(name, kind, suffix, create):
    path = cache_path(name, kind, suffix)
    if config.CACHE_DATA and path.exists():
        return path.read_bytes()
    content = create()
    if config.CACHE_DATA:
        path.write_bytes(content)
    return content


# ============================================================================
# TERRAIN
# ============================================================================

def _grid_frame(graph):
    """South-west corner plus rows and columns of the terrain grid."""
    xs = [d["px"] for _, d in graph.nodes(data=True)]
    ys = [d["py"] for _, d in graph.nodes(data=True)]
    margin = config.TERRAIN_MARGIN_M
    x0, y0 = min(xs) - margin, min(ys) - margin
    # Large cities get a coarser grid, otherwise the model becomes too heavy
    span = max(max(xs) + margin - x0, max(ys) + margin - y0)
    cell = max(config.TERRAIN_CELL_M, span / 700)
    cols = math.ceil((max(xs) + margin - x0) / cell) + 1
    rows = math.ceil((max(ys) + margin - y0) / cell) + 1
    return x0, y0, cell, rows, cols


def _flat_grid(graph):
    x0, y0, cell, rows, cols = _grid_frame(graph)
    return HeightGrid(x0, y0, cell, np.zeros((rows, cols), dtype=np.float32))


def _cached_grid(name, graph, projection):
    x0, y0, cell, rows, cols = _grid_frame(graph)
    raw = _cached_bytes(name, "terrain", ".bin",
                        lambda: _download_terrain(projection, x0, y0, cell, rows, cols).tobytes())
    return HeightGrid(x0, y0, cell, np.frombuffer(raw, dtype=np.float32).reshape(rows, cols))


def _download_terrain(projection, x0, y0, cell, rows, cols):
    """Loads elevation tiles and reads the elevation of every grid point from them."""
    gx, gy = np.meshgrid(x0 + np.arange(cols) * cell, y0 + np.arange(rows) * cell)
    lon, lat = projection.to_lonlat(gx, gy)

    # Web Mercator: which pixels of the worldwide tile grid are these?
    world = TILE_SIZE * 2 ** TERRAIN_ZOOM
    px = (lon + 180) / 360 * world - 0.5
    py = (1 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) / 2 * world - 0.5

    tx0, ty0 = int(px.min() // TILE_SIZE), int(py.min() // TILE_SIZE)
    tx1, ty1 = int((px.max() + 1) // TILE_SIZE), int((py.max() + 1) // TILE_SIZE)
    mosaic = np.zeros(((ty1 - ty0 + 1) * TILE_SIZE, (tx1 - tx0 + 1) * TILE_SIZE))

    def fetch(tile):
        tx, ty = tile
        url = TERRAIN_URL.format(z=TERRAIN_ZOOM, x=tx, y=ty)
        with urllib.request.urlopen(url, timeout=30) as response:
            return tile, _decode_terrarium(response.read())

    tiles = [(tx, ty) for tx in range(tx0, tx1 + 1) for ty in range(ty0, ty1 + 1)]
    with ThreadPoolExecutor(8) as pool:
        for (tx, ty), heights in pool.map(fetch, tiles):
            row, col = (ty - ty0) * TILE_SIZE, (tx - tx0) * TILE_SIZE
            mosaic[row:row + TILE_SIZE, col:col + TILE_SIZE] = heights

    # The model contains noise from roofs and treetops: smooth it
    mosaic = _blur(mosaic, passes=3)
    source = HeightGrid(tx0 * TILE_SIZE, ty0 * TILE_SIZE, 1, mosaic)
    return source.at(px, py).astype(np.float32)


def _decode_terrarium(png):
    """Terrarium format: elevation = red * 256 + green + blue / 256 - 32768"""
    from PIL import Image
    rgb = np.asarray(Image.open(io.BytesIO(png)).convert("RGB"), dtype=float)
    return rgb[..., 0] * 256 + rgb[..., 1] + rgb[..., 2] / 256 - 32768


def _blur(values, passes):
    for _ in range(passes):
        for axis in (0, 1):
            padded = np.concatenate([values.take([0], axis), values, values.take([-1], axis)], axis)
            n = values.shape[axis]
            values = (padded.take(range(0, n), axis) + 2 * padded.take(range(1, n + 1), axis)
                      + padded.take(range(2, n + 2), axis)) / 4
    return values


def add_elevation(graph, grid):
    """Adds the metres climbed ('ascent') to every edge."""
    for *_, data in graph.edges(data=True):
        points = _resample(data["coords"], 25)
        heights = grid.at(points[:, 0], points[:, 1])
        data["ascent"] = float(np.clip(np.diff(heights), 0, None).sum())


def height_profile(graph, grid, path, samples=160):
    """Elevation profile of a route as a list of [metres from start, elevation]."""
    coords = [point for edge in path for point in graph.edges[edge]["coords"]]
    if len(coords) < 2:
        return []
    points = np.asarray(coords)
    distance = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(points, axis=0).T))])
    at = np.linspace(0, distance[-1], samples)
    heights = grid.at(np.interp(at, distance, points[:, 0]), np.interp(at, distance, points[:, 1]))
    return [[round(float(d)), round(float(h), 1)] for d, h in zip(at, heights)]


def _resample(coords, spacing):
    points = np.asarray(coords, dtype=float)
    distance = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(points, axis=0).T))])
    at = np.linspace(0, distance[-1], max(2, math.ceil(distance[-1] / spacing) + 1))
    return np.column_stack([np.interp(at, distance, points[:, 0]),
                            np.interp(at, distance, points[:, 1])])


# ============================================================================
# FOREST, MEADOW, WATER
# ============================================================================

def _render_landcover(name, projection, grid):
    """Paints all areas into one image that is later draped over the terrain."""
    from PIL import Image, ImageDraw
    ox = setup_osmnx()

    rows, cols = grid.heights.shape
    width, height = (cols - 1) * grid.cell, (rows - 1) * grid.cell
    west, south = projection.to_lonlat(grid.x0, grid.y0)
    east, north = projection.to_lonlat(grid.x0 + width, grid.y0 + height)
    features = ox.features_from_bbox((west, south, east, north), GREEN)

    scale = LANDCOVER_SIZE / max(width, height)
    size = (round(width * scale), round(height * scale))
    layers = {kind: Image.new("L", size) for kind in ("forest", "meadow", "water")}
    pens = {kind: ImageDraw.Draw(image) for kind, image in layers.items()}

    def pixels(ring):
        lon, lat = np.asarray(ring.coords)[:, :2].T
        x, y = projection.to_xy(lon, lat)
        return list(zip((x - grid.x0) * scale, (height - (y - grid.y0)) * scale))

    # Large areas first, so that small clearings end up on top of them
    bounds = features.bounds
    size_hint = (bounds.maxx - bounds.minx) * (bounds.maxy - bounds.miny)
    features = features.iloc[np.argsort(-size_hint.to_numpy())]
    for _, row in features.iterrows():
        kind = _land_kind(row)
        for shape in getattr(row.geometry, "geoms", [row.geometry]):
            if shape.geom_type == "Polygon" and kind:
                outline = pixels(shape.exterior)
                pens[kind].polygon(outline, fill=255)
                if kind == "meadow":
                    pens["forest"].polygon(outline, fill=0)
                for hole in shape.interiors:
                    pens[kind].polygon(pixels(hole), fill=0)
            elif shape.geom_type == "LineString" and row.get("waterway") in ("river", "stream"):
                meters = 16 if row.get("waterway") == "river" else 3
                pens["water"].line(pixels(shape), fill=255, width=max(1, round(meters * scale)))

    buffer = io.BytesIO()
    Image.merge("RGB", list(layers.values())).save(buffer, "PNG")
    return buffer.getvalue()


def _land_kind(row):
    if row.get("natural") == "water" or row.get("landuse") in ("basin", "reservoir") \
            or row.get("waterway") == "riverbank":
        return "water"
    if row.get("landuse") == "forest" or row.get("natural") == "wood":
        return "forest"
    if isinstance(row.get("waterway"), str):
        return None
    return "meadow"


# ============================================================================
# BUILDINGS
# ============================================================================

def _load_buildings(name, projection):
    import shapely
    ox = setup_osmnx()
    frame = ox.features_from_place(name, {"building": True})
    columns = {key: frame[key].tolist() if key in frame else [None] * len(frame)
               for key in ("building", "height", "building:levels", "roof:shape")}

    result = []
    for i, geometry in enumerate(frame.geometry):
        kind = columns["building"][i]
        if kind in ("roof", "carport", "ruins", "construction"):
            continue
        for shape in getattr(geometry, "geoms", [geometry]):
            if shape.geom_type != "Polygon":
                continue
            lon, lat = np.asarray(shape.exterior.coords)[:, :2].T
            polygon = shapely.Polygon(np.column_stack(projection.to_xy(lon, lat))).simplify(0.35)
            if polygon.is_empty or not polygon.is_valid or polygon.area < 8:
                continue
            outline = np.asarray(shapely.geometry.polygon.orient(polygon).exterior.coords)[:-1]
            low = kind in LOW_BUILDINGS or polygon.area < 32
            wall = _wall_height(kind, columns["height"][i], columns["building:levels"][i],
                                polygon.area, low)
            roof = _roof_kind(columns["roof:shape"][i], len(outline), polygon.area, low)
            style = 1 if kind in LARGE_BUILDINGS else 2 if low else 0
            result.append((outline, wall, roof, style))
    return _pack_buildings(result)


def _number(value):
    match = re.match(r"\s*(\d+(?:[.,]\d+)?)", str(value or ""))
    return float(match.group(1).replace(",", ".")) if match else None


def _wall_height(kind, height, levels, area, low):
    """Height up to the eaves: measured, derived from storeys, or estimated."""
    height, levels = _number(height), _number(levels)
    if height:
        return min(max(height, 2.2), 300)
    if levels:
        return min(levels * 2.9 + 0.6, 300)
    if low:
        return 2.6
    if kind in TALL_BUILDINGS:
        return TALL_BUILDINGS[kind]
    if kind in LARGE_BUILDINGS or area > 900:
        return 7.5
    return 6.2 if area < 220 else 8.5


def _roof_kind(shape, corners, area, low):
    if shape in ROOFS:
        roof = ROOFS[shape]
        return roof if roof in (0, 3) or corners == 4 else 0
    # Not specified: a rectangular house almost always has a gabled roof
    return 1 if corners == 4 and not low and MIN_ROOF_AREA <= area <= MAX_ROOF_AREA else 0


def _pack_buildings(items):
    """
    Binary format (little endian), much more compact than JSON:
        uint32  number of buildings, number of corners
        float32 x, y of all corners
        uint16  per building: corner count, wall height in dm
        uint8   per building: roof shape, style
    """
    corners = [len(outline) for outline, *_ in items]
    points = np.concatenate([o for o, *_ in items]) if items else np.zeros((0, 2))
    return b"".join([
        np.array([len(items), sum(corners)], dtype="<u4").tobytes(),
        points.astype("<f4").tobytes(),
        np.array(corners, dtype="<u2").tobytes(),
        np.array([round(wall * 10) for _, wall, *_ in items], dtype="<u2").tobytes(),
        np.array([roof for *_, roof, _ in items], dtype="u1").tobytes(),
        np.array([style for *_, style in items], dtype="u1").tobytes(),
    ])

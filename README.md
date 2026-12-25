# Interactive Street Navigator

Drive through real cities in 3D. Streets, buildings, forests and terrain come from OpenStreetMap and
free elevation data. Python calculates navigation and routes, the browser draws the city.

![Route through Bamberg in the evening](docs/route.jpg)

## Getting started

```bash
pip install -r requirements.txt
python src/main.py
```

The browser opens by itself. On the first start the city data is downloaded (Bamberg: one to two
minutes), after that it comes from the `data/` folder.

```bash
python src/main.py --city "Regensburg, Germany"   # another city
python src/main.py --classic                      # original 2D window
```

You need Python 3.10+ and a browser with WebGL2. The interface is in German.

## What you can do

| | |
|---|---|
| **Drive yourself** | The yellow direction sign shows the next junction with real street names. Left and right pick the exit. |
| **Route** (Route) | Type in a destination or click on it. Fast, short or flat, with elevation profile, turn-by-turn directions and automatic driving. |
| **Race** (Duell) | Dijkstra, A*, bidirectional search and greedy look for the same route at the same time. |
| **Reachability** (Reichweite) | Which streets can you reach in 1 to 30 minutes? |
| **Avoid** (Vermeiden) | Leave out motorways and expressways or living streets in routes, races and reachability. If there is no way around, the app uses as little of them as possible and says so. |
| **Commands** (Ansage) | "links, rechts, 2x geradeaus" (left, right, 2x straight): the car follows your commands and leaves out dead ends. On request it repeats them in a loop, up to 30 km. |
| **Explore** (Entdecken) | The car explores unknown streets. Your progress is saved. |

![Four algorithms compared](docs/duell.jpg)
![Reachable within eight minutes](docs/reichweite.jpg)

### Keys

| Key | Effect |
|---|---|
| `↑` `↓` or `W` `S` | Accelerate, brake (at a standstill: turn around) |
| `←` `→` or `A` `D` | Choose an exit |
| `Shift` | Turbo |
| `C` / `M` | Switch camera / map |
| `T` | Advance the time of day |
| `E` | The car explores on its own |
| `H` | Hide the displays (for screenshots) |

On the map: drag to move, right mouse button to rotate, mouse wheel to zoom.

## Structure

```
src/
  main.py            entry point and command line
  config.py          settings (city, colours, port)
  map_loader.py      load the street network and make it drivable
  navigator.py       junctions, exits, heading
  commands.py        command sequences and dead ends
  pathfinding.py     Dijkstra, A*, bidirectional, greedy, reachability
  road_filter.py     avoid certain street types
  directions.py      turn-by-turn directions
  city.py            terrain, buildings, forest and water
  server.py          connection to the browser
  geo.py             geometry helpers
  visualizer.py, interactive_map.py   2D view (--classic)
web/                 3D view in plain WebGL2, no libraries
tests/               python -m unittest discover tests
```

Forest tracks are not part of the map by default, because `NETWORK_TYPE = "drive"` in `config.py` only
loads roads for cars. With another network type that contains them, "Feld- und Waldwege" appears as a
further choice under "Vermeiden".

## How the algorithms differ

All four always examine the junction with the smallest priority next:

| Algorithm | Priority | Best route guaranteed? |
|---|---|---|
| Dijkstra | cost so far | yes |
| A* | cost so far + straight-line distance to the goal | yes |
| Bidirectional | Dijkstra from both sides | yes |
| Greedy | straight-line distance only | no |

The tests compare the three exact methods with `networkx` on random street networks.

## Roadmap

- [x] Phase 1: Load and show the map
- [x] Phase 2: Keyboard navigation
- [x] Phase 3: Command sequences
- [x] Phase 4: Detect dead ends, leave them out or turn around
- [x] Phase 5: Filter street types (avoid motorways, forest tracks)
- [x] Phase 6: Pathfinding with Dijkstra, A* and others

## Data and licence

Map data © OpenStreetMap contributors, [ODbL](https://www.openstreetmap.org/copyright).
Elevation data: [Terrain Tiles](https://registry.opendata.aws/terrain-tiles/).
The code is released under the MIT licence.

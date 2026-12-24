"""
MAIN PROGRAM
============
⭐ EVERYTHING STARTS HERE! ⭐

    python src/main.py                               3D city in the browser
    python src/main.py --city "Regensburg, Germany"  another city
    python src/main.py --classic                     2D window (phases 1 and 2)

DEPENDENCIES:
    main.py → server.py → city.py, navigator.py, pathfinding.py, commands.py
    main.py → visualizer.py, interactive_map.py  (only with --classic)
"""

import argparse
import sys
import webbrowser

import config


def start_browser_view(city, port, open_browser):
    """Starts the local server and opens the 3D city."""
    from server import create_server

    try:
        server = create_server(city, port)
    except OSError as error:
        print(f"FEHLER: Port {port} kann nicht benutzt werden ({error}).")
        print(f"   Läuft das Programm schon? Sonst: python src/main.py --port {port + 1}")
        sys.exit(1)

    url = f"http://{config.SERVER_HOST}:{port}"
    print(f"\n{city} wird geladen.")
    print("Beim ersten Mal dauert das ein bis zwei Minuten, danach nur noch Sekunden.")
    print(f"\n   {url}\n\nBeenden mit Strg+C")

    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    finally:
        server.server_close()


def start_classic_view(city):
    """The original 2D window with matplotlib."""
    from map_loader import load_map

    config.CITY_NAME = city
    graph = load_map(city)
    if graph is None:
        sys.exit(1)

    print("  [1] Statische Karte anzeigen (Phase 1)")
    print("  [2] Interaktive Navigation (Phase 2)")
    mode = ""
    while mode not in ("1", "2"):
        mode = input("Deine Wahl (1 oder 2): ").strip()

    if mode == "2":
        from interactive_map import InteractiveMap
        from navigator import Navigator
        InteractiveMap(graph, Navigator(graph)).run()
        return

    from visualizer import save_map, show_map
    show_map(graph)
    filename = input("Karte speichern? Dateiname (oder Enter zum Überspringen): ").strip()
    if filename:
        save_map(graph, filename if filename.endswith(".png") else filename + ".png")


def main():
    # Older Windows terminals cannot print umlauts and arrows otherwise
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")

    parser = argparse.ArgumentParser(description="Fahre durch echte Städte aus OpenStreetMap.")
    parser.add_argument("--city", default=config.CITY_NAME, help='zum Beispiel "Regensburg, Germany"')
    parser.add_argument("--classic", action="store_true", help="2D-Fenster statt Browser")
    parser.add_argument("--port", type=int, default=config.SERVER_PORT)
    parser.add_argument("--no-browser", action="store_true", help="Browser nicht automatisch öffnen")
    args = parser.parse_args()

    if args.classic:
        start_classic_view(args.city)
    else:
        start_browser_view(args.city, args.port, not args.no_browser)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nBeendet.")

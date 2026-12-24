"""
HAUPTPROGRAMM
=============
⭐ HIER BEGINNT ALLES! ⭐

    python src/main.py                              3D-Stadt im Browser
    python src/main.py --city "Remscheid, Germany"  andere Stadt
    python src/main.py --classic                    2D-Fenster (Phase 1 und 2)

ABHÄNGIGKEITEN:
    main.py → server.py → city.py, navigator.py, pathfinding.py, commands.py
    main.py → visualizer.py, interactive_map.py  (nur mit --classic)
"""

import argparse
import sys
import webbrowser

import config


def start_browser_view(city, port, open_browser):
    """Startet den lokalen Server und öffnet die 3D-Stadt."""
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
    """Das ursprüngliche 2D-Fenster mit matplotlib."""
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
    # Ältere Windows-Terminals können Umlaute und Pfeile sonst nicht ausgeben
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")

    parser = argparse.ArgumentParser(description="Fahre durch echte Städte aus OpenStreetMap.")
    parser.add_argument("--city", default=config.CITY_NAME, help='zum Beispiel "Bamberg, Germany"')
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

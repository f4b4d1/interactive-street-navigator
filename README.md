# Interactive Street Navigator

Fahre in 3D durch echte Städte. Straßen, Gebäude, Wälder und Gelände stammen aus OpenStreetMap und
freien Höhendaten. Python berechnet Navigation und Wege, der Browser zeichnet die Stadt.

![Route durch Bamberg am Abend](docs/route.jpg)

## Loslegen

```bash
pip install -r requirements.txt
python src/main.py
```

Der Browser öffnet sich von selbst. Beim ersten Start werden die Daten der Stadt geladen (Solingen: ein
bis zwei Minuten), danach kommen sie aus dem Ordner `data/`.

```bash
python src/main.py --city "Bamberg, Germany"   # andere Stadt
python src/main.py --classic                   # ursprüngliches 2D-Fenster
```

Gebraucht werden Python 3.10+ und ein Browser mit WebGL2.

## Was du tun kannst

| | |
|---|---|
| **Selbst fahren** | Der gelbe Wegweiser zeigt die nächste Kreuzung mit echten Straßennamen. Links und rechts wählst du die Ausfahrt. |
| **Route** | Ziel eintippen oder anklicken. Schnell, kurz oder flach, mit Höhenprofil, Abbiegehinweisen und automatischer Fahrt. |
| **Duell** | Dijkstra, A*, bidirektionale Suche und Greedy suchen gleichzeitig denselben Weg. |
| **Reichweite** | Welche Straßen erreichst du in 1 bis 30 Minuten? |
| **Ansage** | „links, rechts, 2x geradeaus“: Das Auto fährt deine Kommandos ab und wendet in Sackgassen. |
| **Entdecken** | Das Auto erkundet unbekannte Straßen. Dein Fortschritt bleibt gespeichert. |

![Vier Algorithmen im Vergleich](docs/duell.jpg)
![Reichweite in acht Minuten](docs/reichweite.jpg)

### Tasten

| Taste | Wirkung |
|---|---|
| `↑` `↓` oder `W` `S` | Gas, Bremse (im Stand: wenden) |
| `←` `→` oder `A` `D` | Ausfahrt wählen |
| `Umschalt` | Turbo |
| `C` / `M` | Kamera wechseln / Karte |
| `T` | Tageszeit weiterstellen |
| `E` | Auto erkundet allein |
| `H` | Anzeigen ausblenden (für Screenshots) |

In der Karte: ziehen verschiebt, rechte Maustaste dreht, Mausrad zoomt.

## Aufbau

```
src/
  main.py            Start und Kommandozeile
  config.py          Einstellungen (Stadt, Farben, Port)
  map_loader.py      Straßennetz laden und fahrbar machen
  navigator.py       Kreuzungen, Ausfahrten, Blickrichtung
  commands.py        Kommandofolgen und Sackgassen
  pathfinding.py     Dijkstra, A*, bidirektional, Greedy, Reichweite
  directions.py      Abbiegehinweise
  city.py            Gelände, Gebäude, Wald und Wasser
  server.py          Verbindung zum Browser
  geo.py             Geometrie-Helfer
  visualizer.py, interactive_map.py   2D-Ansicht (--classic)
web/                 3D-Ansicht in reinem WebGL2, ohne Bibliotheken
tests/               python -m unittest discover tests
```

## Wie die Algorithmen sich unterscheiden

Alle vier nehmen immer die Kreuzung mit der kleinsten Priorität als nächste dran:

| Algorithmus | Priorität | Bester Weg garantiert? |
|---|---|---|
| Dijkstra | bisherige Kosten | ja |
| A* | bisherige Kosten + Luftlinie zum Ziel | ja |
| Bidirektional | Dijkstra von beiden Seiten | ja |
| Greedy | nur die Luftlinie | nein |

Die Tests vergleichen die drei exakten Verfahren mit `networkx` auf zufälligen Straßennetzen.

## Fahrplan

- [x] Phase 1: Karte laden und anzeigen
- [x] Phase 2: Navigation mit der Tastatur
- [x] Phase 3: Kommandofolgen
- [x] Phase 4: Sackgassen erkennen und wenden
- [ ] Phase 5: Straßentypen filtern (Autobahnen meiden, Forstwege)
- [x] Phase 6: Wegsuche mit Dijkstra, A* und Co.

## Daten und Lizenz

Kartendaten © OpenStreetMap-Mitwirkende, [ODbL](https://www.openstreetmap.org/copyright).
Höhendaten: [Terrain Tiles](https://registry.opendata.aws/terrain-tiles/).
Der Code steht unter der MIT-Lizenz.

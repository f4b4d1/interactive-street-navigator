# 📚 Phase 2: Ausführliche Erklärung

## Überblick: Was haben wir in Phase 2 erreicht?

Phase 2 baut auf der statischen Kartenvisualisierung auf und fügt **interaktive Navigation** hinzu. Du kannst jetzt:

1. ✅ Einen **Startpunkt** auf der Karte setzen
2. ✅ Mit **Pfeiltasten** durch die Straßen navigieren
3. ✅ Automatisch **Kreuzungen erkennen** und mögliche Richtungen anzeigen
4. ✅ Deine **gefahrene Strecke** tracken

---

## 🏗️ Neue Dateien und ihre Aufgaben

### 1. `navigator.py` - Das Navigations-Gehirn

**Zweck:** Verwaltet die Position und Bewegungslogik

**Hauptklasse: `Navigator`**

#### Wichtige Attribute:
```python
self.graph           # Der Straßen-Graph (Karte)
self.current_node    # Aktuelle Kreuzung (Knoten-ID)
self.heading         # Blickrichtung in Grad (0° = Nord)
self.total_distance  # Gefahrene Strecke in Metern
self.visited_nodes   # Liste aller besuchten Kreuzungen
```

#### Wichtige Methoden:

##### `__init__(graph, start_node=None)`
- **Was passiert:** Initialisiert den Navigator
- **Ablauf:**
  1. Wenn kein Startpunkt angegeben → wähle zufällige Kreuzung
  2. Setze Startposition (`current_node`)
  3. Setze initiale Blickrichtung auf 0° (Nord)
  4. Initialisiere Statistiken (Distanz, Historie)

##### `get_available_directions()`
- **Was passiert:** Findet alle möglichen Fahrtrichtungen
- **Ablauf:**
  1. Finde alle **Nachbarknoten** (wohin kann man von hier fahren?)
  2. Für jeden Nachbarn: Berechne **Kompass-Richtung**
  3. Vergleiche mit **aktueller Blickrichtung**
  4. Klassifiziere als `left`, `right`, `straight`, oder `back`

- **Beispiel:**
  ```
  Du stehst an Kreuzung A und schaust nach Norden (0°)
  
  Nachbar B liegt bei 10°   → fast geradeaus → "straight"
  Nachbar C liegt bei 80°   → rechts         → "right"
  Nachbar D liegt bei -100° → links          → "left"
  Nachbar E liegt bei 170°  → zurück         → "back"
  ```

- **Klassifizierung:**
  ```
  -45° bis +45°    → straight (geradeaus)
  +45° bis +135°   → right (rechts)
  -45° bis -135°   → left (links)
  Sonst            → back (zurück)
  ```

##### `_calculate_bearing(node1, node2)`
- **Was passiert:** Berechnet Kompass-Richtung zwischen zwei Punkten
- **Mathematik:**
  ```
  1. Hole GPS-Koordinaten:
     node1: (lat1, lon1)
     node2: (lat2, lon2)
  
  2. Berechne Differenzen:
     Δlat = lat2 - lat1
     Δlon = lon2 - lon1
  
  3. Korrigiere Längengrad für Erdkrümmung:
     Δlon_korrigiert = Δlon × cos(Durchschnitts-Breitengrad)
  
  4. Berechne Winkel:
     angle = arctan2(Δlon_korrigiert, Δlat)
  
  5. Konvertiere zu Grad und normalisiere auf 0°-360°
  ```

- **Warum kompliziert?**
  - GPS nutzt Längen-/Breitengrade (sphärische Koordinaten)
  - Längengrade sind am Äquator weiter auseinander als an den Polen
  - Wir müssen die Erdkrümmung berücksichtigen

- **Koordinatensystem:**
  ```
         0° (Nord)
            ↑
            |
  270° ←----+----→ 90° (Ost)
       (West)|
            ↓
        180° (Süd)
  ```

##### `move(direction)`
- **Was passiert:** Bewegt den Navigator in eine Richtung
- **Ablauf:**
  1. Prüfe: Ist Bewegung in diese Richtung möglich?
  2. Hole **Zielknoten**
  3. Berechne **Distanz** der Straße (aus Graph-Daten)
  4. Aktualisiere Position: `current_node = Zielknoten`
  5. Aktualisiere **Blickrichtung** (neue Richtung der Straße)
  6. Addiere Distanz zur Gesamtstrecke
  7. Speichere Knoten in Historie
- **Rückgabe:** `True` wenn erfolgreich, `False` wenn nicht möglich

---

### 2. `interactive_map.py` - Die visuelle Steuerung

**Zweck:** Verbindet Visualisierung mit Tastatursteuerung

**Hauptklasse: `InteractiveMap`**

#### Wichtige Attribute:
```python
self.graph      # Der Straßen-Graph
self.navigator  # Navigator-Instanz (verwaltet Position)
self.fig        # Matplotlib Figure (das Fenster)
self.ax         # Matplotlib Axes (der Zeichenbereich)
```

#### Wichtige Methoden:

##### `__init__(graph, navigator)`
- **Was passiert:** Initialisiert die interaktive Karte
- **Ablauf:**
  1. Speichere Graph und Navigator
  2. Erstelle Matplotlib Figure (das Fenster)
  3. **Registriere Event-Handler** für Tastatureingaben
     ```python
     self.fig.canvas.mpl_connect('key_press_event', self.on_key_press)
     ```
     → Jedes Mal wenn eine Taste gedrückt wird, wird `on_key_press()` aufgerufen

##### `draw_base_map()`
- **Was passiert:** Zeichnet die Grundkarte
- **Ablauf:**
  1. Lösche alte Zeichnung (`ax.clear()`)
  2. Zeichne Straßennetz mit `osmnx.plot_graph()`
  3. Füge Titel mit aktuellen Statistiken hinzu

##### `draw_position()`
- **Was passiert:** Zeichnet die aktuelle Position
- **Ablauf:**
  1. Hole aktuelle Position vom Navigator
  2. Zeichne **besuchte Kreuzungen** grün
  3. Zeichne **aktuelle Position** als großen roten Kreis
  4. Zeichne **Richtungspfeil** (zeigt Blickrichtung)
  5. Zeichne **verfügbare Ausfahrten** als grüne Linien mit Beschriftung

##### `_draw_available_directions()`
- **Was passiert:** Visualisiert mögliche Fahrtrichtungen
- **Ablauf:**
  1. Hole verfügbare Richtungen vom Navigator
  2. Für jede Richtung:
     - Zeichne **grüne Linie** von aktueller Position zum Ziel
     - Beschrifte Linie mit **Kürzel** (L=links, R=rechts, S=geradeaus, B=zurück)

##### `on_key_press(event)`
- **Was passiert:** Verarbeitet Tastatureingaben
- **Ablauf:**
  1. **Lese Taste** aus `event.key`
  2. **Mapping** zu Richtung:
     ```python
     'up'    → 'straight'
     'left'  → 'left'
     'right' → 'right'
     'down'  → 'back'
     ```
  3. **Rufe Navigator auf:** `navigator.move(direction)`
  4. Wenn erfolgreich: **Aktualisiere Karte** (`update()`)
  5. Sonst: Zeige Fehlermeldung

- **Spezielle Tasten:**
  - `'i'`: Zeige Informationen im Terminal
  - `'q'`: Beende Programm (schließe Fenster)

##### `update()`
- **Was passiert:** Aktualisiert die gesamte Anzeige
- **Ablauf:**
  1. Zeichne Grundkarte neu (`draw_base_map()`)
  2. Zeichne Position (`draw_position()`)
  3. **Erzwinge Neuzeichnung:** `fig.canvas.draw()`
     - Wichtig! Ohne dies wird die Änderung nicht sichtbar

##### `run()`
- **Was passiert:** Startet die interaktive Karte
- **Ablauf:**
  1. Zeige Steuerungsanleitung
  2. Zeichne initiale Karte
  3. **Zeige Fenster:** `plt.show()`
     - Dies **blockiert** das Programm
     - Wartet auf Benutzer-Interaktion
     - Läuft weiter, wenn Fenster geschlossen wird
  4. Nach Schließen: Zeige finale Statistiken

---

## 🔄 Kompletter Arbeitsablauf: Von Start bis Tastendruck

### 1. Programmstart (`main.py`)

```
SCHRITT 1: Karte laden
  ↓
  load_map() lädt Straßendaten von OpenStreetMap
  ↓
  Rückgabe: graph (networkx.MultiDiGraph)

SCHRITT 2: Modus wählen
  ↓
  Benutzer wählt "2" für interaktive Navigation

SCHRITT 3: Navigator initialisieren
  ↓
  navigator = Navigator(graph)
  ↓
  Navigator wählt zufälligen Startpunkt
  ↓
  Zeige Startposition und verfügbare Richtungen

SCHRITT 4: Interaktive Karte starten
  ↓
  interactive_map = InteractiveMap(graph, navigator)
  ↓
  interactive_map.run()
```

### 2. Initialisierung der interaktiven Karte

```
run() wird aufgerufen
  ↓
SCHRITT 1: Zeige Steuerungsanleitung
  ↓
SCHRITT 2: update() → Zeichne initiale Karte
  ↓
  draw_base_map() → Zeichne Straßen
  ↓
  draw_position() → Zeichne Startposition
    ↓
    - Grüne Punkte für besuchte Kreuzungen
    - Roter Kreis für aktuelle Position
    - Gelber Pfeil für Blickrichtung
    - Grüne Linien für verfügbare Ausfahrten
  ↓
SCHRITT 3: plt.show() → Fenster anzeigen
  ↓
  WARTE AUF BENUTZER-INTERAKTION
```

### 3. Benutzer drückt Pfeiltaste (z.B. "↑")

```
TASTENDRUCK: "↑" (up)
  ↓
MATPLOTLIB EVENT-SYSTEM
  ↓
  Event 'key_press_event' wird ausgelöst
  ↓
  Rufe on_key_press(event) auf
  ↓
SCHRITT 1: Lese Taste
  event.key = 'up'
  ↓
SCHRITT 2: Mappe Taste zu Richtung
  'up' → 'straight'
  ↓
SCHRITT 3: Rufe Navigator auf
  navigator.move('straight')
  ↓
  Navigator.get_available_directions()
    ↓
    ANALYSE DER KREUZUNG:
    ├─ Finde alle Nachbarknoten
    ├─ Berechne Richtung zu jedem Nachbarn
    ├─ Vergleiche mit aktueller Blickrichtung
    └─ Klassifiziere: left/right/straight/back
  ↓
  Prüfe: Ist 'straight' verfügbar?
  ↓
  JA → Bewegung durchführen:
    ├─ current_node = Zielknoten
    ├─ heading = neue Richtung
    ├─ total_distance += Straßenlänge
    └─ visited_nodes.append(Zielknoten)
  ↓
  Rückgabe: True
  ↓
SCHRITT 4: Aktualisiere Karte
  update()
  ↓
  draw_base_map() → Zeichne Straßen neu
  ↓
  draw_position() → Zeichne neue Position
    ↓
    - Alle besuchten Kreuzungen grün
    - Neue Position rot
    - Neuer Richtungspfeil
    - Neue verfügbare Ausfahrten
  ↓
  fig.canvas.draw() → Erzwinge Neuzeichnung
  ↓
FERTIG → Warte auf nächste Taste
```

---

## 🧮 Mathematik-Beispiel: Richtungsberechnung

### Szenario:
```
Du stehst an Kreuzung A (50.0° N, 10.0° O)
und schaust nach Norden (heading = 0°)

Kreuzung B liegt bei (50.01° N, 10.005° O)
```

### Berechnung:

**Schritt 1: Differenzen berechnen**
```
Δlat = 50.01 - 50.0 = 0.01°
Δlon = 10.005 - 10.0 = 0.005°
```

**Schritt 2: Längengrad korrigieren für Breitengrad**
```
Durchschnitts-Breitengrad = (50.0 + 50.01) / 2 = 50.005°
Korrekturfaktor = cos(50.005°) ≈ 0.643

Δlon_korrigiert = 0.005 × 0.643 ≈ 0.00322°
```

**Schritt 3: Winkel berechnen**
```
angle_rad = arctan2(Δlon_korrigiert, Δlat)
          = arctan2(0.00322, 0.01)
          ≈ 0.3107 Radiant

angle_deg = 0.3107 × (180 / π)
          ≈ 17.8°
```

**Schritt 4: Relativer Winkel**
```
relative_angle = angle_deg - heading
               = 17.8° - 0°
               = 17.8°
```

**Schritt 5: Klassifizierung**
```
17.8° liegt zwischen -45° und +45°
→ Klassifiziert als "straight" (geradeaus)
```

---

## 🎮 Interaktionsfluss: Grafische Darstellung

```
┌─────────────────────────────────────────────────────────────┐
│                      PROGRAMMSTART                           │
│                                                              │
│  main.py                                                     │
│    ├── load_map()         → graph                          │
│    ├── Navigator(graph)   → navigator                       │
│    └── InteractiveMap(graph, navigator)                     │
│           └── run()                                          │
└──────────────────────┬───────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│                  MATPLOTLIB FENSTER                          │
│                                                              │
│  ┌─────────────────────────────────────────────────────┐   │
│  │                                                      │   │
│  │    Straßennetz (blau)                               │   │
│  │    Besuchte Kreuzungen (grün)                       │   │
│  │    Aktuelle Position (rot) →                        │   │
│  │    Verfügbare Ausfahrten (grüne Linien + Label)     │   │
│  │                                                      │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                              │
│  [Benutzer drückt Taste]                                    │
└──────────────────────┬───────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│               EVENT-HANDLER (on_key_press)                   │
│                                                              │
│  ┌─────────────┐                                            │
│  │ Taste: 'up' │                                            │
│  └──────┬──────┘                                            │
│         │                                                    │
│         ├──→ Navigator.move('straight')                     │
│         │      ├── get_available_directions()               │
│         │      ├── Ziel = Knoten 42                         │
│         │      ├── current_node = 42                        │
│         │      ├── heading = 85°                            │
│         │      └── total_distance += 150m                   │
│         │                                                    │
│         └──→ update()                                        │
│                ├── draw_base_map()                          │
│                ├── draw_position()                          │
│                └── fig.canvas.draw()                        │
└──────────────────────┬───────────────────────────────────────┘
                       │
                       ▼
                 KARTE NEU GEZEICHNET
                       │
                       ▼
              WARTE AUF NÄCHSTE TASTE
```

---

## 🔍 Debugging-Tipps

### Problem: Karte wird nicht aktualisiert
**Lösung:** Prüfe, ob `fig.canvas.draw()` aufgerufen wird

### Problem: Keine Richtungen verfügbar
**Lösung:** Prüfe, ob `graph.successors(node)` Nachbarn zurückgibt

### Problem: Falsche Richtungsklassifizierung
**Lösung:**
1. Aktiviere `DEBUG_MODE = True` in `config.py`
2. Prüfe die ausgegebenen Winkel
3. Überprüfe `_calculate_bearing()` Berechnung

### Problem: Programm reagiert nicht auf Tasten
**Lösung:**
1. Prüfe, ob Event-Handler registriert wurde
2. Stelle sicher, dass das Matplotlib-Fenster im Fokus ist

---

## 📊 Datenfluss-Diagramm

```
OpenStreetMap API
       ↓
  [Graph laden]
       ↓
┌──────────────┐
│  Graph       │  (networkx.MultiDiGraph)
│              │
│  Nodes:      │  Kreuzungen mit GPS-Koordinaten
│  Edges:      │  Straßen mit Länge, Typ, etc.
└──────┬───────┘
       │
       ▼
┌──────────────┐
│  Navigator   │  Verwaltet Position
│              │
│  current_node    (aktuelle Kreuzung)
│  heading         (Blickrichtung)
│  total_distance  (gefahrene Strecke)
└──────┬───────┘
       │
       ▼
┌──────────────┐
│InteractiveMap│  Visualisierung + Steuerung
│              │
│  draw_*()        (Zeichnungsfunktionen)
│  on_key_press()  (Tastatursteuerung)
└──────────────┘
```

---

## 🎓 Lernziele erreicht

Nach Phase 2 verstehst du:

✅ **Graph-Navigation:** Wie man sich durch einen Graphen bewegt  
✅ **GPS-Mathematik:** Richtungsberechnung mit Längen-/Breitengraden  
✅ **Event-Handling:** Tastatureingaben verarbeiten  
✅ **Echtzeit-Visualisierung:** Karte dynamisch aktualisieren  
✅ **Objektorientierung:** Klassen für Navigator und InteractiveMap  
✅ **State-Management:** Position und Historie verwalten  

---

## 🚀 Nächste Phase: Phase 3

In Phase 3 werden wir implementieren:
- **Automatische Navigation** mit Kommandofolgen (z.B. "links, rechts, rechts")
- **Sackgassen-Erkennung** und automatisches Umkehren
- **Straßentyp-Filter** (Forstwege ein/aus, Autobahn-Regeln)

Bereit für Phase 3? 😊

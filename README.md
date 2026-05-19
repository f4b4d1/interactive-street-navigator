# Interaktive Straßenkarten-Navigation

Ein Projekt zum Lernen von Python mit Kartendaten und Navigationsalgorithmen.

## 📁 Projektstruktur

```
map_navigation/
├── data/               # Hier werden heruntergeladene Kartendaten gespeichert
├── src/                # Der gesamte Python-Code
│   ├── main.py         # ⭐ STARTPUNKT - Hier beginnt das Programm
│   ├── config.py       # Einstellungen (Stadt, Farben, etc.)
│   ├── map_loader.py   # Lädt Kartendaten von OpenStreetMap
│   └── visualizer.py   # Zeigt die Karte grafisch an
├── requirements.txt    # Liste aller benötigten Python-Pakete
└── README.md          # Diese Datei
```

## 🔗 Abhängigkeiten zwischen den Dateien

```
main.py
  ├── importiert → config.py (um Einstellungen zu lesen)
  ├── importiert → map_loader.py (um Karte zu laden)
  └── importiert → visualizer.py (um Karte anzuzeigen)

map_loader.py
  └── importiert → config.py (um zu wissen, welche Stadt geladen werden soll)

visualizer.py
  └── importiert → config.py (für Farben und Anzeigeoptionen)
```

**Wichtig für Anfänger:**
- `config.py` wird von allen anderen Dateien verwendet → zentrale Stelle für Einstellungen
- `main.py` ist der "Dirigent" → ruft alle anderen Module auf
- `map_loader.py` und `visualizer.py` arbeiten unabhängig → gute Trennung von Verantwortlichkeiten

## 🚀 Installation

### Schritt 1: Python-Pakete installieren
```bash
cd map_navigation
pip install -r requirements.txt
```

**Was wird installiert?**
- `osmnx`: Lädt Straßenkarten von OpenStreetMap und erstellt Graphen
- `networkx`: Verwaltet Graphen (Knoten = Kreuzungen, Kanten = Straßen)
- `matplotlib`: Zeichnet die Karte als Bild
- `geopandas`: Arbeitet mit geografischen Daten
- `numpy`: Mathematische Berechnungen

### Schritt 2: Stadt auswählen
Öffne `src/config.py` und ändere die Stadt nach Belieben:
```python
CITY_NAME = "Heidelberg, Germany"  # Ändere hier die Stadt!
```

**Empfohlene Städte zum Starten:**
- Klein & schnell: Bamberg, Regensburg, Heidelberg (~30 Sekunden Download)
- Mittel: Nürnberg, Dresden, Hannover (~1-2 Minuten)
- Groß: München, Hamburg, Berlin (~5-10 Minuten)

### Schritt 3: Programm starten
```bash
python src/main.py
```

Du wirst gefragt, welchen Modus du nutzen möchtest:
- **Modus 1**: Statische Karte anzeigen (nur ansehen)
- **Modus 2**: Interaktive Navigation (mit Pfeiltasten steuern) ⭐

#### Steuerung im interaktiven Modus:
- **↑** (Pfeil hoch): Geradeaus fahren
- **←** (Pfeil links): Links abbiegen
- **→** (Pfeil rechts): Rechts abbiegen
- **↓** (Pfeil runter): Umkehren
- **I**: Informationen anzeigen
- **Q**: Beenden

#### Features im interaktiven Modus:
- **Zoom-Inset**: Kleine gezoomte Ansicht in der Ecke zeigt Details
  - Farbcodierte Richtungen (Grün=Geradeaus, Blau=Links, Orange=Rechts)
  - Große, gut lesbare Beschriftungen
  - Automatische Aktualisierung bei Bewegung
- **Karten-Cache**: Einmal geladene Karten werden gespeichert (schnellerer Start)

## 📚 Wichtige Konzepte

### Was ist ein Graph?
```
Kreuzung A ---[Straße 1]--- Kreuzung B
    |                           |
[Straße 2]               [Straße 3]
    |                           |
Kreuzung C ---[Straße 4]--- Kreuzung D
```

- **Knoten (Nodes)**: Kreuzungen
- **Kanten (Edges)**: Straßen zwischen Kreuzungen
- **Attribute**: Jede Straße hat Eigenschaften (Länge, Name, Typ)

### OSM (OpenStreetMap) Tags
OpenStreetMap verwendet "Tags" um Straßentypen zu markieren:
- `highway=motorway` → Autobahn
- `highway=primary` → Bundesstraße
- `highway=residential` → Wohnstraße
- `highway=track` → Feldweg/Forstweg

## 🎯 Nächste Schritte

**Phase 1 (abgeschlossen):**
- [x] Projektstruktur erstellen
- [x] Karte laden
- [x] Karte visualisieren

**Phase 2 (abgeschlossen):** ⭐ NEU!
- [x] Startpunkt setzen
- [x] Manuelle Navigation hinzufügen
- [x] Kreuzungen erkennen
- [x] Interaktive Steuerung mit Pfeiltasten

**Phase 3 (als nächstes):**
- [ ] Automatische Navigation mit Kommandofolgen
- [ ] Sackgassen-Erkennung und Umkehrlogik
- [ ] Straßentyp-Filter (Forstwege, Autobahnen)

## 🐛 Häufige Probleme

**Fehler: "No module named 'osmnx'"**
→ Lösung: `pip install -r requirements.txt` ausführen

**Karte lädt sehr lange**
→ Lösung: Kleinere Stadt in `config.py` wählen

**Programm stürzt beim Laden ab**
→ Lösung: Internetverbindung prüfen, OpenStreetMap-Server könnte ausgelastet sein

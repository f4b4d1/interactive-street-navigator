# Verbesserungen - Phase 2

## 1. Karten-Caching verbessert

### Problem:
Es war unklar, ob die Karte aus dem Cache geladen oder neu heruntergeladen wurde.

### Lösung:
- Verbesserte Ausgabe im DEBUG-Modus
- Zeigt an, ob Cache verwendet wurde oder Download erfolgte

### Wie es funktioniert:
```python
# In map_loader.py
cache_exists = os.path.exists(config.DATA_FOLDER) and len(os.listdir(config.DATA_FOLDER)) > 0

if cache_exists and config.CACHE_DATA:
    print("OK: Karte aus Cache geladen!")
else:
    print("OK: Karte von OpenStreetMap heruntergeladen!")
```

### Ausgabe:
```
Schritt 1/3: Kartendaten laden...
------------------------------------------------------------
 Lade Karte für: Solingen, Germany
 Pruefe lokalen Cache (data)...
OK: Karte aus Cache geladen!
```

### Cache-Verwaltung:
- **Cache-Ordner**: `data/`
- **Aktivieren/Deaktivieren**: `CACHE_DATA = True/False` in `config.py`
- **Cache löschen**: Einfach den `data/` Ordner leeren

---

## 2. Zoom-Inset für bessere Übersicht ⭐

### Problem:
Bei großen Karten sind Details nicht erkennbar:
- Richtungspfeil zu klein
- Verfügbare Ausfahrten überlagern sich
- Beschriftungen unleserlich

### Lösung:
**Kleine gezoomte Ansicht** in der oberen rechten Ecke zeigt:
- ✅ Aktuelle Kreuzung groß und deutlich
- ✅ Verfügbare Richtungen farbcodiert und beschriftet
- ✅ Richtungspfeil gut sichtbar
- ✅ Ca. 200m Radius um aktuelle Position

### Visualisierung:

```
┌─────────────────────────────────────────────┐
│                                             │
│                                             │
│         Hauptkarte (ganze Stadt)            │
│                                             │
│                          ┌────────────────┐ │
│                          │  ZOOM-INSET    │ │
│                          │                │ │
│                          │   GERADEAUS    │ │
│                          │      ↑         │ │
│                          │  LINKS ← ● →   │ │
│                          │             RECHTS│
│                          │                │ │
│                          │     ZURÜCK     │ │
│                          └────────────────┘ │
└─────────────────────────────────────────────┘
```

### Features:

#### Farbcodierung:
- **Grün** 🟢 : Geradeaus
- **Blau** 🔵 : Links
- **Orange** 🟠 : Rechts
- **Grau** ⚪ : Zurück

#### Elemente:
1. **Roter Kreis** (groß): Aktuelle Position
2. **Gelber Pfeil**: Blickrichtung
3. **Farbige Linien**: Verfügbare Routen
4. **Farbige Kreise**: Ziel-Kreuzungen
5. **Beschriftungen**: "LINKS", "RECHTS", "GERADEAUS", "ZURÜCK"

### Technische Details:

#### Inset-Position:
```python
# Position: [left, bottom, width, height] in Prozent der Figure
self.ax_inset = self.fig.add_axes([0.65, 0.65, 0.3, 0.3])
```
- Links: 65% (rechts positioniert)
- Unten: 65% (oben positioniert)
- Breite: 30% der Gesamtbreite
- Höhe: 30% der Gesamthöhe

#### Zoom-Radius:
```python
zoom_radius = 0.002  # ca. 200m in GPS-Koordinaten
```

#### Anpassbar in config.py:
```python
# Zoom-Inset anzeigen?
SHOW_ZOOM_INSET = True  # False = Inset ausblenden
```

---

## Verwendung

### Zoom-Inset aktivieren/deaktivieren:
Öffne `src/config.py` und ändere:
```python
SHOW_ZOOM_INSET = True   # Zoom-Ansicht anzeigen
SHOW_ZOOM_INSET = False  # Zoom-Ansicht ausblenden
```

### Cache-Status prüfen:
```bash
ls -la data/
```
Zeigt alle gecachten Kartendaten.

### Cache löschen (erzwingt neuen Download):
```bash
rm -rf data/*
```

---

## Vorher/Nachher

### Vorher:
```
Problem 1: Karte wird jedes Mal neu geladen
Problem 2: Details an Kreuzungen nicht erkennbar
```

### Nachher:
```
✓ Cache wird automatisch genutzt (schnellerer Start)
✓ Zoom-Inset zeigt Details klar und deutlich
✓ Farbcodierung erleichtert Orientierung
✓ Beschriftungen lesbar und eindeutig
```

---

## Erweiterungsmöglichkeiten

### Zoom-Level anpassbar machen:
```python
# In config.py hinzufügen:
ZOOM_RADIUS = 0.002  # Größerer Wert = mehr Umgebung sichtbar
```

### Inset-Position anpassbar:
```python
# In config.py hinzufügen:
INSET_POSITION = [0.65, 0.65, 0.3, 0.3]  # [left, bottom, width, height]
```

### Mehrere Zoom-Stufen:
- Taste "+" / "-" zum Zoomen
- Oder: 2-3 fixe Zoom-Level per Tastendruck wechselbar

---

## 3. Zoom-Inset Label-Optimierung ⭐⭐

### Problem:
- Labels waren am **Ende der Linie** (beim Zielknoten) platziert
- Bei langen Straßen lag der Zielknoten **außerhalb** des Zoom-Fensters
- Labels dadurch **nicht sichtbar**

### Lösung:

#### A) Labels am Anfang der Linie
```python
# Label nahe aktueller Position (immer sichtbar)
label_dist = 0.0004  # ca. 40m vom Zentrum
label_x = cx + dx_norm * label_dist
label_y = cy + dy_norm * label_dist
```

#### B) Linien-Clipping für außenliegende Ziele
```python
# Prüfe, ob Zielknoten im Zoom-Bereich
in_bounds = (x - zoom_radius <= tx <= x + zoom_radius and
           y - zoom_radius <= ty <= y + zoom_radius)

if not in_bounds:
    # Clippe Linie an 85% des Zoom-Radius
    clip_length = zoom_radius * 0.85
    
    # Gestrichelte Linie + Pfeil (zeigt: geht weiter)
    self.ax_inset.plot([cx, tx_clipped], [cy, ty_clipped],
                     linestyle='--', ...)
```

**Vorteile:**
- ✅ Labels immer sichtbar
- ✅ Gestrichelte Linien zeigen: "Straße geht weiter"
- ✅ Pfeil verdeutlicht Richtung
- ✅ Bessere Übersichtlichkeit

**Siehe:** [ZOOM_INSET_OPTIMIERUNG.md](ZOOM_INSET_OPTIMIERUNG.md) für Details

---

## Testen

Starte das Programm und wähle Modus 2:
```bash
python src/main.py
```

**Beim ersten Start:**
- Karte wird von OpenStreetMap heruntergeladen
- In `data/` Ordner gespeichert

**Bei weiteren Starts:**
- Karte wird aus Cache geladen (viel schneller!)
- Zoom-Inset zeigt Details in oberer rechter Ecke
- Labels immer sichtbar, auch bei langen Straßen

**Navigiere mit Pfeiltasten:**
- Zoom-Inset aktualisiert sich automatisch
- Labels bleiben immer im Sichtbereich
- Gestrichelte Linien zeigen Richtungen außerhalb

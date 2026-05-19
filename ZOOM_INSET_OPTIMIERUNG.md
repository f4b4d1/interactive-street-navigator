# Zoom-Inset Optimierung

## Problem

**Vorher:**
- Labels wurden am **Ende der Linie** (beim Zielknoten) platziert
- Wenn der Zielknoten **außerhalb** des Zoom-Fensters lag, war das Label auch außerhalb
- Unübersichtlich bei langen Straßen

```
┌─────────────────┐
│   Zoom-Inset    │
│                 │
│      ●          │  Aktuelle Position
│       \         │
│        \        │  Linie geht weiter...
│         \       │
└─────────────────┘
            ● "RECHTS"  ← Label außerhalb!
```

---

## Lösung

**Nachher:**
1. **Labels am Anfang der Linie** (nahe aktueller Position)
   - Immer innerhalb des Zoom-Fensters sichtbar
   - Besser lesbar, da näher am Blickpunkt

2. **Linien außerhalb werden geclippt**
   - Gestrichelte Linie zeigt: "Straße geht weiter"
   - Pfeil am Ende der geclippten Linie
   - Kein Zielknoten außerhalb sichtbar

```
┌─────────────────┐
│   Zoom-Inset    │
│                 │
│      ● "RECHTS" │  Label am Anfang!
│       \         │
│        \        │  Gestrichelte Linie
│         - - → |─│  Pfeil zeigt: geht weiter
└─────────────────┘
```

---

## Implementierung

### 1. Prüfung: Ist Zielknoten im Zoom-Bereich?

```python
# Definiere Zoom-Grenzen
zoom_radius = 0.002  # ca. 200m

# Prüfe, ob Zielknoten (tx, ty) innerhalb liegt
in_bounds = (x - zoom_radius <= tx <= x + zoom_radius and
           y - zoom_radius <= ty <= y + zoom_radius)
```

### 2. Fall A: Zielknoten innerhalb

**Zeichne normale Linie:**
```python
# Durchgezogene Linie von aktueller Position zum Ziel
self.ax_inset.plot([cx, tx], [cy, ty], color=color,
                 linewidth=4, alpha=0.7, zorder=2)

# Zielknoten als Kreis
self.ax_inset.plot(tx, ty, 'o', color=color,
                 markersize=12, zorder=3)
```

**Visuelle Darstellung:**
```
      ●───────────●
   Aktuell     Ziel
    (cx,cy)   (tx,ty)
```

### 3. Fall B: Zielknoten außerhalb

**Clippe Linie an Zoom-Grenze:**
```python
# Berechne Richtungsvektor
dx_norm = (tx - cx) / length
dy_norm = (ty - cy) / length

# Linie nur bis 85% des Zoom-Radius
clip_length = zoom_radius * 0.85
tx_clipped = cx + dx_norm * clip_length
ty_clipped = cy + dy_norm * clip_length

# Gestrichelte Linie
self.ax_inset.plot([cx, tx_clipped], [cy, ty_clipped],
                 color=color, linewidth=4, alpha=0.7,
                 linestyle='--', zorder=2)

# Pfeil am Ende
arrow_tip = FancyArrowPatch(
    (tx_clipped - dx_norm * 0.0002, ty_clipped - dy_norm * 0.0002),
    (tx_clipped, ty_clipped),
    arrowstyle='->', mutation_scale=20,
    color=color, linewidth=3, zorder=3
)
```

**Visuelle Darstellung:**
```
      ●- - - - - →│
   Aktuell    Grenze
                   │← Zoom-Fenster-Rand
                   │
                   ● (Ziel außerhalb)
```

### 4. Label-Platzierung (für beide Fälle gleich)

**Immer am Anfang der Linie:**
```python
# Label-Position: 0.0004 GPS-Einheiten vom Zentrum
label_dist = 0.0004  # ca. 40m
label_x = cx + dx_norm * label_dist
label_y = cy + dy_norm * label_dist

self.ax_inset.text(label_x, label_y, label, fontsize=9,
                 color=color, fontweight='bold',
                 ha='center', va='center',
                 bbox=dict(boxstyle='round,pad=0.3',
                         facecolor='white', alpha=0.9,
                         edgecolor=color, linewidth=1.5),
                 zorder=4)
```

**Visuelle Darstellung:**
```
       ┌─────────┐
       │ RECHTS  │  ← Label nahe Zentrum
       └─────────┘
            ●
             \
              \- - - →
```

---

## Vorteile

### ✅ Lesbarkeit
- Labels immer sichtbar (innerhalb Zoom-Fenster)
- Näher am Blickpunkt (aktuelle Position)
- Kein Suchen außerhalb des Fensters

### ✅ Übersichtlichkeit
- Keine überlappenden Labels am Rand
- Gestrichelte Linien zeigen: "Straße geht weiter"
- Pfeil verdeutlicht Richtung

### ✅ Konsistenz
- Alle Labels gleich platziert (am Anfang)
- Einheitliches Design
- Farbcodierung bleibt erhalten

---

## Beispiel-Szenario

### Lange Straße nach Rechts

**Situation:**
- Aktuelle Position: Zentrum des Zoom-Fensters
- Nächste Kreuzung: 500m entfernt (außerhalb 200m Zoom-Radius)

**Vorher (Problem):**
```
┌─────────────────┐
│   Zoom-Inset    │
│                 │
│       ●         │
│        \        │
│         \       │
│          \      │
└──────────────────┘
              \
               ● "RECHTS" ← Label nicht sichtbar!
```

**Nachher (Lösung):**
```
┌─────────────────┐
│   Zoom-Inset    │
│  ┌────────┐     │
│  │ RECHTS │     │ ← Label gut sichtbar!
│  └────────┘     │
│       ●         │
│        \        │
│         \       │
│          - - →│ │ ← Pfeil zeigt: geht weiter
└─────────────────┘
```

---

## Anpassungsmöglichkeiten

### Zoom-Radius ändern
In `draw_zoom_inset()`:
```python
zoom_radius = 0.003  # Größerer Radius = mehr Umgebung
```

### Clip-Grenze ändern
```python
clip_length = zoom_radius * 0.9  # Näher an Rand (0.85 → 0.9)
```

### Label-Abstand ändern
```python
label_dist = 0.0006  # Weiter vom Zentrum (0.0004 → 0.0006)
```

### Label-Größe ändern
```python
self.ax_inset.text(..., fontsize=11, ...)  # Größer (9 → 11)
```

---

## Zusammenfassung

| Aspekt | Vorher | Nachher |
|--------|--------|---------|
| **Label-Position** | Am Zielknoten | Am Anfang der Linie |
| **Sichtbarkeit** | Oft außerhalb | Immer innerhalb |
| **Lange Straßen** | Zielknoten außerhalb sichtbar | Geclippte Linie mit Pfeil |
| **Lesbarkeit** | ❌ Schlecht | ✅ Gut |
| **Übersichtlichkeit** | ❌ Unübersichtlich | ✅ Klar strukturiert |

Die Optimierung macht die Navigation deutlich intuitiver! 🎯

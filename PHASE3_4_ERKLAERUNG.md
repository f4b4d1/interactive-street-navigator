# 📚 Phase 3 & 4: Automatische Navigation - Ausführliche Erklärung

## Überblick

Phase 3 & 4 erweitern das Projekt um **automatische Navigation**:
- **Phase 3**: Kommandofolgen ausführen (kontinuierlich)
- **Phase 4**: Stepper-Modus (Schritt-für-Schritt Debug)

---

## 🎯 Erreichte Ziele

### ✅ Kommandofolgen
- Definiere Folge: `['left', 'right', 'right', 'left']`
- Zirkulär: Nach letztem Kommando → wieder von vorne
- Intelligent: Kommando bleibt aktiv bis ausführbar

### ✅ Auto-Geradeaus
- Automatisch weiterfahren bei geraden Strecken
- Keine echte Kreuzung → kein Kommando verbraucht
- Nur wenn: `straight` + `back` verfügbar

### ✅ Sackgassenerkennung
- Automatisches Erkennen (nur `back` verfügbar)
- Zurückfahren + Historie bereinigen
- Temporäre Blockierung (verhindert Loop)

### ✅ Intelligentes Ausweichen
- Kommando nicht verfügbar? → Bevorzuge `straight`
- Sonst: Nimm erste verfügbare Richtung
- Kommando bleibt aktiv!

### ✅ Stepper-Modus
- Zeigt jeden Schritt einzeln
- Auch Auto-Geradeaus-Schritte
- Perfekt zum Debuggen

---

## 🏗️ Neue Dateien

### 1. `auto_navigator.py`
**Zweck:** Komplette Auto-Navigationslogik

**Hauptklasse:** `AutoNavigator`

**Attribute:**
```python
commands              # Liste: ['left', 'right', 'straight']
command_index         # Aktueller Index (zirkulär)
max_distance_km       # Stopp-Bedingung
stepper_mode          # True/False
paused                # Pause-Status

dead_end_nodes        # Liste aller Sackgassen (dauerhaft)
temp_blocked_nodes    # Temporär blockiert (nur 1 Schritt)

stats                 # Statistiken
```

**Hauptmethoden:**
- `step()` - Führt einen Navigationsschritt aus
- `get_available_directions_filtered()` - Richtungen ohne blockierte
- `is_dead_end()` - Prüft Sackgasse
- `should_auto_continue()` - Prüft Auto-Geradeaus
- `handle_dead_end()` - Behandelt Sackgasse
- `get_current_command()` - Aktuelles Kommando (zirkulär)

### 2. `interactive_map_auto.py`
**Zweck:** Visualisierung für Auto-Navigation

**Neue Features:**
- Kommandofolge-Anzeige (oben links)
- Sackgassen-Markierung (rotes X)
- Automatischer Timer (continuous mode)
- Stepper-Steuerung (SPACE, C, P)

---

## 🔄 Ablauf: Ein Schritt im Detail

```
┌────────────────────────────────────────┐
│ step() wird aufgerufen                 │
└──────────┬─────────────────────────────┘
           │
           ▼
    ┌──────────────┐
    │ Fertig?      │ (max. Distanz erreicht?)
    └──────┬───────┘
           │ NEIN
           ▼
    ┌──────────────┐
    │ Pausiert?    │ (Stepper-Modus)
    └──────┬───────┘
           │ NEIN
           ▼
    ┌────────────────────────────────────┐
    │ get_available_directions_filtered()│
    │ → Ohne temp. blockierte Knoten     │
    └──────┬─────────────────────────────┘
           │
           ▼
    ┌──────────────┐
    │ Sackgasse?   │ (nur 'back'?)
    └──────┬───────┘
           │ JA
           ▼
    ┌────────────────────────────┐
    │ handle_dead_end()          │
    │ 1. Markiere als Sackgasse  │
    │ 2. Fahre zurück            │
    │ 3. Entferne aus Historie   │
    │ 4. Blockiere temporär      │
    └────────────────────────────┘
           │
           └──→ [temp_blocked_nodes NICHT clearen!]
           │
           ▼
    [Fertig - Stepper: Pause]
    
    ┌──────────────┐
    │ Sackgasse?   │
    └──────┬───────┘
           │ NEIN
           ▼
    ┌─────────────────────────┐
    │ Auto-Geradeaus?         │ (nur straight + back?)
    └──────┬──────────────────┘
           │ JA
           ▼
    ┌────────────────────────┐
    │ Fahre straight         │
    │ stats['auto_straight'] │
    │ temp_blocked_nodes.clear() ← WICHTIG!
    └────────────────────────┘
           │
           ▼
    [Fertig - Stepper: Pause]
    
    ┌─────────────────────────┐
    │ Auto-Geradeaus?         │
    └──────┬──────────────────┘
           │ NEIN
           ▼
    ┌────────────────────────┐
    │ "Echte" Kreuzung       │
    │ Hole aktuelles Kommando│
    └──────┬─────────────────┘
           │
           ▼
    ┌────────────────────────┐
    │ Kommando verfügbar?    │
    └──────┬─────────────────┘
           │ JA
           ▼
    ┌────────────────────────┐
    │ Führe Kommando aus     │
    │ mark_command_executed()│
    │ temp_blocked_nodes.clear() ← WICHTIG!
    └────────────────────────┘
           │
           ▼
    [Fertig - Stepper: Pause]
    
    ┌────────────────────────┐
    │ Kommando verfügbar?    │
    └──────┬─────────────────┘
           │ NEIN
           ▼
    ┌────────────────────────┐
    │ Ausweichen:            │
    │ 1. straight da? → ja   │
    │ 2. left/right da?      │
    │ 3. Notfall: back       │
    │ temp_blocked_nodes.clear() ← WICHTIG!
    └────────────────────────┘
           │
           ▼
    [Fertig - Stepper: Pause]
```

---

## 🐛 Sackgassen-Problem & Lösung

### Problem: Endlosschleife

**Szenario:**
```
A ──straight──> B ──straight──> C (Sackgasse)
```

**Ohne Blockierung:**
1. An B: Kommando "straight" → fahre zu C
2. An C: Sackgasse! → zurück zu B
3. An B: Kommando "straight" → **fahre wieder zu C** ❌ (Loop!)

### Lösung: Temporäre Blockierung

**Mit Blockierung:**
1. An B: Kommando "straight" → fahre zu C
2. An C: Sackgasse! → zurück zu B, **blockiere C temporär**
3. An B: `get_available_directions_filtered()` → C ist blockiert!
   - `straight` → C (blockiert, also `None`)
   - `left` → D (verfügbar)
   - Kommando "straight" nicht möglich → Ausweichen: fahre `left` zu D
4. An D: `temp_blocked_nodes.clear()` → Blockierung aufgehoben

**Wichtig:**
- Blockierung nur für **einen Schritt**!
- `temp_blocked_nodes.clear()` nach jedem erfolgreichen Schritt
- **NICHT** nach Sackgasse clearen (erst beim nächsten Schritt)

---

## 🎮 Steuerung

### Continuous Mode (Modus 3):
```
[AUTO] LAEUFT
- Navigation läuft automatisch
- Pause alle 0.5 Sekunden (konfigurierbar)

Tasten:
- P: Pause / Wechsel zu Stepper
- I: Info
- Q: Beenden
```

### Stepper Mode (Modus 4):
```
[STEPPER] PAUSIERT
- Navigation pausiert nach jedem Schritt
- Wartet auf Benutzer-Input

Tasten:
- SPACE: Nächster Schritt
- C: Continuous Mode (Auto)
- I: Info
- Q: Beenden
```

---

## 📊 Statistiken

```python
stats = {
    'commands_executed': 0,     # Erfolgreich ausgeführte Kommandos
    'commands_pending': 0,      # Wie oft mussten wir warten?
    'auto_straight_count': 0,   # Auto-Geradeaus Schritte
    'dead_ends_found': 0,       # Sackgassen gefunden
    'fallback_moves': 0,        # Ausweichbewegungen
    'steps_total': 0            # Gesamtschritte
}
```

**Ausgabe:**
```
========================================
AUTO-NAVIGATION STATISTIK
========================================
Fortschritt: 2.45 / 10.0 km (24.5%)
Aktuelles Kommando: LEFT (Index: 0)

Ausgefuehrte Kommandos:  15
Wartende Kommandos:      3
Auto-Geradeaus Schritte: 8
Sackgassen gefunden:     2
Ausweichbewegungen:      3
Gesamtschritte:          28

Modus: AUTO (LAEUFT)
========================================
```

---

## 🎨 Visualisierung

### Kommandofolge (oben links)
```
┌─────────────────────────┐
│ Aktuell: LEFT           │
│ Naechste: right, right, │
│           left, right   │
└─────────────────────────┘
```

### Sackgassen-Markierung
```
● Grün (klein)  = Besuchte Kreuzungen
✗ Rot (groß)    = Sackgassen
● Rot (groß)    = Aktuelle Position
→ Gelb          = Blickrichtung
```

### Zoom-Inset
```
┌────────────────────────┐
│ Zoom: Aktuelle Kreuzung│
│                        │
│  ┌──────────┐          │
│  │ GERADEAUS│          │
│  └──────────┘          │
│       ●                │
│    ← / →               │
│   LINKS RECHTS         │
└────────────────────────┘
```

---

## 🔧 Konfiguration

### In `config.py`:
```python
# Verzögerung zwischen Schritten (Sekunden)
AUTO_STEP_DELAY = 0.5

# Sackgassen markieren?
MARK_DEAD_ENDS = True

# Farbe für Sackgassen
COLOR_DEAD_END = "#FF0000"
```

---

## 💡 Intelligentes Kommando-Handling

### Beispiel-Durchlauf

**Kommandofolge:** `['left', 'right', 'right']`

```
Schritt 1: An Kreuzung A
├─ Verfügbar: straight, left, right
├─ Kommando: left (Index 0)
├─ left verfügbar? JA
└─ Fahre LEFT → Kommando ausgeführt ✓
   Nächstes: right (Index 1)

Schritt 2: An Kreuzung B
├─ Verfügbar: straight, right
├─ Kommando: right (Index 1)
├─ right verfügbar? JA
└─ Fahre RIGHT → Kommando ausgeführt ✓
   Nächstes: right (Index 2)

Schritt 3: An Kreuzung C
├─ Verfügbar: straight
├─ Kommando: right (Index 2)
├─ right verfügbar? NEIN
├─ Ausweichen: straight verfügbar? JA
└─ Fahre STRAIGHT → Kommando NICHT ausgeführt ✗
   Bleibt: right (Index 2)

Schritt 4: An Kreuzung D
├─ Verfügbar: straight, right
├─ Kommando: right (Index 2)
├─ right verfügbar? JA
└─ Fahre RIGHT → Kommando ausgeführt ✓
   Nächstes: left (Index 0, zirkulär!)
```

---

## ✅ Vorteile des Systems

1. **Robust**: Funktioniert auch wenn Kommandos nicht ausführbar
2. **Intelligent**: Bevorzugt geradeaus als Ausweichoption
3. **Sicher**: Verhindert Sackgassen-Loops
4. **Flexibel**: Stepper oder Continuous Mode
5. **Transparent**: Detaillierte Statistiken und Debug-Ausgaben

---

## 🚀 Verwendung

### Modus 3: Auto-Navigation (Continuous)
```bash
python src/main.py
# Wähle: 3
# Kommandos: left,right,right,left
# Max. km: 10
```

### Modus 4: Auto-Navigation (Stepper)
```bash
python src/main.py
# Wähle: 4
# Kommandos: left,right,right,left
# Max. km: 10
# Drücke SPACE für jeden Schritt
```

---

## 📝 Zusammenfassung

Phase 3 & 4 implementieren intelligente automatische Navigation mit:
- ✅ Zirkuläre Kommandofolgen
- ✅ Auto-Geradeaus bei geraden Strecken
- ✅ Sackgassenerkennung mit Historie-Bereinigung
- ✅ Temporäre Knoten-Blockierung (verhindert Loops)
- ✅ Intelligentes Ausweichen
- ✅ Stepper-Modus für Debugging
- ✅ Umfassende Statistiken

Die Navigation ist robust und funktioniert auch bei komplexen Straßennetzen! 🎯

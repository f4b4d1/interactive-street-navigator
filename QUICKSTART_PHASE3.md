# 🚀 Quick Start: Phase 3 & 4 - Auto-Navigation

## Schnellstart

```bash
python src/main.py
```

Wähle Modus **3** (Continuous) oder **4** (Stepper)

---

## Beispiel-Session

### Modus 3: Continuous (Automatisch)

```
============================================================
INTERAKTIVE STRASSENKARTEN-NAVIGATION
============================================================
Stadt: Solingen, Germany
Netzwerk-Typ: drive
============================================================

Schritt 1/3: Kartendaten laden...
------------------------------------------------------------
 Lade Karte für: Solingen, Germany
 Pruefe lokalen Cache (data)...
OK: Karte aus Cache geladen!

------------------------------------------------------------

Schritt 2/3: Modus waehlen...
------------------------------------------------------------
Welchen Modus möchtest du starten?
  [1] Statische Karte anzeigen (Phase 1)
  [2] Interaktive Navigation (Phase 2)
  [3] Auto-Navigation - Continuous (Phase 3)
  [4] Auto-Navigation - Stepper (Phase 3 Debug)
------------------------------------------------------------
Deine Wahl (1-4): 3

Schritt 3/3: Auto-Navigation wird konfiguriert (AUTO (kontinuierlich))...
------------------------------------------------------------

Kommandofolge eingeben:
  Moeglich: left, right, straight
  Beispiel: left,right,right,left
  Die Folge wird zirkulaer wiederholt

Kommandos (mit Komma getrennt): left,right,right,left

Maximale Distanz:
  Die Navigation stoppt, wenn diese Distanz erreicht ist
  Beispiel: 5 (fuer 5 km)

Stopp nach (km): 10

============================================================
KONFIGURATION
============================================================
Kommandos: left, right, right, left (zirkulaer)
Max. Distanz: 10.0 km
Modus: AUTO (kontinuierlich)
============================================================

Initialisiere Navigator...
Startposition: Knoten 123456789
   GPS: 51.165070, 7.067300

Verfuegbare Richtungen am Start:
   Straight  : -> Knoten 234567890
   Left      : -> Knoten 345678901
   Right     : -> Knoten 456789012
------------------------------------------------------------

Initialisiere AutoNavigator...

AutoNavigator initialisiert:
   Kommandos: left, right, right, left (zirkulaer)
   Max. Distanz: 10.0 km
   Modus: AUTO

============================================================
AUTO-NAVIGATION GESTARTET
============================================================
Steuerung:
  SPACE : Naechster Schritt (Stepper-Modus)
  C     : Continuous Mode (automatisch)
  P     : Pause / Stepper Mode
  I     : Informationen anzeigen
  Q     : Beenden
============================================================

[Karte öffnet sich - Navigation läuft automatisch]
```

### Während der Fahrt (Taste I drücken):

```
============================================================
AUTO-NAVIGATION STATISTIK
============================================================
Fortschritt: 2.34 / 10.0 km (23.4%)
Aktuelles Kommando: RIGHT (Index: 1)

Ausgefuehrte Kommandos:  15
Wartende Kommandos:      3
Auto-Geradeaus Schritte: 8
Sackgassen gefunden:     2
Ausweichbewegungen:      1
Gesamtschritte:          27

Modus: AUTO (LAEUFT)
============================================================
```

### Nach Abschluss:

```
Max. Distanz erreicht! Navigation beendet.

============================================================
NAVIGATION ABGESCHLOSSEN!
============================================================
Fortschritt: 10.02 / 10.0 km (100.2%)
Aktuelles Kommando: LEFT (Index: 0)

Ausgefuehrte Kommandos:  68
Wartende Kommandos:      12
Auto-Geradeaus Schritte: 45
Sackgassen gefunden:     5
Ausweichbewegungen:      8
Gesamtschritte:          133

Modus: AUTO (LAEUFT)
============================================================
```

---

## Beispiel: Stepper-Modus (Debug)

### Eingabe
```
Deine Wahl (1-4): 4
Kommandos (mit Komma getrennt): left,right
Stopp nach (km): 2
```

### Navigation

**Schritt 1:**
```
Schritt 1: Aktuelles Kommando = left
   Verfuegbare Richtungen: straight, left, right
   Fuehre Kommando aus: left

Bewegung: left
   Von: 123456789
   Nach: 987654321
   Distanz: 45.2 m
   Neue Richtung: 85.3°
   Gesamt gefahren: 45.2 m

[STEPPER] PAUSIERT - Druecke SPACE
```

**[SPACE drücken]**

**Schritt 2:**
```
Schritt 2: Aktuelles Kommando = right
   Verfuegbare Richtungen: straight
   Kommando 'right' nicht verfuegbar, weiche aus
   Ausweichen: straight
   Auto-Geradeaus (keine echte Kreuzung)

[STEPPER] PAUSIERT - Druecke SPACE
```

**[SPACE drücken]**

**Schritt 3:**
```
Schritt 3: Aktuelles Kommando = right
   Verfuegbare Richtungen: straight, right

Analysiere Kreuzung 567890123
   Mögliche Ausfahrten: 2
   → Knoten 678901234: 92.1° (relativ: 6.8°)
   → Knoten 789012345: 135.5° (relativ: 50.2°)

   Fuehre Kommando aus: right

[STEPPER] PAUSIERT - Druecke SPACE
```

---

## Kommandofolgen-Beispiele

### Einfach
```
left,right,right
→ Links, dann zweimal rechts, dann wieder links, usw.
```

### Komplex
```
straight,left,straight,straight,right
→ Komplexes Muster mit mehr geradeaus
```

### Nur eine Richtung
```
left,left,left,left
→ Versucht immer links abzubiegen
```

---

## Tipps

### 1. Gute Kommandofolgen
- ✅ `left,right,right,left` - Ausgewogen
- ✅ `straight,left,right` - Mit geradeaus
- ❌ `back` - NICHT verwenden (automatisch bei Sackgasse)

### 2. Distanz wählen
- **Kurz (1-2 km)**: Für erste Tests
- **Mittel (5-10 km)**: Für richtige Exploration
- **Lang (20+ km)**: Für Langzeitstatistiken

### 3. Stepper vs. Continuous
- **Stepper (4)**: Zum Verstehen der Logik
- **Continuous (3)**: Für echte Navigation

### 4. Debug-Ausgaben
Setze in `config.py`:
```python
DEBUG_MODE = True
```
Dann siehst du jeden Schritt im Detail!

---

## Häufige Fragen

### Warum fährt das Auto nicht mein Kommando?
→ Kommando bleibt aktiv bis ausführbar. Schau auf die Statistik: `Wartende Kommandos`

### Was passiert in Sackgassen?
→ Automatisches Zurückfahren + Knoten wird aus Historie entfernt + temporär blockiert

### Warum fährt es manchmal geradeaus ohne Kommando?
→ "Auto-Geradeaus": Keine echte Kreuzung (nur straight + back verfügbar)

### Kann ich während der Fahrt pausieren?
→ Ja! Drücke **P** (wechselt zu Stepper-Modus)

### Kann ich die Geschwindigkeit ändern?
→ Ja! In `config.py`: `AUTO_STEP_DELAY = 0.5` (Sekunden)

---

## Visualisierung verstehen

### Kommandofolge-Box (oben links)
```
┌─────────────────────────────┐
│ Aktuell: LEFT               │
│ Naechste: right, right, left│
└─────────────────────────────┘
```

### Legende
- **● Grün (klein)**: Besuchte Kreuzungen
- **✗ Rot (groß)**: Sackgassen
- **● Rot (groß)**: Aktuelle Position
- **→ Gelb**: Blickrichtung

### Zoom-Inset
- **Grüne Linie**: Geradeaus
- **Blaue Linie**: Links
- **Orange Linie**: Rechts
- **Gestrichelt**: Straße geht außerhalb weiter

---

## Nächste Schritte

Probiere verschiedene Kommandofolgen und Städte!

```bash
# Ändere Stadt in config.py:
CITY_NAME = "Heidelberg, Germany"

# Starte neu:
python src/main.py
```

Viel Spaß! 🚗💨

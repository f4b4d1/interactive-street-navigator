"""
KONFIGURATIONSDATEI
===================
Hier werden alle Einstellungen zentral verwaltet.

WARUM EINE SEPARATE CONFIG-DATEI?
- Änderungen an Einstellungen erfordern keine Code-Änderungen
- Alle Einstellungen auf einen Blick
- Wird von allen anderen Modulen importiert
"""

from pathlib import Path

# Projekt-Hauptordner (unabhängig davon, von wo aus das Programm gestartet wird)
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# ============================================================================
# KARTENDATEN EINSTELLUNGEN
# ============================================================================

# Welche Stadt soll geladen werden?
# Format: "Stadtname, Land"
CITY_NAME = "Solingen, Germany"

# Alternative Städte zum Testen (auskommentiert):
# CITY_NAME = "Regensburg, Germany"      # Klein, schnell
# CITY_NAME = "Nürnberg, Germany"        # Mittelgroß
# CITY_NAME = "München, Germany"         # Groß, langsamer

# Welche Straßentypen sollen geladen werden?
# OpenStreetMap verwendet "network_type" um zu bestimmen, welche Straßen inkludiert werden
NETWORK_TYPE = "drive"  # Optionen: "drive" (Autostraßen), "walk" (alle inkl. Fußwege), "bike" (Fahrradwege)


# ============================================================================
# VISUALISIERUNG EINSTELLUNGEN
# ============================================================================

# Farben für die Karte (RGB als Hex-Code)
COLOR_NODES = "#FF0000"      # Rot für Kreuzungen/Knoten
COLOR_EDGES = "#0066CC"      # Blau für Straßen/Kanten
COLOR_BACKGROUND = "#F5F5F5" # Hellgrau für Hintergrund

# Größe des Visualisierungsfensters (in Zoll)
FIGURE_SIZE = (15, 15)  # (Breite, Höhe)

# Sollen Kreuzungen (Knoten) angezeigt werden?
SHOW_NODES = True

# Größe der Kreuzungspunkte
NODE_SIZE = 5  # In Pixeln

# Zoom-Inset anzeigen? (kleine gezoomte Ansicht in der Ecke)
SHOW_ZOOM_INSET = True


# ============================================================================
# 3D-ANSICHT IM BROWSER
# ============================================================================

# Ordner mit der Web-Oberfläche
WEB_FOLDER = str(PROJECT_ROOT / "web")

# Adresse des lokalen Servers (127.0.0.1 = nur von diesem Rechner erreichbar)
SERVER_HOST = "127.0.0.1"
SERVER_PORT = 8765

# Rand um die Stadt in Metern, für den noch Gelände geladen wird
TERRAIN_MARGIN_M = 1500

# Abstand der Höhenpunkte im Geländemodell in Metern
TERRAIN_CELL_M = 30


# ============================================================================
# DATEN SPEICHERUNG
# ============================================================================

# Ordner für heruntergeladene Kartendaten
DATA_FOLDER = str(PROJECT_ROOT / "data")

# Sollen Kartendaten lokal gespeichert werden?
# True = Beim nächsten Start schneller (kein erneuter Download)
# False = Immer frische Daten von OpenStreetMap
CACHE_DATA = True


# ============================================================================
# DEBUGGING
# ============================================================================

# Sollen ausführliche Debug-Informationen angezeigt werden?
DEBUG_MODE = False

# Sollen Statistiken über die Karte ausgegeben werden?
SHOW_STATISTICS = True

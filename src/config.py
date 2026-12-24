"""
CONFIGURATION FILE
==================
All settings are managed here in one place.

WHY A SEPARATE CONFIG FILE?
- Changing a setting does not require changing code
- All settings at a glance
- Imported by all other modules
"""

from pathlib import Path

# Project root folder (no matter where the program is started from)
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# ============================================================================
# MAP DATA SETTINGS
# ============================================================================

# Which city should be loaded?
# Format: "city name, country"
CITY_NAME = "Bamberg, Germany"

# Alternative cities to try (commented out):
# CITY_NAME = "Regensburg, Germany"      # medium-sized
# CITY_NAME = "Nürnberg, Germany"        # large, slower
# CITY_NAME = "München, Germany"         # very large, much slower

# Which street types should be loaded?
# OpenStreetMap uses "network_type" to decide which streets are included
NETWORK_TYPE = "drive"  # Options: "drive" (roads for cars), "walk" (everything incl. footpaths), "bike" (cycleways)


# ============================================================================
# VISUALISATION SETTINGS
# ============================================================================

# Map colours (RGB as hex codes)
COLOR_NODES = "#FF0000"      # red for junctions/nodes
COLOR_EDGES = "#0066CC"      # blue for streets/edges
COLOR_BACKGROUND = "#F5F5F5" # light grey for the background

# Size of the visualisation window (in inches)
FIGURE_SIZE = (15, 15)  # (width, height)

# Should junctions (nodes) be shown?
SHOW_NODES = True

# Size of the junction dots
NODE_SIZE = 5  # in pixels

# Show the zoom inset? (small magnified view in the corner)
SHOW_ZOOM_INSET = True


# ============================================================================
# 3D VIEW IN THE BROWSER
# ============================================================================

# Folder with the web interface
WEB_FOLDER = str(PROJECT_ROOT / "web")

# Address of the local server (127.0.0.1 = reachable from this computer only)
SERVER_HOST = "127.0.0.1"
SERVER_PORT = 8765

# Margin around the city in metres for which terrain is still loaded
TERRAIN_MARGIN_M = 1500

# Distance between the elevation points of the terrain model in metres
TERRAIN_CELL_M = 30


# ============================================================================
# DATA STORAGE
# ============================================================================

# Folder for downloaded map data
DATA_FOLDER = str(PROJECT_ROOT / "data")

# Should map data be stored locally?
# True = faster on the next start (no new download)
# False = always fresh data from OpenStreetMap
CACHE_DATA = True


# ============================================================================
# DEBUGGING
# ============================================================================

# Should detailed debug information be shown?
DEBUG_MODE = False

# Should statistics about the map be printed?
SHOW_STATISTICS = True

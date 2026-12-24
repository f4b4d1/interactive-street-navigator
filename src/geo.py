"""
GEO MODUL
=========
Kleine Geometrie-Helfer, die alle anderen Module benutzen.

WARUM METER STATT GRAD?
    Ein Längengrad ist in Solingen nur ca. 70 km breit, ein Breitengrad aber
    111 km. Rechnet man direkt mit GPS-Graden, sind alle Winkel verzerrt.
    Deshalb rechnen wir einmal in ein lokales Meter-System um:
        x = Meter nach Osten, y = Meter nach Norden (vom Kartenmittelpunkt aus)
"""

import math

import numpy as np

EARTH_RADIUS_M = 6_371_009


class Projection:
    """Rechnet GPS-Koordinaten in lokale Meter um (und zurück)."""

    def __init__(self, lat0, lon0):
        self.lat0 = lat0
        self.lon0 = lon0
        self._m_per_deg_lat = math.radians(1) * EARTH_RADIUS_M
        self._m_per_deg_lon = self._m_per_deg_lat * math.cos(math.radians(lat0))

    def to_xy(self, lon, lat):
        """Grad -> Meter. Funktioniert mit einzelnen Zahlen und mit numpy-Arrays."""
        return (lon - self.lon0) * self._m_per_deg_lon, (lat - self.lat0) * self._m_per_deg_lat

    def to_lonlat(self, x, y):
        """Meter -> Grad."""
        return x / self._m_per_deg_lon + self.lon0, y / self._m_per_deg_lat + self.lat0


def bearing(x1, y1, x2, y2):
    """Kompass-Richtung von Punkt 1 zu Punkt 2 (0° = Nord, 90° = Ost)."""
    return math.degrees(math.atan2(x2 - x1, y2 - y1)) % 360


def normalize_angle(angle):
    """
    Bringt einen Winkel in den Bereich -180° bis +180°.
    Negativ = links, positiv = rechts. Beispiel: 350° -> -10°
    """
    return (angle + 180) % 360 - 180


def point_along(coords, distance):
    """
    Punkt, der `distance` Meter nach dem Anfang einer Linie liegt.
    Ist die Linie kürzer, kommt ihr Endpunkt zurück.
    """
    for (x1, y1), (x2, y2) in zip(coords, coords[1:]):
        segment = math.hypot(x2 - x1, y2 - y1)
        if segment >= distance and segment > 0:
            t = distance / segment
            return x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
        distance -= segment
    return tuple(coords[-1])


def line_length(coords):
    """Länge einer Linie in Metern."""
    points = np.asarray(coords, dtype=float)
    return float(np.hypot(*np.diff(points, axis=0).T).sum())

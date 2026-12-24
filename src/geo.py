"""
GEO MODULE
==========
Small geometry helpers used by all other modules.

WHY METRES INSTEAD OF DEGREES?
    In Bamberg one degree of longitude is only about 72 km wide, while one
    degree of latitude is 111 km. Calculating directly in GPS degrees distorts
    every angle. That is why we convert once into a local metric system:
        x = metres to the east, y = metres to the north (from the map centre)
"""

import math

import numpy as np

EARTH_RADIUS_M = 6_371_009


class Projection:
    """Converts GPS coordinates to local metres (and back)."""

    def __init__(self, lat0, lon0):
        self.lat0 = lat0
        self.lon0 = lon0
        self._m_per_deg_lat = math.radians(1) * EARTH_RADIUS_M
        self._m_per_deg_lon = self._m_per_deg_lat * math.cos(math.radians(lat0))

    def to_xy(self, lon, lat):
        """Degrees -> metres. Works with single numbers and with numpy arrays."""
        return (lon - self.lon0) * self._m_per_deg_lon, (lat - self.lat0) * self._m_per_deg_lat

    def to_lonlat(self, x, y):
        """Metres -> degrees."""
        return x / self._m_per_deg_lon + self.lon0, y / self._m_per_deg_lat + self.lat0


def bearing(x1, y1, x2, y2):
    """Compass direction from point 1 to point 2 (0° = north, 90° = east)."""
    return math.degrees(math.atan2(x2 - x1, y2 - y1)) % 360


def normalize_angle(angle):
    """
    Brings an angle into the range -180° to +180°.
    Negative = left, positive = right. Example: 350° -> -10°
    """
    return (angle + 180) % 360 - 180


def point_along(coords, distance):
    """
    Point that lies `distance` metres after the start of a line.
    If the line is shorter, its end point is returned.
    """
    for (x1, y1), (x2, y2) in zip(coords, coords[1:]):
        segment = math.hypot(x2 - x1, y2 - y1)
        if segment >= distance and segment > 0:
            t = distance / segment
            return x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
        distance -= segment
    return tuple(coords[-1])


def line_length(coords):
    """Length of a line in metres."""
    points = np.asarray(coords, dtype=float)
    return float(np.hypot(*np.diff(points, axis=0).T).sum())

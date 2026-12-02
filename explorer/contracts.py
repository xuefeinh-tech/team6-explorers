"""Shared data types used by every module.

All four parts exchange data through these types, so nobody has to
know how another part works internally. See docs/INTERFACES.md.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# Columns every attractions DataFrame must have (Part 1 produces it).
ATTRACTION_COLUMNS = [
    "name",       # str   e.g. "Yale University Art Gallery"
    "category",   # str   one of CATEGORIES
    "rating",     # float 0-5
    "lat",        # float latitude
    "lon",        # float longitude
    "visit_min",  # int   suggested minutes to spend there
]

CATEGORIES = ["art", "history", "nature", "food", "science", "entertainment"]

# Average travel speeds in metres per minute.
SPEED_M_PER_MIN = {"walk": 80.0, "bike": 250.0, "drive": 500.0}


@dataclass
class Leg:
    """Travel between two consecutive stops."""
    from_name: str
    to_name: str
    distance_m: float
    travel_min: float
    coords: list[tuple[float, float]]  # (lat, lon) points to draw on the map


@dataclass
class Stop:
    name: str
    category: str
    rating: float
    lat: float
    lon: float
    visit_min: int
    arrive_min: float = 0.0  # minutes after the trip starts
    depart_min: float = 0.0


@dataclass
class Itinerary:
    start_name: str
    start_lat: float
    start_lon: float
    stops: list[Stop] = field(default_factory=list)
    legs: list[Leg] = field(default_factory=list)
    total_min: float = 0.0
    total_distance_m: float = 0.0
    routing_stats: dict = field(default_factory=dict)  # e.g. nodes visited, runtime
    notes: list[str] = field(default_factory=list)     # warnings shown in the UI

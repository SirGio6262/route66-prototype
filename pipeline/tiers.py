"""Tier selection and story scheduling: the reference logic the iOS app will port.

Rules from the spec (thresholds are first guesses, tuned in the road test):
  Drive-By  while moving at normal speed.
  Context   when stopped or slow, or when passenger mode was switched on before the drive.
  Archive   when parked (stationary for PARKED_AFTER_S) or walking; shown on screen.
"""
from dataclasses import dataclass, field
import math

SLOW_MS = 4.5          # ~10 mph: below this counts as slow / stopped in traffic
PARKED_AFTER_S = 180   # stationary this long counts as parked
LOOKAHEAD_M = 1200     # consider places up to this far ahead
MAX_SIDE_ANGLE = 70    # degrees off the heading a place may be and still count as "ahead"

DRIVE_BY, CONTEXT, ARCHIVE = "drive_by", "context", "archive"

@dataclass
class Motion:
    speed_ms: float
    stationary_s: float = 0.0
    walking: bool = False
    passenger_mode: bool = False

def choose_tier(m: Motion) -> str:
    if m.walking or m.stationary_s >= PARKED_AFTER_S:
        return ARCHIVE
    if m.passenger_mode or m.speed_ms < SLOW_MS:
        return CONTEXT
    return DRIVE_BY

def _bearing_and_distance(lat1, lon1, lat2, lon2):
    k = 111_320.0
    dx = (lon2 - lon1) * k * math.cos(math.radians(lat1))
    dy = (lat2 - lat1) * k
    return (math.degrees(math.atan2(dx, dy)) + 360) % 360, math.hypot(dx, dy)

@dataclass
class Scheduler:
    """Picks the next place to narrate; remembers what played and what was missed."""
    played: set = field(default_factory=set)
    missed: list = field(default_factory=list)   # the "on this drive" list

    def next_place(self, lat, lon, heading_deg, places):
        best = None
        for p in places:
            if p["id"] in self.played:
                continue
            brg, dist = _bearing_and_distance(lat, lon, p["lat"], p["lon"])
            off = abs((brg - heading_deg + 180) % 360 - 180)
            if dist <= LOOKAHEAD_M and off <= MAX_SIDE_ANGLE and (best is None or dist < best[1]):
                best = (p, dist)
        return best[0] if best else None

    def mark_played(self, place):
        self.played.add(place["id"])

    def mark_missed(self, place):
        if place["id"] not in self.played and place not in self.missed:
            self.missed.append(place)

def script_for(place, tier):
    """Return the approved script for a tier, or None. Never falls back to an unreviewed tier."""
    s = place.get("scripts", {}).get(tier)
    if not s or s.get("status") != "approved":
        return None
    return s

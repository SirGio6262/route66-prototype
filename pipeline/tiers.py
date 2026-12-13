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
# Route-based scheduling (used when the route is known, as on a planned drive):
MAX_OFFSET_M = 6000    # places up to this far from the route line are still announced, marked as "off the road"
BEHIND_M = 150         # a place this far behind the car's position along the route counts as passed
MIN_GAP_S = 20         # silence between two stories, so dense downtowns do not play back to back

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

def _route_priority(p, along_m):
    """Higher sorts first: visible from the road, then a written (cited) story over a catalog stub, then nearest ahead."""
    near = p.get("off", 0) <= LOOKAHEAD_M
    return (near, p.get("quality", 0), -(p["along"] - along_m))


@dataclass
class RouteScheduler:
    """Picks the next place by position along a known route instead of straight-line distance.

    Why: 64 of 250 Oklahoma places sit more than LOOKAHEAD_M from the route line, so the cone test in
    Scheduler never fires for them. Here every place within MAX_OFFSET_M is announced when the car reaches
    the point of the route closest to it. Places need "along" (m along the route) and "off" (m from it).
    Spacing: no new story until MIN_GAP_S after the last one ended; among several candidates the one with
    the highest _route_priority plays, the rest are left for later and land in `missed` once passed.
    """
    played: set = field(default_factory=set)
    missed: list = field(default_factory=list)
    last_end_s: float = float("-inf")

    def candidates(self, along_m, places):
        return [p for p in places if p["id"] not in self.played and p.get("off", 0) <= MAX_OFFSET_M
                and -BEHIND_M <= p["along"] - along_m <= LOOKAHEAD_M]

    def next_place(self, along_m, now_s, places):
        if now_s - self.last_end_s < MIN_GAP_S:
            return None
        c = self.candidates(along_m, places)
        return max(c, key=lambda p: _route_priority(p, along_m)) if c else None

    def mark_played(self, place):
        self.played.add(place["id"])

    def story_ended(self, now_s):
        self.last_end_s = now_s

    def sweep_missed(self, along_m, places):
        """Call each tick: unplayed places now behind the car go to the 'on this drive' list."""
        for p in places:
            if (p["id"] not in self.played and p.get("off", 0) <= MAX_OFFSET_M
                    and p["along"] - along_m < -BEHIND_M and p not in self.missed):
                self.missed.append(p)


def script_for(place, tier):
    """Return the approved script for a tier, or None. Never falls back to an unreviewed tier."""
    s = place.get("scripts", {}).get(tier)
    if not s or s.get("status") != "approved":
        return None
    return s

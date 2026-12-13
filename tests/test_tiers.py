import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "pipeline"))
from tiers import Motion, choose_tier, Scheduler, script_for, DRIVE_BY, CONTEXT, ARCHIVE

def test_highway_speed_is_drive_by():
    assert choose_tier(Motion(speed_ms=29)) == DRIVE_BY

def test_slow_traffic_is_context():
    assert choose_tier(Motion(speed_ms=2)) == CONTEXT

def test_passenger_mode_gets_context_even_at_speed():
    assert choose_tier(Motion(speed_ms=29, passenger_mode=True)) == CONTEXT

def test_parked_and_walking_are_archive():
    assert choose_tier(Motion(speed_ms=0, stationary_s=300)) == ARCHIVE
    assert choose_tier(Motion(speed_ms=1.3, walking=True)) == ARCHIVE

def test_short_red_light_is_not_archive():
    assert choose_tier(Motion(speed_ms=0, stationary_s=40)) == CONTEXT

PLACES = [
    {"id": "ahead", "lat": 35.005, "lon": -97.0},    # ~550 m north
    {"id": "behind", "lat": 34.995, "lon": -97.0},   # ~550 m south
    {"id": "far", "lat": 35.05, "lon": -97.0},       # ~5.5 km north
]

def test_scheduler_picks_place_ahead_not_behind():
    s = Scheduler()
    assert s.next_place(35.0, -97.0, 0, PLACES)["id"] == "ahead"
    assert s.next_place(35.0, -97.0, 180, PLACES)["id"] == "behind"

def test_scheduler_skips_played_and_far():
    s = Scheduler()
    s.mark_played(PLACES[0])
    assert s.next_place(35.0, -97.0, 0, PLACES) is None

def test_missed_places_queue_once():
    s = Scheduler()
    s.mark_missed(PLACES[1]); s.mark_missed(PLACES[1])
    assert [p["id"] for p in s.missed] == ["behind"]

def test_unreviewed_script_never_plays():
    place = {"scripts": {"drive_by": {"text": "x", "claims": [], "status": "auto_checked"}}}
    assert script_for(place, DRIVE_BY) is None
    place["scripts"]["drive_by"]["status"] = "approved"
    assert script_for(place, DRIVE_BY)["text"] == "x"

# --- route-based scheduling (fixes unannounced far places and back-to-back stories) ---
from tiers import RouteScheduler, MIN_GAP_S, LOOKAHEAD_M, BEHIND_M

ROUTE_PLACES = [
    {"id": "far", "along": 1000, "off": 1800, "quality": 2},    # >1.2 km off the road: Scheduler never announced these
    {"id": "stub", "along": 900, "off": 50, "quality": 1},
    {"id": "written", "along": 1100, "off": 80, "quality": 2},
]

def test_far_place_is_announced_on_route():
    s = RouteScheduler()
    assert s.next_place(500, 0, [ROUTE_PLACES[0]])["id"] == "far"

def test_visible_written_story_wins_over_stub_and_far():
    s = RouteScheduler()
    assert s.next_place(500, 0, ROUTE_PLACES)["id"] == "written"

def test_gap_between_stories():
    s = RouteScheduler()
    p = s.next_place(500, 0, ROUTE_PLACES); s.mark_played(p); s.story_ended(30)
    assert s.next_place(500, 30 + MIN_GAP_S - 1, ROUTE_PLACES) is None
    assert s.next_place(500, 30 + MIN_GAP_S, ROUTE_PLACES)["id"] == "stub"

def test_not_yet_in_lookahead_and_passed_places():
    s = RouteScheduler()
    assert s.next_place(1100 - LOOKAHEAD_M - 1, 0, [ROUTE_PLACES[2]]) is None
    s.sweep_missed(1100 + BEHIND_M + 1, ROUTE_PLACES)
    assert {p["id"] for p in s.missed} == {"far", "stub", "written"}

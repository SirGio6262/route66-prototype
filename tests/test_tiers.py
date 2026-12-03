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

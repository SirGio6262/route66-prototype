"""Checks on the committed alignment file (data/route66_ok_alignments.geojson). No network needed."""
import json, math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GJ = json.loads((ROOT / 'data' / 'route66_ok_alignments.geojson').read_text())
FEATS = {f['id']: f for f in GJ['features']}
MAIN = FEATS['ok-main']
K = 111320.0


def dist(a, b):
    kx = K * math.cos(math.radians((a[1] + b[1]) / 2))
    return math.hypot((a[0] - b[0]) * kx, (a[1] - b[1]) * K)


def dist_to_line(p, line):
    kx = K * math.cos(math.radians(p[1])); best = 1e18
    for a, b in zip(line, line[1:]):
        px, py = (p[0] - a[0]) * kx, (p[1] - a[1]) * K
        vx, vy = (b[0] - a[0]) * kx, (b[1] - a[1]) * K
        L = vx * vx + vy * vy
        t = 0 if L == 0 else max(0, min(1, (px * vx + py * vy) / L))
        best = min(best, math.hypot(px - t * vx, py - t * vy))
    return best


def test_main_runs_kansas_to_texas_on_roads():
    c = MAIN['geometry']['coordinates']
    assert abs(c[0][1] - 37.0) < 0.01 and abs(c[-1][0] + 100.0) < 0.01
    assert 600 < MAIN['properties']['length_km'] < 640
    km = MAIN['properties']['geometry_km']
    assert km['tiger'] / MAIN['properties']['length_km'] > 0.9      # at least 90% on TIGER road centerlines


def test_every_source_is_declared_with_a_license():
    srcs = GJ['metadata']['sources']
    for f in GJ['features']:
        for s in f['properties']['sources']:
            assert s in srcs and srcs[s]['license']


def test_bypassed_alignments_are_dated_and_join_the_main_line():
    alts = [f for f in GJ['features'] if f['properties']['kind'] == 'bypassed']
    assert len(alts) >= 5
    for f in alts:
        p = f['properties']
        assert 1926 <= p['from_year'] < p['to_year'] <= 1985
        assert p['join_gap_m'] <= 100
        assert p['main_from_km'] < p['main_to_km']


def test_tulsa_lines():
    greenwood = (-95.9863, 36.1597)                 # Greenwood Ave at Archer St
    main_d = dist_to_line(greenwood, MAIN['geometry']['coordinates'])
    early_d = dist_to_line(greenwood, FEATS['ok-1926-tulsa-admiral']['geometry']['coordinates'])
    assert 1200 < main_d < 1600        # 1932-1959 line on 11th St: Route 66 never ran through Greenwood
    assert early_d < 700               # 1926-1932 line on 2nd St and Admiral Place
    eleventh_at_lewis = (-95.9577, 36.1479)
    assert dist_to_line(eleventh_at_lewis, MAIN['geometry']['coordinates']) < 30


def test_main_avoids_interstate_through_oklahoma_city():
    # 1933-1954 city route: 23rd St between May Ave and Lincoln Blvd
    for p in [(-97.5657, 35.5020), (-97.5400, 35.4932), (-97.5100, 35.4931)]:
        assert dist_to_line(p, MAIN['geometry']['coordinates']) < 40

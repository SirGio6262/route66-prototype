"""Build Route 66 alignments for Oklahoma on real road geometry.

Sources (all usable commercially):
  * NPS Route 66 Corridor Preservation Program corridor line (ArcGIS, U.S. government work, public domain).
    It holds the known alignments as ~285 undated line pieces in Oklahoma. Used to pick WHICH road each alignment follows.
  * U.S. Census TIGER/Line 2025 all-roads shapefiles (public domain). Used for the geometry itself, so the line sits
    on the road centerline. Where no TIGER road matches (abandoned roadbed, removed bridges) the NPS line is kept.
Years, names and streets for each alignment come from geo/alignments_ok.json, which cites a source per alignment.

Usage: python3 geo/build_alignments.py            (downloads inputs to geo/cache/, writes data/route66_ok_alignments.geojson)
"""
import heapq, json, math, sys, urllib.request, zipfile
from pathlib import Path

import shapefile                                  # pyshp
from shapely.geometry import LineString, Point
from shapely.strtree import STRtree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CACHE = HERE / 'cache'
NPS_URL = ('https://services1.arcgis.com/fBc8EJBxQRMcHlei/ArcGIS/rest/services/ROSI_Generalized_Route_66_Corridor/'
           'FeatureServer/0/query?where=1%3D1&outFields=*&geometry=-100.1,33.6,-94.4,37.1&geometryType=esriGeometryEnvelope'
           '&inSR=4326&outSR=4326&f=json')
TIGER_URL = 'https://www2.census.gov/geo/tiger/TIGER2025/ROADS/tl_2025_{fips}_roads.zip'
# counties US 66 and its old alignments cross, Kansas line to Texas line
COUNTIES = ['40115', '40035', '40131', '40143', '40037', '40081', '40109', '40083', '40017', '40011', '40015',
            '40039', '40149', '40009']
INTERSTATE_MTFCC = 'S1100'           # TIGER "primary road" (interstates, expressways, turnpikes)

# local equirectangular metres; error < 0.5% across Oklahoma, enough for matching at tens of metres
LAT0 = 35.8
KY = 111320.0
KX = KY * math.cos(math.radians(LAT0))
def to_m(p): return ((p[0] + 97.0) * KX, (p[1] - LAT0) * KY)
def to_ll(x, y): return (round(x / KX - 97.0, 6), round(y / KY + LAT0, 6))


def fetch(url, path):
    if not path.exists():
        CACHE.mkdir(exist_ok=True)
        req = urllib.request.Request(url, headers={'User-Agent': 'route66-prototype build script'})
        with urllib.request.urlopen(req, timeout=300) as r:
            path.write_bytes(r.read())
    return path


def load_nps():
    d = json.loads(fetch(NPS_URL, CACHE / 'nps_corridor.json').read_text())
    paths = [p for f in d['features'] for p in f['geometry']['paths']]
    return [[to_m(q) for q in p] for p in paths if any(-100.0 < x < -94.4 and 33.6 < y < 37.0 for x, y in p)]


def load_tiger():
    roads = []
    for c in COUNTIES:
        z = fetch(TIGER_URL.format(fips=c), CACHE / f'tl_2025_{c}_roads.zip')
        d = CACHE / z.stem
        if not d.exists():
            zipfile.ZipFile(z).extractall(d)
        r = shapefile.Reader(str(d / f'{z.stem}.shp'))
        for sr in r.iterShapeRecords():
            rec = sr.record.as_dict()
            pts = [to_m(p) for p in sr.shape.points]
            if len(pts) > 1:
                roads.append({'name': rec['FULLNAME'] or '', 'mtfcc': rec['MTFCC'], 'pts': pts})
    return roads


class Graph:
    """Undirected graph on vertices keyed by coordinates rounded to 0.5 m."""
    def __init__(self):
        self.key, self.xy, self.adj = {}, [], {}

    def node(self, p):
        k = (round(p[0] * 2), round(p[1] * 2))
        if k not in self.key:
            self.key[k] = len(self.xy); self.xy.append(p)
        return self.key[k]

    def edge(self, a, b, w, tag):
        if a == b: return
        self.adj.setdefault(a, []).append((b, w, tag)); self.adj.setdefault(b, []).append((a, w, tag))

    def add_line(self, pts, weight_fn, tag):
        ids = [self.node(p) for p in pts]
        for a, b in zip(ids, ids[1:]):
            self.edge(a, b, weight_fn(self.xy[a], self.xy[b]), tag)
        return ids

    def nearest(self, p, among=None):
        cand = among if among is not None else range(len(self.xy))
        return min(cand, key=lambda i: math.dist(self.xy[i], p))

    def shortest(self, s, t):
        D, prev, pq = {s: 0.0}, {}, [(0.0, s)]
        while pq:
            c, u = heapq.heappop(pq)
            if u == t: break
            if c > D[u]: continue
            for v, w, tag in self.adj.get(u, []):
                if c + w < D.get(v, 1e18):
                    D[v] = c + w; prev[v] = (u, tag); heapq.heappush(pq, (c + w, v))
        if t not in D: return None
        path, tags = [t], []
        while path[-1] != s:
            u, tag = prev[path[-1]]; path.append(u); tags.append(tag)
        return path[::-1], tags[::-1]


def interstate_index(roads):
    lines = [LineString(r['pts']) for r in roads if r['mtfcc'] == INTERSTATE_MTFCC]
    return STRtree(lines), lines


def near_interstate(tree, lines, p, tol=30.0):
    pt = Point(p)
    return any(lines[i].distance(pt) <= tol for i in tree.query(pt.buffer(tol)))


def nps_graph(nps, tree, lines, gap=150.0, interstate_factor=6.0):
    """Graph on the NPS corridor pieces. Edges on top of an interstate cost interstate_factor x their length,
    so the old two-lane road wins wherever the corridor still has it. Piece ends are joined to any vertex
    within `gap` m (the dissolved corridor has small breaks at junctions)."""
    g = Graph()
    def w(a, b):
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        return math.dist(a, b) * (interstate_factor if near_interstate(tree, lines, mid) else 1.0)
    ends = []
    for p in nps:
        ids = g.add_line(p, w, 'nps')
        ends += [ids[0], ids[-1]]
    cell = {}
    for i, p in enumerate(g.xy):
        cell.setdefault((int(p[0] // gap), int(p[1] // gap)), []).append(i)
    for e in set(ends):
        x, y = g.xy[e]
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for j in cell.get((int(x // gap) + dx, int(y // gap) + dy), []):
                    d = math.dist(g.xy[e], g.xy[j])
                    if j != e and d <= gap:
                        g.edge(e, j, d * 3 + 5, 'gap')
    return g


def nps_route(g, waypoints_ll):
    """Shortest path on the corridor graph through the given (lon, lat) waypoints, in order."""
    ids = [g.nearest(to_m(w)) for w in waypoints_ll]
    out = [ids[0]]
    for a, b in zip(ids, ids[1:]):
        r = g.shortest(a, b)
        if r is None: raise SystemExit(f'no corridor path between {to_ll(*g.xy[a])} and {to_ll(*g.xy[b])}')
        out += r[0][1:]
    clean = []                                   # drop immediate back-and-forth (a, b, a)
    for i in out:
        if len(clean) >= 2 and clean[-2] == i: clean.pop(); continue
        clean.append(i)
    return [g.xy[i] for i in clean]


def conflate(line_m, roads, corridor=60.0, tol=15.0, nps_cost=4.0, interstate_factor=4.0, names=()):
    """Move a corridor polyline onto TIGER road centerlines.

    Shortest path over TIGER segments lying within `corridor` m of the line; a segment costs
    length * (1 + (offset/tol)^2), x interstate_factor on interstates, x0.7 if its name is in `names`.
    The corridor line itself is in the graph at nps_cost x length, joined to TIGER vertices within 25 m,
    so stretches with no road left (removed bridges, abandoned roadbed) keep the NPS geometry.
    Returns [(x, y)], [tag per edge] with tags 'tiger' / 'nps' / 'join'."""
    from shapely.prepared import prep
    L = LineString(line_m)
    zone = prep(L.buffer(corridor))
    g = Graph()
    tnodes = set()
    for r in roads:
        pts = r['pts']
        for a, b in zip(pts, pts[1:]):
            mid = Point((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if not zone.contains(mid): continue
            d = L.distance(mid)
            f = (1 + (d / tol) ** 2) * (interstate_factor if r['mtfcc'] == INTERSTATE_MTFCC else 1.0)
            if r['name'] in names: f *= 0.7
            ia, ib = g.node(a), g.node(b)
            g.edge(ia, ib, math.dist(a, b) * f, 'tiger'); tnodes |= {ia, ib}
    # corridor line, densified to <= 50 m so joins can happen anywhere along it
    dense = [line_m[0]]
    for a, b in zip(line_m, line_m[1:]):
        n = max(1, int(math.dist(a, b) // 50))
        dense += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(1, n + 1)]
    nids = g.add_line(dense, lambda a, b: math.dist(a, b) * nps_cost, 'nps')
    tlist = list(tnodes)
    if tlist:
        tree = STRtree([Point(g.xy[i]) for i in tlist])
        for i in nids:
            for j in tree.query(Point(g.xy[i]).buffer(25)):
                t = tlist[j]
                g.edge(i, t, math.dist(g.xy[i], g.xy[t]) * nps_cost + 1, 'join')
    r = g.shortest(nids[0], nids[-1])
    path, tags = r
    return [g.xy[i] for i in path], tags


def intersection(roads, a, b, hint_ll, radius=3000.0):
    """Vertex where a road named `a` meets a road named `b`, nearest to hint (lon, lat)."""
    h = to_m(hint_ll)
    def verts(name):
        return {(round(p[0], 1), round(p[1], 1)) for r in roads if r['name'] == name
                for p in r['pts'] if math.dist(p, h) < radius}
    common = verts(a) & verts(b)
    if not common:
        raise SystemExit(f'no intersection of {a!r} and {b!r} within {radius} m of {hint_ll}')
    return min(common, key=lambda p: math.dist(p, h))


def street_route(roads, alt):
    """Route on TIGER roads through street intersections; roads named in alt['prefer'] cost half."""
    turns = []
    for t in alt['turns']:
        a_names, b_names = t['streets']
        p = None
        for a in a_names:
            for b in b_names:
                try:
                    q = intersection(roads, a, b, t['hint'], radius=800)
                except SystemExit:
                    continue
                if p is None or math.dist(q, to_m(t['hint'])) < math.dist(p, to_m(t['hint'])): p = q
        if p is None: raise SystemExit(f"{alt['id']}: no intersection for {t['streets']} near {t['hint']}")
        turns.append(p)
    xs = [p[0] for p in turns]; ys = [p[1] for p in turns]
    box = (min(xs) - 2000, max(xs) + 2000, min(ys) - 2000, max(ys) + 2000)
    prefer = set(alt.get('prefer', []))
    g = Graph()
    ends = {}
    for r in roads:
        if not any(box[0] < x < box[1] and box[2] < y < box[3] for x, y in r['pts']): continue
        f = (0.5 if r['name'] in prefer else 1.0) * (5.0 if r['mtfcc'] == INTERSTATE_MTFCC else 1.0)
        f *= 10.0 if r['mtfcc'] == 'S1630' else 1.0          # ramps: only as a last resort
        ids = g.add_line(r['pts'], lambda a, b, f=f: math.dist(a, b) * f, 'tiger')
        if r['name'] in prefer:
            ends.setdefault(r['name'], []).extend([ids[0], ids[-1]])
    # a preferred street that TIGER breaks at a freeway crossing is joined straight across (up to 300 m)
    for name, ids in ends.items():
        for i in ids:
            for j in ids:
                d = math.dist(g.xy[i], g.xy[j])
                if i < j and 0 < d <= 300 and not any(v == j for v, _, _ in g.adj.get(i, [])):
                    g.edge(i, j, d * 0.6, 'join')
    ids = [g.node(p) for p in turns]
    out = [ids[0]]
    for a, b in zip(ids, ids[1:]):
        r = g.shortest(a, b)
        if r is None: raise SystemExit(f"{alt['id']}: streets not connected between {to_ll(*g.xy[a])} and {to_ll(*g.xy[b])}")
        out += r[0][1:]
    tags = []
    for u, v in zip(out, out[1:]):
        tags.append(next((t for x, _, t in g.adj[u] if x == v), 'tiger'))
    return [g.xy[i] for i in out], tags


def nps_alt_route(g, main_m, alt):
    """Route a bypassed alignment on the corridor graph. Corridor edges that lie on the main line cost 30x,
    so the path stays on the old road between the waypoints; first and last waypoints snap onto the main line."""
    from shapely.prepared import prep
    on_main = prep(LineString(main_m).buffer(20))
    g2 = Graph(); g2.key, g2.xy = g.key, g.xy
    for u, nbrs in g.adj.items():
        for v, w, tag in nbrs:
            mid = Point((g.xy[u][0] + g.xy[v][0]) / 2, (g.xy[u][1] + g.xy[v][1]) / 2)
            g2.adj.setdefault(u, []).append((v, w * (30 if on_main.contains(mid) else 1), tag))
    ml = LineString(main_m)
    wps = [to_m(w) for w in alt['waypoints']]
    for k in (0, -1):                            # the ends join the main line
        p = ml.interpolate(ml.project(Point(wps[k]))); wps[k] = (p.x, p.y)
    return nps_route(g2, [to_ll(*w) for w in wps])


def runs_km(pts, tags):
    km = {}
    for (a, b), t in zip(zip(pts, pts[1:]), tags):
        km[t] = km.get(t, 0) + math.dist(a, b) / 1000
    return {k: round(v, 1) for k, v in km.items()}


def simplify(pts, eps=3.0):
    return list(LineString(pts).simplify(eps, preserve_topology=False).coords)


def feature(fid, props, pts):
    return {'type': 'Feature', 'id': fid, 'properties': props,
            'geometry': {'type': 'LineString', 'coordinates': [list(to_ll(x, y)) for x, y in simplify(pts)]}}


def build(spec_path=HERE / 'alignments_ok.json', out_path=ROOT / 'data' / 'route66_ok_alignments.geojson'):
    spec = json.loads(Path(spec_path).read_text())
    nps, roads = load_nps(), load_tiger()
    tree, lines = interstate_index(roads)
    g = nps_graph(nps, tree, lines)
    m = spec['main']
    main_nps = nps_route(g, [w['ll'] for w in m['waypoints']])
    main_pts, main_tags = conflate(main_nps, roads)
    ML = LineString(main_pts)
    feats = [feature(m['id'], {'kind': 'main', 'name': m['name'], 'years': m['years'], 'sources': m['sources'],
                                'length_km': round(ML.length / 1000, 1), 'geometry_km': runs_km(main_pts, main_tags)},
                     main_pts)]
    report = [f"{m['id']}: {ML.length/1000:.1f} km {runs_km(main_pts, main_tags)}"]
    for alt in spec['bypassed']:
        if alt['via'] == 'streets':
            pts, tags = street_route(roads, alt)
        else:
            pts, tags = conflate(nps_alt_route(g, main_pts, alt), roads)
        L = LineString(pts)
        a0, a1 = sorted((ML.project(Point(pts[0])), ML.project(Point(pts[-1]))))
        gap = max(ML.distance(Point(pts[0])), ML.distance(Point(pts[-1])))
        props = {'kind': 'bypassed', 'name': alt['name'], 'from_year': alt['from_year'], 'to_year': alt['to_year'],
                 'years': f"{alt['from_year']}-{alt['to_year']}", 'summary': alt['summary'], 'sources': alt['sources'],
                 'length_km': round(L.length / 1000, 1), 'geometry_km': runs_km(pts, tags),
                 'main_from_km': round(a0 / 1000, 2), 'main_to_km': round(a1 / 1000, 2), 'join_gap_m': round(gap)}
        if alt.get('note'): props['note'] = alt['note']
        feats.append(feature(alt['id'], props, pts))
        report.append(f"{alt['id']}: {L.length/1000:.1f} km {runs_km(pts, tags)}, replaces main km "
                      f"{a0/1000:.1f}-{a1/1000:.1f}, ends {gap:.0f} m from main")
    out = {'type': 'FeatureCollection',
           'metadata': {'built_by': 'geo/build_alignments.py', 'spec': 'geo/alignments_ok.json',
                        'sources': spec['sources'], 'not_yet_built': spec['not_yet_built']},
           'features': feats}
    Path(out_path).write_text(json.dumps(out, separators=(',', ':')) + '\n')
    return report


if __name__ == '__main__':
    for line in build(): print(line)

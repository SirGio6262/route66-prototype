"""Build the Oklahoma Route 66 candidate place list.

Sources (all fetched live, nothing invented):
  - NPS Route 66 Corridor Preservation Program generalized corridor line (DATAACCESS: Unrestricted)
  - NPS Green Book sites layer (same program)
  - Wikidata (CC0): Oklahoma items with a National Register (NRHP) reference number,
    or items tied to U.S. Route 66 (Q79934)
Output: data/oklahoma_places.json
"""
import json, math, sys, urllib.parse, urllib.request, pathlib

UA = {"User-Agent": "route66-prototype/0.1"}
ARC = "https://services1.arcgis.com/fBc8EJBxQRMcHlei/ArcGIS/rest/services"
OK_BBOX = (-103.1, 33.6, -94.4, 37.05)  # lon/lat, Oklahoma
BUFFER_M = 1500  # how close to the corridor a place must be

def get_json(url, params=None, headers=None, tries=10):
    import time, urllib.error
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={**UA, **(headers or {})})
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429 or i == tries - 1:
                raise
            print("rate limited, waiting 90 s", file=sys.stderr)
            time.sleep(90)

def corridor_segments():
    d = get_json(f"{ARC}/ROSI_Generalized_Route_66_Corridor/FeatureServer/0/query",
                 {"where": "1=1", "outFields": "NAME", "outSR": 4326, "f": "json"})
    segs = []
    for f in d["features"]:
        for path in f["geometry"]["paths"]:
            for a, b in zip(path, path[1:]):
                if any(OK_BBOX[0] <= p[0] <= OK_BBOX[2] and OK_BBOX[1] <= p[1] <= OK_BBOX[3] for p in (a, b)):
                    segs.append((tuple(a), tuple(b)))
    return segs

def dist_to_segments_m(lon, lat, segs):
    k = 111_320.0
    kx = k * math.cos(math.radians(lat))
    best = float("inf")
    for (ax, ay), (bx, by) in segs:
        px, py = (lon - ax) * kx, (lat - ay) * k
        vx, vy = (bx - ax) * kx, (by - ay) * k
        L = vx * vx + vy * vy
        t = 0 if L == 0 else max(0, min(1, (px * vx + py * vy) / L))
        best = min(best, math.hypot(px - t * vx, py - t * vy))
    return best

WD_QUERY = """
SELECT ?item ?itemLabel ?itemDescription ?coord ?nrhp WHERE {
  SERVICE wikibase:box {
    ?item wdt:P625 ?coord .
    bd:serviceParam wikibase:cornerWest "Point(-103.1 33.6)"^^geo:wktLiteral .
    bd:serviceParam wikibase:cornerEast "Point(-94.4 37.05)"^^geo:wktLiteral .
  }
  { ?item wdt:P649 ?nrhp } UNION { ?item (wdt:P361|wdt:P669|wdt:P706) wd:Q79934 }
  OPTIONAL { ?item wdt:P649 ?nrhp }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}"""

def wikidata_candidates():
    d = get_json("https://query.wikidata.org/sparql", {"query": WD_QUERY},
                 {"Accept": "application/sparql-results+json"})
    out = {}
    for b in d["results"]["bindings"]:
        qid = b["item"]["value"].rsplit("/", 1)[1]
        lon, lat = map(float, b["coord"]["value"][6:-1].split())
        p = out.setdefault(qid, {"id": f"wd:{qid}", "name": b["itemLabel"]["value"],
                                 "description": b.get("itemDescription", {}).get("value"),
                                 "lon": lon, "lat": lat, "sources": []})
        if "nrhp" in b:
            p["nrhp_ref"] = b["nrhp"]["value"]
    for p in out.values():
        p["sources"].append({"type": "wikidata", "url": f"https://www.wikidata.org/wiki/{p['id'][3:]}", "license": "CC0"})
    return list(out.values())

def keep_oklahoma(places):
    """Drop Kansas/Texas spillover from the bounding box without another Wikidata call.
    Along the Route 66 corridor Oklahoma's borders are 37 deg N (Kansas) and the 100th meridian (Texas);
    the panhandle lies north of the corridor, so these two lines are enough here."""
    return [p for p in places if p["lat"] < 37.0 and p["lon"] > -100.0]

def greenbook_ok():
    d = get_json(f"{ARC}/ROSI_Greenbook_Sites_Layer_View/FeatureServer/0/query",
                 {"where": "State='OK' OR State='Oklahoma'", "outFields": "*", "outSR": 4326, "f": "json"})
    res = []
    for f in d["features"]:
        a, g = f["attributes"], f.get("geometry") or {}
        if "x" not in g:
            continue
        res.append({"id": f"nps-greenbook:{a['OBJECTID']}", "name": a.get("Name"),
                    "description": a.get("Function_"), "address": a.get("Address"), "city": a.get("City_1"),
                    "dates_of_operation": a.get("Dates_of_Ops"), "legacy_status": a.get("Legacy_Status"),
                    "lon": g["x"], "lat": g["y"], "green_book": True,
                    "sources": [{"type": "nps-greenbook-layer",
                                 "url": f"{ARC}/ROSI_Greenbook_Sites_Layer_View/FeatureServer/0", "license": "public (NPS)"}]})
    return res

def main():
    segs = corridor_segments()
    print(f"corridor segments in Oklahoma bbox: {len(segs)}", file=sys.stderr)
    near = []
    for p in wikidata_candidates():
        d = dist_to_segments_m(p["lon"], p["lat"], segs)
        if d <= BUFFER_M:
            p["distance_to_corridor_m"] = round(d)
            near.append(p)
    places = keep_oklahoma(near)
    for p in greenbook_ok():
        d = dist_to_segments_m(p["lon"], p["lat"], segs)
        if d <= BUFFER_M:
            p["distance_to_corridor_m"] = round(d)
            places.append(p)
    places.sort(key=lambda p: (-p["lon"]))  # east to west, the way the road is usually driven from Missouri
    out = pathlib.Path(__file__).resolve().parent.parent / "data" / "oklahoma_places.json"
    out.write_text(json.dumps({"buffer_m": BUFFER_M, "count": len(places), "places": places}, indent=1))
    print(f"wrote {len(places)} places to {out}", file=sys.stderr)

if __name__ == "__main__":
    main()

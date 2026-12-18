import json, math, os, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
os.chdir(HERE)
from pipeline.content import auto_check, MAX_WORDS   # read-only use of the backend checks
from pipeline import tiers
from pipeline.hand_drafts import check_area

K = 111320.0
def dist(a, b):
    kx = K*math.cos(math.radians((a[1]+b[1])/2)); return math.hypot((a[0]-b[0])*kx, (a[1]-b[1])*K)

# --- route: alignments built by geo/build_alignments.py (NPS corridor choice of road, TIGER road geometry)
# Two drive paths: "main" (later alignment) and "early" (main with every dated 1926 alignment spliced in).
ALIGN = json.load(open(ROOT / 'data' / 'route66_ok_alignments.geojson'))
FEATS = {f['id']: f for f in ALIGN['features']}
MAIN = next(f for f in ALIGN['features'] if f['properties']['kind'] == 'main')

def cumlen(line):
    c = [0.0]
    for a, b in zip(line, line[1:]): c.append(c[-1] + dist(a, b))
    return c

def cut(line, c, s0, s1):
    """part of `line` between distances s0 and s1 (m) along it"""
    def at(s):
        for i in range(1, len(c)):
            if c[i] >= s:
                t = (s - c[i-1]) / ((c[i] - c[i-1]) or 1)
                a, b = line[i-1], line[i]
                return [a[0] + t*(b[0]-a[0]), a[1] + t*(b[1]-a[1])]
        return line[-1]
    return [at(s0)] + [q for q, ci in zip(line, c) if s0 < ci < s1] + [at(s1)]

def splice(main, alts):
    """main line with each alternate replacing the stretch between its two junctions"""
    c = cumlen(main)
    out, s = [], 0.0
    for f in sorted(alts, key=lambda f: f['properties']['main_from_km']):
        a0, a1 = f['properties']['main_from_km'] * 1000, f['properties']['main_to_km'] * 1000
        alt = f['geometry']['coordinates']
        if dist(alt[0], cut(main, c, a0, a0)[0]) > dist(alt[-1], cut(main, c, a0, a0)[0]): alt = alt[::-1]
        out += cut(main, c, s, a0) + alt
        s = a1
    return out + cut(main, c, s, c[-1])

r5 = lambda line: [[round(x, 5), round(y, 5)] for x, y in line]
EARLY = [f for f in ALIGN['features'] if f['properties']['kind'] == 'bypassed' and f['properties']['from_year'] == 1926]
PATHS = {'main': {'name': 'Later alignment', 'route': r5(MAIN['geometry']['coordinates'])},
         'early': {'name': '1926 alignment where known', 'route': r5(splice(MAIN['geometry']['coordinates'], EARLY))}}
for k in PATHS: PATHS[k]['cum'] = cumlen(PATHS[k]['route'])
route, cum = PATHS['main']['route'], PATHS['main']['cum']

def project(p, path='main'):
    """distance along the drive path (m) and offset (m) of the closest point"""
    line, c = PATHS[path]['route'], PATHS[path]['cum']
    best = (1e18, 0)
    kx = K*math.cos(math.radians(p[1]))
    for i, (a, b) in enumerate(zip(line, line[1:])):
        px, py = (p[0]-a[0])*kx, (p[1]-a[1])*K; vx, vy = (b[0]-a[0])*kx, (b[1]-a[1])*K
        L = vx*vx+vy*vy; t = 0 if L == 0 else max(0, min(1, (px*vx+py*vy)/L))
        d = math.hypot(px-t*vx, py-t*vy)
        if d < best[0]: best = (d, c[i] + t*math.sqrt(L))
    return best

GB_ABOUT = json.load(open('gb_about.json'))   # {"id","url","title","claim"} from the NPS article
SOURCES = {
  'nps-corridor': {'id': 'nps-corridor', 'title': 'NPS Route 66 Corridor Preservation Program, generalized corridor line',
                   'url': 'https://services1.arcgis.com/fBc8EJBxQRMcHlei/ArcGIS/rest/services/ROSI_Generalized_Route_66_Corridor/FeatureServer/0', 'license': 'Public (NPS, unrestricted)'},
  'tiger-2025': {'id': 'tiger-2025', 'title': 'U.S. Census Bureau TIGER/Line 2025 roads (route line geometry)',
                 'url': 'https://www2.census.gov/geo/tiger/TIGER2025/ROADS/', 'license': 'Public domain (U.S. government work)'},
  'nps-greenbook': {'id': 'nps-greenbook', 'title': 'NPS Route 66 Green Book sites layer',
                    'url': 'https://services1.arcgis.com/fBc8EJBxQRMcHlei/ArcGIS/rest/services/ROSI_Greenbook_Sites_Layer_View/FeatureServer/0', 'license': 'Public (NPS)'},
  GB_ABOUT['id']: {'id': GB_ABOUT['id'], 'title': GB_ABOUT['title'], 'url': GB_ABOUT['url'], 'license': 'Public domain (U.S. government work)'},
}

def kind_phrase(desc):
    """'historic building in Tulsa, Oklahoma, United States' -> 'a historic building in Tulsa'"""
    if not desc: return None
    d = re.sub(r',? (Oklahoma|United States)( of America)?\b.*$', '', desc).strip()
    d = re.sub(r' in Oklahoma$', ' in Oklahoma', d)
    if not d: return None
    art = 'an' if d[0].lower() in 'aeiou' else 'a'
    return f'{art} {d}'

GB_FUNC = {'Rooms': 'tourist home offering rooms', 'Tourist Home': 'tourist home'}

out_places, problems_all = [], {}
P = json.load(open(ROOT / 'data/oklahoma_places.json'))['places']
# hand-written cited drafts (content/<area>/stories.json), checked by pipeline.hand_drafts
HAND = {}
for area in sorted((ROOT / 'content').iterdir()):
    if (area / 'stories.json').exists():
        res = check_area(area)
        for s in res['sources']:
            SOURCES[s['id']] = {'id': s['id'], 'title': f"{s['publisher']}: {s['title']}", 'url': s['url'], 'license': s['license']}
        for r in res['results']:
            HAND[r['place_id']] = r
for q in P:
    off, along = project((q['lon'], q['lat']))
    off_e, along_e = project((q['lon'], q['lat']), 'early')
    gb = q.get('green_book', False)
    sid = 'nps-greenbook' if gb else 'wikidata:' + q['id'][3:]
    if not gb:
        SOURCES[sid] = {'id': sid, 'title': f'Wikidata {q["id"][3:]}', 'url': q['sources'][0]['url'], 'license': 'CC0'}
    # Source texts = the retrieved records themselves, serialized (no outside knowledge)
    if gb:
        rec_txt = ' '.join(f'{lab}: {q[k]}.' for k, lab in (('name','Name'),('description','Function'),('address','Address'),('city','City'),('dates_of_operation','Years of operation')) if q.get(k)) + ' Listed in the Green Book (NPS Green Book sites layer).'
    else:
        rec_txt = f'{q["name"]}. {q.get("description") or ""}. National Register of Historic Places reference number {q.get("nrhp_ref")}.'
    corr_txt = f'Distance from {q["name"]} to the Route 66 corridor line: {q["distance_to_corridor_m"]} meters.'
    source_texts = {sid: rec_txt, 'nps-corridor': corr_txt, GB_ABOUT['id']: GB_ABOUT['source_text']}
    claims_db, claims_ctx = [], []
    if gb:
        func = (q.get('description') or 'business')
        func = GB_FUNC.get(func, func.lower())
        art = 'an' if func[0] in 'aeiou' else 'a'
        loc = f' at {q["address"]}' if q.get('address') else ''
        city = f' in {q["city"]}' if q.get('city') else ''
        t0 = f'{q["name"]} offered rooms{loc}{city}.' if q.get('description') == 'Rooms' else f'{q["name"]} was {art} {func}{loc}{city}.'
        claims_db.append({'text': t0, 'source_ids': [sid]})
        claims_db.append({'text': 'It was listed in the Green Book.', 'source_ids': [sid]})
        claims_ctx.append({'text': GB_ABOUT['claim'], 'source_ids': [GB_ABOUT['id']]})
        if q.get('dates_of_operation'):
            claims_ctx.append({'text': f'Its years of operation were {q["dates_of_operation"]}.', 'source_ids': [sid]})
    else:
        k = kind_phrase(q.get('description'))
        claims_db.append({'text': f'{q["name"]} is {k}.' if k else f'{q["name"]}.', 'source_ids': [sid]})
        claims_db.append({'text': 'It is listed on the National Register of Historic Places.', 'source_ids': [sid]})
    dm = q['distance_to_corridor_m']
    dtxt = f'about {int(round(dm, -1))} meters' if dm >= 50 else 'right beside'
    claims_ctx.append({'text': f'It stands {dm} meters from the Route 66 corridor.',
                       'source_ids': ['nps-corridor']})
    scripts, tiers_status = {}, {}
    for tier, cl in (('drive_by', claims_db), ('context', claims_db + claims_ctx), ('archive', claims_db + claims_ctx)):
        s = {'text': ' '.join(c['text'] for c in cl), 'claims': cl, 'status': 'draft'}
        s, probs = auto_check(s, tier, source_texts)
        if probs: problems_all[(q['id'], tier)] = probs
        scripts[tier] = {'text': s['text'], 'claims': s['claims'], 'status': s['status']}
        tiers_status[tier] = s['status']
    if q['id'] in HAND:
        h = HAND[q['id']]
        def tag_of(c):
            for tier, g in (('drive_by', 'D'), ('context', 'C'), ('archive', 'A')):
                if c in h['tiers'][tier]['claims']:
                    return g
        rsid = 'nps-greenbook' if gb else sid          # 'record' -> the place's catalog source id
        claims = [{'t': c['text'], 's': [rsid if x == 'record' else x for x in c['source_ids']],
                   'ok': [rsid if x == 'record' else x for x in c['supported_by']], 'g': tag_of(c)}
                  for c in h['tiers']['archive']['claims']]
        status = {t: v['status'] for t, v in h['tiers'].items()}
        for t, v in h['tiers'].items():
            if v['problems']: problems_all[(q['id'], t)] = v['problems']
        quality, author, note = 2, 'written', h['note']
    else:
        full = scripts['context']['claims']
        claims = [{'t': c['text'], 's': c['source_ids'], 'ok': c['support']['supported_by'], 'g': 'D' if i < len(claims_db) else 'C'}
                  for i, c in enumerate(full)]
        status, quality, author, note = tiers_status, 1, 'template', ''
    rec = {'id': q['id'], 'name': q['name'], 'lat': round(q['lat'], 6), 'lon': round(q['lon'], 6),
           'gb': gb, 'along': round(along), 'off': round(off),
           'paths': {'main': [round(along), round(off)], 'early': [round(along_e), round(off_e)]}, 'corr': dm, 'claims': claims, 'status': status,
           'quality': quality, 'author': author, 'note': note,
           'fields': {k: v for k, v in q.items() if k in ('description', 'nrhp_ref', 'address', 'city', 'dates_of_operation', 'legacy_status') and v}}
    out_places.append(rec)

towns = json.load(open('towns.json'))
for t in towns:
    t['along'] = round(project((t['lon'], t['lat']))[1])
    t['paths'] = {k: round(project((t['lon'], t['lat']), k)[1]) for k in PATHS}
alignments = [{'id': f['id'], 'kind': f['properties']['kind'], 'name': f['properties']['name'],
               'years': f['properties']['years'], 'line': r5(f['geometry']['coordinates'])} for f in ALIGN['features']]
paths = {k: {'name': v['name'], 'route': v['route'], 'length_m': round(v['cum'][-1])} for k, v in PATHS.items()}
data = {'route': route, 'length_m': round(cum[-1]), 'paths': paths, 'alignments': alignments, 'towns': towns, 'places': out_places, 'sources': SOURCES,
        'thresholds': {k: getattr(tiers, k) for k in ('SLOW_MS', 'PARKED_AFTER_S', 'LOOKAHEAD_M', 'MAX_SIDE_ANGLE', 'MAX_OFFSET_M', 'BEHIND_M', 'MIN_GAP_S')}}
json.dump(data, open('data.json', 'w'), separators=(',', ':'))
st = {}
for p in out_places:
    for t, s in p['status'].items(): st[s] = st.get(s, 0) + 1
print('route pts', len(route), 'km', round(cum[-1]/1000), 'statuses', st, 'problems', len(problems_all), list(problems_all.items())[:3])
print('within lookahead of route', sum(p['off'] <= tiers.LOOKAHEAD_M for p in out_places),
      'announceable', sum(p['off'] <= tiers.MAX_OFFSET_M for p in out_places), 'written', sum(p['quality'] == 2 for p in out_places))

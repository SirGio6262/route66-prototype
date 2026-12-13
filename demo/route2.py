import json, math, heapq, sys
exec(open('route.py').read().split("start=min")[0])
WP=[(-94.8786,36.8739),(-94.9656,36.6925),(-95.1559,36.6374),(-95.4306,36.5343),(-95.6144,36.3122),(-95.9835,36.1533),(-96.1103,35.999),(-96.3903,35.8362),(-96.6587,35.7508),(-96.7652,35.7048),(-96.879,35.7031),(-97.0713,35.6933),(-97.1957,35.6617),(-97.3256,35.6626),(-97.4783,35.6543),(-97.5263,35.4928),(-97.7496,35.5082),(-97.9571,35.5302),(-98.3163,35.631),(-98.7083,35.5302),(-98.9752,35.5107),(-99.2808,35.4218),(-99.4195,35.4111),(-99.6405,35.2875),(-99.87,35.215)]
WP=[(-94.62,36.999)]+WP+[(-100.0,35.22)]
# bonus: edges near places cheaper
P=json.load(open('/mnt/project-files/route66-prototype/data/oklahoma_places.json'))['places']
pg={}
for q in P: pg.setdefault((int(q['lon']/cell),int(q['lat']/cell)),[]).append((q['lon'],q['lat']))
def near(p):
    cx,cy=int(p[0]/cell),int(p[1]/cell)
    return any(dist(p,q)<400 for dx in (-1,0,1) for dy in (-1,0,1) for q in pg.get((cx+dx,cy+dy),[]))
nearv=[near(p) for p in pts]
def W(u,v,w): return w*(0.5 if (nearv[u] or nearv[v]) else 1)
def sp(s,e):
    D={s:0};prev={};pq=[(0,s)]
    while pq:
        c,u=heapq.heappop(pq)
        if u==e: break
        if c>D[u]: continue
        for v,w in adj.get(u,[]):
            ww=c+W(u,v,w)
            if ww<D.get(v,1e18): D[v]=ww; prev[v]=u; heapq.heappush(pq,(ww,v))
    r=[e]
    while r[-1]!=s: r.append(prev[r[-1]])
    return r[::-1]
ids=[min(range(len(pts)),key=lambda i: dist(pts[i],w)) for w in WP]
route=[ids[0]]
for a,b in zip(ids,ids[1:]):
    seg=sp(a,b); route+=seg[1:]
# remove immediate backtracks (u-turns): collapse a,b,a patterns
out=[]
for i in route:
    if len(out)>=2 and out[-2]==i: out.pop(); continue
    out.append(i)
r=[pts[i] for i in out]
print('pts',len(r),'km',sum(dist(a,b) for a,b in zip(r,r[1:]))/1000,file=sys.stderr)
json.dump(r,open('route_raw.json','w'))

import json, math, heapq, sys
d=json.load(open('corridor.json'))
paths=[p for p in d['features'][0]['geometry']['paths'] if any(-100.0<x<-94.4 and 33.6<y<37.0 for x,y in p)]
print('paths in OK', len(paths), sum(len(p) for p in paths), file=sys.stderr)
K=111320.0
def dist(a,b):
    kx=K*math.cos(math.radians((a[1]+b[1])/2)); return math.hypot((a[0]-b[0])*kx,(a[1]-b[1])*K)
# nodes: every vertex, keyed by rounded coord
nodes={}; pts=[]
def nid(p):
    k=(round(p[0],6),round(p[1],6))
    if k not in nodes: nodes[k]=len(pts); pts.append(k)
    return nodes[k]
adj={}
def edge(a,b,w):
    adj.setdefault(a,[]).append((b,w)); adj.setdefault(b,[]).append((a,w))
ends=[]
for p in paths:
    ids=[nid(q) for q in p]
    for a,b in zip(ids,ids[1:]):
        if a!=b: edge(a,b,dist(pts[a],pts[b]))
    ends+= [ids[0],ids[-1]]
# connect endpoints to any vertex within GAP m (grid hash)
GAP=float(sys.argv[1]) if len(sys.argv)>1 else 400
cell=0.01; grid={}
for i,p in enumerate(pts): grid.setdefault((int(p[0]/cell),int(p[1]/cell)),[]).append(i)
added=0
for e in set(ends):
    p=pts[e]; cx,cy=int(p[0]/cell),int(p[1]/cell)
    for dx in (-1,0,1):
        for dy in (-1,0,1):
            for j in grid.get((cx+dx,cy+dy),[]):
                if j!=e:
                    dd=dist(p,pts[j])
                    if dd<=GAP: edge(e,j,dd*3+5); added+=1
print('gap edges',added,file=sys.stderr)
start=min(range(len(pts)),key=lambda i: dist(pts[i],(-94.62,36.999)))
end=min(range(len(pts)),key=lambda i: dist(pts[i],(-100.0,35.22)))
print('start',pts[start],'end',pts[end],file=sys.stderr)
D={start:0};prev={};pq=[(0,start)]
while pq:
    c,u=heapq.heappop(pq)
    if u==end: break
    if c>D[u]: continue
    for v,w in adj.get(u,[]):
        if c+w<D.get(v,1e18): D[v]=c+w; prev[v]=u; heapq.heappush(pq,(c+w,v))
if end not in D: print('NO PATH',file=sys.stderr); sys.exit(1)
r=[end]
while r[-1]!=start: r.append(prev[r[-1]])
r=[pts[i] for i in reversed(r)]
L=sum(dist(a,b) for a,b in zip(r,r[1:]))
print('route pts',len(r),'km',L/1000, file=sys.stderr)
json.dump(r,open('route_raw.json','w'))

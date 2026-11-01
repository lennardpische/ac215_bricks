import json, sys
R='/private/tmp/claude-501/-Users-gianfrancorandazzo-Library-CloudStorage-OneDrive-Personal-Desktop-Harvard-ConstructAI/cbea107d-0987-474e-8686-2286c8ba990d/scratchpad/m3wt/distill/'
HELD={'chrysler','gherkin','turning-torso','pantheon','pisa','bank-of-china','taj-mahal','brandenburg-gate','brandenburg','willis','transamerica','jin-mao','hagia-sophia','flatiron','washington'}
ho=set()
for s in ['val','test']:
    for l in open(R+f'docs/milestone3/data/train-v1/{s}.jsonl'):
        ho.add(json.loads(l)['meta']['building_key'])
HELD|=ho
def dp(pts,eps):
    if len(pts)<3: return pts
    import math
    a,b=pts[0],pts[-1]
    def d(p):
        (x1,y1),(x2,y2)=a,b; dx,dy=x2-x1,y2-y1; L=math.hypot(dx,dy)
        if L==0: return math.hypot(p[0]-x1,p[1]-y1)
        return abs(dy*p[0]-dx*p[1]+x2*y1-y2*x1)/L
    i,m=max(((i,d(p)) for i,p in enumerate(pts[1:-1],1)),key=lambda t:t[1])
    if m>eps: return dp(pts[:i+1],eps)[:-1]+dp(pts[i:],eps)
    return [a,b]
def simp(poly,eps):
    p=list(poly)
    if p[0]==p[-1]: p=p[:-1]
    # split at farthest point from p0 for closed ring
    import math
    j=max(range(len(p)),key=lambda i:math.hypot(p[i][0]-p[0][0],p[i][1]-p[0][1]))
    s=dp(p[:j+1],eps)[:-1]+dp(p[j:]+[p[0]],eps)[:-1]
    return s
out=[]
for f in ['buildings.jsonl','buildings-rest40.jsonl']:
    for l in open(R+'docs/milestone3/data/'+f):
        b=json.loads(l)
        if b['key'] in HELD or not b.get('footprint_m') or not b.get('height_m'): continue
        fp=b['footprint_m']
        multi = not isinstance(fp[0][0],(int,float))
        polys = fp if multi else [fp]
        xs=[p[0] for P in polys for p in P]; zs=[p[1] for P in polys for p in P]
        W,D=max(xs)-min(xs),max(zs)-min(zs)
        eps=max(0.4,0.012*max(W,D))
        sp=[[[round(x*2)/2,round(z*2)/2] for x,z in simp(P,eps)] for P in polys]
        out.append(dict(key=b['key'],name=b['name'],city=b['city'],country=b.get('country'),type=b['type'],h=b['height_m'],levels=b.get('levels'),roof=b.get('roof_shape'),W=round(W,1),D=round(D,1),area=b.get('footprint_area_m2'),holes=bool(b.get('holes_m')),npts=[len(P) for P in polys],simp=sp,summary=b.get('summary','')[:300]))
json.dump(out,open('specs.json','w'))
for o in out:
    print(f"## {o['key']} | {o['name']}, {o['city']} | h={o['h']} lv={o['levels']} roof={o['roof']} | {o['W']}x{o['D']} area={o['area']} holes={o['holes']} pts={o['npts']}->{[len(P) for P in o['simp']]}")
    print('  ',json.dumps(o['simp']))
    print('  ',o['summary'][:220])
print(len(out))

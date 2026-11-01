import json, math, sys
sys.path.insert(0,'/private/tmp/claude-501/-Users-gianfrancorandazzo-Library-CloudStorage-OneDrive-Personal-Desktop-Harvard-ConstructAI/cbea107d-0987-474e-8686-2286c8ba990d/scratchpad/m3wt/distill/src/model-evaluation')
import numpy as np
from model_evaluation import geometry as G
from prep import simp, HELD, R
out=[]
for f in ['buildings.jsonl','buildings-rest40.jsonl']:
    for l in open(R+'docs/milestone3/data/'+f):
        b=json.loads(l)
        if b['key'] in HELD or not b.get('footprint_m') or not b.get('height_m'): continue
        polys=G.as_polygons(b['footprint_m'])
        allp=np.vstack(polys); W,D=allp.max(0)-allp.min(0)
        cell=max(W,D)/60
        ref=G.rasterise(polys,cell)
        best=None
        for frac in [0.005,0.008,0.012,0.016,0.02,0.025,0.03,0.04,0.05]:
            eps=frac*max(W,D)
            sp=[[[int(round(x)),int(round(z))] for x,z in simp(P.tolist(),eps)] for P in polys]
            sp=[[p for i,p in enumerate(P) if p!=P[i-1]] for P in sp]
            n=sum(len(P) for P in sp)
            io=G.iou(ref,G.rasterise([np.array(P,float) for P in sp if len(P)>=3],cell))
            if best is None or (n<=22 and io>=0.93) or (best[1]>22 and io>=0.9):
                best=(sp,n,io,frac)
            if n<=14 and io>=0.93: break
        sp,n,io,frac=best
        # min-area rect for prose
        pts=allp; bestr=None
        for a in range(0,90):
            t=math.radians(a); Rm=np.array([[math.cos(t),math.sin(t)],[-math.sin(t),math.cos(t)]])
            q=pts@Rm.T; w,d=q.max(0)-q.min(0)
            if bestr is None or w*d<bestr[0]: bestr=(w*d,a,max(w,d),min(w,d))
        A=sum(G.polygon_area(P) for P in polys)
        out.append(dict(key=b['key'],name=b['name'],city=b['city'],country=b.get('country'),type=b['type'],h=b['height_m'],levels=b.get('levels'),roof=b.get('roof_shape'),W=round(float(W),1),D=round(float(D),1),area=round(A),holes=b.get('holes_m'),fp=sp,n=n,simp_iou=round(io,3),rot=bestr[1],L=round(bestr[2]),S=round(bestr[3]),summary=b.get('summary','')))
json.dump(out,open('specs2.json','w'),indent=0)
for o in out: print(o['key'],o['n'],o['simp_iou'],o['W'],o['D'],'rot',o['rot'],o['L'],o['S'],'holes',bool(o['holes']))

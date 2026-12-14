from basis import *
from study import T,MAT,OB
from scipy.spatial import cKDTree
sel=np.char.startswith(OB,'rsc043_')&(T[:,:,2].min(1)>-4)&(T[:,:,2].max(1)<30)&(T[:,:,1].min(1)>4)&(np.max(abs(T[:,:,0]),axis=1)<8)&(np.ptp(T[:,:,1],axis=1)<.005)
idx=np.flatnonzero(sel)
buckets=defaultdict(list)
for k in idx:
 t=T[k];p=Polygon(t[:,[0,2]])
 if p.area>.0002:buckets[round(t[:,1].mean()/0.004)].append((p,k))
candidates=[]
for v,items in buckets.items():
 for g in portions(closed([p for p,k in items],.001),.006):
    lo=np.array(g.bounds[:2]);hi=np.array(g.bounds[2:]);w=np.sort(hi-lo)
    if .035<w[0]<.53 and .33<w[1]<1.75 and g.area>.40*np.prod(w):
        candidates.append((v*.004,np.array(g.centroid.coords[0]),g))
coords=np.array([[*c,y] for y,c,g in candidates]);db=cKDTree(coords)
paths=[]
for i,(y,c,g) in enumerate(candidates):
 for j in db.query_ball_point(coords[i],.55):
    step=coords[j]-coords[i];dx,dz,dy=step
    if not .10<dy<.40 or np.hypot(dx,dz)>.42:continue
    chain=[i,j]
    while True:
        p=coords[chain[-1]]+step;dist,k=db.query(p)
        if dist>.055 or k in chain or abs(candidates[k][2].area-g.area)>max(.05,g.area*.4):break
        chain.append(int(k))
    if len(chain)>=4:paths.append(chain)
seen=set();stairs=[]
for chain in sorted(paths,key=len,reverse=True):
 if len(set(chain)-seen)<3:continue
 seen.update(chain)
 t=[candidates[i] for i in chain];g=closed([v[2] for v in t]).convex_hull
 rec=dict(y0=t[0][0],y1=t[-1][0],start=t[0][1],end=t[-1][1],n=len(t),path=list(g.exterior.coords),size=t[-1][2].bounds)
 stairs.append(rec)
 print(rec['n'],np.round([rec['y0'],rec['y1']],2),rec['start'].round(2),rec['end'].round(2),np.round(g.bounds,2))
dump('stair_runs.json',stairs)


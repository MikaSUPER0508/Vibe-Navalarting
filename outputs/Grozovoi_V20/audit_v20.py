
from refit_v20 import *
from deck_overlap import scan
from verify_v19 import mesh,local_distance
from verify_v18 import duct_checks, shell_meshes
_,new,ng=R.read(MODEL)
b=json.loads((D/'Build.json').read_text('utf8'))
def coverage(old,new,span,eps=.00002):
 y,z=np.meshgrid(np.linspace(span[0],span[1],43),np.linspace(span[2],span[3],269))
 q=np.c_[y.ravel(),z.ravel()]
 a=exterior(q,old,1);c=exterior(q,new,1)
 valid=np.isfinite(a)&np.isfinite(c)
 off=q[np.isfinite(a)&~np.isfinite(c)]
 error=abs(a[valid]-c[valid])
 worst=np.argsort(error)[-8:]
 return dict(n=len(q),both=int(valid.sum()),miss=len(off),samples=off[:10].round(5).tolist(),
         median=float(np.median(error)),p99=float(np.quantile(error,.99)),max=float(error.max()),
         worst=np.c_[q[valid][worst],a[valid][worst],c[valid][worst]].round(5).tolist())

src=mesh(parts,groups['Bow Hull'])
dst=mesh(new,ng['Bow Hull'])
print('three joint checks')
for g,z in [('Bow Hull',53),('Bow Hull',55.47),('Bow Hull',58.4985),('Stern Hull',-64.9995)]:
 t=mesh(new,ng[g]);t=t[(t[:,:,2].min(1)<z+.0005)&(t[:,:,2].max(1)>z-.0005)]
 y=np.linspace(-4.3799,.123,401)
 a=exterior(np.c_[y,np.full_like(y,z-.000015)],t,1)
 c=exterior(np.c_[y,np.full_like(y,z+.000015)],t,1)
 ok=np.isfinite(a)&np.isfinite(c)
 print(g,z,int(ok.sum()),int((np.isfinite(a)^np.isfinite(c)).sum()),round(float(abs(a[ok]-c[ok]).max()),6) if ok.any() else None)
print('waterline exterior coverage compared against the pre-refit hull')
t0=mesh(parts,sum((groups[g] for g in HULLS),[]));t1=mesh(new,sum((ng[g] for g in HULLS),[]))
print(coverage(t0,t1,(.08,.36,-66,66)))
print('bow blue to OBJ',coverage(A.T,dst,(-4.379,-.7,53.0001,64.25)))
print('bow deck overlaps')
co,cross=scan(new,ng);print('all',len(co),len(cross))
sel=lambda e:{(i,j):round(k,7) for (i,j),k in e.items() if max(R.geom(new[i])[0][:,2].max(),R.geom(new[j])[0][:,2].max())>53.0001}
print('fore',sel(co),sel(cross))
print('stern',(list(co.items())[:45],list(cross.items())[:45]))
print('forward',min([float(v[:4,2].mean()-v[4:,2].mean()) for i,p in new.items() if p.get('id')=='701' for v,f in [R.geom(p)]]))
h=json.loads((A.D/'Verification.json').read_text('utf8'))
s0=shell_meshes(new,ng)
h['bow_panels']=[i for g in ('Bow Hull','Deck','Anchor Recesses') for i in ng[g] if i in s0]
h['stern_panels']=[i for i in ng['Stern Hull'] if i in s0]
try:
 print('bore', {k:v['blocked_by_ship_or_liner'] for k,v in duct_checks(new,h,s0,ng).items()})
except Exception as exc:
 print('bore error',repr(exc))


"""Run from work/schlieffen_v52_2. Same-loadout, ordinary 0/701 changes only."""
from physics import *
import argparse,hashlib
def read_ship(path):
 raw=Path(path).read_bytes()
 ship=ET.fromstring(raw).find('ship')
 parts={int(u.get('instanceId')):u for u in ship.findall('part')}
 if len(parts)!=len(ship.findall('part')):raise ValueError('Repeated instance ids')
 if any(u.get('isCustomPart') or u.get('id') not in spec for u in parts.values()):
  raise ValueError('New component type: refresh stock or supply physical properties')
 return parts,hashlib.sha256(raw).hexdigest()
def other(items):
 return Counter((u.get('id'),tuple(xyz(u)),tuple(xyz(u,'scale')),u.find('armor').get('value'),u.get('ignorePhysics')) for u in items.values() if u.get('id') not in ('0','701'))
def measure(items):
 keys,pos,m,v=rows(items,spec,[])
 weights=m.astype(float)
 hit=sum(hp(u,w) for u,w in zip(items.values(),v))
 for n,i in enumerate(keys):
  u=items[i];t=spec[u.get('id')]
  if t['cls'] not in (0,4) and t['weight']<0:
   weights[n]=float(density(int(u.find('armor').get('value')))*v[n])
 return np.array([weights.sum(),v.sum(dtype=float),hit]),pos,weights,v.astype(float)
def predict(old,new,anchor):
 if other(old)!=other(new):raise ValueError('Non-hull loadout differs. Recalibrate using new dock measurements.')
 ref,loc,m,v=measure(old);cur,l,M,VV=measure(new)
 mask=[n for n,u in enumerate(old.values()) if u.get('id') not in ('0','701')]
 bias=np.asarray(anchor)-ref
 im=np.average(loc[mask],weights=m[mask],axis=0) if mask else np.zeros(3)
 iv=np.average(loc[mask],weights=v[mask],axis=0) if mask else np.zeros(3)
 mass,volume,health=cur+bias
 cm=(M@l+bias[0]*im)/mass;cb=(VV@l+bias[1]*iv)/volume
 h,w=displacement_curve(l[:,1],VV.astype(F))
 return dict(anchor=anchor,raw_reference=ref.tolist(),residual=bias.tolist(),delta=(cur-ref).tolist(),
             mass=mass,volume=volume,hp=health,cm=cm.tolist(),cb=cb.tolist(),offset=(cm-cb).tolist(),
             waterline=float(np.interp(mass,w,h)),displacement_at_boundaries=[float(np.interp(y,h,w)) for y in [.5,.55,.6]])
if __name__=='__main__':
 parser=argparse.ArgumentParser()
 parser.add_argument('reference');parser.add_argument('candidate')
 parser.add_argument('--dock',required=True,nargs=3,type=float,metavar=('MASS','VOLUME','HP'))
 args=parser.parse_args()
 old,s1=read_ship(args.reference);new,s2=read_ship(args.candidate)
 print(json.dumps(dict(source=s1,target=s2,**predict(old,new,args.dock)),indent=2))

from dat import *
import json
spec=json.load(open('prefabs.json'))
for u in spec.values():u['part_class']=u['cls']
bases=json.load(open('../petro_hp38000/bases.json',encoding='utf-8-sig'))
F=np.float32;WATER=.55;native=ng
def xml_xyz(el):return np.array([float(el.get(t)) for t in 'xyz'])
def density(armor):
    return min(F(100),max(F(.1),F(max(0,armor))*F(.008)))


def stats(p,spec,scale_factor=1):
    size=F(abs(np.prod(xml_xyz(p.find('scale')).astype(F),dtype=F)))*F(scale_factor)
    code=p.get('id');model=spec[code]
    if code=='701':
        v=p.find('vertexData')
        span=np.ptp(np.array([[float(v.get(s+axis)) for axis in 'xyz'] for s in native.PRE],dtype=F),axis=0)
        volume=F(max(F(.01),span[0]*span[1]*span[2])*size)
    elif code=='0':
        q=p.find('data')
        volume=F(max(F(.01),F(q.get('height'))*F(q.get('length'))*max(F(q.get('frontWidth')),F(q.get('backWidth'))))*size)
    else:
        volume=F(model['volume']*size)
    a=int(round(float(p.find('armor').get('value')))) if model['part_class']==0 else model['armor']
    rho=F(model['density']) if model['part_class']==4 else density(a)
    if model['weight']>=0:
        return F(model['weight']),F(model['weight']*size)
    return F(volume*rho),volume


def rows(parts,spec,subparts):
    placements=[];weights=[];volumes=[];row_ids=[]
    for i,p in parts.items():
        position=xml_xyz(p.find('position'))
        if p.get('isCustomPart','').lower()=='true':
            assert p.get('partName')==CUSTOM
            attr=p.find('customPart')
            c=np.array([float(attr.get('c'+axis)) for axis in 'xyz'])
            scale=xml_xyz(p.find('scale'));frame=native.rotation(p.find('rotation'))
            for q in subparts:
                loc=position+frame@((xml_xyz(q.find('position'))-c)*scale)
                m,v=stats(q,spec,abs(float(np.prod(scale))))
                placements.append(loc);weights.append(m);volumes.append(v);row_ids.append(i)
        else:
            m,v=stats(p,spec)
            placements.append(position);weights.append(m);volumes.append(v);row_ids.append(i)
    return np.array(row_ids),np.array(placements,dtype=F),np.array(weights,dtype=F),np.array(volumes,dtype=F)


def displacement_curve(y,v):
    order=np.argsort(y,kind='stable')
    bins=[]
    for h,value in zip(y[order],v[order]):
        if value<=0:
            continue
        if bins and abs(bins[-1][0]-h)<F(.001):
            bins[-1][1]=F(bins[-1][1]+value)
        else:
            bins.append([h,value])
    h,x=np.array(bins,dtype=F).T
    return np.r_[h[0]-F(.01),h],np.r_[F(0),np.cumsum(x,dtype=F)]


def as_report(data):
    _,pos,m,v=data
    h,vol=displacement_curve(pos[:,1],v)
    mass=float(np.cumsum(m,dtype=F)[-1])
    center_mass=np.average(pos,weights=m.astype(float),axis=0)
    center_buoyancy=np.average(pos,weights=v.astype(float),axis=0)
    return dict(mass_t=mass,static_waterline_y_m=float(np.interp(mass,vol,h)),
                target_waterline_y_m=WATER,volume_at_target_m3=float(np.interp(WATER,h,vol)),
                total_accounted_volume_m3=float(vol[-1]),center_mass_m=center_mass.tolist(),
                center_buoyancy_m=center_buoyancy.tolist(),
                mass_minus_buoyancy_m=(center_mass-center_buoyancy).tolist())


def derived(name,base):
    visited=set()
    while name and name not in visited:
        if name==base:
            return True
        visited.add(name)
        name=bases.get(name)
    return False

def hp(u,v):
 typ=spec[u.get('id')];c=typ['components']
 if u.get('ignorePhysics') or not typ['physical'] or any(derived(x,'Aircraft_Rts') for x in c):return 0.
 armor=int(u.find('armor').get('value')) if typ['cls']==0 else typ['armor']
 vol=v if typ['weight']<0 else typ['volume']*abs(np.prod(xyz(u,'scale')))
 return float(vol)*max(0,armor)**.3*(.3 if any(derived(x,'Module') for x in c) else .2)
def report(parts):
 data=rows(parts,spec,[])
 return dict(**as_report(data),HP=sum(hp(u,v) for u,v in zip(parts.values(),data[3])))
ids=[i for i,v in V.items() if p[i].find('armor').get('value')=='100' and v[:,2].mean()>80]
pairs={}
for i in ids:
 v=V[i]
 assert abs(v[:,0]).min()>2 and np.max(abs(v[::2,1:]-v[1::2,1:]))<.0001
 for k in (0,1):
  w=v.copy();w[1-k::2,0]=v[k::2,0]-np.sign(v[k::2,0])*.12
  if k:pairs[i]=part(r,w,i)
  else:r.mesh(i,w)
shell=p|r.edits|r.additions
if __name__=='__main__':
 print(report(p));print(report(shell))
 data=rows(shell,spec,[])
 for key in ['701','0','other']:
  ix=[k for k,u in enumerate(shell.values()) if (u.get('id') if u.get('id') in ['701','0'] else 'other')==key]
  print(key,*[float(t[ix].sum()) for t in data[2:]],sum(hp(shell[data[0][k]],data[3][k]) for k in ix))
 print([(k,t['weight'],t['volume']) for k,t in spec.items() if t['weight']>=0][:10])


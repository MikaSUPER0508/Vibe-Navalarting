import json
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
F=np.float32
SPEC=json.loads((D/'Prefab_Stats.json').read_text('utf-8'))
WATER=F(.125)
TARGET=F(3500)
PRE=('a','b','c','d','i','ii','iii','iv')


def vector(p,tag):
    return np.array([float(p.find(tag).get(c)) for c in 'xyz'])


def density(mm):
    return min(F(100),max(F(.1),F(max(mm,0))*F(.008)))


def stats(p):
    kind=p.get('id')
    spec=SPEC[kind]
    scale=abs(np.prod(vector(p,'scale').astype(F),dtype=F))
    if kind=='701':
        vd=p.find('vertexData')
        span=np.ptp(np.array([[float(vd.get(s+c)) for c in 'xyz'] for s in PRE],dtype=F),axis=0)
        v=max(F(.01),(span[0]*span[1])*span[2])*scale
        rho=density(int(p.find('armor').get('value')))
    elif kind=='0':
        a=p.find('data')
        v=max(F(.01),F(a.get('height'))*F(a.get('length'))*max(F(a.get('frontWidth')),F(a.get('backWidth'))))*scale
        rho=density(int(p.find('armor').get('value')))
    elif 'proxy' in spec:
        u=np.array(spec['box'],dtype=F)
        v=((u[0]*u[0]+u[1]*u[1])+u[2]*u[2])*scale
        rho=F(spec['proxy']['density'])
        assert rho>0
    else:
        v=F(spec['volume'])*scale
        rho=F(spec['density']) if spec['class']==4 else density(spec['armor'])
        if spec['weight']>=0:
            return F(spec['weight']),F(spec['weight'])
    return F(v*rho),F(v)


def curve(parts):
    vals=[(F(p.find('position').get('y')),*stats(p)) for p in parts.values()]
    m=F(0)
    v=F(0)
    bins=[]
    for y,weight,vol in vals:
        m=F(m+weight)
        v=F(v+vol)
    for y,weight,vol in sorted(vals,key=lambda r:r[0]):
        if not vol: continue
        if bins and abs(bins[-1][0]-y)<F(.001):
            bins[-1][1]=F(bins[-1][1]+vol)
        else:
            bins.append([y,vol])
    heights,per=np.array(bins).T
    heights=np.r_[heights[0]-.01,heights]
    volumes=np.r_[F(0),np.cumsum(per,dtype=F)]
    return m,v,heights,volumes


def report(parts):
    m,v,y,vol=curve(parts)
    datum=float(np.interp(WATER,y,vol))
    level=float(np.interp(m,vol,y))
    stations=[-.75,0,.100,.125,.1885,.252,.319,.5,1.,2.]
    return {'mass_t':float(m),'volume_cubic_m':float(v),'static_waterline_y_m':level,
            'volume_at_painted_boundary_m3':datum,'painted_boundary_y_m':float(WATER),
            'waterline_difference_m':level-float(WATER),
            'levels_m':[float(x) for x in stations],
            'volume_by_level_m3':np.interp(stations,y,vol).tolist()}


if __name__=='__main__':
    from survey_v32 import part
    print(report(part))
    from collections import defaultdict
    totals=defaultdict(lambda:[0,0.,0.])
    for p in part.values():
        key=p.get('id')
        m,v=stats(p)
        totals[key][0]+=1
        totals[key][1]+=float(m)
        totals[key][2]+=float(v)
    print(list(totals.items()))


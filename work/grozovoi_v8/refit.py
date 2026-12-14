from pathlib import Path
import sys
from itertools import product
from collections import defaultdict, Counter
import xml.etree.ElementTree as ET
import hashlib
import copy
import json

import numpy as np

D=Path(__file__).resolve().parent
PROJECT=D.parents[1]
sys.path.insert(0,str(D.parent/'grozovoi_v1'))
import build_v1 as B
import review_v3 as V3

N=B.N
T=B.T
V=B.V
C=B.C
INPUT=D/'input'/'Grozovoi_V4.na'
OUT=PROJECT/'outputs'/'Grozovoi_V8'
MODEL=OUT/'Grozovoi_V8.na'
PREFABS=D.parent/'petro_v14_full_audit_20261121/local_prefabs.npz'
HULL='788994'
DECK='535F67'
IRON='22282B'
BOW_CROWN=['bow7','bow62','bow22','bow49','bow24','bow51','bow240','bow243']
BOW_SHANK=['bow221']
SAVED=B.SAVED

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def group_ids(ship):
    return {g.get('name'):[int(i) for i in g.get('ids','').split(',') if i]
            for g in ship.findall('./partGroups/group')}

def actual(part):
    mesh=N.mesh(part)
    if mesh is None:
        kind=part.get('id')
        mesh=STOCK[kind]
        def vec(tag):
            return np.array([float(part.find(tag).get(a)) for a in 'xyz'])
        v,f=mesh
        scale=vec('scale')
        return (v*scale)@N.rotation(part.find('rotation')).T+vec('position'), f[:,[0,2,1]] if scale.prod()<0 else f
    return mesh

def stock_parts():
    p={}
    for file in (V3.PREFABS, PREFABS):
        with np.load(file) as z:
            for k in ('893','894','1194','163','228'):
                if 'v'+k in z and k not in p:
                    p[k]=(z['v'+k],z['f'+k])
    return p

STOCK=stock_parts()

def tris_for(keys):
    return V[np.concatenate([C[k] for k in keys])]

def surface_sample(t,count=210):
    rng=np.random.default_rng(24047)
    areas=np.linalg.norm(B.normal(t),axis=1)
    areas/=areas.sum()
    order=np.searchsorted(np.cumsum(areas), (np.arange(count)+.5)/count)
    sample=rng.random((count,2))
    sample=np.where(sample.sum(1)[:,None]>1., 1.-sample, sample)
    picked=t[order]
    return picked[:,0]+np.einsum('ni,nij->nj',sample,picked[:,1:]-picked[:,:1])

def frame(x,y):
    y=B.unit(y)
    x=B.unit(x-y*(x@y))
    z=B.unit(np.cross(x,y))
    return np.column_stack((x,y,z))

def matrices(a):
    z=ET.Element('rotation',**{k:str(v) for k,v in zip('xyz',np.rad2deg(a))})
    return N.rotation(z)

def euler(matrix):
    from build_v3 import rotation_to_zxy_euler
    return rotation_to_zxy_euler(matrix)

def distances(points,ref):
    direct=np.maximum(0., (points**2).sum(1)[:,None]+(ref**2).sum(1)[None,:]-2.*points@ref.T)
    return np.sqrt(direct.min(1)),np.sqrt(direct.min(0))

def anchor_seed():
    va=np.unique(tris_for(BOW_CROWN).reshape(-1,3),axis=0)
    a=tris_for(['bow22']).reshape(-1,3)
    b=tris_for(['bow24']).reshape(-1,3)
    up=a[a[:,1]>np.quantile(a[:,1],.80)].mean(0)
    low=b[b[:,2]<np.quantile(b[:,2],.20)].mean(0)
    stock_center=tris_for(['bow7','bow62']).reshape(-1,3).mean(0)
    pivot=va.mean(0)
    mat=frame(up-low, (up+low)/2-stock_center)
    shank=np.unique(tris_for(BOW_SHANK).reshape(-1,3),axis=0)
    _,_,axes=np.linalg.svd(shank-shank.mean(0),full_matrices=False)
    along=axes[0]*np.sign(axes[0,1])
    mat2=frame(axes[1],along)
    if mat2[:,0]@np.array([1.,0.,0.])<0:
        mat2[:,[0,2]]*=-1
    return mat,mat2,pivot

def fit_stock(kind, target_tri, seed, flip=False):
    nv,nf=STOCK[kind]
    pts=surface_sample(nv[nf],220)
    dest=surface_sample(target_tri,250)
    tgt=target_tri.reshape(-1,3)
    pivot=tgt.mean(0)
    source=tgt-pivot
    dest=dest-pivot
    if flip:
        seed=seed@np.diag([-1,1,-1])
    lc=(nv.min(0)+nv.max(0))/2
    span=np.ptp(source@seed,axis=0)
    scale=np.maximum(.17,span/np.ptp(nv,axis=0))
    q=np.r_[np.zeros(3),np.zeros(3),np.log(scale)]
    local_center=((source@seed).max(0)+(source@seed).min(0))/2
    step=np.r_[np.full(3,.090),np.full(3,.095),np.full(3,.100)]

    def transform(params,p):
        position=params[:3]
        m=seed@matrices(params[3:6])
        s=np.exp(params[6:])
        return ((p-lc)*s+local_center)@m.T+position,m,s

    def loss(params):
        p,_,_=transform(params,pts)
        a,b=distances(p,dest)
        loss_geo=.36*np.mean(a)+.64*np.mean(b)
        qa=np.quantile(p,[.025,.975],axis=0)
        qb=np.quantile(dest,[.025,.975],axis=0)
        return loss_geo+.09*np.abs(qa-qb).mean()

    score=loss(q)
    for _ in range(35):
        improved=False
        for i in range(len(q)):
            proposals=np.tile(q,(2,1))
            proposals[:,i]+=step[i]*np.array([-1,1])
            scores=[loss(p) for p in proposals]
            winner=int(np.argmin(scores))
            if scores[winner]<score-2.e-6:
                score=scores[winner]
                q=proposals[winner]
                improved=True
        if not improved:
            step*=.67
            if max(step)<.003:
                break
    pos,m,s=transform(q,np.zeros((1,3)))
    return {'kind':kind,'position':(pos[0]+pivot).tolist(),'matrix':m.tolist(),
            'scale':s.tolist(),'surface_sample_score_m':float(score)}

def build_anchor_plan():
    m1,m2,_=anchor_seed()
    options=[fit_stock('894',tris_for(BOW_CROWN),m1,flip=f) for f in [False, True]]
    shaft_options=[fit_stock(k,tris_for(BOW_SHANK),m2,flip=f) for k in ('893','1194') for f in (False,True)]
    print('Crown options',[(a['kind'],a['surface_sample_score_m']) for a in options],flush=True)
    print('Anchor shank options',[(a['kind'],a['surface_sample_score_m']) for a in shaft_options],flush=True)
    chosen=[min(options,key=lambda a:a['surface_sample_score_m']),min(shaft_options,key=lambda a:a['surface_sample_score_m'])]
    (D/'anchors_fit.json').write_text(json.dumps(dict(chosen=chosen,crowns=options,shanks=shaft_options),indent=2),encoding='utf8')
    return chosen

class Ship:
    def __init__(self):
        self.root=ET.parse(INPUT).getroot()
        self.ship=self.root.find('ship')
        self.groups=group_ids(self.ship)
        self.parts={int(p.get('instanceId')):p for p in self.ship.findall('part')}
        self.start=len(self.parts)
        self.next=max(self.parts)+1
        self.changed={}
        self.removed={}
        self.added={}
        self.details={}
        self.old_groups=copy.deepcopy(self.groups)

    def remove(self, i, reason):
        self.ship.remove(self.parts.pop(i))
        for values in self.groups.values():
            if i in values:
                values.remove(i)
        self.removed[i]=reason

    def place(self, element, group, reason, instance=None):
        if instance is not None:
            self.ship.remove(self.parts[instance])
            self.changed[instance]=reason
        else:
            instance=self.next
            self.next+=1
            self.groups[group].append(instance)
            self.added[instance]=reason
        element.set('instanceId',str(instance))
        self.parts[instance]=element
        self.ship.append(element)
        return instance

    def solid(self, vertices, group, reason, color=HULL, ignore=False, instance=None):
        v=np.asarray(vertices)
        if N.volume(v,N.F)<0:
            v=v[[1,0,3,2,5,4,7,6]]
        v=B.orient(v)
        pivot=np.round(v.mean(0)*4)/4
        v32=(v-pivot).astype(np.float32).astype(float)
        if N.volume(v32,N.F)<1e-9 or B.jacobian_min(v32[:4],v32[4:])<-5e-9:
            raise ValueError(('Invalid new 701',reason,v.round(5).tolist()))
        fmt=lambda x:format(float(np.float32(x)),'.9g') if abs(x)>1e-10 else '0'
        p=ET.Element('part',id='701',instanceId='0')
        if instance is not None:
            for name,val in self.parts[instance].attrib.items():
                if name not in ('instanceId','id'):
                    p.set(name,val)
        if ignore:
            p.set('ignorePhysics','true')
        ET.SubElement(p,'vertexData',sym='None',**{k+a:fmt(v32[j,i]) for j,k in enumerate(N.PRE) for i,a in enumerate('xyz')})
        ET.SubElement(p,'position',**dict(zip('xyz',map(fmt,pivot))))
        ET.SubElement(p,'rotation',x='0',y='0',z='0')
        ET.SubElement(p,'scale',x='1',y='1',z='1')
        if instance is not None:
            for name in ('color','armor'):
                p.append(copy.deepcopy(self.parts[instance].find(name)))
        else:
            ET.SubElement(p,'color',hex=color,gloss='0')
            ET.SubElement(p,'armor',value='12')
        return self.place(p,group,reason,instance)

    def plate(self, quad, inward, group, reason, color=HULL, instance=None):
        q=np.asarray(quad)
        v=q[[0,1,3,2]]
        d=np.asarray(inward)
        w=(q+d)[[0,1,3,2]]
        return self.solid(np.r_[v,w],group,reason,color,instance=instance)

    def strip(self, outer, inner, group, reason, color=HULL):
        return self.solid(np.r_[outer,inner],group,reason,color)

    def native(self, kind, pos, angle, scale, group, reason, instance=None):
        p=ET.Element('part',id=str(kind),instanceId='0',ignorePhysics='true')
        for tag,vec in [('position',pos),('rotation',angle),('scale',scale)]:
            ET.SubElement(p,tag,**{a:N.fmt(val,7) for a,val in zip('xyz',vec)})
        ET.SubElement(p,'color',hex=IRON,gloss='0')
        ET.SubElement(p,'armor',value='5')
        return self.place(p,group,reason,instance)

    def round(self, a,b, ra,rb,reason,instance=None,ignore=True):
        p=N.make_round_hull(0,a,ra,b,rb,color=HULL,armor=12,decimals=8,physics=not ignore)
        return self.place(p,'Shafts and Rudder',reason,instance)

    def finish(self):
        pg=self.ship.find('partGroups')
        for g in pg:
            ids=self.groups[g.get('name')]
            g.set('ids',','.join(map(str,ids)))
            if int(g.get('primary')) not in ids:
                g.set('primary',str(ids[0]))
        # Keep the original root state and stable game instance IDs.
        for part in sorted(self.ship.findall('part'),key=lambda p:int(p.get('instanceId')),reverse=True):
            self.ship.remove(part)
            self.ship.insert(0,part)
        self.ship.set('description','Grozovoi V8 | V4 hull refit with faired stern, bow details and stock anchors')
        self.ship.set('alwaysgeneratenewthumbnail','True')
        ET.indent(self.root,space='  ')
        OUT.mkdir(exist_ok=True)
        ET.ElementTree(self.root).write(MODEL,encoding='utf-8',xml_declaration=True)

def install_anchors(ship, plan):
    group='Bow Anchors'
    ids=list(ship.groups[group])
    for i in ids:
        old=ship.parts[i]
        s=np.sign(float(old.find('position').get('x')))
        mat=np.diag([s,1.,1.])
        f=plan[0] if old.get('id')=='894' else plan[1]
        rot=mat@np.array(f['matrix'])@mat
        position=mat@np.array(f['position'])
        size=mat@np.array(f['scale'])
        ship.native(f['kind'],position,euler(rot),size,group,'Realigned stock crown or shank to OBJ anchor',i)
    ship.details['anchors']=plan

if __name__=='__main__':
    build_anchor_plan()


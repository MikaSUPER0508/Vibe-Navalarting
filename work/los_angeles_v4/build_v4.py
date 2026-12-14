from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import json
import sys
import xml.etree.ElementTree as ET

import numpy as np

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'los_angeles_v2'))
from build_v2 import Source, Ship, F, mesh, digest, crossing, section, hull_quad, make_foil
from verify_v2 import decode, jacobians

OUT = D.parents[1]/'outputs'/'Los_Angeles_I_V4'
BASE = D/'Player_V3.na'
MODEL = OUT/'Los_Angeles_I_V4.na'
SOURCE = next((D/'reference').glob('*.zip'))
HULL_GROUPS = ('Hull underwater','Waterline transition','Hull topside')
SOURCE_HASH = '59bb3d22ddd7e5e6e56be00a53e0cdefc1bc51d1e4ab621c5904599a8ed572e4'
MIDLINE = np.array([-.25,-.15,-.08,-.03,.03,.08,.15,.25])
BANDS = 14


def cut_at(tri, axis, level, coordinates):
    lo, hi = tri[:,:,axis].min(),tri[:,:,axis].max()
    return section(tri,axis,float(np.clip(level,lo+2e-6,hi-2e-6)),coordinates)


def refine(stations, sections, forced, *, spacing, tolerance, limit):
    selected = sorted(set([0,len(stations)-1,*[int(np.argmin(abs(stations-x))) for x in forced]]))
    sections = sections.reshape(len(stations),-1,sections.shape[-1])
    while len(selected)<limit:
        worst=(-1,0)
        for a,b in zip(selected,selected[1:]):
            if b-a<2:
                continue
            inner=stations[a+1:b]
            u=(inner-stations[a])/(stations[b]-stations[a])
            estimated=sections[a]+u[:,None,None]*(sections[b]-sections[a])
            errors=np.linalg.norm(sections[a+1:b]-estimated,axis=-1).max(axis=1)
            errors[np.minimum(inner-stations[a],stations[b]-inner)<spacing]=-1
            j=int(np.argmax(errors))
            worst=max(worst,(errors[j],a+j+1))
        if worst[0]<tolerance:
            break
        selected=sorted([*selected,worst[1]])
    return np.array(selected)


class Body:
    def __init__(self,src):
        self.src=src

    @lru_cache(None)
    def cut(self,z):
        return cut_at(self.src.hull,2,min(z,self.src.zmax-.005),(0,1))

    def radius(self,z,y):
        cross=crossing(self.cut(z),1,float(y))
        x=max(abs(cross),default=0.)
        if 34.55<z<38.95 and -2.65<y<-.25:
            # Maintain the reference skin between separate side details.
            p=(z-34.55)/(38.95-34.55)
            a,b=[max(abs(crossing(self.cut(e),1,float(y))),default=0.) for e in (34.55,38.95)]
            x=max(x,(1-p)*a+p*b)
        return x

    @lru_cache(None)
    def profile(self,z):
        seg=self.cut(z)
        y0,y1=seg[:,:,1].min(),seg[:,:,1].max()
        size=y1-y0
        lo,hi=np.clip(MIDLINE,y0+.12*size,y1-.12*size)[[0,-1]]
        if hi-lo < .10*size:
            lo,hi=y0+.40*size,y0+.60*size
        stripe=np.interp(MIDLINE,MIDLINE[[0,-1]],[lo,hi])
        curve=1-np.cos(np.linspace(0,np.pi/2,BANDS+1))
        lower=y0+(lo-y0)*curve[:-1]
        crown_curve=np.unique(np.r_[curve,.0013,.0034])
        upper=y1-(y1-hi)*crown_curve[-2::-1]
        ys=np.r_[lower,stripe,upper]
        # A sub-centimetre keel/crown flat keeps every 701 a valid solid.
        minimum=min(.005,.20*abs(seg[:,:,0]).max())
        xs=[max(self.radius(z,y),minimum) for y in ys]
        return np.c_[xs,ys]

    def add(self,ship,palette):
        lo,hi=self.src.zmin,self.src.zmax
        mandatory=[lo+.025,-51.,-43.,-35.,30.,34.55,38.95,47.,51.,53.5,54.,54.054,hi-.006]
        z=np.unique(np.r_[np.linspace(lo,hi,650),self.src.hull[:,:,2].ravel().round(6),mandatory,lo,hi])
        z=z[(z>=lo)&(z<=hi)]
        z=np.unique(np.r_[lo,z[(z>lo+1e-5)&(z<hi-1e-5)],hi])
        profile=np.array([self.profile(float(x)) for x in z])
        k=refine(z,profile,mandatory,spacing=.017,tolerance=.012,limit=46)
        for za,zb,a,b in zip(z[k],z[k][1:],profile[k],profile[k][1:]):
            for j in range(len(a)-1):
                if j < BANDS:
                    group,color=HULL_GROUPS[0],palette['lower']
                elif j >= BANDS+len(MIDLINE)-1:
                    group,color=HULL_GROUPS[2],palette['upper']
                else:
                    group=HULL_GROUPS[1]
                    color=palette['stripe'][j-BANDS]
                    if min(a[j,1],b[j,1])>.16 and za>53.9:
                        color=palette['upper']
                ship.part(group,hull_quad(b[j],b[j+1],zb),hull_quad(a[j],a[j+1],za),color)
        return z[k],profile[k]


def chord_section(profile, axis, coordinate, chord_samples, *, centered=False, floor=.0013):
    values=profile.reshape(-1,2)
    aft,fore=values[:,0].min(),values[:,0].max()
    zs=aft+np.asarray(chord_samples)*(fore-aft)
    out=np.empty((len(zs),2,3))
    out[:,:,axis]=coordinate
    out[:,:,2]=zs[:,None]
    for j,z in enumerate(zs):
        q=np.clip(z,aft+min(.00001,(fore-aft)*.04),fore-min(.00001,(fore-aft)*.04))
        hit=crossing(profile,0,float(q))
        if not len(hit):
            hit=values[np.argmin(abs(values[:,0]-q)),1:]
        lo,hi=min(hit),max(hit)
        center=0. if centered else (lo+hi)/2
        half=max((hi-lo)/2,floor)
        out[j,:,1-axis]=[center-half,center+half]
    return out


def sail(ship,src,color):
    tri=src.groups['sail_surfaced_10'][0]
    # Horizontal sections stay constant from just above the root to the bridge top.
    # The source's base wedge extends into the hull and is joined by a hidden solid.
    chord=np.r_[0,.008,.025,.046,.079,.128,.195,.295,.422,.565,.704,.82,.905,.956,.986,1.]
    start=5.46
    stop=float(tri[:,:,1].max())
    samples=np.unique(np.r_[np.linspace(start,stop,130),tri[:,:,1].ravel().round(6),start,stop])
    samples=samples[(samples>=start)&(samples<=stop)]
    data=np.array([chord_section(cut_at(tri,1,q,(2,0)),1,q,chord,centered=True) for q in samples])
    rows=refine(samples,data,[5.46,5.55,9.30,10.33,10.66,11.02,11.19,11.30,11.36],
                spacing=.016,tolerance=.025,limit=20)
    parts=data[rows]
    root=parts[0].copy()
    root[:,:,1]=5.20
    make_foil(ship,'Sail',np.concatenate(([root],parts)),color)
    return samples[rows]


def right_pair(tris,offset=0.):
    return [(t+[offset,0,0])*[np.sign(t[:,:,0].mean()),1,1] for t in tris]


def plane_section(t, x, chords, a, b):
    samples=[]
    for l,r,tri in zip(a,b,t):
        pos=np.clip(x,l,r)
        samples.append(chord_section(cut_at(tri,0,pos,(2,1)),0,x,chords))
    return np.mean(samples,axis=0)


def paired_planes(ship,src,color):
    paired=defaultdict(lambda:[[],[]])
    specs=(('Sail plane roots',right_pair(src.groups['sail_surfaced_10'][1:3]),
            [.53,.7,.88,1.018,1.038,1.045,1.052]),
           ('Sail plane leaves',right_pair(src.groups['sailplanes_8'], -.0034404695552849055),
            [1.0565,1.35,1.9,2.8,3.7,4.22,4.413,4.437,4.458,4.477,4.494,4.514,
             4.532,4.545,4.552,4.557,4.55860]))
    chord=[0,.012,.036,.075,.135,.22,.325,.445,.565,.68,.78,.86,.923,.964,.987,1.]
    for name,tri,stations in specs:
        low,high=np.array([[a[:,:,0].min(),a[:,:,0].max()] for a in tri]).T
        plates=np.array([plane_section(tri,x,chord,low,high) for x in stations])
        if name=='Sail plane leaves':
            # Continue the element root inside the fixed shoulder. The visible outside
            # the shoulder retains the local leading edge and thin trailing edge.
            hidden=plates[0].copy()
            hidden[:,:,0]=1.015
            hidden[:,:,2]=20.22+(hidden[:,:,2]-20.0)*.91
            hidden[:,:,1]=8.59+(hidden[:,:,1]-8.59)*.76
            plates=np.concatenate(([hidden],plates))
        make_foil(ship,name,plates,color,paired[name])
    return paired


def groups(ship):
    return {node.get('name'):node for node in ship.findall('./partGroups/group')}


def as_ids(group):
    return [int(v) for v in group.get('ids').split(',') if v]


def build():
    root=ET.parse(BASE)
    s=root.find('ship')
    source=Source(SOURCE)
    assert source.obj_hash==SOURCE_HASH and 'Los Angeles I V3' in s.get('description','')
    before={int(p.get('instanceId')):p for p in s.findall('part')}
    assert len(before)==1460
    by_name=groups(s)
    replace_names=(*HULL_GROUPS,'Sail')
    deleted={i for name in replace_names for i in as_ids(by_name[name])}
    old_planes=[]
    for i in as_ids(by_name['Control leaves']):
        v=decode(before[i])
        if v[:,2].min()>19.8 and v[:,2].max()<23.5 and 8.0<v[:,1].min()<9.1:
            old_planes.append(i)
    assert len(old_planes)==48
    deleted.update(old_planes)
    palette={}
    def paint(i): return before[i].find('color').get('hex')
    palette['lower']=paint(as_ids(by_name[HULL_GROUPS[0]])[0])
    palette['upper']=paint(as_ids(by_name[HULL_GROUPS[-1]])[0])
    palette['stripe']=list(dict.fromkeys(paint(i) for i in as_ids(by_name[HULL_GROUPS[1]])))[:7]
    assert len(palette['stripe'])==7
    color=paint(as_ids(by_name['Sail'])[0])
    generated=Ship(source)
    body_z,body_ring=Body(source).add(generated,palette)
    sail_y=sail(generated,source,color)
    pairs=paired_planes(generated,source,color)
    new_ids={}
    next_id=max(before)+1
    for i,p in enumerate(generated.ship):
        identity=next_id+i
        new_ids[int(p.get('instanceId'))]=identity
        p.set('instanceId',str(identity))
        s.insert(len(before)-len(deleted)+i,p)
    for ident in deleted:
        s.remove(before[ident])
    # Restore part order before serializing the original non-part metadata.
    for p in reversed(s.findall('part')):
        s.remove(p)
        s.insert(0,p)
    for name,g in list(by_name.items()):
        left=[i for i in as_ids(g) if i not in deleted]
        if name in generated.groups:
            left.extend(new_ids[int(i)] for i in generated.groups[name])
        assert left
        if int(g.get('primary')) not in left:
            g.set('primary',str(left[0]))
        g.set('ids',','.join(map(str,left)))
    for name in pairs:
        ids=[new_ids[int(i)] for i in generated.groups[name]]
        node=ET.SubElement(s.find('partGroups'),'group',name=name,hotkey='-1',primary=str(ids[0]),ids=','.join(map(str,ids)))
    s.set('description','Los Angeles I V4 | Rebuilt cylindrical hull, rounded bow and taper, and paired sail planes')
    s.set('alwaysgeneratenewthumbnail','True')
    OUT.mkdir(exist_ok=True)
    ET.indent(root,space='  ')
    root.write(MODEL,encoding='utf-8',xml_declaration=True)
    data={name:[new_ids[int(i)] for i in ids] for name,ids in generated.groups.items()}
    metadata=dict(sha256=digest(MODEL),base_sha256=digest(BASE),obj_sha256=source.obj_hash,
                  source_zip_sha256=digest(SOURCE),removed_ids=sorted(deleted),old_sail_planes=old_planes,
                  new_ids=data,mirror_pairs={name:[[new_ids[i] for i in leaf] for leaf in rows]
                                           for name,rows in pairs.items()},body_stations=body_z.tolist(),
                  sail_stations=sail_y.tolist(),coordinate_system={'bow':'+Z','up':'+Y','starboard':'+X'})
    (D/'build.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8')
    np.savez(D/'built.npz',native=np.array(generated.seams),body_z=body_z,body_ring=body_ring)
    print('replaced',len(deleted),'new',sum(map(len,data.values())),{k:len(v) for k,v in data.items()})


if __name__=='__main__':
    build()

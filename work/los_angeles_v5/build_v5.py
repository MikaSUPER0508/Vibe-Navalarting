from functools import lru_cache
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'los_angeles_v4'))
import build_v4 as V4
from build_v4 import Source, SOURCE, Ship, F, mesh, digest, crossing, section, hull_quad, groups, as_ids, decode

OUT = D.parents[1]/'outputs'/'Los_Angeles_I_V5'
BASE = D/'Player_V4.na'
MODEL = OUT/'Los_Angeles_I_V5.na'
START = 30.
FAIRED = 39.
PAINT = np.array([-.245,-.150,-.080,-.038,0.,.052,.098,.150])
CLOSE = .00025
BANDS = V4.BANDS
TOP = BANDS + 7
HULL = V4.HULL_GROUPS
REDS = ('763328','703329','6B392C','503B2A','453A2A','403E2E','3D3F30')
LOWER = 1-np.cos(np.linspace(0,np.pi/2,BANDS+1))
UPPER = 1.-np.unique(np.r_[LOWER,.0013,.0034])[::-1]


def smooth(t):
    t=np.clip(t,0,1)
    return t*t*(3-2*t)


class Bow:
    def __init__(self,source,first):
        self.source=source
        self.first=first
        self.end=source.zmax
        self.aft_rails=first[BANDS:TOP+1,1]
        self.stop=[self.termination(y) for y in PAINT]

    @lru_cache(None)
    def cut(self,z):
        return section(self.source.hull,2,min(z,self.end-.0035),(0,1))

    def rails(self,z):
        t=smooth((z-START)/(FAIRED-START))
        return self.aft_rails+(PAINT-self.aft_rails)*t

    def termination(self,height):
        a,b=self.end-.35,self.end-.0035
        for _ in range(38):
            m=(a+b)/2
            if self.cut(m)[:,:,1].min()<height-CLOSE:
                a=m
            else:
                b=m
        return (a+b)/2

    def width(self,z,sec,y):
        widths=crossing(sec,1,float(y))
        x=max(abs(widths),default=0.)
        if 34.55<z<38.95 and -2.65<y<-.25:
            u=(z-34.55)/(38.95-34.55)
            a,b=[max(abs(crossing(self.cut(t),1,float(y))),default=0.) for t in (34.55,38.95)]
            x=max(x,(1-u)*a+u*b)
        return x

    @lru_cache(None)
    def profile(self,z):
        if z==START:
            return self.first
        sec=self.cut(z)
        points=sec.reshape(-1,2)
        base_limits=np.array([points[:,1].min(),points[:,1].max()])
        width=.10*smooth((z-52.85)/.22)*smooth((53.965-z)/.09)
        if width>1.e-5:
            sections=[self.cut(float(z+u*width)) for u in (-1,-.5,0,.5,1)]
            weights=np.array([1,4,6,4,1])/16
            levels=np.array([[s[:,:,1].min(),s[:,:,1].max()] for s in sections])
            y0,y1=weights@levels
        else:
            y0,y1=base_limits
        h=np.clip(self.rails(z),y0,y1)
        y=np.r_[np.interp(LOWER,[0,1],[y0,h[0]])[:-1],h,
                np.interp(UPPER,[0,1],[h[-1],y1])[1:]]
        width_floor=min(.0035,.18*abs(points[:,0]).max())
        if width>1.e-5:
            u=(y-y0)/(y1-y0)
            shells=[]
            for local,(lo,hi) in zip(sections,levels):
                shells.append([max(self.width(z,local,k),width_floor) for k in lo+u*(hi-lo)])
            x=weights@np.array(shells)
        else:
            x=np.array([max(self.width(z,sec,k),width_floor) for k in y])
        if z > self.end-.0035:
            # Small terminal closure. Keep each native face resolvable in float32.
            q=(z-(self.end-.0035))/.0035
            y=(y0+y1)/2 + (y-(y0+y1)/2)*(1.-.46*q)
            x=np.maximum(.0015,x*(1.-.60*q))
        return np.c_[x,y]

    def stations(self):
        tip=self.end-.0035
        mandatory=np.r_[np.linspace(START,52.5,16),34.55,38.95,FAIRED,53.,53.25,53.40,53.46,53.50,53.55,53.7,53.78,53.83,53.87,53.91,
                        np.linspace(53.92,54.06,15),self.stop,tip,self.end]
        raw=np.unique(np.r_[mandatory,np.linspace(START,tip,390),self.source.hull[:,:,2].ravel().round(7)])
        raw=raw[(raw>=START)&((raw<=tip)|(raw==self.end))]
        block=np.array([self.profile(float(z)) for z in raw])
        chosen=V4.refine(raw,block,mandatory,spacing=.028,tolerance=.007,limit=69)
        return raw[chosen]

    def add(self,builder):
        chosen=self.stations()
        info=[]
        for za,zb in zip(chosen,chosen[1:]):
            # A paint layer ends where its upper rail meets the source keel.
            first_band=np.searchsorted(self.stop,(za+zb)/2)
            first_index=0 if first_band==0 else BANDS+first_band-1
            a,b=[self.profile(float(z)) for z in [za,zb]]
            for j in range(first_index,len(a)-1):
                if j<BANDS:
                    name,color=HULL[0],'7F4134'
                elif j<TOP:
                    name,color=HULL[1],REDS[j-BANDS]
                else:
                    name,color=HULL[2],'2A2B28'
                builder.part(name,hull_quad(b[j],b[j+1],zb),hull_quad(a[j],a[j+1],za),color)
                info.append([float(za),float(zb),j])
        return chosen,info


def build():
    source=Source(SOURCE)
    assert source.obj_hash==V4.SOURCE_HASH
    tree=ET.parse(BASE); s=tree.find('ship'); g=groups(s)
    assert 'Los Angeles I V4' in s.get('description','')
    old={int(p.get('instanceId')):p for p in s.findall('part')}
    old_hull=[i for n in HULL for i in as_ids(g[n])]
    vertices={i:decode(old[i]) for i in old_hull}
    section_parts=[i for i,v in vertices.items() if v[:,2].min()<START-.0002 and abs(v[:,2].max()-START)<.0002]
    assert len(section_parts)==37
    # Extract the actual join from the player's save and hold it exactly.
    pts=np.concatenate([vertices[i][:4] for i in section_parts]); points=pts[pts[:,0]>0,:2]
    ordered=points[np.argsort(points[:,1])]
    row=[ordered[0]]
    for v in ordered[1:]:
        if abs(v[1]-row[-1][1])>1e-5:
            row.append(v)
    assert len(row)==38
    bow=Bow(source,np.array(row)); generated=Ship(source)
    z,cell=bow.add(generated)
    remove={i for i,v in vertices.items() if v[:,2].min()>=START-.0002}
    for i in remove:
        s.remove(old[i])
    location=list(s).index(s.find('partGroups'))
    start=max(old)
    for k,part in enumerate(generated.ship,start=1):
        part.set('instanceId',str(start+k));s.insert(location+k-1,part)
    for name in HULL:
        remaining=[i for i in as_ids(g[name]) if i not in remove]
        remaining.extend(start+int(i) for i in generated.groups[name])
        group=g[name]; group.set('ids',','.join(map(str,remaining)))
        if int(group.get('primary')) not in remaining:
            group.set('primary',str(remaining[0]))
    s.set('description','Los Angeles I V5 | Rebuilt bow waterline and terminal color bands')
    s.set('alwaysgeneratenewthumbnail','True')
    OUT.mkdir(exist_ok=True); ET.indent(tree.getroot(),space='  ')
    tree.write(MODEL,encoding='utf-8',xml_declaration=True)
    meta={'base_sha256':digest(BASE),'sha256':digest(MODEL),'obj_sha256':source.obj_hash,
          'z_join':START,'first_source_line_z':FAIRED,'stations':z.tolist(),'terminations':bow.stop,
          'colors':list(REDS),'removed':sorted(remove),'created':[start+x+1 for x in range(len(cell))],
          'new_cells':cell}
    (D/'build.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
    np.savez(D/'geometry.npz',shared=bow.first,vertices=np.array(generated.seams))
    print('Bow rebuilt',len(remove),len(cell),len(z),bow.stop,flush=True)


if __name__=='__main__':build()

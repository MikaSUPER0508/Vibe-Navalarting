from plan import *
from copy import deepcopy
from collections import defaultdict,Counter
from itertools import pairwise
from math import ceil
from build_v25 import fmt,set_vec,splice,plane_prism,native_points
from build_v24 import simplify

OUT=ROOT/'outputs/Petropavlovsk_V26_Marked_Platform_Rails.na'
EXPECTED='4bc0349acdc3136bebad0acb0022e72fa7f316dbc0e36aae12d3aee64b322974'
COLOR='6F7275'

def unit(a):
    return a/np.linalg.norm(a)

def offset_boundary(boundary,distance):
    p=np.asarray(boundary)
    end=np.roll(p,-1,axis=0)-p
    normals=np.c_[-end[:,1],end[:,0]]
    normals/=np.linalg.norm(normals,axis=1)[:,None]
    prev=np.roll(normals,1,axis=0)
    corner=normals+prev
    return p+distance*corner/np.sum(corner*normals,axis=1)[:,None]

def sides(poly):
    return np.vstack((poly,poly[::-1]*[-1,1]))

def split(a,c,d):
    n=max(1,ceil(np.linalg.norm(c-a)/d))
    return list(pairwise(np.linspace(a,c,n+1)))

def world(xz,y):
    return np.insert(xz,1,y)

def data_for(path):
    return read_parts(path)

def build():
    assert fp(BASE)==fp(L)==EXPECTED
    _,ship,parts,groups=data_for(BASE)
    assert len(parts)==6243 and all(col(parts[i])=='557B40' for i in range(16852,16860))
    replace={}
    added={}
    group_add=defaultdict(list)
    categories=defaultdict(list)
    sections=[]
    id_base=max(parts)+1
    def instance(reuse=None):
        return id_base+len(added) if reuse is None else reuse
    def save(p,label,reuse=None):
        i=int(p.get('instanceId'))
        if reuse is not None:
            assert i==reuse and i in parts and i not in replace
            replace[i]=p
        else:
            assert i not in parts and i not in added
            added[i]=p
            for k in ('4','9'):
                group_add[k].append(i)
        categories[label].append(i)
    def regular(a,c,y,ymin,ymax,label,reuse=None):
        delta=c-a
        length=float(np.linalg.norm(delta))
        code,nominal=min([(800,1),(801,2),(802,3),(803,5)],key=lambda item:abs(np.log(length/item[1])))
        stretch=length/nominal
        assert .42<=stretch<=1.25,(label,length,stretch)
        center=(a+c)/2
        p=deepcopy(parts[16300])
        p.set('id',str(code));p.set('instanceId',str(instance(reuse)))
        set_vec(p,'position',world(center,y+ymin))
        set_vec(p,'rotation',(0,float(np.degrees(np.arctan2(*delta)))%360,0))
        set_vec(p,'scale',(1,(ymax-ymin)/1.05,stretch))
        p.find('color').set('hex',COLOR)
        save(p,label,reuse)
    def post(pt,y,ystart,yend,label):
        # Type 0 adjustable block, 36 x 36 mm square section.
        i=instance()
        p=ng.make_round_hull(i,(0,y+ystart,0),.018,(0,y+yend,0),.018,COLOR,0,5,False,7)
        set_vec(p,'position',world(pt,y+(ystart+yend)/2))
        p.find('data').attrib.update(upCurve='0',downCurve='0')
        save(p,label)
    def short(a,c,y,ystart,yend,label):
        for h in (.34,.67,yend-.016):
            p=ng.make_round_hull(instance(),world(a,y+h),.016,world(c,y+h),.016,COLOR,0,5,False,7)
            save(p,label)
    def route(path,y,label,loop=False,reuse_edges=None,height=1.0,footdrop=.005):
        tr=deck_at(y)
        p=np.asarray(path,float)
        if loop:p=np.vstack((p,p[:1]))
        pairs=list(pairwise(p))
        counters=set()
        ymin=-footdrop
        for j,(a,c) in enumerate(pairs):
            d=np.linalg.norm(c-a)
            samples=np.linspace(a,c,max(4,ceil(d/.025)))
            # This also checks the inserts between panel joints.
            assert np.all(in_plan(samples,tr,eps=.0005)),(label,j,a,c,samples[~in_plan(samples,tr,eps=.0005)])
            if d<.42:
                for k,v in ((j,a),((j+1)%(len(p)-int(loop)),c)):
                    if k not in counters:
                        post(v,y,ymin,height,label)
                        counters.add(k)
                short(a,c,y,ymin,height,label)
            else:
                for e,(a1,c1) in enumerate(split(a,c,3.52)):
                    reuse=(reuse_edges or {}).get(j) if e==0 else None
                    regular(a1,c1,y,ymin,height,label,reuse)
            sections.append((label,y,j,a.tolist(),c.tolist()))
        # Check the full prefab footprints against the floor after constructing each route.
        for i in categories[label]:
            obj=added.get(i,replace.get(i))
            v,f=load_mesh(obj,stock)
            if not np.all(in_plan(v[:,[0,2]],tr,eps=.005)):
                bad=v[~in_plan(v[:,[0,2]],tr,eps=.005)]
                raise ValueError((label,i,'outside deck',bad[0].round(5).tolist()))
            assert v[:,1].max()<=y+height+.00001,(label,i,'height')

    # Build the inset perimeter from the eight green deck plates. The source
    # OBJ traces the same closed contour at this station.
    outer=sides(np.array([[.3465,-21.3915],[.4965,-21.2715],[.5865,-18.80548],
                            [1.2,-16.8],[1.15,-16.29943],[1.0614,-15.855],
                            [.81294,-15.483045],[.43946,-15.23309],[.002,-15.14589]]))
    path=offset_boundary(outer,.049)
    # The short tapered tip joins at the miter from its two adjacent edges.
    path=np.delete(path,9,axis=0)
    path[8]=[0.,np.mean(path[[8,9],1])]
    route(path,24.3355,'green_roof',loop=True,reuse_edges={1:1334,14:1333})

    # Connect the near-funnel lower approaches to the ends of the existing rails.
    for s,old_id in ((-1,16296),(1,16305)):
        p=parts[old_id]
        ends=native_points(p)
        e=ends[np.argmin(abs(ends[:,0]))][[0,2]]
        route([(s*2.202,1.925),e],10.8355,f'bridge_lower_{s}',height=1.029,footdrop=.016)
    # Bridge the open outside edges of the next landing and return toward
    # the existing side structure. Leave the inboard stair approach clear.
    for s,old_id in ((-1,16319),(1,16326)):
        p=parts[old_id]
        ends=native_points(p)
        e=ends[np.argmax(ends[:,2])][[0,2]]
        route([e,(s*2.17,6.128),(s*2.915,6.128)],13.0855,
              f'bridge_middle_{s}',height=1.029,footdrop=.016)
    # Guard the drop on the aft lip of the upper landing's external stairwell.
    route([(-1.563,6.712),(.295,6.712)],17.5855,'bridge_landing',height=1.029,footdrop=.016)

    assert set(replace)=={1333,1334}
    raw=splice(BASE.read_bytes(),replace,set(),added,group_add,ship)
    file=D/'candidate.na';file.write_bytes(raw)
    _,_,after,gg=data_for(file)
    assert after.keys()==parts.keys()|added.keys()
    assert {i for i in parts if signature(parts[i])!=signature(after[i])}==set(replace)
    for k,ids in groups.items():
        assert gg[k]==ids|set(group_add[k])
    OUT.write_bytes(raw)
    stat={'base_sha':fp(BASE),'sha':fp(OUT),'before':len(parts),'after':len(after),
          'updated':sorted(replace),'zones':{k:len(v) for k,v in categories.items()},
          'types':dict(Counter(p.get('id') for p in (added|replace).values())),
          'ids':dict(categories),'routes':sections}
    (D/'verification.json').write_text(json.dumps(stat,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in stat.items() if k not in ('ids','routes')}),flush=True)
    a,_=projection(after,loA,hiA,(-.44,1,-.34),[0,24.38,-18.27],945,620,75,stock)
    a.save(D/'green_after.jpg',quality=90)
    a,_=projection(after,loB,hiB,(-.91,.32,-.26),[0,14.1,5.6],945,700,65,stock)
    a.save(D/'bridge_after.jpg',quality=90)

if __name__=='__main__':build()


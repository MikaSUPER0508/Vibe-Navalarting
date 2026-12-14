from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
import csv
import json
import sys
import xml.etree.ElementTree as ET

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'alaska_v38'))
from survey_v38 import SAVES, ROOT, Finish, basis, groups, ids, load, meshes, native, np, points, world, xml_xyz
from build_v37 import geometry
from build_v34 import CATALOG
from layout import normals, unit
from radar_v36 import wall_height

LIVE=SAVES/'Alaska_Hull_V3.8.na'
INPUT=D/'input.na'
MODEL=D/'Alaska_Hull_V3.9.na'
STOCK=D/'stock.npz'
LIMIT=3500


class Revision(Finish):
    def __init__(self):
        self.tree,self.old=load(INPUT)
        self.ship=self.tree.find('ship');self.groups=groups(self.ship)
        self.stock=np.load(STOCK);self.mesh=meshes(self.old,self.stock)
        self.local={int(k):points(t) for k,t in self.stock.items()}
        self.lo={k:t.min(0) for k,t in self.local.items()}
        self.hi={k:t.max(0) for k,t in self.local.items()}
        with CATALOG.open(encoding='utf-8-sig',newline='') as f:
            self.catalog={int(r['原版ID']):r for r in csv.DictReader(f)}
        self.objects,self.source,self.tris,_=geometry()
        self.opaque={i:self.objects[i].components() for i in (2,5,7,53)}
        self.next=max(self.old)+1
        self.added={};self.parts={};self.removed={};self.changed={}
        self.reason={};self.evidence={};self.details=defaultdict(list)

    def add_wall_tile(self, parent, v):
        p=self.old[parent];i=self.next;self.next+=1
        piece=native.make_vertex_hull(i,v,color=p.find('color').get('hex'),
              armor=int(p.find('armor').get('value')),physics=p.get('ignorePhysics')!='true',decimals=7)
        piece.find('color').attrib.update(p.find('color').attrib)
        self.parts[i]=piece
        self.added[i]=dict(code=701,label='Recessed vent wall tile',parent=parent,
                           groups=[name for name,g in self.groups.items() if parent in ids(g)])
        return i

    def save(self):
        for i,p in self.old.items():
            if i in self.removed:
                self.ship.remove(p)
            elif i in self.changed:
                j=list(self.ship).index(p);self.ship.remove(p);self.ship.insert(j,self.changed[i])
        for name,g in self.groups.items():
            old=ids(g);members=[i for i in old if i not in self.removed]
            members.extend(i for i,r in self.added.items() if name in r.get('groups',[r.get('group')]))
            if members!=old:
                g.set('ids',','.join(map(str,members)))
                if g.get('primary') is not None and int(g.get('primary')) in self.removed:
                    g.set('primary',str(members[0]))
        for j,p in enumerate(self.parts.values(),start=len(self.old)-len(self.removed)):
            self.ship.insert(j,p)
        count=len(self.ship.findall('part'));assert count<=LIMIT
        self.ship.set('description','Alaska | 68.81x OBJ | V3.9 sloped arrays, hangar and topside fittings')
        ET.indent(self.tree);self.tree.write(MODEL,encoding='utf-8',xml_declaration=True)
        data=dict(parts=count,limit=LIMIT,source=self.source,input_parts=len(self.old),
                  input_sha256=sha256(INPUT.read_bytes()).hexdigest(),model_sha256=sha256(MODEL.read_bytes()).hexdigest(),
                  added=self.added,changed=self.reason,removed=self.removed,evidence=self.evidence,details=self.details,
                  categories=dict(Counter(x['label'] for x in self.added.values())))
        (D/'Build.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
        print(f'{count} parts, {len(self.added)} added, {len(self.changed)} changed')
        print(data['categories']);print(self.evidence['hydro']['after'])


def radar(b):
    a,d=(native.mesh(b.old[i])[0] for i in (1485,1486))
    assert b.old[1486].find('color').get('hex')=='00FF00'
    # Recover the front slope of the source and lean the shared junction as
    # well, so each mounting face has one normal across both triangles.
    d[:2,0]=[1.,-1.];d[2:4,0]=[2.539,-2.539]
    x0=(d[0,0]+d[2,0])/2;za=d[4,2];zf=d[0,2]
    shift=(d[2,0]-d[0,0])*(zf-za)/(d[4,0]-x0)/2
    d[4:6,2]-=shift;d[6:8,2]+=shift
    a[:4]=d[4:];b.world_hull(1485,a,'Share the entire inclined mount seam')
    b.world_hull(1486,d,'Make both bearing faces planar and slanted upward')
    b.recolor(1486,'777C7A','Rebuild the marked radar bearing faces and restore the hull color')
    b.changed[1486].find('vertexData').set('sym','None')
    for i,start in ((2147,6),(1798,4)):
        shell=b.mesh[1486][start:start+2];n=unit(normals(shell).sum(0));frame=basis(n)
        p=b.old[i];size=xml_xyz(p.find('scale'));c=xml_xyz(p.find('position'))
        c+=n*((shell[0,0]-c)@n-.028*size[2])
        b.transform(i,c,frame,size,'Seat the original 306 radar parallel to the upward chamfer')
        b.details['radar'].append(dict(id=i,host=1486,faces=[start,start+2],outward=n.tolist()))


def hangar_frame(b):
    src={i:points(b.mesh[i]) for i in (2132,1341,2134)}
    assert all(b.old[i].find('color').get('hex')=='FF0000' for i in src)
    head=src[2134];yl=head[:,1].min();zt=-35.497;zi=-35.327
    bounds={i:(v.min(0),v.max(0)) for i,v in src.items()}
    boxes={i:([lo[0],lo[1],zt],[hi[0],yl,zi]) for i,(lo,hi) in bounds.items() if i!=2134}
    boxes[2134]=([bounds[2132][0][0],yl,zt],[bounds[1341][1][0],head[:,1].max(),zi])
    for i,(lo,hi) in boxes.items():
        lo,hi=np.array(lo),np.array(hi);w,h,l=hi-lo
        p=b.touch(i,'Replace the marked hangar trim with an aligned adjustable hull')
        p.set('id','0');q=ET.Element('data')
        for k,v in dict(height=h,length=l,frontWidth=w,backWidth=w,frontSpread=0,backSpread=0,
                        upCurve=0,downCurve=0,heightScale=1,heightOffset=0).items():
            q.set(k,native.fmt(v,7))
        p.insert(0,q)
        for tag,array in [('position',(lo+hi)/2),('rotation',[0,0,0]),('scale',[1,1,1])]:
            p.find(tag).attrib.update({k:native.fmt(v,7) for k,v in zip('xyz',array)})
        p.find('color').set('hex','838988')
        b.details['hangar_frame'].append(dict(id=i,lo=lo.tolist(),hi=hi.tolist()))


def net(b):
    source=json.loads((D.parent/'alaska_v37'/'Build.json').read_text('utf-8'))['details']['flight_net']
    up=np.array([0.,1.,0.]);angle=np.radians(10.)
    for r in source:
        i=r['id']
        if i not in b.old:
            continue
        p=b.old[i];assert p.get('id')=='345'
        anchor=np.array(r['hinge_local']);seat=world(p,anchor);out=np.array(r['outward'] if 'outward' in r else r['out']);out=unit(out-up*(out@up))
        x=np.cos(angle)*out+np.sin(angle)*up;z=np.cross(out,up)
        frame=np.column_stack((x,np.cross(z,x),z));size=xml_xyz(p.find('scale'))
        b.transform(i,seat-frame@(anchor*size),frame,size,'Raise the outboard edge ten degrees from the inner deck hinge')
        b.details['net'].append(dict(id=i,local_inside=anchor.tolist(),out=out.tolist(),seat=seat.tolist(),kind=r['kind']))


def build():
    from vents_v39 import recess
    from fittings_v39 import add_details
    from trim_v39 import trim
    b=Revision();radar(b);hangar_frame(b);net(b);recess(b);add_details(b)
    b.evidence['hydro']=trim(b);b.save()


if __name__=='__main__':
    build()

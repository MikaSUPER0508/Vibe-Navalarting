from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
import warnings
import xml.etree.ElementTree as ET

from survey_v34 import D, ROOT, INPUT, UPPER, geometry, groups, ids, load, meshes, native, np, xml_xyz
from layout import normals, unit
from sculpt import Decks
from scipy.spatial.transform import Rotation

MODEL = D/'Alaska_Hull_V3.4.na'
CATALOG = ROOT/'Navalart_Stock_Construction_Parts.csv'
if not CATALOG.exists():
    CATALOG = D.parent/'Navalart_Stock_Construction_Parts.csv'
LIMIT = 2300
STEEL = '777C7A'
DETAIL = '6C777A'
DARK = '52595C'
ROOF = '52575A'
BELOW = 'Underwater hull'


def basis(normal):
    normal = unit(normal)
    up = unit(np.array([0.,1.,0.])-normal*normal[1])
    return np.column_stack([np.cross(up,normal),up,normal])


class Build:
    def __init__(self):
        self.tree, self.old = load(INPUT)
        self.ship = self.tree.find('ship')
        self.groups = groups(self.ship)
        self.stock = np.load(D/'stock.npz')
        self.mesh = meshes(self.old,self.stock)
        self.local = {int(key): self.stock[key].reshape(-1,3) for key in self.stock.files}
        self.lo = {k:m.min(0) for k,m in self.local.items()}
        self.hi = {k:m.max(0) for k,m in self.local.items()}
        with CATALOG.open(encoding='utf-8-sig',newline='') as stream:
            self.catalog = {int(row['原版ID']):row for row in csv.DictReader(stream)}
        self.objects, self.source, self.tris, _ = geometry()
        self.components = self.objects[2].components()
        self.next = max(self.old)+1
        self.added = {}
        self.parts = {}
        self.removed = {}
        self.evidence = {}

    def source_points(self,key):
        return np.unique(self.tris[self.components[key]].reshape(-1,3),axis=0)

    def stock_part(self, key, label, position, scale, frame=None, color=STEEL, group=UPPER,
                   source=None, physics=False, armor=5):
        assert key in self.catalog or key == 306
        assert key in self.local and np.min(scale)>0
        frame = np.eye(3) if frame is None else frame
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore',message='Gimbal lock detected.*',category=UserWarning)
            a = Rotation.from_matrix(frame).as_euler('YXZ',degrees=True)[[1,0,2]]
        p = native._base(self.next,key,color,0,armor,physics)
        for tag, value in [('position',position),('rotation',a),('scale',scale)]:
            ET.SubElement(p,tag,**dict(zip('xyz',[native.fmt(x,7) for x in value])))
        ET.SubElement(p,'color',hex=color,gloss='0')
        ET.SubElement(p,'armor',value=str(armor))
        self.parts[self.next] = p
        self.added[self.next] = dict(code=key,label=label,group=group,source=source)
        self.next += 1
        return self.next-1

    def fit(self, key, label, center, size, frame=None, **kwargs):
        frame = np.eye(3) if frame is None else frame
        scale = np.asarray(size)/(self.hi[key]-self.lo[key])
        local_c = (self.hi[key]+self.lo[key])*.5
        return self.stock_part(key,label,center-frame@(local_c*scale),scale,frame,**kwargs)

    def box_at_source(self,key,code,label,color=STEEL,y_bottom=None):
        v=self.source_points(key)
        lo,hi=v.min(0),v.max(0)
        if y_bottom is not None:
            lo[1] = y_bottom
        return self.fit(code,label,(lo+hi)*.5,hi-lo,color=color,source=key)

    def beam(self,key,label,p,q,w,h,color=DETAIL,group=UPPER,source=None,physics=False):
        p,q=np.asarray(p),np.asarray(q)
        z=unit(q-p)
        side=np.array([1.,0.,0.]) if abs(z[0])<.92 else np.array([0.,0.,1.])
        x=unit(side-z*(side@z))
        frame=np.column_stack((x,np.cross(z,x),z))
        size=[w,h,np.linalg.norm(q-p)]
        if key in (726,1148):
            frame=frame[:,[0,2,1]]*np.array([1,1,-1])
            size=[size[0],size[2],size[1]]
        return self.fit(key,label,(p+q)*.5,size,frame,color=color,
                        group=group,source=source,physics=physics)

    def rail(self,label,p,q,height,source):
        p,q=np.asarray(p),np.asarray(q)
        z=unit(q-p)
        x=unit(np.cross([0,1,0],z))
        frame=np.column_stack((x,np.cross(z,x),z))
        length=np.linalg.norm(q-p)
        key = 808 if length<1.7 else 812
        nominal = 1 if key==808 else 3
        scale = [.85,height/(self.hi[key][1]-self.lo[key][1]),length/nominal]
        local = [0,float(self.lo[key][1])*scale[1],float((self.hi[key][2]+self.lo[key][2])*.5)*scale[2]]
        return self.stock_part(key,label,(p+q)*.5-frame@local,scale,frame,color=DETAIL,source=source)

    def remove(self, part_ids, reason):
        for i in part_ids:
            assert i in self.old
            self.removed[i] = reason

    def export(self):
        remove_ids = set(self.removed)
        for i,p in self.old.items():
            if i in remove_ids:
                self.ship.remove(p)
        new = defaultdict(list)
        for i,info in self.added.items():
            new[info['group']].append(i)
        for name,group in self.groups.items():
            member = [i for i in ids(group) if i not in remove_ids] + new[name]
            group.set('ids',','.join(map(str,member)))
            if group.get('primary') is not None and int(group.get('primary')) in remove_ids:
                group.set('primary',str(member[0]))
        for j,p in enumerate(self.parts.values(),start=len(self.old)-len(remove_ids)):
            self.ship.insert(j,p)
        count=len(self.old)-len(remove_ids)+len(self.parts)
        assert count<=LIMIT
        self.ship.set('description','Alaska | 68.81x OBJ | V3.4 native upper works and enclosed hangar')
        ET.indent(self.tree)
        self.tree.write(MODEL,encoding='utf-8',xml_declaration=True)
        keys=sorted({row['code'] for row in self.added.values()})
        stat=dict(input_sha256=sha256(INPUT.read_bytes()).hexdigest(),model_sha256=sha256(MODEL.read_bytes()).hexdigest(),
                  input_parts=len(self.old),parts=count,limit=LIMIT,source=self.source,source_object=self.objects[2].name,
                  catalog_sha256=sha256(CATALOG.read_bytes()).hexdigest(),
                  stock_codes={k:self.catalog[k]['中文名称'] if k in self.catalog else '美国AN/SPY-1相控阵雷达' for k in keys},
                  categories=dict(Counter(row['label'] for row in self.added.values())),
                  added=self.added,removed=self.removed,evidence=self.evidence)
        (D/'Build.json').write_text(json.dumps(stat,ensure_ascii=False,indent=2),encoding='utf-8')
        print(count,'parts',len(self.parts),'added',len(remove_ids),'removed')


def hangar(b):
    side = b.mesh[1467].reshape(-1,3)
    rear = side[:,2].min()
    cut = side[np.isclose(side[:,2],rear,atol=1e-5)]
    inner = cut[:,0].min()
    bottom,top = cut[:,1].min(),cut[:,1].max()
    roof = b.mesh[1470].reshape(-1,3)
    roof_width = abs(roof[np.isclose(roof[:,2],rear),0]).max()
    wall = b.fit(5,'Closed hangar wall',[0,(bottom+top)*.5,rear+.215],
                 [2*inner+.06,top-bottom+.036,.43],color=STEEL,physics=True,armor=8,source=0)
    door_z = rear-.025
    door_y = float(bottom+.055)
    door_width = 13.86
    door_top = float(top-.22)
    door = b.fit(5,'Closed hangar door',[0,(door_y+door_top)*.5,door_z],
                 [door_width,door_top-door_y,.10],color='616B6D',physics=True,source=0)
    ribs=[]
    for y in np.linspace(door_y+.34,door_top-.25,9):
        ribs.append(b.fit(1516,'Hangar door panel seam',[0,y,door_z-.056],[door_width-.1,.026,.024],
                          color='515B5F',source=0))
    for x in [-door_width*.5,door_width*.5]:
        b.fit(5,'Hangar door jamb',[x,(bottom+door_top)*.5,door_z-.02],
              [.18,door_top-bottom,.18],color='838988',source=0)
    b.fit(5,'Hangar door header',[0,door_top+.05,door_z-.017],[door_width+.20,.15,.16],color='838988',source=0)
    canopy = b.source_points(125)
    canopy_min,canopy_max = canopy.min(0),canopy.max(0)
    canopy_max[0]=min(canopy_max[0],roof_width)
    b.fit(5,'Flight deck door canopy',(canopy_min+canopy_max)*.5,[np.ptp(canopy[:,0]),.185,np.ptp(canopy[:,2])],
          color=DETAIL,source=125,physics=True)
    for key in (117,118,119):
        v=b.source_points(key); c=(v.min(0)+v.max(0))*.5
        b.beam(726,'Hangar approach lamp housing',c+[0,0,.095],c-[0,0,.095],.25,.25,
               color=DETAIL,source=key)
        hue = '9A3E34' if key==117 else ('AA8643' if key==119 else '648360')
        b.fit(5,'Hangar approach lamp lens',[0,c[1],v[:,2].min()-.024],[.138,.141,.043],color=hue,source=key)
    b.fit(5,'Hangar approach lamp channel',[0,(bottom+15.136)*.5,-35.604],
          [.105,15.136-bottom,.425],color=DETAIL,source=163)
    b.evidence['hangar']=dict(wall=wall,door=door,ribs=ribs,rear=float(rear),half_width=float(inner),
                              lower=float(bottom),upper=float(top),wall_overlap_m=.03)


def director_platforms(b):
    records=[]
    for source,first in zip((68,69,71,72),(1771,1789,1807,1825)):
        rim=range(first+2,first+18)
        b.remove(rim,'Replace rod-built director platform with one smooth disc')
        cap=b.mesh[first+1].reshape(-1,3)
        rod=np.concatenate([b.mesh[i].reshape(-1,3) for i in rim])
        center = (cap.min(0)+cap.max(0))*.5
        center[1]=(rod[:,1].min()+rod[:,1].max())*.5
        diameter=np.ptp(b.source_points(source)[:,0])
        deck=b.fit(726,'Smooth director platform',center,[diameter,.146,diameter],
                   color='626B6D',physics=True,source=source)
        records.append(dict(id=deck,pedestal=first+1,diameter=float(diameter)))
    b.evidence['director_platforms']=records


def panel_at(b,source,wall):
    triangle=b.tris[b.components[source]]
    areas=normals(triangle)
    order=np.argsort(np.linalg.norm(areas,axis=1))[-2:]
    n=unit(areas[order].sum(0))
    center=triangle[order].reshape(-1,3).mean(0)
    frame=basis(n)
    projected=(b.source_points(source)-center)@frame
    center=center+frame@np.r_[.5*(projected[:,:2].min(0)+projected[:,:2].max(0)),0]
    spacing=np.ptp(projected,axis=0)
    orig=b.local[306]
    scale = [spacing[0]/np.ptp(orig[:,0])*.984,spacing[1]/np.ptp(orig[:,1])*.98,.76]
    q=(orig*scale)@frame.T
    tested = (orig[:,2]>.148)
    back = (orig[:,2]<-.50)

    def surface(p):
        # Start outside the sloping bridge side and trace inward along the array normal.
        hit = native.ray_hits(p+4*n,-n,wall)
        return 4-hit[0] if len(hit) else -np.inf

    # The center of the plate follows the source plan location. Bring the
    # face out just far enough to expose its complete perimeter on the saved wall.
    depths=np.array([surface(center+w) for w in q])
    finite=depths[tested & np.isfinite(depths)]
    assert len(finite)>10
    depth=float(max(finite.max()+.062,-.52))
    assert depth<1.25
    loc=center+depth*n
    panel=b.stock_part(306,'AN/SPY-1 array',loc,scale,frame,color='73797B',physics=True,armor=50,source=source)
    center_mount=center+(surface(center)+.048)*n
    height=depth-surface(center)+.27
    if height>.25:
        b.fit(5,'Array seating pad',center_mount+n*(height*.5-.11),[2.06,2.25,height],frame,
              color=STEEL,physics=True,source=source)
    return dict(id=panel,source=source,normal=n.tolist(),frame_offset_m=depth,
                face_clearance_min_m=float(np.min(depth-depths[tested & np.isfinite(depths)])),
                back_contact_count=int(np.sum(back & (depths>depth))),center_wall=float(surface(center)))


def aegis(b):
    b.evidence['aegis']=[panel_at(b,s,b.mesh[wall]) for s,wall in ((78,1486),(80,1486),(79,1483),(81,1483))]


def davits(b):
    for key,first in zip((62,63,64,65),range(1871,1891,5)):
        b.remove(range(first,first+5),'Replace custom davit with stock members fitted to source')
        v=b.source_points(key)
        base=v[v[:,1]<v[:,1].min()+.26].mean(0)
        tip=v[v[:,1]>v[:,1].max()-.28].mean(0)
        side=np.sign(base[0]); z=(v[:,2].min()+v[:,2].max())*.5
        b.beam(726,'Boat davit inclined stock column',base,tip,.222,.267,source=key,physics=True)
        for end,width,high in [(base,.26,.24),(tip,.20,.18)]:
            b.beam(5,'Boat davit mounting bracket',[side*5.90,end[1],z],end,width,high,
                   source=key,physics=True)
        b.beam(726,'Davit suspension drop',tip,tip-[0,.52,0],.087,.087,source=key)
    for source in (92,93,94,95):
        v=b.source_points(source); low,high=v.min(0),v.max(0)
        y=(low[1]+high[1])*.5; z=(low[2]+high[2])*.5; sign=np.sign(v[:,0].mean())
        b.beam(5,'Boat rack longitudinal tie',[sign*5.895,y,z],[sign*max(abs(v[:,0])),y,z],.32,.23,
               source=source,physics=True)
    for source in (21,22):
        v=b.source_points(source); lo,hi=v.min(0),v.max(0)
        center=(lo+hi)*.5
        center[1]=17.105
        b.fit(1516,'Davit overhead track',center,[hi[2]-lo[2],.195,.235],basis(np.array([1.,0.,0.])),source=source)


def shaft_supports(b):
    hull_ids=[i for i in ids(b.groups[BELOW]) if b.old[i].get('id')=='701']
    hull=np.concatenate([b.mesh[i] for i in hull_ids])
    records=[]
    for side,first in [(1,1913),(-1,1922)]:
        for z,shaft,radius in [(-89.4,first,.427),(-82.35,first+2,.58)]:
            sec=native.mesh(b.old[shaft])[0]
            aft,forward=sec.reshape(2,24,3).mean(1)
            axis=unit(forward-aft)
            center=aft+(forward-aft)*(z-aft[2])/(forward[2]-aft[2])
            collar=b.beam(726,'Shaft support collar',center-axis*.255,center+axis*.255,2*radius,2*radius,
                          color='702A28',group=BELOW,physics=True)
            for direction in (-1,1):
                aim=unit(np.array([direction*.62,1.,.045]))
                hits=native.ray_hits(center,aim,hull)
                assert len(hits) and hits[0]>radius+.2, (side,z,direction,hits[:6])
                root=center+aim*(hits[0]+.16)
                foot=center+aim*(radius-.075)
                prop=b.beam(5,'Shaft V-bracket strut',foot,root,.22,.42 if z<-86 else .33,
                            color='702A28',group=BELOW,physics=True)
                records.append(dict(id=prop,shaft=shaft,collar=collar,world_foot=foot.tolist(),world_root=root.tolist(),
                                    axis=aim.tolist(),shell_inset_m=.16,center=center.tolist(),skin_distance_m=float(hits[0])))
    b.evidence['shaft_supports']=records


def build():
    from upper_v34 import mast, stairs, fittings
    b=Build()
    hangar(b)
    director_platforms(b)
    aegis(b)
    davits(b)
    mast(b)
    stairs(b)
    fittings(b)
    shaft_supports(b)
    b.export()


if __name__ == '__main__':
    build()

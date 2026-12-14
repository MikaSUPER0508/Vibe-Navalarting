from collections import Counter, defaultdict
from copy import deepcopy
from hashlib import sha256
import json
import xml.etree.ElementTree as ET

from survey import D, INPUT, geometry, load, native, np
from scipy.interpolate import PchipInterpolator

MODEL=D/"Alaska_Hull_V3.na"
F=native.F
LIGHT="777C7A"
FLOOR="52575A"
MAST="6F777B"
BULWARK="Bow bulwark"
UPPER="Upper structure blank"
WING_Y=18.1865
ROOF_Y=15.8332


def xml_xyz(e):
    return np.array([float(e.get(c)) for c in "xyz"])


def write_xyz(e,v):
    for k,x in zip("xyz",v):
        e.set(k,f"{x:.7f}".rstrip("0").rstrip(".") or "0")


def groups(ship):
    return {g.get("name"):g for g in ship.findall("partGroups/group")}


def ids(g):
    return list(map(int,g.get("ids").split(",")))


class Decks:
    def __init__(self,tris):
        self.tri=np.array(tris).reshape(-1,3,3)
        a,b,c=self.tri.transpose(1,0,2)
        self.a,self.ab,self.ac=a,b-a,c-a
        det=self.ab[:,0]*self.ac[:,2]-self.ab[:,2]*self.ac[:,0]
        self.good=abs(det)>1e-10
        self.det=np.where(self.good,det,1)

    def y(self,x,z):
        vx,vz=np.asarray(x)[...,None]-self.a[:,0],np.asarray(z)[...,None]-self.a[:,2]
        b=(vx*self.ac[:,2]-vz*self.ac[:,0])/self.det
        c=(vz*self.ab[:,0]-vx*self.ab[:,2])/self.det
        mask=self.good&(b>=-1e-6)&(c>=-1e-6)&(b+c<=1+1e-6)
        y=self.a[:,1]+b*self.ab[:,1]+c*self.ac[:,1]
        return np.where(mask,y,-np.inf).max(axis=-1)

    def edge(self,z):
        q=[]
        for t in self.tri:
            for a,b in zip(t,np.roll(t,-1,axis=0)):
                if min(a[2],b[2])<=z<=max(a[2],b[2]) and abs(a[2]-b[2])>1e-8:
                    q.append(a+(b-a)*(z-a[2])/(b[2]-a[2]))
        return max(q,key=lambda q:q[0])


def shape(at_x,y,z):
    x=np.asarray(at_x)
    bounds=[-x,x] if x.ndim==0 else x
    return np.array([[bounds[1],y,z],[bounds[0],y,z]])


def hull(a,b,c,d):
    return np.concatenate([d,c,b,a])


class Assembly:
    def __init__(self,parts):
        self.original=parts
        self.parts={}
        self.new={}
        self.next=max(parts)+1
        self.audit_rings=[]

    def allocate(self):
        i=self.next
        self.next+=1
        return i

    def raw(self,v,label,group=UPPER,color=LIGHT,reuse=None):
        i=self.allocate() if reuse is None else reuse
        if native.volume(v,F)<=0:
            v=v[[1,0,3,2,5,4,7,6]]
        p=native.make_vertex_hull(i,v,color,armor=5,decimals=7)
        if reuse is not None:
            q=deepcopy(self.original[reuse])
            for tag in ("vertexData","position","scale","rotation"):
                q.find(tag).attrib.update(p.find(tag).attrib)
            p=q
        self.parts[i]=p
        self.new[i]={"label":label,"group":group,"world":v.tolist()}
        return i

    def pairs(self,a,b,label,group=UPPER,color=LIGHT):
        return self.raw(hull(*a,*b),label,group,color)

    def profile(self,left,right,label,color=LIGHT):
        return [self.pairs(a,b,label,color=color) for a,b in zip(left,right)]

    def loft(self,base,top,label,color=LIGHT):
        stations=[(shape(x0,y0,z0),shape(x1,y1,z1)) for (x0,y0,z0),(x1,y1,z1) in zip(base,top)]
        return [self.pairs(a,b,label,color=color) for a,b in zip(stations,stations[1:])]

    def round(self,a,b,ra,rb,label,group=UPPER,color=MAST):
        i=self.allocate()
        self.parts[i]=native.make_round_hull(i,a,ra,b,rb,color=color,armor=5,decimals=7)
        self.new[i]={"label":label,"group":group,"axial_endpoints":[list(a),list(b)],"radii":[ra,rb]}
        return i


def bow_transition(tri,ds,A,old):
    # The edge is two pairs of vertices at each height in the OBJ's end cap.
    raw=np.unique(tri[701:707].reshape(-1,3),axis=0)
    ys=np.unique(raw[:,1])
    q=np.array([raw[raw[:,1]==y][np.argmax(raw[raw[:,1]==y,0])] for y in ys])
    assert len(q)==4 and q[:,2].min()>65
    fit=PchipInterpolator((q[:,1]-q[0,1])/(q[-1,1]-q[0,1]),q)
    rows=np.array([0,.16,.33,.55,.78,1.])
    rawfit=fit(rows)
    for side,back_id in [(-1,1370),(1,1389)]:
        v=native.mesh(old[back_id])[0]
        fp=v[[2,3]]
        ft=v[[0,1]]
        bp=v[[6,7]]
        bt=v[[4,5]]
        # Keep the top of the old part and bring the source curve down to
        # the actual V2 deck at the aftermost point.
        tail_z=q[0,2]
        foot=ds.edge(tail_z)
        xfoot=foot[0]-.004
        end=bt[np.argmax(abs(bt[:,0]))]*[side,1,1]
        tail=rawfit.copy()
        tail+=(1-rows[:,None])*(np.array([xfoot,foot[1],tail_z])-q[0])
        tail+=rows[:,None]*(end-q[-1])
        widths=np.linspace(abs(bp[0,0]-bp[1,0]),abs(bt[0,0]-bt[1,0]),len(rows))
        inside=tail.copy()
        inside[:,0]-=widths
        first=np.stack([tail,inside],axis=1) if side>0 else np.stack([inside,tail],axis=1)
        first[:,:,0]*=side
        front=fp+(ft-fp)*rows[:,None,None]
        # Split at the existing footprint on deck. Higher stations share
        # interpolated division points, keeping both skins continuous.
        u=(bp[:,2].mean()-tail_z)/(front[0,:,2].mean()-tail_z)
        mid=first+(front-first)*u
        mid[0]=bp
        ids_here=[]
        for c,rail in enumerate((first,mid)):
            nxt=(mid,front)[c]
            for k in range(len(rows)-1):
                reuse=back_id if c==1 and k==len(rows)-2 else None
                i=A.raw(hull(rail[k],rail[k+1],nxt[k],nxt[k+1]),"Curved bulwark end",BULWARK,
                        color=old[back_id].find("color").get("hex"),reuse=reuse)
                ids_here.append(i)
        A.audit_rings.append({"side":side,"ids":ids_here,"anchor":back_id+1,
                              "source_tail":q.tolist(),"built_tail":tail.tolist()})


def hangar_and_bridge(A,ds,deck_stations):
    top=ROOF_Y
    rear=-35.368
    end=-8.271
    hs=[(rear,11.491),(-17.381,11.505),(-9.792,11.539),(end,10.026)]

    def deck_y(z):
        return float(ds.y(0,z))-.003

    for side in (-1,1):
        stations=[]
        for z,w in hs:
            width=min(w,float(ds.edge(z)[0])-.001)
            span=sorted([side*7.665,side*width])
            stations.append((shape(span,deck_y(z),z),shape(span,14.9042,z)))
        for a,b in zip(stations,stations[1:]):
            A.pairs(a,b,"Hangar side")
    A.loft([(w,14.9042,z) for z,w in hs],[(w,top,z) for z,w in hs],"Hangar roof",FLOOR)
    A.loft([(7.665,deck_y(z),z) for z in (-8.54,end)],
           [(7.665,14.9042,z) for z in (-8.54,end)],"Hangar forward bulkhead")

    # Bring the major deckhouse up from the actual main deck. Widen only
    # above the side recesses cut into the source's lower wall.
    lower_ends=sorted(set([end,-7.39,-3.523,21.372]+[z for z in deck_stations if end<z<21.372]))
    for a,b in zip(lower_ends,lower_ends[1:]):
        w=4.837 if -7.39<(a+b)*.5<-3.523 else 5.931
        A.loft([(w,deck_y(z),z) for z in (a,b)],[(w,11.6289,z) for z in (a,b)],"Lower main deckhouse")
    A.loft([(5.931,11.6289,z) for z in (end,21.372)],
           [(5.931,top,z) for z in (end,21.372)],"Main deckhouse upper wall")

    # Two forward-leaning shoulders, a broad bridge house and a narrow spine.
    A.loft([(5.931,top,z) for z in (-12.861,.901)],
           [(5.931,WING_Y,z) for z in (-12.861,.901)],"Connecting deckhouse")
    A.loft([(2.539,top,-20.884),(5.931,top,-17.492),(5.931,top,-12.861)],
           [(.482,20.9595,-20.884),(5.931,20.9595,-15.434),(5.931,20.9595,-12.861)],"Aft upper block")
    lv=[(5.931,top,.901),(5.931,top,17.251),(4.605,top,19.294),(2.539,top,21.372)]
    hv=[(5.931,20.9595,.901),(5.931,20.9595,17.251),(2.567,20.9595,19.294),(.489,20.9595,21.372)]
    A.loft(lv,hv,"Bridge base shoulder")
    cb=[(-.846,1.356),(4.149,1.356)]
    A.loft([(w,WING_Y,z) for z,w in cb],[(w,23.6844,z) for z,w in cb],"Center spine")
    # Coast the aft portion of the spine onto the lower connecting deck.
    # The forward half is embedded within the taller shoulder.
    ch=[(-.846,1.356),(2.181,1.356)]
    A.loft([(w,23.6844,z) for z,w in ch],[(w,26.9804,z) for z,w in ch],"Upper mast trunk")
    bridge=[(4.149,4.528),(15.895,4.528),(17.313,4.548),(19.294,2.567)]
    base=[(w,20.9595,z) for z,w in bridge]
    roof=[(w,23.6344,z) for z,w in bridge]
    A.loft(base,roof,"Pilothouse")
    A.loft(roof,[(w,23.6844,z) for z,w in bridge],"Pilothouse roof",FLOOR)

    for side in (-1,1):
        rails=[]
        for z,x0,x1 in [(13.404,4.528,6.468),(17.251,4.548,6.489)]:
            span=sorted([side*x0,side*x1])
            rails.append((shape(span,20.9595,z),shape(span,22.1018,z)))
        A.pairs(*rails,"Bridge shoulder wings")
        rails=[]
        for z,x in [(-2.862,7.796),(-1.50,9.159),(1.70,9.159),(3.062,7.796)]:
            span=sorted([side*5.931,side*x])
            rails.append((shape(span,17.7186,z),shape(span,WING_Y,z)))
        for a,b in zip(rails,rails[1:]):
            A.pairs(a,b,"Wing platform",color=FLOOR)


def mast(A,obj,tri):
    cc=obj.components()

    def ends(key):
        q=np.unique(tri[cc[key]].reshape(-1,3),axis=0)
        low,high=q[:,1].min(),q[:,1].max()
        return np.array([q[q[:,1]<low+.35].mean(0),q[q[:,1]>high-.35].mean(0)])

    legs=[]
    for key in (104,168,169,105):
        low,high=ends(key)
        low[1]=(WING_Y if key in (104,105) else 20.9595)-.08
        A.round(low,high,.202,.137,"Mast leg")
        legs.append((low,high))

    def section(y):
        return np.array([a+(b-a)*(y-a[1])/(b[1]-a[1]) for a,b in legs])

    heights=[23.41,25.755,27.978,30.331,33.916,36.655]
    for y in heights:
        a=section(y)
        for p,q in zip(a,np.roll(a,-1,axis=0)):
            A.round(p,q,.112,.112,"Mast horizontal frame")
    for k,(lo,hi) in enumerate(zip(heights,heights[1:])):
        a,b=section(lo),section(hi)
        pairs=((0,1),(3,2)) if k%2==0 else ((1,0),(2,3))
        for p,q in pairs:
            A.round(a[p],b[q],.092,.092,"Mast diagonal brace")
    low,high=ends(49)
    low[1]=26.88
    A.round(low,high,.326,.315,"Main round mast")
    for subset,y0,y1 in [(42,33.86,34.088),(31,36.60,36.834)]:
        p=tri[cc[subset]].reshape(-1,3)
        x=max(abs(p[:,0]))
        z0,z1=p[:,2].min(),p[:,2].max()
        d=(z1-z0)*.22
        plan=[(x*.72,z0),(x,z0+d),(x,z1-d),(x*.72,z1)]
        A.loft([(w,y0,z) for w,z in plan],[(w,y1,z) for w,z in plan],"Mast landing",FLOOR)
    p=tri[cc[77]].reshape(-1,3)
    z=(p[:,2].min()+p[:,2].max())*.5
    r=max(abs(p[:,0]))
    A.round([0,39.662,z],[0,40.027,z],r,r,"Round mast landing",color=FLOOR)


def prefab_vertices(p,mesh):
    return (mesh*xml_xyz(p.find("scale"))) @ native.rotation(p.find("rotation")).T


def create_weapon(key,i,templates):
    original=templates.get(str(key))
    p=deepcopy(original) if original is not None else ET.Element("part",id=str(key))
    p.set("instanceId",str(i))
    for tag,fields in (("position",dict(x="0",y="0",z="0")),("rotation",dict(x="0",y="0",z="0")),
                       ("scale",dict(x="1",y="1",z="1")),("color",dict(hex="6F7275")),
                       ("armor",dict(value="5"))):
        ET.SubElement(p,tag,**fields)
    return p


def weapons(A,objs,tri,ds,old):
    meshes=np.load(D/"weapon_preview.npz")
    samples={p.get("id"):p for p in ET.parse(D/"weapon_templates.xml").findall("sample/part")}
    c=objs[2].components()
    q=tri[c[20]].reshape(-1,3)
    center=(q[:,2].min()+q[:,2].max())/2
    source_radius=max(abs(q[:,0]))
    stations=[
        (255,0,center,0,"OBJ 2 Mark 71 deck ring"),
        (302,0,48.33,0,"OBJ 2 forward raised-deck centerline bay"),
        (302,0,-85.40,180,"OBJ 2 aft deck centerline bay"),
        (249,-8.81,24.55,0,"OBJ 2 port lower deck pocket"),
        (249,8.81,24.55,0,"OBJ 2 starboard lower deck pocket"),
        (192,-7.84,.10,270,"OBJ 2 port wing"),
        (192,7.84,.10,90,"OBJ 2 starboard wing"),
    ]
    audit=[]
    for key,x,z,yaw,basis in stations:
        i=0 if key==255 else A.allocate()
        p=deepcopy(old[i]) if key==255 else create_weapon(key,i,samples)
        write_xyz(p.find("rotation"),[0,yaw,0])
        src=meshes[str(key)].reshape(-1,3)
        adapted=prefab_vertices(p,src)
        foot=adapted[adapted[:,1]<adapted[:,1].min()+.035]
        bounds=(foot.min(0)+foot.max(0))/2
        px,pz=x-bounds[0],z-bounds[2]
        foot_xz=foot[:,[0,2]]+[px,pz]
        support_heights=ds.y(foot_xz[:,0],foot_xz[:,1])
        assert np.all(np.isfinite(support_heights)),(key,x,z,foot_xz.min(0),foot_xz.max(0))
        lo,hi=float(support_heights.min()),float(support_heights.max())
        shim=None
        placement=hi
        if hi-lo>.018:
            placement=hi+.014
            if key==255:
                r=max(source_radius, np.linalg.norm(foot_xz-[x,z],axis=1).max()+.018)
                ret=r-.035
                lo=float(ds.y(x,z-r))-.035
                shim=A.round([x,lo,z],[x,placement,z],r,ret,"Mark 71 foundation",UPPER)
            else:
                mn,mx=foot_xz.min(0)-.08,foot_xz.max(0)+.08
                ylo=min(float(ds.y(v,w)) for v in (mn[0],mx[0]) for w in (mn[1],mx[1]))-.022
                assert np.isfinite(ylo)
                shim=A.loft([((mn[0],mx[0]),ylo,s) for s in (mn[1],mx[1])],
                            [((mn[0],mx[0]),placement,s) for s in (mn[1],mx[1])],
                            f"Level seating for {key}")[0]
        py=placement-adapted[:,1].min()
        write_xyz(p.find("position"),[px,py,pz])
        A.parts[i]=p
        A.new[i]={"label":f"Game part {key}","group":None}
        audit.append(dict(id=i,part=key,source_basis=basis,target_xz=[x,z],yaw=yaw,position=[px,py,pz],
                          local_bottom_y=float(adapted[:,1].min()),seat_y=placement,foundation=shim,
                          underlying_support_y_range=[lo,hi]))
    return audit


def build():
    tree,old=load(INPUT)
    ship=tree.find("ship")
    gs=groups(ship)
    A=Assembly(old)
    obj,source,t,_=geometry()
    gparts=[old[i] for g in ("Main deck","Raised deck","Flight deck") for i in ids(gs[g])]
    dt=[native.mesh(p)[0][F[8:10]] for p in gparts]
    ds=Decks(dt)
    bow_transition(t,ds,A,old)
    deckstations=np.unique(np.round(np.array(dt).reshape(-1,3)[:,2],5))
    hangar_and_bridge(A,ds,deckstations)
    mast(A,obj[2],t)
    wing_faces=[native.mesh(A.parts[i])[0][F[8:10]] for i,k in A.new.items() if k["label"]=="Wing platform"]
    placements=weapons(A,obj,t,Decks(dt+wing_faces),old)
    indexed={**old,**A.parts}
    assert len(indexed)<=1500,len(indexed)
    marked=defaultdict(list)
    for i,k in A.new.items():
        if i not in old and k["group"] is not None:
            marked[k["group"]].append(i)
    group_parent=ship.find("partGroups")
    gs[BULWARK].set("ids",",".join(map(str,ids(gs[BULWARK])+marked[BULWARK])))
    assert all(g.get("hotkey")!="0" for g in gs.values())
    upper=marked[UPPER]
    ET.SubElement(group_parent,"group",name=UPPER,hotkey="0",primary=str(upper[0]),
                  ids=",".join(map(str,upper)))
    for p in list(ship.findall("part")):
        ship.remove(p)
    for j,p in enumerate(indexed.values()):
        ship.insert(j,p)
    ship.set("description","Alaska | 68.81x OBJ | V3 bridge blank")
    ET.indent(tree)
    tree.write(MODEL,encoding="utf-8",xml_declaration=True)
    meta=dict(source=source,object_ref=obj[2].name,input_sha256=sha256(INPUT.read_bytes()).hexdigest(),
              checksum=sha256(MODEL.read_bytes()).hexdigest(),parts=len(indexed),
              counts=Counter(p.get("id") for p in indexed.values()),
              added=[i for i in A.parts if i not in old],modified=[i for i in A.parts if i in old],
              construction=A.new,curved_shoulder=A.audit_rings,game_placements=placements)
    (D/"Build.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Total",len(indexed),"new by system",Counter(k["label"] for k in A.new.values()),
          "\nPositions",json.dumps(placements))


if __name__=="__main__":
    build()

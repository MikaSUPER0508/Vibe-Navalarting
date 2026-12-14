
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
V32=D.parent/"Grozovoi_V32"
sys.path.insert(0,str(V32))
from build_v32 import R,S,V,N,ET,np,json,A,GROUP
from build_v29 import B
from validate_v8 import exterior

LIVE=Path.home()/"AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Grozovoi_V32.na"
BASE=D/"input_live_V32.na"
OUT=D/"Grozovoi_V33.na"
DESC="Grozovoi V33 | OBJ bridge wing shields"
HASH="04b743bfa89bb19de218a306076decb9fe0ff3061bcaf1ebff6f2fe46990839e"
# These are the actual exterior/inner edge pairs in midfront16, reflected
# and checked against midfront15 before using the common sections.
LOW_OUT=np.array([[2.226,15.333],[3.0315,15.333],[3.0315,16.6905],
                  [2.97,16.998],[2.796,17.259],[2.5335,17.4345],
                  [2.226,17.496],[1.917,17.4345],[1.638,17.235]])
LOW_IN=np.array([[2.226,15.354],[3.012,15.354],[3.012,16.689],
                 [2.952,16.9905],[2.781,17.2455],[2.526,17.415],
                 [2.226,17.475],[1.9245,17.415],[1.6485,17.2185]])
TOP_OUT=np.array([[2.226,15.333],[3.204,15.333],[3.204,16.8975],
                  [3.1305,17.2035],[2.9175,17.466],[2.5995,17.64],
                  [2.226,17.7015],[1.8495,17.64],[1.5105,17.4405]])
TOP_IN=np.array([[2.226,15.354],[3.1845,15.354],[3.1845,16.896],
                 [3.111,17.1975],[2.9025,17.4525],[2.5905,17.622],
                 [2.226,17.682],[1.86,17.622],[1.524,17.4255]])


def row(plan,h,sign):
    return np.c_[plan[:,0]*sign,np.full(len(plan),h),plan[:,1]]


def measure_obj(source,sign):
    src=V.source(source).reshape(-1,3)
    checks=((LOW_OUT,13.644),(LOW_IN,13.656),(TOP_OUT,13.8555),(TOP_IN,13.8555))
    errors=[]
    for shape,limit in checks:
        q=row(shape,limit,sign)
        # The landing-side panel starts on the original aperture corner;
        # its two intermediate knee points lie on a straight source edge.
        if limit < 13.7:
            q=q[1:]
        d=np.linalg.norm(q[:,None]-src[None],axis=2).min(1)
        errors.extend(d.tolist())
    assert max(errors)<.00001,(source,max(errors))
    return max(errors)


def bands(s,src,sign):
    error=measure_obj(src,sign)
    outer=[row(plan,h,sign) for plan,h in ((LOW_OUT,12.624),(LOW_OUT,13.644),(TOP_OUT,13.8555))]
    inner=[row(plan,h,sign) for plan,h in ((LOW_IN,12.624),(LOW_IN,13.656),(TOP_IN,13.8555))]
    # Retain the open end where the lower floor meets the companionway.
    # The base wraps the entire plate thickness at the original outer edge.
    records=[]
    for k in range(2):
        for j in range(len(LOW_OUT)-1):
            a,b=outer[k][j],outer[k][j+1]
            c,d=inner[k][j],inner[k][j+1]
            A0,B0=outer[k+1][j],outer[k+1][j+1]
            C0,D0=inner[k+1][j],inner[k+1][j+1]
            points=np.array([B0,D0,b,d,A0,C0,a,c])
            i=s.solid(points,GROUP,"Two-band wing shield wrapping the existing deck",color="536572")
            records.append({"id":i,"band":k,"station":j,"corners_world":points.tolist()})
    return {"source":src,"side":sign,"obj_station_error_m":error,"plates":records}


def forward(v):
    return v[:4,2].mean()>v[4:,2].mean()+1e-8 and B.normal(v[N.F[:2]]).sum(0)[2]>1e-8


def repair_rounded_701(pieces):
    # Three almost horizontal faces rounded to zero forward normal after
    # the game serialized the hand-edited V32. Keep their original indexing;
    # introduce only a game-precision-scale variation inside the 1mm join limit.
    update={}
    for i,p in pieces.items():
        if p.get("id")!="701":
            continue
        v,f=N.mesh(p)
        if forward(v):
            continue
        assert i in (12307,12313,13159),(i,"unexpected input ABCD")
        d=p.find("vertexData")
        assert all(float(p.find("rotation").get(c))==0 and float(p.find("scale").get(c))==1 for c in "xyz")
        delta=-.000022
        for k in ("c","d"):
            d.set(k+"y",N.fmt(float(d.get(k+"y"))+delta,8))
        u,faces=N.mesh(p)
        if not forward(u) or N.volume(u,faces)<=0:
            for k in ("c","d"):
                d.set(k+"y",N.fmt(float(d.get(k+"y"))-2*delta,8))
            u,faces=N.mesh(p)
        assert forward(u) and N.volume(u,faces)>0,(i,u.tolist())
        update[i]=float(np.max(np.linalg.norm(u-v,axis=1)))
    return update


def build():
    assert S.digest(BASE)==S.digest(LIVE)==HASH and S.digest(A.OBJ)==A.SOURCE_HASH
    S.INPUT,S.OUT,S.MODEL=BASE,D,OUT
    s=S.Ship()
    frozen=json.loads((V32/"Geometry.json").read_text(encoding="utf-8"))
    subset={i for i,reason in frozen["added"].items() if reason.startswith("Flaring upper bridge wing shield")}
    old=set(map(int,subset))
    red={i for i,e in s.parts.items() if e.find("color").get("hex","").upper()=="FF0000"}
    assert len(old)==30 and len(red)==24 and red<old and old<=set(s.groups[GROUP])
    for i in sorted(old):
        s.remove(i,"Remove all former sections of the marked pair")
    repairs=repair_rounded_701(s.parts)
    new=[bands(s,"midfront15",-1),bands(s,"midfront16",1)]
    group=next(g for g in s.ship.findall("./partGroups/group") if g.get("name")==GROUP)
    group.set("ids",",".join(map(str,s.groups[GROUP])))
    assert int(group.get("primary")) in s.groups[GROUP]
    for i in reversed(list(s.added)):
        e=s.parts[i]
        s.ship.remove(e)
        s.ship.insert(0,e)
    s.ship.set("description",DESC)
    ET.indent(s.root,space="  ")
    ET.ElementTree(s.root).write(OUT,encoding="utf-8",xml_declaration=True)
    info={"source_live_path":str(LIVE),"source_sha256":HASH,"sha256":S.digest(OUT),
          "obj_sha256":A.SOURCE_HASH,"obj_scale":15,"source_parts":s.start,"parts":len(s.parts),
          "marks":sorted(red),"removed":sorted(old),"added":sorted(s.added),
          "ABCD_rounding_repairs":repairs,"wings":new}
    (D/"Build.json").write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding="utf-8")
    print(len(red),len(old),len(s.added),len(s.parts),repairs,flush=True)

if __name__=="__main__":build()


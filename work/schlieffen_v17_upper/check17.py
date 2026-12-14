from collections import Counter
import json
import numpy as np
from shapely.geometry import Polygon, Point

from model17 import *
from fittings17 import Deck
from proof import armor,seams_at,outboard
from verify import read_geometry
from rail17 import track


def read(path):
    _,p,g,m=read_full(path)
    stock=dict(np.load(STOCK_PATH))
    return p,g,m,stock


def ray_table(t):
    boxes=t.min(1),t.max(1)
    def y(x,z,limit=55.,lower=-99.):
        a,b=boxes
        ok=(a[:,0]<x+1e-6)&(b[:,0]>x-1e-6)&(a[:,2]<z+1e-6)&(b[:,2]>z-1e-6)&(a[:,1]<limit+1e-5)&(b[:,1]>lower-1e-5)
        hits=ng.ray_hits(np.array([x,limit,z]),np.array([0,-1.,0.]),t[ok])
        return limit-hits.min() if len(hits) else np.nan
    return y


def check_rails(p,g,m,stock,plan):
    families=(FLOOR,WOOD,RIM,BODY,STACK,HULL)
    t=np.concatenate([m[i][0][m[i][1]] for k in families for i in g[k] if p[i].get("id")=="701"])
    ray=ray_table(t)
    problem=[]
    allvals=[]
    for r in plan["rails"]:
        i=r["id"]
        part=p[i]
        p0=stock[str(r["code"])]
        v=p0.reshape(-1,3)
        f=np.unique(v[v[:,1]<.0013].round(4),axis=0)
        if len(f)==0:
            raise ValueError(i)
        pos=(f*rvec(part,"scale"))@ng.rotation(part.find("rotation")).T+rvec(part,"position")
        ys=np.array([ray(a,c,b+.21,b-.27) for a,b,c in pos])
        distance=ys-pos[:,1]
        ok=np.isfinite(distance)&(distance>=-.001)
        row=[i,r["kind"],int(ok.sum()),len(f),float(np.nanmin(distance)) if np.isfinite(distance).any() else None,
             np.array(r["a"]).round(3).tolist(),np.array(r["b"]).round(3).tolist()]
        allvals.append(row)
        if ok.sum()!=len(f):
            problem.append(row)
    return dict(parts=len(allvals),faults=problem,
                min_contact_mm=1000.*min(q[4] for q in allvals if q[4] is not None),
                rail_ids=dict(Counter(r["code"] for r in plan["rails"])))


def front_seams(p,g,m,plan):
    rows=np.array(plan["red"]["sections"])
    new=set(plan["red"]["rebuilt"])
    vertices=np.concatenate([m[i][0] for i in new])
    errors=np.linalg.norm(rows[:,:,None,:]-vertices[None,None,:,:],axis=-1).min(-1)
    bottom_rows=seams_at(m,g[HULL],4.28,True)
    edge=outboard(bottom_rows,rows[:,0,2],1.)
    # Lower body attaches to the historical supporting face over the whole run.
    lower=float(np.linalg.norm(edge-rows[:,0],axis=1).max()*1e3)
    roof=np.concatenate([m[i][0] for i in g[RIM]])
    top=float(np.linalg.norm(roof[None,:,:]-rows[:,-1,None,:],axis=-1).min(1).max()*1e3)
    finite=float(errors[:,[0,3,4,5]].max()*1e3)
    return dict(sections=len(rows),target_701_mm=finite,lower_shell_mm=lower,deck_rim_mm=top)


def check_fittings(p,g,m,stock,plan):
    support=np.concatenate([m[i][0][m[i][1]] for k in (FLOOR,WOOD,RIM,HULL) for i in g[k] if m[i] is not None])
    ray=ray_table(support)
    check=[]
    for entry in plan["fittings"]:
        for x,y,z in entry["path"]:
            check.append((ray(x,z,y+.55,y-.45)-y)*1000.)
    ids=plan["fairlead"]["ids"]
    footprints=[]
    for i in ids:
        entry=plan["new"][str(i)][1]
        if not entry.endswith(("下槛","底座")):
            continue
        v,f=m[i]
        d=ray_table(v[f])
        q=v.mean(0)
        # Bidirectional view through the underside center of the seat.
        m2=ng.ray_hits(np.array([q[0],3.,q[2]]),np.array([0.,1.,0.]),v[f])
        if len(m2):
            y=3.+m2.min()
            footprints.append(ray(q[0],q[2],y+.30,y-.21)-y)
    return dict(wavebreak_mm=check, guide_seats_mm=[q*1000. for q in footprints])


def check_weapon(p,g,m,stock,plan):
    samples={899:38,618:2,121:33,122:34,411:35}
    results=[]
    for record in plan["weapons"]:
        q=p[record["id"]]
        s=p[samples[record["code"]]]
        for tag in ["turret","defaultShootElevation","armor"]:
            a,b=q.find(tag),s.find(tag)
            assert (a is None and b is None) or (a is not None and a.attrib==b.attrib)
        seat=record["seat"]
        origin=rvec(q,"position")
        d=np.array(record["position"])
        assert np.linalg.norm(d-origin)<1.e-5
        foot_offset={899:-.389,618:-1.501,121:-.10,122:-.10,411:-.006}
        support=(m[seat][0][:,1].max() if seat else 5.5)
        if seat:
            assert np.linalg.norm(m[seat][0][:,[0,2]].mean(0)-origin[[0,2]])<.015
        sink=(support-origin[1]-foot_offset[record["code"]])*1.e3
        results.append(dict(code=record["code"],id=record["id"],seat=seat,bottom_overlap_mm=float(sink)))
    return results


def run():
    plan=json.loads((HERE/"build.json").read_bytes())
    p,g,m,stock=read(FILE)
    p0,g0,m0,_=read(INPUT)
    r0=read_geometry(p0,m0,{"intended_vertices":{}})
    r=read_geometry(p,m,plan)
    expected=set(r0["invalid"])
    assert not (set(r["invalid"])-expected),r
    assert all((m[i][0][:4,2].mean()>m[i][0][4:,2].mean()) for i,a in p.items() if a.get("id")=="701")
    assert sha(FILE)==plan["sha"] and sha(INPUT)==plan["base_sha"] and len(p)<=CAP
    assert set(p)-set(p0)==set(map(int,plan["new"]))
    vals={}
    vals["geometry"]=r
    vals["red"]=front_seams(p,g,m,plan)
    vals["fittings"]=check_fittings(p,g,m,stock,plan)
    vals["weapons"]=check_weapon(p,g,m,stock,plan)
    vals["rails"]=check_rails(p,g,m,stock,plan)
    vals["counts"]=dict(Counter(t.get("id") for t in p.values()))
    vals["wood"]=dict(Counter(t.find("color").get("hex") for t in p.values() if t.find("color").get("deckType")=="Wooden"))
    vals["gray"]=sum(a.find("color").get("hex")==GRAY for i,a in p.items() if i in g[HULL])
    vals["source"]=sha(INPUT)
    vals["candidate"]=sha(FILE)
    try:
        a=armor(m,g)
        vals["armor"]={"sections":len(a),"max_mm":max(max(x["left_mm"],x["right_mm"]) for x in a)}
    except (AssertionError,IndexError,ValueError) as x:
        vals["armor"]={"detail":str(x)}
    (HERE/"engineering.json").write_text(json.dumps(vals,ensure_ascii=False,indent=2),encoding="utf8")
    print("geometry",r,"red",vals["red"],"fittings",vals["fittings"],"armor",vals["armor"],flush=True)
    print("rail contacts",vals["rails"]["parts"],"faults",len(vals["rails"]["faults"]),flush=True)
    for q in vals["rails"]["faults"][:25]:
        print(q)

if __name__=="__main__":
    run()


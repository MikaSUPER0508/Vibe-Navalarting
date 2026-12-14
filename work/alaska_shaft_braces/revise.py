from collections import Counter
from hashlib import sha256
import json
import xml.etree.ElementTree as ET

from probe import D,V3,INPUT,load,native,np,geometry,groups,ids,Decks,F
from sculpt import Assembly,BULWARK
from build import Field,cut
from deck_detail import DECK,add_markings

MODEL=D/"Alaska_Hull_V3.3.na"
BELOW="Underwater hull"
LIMIT=2000


def face_data(tree,old):
    gs=groups(tree.find("ship"))
    deck=[native.mesh(old[i])[0][F[8:10]] for i in ids(gs["Main deck"])]
    main=Decks(deck)
    walls=[]
    for i in ids(gs[BULWARK]):
        w,f=native.mesh(old[i])
        walls.append(w[f])
        top=w[F[8:10]].reshape(-1,3)
        # The lower hull rails close the foredeck's perimeter, including
        # the cuts that span several metres of deck sheer.
        if abs(top[:,1]-main.y(np.zeros(len(top)),top[:,2])).max()<.001:
            deck.append(w[F[8:10]])
    walls=np.concatenate(walls)
    halves={s:walls[walls[:,:,0].mean(1)*s>.0001] for s in (-1,1)}
    under=np.concatenate([native.mesh(old[i])[0][F] for i in ids(gs[BELOW])])
    return halves,Decks(deck),Field(under)


def interval(t,origin,d):
    hits=native.ray_hits(origin,d,t)
    assert len(hits)>=2,(origin,d,hits)
    return origin+hits[0]*d,float(hits[-1]-hits[0])


def inward_edge(t,deck,z,side):
    y=float(deck.y(0,z))+.044
    return interval(t,np.array([0.,y,z]),np.array([float(side),0.,0.]))[0]


def braces(A,halves,deck,paint):
    result=[]
    # Use path length on the actual deck edge. The support plates follow
    # the local inward normal rather than fanning from a common point.
    probe=np.linspace(67.38,104.68,244)
    port=np.array([inward_edge(halves[-1],deck,q,-1)[[0,2]] for q in probe])
    distance=np.r_[0,np.cumsum(np.linalg.norm(np.diff(port,axis=0),axis=1))]
    stations=np.interp(np.linspace(0,distance[-1],15),distance,probe)
    for side,tri in halves.items():
        for number,z in enumerate(stations,1):
            center=inward_edge(tri,deck,z,side)
            z0,z1=z-.13,z+.13
            aft=inward_edge(tri,deck,z0,side)
            fore=inward_edge(tri,deck,z1,side)
            tangent=fore-aft
            tangent[1]=0.
            tangent/=np.linalg.norm(tangent)
            outward=side*np.array([tangent[2],0.,-tangent[0]])
            roof=cut(tri,2,z).reshape(-1,3)[:,1].max()
            height=roof-center[1]
            span=min(.64, height*.39, abs(center[0])*.62)
            assert min(height,span)>.25
            deck_inset=.013
            sheets=[]
            records=[]
            for d in (-.041,.041):
                q=center+d*tangent
                origin=q-outward*1.10
                floor_ray=origin.copy()
                floor_ray[1]-=.053
                heel,y_width=interval(tri,floor_ray,outward)
                toe=heel-outward*span
                heel=heel+outward*min(.022,y_width*.26)
                origin[1]+=.78*height
                head,h_width=interval(tri,origin,outward)
                head=head+outward*min(.022,h_width*.26)
                for p in (heel,toe):
                    d_y=float(deck.y(p[0],p[2]))
                    assert np.isfinite(d_y),(side,z,p)
                    p[1]=d_y-deck_inset
                toe_top=toe+[0,.067,0]
                sheets.append(np.array([head,toe_top,heel,toe]))
                records.append({"wall_low":heel.tolist(),"wall_high":head.tolist(),
                                "floor_inside":toe.tolist()})
            vertices=np.concatenate(sheets[::-1])
            i=A.raw(vertices,"Bow bulwark reinforcement",BULWARK,color=paint)
            result.append(dict(instance_id=i,side=side,ordinal=number,station_z=float(z),span_m=span,
                               heel_head=records))
    return result


def ellipse_segment(A,p0,r0,p1,r1,paint):
    # 0 clamps the small end's height, so use the taller section as back.
    if r0[1]<r1[1]:
        p0,p1,r0,r1=p1,p0,r1,r0
    i=A.round(p0,p1,r0[1],r1[1],"Propeller shaft and sleeve",BELOW,color=paint)
    d=A.parts[i].find("data")
    d.set("backWidth",native.fmt(2*r0[0],7))
    d.set("frontWidth",native.fmt(2*r1[0],7))
    return i


def cylinders(A,obj,source_triangles,paint,hull):
    components=obj.components()
    out=[]
    for source,side in ((4,1),(5,-1)):
        p=np.unique(source_triangles[components[source]].reshape(-1,3),axis=0)
        p=p[np.argsort(p[:,2])]
        rings=np.split(p,np.flatnonzero(np.diff(p[:,2])>.12)+1)
        assert len(rings)==10 and all(len(r)==8 for r in rings)
        ave=np.array([q.mean(0) for q in rings])
        slope,base=np.polyfit(ave[:,2],ave[:,1],1)
        x=float(np.median(ave[:,0]))
        z=ave[:,2]
        section_centers=np.c_[np.full(len(z),x),slope*z+base,z]
        up=np.array([0,1,-slope])/np.hypot(1,slope)
        shape_radii=np.array([(np.ptp(q[:,0])*.5,np.ptp(q@up)*.5) for q in rings])
        fit_error=float(np.linalg.norm(section_centers-ave,axis=1).max())
        source_end=section_centers[-1].copy()
        angles=np.arange(24)*np.pi/12
        radius_x,radius_y=shape_radii[-1]
        ring=radius_x*np.sin(angles)[:,None]*np.array([1,0,0])+radius_y*np.cos(angles)[:,None]*up
        links=np.arange(0,10.01,.1)
        for extend in links:
            end=source_end+extend*np.array([0,slope,1.])
            points=end+ring
            if (hull.width(points[:,1],points[:,2])-abs(points[:,0])).min()>.08:
                break
        else:
            raise ValueError("Shaft does not reach the current hull")
        section_centers[-1]=end
        built=[ellipse_segment(A,p,r,q,s,paint) for p,r,q,s in
               zip(section_centers,shape_radii,section_centers[1:],shape_radii[1:])]
        last,_=native.mesh(A.parts[built[-1]])
        root=last[np.argsort(last[:,2])[-20:]]
        clear=hull.width(root[:,1],root[:,2])-abs(root[:,0])
        assert clear.min()>.03,(side,clear.min())
        out.append(dict(side=side,obj_component=source,ids=built,source_ring_count=len(rings),
                        section_centers=section_centers.tolist(),radii_x_up_m=shape_radii.tolist(),
                        axis_angle_degrees=float(np.degrees(np.arctan(slope))),
                        source_ring_center_fit_max_m=fit_error,source_inner_end=source_end.tolist(),
                        extension_to_hull_along_z_m=float(extend)))
    return out


def build():
    tree,old=load(INPUT)
    ship=tree.find("ship")
    gs=groups(ship)
    A=Assembly(old)
    objs,source,t,_=geometry()
    halves,deck,under=face_data(tree,old)
    color=lambda g:Counter(old[i].find("color").get("hex") for i in ids(gs[g])).most_common(1)[0][0]
    linear=cylinders(A,objs[2],t,color(BELOW),under)
    gussets=braces(A,halves,deck,color(BULWARK))
    paint=add_markings(A,tree,old,objs,t)
    for g in (BELOW,BULWARK,DECK):
        new=[k for k,v in A.new.items() if v["group"]==g]
        gs[g].set("ids",",".join(map(str,ids(gs[g])+new)))
    for i,p in enumerate(A.parts.values(),start=len(old)):
        ship.insert(i,p)
    ship.set("description","Alaska | 68.81x OBJ | V3.3 shafts, bulwark braces and deck markings")
    ET.indent(tree)
    tree.write(MODEL,encoding="utf-8",xml_declaration=True)
    count=len(tree.findall("ship/part"))
    assert count<=LIMIT and count==len(old)+len(A.parts)
    record=dict(input_sha256=sha256(INPUT.read_bytes()).hexdigest(),model_sha256=sha256(MODEL.read_bytes()).hexdigest(),
                parts=count,base_parts=len(old),source=source,source_object=objs[2].name,
                shafts=linear,braces=gussets,deck_detail=paint,part_cap=LIMIT,added=list(A.parts))
    (D/"Build.json").write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding="utf-8")
    print(count,"parts,",len(gussets),"braces,",sum(len(j["ids"]) for j in linear),"shaft segments",
          paint["parts"],"markings,",len(paint["fittings"]),"fittings")


if __name__=="__main__":
    build()

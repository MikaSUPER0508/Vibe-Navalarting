import hashlib
import json
from pathlib import Path
import sys

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'gw96_v7_deck_stack'))
from survey import ET, color, native, np, read
from bow import intersections
from deck import bary, cap_triangles, sections, vertex_part

NAME = 'GW96_Hull_V10_Flush_Bulwarks'
MODEL = D/(NAME+'.na')
WALL_HEIGHT=.75
WALL_THICKNESS=.12
AFT_START=-67.95
TIP_BASE=106.60
PAINT='65727B'


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def source_mesh():
    points,faces=[],[]
    for line in (D/'gw96hull.obj').read_text(encoding='utf8').splitlines():
        cols=line.split()
        if not cols:
            continue
        if cols[0]=='v':
            points.append(tuple(map(float,cols[1:4])))
        if cols[0]=='f':
            ids=[int(x.split('/')[0])-1 for x in cols[1:]]
            faces.extend([ids[0],i,j] for i,j in zip(ids[1:-1],ids[2:]))
    return np.asarray(points)[faces]


def slabs(verts,ids):
    return np.asarray([verts[i] for i in ids])[:,native.F].reshape(-1,3,3)


def roof(geom,parts,layout):
    rim_pairs=[(b[0]['id'],b[-1]['id']) for b in layout['cap_bays'][:-1]]
    aft=[i for i,v in geom.items() if color(parts[i])==PAINT and i not in layout['walls']
         and v[:,2].max()>AFT_START-.01 and v[:,2].min()<-59.99]
    roof_aft=cap_triangles(slabs(geom,aft),.82)
    roof_aft=roof_aft[(roof_aft[:,:,1].min(1)>7.49)&(roof_aft[:,:,1].max(1)<9.25)]
    seats=list(range(2835,2851))+[r['id'] for b in layout['cap_bays'] for r in b]
    bearing=np.r_[roof_aft,cap_triangles(slabs(geom,seats),.82)]
    return roof_aft,bearing,rim_pairs


def edge_at(tri,z,sign):
    sample=sections(tri,z)
    return sample[np.argmax(sample[:,0]*sign)]


def actual_edge(geom,rims,aft,sign):
    group=0 if sign<0 else 1
    f,a=(1,5) if sign<0 else (0,4)
    ahead=[geom[rims[0][group]][a]]+[geom[i[group]][f] for i in rims]
    # The aft shoulder has a real knuckle between its flared and straight tiers.
    marks=[AFT_START,-66.69741]
    return np.asarray([edge_at(aft,z,sign) for z in marks]+ahead)


def src_edge(obj,z,sign):
    s=sections(obj,z)
    s=s[s[:,1]>7.48]
    return s[(s[:,0]*sign).argmax()]


def trim_front(path):
    k=np.searchsorted(path[:,2],TIP_BASE)
    a,b=path[k-1:k+1]
    u=(TIP_BASE-a[2])/(b[2]-a[2])
    return np.r_[path[:k], (a+(b-a)*u)[None]]


def extrude(a,b,left=False):
    q=np.r_[b,a]
    return q[[1,0,3,2,5,4,7,6]] if left else q


def wall_frames(line,terrain,side):
    frames=[]
    for p in line:
        x,y,z=p
        nx=x-side*WALL_THICKNESS
        h=intersections(terrain,np.array([[nx,z]]),(0,2),1)[0]
        assert np.isfinite(h),(p,nx,h)
        high=y+WALL_HEIGHT
        frames.append([[x,high,z],[nx,high,z],p,[nx,h-.012,z]])
    frames=np.array(frames)
    # Fair the inside seat independently. Keep its outer boundary exactly at
    # the native outer edge, including on the inclined foredeck.
    embed=np.zeros(len(frames))
    for j,(a,b) in enumerate(zip(frames[:-1],frames[1:])):
        world=extrude(a,b,left=side<0)
        pts=(bary(25)@world[native.F[10:12]]).reshape(-1,3)
        x_edge=np.interp(pts[:,2],line[:,2],line[:,0])
        query=pts[:,[0,2]].copy()
        on_edge=abs(x_edge-query[:,0])<.00001
        query[on_edge,0]-=side*.00002
        expected=intersections(terrain,query,(0,2),1)
        assert np.isfinite(expected).all(),(side,j,pts[~np.isfinite(expected)][:3])
        # The outer rail is tested against the body separately. Use the
        # lowest inner seat correction over this whole face and share both ends.
        u=abs(x_edge-pts[:,0])/WALL_THICKNESS
        ok=u>.02
        deepen=max(0.,float(((pts[ok,1]-expected[ok])/u[ok]).max()))
        embed[j:j+2]=np.maximum(embed[j:j+2],deepen)
    frames[:,3,1]-=embed
    return frames


def wall_model(p,g,layout,obj):
    aft,terrain,rims = roof(g,p,layout)
    # Use the OBJ to identify the sheer from the aft shoulder to the tip.
    # The actual saved shell edge supplies the physical mating coordinates.
    rails={s:actual_edge(g,rims,aft,s) for s in (-1,1)}
    assert np.allclose(rails[1][:,2],rails[-1][:,2],atol=.00002)
    comparison={}
    for s,line in rails.items():
        qs=np.linspace(AFT_START,106.88,351)
        reference=np.array([src_edge(obj,z,s) for z in qs])
        final=np.stack([np.interp(qs,line[:,2],line[:,k]) for k in range(3)],axis=1)
        comparison[str(s)]=(final-reference).tolist()

    seats={s:wall_frames(trim_front(rails[s]),terrain,s) for s in (-1,1)}
    stem = layout['cap_bays'][-1][0]['id']
    center_point=np.mean(g[stem][:2],axis=0); center_point[0]=0.
    center_point[2]=g[stem][:2,2].max()
    center_point[1]=g[stem][:2,1].max()
    base_y=intersections(terrain,np.array([[0.,TIP_BASE]]),(0,2),1)[0]-.022
    top_y=max(seats[s][-1,0,1] for s in seats)
    nose={}
    for s in seats:
        f=seats[s][-1]
        origin=f[2].copy()
        fraction=abs(f[3,0]/origin[0])
        # Both half caps share the same centerline, and their aft faces cover
        # the entire end section of each side wall. One oblique end per side
        # meets the real fore stem and its 1.8 mm rake on the centerline.
        ins=np.interp(fraction,[0.,1.],[base_y,origin[1]])
        f[3,1]=ins
        f[:2,1]=top_y
        a=np.array([f[0],[0.,top_y,TIP_BASE],origin,[0.,base_y,TIP_BASE]])
        tip=rails[s][-1]
        b=np.array([tip+[0,WALL_HEIGHT,0],center_point+[0,WALL_HEIGHT,0],tip,center_point-[0,.001,0]])
        nose[s]=extrude(a,b,s<0)
    walls={s:[extrude(a,b,s<0) for a,b in zip(frames[:-1],frames[1:])]+[nose[s]]
           for s,frames in seats.items()}
    return walls,rails,comparison


def build():
    root,p,g=read(D/'input.na')
    layout=json.loads((D/'V9_layout.json').read_text(encoding='utf8'))
    assert sha(D/'input.na')==layout['candidate_sha256'] and sha(D/'gw96hull.obj')==layout['obj_sha256']
    obj=source_mesh()
    assert np.allclose(obj.max(axis=(0,1)),[12.602509,10.987452,106.900925],atol=.0001)
    w,rail,comparison=wall_model(p,g,layout,obj)
    existing=layout['walls']
    assert len(existing)==47 and all(color(p[i])==PAINT for i in existing)
    group=next(q for q in root.findall('./ship/partGroups/group') if q.get('name')=='Deck')
    ids0=list(map(int,group.get('ids').split(',')))
    assert set(existing)<=set(ids0)
    by_side={1:existing[::2][:-1],-1:existing[1:-1:2]}
    keep_ids={}
    for s,ids in by_side.items():
        # Use the stable IDs for the main wall panels and retire the extra
        # joint at -61 m, where the real hull edge is already straight.
        keep_ids[s]=ids[:2]+ids[3:]
        assert len(keep_ids[s])+1==len(w[s])
    keep_ids[1].append(existing[-1]); keep_ids[-1].append(max(p)+1)
    updated={i:vertex_part(p.get(i,p[existing[-1]]),i,q) for s in w for i,q in zip(keep_ids[s],w[s])}
    deleted=set(existing)-set(updated)
    added=set(updated)-set(existing)
    ship=root.find('ship')
    for i in existing:
        old=p[i]
        at=list(ship).index(old)
        ship.remove(old)
        if i not in deleted:
            ship.insert(at,updated[i])
    for i in sorted(added):
        ship.insert(list(ship).index(ship.find('partGroups')),updated[i])
    group.set('ids',','.join(map(str,[i for i in ids0 if i not in deleted]+sorted(added))))
    ship.set('description','GW96 | Thin deck and flush bulwark roots')
    ET.indent(root)
    root.write(MODEL,encoding='utf-8',xml_declaration=True)
    status=dict(input_sha256=sha(D/'input.na'),obj_sha256=sha(D/'gw96hull.obj'),candidate_sha256=sha(MODEL),
                parts=len(ship.findall('part')),walls={str(s):keep_ids[s] for s in keep_ids},deleted=sorted(deleted),
                changed=sorted(set(updated)&set(existing)),added=sorted(added),actual_rails={str(s):r.tolist() for s,r in rail.items()},
                obj_rail_sample_delta= comparison)
    (D/'Build.json').write_text(json.dumps(status,indent=2),encoding='utf8')
    print('Total',status['parts'],'wall solids',len(updated),'removed',sorted(deleted),'new',sorted(added))


if __name__=='__main__':
    build()

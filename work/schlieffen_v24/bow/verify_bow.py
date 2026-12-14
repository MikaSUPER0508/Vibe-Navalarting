from refit_bow import *
from itertools import chain
from shapely.geometry import Polygon
from shapely.ops import unary_union
from PIL import Image,ImageDraw,ImageFont

def semantic(p):return p.tag,tuple(sorted(p.attrib.items())),tuple(map(semantic,p))
def distance_to_edge(P,A,B):
    t=((P-A)@(B-A))/((B-A)@(B-A))
    return np.linalg.norm(P-A-np.clip(t,0,1)*(B-A))
def outer_width(V,z,y):
    T=V[ng.F];T=T[(T[:,:,0].min(1)>0)&(np.linalg.norm(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]),axis=1)>1e-12)];X=[]
    for v in T:
        a=np.stack([v[1,1:]-v[0,1:], v[2,1:]-v[0,1:]],axis=1)
        if abs(np.linalg.det(a))<1e-10:continue
        u,w=np.linalg.solve(a,np.array([y,z])-v[0,1:]);
        if u>=-1e-6 and w>=-1e-6 and u+w<=1.000001:X.append(v[0,0]+u*(v[1,0]-v[0,0])+w*(v[2,0]-v[0,0]))
    return max(X) if X else None

def validate(path):
    tr,ps=read(path);old_tree,old=read(BASE); manifest=json.loads((HERE/'bow_manifest.json').read_text(encoding='utf8'))
    added=list(map(int,manifest['added'])); changed=set(manifest['changed']);ids=set(added)|changed
    assert set(old)-set(ps)==set(manifest['removed']) and set(ps)-set(old)==set(added)
    assert set(i for i in ps.keys()&old.keys() if semantic(ps[i])!=semantic(old[i]))==changed
    assert all(semantic(old[i])==semantic(ps[i]) for i in manifest['protected_red'])
    assert len(tr.findall('ship/part'))==len(ps)
    for g in tr.findall('ship/partGroups/group'):
        group=set(map(int,g.get('ids').split(',')));assert group<=ps.keys();assert int(g.get('primary')) in group
    V={i:geometry(p) for i,p in ps.items() if p.get('id')=='701'}
    snapped=[float(np.linalg.norm(V[i][a]-V[j][b],axis=1).max()) for i,j,a,b in manifest['direct_vertex_seams']]
    for k in ids:
        v=V[k]; t=v[ng.F]; n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]);
        assert np.all(n[:2,2]>0) and ng.volume(v,ng.F)>0 and v[:4,2].mean()>v[4:,2].mean()
        assert np.all((n[::2]*n[1::2]).sum(1)>0)
    # Check actual 3D positions at every station where one long edge spans short ends.
    fine=[]
    for ident in [11911,11912,11913,11914,11921,11922,11923,11924,11925,11926]:
        for P in V[ident][abs(V[ident][:,1]-3.0775)<.00001]:
            part=41002 if P[2]<=102.00001 else 41004
            k=0 if P[0]<0 else 1;fine.append(float(distance_to_edge(P,V[part][4+k],V[part][k])))
    for ident in (7459,7460):
        for P in V[ident][abs(V[ident][:,1]-5.5)<.00001]:
            j=2 if P[0]<0 else 3;fine.append(float(distance_to_edge(P,V[41005][j+4],V[41005][j])))
    # Upper diagonal edge falls on the adjacent extended face at the intermediate vertex.
    for i in (41000,41001):
        for k in range(4,8):
            j=k%2;fine.append(float(distance_to_edge(V[i][k],V[1365][j],V[1365][j+2])))
    # Lower edge of the top-deck rim follows the weather deck from aft to forward.
    for i in (1399,1400):
        sgn=1 if i==1400 else -1; points=sorted((p for p in V[i] if p[0]*sgn>9.68),key=lambda p:p[1]);
        for P in points[:2]:
            j=2 if sgn==-1 else 3;fine.append(float(distance_to_edge(P,V[1365][j+4],V[1365][j])))
    for i in (41006,41007):
        # Edge-to-edge B and A sides are reversed on the two symmetric trim pieces.
        j=0 if i==41006 else 1
        for P in V[i][[4+j,6+j]]:
            # Neighbor's end face has exactly matching corresponding points at this end.
            fine.append(float(min(np.linalg.norm(P-q) for q in V[1352 if i==41006 else 1353])))
        # Front end tucked into the solid: spare manufacturing width and thickness are <1 mm.
        for P in V[i][:4]:fine.append(float(min(np.linalg.norm(P-q) for q in V[3][2:4])))
    for i in (41008,41009,41010,41011):
        for P in V[i][:4]:fine.append(float(min(np.linalg.norm(P-q) for q in V[3][2:4])))
    assert max(snapped+fine)<.001,(max(snapped),sorted(fine)[-8:])
    # Upper silhouette against actual old native triangles, measured both sides at away-from-edge samples.
    former=[geometry(old[i]) for i in manifest['removed']];now=[V[i] for i in (1365,41000,41001)]
    ranges=[(v,v[:,2].min()-1e-6,v[:,2].max()+1e-6,v[:,1].min()-1e-6,v[:,1].max()+1e-6) for v in former]
    errors=[]
    for z in np.linspace(87.07,101.99,43):
        for y in np.linspace(5.501,7.735,21):
            orig=[u for v,z0,z1,y0,y1 in ranges if z0<=z<=z1 and y0<=y<=y1 if (u:=outer_width(v,z,y)) is not None]
            new=[u for v in now if (u:=outer_width(v,z,y)) is not None]
            assert orig and new,(z,y,orig,new)
            errors.append(abs(max(orig)-max(new)))
    shelf=[]
    for s,i in [(-1,41006),(1,41007)]:
        subset=[]
        for j in (i,i+4):
            x=V[j][[2,3,7,6]][:,[0,2]];subset.append(Polygon(x))
        outline=unary_union(subset)
        for frac in (.01,.1,.5,.9,.99):
            z=82.460001+frac*(87.059999-82.460001);w=10.62862+frac*(9.7695-10.62862);expected_width=w-9.7695
            from shapely.geometry import LineString
            vis=outline.intersection(LineString([(s*9.7695,z),(s*12,z)])).length;shelf.append(abs(vis-expected_width))
    assert max(shelf)<.001
    outf={'file_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'before_parts':len(old),'after_parts':len(ps),'old_green_region_parts':len(manifest['removed']),'new_green_region_parts':2,'lower_shell_added':4,'side_deck_and_trim_added':6,'red_parts_byte_fields_intact':manifest['protected_red'],'direct_seam_max_m':max(snapped),'multi_segment_and_deck_seam_max_m':max(fine),'upper_surface_starboard_samples':len(errors),'upper_width_max_difference_from_previous_m':max(errors),'upper_width_95th_percentile_m':float(np.quantile(errors,.95)),'port_reflection_max_m':max(float(np.abs(np.sort(np.around(V[i][:,0],8))+np.sort(np.around(V[i][:,0],8))[::-1]).max()) for i in [1365,41000,41001,41002,41003,41004,41005]),'side_deck_visible_width_error_m':max(shelf),'accepted_workshop_snap_tolerance_m':.001}
    (HERE/'validation.json').write_text(json.dumps(outf,indent=2), encoding='utf8');print(json.dumps(outf,indent=2))
    # Orthographic shipyard drawing from the actual XML. Use a separate below-profile plan view of the ledge.
    im=Image.new('RGB',(1160,610),(245,246,243)); dr=ImageDraw.Draw(im);font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',21)
    def label(x,y,t):dr.text((x,y),t,font=font,fill=(37,45,48))
    label(30,10,'V24 舰艏 · 右舷外板分段／下方为两舷平台俯视（宽向放大）')
    def side(v):return (int(38+(v[2]-79)*34),int(300-(v[1]-3)*42))
    for i in (1365,41000,41001,41002,41003,41004,41005,3,40,1417,1418,7459,7460,1412,1419,1420):
        vs=V[i]; vs=vs[vs[:,0]>0]; ring=Polygon(vs[:,[2,1]]).convex_hull
        if ring.area==0:continue
        poly=[side([0,y,z]) for z,y in ring.exterior.coords];tone=(110,155,127) if i in (41000,41001) else (172,90,82) if i in (3,40,1417,1418) else (166,178,178)
        dr.polygon(poly,fill=tone,outline=(47,69,66),width=2)
    label(30,325,'上图绿色为原折线的两个分段，红色为保留的首尾端段。')
    for ix,side_sign in enumerate((-1,1)):
        origin_y=423+ix*100
        for i in (41006+ix,41010+ix):
            ring=V[i][[2,3,7,6]];pts=[(int(125+(p[2]-82.46)*192),int(origin_y-32*(abs(p[0])-9.7695)*side_sign)) for p in ring]
            dr.polygon(pts,fill=(125,142,141) if i<41008 else (189,168,136),outline=(53,70,69),width=1)
    im.save(HERE/'bow_review.png')

if __name__=='__main__': validate(HERE/'bow.na')

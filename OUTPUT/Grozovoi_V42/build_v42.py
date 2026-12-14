from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'Grozovoi_V41'))
from survey_v41 import B,N,OBJ,components,digest,group_ids,np,read
from build_v40 import ET,write_json
from check_v41 import point_distances
from check_v40 import same_xml
from build_v38 import write_vertices
from shapely.geometry import LineString

SOURCE=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Grozovoi_V41.na'
BASE=D/'input_live_V41.na'
MODEL=D/'Grozovoi_V42.na'
NEIGHBORS={12262,12276,12280,12301,12302,12303,12305,12306,12307,12308,12312,12313,12314,12315,12316,12317}
START,MID=53.,58.4985
BOTTOM=-4.38
NOSE=np.array([[-4.38,.075,62.6565],[-4.293,.123,62.5515],[-1.7325,.123,64.059],[0.,.123,65.079]])
WATERLINE_ZERO=-.0015
STEM_REFS=(12248,12254,12255,12256,12257,12259,12320)
WATERLINE_REFS=(12225,12226,12227,12228,12229,12230,12231,12232,12233,12236,12237,12238,12239)
PAINT='685443'

def sample_x(t,y,z):
    positions=np.c_[y,z]
    x=B.exterior(positions,t,1)
    miss=~np.isfinite(x)
    if miss.any():
        x[miss]=B.exterior(positions[miss]+[.000015,0],t,1)
    assert np.isfinite(x).all(),positions[~np.isfinite(x)]
    return x

def edge(v,z):
    points=v[(np.abs(v[:,2]-z)<.00003)&(v[:,0]>0)][:,[1,0]]
    groups={}
    for y,x in points:
        groups.setdefault(round(float(y),5),[]).append(x)
    a=np.array([(y,max(xs)) for y,xs in sorted(groups.items())])
    return a

def simplify(a):
    return np.array(LineString(a).simplify(.00048).coords)[:,0]

def construct(parts,marked):
    use=marked|NEIGHBORS
    data=[N.mesh(parts[i]) for i in sorted(use)]
    old=np.concatenate([v[f] for v,f in data])
    v=np.concatenate([v for v,f in data])
    aft,mid=edge(v,START),edge(v,MID)
    levels=np.unique(np.concatenate([simplify(aft),simplify(mid),NOSE[:,0],[-3.30,-2.67557,-.41]]).round(5))
    target=components()['bow0']
    y0=levels
    y2=np.where(levels>-1.7325,levels+(levels+1.7325)/1.7325*WATERLINE_ZERO,levels)
    xa=np.interp(levels,aft[:,0],aft[:,1])
    xm=np.interp(levels,mid[:,0],mid[:,1])
    nose_x=np.interp(levels,NOSE[:,0],NOSE[:,1])
    nose_z=np.interp(levels,NOSE[:,0],NOSE[:,2])
    n=len(levels)
    af=np.c_[xa,y0,np.full(n,START)]
    mi=np.c_[xm,y0,np.full(n,MID)]
    no=np.c_[nose_x,y2,nose_z]
    # Use the imported OBJ for the interior sections and taper away the small
    # differences between the OBJ and the existing shell at the three fixed edges.
    def on_source(row):
        return sample_x(target,row[:,1],row[:,2])
    result=[af]
    shares=[]
    for a,b,ts in ((af,mi,(.20,.45,.72,1.)),(mi,no,(.26,.53,.78,1.))):
        ca=a[:,0]-on_source(a)
        cb=b[:,0]-on_source(b)
        for f in ts:
            row=a*(1-f)+b*f
            if f<1.:
                # Ease very close boundary rows toward more regular internal spacing.
                u=np.linspace(BOTTOM,0,n)
                row[:,1]+=.06*np.sin(np.pi*f)**2*(u-y0)
                row[:,0]=on_source(row)+(1-f)*ca+f*cb
            result.append(row)
    output=[]
    for li,(a,b) in enumerate(zip(result,result[1:])):
        for j in range(n-1):
            def frame(q):
                va,vb=q[j:j+2]
                return np.array([va,vb,va*[-1,1,1],vb*[-1,1,1]])
            pts=np.r_[frame(b),frame(a)]
            assert np.min(pts[:4,2]-pts[4:,2])>.2
            assert N.volume(pts,N.F)>1e-7
            armor=34 if li==0 and levels[j]<=-4.13<levels[j+1] else 35
            part=N.make_vertex_hull(0,pts,color=PAINT,armor=armor,physics=True,decimals=9)
            output.append(part)
    # Sampling along the retained boundary checks intermediate points as well as corners.
    for section in (af,mi,no):
        for a,b in zip(section,section[1:]):
            shares.extend(point_distances(np.linspace(a,b,17),old))
    return output,n-1,result,float(max(shares)),target,old

def check_forward(parts):
    count=0
    for i,q in parts.items():
        if q.get('id')!='701':
            continue
        v,f=N.mesh(q)
        t=v[f[:2]]
        normal=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
        assert v[:4,2].mean()>v[4:,2].mean() and normal[:,2].sum()>0,i
        count+=1
    return count

def verify(old,marks,ids,bands,sections,old_edges,source_t,old_t,waterline_adjustments):
    _,ship,parts=read(MODEL)
    assert old.keys()-parts.keys()==(marks|NEIGHBORS)-set(ids)
    assert set(ids)<=set(group_ids(ship)['Bow Hull'])
    assert all(same_xml(p,parts[i]) for i,p in old.items() if i not in marks|NEIGHBORS|waterline_adjustments.keys())
    forward=check_forward(parts)
    geometry=[N.mesh(parts[i])[0] for i in ids]
    gap=[]
    for k,u in enumerate(geometry):
        assert N.volume(u,N.F)>1e-7
        if k%bands<bands-1:
            gap.extend(np.linalg.norm(u[[1,3,5,7]]-geometry[k+1][[0,2,4,6]],axis=1))
        if k+bands<len(geometry):
            gap.extend(np.linalg.norm(u[:4]-geometry[k+bands][4:],axis=1))
    assert max(gap)<.001 and old_edges<.001,(max(gap),old_edges)
    aft_joint=[];fore_joint=[]
    g=group_ids(ship)
    kept={i for k in ('Bow Hull','Hull Midbody') for i in g[k] if i not in ids and parts[i].get('id')=='701'}
    aft=np.concatenate([v[f] for i in kept for v,f in [N.mesh(parts[i])] if abs(v[:,2].max()-START)<.001 and v[:,1].min()<.001])
    fore=np.concatenate([v[f] for i in STEM_REFS for v,f in [N.mesh(parts[i])]])
    top=np.concatenate([v[f] for i in (*WATERLINE_REFS,12224,12248,12259,12320)
                        for v,f in [N.mesh(parts[i])]])
    for j in range(bands):
        a=geometry[j][4:]
        b=geometry[-bands+j][:4]
        for k,s in ((0,1),(2,3)):
            aft_joint.extend(point_distances(np.linspace(a[k],a[s],12),aft))
            fore_joint.extend(point_distances(np.linspace(b[k],b[s],12),fore))
    print('joints',max(aft_joint),max(fore_joint),max(gap),old_edges,flush=True)
    rebuilt=np.concatenate([v[N.F] for v in geometry])
    t=rebuilt
    residual=[]
    original=[]
    for k,(a,b) in enumerate(zip(sections,sections[1:])):
        for j in range(bands):
            for f in (.12,.35,.65,.88):
                p=(1-f)*a[j:j+2]+f*b[j:j+2]
                for h in (.2,.5,.8):
                    q=(1-h)*p[0]+h*p[1]
                    q=q[[1,2]][None,:]
                    r=sample_x(source_t,q[:,0],q[:,1])[0]
                    residual.extend(abs(B.exterior(q,t,1.)-r))
                    original.extend(abs(B.exterior(q,old_t,1.)-r))
    assert max(aft_joint)<.001 and max(fore_joint)<.001
    top_error=max(float(point_distances(np.linspace(v[a],v[b],35),top).max())
                  for v in geometry[bands-1::bands] for a,b in ((1,5),(3,7)))
    assert top_error<.001,top_error
    assert np.isfinite(residual).all()
    write_json(D/'Verification.json',{'sha256':digest(MODEL),'input_sha256':digest(BASE),'parts':len(parts),
               'verified_701_forward':forward,'marked_ids':sorted(marks),'associated_ids':sorted(NEIGHBORS),'rebuilt_ids':ids,
               'bands':bands,'longitudinal_spans':len(sections)-1,'max_internal_seam_m':float(max(gap)),
               'max_aft_joint_m':float(max(aft_joint)),'max_stem_joint_m':float(max(fore_joint)),
               'max_waterline_joint_m':top_error,'waterline_adjustments_m':waterline_adjustments,
               'obj_half_width_m_p50_p95_max_before':np.quantile(original,[.5,.95,1]).tolist(),
               'obj_half_width_m_p50_p95_max_after':np.quantile(residual,[.5,.95,1]).tolist(),
               'obj_sha256':digest(OBJ),'obj_scale':15,'game_load_checked':False})
    print('result',len(parts),len(ids),bands,'max OBJ width error',max(residual),flush=True)

def build():
    assert digest(SOURCE)==digest(BASE)
    root,ship,parts=read(BASE)
    marks={i for i,p in parts.items() if p.find('color').get('hex').upper()[:6]=='FF0000'}
    assert len(marks)==49
    old=read(BASE)[2]
    g=group_ids(ship)
    use=marks|NEIGHBORS
    assert use<=set(g['Bow Hull'])
    pieces,bands,sections,old_edges,source_t,old_t=construct(parts,marks)
    adjustments={}
    for i in WATERLINE_REFS:
        v,_=N.mesh(parts[i])
        keep=(abs(v[:,1])<.00018)&(v[:,2]>=START-.00005)&(v[:,2]<=MID+.00005)
        target=v.copy()
        bounds=np.array([sections[0][-1],sections[4][-1]])
        target[keep,0]=np.sign(v[keep,0])*np.interp(v[keep,2],bounds[:,2],bounds[:,0])
        target[keep,1]=0.
        delta=np.linalg.norm(target-v,axis=1).max()
        assert delta<.004,(i,delta)
        if delta>1e-7:
            write_vertices(parts[i],target)
            adjustments[i]=float(delta)
    reused=sorted(use)
    ids=(reused+list(range(max(parts)+1,max(parts)+1+len(pieces))))[:len(pieces)]
    for i in use:
        ship.remove(parts.pop(i))
    for i,p in zip(ids,pieces,strict=True):
        p.set('instanceId',str(i))
        ship.insert(0,p)
    group=next(a for a in ship.findall('partGroups/group') if a.get('name')=='Bow Hull')
    group.set('ids',','.join(map(str,[i for i in g['Bow Hull'] if i not in use]+ids)))
    ship.set('description','Grozovoi V42 | Underwater bow sections')
    ET.indent(root,space='  ')
    ET.ElementTree(root).write(MODEL,encoding='utf-8',xml_declaration=True)
    verify(old,marks,ids,bands,sections,old_edges,source_t,old_t,adjustments)

if __name__=='__main__':build()

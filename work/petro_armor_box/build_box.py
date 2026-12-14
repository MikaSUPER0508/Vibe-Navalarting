from survey import *
from itertools import permutations

ROOT=D.parents[1]
LIVE=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Petropavlovsk_ARMORTEST_Red_Green_Hull.na'
OUT=ROOT/'outputs/Petropavlovsk_ARMORTEST_Armor_Box.na'
SOURCE_HASH='bd719b7dd183894fb8f6d2418d65d49d3632cd96997e8580ee1f8de3b79d34aa'
RED='FF0000'
GREEN='00FF00'
BLUE='0000FF'
MASKS=(1,2,4)
FACES={(m,bool(s)):np.array([i for i in range(8) if bool(i&m)==bool(s)])
       for m in MASKS for s in (0,1)}

def triangle_key(triangle):
    a,b,c=map(int,triangle)
    return min((a,b,c),(b,c,a),(c,a,b))

def topology_rotations():
    native={triangle_key(f) for f in ng.F}
    result=[]
    for axes in permutations(MASKS):
        for flips in range(8):
            order=np.array([flips^sum(axes[k] for k in range(3) if j&(1<<k)) for j in range(8)])
            if {triangle_key(f) for f in order[ng.F]}==native:
                result.append(order)
    assert len(result)==6
    return result

def face_normal(q,front):
    pairs=ng.F[:2] if front else ng.F[2:4]
    a,b,c=q[pairs].transpose(1,0,2)
    n=np.cross(b-a,c-a).sum(axis=0)
    length=np.linalg.norm(n)
    return n[2]/length if length>1e-10 else 0.

def arrange(v,orders):
    choices=[]
    for order in orders:
        q=v[order]
        span=q[:4,2].mean()-q[4:,2].mean()
        if span>1e-6:
            lead=face_normal(q,True)
            tail=-face_normal(q,False)
            choices.append((lead+tail,span,q,lead,tail))
    assert choices, v
    _,span,q,lead,tail=max(choices,key=lambda item:item[:2])
    assert max(lead,tail)>.10,(q,lead,tail)
    assert ng.volume(q,ng.F)>1e-8
    return q,min(lead,tail)

def xyz(e,tag,coords):
    v=e.find(tag)
    v.attrib.update({axis:ng.fmt(n,8) for axis,n in zip('xyz',coords)})

def write_part(source,i,v,armor,orders):
    q,facing=arrange(v,orders)
    p=deepcopy(source)
    p.set('instanceId',str(i))
    c=q.mean(0)
    xyz(p,'position',c)
    xyz(p,'rotation',(0,0,0))
    xyz(p,'scale',(1,1,1))
    d=p.find('vertexData')
    for n,point in zip(ng.PRE,q-c):
        for a,x in zip('xyz',point):d.set(n+a,ng.fmt(x,8))
    d.set('sym','None')
    p.find('armor').set('value',str(armor))
    decoded,_=ng.mesh(p)
    assert np.max(abs(decoded-q))<2e-8
    assert decoded[:4,2].mean()>decoded[4:,2].mean()
    return p,q,facing

def shrink_x(face,thickness):
    q=face.copy()
    q[:,0]=np.sign(q[:,0])*np.maximum(abs(q[:,0])-thickness,0)
    return q

def lateral(v,thickness):
    (m,_),right=max(FACES.items(),key=lambda item:(v[item[1],0].min(),v[item[1],0].mean()))
    left=right^m
    assert (v[right,0]>=-.00003).all()
    assert np.allclose(v[right],v[left]*[-1,1,1],atol=.00011)
    for indices in (left,right):
        v_new=v.copy()
        v_new[indices^m]=shrink_x(v[indices],thickness)
        yield v_new

def end_plate(v,face,bit,direction,side_thickness,end_thickness):
    # Seat the bulkhead inboard between the new side plates. This closes the
    # green cell while the red side plates meet the original common station.
    inner_face=v[face^bit]
    outside=v[face]
    travel=inner_face[:,2]-outside[:,2]
    assert np.all(travel*direction> end_thickness)
    # Keep the transverse plate between the inner surfaces of the tapering
    # side plates at both longitudinal faces.
    mate=outside+(inner_face-outside)*(direction*end_thickness/travel)[:,None]
    result=v.copy()
    result[face]=shrink_x(outside,side_thickness)
    result[face^bit]=shrink_x(mate,side_thickness)
    assert np.allclose(result[face^bit,2]-result[face,2],direction*end_thickness)
    return result

def key_point(p):
    return np.sign(p[0]),round(float(p[2]),4)

def main():
    assert hf(D/'input.na')==hf(LIVE)==SOURCE_HASH
    assert hf(D/'original_extract.na')=='12dbbafef725cd9bb523f20ed44267b7c3e2c2d7099ecaa7ced25a2a9c442a77'
    ship,parts=parse(D/'input.na')
    assert Counter(col(p) for p in parts.values())=={RED:169,GREEN:146,BLUE:4}
    assert all(p.get('id')=='701' for p in parts.values())
    meshes={i:ng.mesh(p)[0] for i,p in parts.items()}
    blue_left,blue_right=meshes[3],meshes[1]
    thickness=round(float(np.abs(blue_right[1,0]-blue_right[0,0])),4)
    assert thickness==1 and np.allclose(np.sort(blue_left[:,0]),np.sort(-blue_right[:,0]),atol=.0001)
    roof=meshes[5]
    r_height=float(np.ptp(roof[:,1]))
    b_height=float(np.ptp(blue_right[:,1]))
    end=float(np.round(np.ptp(meshes[6][:,2]),5))
    top=float(roof[:,1].min())
    assert .099<r_height<.102 and .176<end<.179
    green={i:v for i,v in meshes.items() if col(parts[i])==GREEN}
    stern=min(v[:,2].min() for v in green.values())
    bow=max(v[:,2].max() for v in green.values())
    assert abs(stern+68)<.00011 and abs(bow-56.32202)<.00011
    roof_plan={}
    end_plan={}
    new_edge_samples=defaultdict(list)
    for i,v in green.items():
        for (m,_),face in FACES.items():
            if np.max(abs(v[face,1]-top))<.00011:
                roof_plan[i]=(m,face)
                for idx in face:
                    low=v[idx^m];high=v[idx]
                    dy=high[1]-low[1]
                    assert dy>.8
                    # The blue example's cap edge follows the lower width of
                    # its 0.9 m panel. Share each seam across panel heights.
                    xx=high[0]+(low[0]-high[0])*b_height/dy
                    new_edge_samples[key_point(high)].append(xx)
            for z,sign in ((stern,1),(bow,-1)):
                if np.max(abs(v[face,2]-z))<.0002:
                    assert i not in end_plan
                    end_plan[i]=(m,face,sign)
    assert len(roof_plan)==16 and len(end_plan)==18
    samples={k:float(np.mean(s)) for k,s in new_edge_samples.items()}
    for point in roof[np.abs(roof[:,1]-roof[:,1].max())<.000002]:
        if abs(point[2]-50)<.0001:
            assert key_point(point) in samples
            samples[key_point(point)]=float(point[0])

    ordered={}
    children=defaultdict(list)
    assigned={}
    facing=[]
    totals=Counter()
    next_id=max(parts)+1
    orders=topology_rotations()

    def store(parent,v,kind,armor,keep_parent=False):
        nonlocal next_id
        i=parent if keep_parent else next_id
        if not keep_parent:next_id+=1
        p,q,score=write_part(parts[parent],i,v,armor,orders)
        ordered[i]=p
        children[parent].append(i)
        assigned[i]=q
        facing.append(score)
        totals[(col(p),kind)]+=1

    for i,p in parts.items():
        v=meshes[i]
        paint=col(p)
        armor=76 if paint==RED else p.find('armor').get('value')
        if paint==BLUE:
            store(i,v,'sample',armor,True)
            continue
        for n,side in enumerate(lateral(v,thickness)):
            store(i,side,'side',armor,n==0)
        if i in roof_plan:
            m,face=roof_plan[i]
            base=v[face].copy()
            vv=v.copy()
            vv[face^m]=base
            vv[face]=base
            vv[face,1]+=r_height
            vv[face,0]=[samples[key_point(p)] for p in base]
            store(i,vv,'roof',5)
        if i in end_plan:
            m,face,sgn=end_plan[i]
            vv=end_plate(v,face,m,sgn,thickness,end)
            store(i,vv,'aft_end' if sgn>0 else 'fore_end',5)

    root=E.Element('root')
    new_ship=E.SubElement(root,'ship',ship.attrib)
    new_ship.set('description','ARMORTEST | Open-bottom green armor box | Red side armor 76')
    new_ship.set('alwaysgeneratenewthumbnail','True')
    new_ship.extend(ordered.values())
    gg=E.SubElement(new_ship,'partGroups')
    for g in ship.findall('./partGroups/group'):
        ids=[i for s in g.get('ids').split(',') if s for i in children[int(s)]]
        if not ids:continue
        n=deepcopy(g)
        n.set('ids',','.join(map(str,ids)))
        gg.append(n)
        assert int(n.get('primary')) in ids

    expected={(RED,'side'):338,(GREEN,'side'):292,(GREEN,'roof'):16,
              (GREEN,'aft_end'):9,(GREEN,'fore_end'):9,(BLUE,'sample'):4}
    assert totals==expected
    E.indent(root,space='  ')
    raw=E.tostring(root,encoding='utf-8')+b'\n'
    candidate=D/'candidate.na'
    candidate.write_bytes(raw)
    out,verified=parse(candidate)
    assert len(verified)==668 and verified.keys()==assigned.keys()
    for i,p in verified.items():
        q,f=ng.mesh(p)
        assert np.max(abs(q-assigned[i]))<2e-8
        assert q[:4,2].mean()>q[4:,2].mean()
        if col(p)==RED:assert p.find('armor').get('value')=='76'
    assert hf(LIVE)==SOURCE_HASH
    with OUT.open('xb') as f:
        f.write(raw)
    print('PARTS',len(verified),dict(totals),'Lowest face-forward normal',round(min(facing),6))
    print('CAP SIZES',thickness,round(r_height,6),end)
    print('SHA256',hf(OUT),len(raw),flush=True)
if __name__=='__main__':main()


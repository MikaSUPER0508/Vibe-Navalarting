from copy import deepcopy
import math
from probe import *
from build import OUT as PREVIOUS, signature, TARGET

OUTPUT = ROOT/'outputs/V19_AA_Bulwarks_and_Bridge_Windows_Type0.na'

def unit(v):
    return v/np.linalg.norm(v)

def set_vec(e, tag, vector):
    ET.SubElement(e,tag,{axis:ng.fmt(val,8) for axis,val in zip('xyz',vector)})

def rotation_angles(basis):
    x=math.asin(np.clip(-basis[1,2],-1,1))
    y=math.atan2(basis[0,2],basis[2,2])
    z=math.atan2(basis[1,0],basis[1,1])
    return np.mod(np.degrees([x,y,z]),360)

def convert(old):
    v,_=ng.mesh(old)
    exterior=v[[2,3,6,7]]
    interior=v[[0,1,4,5]]
    horizontal=unit(exterior[1]-exterior[0])
    outward=unit(np.cross(horizontal,exterior[2]-exterior[0]))
    if outward@(exterior.mean(0)-interior.mean(0))<0:
        outward=-outward
    up=unit(np.cross(outward,horizontal))
    if up[1]<0:
        up=-up
        horizontal=-horizontal
    basis=np.column_stack((horizontal,up,outward))
    width=np.ptp(exterior@horizontal)
    height=np.ptp(exterior@up)
    thickness=(exterior.mean(0)-interior.mean(0))@outward
    center=exterior.mean(0)-outward*thickness/2
    e=ET.Element('part',id='0',ignorePhysics=old.get('ignorePhysics'),
                 instanceId=old.get('instanceId'))
    ET.SubElement(e,'data',length=ng.fmt(thickness,8),height=ng.fmt(height,8),
                  frontWidth=ng.fmt(width,8),backWidth=ng.fmt(width,8),
                  frontSpread='0',backSpread='0',upCurve='0',downCurve='0',
                  heightScale='1',heightOffset='0')
    set_vec(e,'position',center)
    set_vec(e,'rotation',rotation_angles(basis))
    set_vec(e,'scale',[1,1,1])
    for tag in ['color','armor']:
        e.append(deepcopy(old.find(tag)))
    assert np.allclose(ng.rotation(e.find('rotation')),basis,atol=1e-8,rtol=0)
    assert np.linalg.det(basis)>.99999999
    return e,basis,np.array([width,height,thickness]),exterior.mean(0)

def insert_only(base, parts):
    eol=b'\r\n' if b'\r\n' in base[:2048] else b'\n'
    anchor=eol+b'    <partGroups>'
    assert base.count(anchor)==1
    xml=[]
    for part in parts.values():
        ET.indent(part,space='  ',level=2)
        xml.append(b'    '+ET.tostring(part,encoding='utf-8').replace(b'\n',eol))
    addition=eol+eol.join(xml)
    output=base.replace(anchor,addition+anchor,1)
    assert output.replace(addition+anchor,anchor,1)==base
    return output

def audit(new_parts, plan):
    # Recreate the saved parts' native meshes and test a grid across each pane.
    tris={}
    solids=[p for p in new_parts.values() if p.get('id') in ('0','701')]
    for p in solids:
        c=vec(p)
        if max(abs(c[0])-12,6-c[1],c[1]-21,8-c[2],c[2]-26)>0:
            continue
        v,f=ng.mesh(p)
        if clip(v[None,:,:],[-6,13,12],[6,16,20])[0]:
            tris[int(p.get('instanceId'))]=v[f]
    for i,(basis,dim,face_center) in plan.items():
        e=new_parts[i]
        v,f=ng.mesh(e)
        assert e.get('id')=='0' and e.find('color').get('hex')=='000000'
        assert np.allclose(np.ptp(v@basis,axis=0),dim,rtol=0,atol=1e-7)
        assert abs(abs(ng.volume(v,f))-np.prod(dim))<1e-7
        width,height,thickness=dim
        horizontal,up,outward=basis.T
        distances=[]
        for a in np.linspace(-.46,.46,5):
            for b in np.linspace(-.46,.46,5):
                origin=face_center+a*width*horizontal+b*height*up+.12*outward
                hits={j:float(r.min()) for j,t in tris.items()
                      if len(r:=ng.ray_hits(origin,-outward,t))}
                assert i==min(hits,key=hits.get), (i,a,b)
                wall=min(hits[k] for k in TARGET if k in hits)
                gap=wall-hits[i]
                assert 0.008<=gap<=0.011 and gap<thickness
                distances.append(gap)
        print(i,'size',dim.round(6).tolist(),'show',round(min(distances),6),round(max(distances),6))

def main():
    original=NA.read_bytes()
    assert sha256(original).hexdigest()=='c8e00cd99b96ba152e55bce40da846ed457b67f27a03f8905e98922c6ec40395'
    _,ship,by,groups=read_parts(NA)
    _,_,prior,_=read_parts(PREVIOUS)
    expected=sorted(prior.keys()-by.keys())
    assert expected==list(range(17591,17601))
    new={}
    plan={}
    for i in expected:
        p,basis,dimensions,face=convert(prior[i])
        new[i]=p
        plan[i]=(basis,dimensions,face)
    payload=insert_only(original,new)
    OUTPUT.write_bytes(payload)
    _,after_ship,after,after_groups=read_parts(OUTPUT)
    assert len(after)==4822 and set(after)-set(by)==set(expected)
    assert all(signature(p)==signature(after[i]) for i,p in by.items())
    assert ship.attrib==after_ship.attrib and groups==after_groups
    audit(after,plan)
    assert NA.read_bytes()==original and OUTPUT.read_bytes()==payload
    print('Output SHA-256',sha256(payload).hexdigest())
    print('250 visibility and wall-fit samples passed; only 10 elements inserted')

if __name__=='__main__':
    main()

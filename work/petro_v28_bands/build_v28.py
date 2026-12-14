from survey_v28 import *
from build_v25 import set_vec,splice
from math import degrees,atan2
from PIL import Image,ImageDraw
from preview import render
from collections import defaultdict

EXPECTED='bd3fa3cc3587aa8179ebedf401789859f3863f409f152c4fa8a752d2fa459062'
SOURCE_HASH='162b5248144ec820f91d9a13e4e16bcb5672af7386f79810b975d4999064674c'
BARRELS={'fore':(14849,14850,14851),'aft':(14936,14937,14938)}
LIB=np.load(D/'parts.npz')

def body_radii(p):
    v,_=ng.mesh(p);lo,hi=v.min(0),v.max(0)
    return (lo[[0,2]]+hi[[0,2]])*.5,(hi[[0,2]]-lo[[0,2]])*.5

def measure_source(reference_centers):
    found={}
    for name,z in reference_centers.items():
        found[name]=[]
        for y in BANDS:
            sel=np.all(abs(T[:,:,1]-y)<.030,axis=1)&(G=='HP_MidBack_6')
            sel&=np.all(abs(T[:,:,0])<2.52,axis=1)&np.all(abs(T[:,:,2]-z)<3.79,axis=1)
            t=T[sel]
            assert len(t)>230
            low,high=t.min((0,1)),t.max((0,1))
            found[name].append([round(float(low[1]),4),round(float(high[1]),4)])
    assert found['fore']==found['aft']==[[14.94,14.97],[16.1415,16.17],[17.3415,17.3715]],found
    return found

def cast(origin,d,model):
    return np.unique(np.round(ng.ray_hits(origin,d,model),6))

def joined_shell(body,rims,cy,zc):
    min_relief=1.;max_relief=0.
    for y in (cy-.0101,cy+.00039,cy+.0101):
        origin=np.array([0.,y,zc])
        for angle in np.arange(.173,360,1.):
            t=np.deg2rad(angle)
            d=np.array([np.cos(t),0,np.sin(t)])
            out=max(np.concatenate([cast(origin,d,x) for x in body]))
            spans=[]
            for x in rims:
                h=cast(origin,d,x)
                if len(h)>=2:spans.append((h.min(),h.max()))
            # Both the OBJ and these prefabs have a thin ring spaced off
            # the shell, with separate radial attachment feet on the prefab.
            visible=sorted((lo,hi) for lo,hi in spans if hi>out+.08)
            assert visible,('missing perimeter',y,angle,out,spans)
            edge=visible[0][1]
            for lo,hi in visible[1:]:
                assert lo<=edge+.004,('separated rim ends',y,angle,visible)
                edge=max(edge,hi)
            dr=edge-out
            assert .08<dr<.30,(y,angle,out,spans,dr)
            min_relief=min(min_relief,dr)
            max_relief=max(max_relief,dr)
    return [round(min_relief,4),round(max_relief,4)]

def meshes_for_parts(parts):
    return {i:load_mesh(p,LIB) for i,p in parts.items()}

def view_pair(bands,body,nm,zc,source_z):
    out=Image.new('RGB',(1160,573),(46,62,74))
    box=([-2.85,13.7,source_z-3.77],[2.85,18.6,source_z+3.77])
    filt=clip(T,*box)
    sel=filt&((G=='HP_MidBack_2')|((G=='HP_MidBack_6')&np.logical_or.reduce(
        [np.all(abs(T[:,:,1]-y)<.032,axis=1) for y in BANDS])))
    ts=T[sel]
    r0,_=render(ts,np.tile([131,156,170],(len(ts),1)),np.ones(len(ts),int),
                (580,573),(.97,.19,.38),np.array([0,16.23,source_z]),64)
    out.paste(r0,(0,0));tr=[];colors=[];ids=[]
    for i,(p,(v,f)) in (body|bands).items():
        t=v[f]
        t=t[clip(t,[-3,13.64,zc-4.05],[3,18.7,zc+4.05])]
        tr.extend(t)
        colors.extend([list(bytes.fromhex(col(p)[:6]))]*len(t))
        ids.extend([i]*len(t))
    r1,_=render(np.array(tr),np.array(colors),np.array(ids),(580,573),
                (.97,.19,.38),np.array([0,16.23,zc]),64)
    out.paste(r1,(580,0))
    d=ImageDraw.Draw(out)
    d.text((16,18),'OBJ',fill='white')
    d.text((596,18),'V28',fill='white')
    out.save(D/(nm+'_comparison.jpg'),quality=90)

def main():
    assert fp(C)==fp(LIVE)==EXPECTED
    assert fp(SRC)==SOURCE_HASH
    _,ship,parts,groups=read_parts(C)
    assert len(parts)==6423 and all(i in groups['5'] for seq in BARRELS.values() for i in seq)
    zs={'fore':0.,'aft':-22.5}
    measured=measure_source(zs)
    new={}
    per_funnel=defaultdict(dict)
    bands_report=[]
    group_add={'5':[],'9':[]}
    start=max(parts)+1

    def add(kind,center,rotation,scale,parent,where):
        i=start+len(new)
        elem=ET.Element('part',id=str(kind),instanceId=str(i),ignorePhysics='true')
        for tag,xyz in [('position',center),('rotation',rotation),('scale',scale)]:
            ET.SubElement(elem,tag,x='0',y='0',z='0')
            set_vec(elem,tag,xyz)
        p=parts[parent]
        ET.SubElement(elem,'color',**p.find('color').attrib)
        ET.SubElement(elem,'armor',value='5')
        new[i]=elem
        for values in group_add.values():values.append(i)
        per_funnel[where][i]=elem
        return i

    for nm,(front,back,flanks) in BARRELS.items():
        fc,fr=body_radii(parts[front])
        ac,ar=body_radii(parts[back])
        assert abs(fc[0])+abs(ac[0])<.00001 and fc[1]>ac[1]
        # The stock 1524 has the same 15-degree facets as the actual shell
        # and reaches behind it. Fit the exposed arc to the OBJ's envelope.
        ff=np.array([2.439,fr[1]+.186]);aa=np.array([2.214,ar[1]+.194])
        body=[ng.mesh(parts[j])[0][ng.mesh(parts[j])[1]] for j in (front,back,flanks)]
        cz=(fc[1]+ac[1])/2
        for y0,y1 in measured[nm]:
            y=(y0+y1)/2;vscale=(y1-y0)/.04
            ids=[
                add(1524,[fc[0],y,fc[1]],[0,0,0],[ff[0],vscale,ff[1]],front,nm),
                add(1524,[ac[0],y,ac[1]],[0,180,0],[aa[0],vscale,aa[1]],back,nm)
            ]
            # The long edge along a side is taken between the two arc ends.
            # The prefab's beveled strip stays slightly overlapped at each end.
            for sign in (-1,1):
                F=np.array([sign*ff[0],fc[1]])
                A=np.array([sign*aa[0],ac[1]])
                delta=(A-F) if sign>0 else (F-A)
                length=np.linalg.norm(delta)
                ux=delta/length
                exterior=np.array([-ux[1],ux[0]])
                thickness=(ff[0]+aa[0])/2
                outer=(F+A)/2
                base=outer-exterior*(.17*thickness)
                yaw=degrees(atan2(-ux[1],ux[0]))%360
                ids.append(add(1515,[base[0],y,base[1]],[0,yaw,0],
                               [(length+.067)/5,vscale,thickness],flanks,nm))
            rings=[]
            for i in ids:
                m=load_mesh(new[i],LIB);v,f=m
                assert np.isfinite(v).all()
                assert abs(v[:,1].min()-y0)<1.5e-6 and abs(v[:,1].max()-y1)<1.5e-6
                kind=new[i].get('id')
                local=LIB['v'+kind]
                feet=(local[:,2]<.005) if kind=='1515' else (np.linalg.norm(local[:,[0,2]],axis=1)<.90)
                contact=[]
                for point in v[feet]:
                    origin=np.array([0,point[1],cz])
                    delta=point-origin
                    extent=max(np.concatenate([cast(origin,delta,shell) for shell in body]))
                    contact.append(extent-np.linalg.norm(delta))
                tie=min(contact)
                assert len(contact)>3 and tie>.012,(i,kind,tie)
                rings.append(v[f])
            relief=joined_shell(body,rings,y,cz)
            bands_report.append({'funnel':nm,'height_range':[y0,y1],'outer_offset_range':relief,'ids':ids})
    assert len(new)==24
    raw=splice(C.read_bytes(),{},set(),new,group_add,ship)
    staged=D/'candidate.na';staged.write_bytes(raw)
    _,_,final,gg=read_parts(staged)
    assert final.keys()==parts.keys()|new.keys()
    assert all(signature(final[i])==signature(p) for i,p in parts.items())
    assert all(gg[k]==ids|set(group_add.get(k,[])) for k,ids in groups.items())
    assert fp(C)==fp(LIVE)==EXPECTED
    OUT.write_bytes(raw)
    rpt={'base':fp(C),'obj':fp(SRC),'save':fp(OUT),'new_parts':len(new),
         'total_parts':len(final),'bands':bands_report}
    (D/'verification.json').write_text(json.dumps(rpt,indent=2),encoding='utf-8')
    print(json.dumps(rpt),flush=True)
    for nm,seq in BARRELS.items():
        center=body_radii(parts[seq[0]])[0][1]
        other=body_radii(parts[seq[1]])[0][1]
        bodies={i:(p,load_mesh(p)) for i,p in parts.items() if i in groups['5'] and p.get('id') in ('0','701')
                and abs(vec(p)[2]-zs[nm])<4.1 and 8.5<vec(p)[1]<22.4}
        objects={i:(p,load_mesh(p,LIB)) for i,p in per_funnel[nm].items()}
        view_pair(objects,bodies,nm,(center+other)/2,zs[nm])

if __name__=='__main__':main()

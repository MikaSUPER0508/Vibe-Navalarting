from pathlib import Path
import json,sys
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'Grozovoi_V26'))
import build_v26 as U
from build_v26 import A,B,N,Q,R,S,ET,V,PAINT,GROUP
from validate_v8 import exterior
from paint_v27 import surface_paint

BASE=D/'input_live_V26.na'
LIVE=U.LIVE.with_name('Grozovoi_V26.na')
OUT=D/'Grozovoi_V27.na'
PETRO=LIVE.with_name('USSR Petropavlovsk.na')
SHA='4c981b30b70cb5f5d9c50bc3a073eb03005b2fb6472b6f4233912e03f4e086fe'
_,parts,groups=R.read(BASE)
input_tree=np.load(D.parents[1]/'work/thunder_stage1/obj.npz')
v25=json.loads((D.parent/'Grozovoi_V25'/'Build.json').read_text('utf8'))
v24=json.loads((D.parent/'Grozovoi_V24'/'Build.json').read_text('utf8'))
v26=json.loads((D.parent/'Grozovoi_V26'/'Build.json').read_text('utf8'))
DETAIL='Hull Fittings'
DECK_GEAR='374048'

def user_ribs(s):
    wind=v24['wind']
    path=np.array(wind['world_path'])
    normals=V.normals(path)
    high=np.array(wind['crest_y'])
    v=np.diff(path,axis=0)
    old=v25['fore']['ribs']
    for i in old:
        if i in s.parts:
            s.remove(i,'Restore the complete OBJ wind-screen ribs with the two-band contour')
    back=V.cat(parts,wind['backing'])
    retained=[]
    for k in range(345,389):
        vv=V.source('midfront'+str(k)).reshape(-1,3)
        if vv[:,1].min()>10.41 or vv[:,1].max()<12.14:
            continue
        z=vv[vv[:,1]>vv[:,1].max()-.18][:,[0,2]].mean(0)
        u=np.clip(np.einsum('ij,ij->i',z-path[:-1],v)/np.sum(v*v,axis=1),.006,.994)
        d=np.linalg.norm(path[:-1]+u[:,None]*v-z,axis=1)
        j=int(np.argmin(d)); t=u[j]
        if d[j]>.20:
            continue
        vals=[]
        du=.0105/np.linalg.norm(v[j])
        for f in (t-du,t+du):
            pt=path[j]+f*v[j]
            off=normals[j]+f*(normals[j+1]-normals[j])
            normal=V.unit(off)
            y=high[j]+f*(high[j+1]-high[j])
            # Match the existing outside wall and the two exposed source folds.
            root=V.ray_surface(back,pt,10.70,normal)-.009*normal
            r=np.array([root,root,root,root])
            out=np.array([root+.029*normal,pt-.018*off,pt-.046*off,pt-.017*off])
            Ys=np.array([10.455,y-.196,y-.1065,y-.010])
            vals.append((np.c_[r[:,0],Ys,r[:,1]],np.c_[out[:,0],Ys,out[:,1]]))
        result=[]
        for n in range(3):
            a,b=vals[0]
            c,d=vals[1]
            # The two complete radial cross-sections form one closed web.
            out=[b[n],b[n+1],a[n+1],a[n]]
            other=[d[n],d[n+1],c[n+1],c[n]]
            result.extend(Q.plate(s,np.array(out),np.array(other),GROUP,PAINT,
                                  'Original wind-screen rib with a two-fold top and fitted root'))
        retained.append({'source':f'midfront{k}','ids':result,'path_segment':j,
                         'fold_heights':[10.455,float(high[j]+t*(high[j+1]-high[j])-.196),
                                          float(high[j]+t*(high[j+1]-high[j])-.1065),
                                          float(high[j]+t*(high[j+1]-high[j])-.010)]})
    return retained

def box(s,x,z,w,l,y0,y1,color,reason):
    a,b=x-w/2,x+w/2
    c,d=z-l/2,z+l/2
    v=np.array([[b,y1,d],[a,y1,d],[b,y0,d],[a,y0,d],
                [b,y1,c],[a,y1,c],[b,y0,c],[a,y0,c]])
    return s.solid(v,DETAIL,reason,color)

def cone(s,x,z,y0,y1,r0,r1,why,color,axis=(0,1,0)):
    a=np.array([x,y0,z])
    b=a+np.asarray(axis)*(y1-y0)
    p=N.make_round_hull(0,a,r0,b,r1,color=color,armor=8,physics=False,decimals=8)
    return s.place(p,DETAIL,why)

def mesh_obj(key):
    return V.source(key) if key.startswith('bow') else input_tree['v'][input_tree[key]]

def gear(s):
    deck=V.cat(parts,groups['Deck'])[:,:,[1,0,2]]

    def seat(x,z):
        y=float(exterior(np.array([[x,z]]),deck,1)[0])
        if not np.isfinite(y):
            raise ValueError(('Deck contact unavailable',x,z))
        return y
    def footprint(key):
        o=mesh_obj(key)
        lo,hi=o.min((0,1)),o.max((0,1))
        return (lo+hi)*.5,hi-lo
    _,pet,_=R.read(PETRO)
    refs=[28940,28941,28942,28972,28973,28974]
    assert all(pet[i].get('id')=='0' for i in refs)
    base_color=pet[28942].find('color').get('hex')
    dark_color=pet[28940].find('color').get('hex')
    records={}
    def cylinders(key,layers):
        c,d=footprint(key)
        x,z=c[[0,2]]
        y=seat(x,z)
        radius=layers[0][2]
        th=np.linspace(0.,2*np.pi,12,endpoint=False)
        surface=np.array([seat(x+.94*radius*np.cos(a),z+.94*radius*np.sin(a)) for a in th])
        sy=max(.014,float(y-surface.min()+.006))
        made=[]
        for k,(low,hi,r0,r1,col) in enumerate(layers):
            made.append(cone(s,x,z,y+low-(sy if k==0 else 0),y+hi,r0,r1,key,col))
        records[key]={'parts':made,'station':[float(x),y,float(z)],
                      'radius':max(max(a[2:4]) for a in layers)}
    fw=[
        (0,.109,.406,.406,base_color),
        (.109,.177,.406,.333,dark_color),
        (.177,.595,.333,.285,DECK_GEAR),
        (.595,.628,.285,.346,dark_color),
        (.628,.732,.346,.332,dark_color)]
    for key in ('bow2','bow3'):
        cylinders(key,fw)
    cylinders('rm254_anchor_capstan_stern_78',[
        (0,.084,.513,.477,base_color),
        (.084,.279,.477,.319,base_color),
        (.279,.527,.319,.265,DECK_GEAR),
        (.527,.616,.265,.335,dark_color),
        (.616,.676,.335,.335,dark_color)])
    for key in ('rm179_anchor_stopper_8','rm179_anchor_stopper_10'):
        c,dim=footprint(key);x,z=c[[0,2]]; y=seat(x,z)
        made=[box(s,x,z,.327,.59,y-.029,y+.065,base_color,'Anchor-stopper seating plate')]
        for sign in (-1,1):
            made.append(box(s,x+sign*.092,z,.105,.476,y+.063,y+.28,DECK_GEAR,'Anchor stopper side cheek'))
        made.append(cone(s,x-.147,z,y+.292,y+.586,.068,.068,
                         'Anchor stopper transverse pin',dark_color,(1,0,0)))
        records[key]={'parts':made,'station':[float(x),y,float(z)],'radius':.30}
    for key in ('rm221_ventilation_mushroom_12','rm221_ventilation_mushroom_14','rm221_ventilation_mushroom_15'):
        cylinders(key,[(0,.216,.076,.071,PAINT),(.216,.266,.146,.119,PAINT),
                       (.266,.291,.119,.080,PAINT)])
    for key in ('rm060_hatch_6','rm060_hatch_7'):
        cylinders(key,[(0,.190,.349,.349,PAINT),
                       (.190,.255,.349,.326,'657580')])
    for key in ('rm281_bollard_13','rm281_bollard_18','rm281_bollard_21','rm281_bollard_22'):
        c,dim=footprint(key);x,z=c[[0,2]]
        corners=np.array([[a,b] for a in (-.1915,.1915) for b in (-.5175,.5175)])
        for step in np.linspace(0,.28,15):
            at=x-np.sign(x)*step
            heel=exterior(corners+[at,z],deck,1)
            if np.isfinite(heel).all():
                x=at
                break
        else:
            raise ValueError(('No supported bollard footprint',key))
        y0=seat(x,z)
        parts_out=[box(s,x,z,.383,1.035,y0-.056,y0+.063,base_color,'Twin bollard welded deck plate')]
        for shift in (-.345,.345):
            q=seat(x,z+shift)
            parts_out.extend([cone(s,x,z+shift,y0+.051,q+.377,.117,.117,'Mooring bitts',DECK_GEAR),
                              cone(s,x,z+shift,q+.376,q+.437,.152,.152,'Rounded bollard head',dark_color)])
        records[key]={'parts':parts_out,'station':[float(x),y0,float(z)],'radius':.525}
    return {'items':records,'petropavlovsk_source':str(PETRO),'ref_sha256':A.digest(PETRO),'example_parts':refs}

def build():
    assert A.digest(BASE)==A.digest(LIVE)==SHA and A.digest(A.OBJ)==A.SOURCE_HASH
    S.INPUT=BASE; S.OUT=D; S.MODEL=OUT
    s=S.Ship()
    report={'ribs':user_ribs(s),'gear':gear(s)}
    print('ribs and fittings',len(report['ribs']),len(s.added),flush=True)
    report['paint']=surface_paint(s)
    print('paint',len(report['paint']['recolored']),len(report['paint']['skin']),flush=True)
    s.finish()
    s.ship.set('description','Grozovoi V27 | detailed wind screens, anchor gear and OBJ hull-side livery')
    ET.ElementTree(s.root).write(OUT,encoding='utf-8',xml_declaration=True)
    report.update(input_hash=SHA,output_hash=A.digest(OUT),count=len(s.parts),
                  added=s.added,removed=s.removed,changed=s.changed)
    (D/'Build.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
    print('saved',len(s.parts),report['output_hash'])

if __name__=='__main__':
    build()



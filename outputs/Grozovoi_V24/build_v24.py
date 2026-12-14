from pathlib import Path
import sys
import json
import xml.etree.ElementTree as ET

import numpy as np

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'Grozovoi_V23'))
from survey_v23 import A,B,N,Q,R,S
from upper_v23 import source,loft,flat
from upper import ring,horizontal_section
from verify_v19 import mesh as cat
from validate_v8 import exterior

BASE=D/'input_live_V23.na'
LIVE=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Grozovoi_V23.na'
OUT=D/'Grozovoi_V24.na'
START='f7673a02b47487626ef99a857801c76496c72211453acd8786654fed67eba0ca'
GROUP='Upper Screens'
PAINT='788994'
PANE='29383F'
TRIM='647782'
LIMIT=2200
_,input_parts,input_groups=R.read(BASE)
old_build=json.loads((D.parent/'Grozovoi_V23'/'Build.json').read_text('utf8'))

def unit(v):
    return v/np.linalg.norm(v)

def xyz(p,y):
    return np.array([p[0],y,p[1]])

def plate(s,outside,inside,why,col=PAINT):
    return Q.plate(s,np.array(outside),np.array(inside),GROUP,col,why)

def panel(s,a,b,c,d,why,col=PAINT):
    outer=[a[0],a[1],b[1],b[0]]
    inner=[c[0],c[1],d[1],d[0]]
    return plate(s,outer,inner,why,col)

def normals(path):
    seg=np.array([unit(b-a) for a,b in zip(path,path[1:])])
    n=np.c_[-seg[:,1],seg[:,0]]
    result=[n[0]]
    for a,b in zip(n,n[1:]):
        result.append((a+b)/(1.+a@b))
    return np.array([*result,n[-1]])

def ray_surface(wall,p,y,n,offset=.025,max_depth=.75):
    point=xyz(p+offset*n,y)
    axis=xyz(n,0.)
    hits=N.ray_hits(point,-axis,wall)
    hits=hits[hits<max_depth]
    if not len(hits):
        raise ValueError(('missing attachment',p,y,n))
    return (point-hits.min()*axis)[[0,2]]

def bridge_wind(s):
    # XZ lip and end levels from the forward gallery deflector in midfront5.
    right=np.array([[4.1595,17.649],[4.1595,21.297],[4.1595,23.1375],
                    [4.1595,23.5605],[4.1025,24.0165],[3.8205,24.4305],
                    [3.420,24.699],[3.009,24.792]])
    # The contour follows a U when read from port aft to starboard aft.
    path=np.vstack([right*[-1.,1.],right[::-1]])
    high=np.where(path[:,1]<=21.297,12.195,12.942)
    fold_y=np.array([high-.213,high-.133,high-.086,high])
    n=normals(path)
    out=[path,path-.027*n,path-.027*n,path]
    ins=[p-.023*n for p in out]
    rows=[np.array([xyz(p,y) for p,y in zip(row,fold_y[k])]) for k,row in enumerate(out)]
    inner=[np.array([xyz(p,y) for p,y in zip(row,fold_y[k])]) for k,row in enumerate(ins)]
    ids={'folds':[],'shelf':[],'ribs':[],'rib_joints':[]}
    for k in range(len(path)-1):
        xs=slice(k,k+2)
        run=[]
        for j in range(3):
            group=panel(s,rows[j][xs],rows[j+1][xs],inner[j][xs],inner[j+1][xs],
                         'Continuous three-face bridge wind deflector')
            run.append(group)
        ids['folds'].append(run)

    backing_ids=[10130,10131,10132,10133,10134,*range(10139,10147)]
    back=cat(input_parts,backing_ids)
    base_y=np.full(len(path),10.450)
    mounted=[]
    shelf_path=path.copy()
    shelf_path[[0,-1],1]+=.030
    for p,v in zip(shelf_path,n):
        mounted.append(ray_surface(back,p,10.54,unit(v)))
    mounted=np.array(mounted)
    inside=mounted-.010*n
    ledge=mounted+.081*n
    shelves=[]
    for k in range(len(path)-1):
        e=slice(k,k+2)
        station=lambda a,dy: np.array([xyz(p,y+dy) for p,y in zip(a[e],base_y[e])])
        run=panel(s,station(ledge,0),station(ledge,.056),station(inside,0),station(inside,.056),
                    'Single-layer continuous bridge wind deflector ledge')
        shelves.append(run)
    ids['shelf']=shelves

    selected=[347,348,349,351,352,353,345,360,364,366,370,371,372,373,368]
    # Preserve regular bays. Use a representative subset of the fine reference ribs.
    templates=[]
    for j in selected:
        src=source('midfront'+str(j)).reshape(-1,3)
        c=(src.min(0)+src.max(0))*.5
        q=c[[0,2]]
        if j==347:
            templates.append(np.array([0.,24.78]))
        else:
            templates.extend((q, q*[-1.,1.]))
    def rib_on(k, t, thick):
        a,b=path[k:k+2]
        n1,n2=n[k:k+2]
        y0,y1=fold_y[0][k:k+2]
        delta=thick/(2*np.linalg.norm(b-a))
        edges=[]
        for u in (t-delta,t+delta):
            p=a+u*(b-a)
            v=unit(n1+u*(n2-n1))
            y=y0+u*(y1-y0)
            root=ray_surface(back,p,10.516,v)-.009*v
            crown=ray_surface(back,p,y+.038,v)-.006*v
            edges.append([xyz(root,10.503),xyz(root+.063*v,10.503),
                          xyz(p-.019*v,y+.025),xyz(crown,y+.038)])
        made=plate(s,*edges,'Seated transverse rib under the bridge wind lip')
        mid=np.mean(edges,axis=0)
        ids['rib_joints'].append({'ids':made,'run':k,
                                  'base':((mid[0]+mid[1])*.5+[0,.001,0]).tolist(),
                                  'outer_tip':(mid[2]-xyz(unit((n1+n2)*.5)*.004,.003)).tolist(),
                                  'backing':((mid[0]+mid[3])*.5+xyz(unit((n1+n2)*.5)*.003,0)).tolist()})
        return made
    for target in templates:
        v=np.diff(path,axis=0)
        t=np.einsum('ij,ij->i',target-path[:-1],v)/np.sum(v*v,axis=1)
        t=np.clip(t,.035,.965)
        k=int(np.argmin(np.linalg.norm(path[:-1]+t[:,None]*v-target,axis=1)))
        ids['ribs'].extend(rib_on(k,t[k],.031))
    for k in (0,len(path)-2):
        t=.015 if k==0 else .985
        ids['ribs'].extend(rib_on(k,t,.040))

    ids['backing']=backing_ids
    ids['world_path']=path.tolist()
    ids['crest_y']=high.tolist()
    ids['shelf_inner']=inside.tolist()
    ids['shelf_outer']=ledge.tolist()
    ids['shelf_bottom_y']=base_y.tolist()
    return ids

def box(s,l,h,reason,paint=PAINT):
    x,y,z=l
    X,Y,Z=h
    v=np.array([[X,Y,Z],[x,Y,Z],[X,y,Z],[x,y,Z],
                [X,Y,z],[x,Y,z],[X,y,z],[x,y,z]])
    return s.solid(v,GROUP,reason,paint)

def bridge_console(s):
    deck=cat(input_parts,input_groups[GROUP])[:,:,[1,0,2]]
    p=source('midfront144')
    low,high=p.min((0,1)),p.max((0,1))
    lip=ring(horizontal_section(p,(low[1]+high[1])*.5),tol=.084,max_nodes=10)
    seat=float(exterior(np.array([[0.,23.72]]),deck,1)[0])
    assert abs(seat-10.496)<.001,seat
    foot=box(s,[-.56,seat-.007,23.40],[.56,low[1]+.014,24.18],
             'Central chart table pedestal')
    return [foot,*loft(s,lip,lip,flat(low[1]),flat(high[1]),TRIM,'Source chart shelf in the open bridge')]

def aft_braces(s):
    aft=old_build['superstructures']
    back=cat(input_parts,aft['aft_upper_shell'])
    wing=[]
    # Work inside the existing aft shield and away from the funnel throat.
    zones=[(1.85,-18.80,0.,1.),(3.10,-20.16,.60,.79),(3.80,-22.89,1.,0.)]
    for x,z,nx,nz in zones:
        for sign in (-1,1):
            normal=unit(np.array([sign*nx,nz]))
            tangent=np.array([normal[1],-normal[0]])
            edges=[]
            for side in (-1,1):
                p=np.array([sign*x,z])+side*.046*tangent
                root=ray_surface(back,p,6.02,normal,offset=.98,max_depth=1.79)-.019*normal
                edges.append([xyz(root- .37*normal,5.949),xyz(root,5.949),
                              xyz(root,6.79),xyz(root-.088*normal,6.79)])
            wing.extend(plate(s,*edges,'Internal gusset between the aft wind screen and platform'))
    return wing

def portholes(s):
    aft=old_build['superstructures']
    back=cat(input_parts,aft['aft_deckhouse'])
    result=[]
    for k in (49,50,56,57,61,62):
        t=source('midback'+str(k))
        lo,hi=t.min((0,1)),t.max((0,1))
        pos=(lo+hi)*.5
        radius=np.mean((hi-lo)[1:])*.5
        pos[1]=min(pos[1],5.704-radius)
        for sign in (-1,1):
            origin=np.array([sign*3.9,*pos[1:]])
            axis=np.array([float(sign),0.,0.])
            hits=N.ray_hits(origin,-axis,back)
            q=origin-hits.min()*axis
            a=N.make_round_hull(0,q-.008*axis,radius,q+.028*axis,radius,color=TRIM,
                               gloss=0,armor=8,physics=False,decimals=8)
            b=N.make_round_hull(0,q+.025*axis,radius*.725,q+.034*axis,radius*.725,color=PANE,
                               gloss=0,armor=8,physics=False,decimals=8)
            m=s.place(a,GROUP,'Raised rim around the OBJ deckhouse porthole')
            j=s.place(b,GROUP,'Dark deckhouse porthole face')
            result.append({'ids':[m,j],'center':q.tolist(),'normal':axis.tolist(),'r':float(radius)})
    return result

def hatches(s):
    aft=old_build['superstructures']
    roof=cat(input_parts,aft['aft_deckhouse'])[:,:,[1,0,2]]
    ids=[]
    for sign in (-1,1):
        x,z=sign*2.238,-33.104
        y=float(exterior(np.array([[x,z]]),roof,1)[0])
        assert abs(y-5.953)<.001,y
        ids.append(box(s,[x-.48,y-.009,z-.46],[x+.48,y+.27,z+.46],'Aft platform hatch coaming'))
        ids.append(box(s,[x-.525,y+.268,z-.505],[x+.525,y+.342,z+.505],
                      'Aft platform hatch lid',TRIM))
    return ids

def build():
    assert A.digest(BASE)==START==A.digest(LIVE)
    assert A.digest(A.OBJ)==A.SOURCE_HASH
    S.INPUT=BASE
    S.OUT=D
    S.MODEL=OUT
    s=S.Ship()
    data={'wind':bridge_wind(s),'console':bridge_console(s),'aft_gussets':aft_braces(s),
          'portholes':portholes(s),'hatches':hatches(s)}
    assert len(s.parts)<=LIMIT,len(s.parts)
    s.finish()
    s.ship.set('description','Grozovoi V24 | detailed bridge screen and deckhouse fittings')
    ET.ElementTree(s.root).write(OUT,encoding='utf-8',xml_declaration=True)
    data.update(input_hash=START,output_hash=A.digest(OUT),parts=len(s.parts),added=s.added)
    (D/'Build.json').write_text(json.dumps(data,indent=2),encoding='utf8')
    print('Saved',len(s.parts),len(s.added),A.digest(OUT))

if __name__=='__main__':
    build()







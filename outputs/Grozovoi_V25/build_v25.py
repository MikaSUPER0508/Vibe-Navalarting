from pathlib import Path
import sys, json
import numpy as np

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'Grozovoi_V24'))
import build_v24 as V
from build_v24 import A,B,N,Q,R,S,ET,GROUP,PAINT,TRIM
from upper_v23 import section,loft,flat,ring,walls
from stem_v25 import patch

BASE=D/'input_live_V24.na'
LIVE=V.LIVE.with_name('Grozovoi_V24.na')
OUT=D/'Grozovoi_V25.na'
SHA='240c31003e9bb26db6d67f6c9d7dbf2bac0d620ba88f2015b7743681063f8f17'
prior=json.loads((D.parent/'Grozovoi_V24'/'Build.json').read_text('utf8'))
old_aft=V.old_build['superstructures']
INK='535F67'

def shape(s,i,v,why,color=None):
    group=next(g for g in s.groups if i in s.groups[g])
    return Q.shape(s,v,group,i,why,color)

def height(s,i,old,new,why,color=None):
    v=R.geom(s.parts[i])[0].copy()
    v[abs(v[:,1]-old)<.00065,1]=new
    return shape(s,i,v,why,color)

def lift(s,i,y,why):
    v=R.geom(s.parts[i])[0].copy()
    v[:,1]+=y
    return shape(s,i,v,why)

def erase(s,ids,why):
    for i in ids:
        s.remove(i,why)

def planar_cell(s,a,b,lower,upper,reason,color,instance=None):
    v=np.array([a,b])
    points=[]
    for row in v[::-1]:
        row=row[np.argsort(row[:,0])[::-1]]
        points.extend([[row[0,0],upper,row[0,1]],[row[1,0],upper,row[1,1]],
                       [row[0,0],lower,row[0,1]],[row[1,0],lower,row[1,1]]])
    pts=np.array(points)
    if instance is not None:
        return shape(s,instance,pts,reason,color)
    return s.solid(pts,GROUP,reason,color)

def section_pairs(nodes):
    return [np.array([[-x,z],[x,z]]) for z,x in nodes]

def run(s,nodes,lower,upper,why,color,parents=None):
    rows=section_pairs(nodes)
    return [planar_cell(s,a,b,lower,upper,why,color,None if parents is None else parents[k])
            for k,(a,b) in enumerate(zip(rows,rows[1:]))]

def fore(s):
    data={}
    height(s,10081,10.295,10.4445,'Extend the continuous bridge body to the platform underside',PAINT)
    # Carry the aft projection of the platform down to the lower bridge body.
    web=np.array([[.50,10.444,15.45],[-.50,10.444,15.45],
                  [.41,7.868,15.45],[-.41,7.868,15.45],
                  [.50,10.444,13.86],[-.50,10.444,13.86],
                  [.41,7.868,15.18],[-.41,7.868,15.18]])
    data['stays']=[s.solid(web,GROUP,'Tapered web below the bridge platform and mast heel',PAINT)]
    spans=[[(13.485,2.985),(14.8635,3.1065)],
           [(14.8635,4.107),(15.3315,4.5345),(17.181,4.5345),(17.649,4.107)],
           [(17.649,3.9075),(23.547,3.9075),(23.9295,3.8595),(24.2535,3.6435),
            (24.471,3.3195),(24.546,3.012)]]
    erase(s,range(11124,11134),'Re-form the fore deck and flooring to the shield outer pattern')
    data['structure']=[i for span in spans for i in run(s,span,10.44,10.4955,
                             'Bridge deck outer edge follows the wind shield footing',PAINT)]
    data['planks']=[i for span in spans for i in run(s,span,10.4955,10.5455,
                             'Independent 50 mm navigating-bridge flooring',INK)]
    for i in range(10130,10153):
        v=R.geom(s.parts[i])[0].copy()
        v[abs(v[:,1]-10.495)<.001,1]=10.5455
        if i in (10151,10152):
            v[v[:,2]>17.649,2]=17.649
        shape(s,i,v,'Seat the wind and return shields on top of the flooring')
    for i in (10076,10077):
        height(s,i,7.825,7.832,'Close the lower gallery support to its 50 mm upper skin')
    for i in range(11115,11124):
        height(s,i,7.824,7.830,'50 mm lower gallery face, seated on the existing bridge')
    for i in prior['console']:
        lift(s,i,.05,'Set the chart table on the finished deck')
    erase(s,[i for run in prior['wind']['shelf'] for i in run],
          'Consolidate the strip under the wind lip into the wide shared deck and flooring')
    xz=np.array(prior['wind']['world_path'])
    ribs=prior['wind']['rib_joints']
    keep=set(range(len(ribs)))-{3,4,7,8,15,16,23,24,27,28}
    data['ribs']=[]
    for j,row in enumerate(ribs):
        i,=row['ids']
        if j not in keep:
            s.remove(i,'Space the complete wind lip ribs symmetrically within the ship budget')
            continue
        v=R.geom(s.parts[i])[0].copy()
        bot=abs(v[:,1]-10.503)<.00065
        k=row['run']
        t=V.unit(xz[k+1]-xz[k]);n=np.array([-t[1],t[0]])
        foot=v[bot][:,[0,2]]
        d=foot@n
        # Keep some foot inside the 25 mm backing; taper the leading foot back to the deck edge.
        mask=d>d.min()+.032
        foot[mask]-=(.056*n)
        v[np.flatnonzero(bot)[:,None],[0,2]]=foot
        v[bot,1]=10.5455
        data['ribs'].append(shape(s,i,v,'Taper the web foot to the new flush platform edge'))
    return data

def middle(s):
    # These four side cells and the central rectangle share the same exact plan corners.
    c,d,e,f,g,h=np.array([[1.497,-4.44],[4.506,-3.04],[7.302,-4.914],
                         [7.302,-8.562],[4.506,-10.4355],[1.497,-9.036]])
    # Use original projected corners with rounding to the four intended shared stations.
    points=np.array([c,d,e,f,g,h])
    existing=[10162,10163,10164,10165,10166]
    data={'floor':[],'structure':existing}
    for i in existing:
        v=R.geom(s.parts[i])[0].copy()
        for j,p in enumerate(v):
            ref=points.copy()
            ref[:,0]*=np.sign(p[0])
            q=ref[np.argmin(np.linalg.norm(ref-p[[0,2]],axis=1))]
            if np.linalg.norm(q-p[[0,2]])<.008:
                v[j,[0,2]]=q
        shape(s,i,v,'Common exact corners at the central platform joints',PAINT)
        cap=v.copy()
        cap[:,1]=np.where(v[:,1]>5.99,6.053,6.003)
        data['floor'].append(s.solid(cap,GROUP,'50 mm flooring over middle platform',INK))
    outer_edges=np.array([d,e,f,g])
    for i in range(10181,10199):
        w=R.geom(s.parts[i])[0].copy()
        for k,p in enumerate(w):
            q=p[[0,2]]*np.array([np.sign(p[0]),1.])
            edge=np.diff(outer_edges,axis=0)
            t=np.clip(np.sum((q-outer_edges[:-1])*edge,axis=1)/np.sum(edge**2,axis=1),0.,1.)
            on=outer_edges[:-1]+t[:,None]*edge
            j=np.argmin(np.linalg.norm(on-q,axis=1))
            if np.linalg.norm(on[j]-q)<.004:
                w[k,[0,2]]=on[j]*np.array([np.sign(p[0]),1.])
        w[abs(w[:,1]-6.003)<.00065,1]=6.053
        shape(s,i,w,'Align middle-platform panel foot and outer edge')
    height(s,10167,6.003,6.053,'Stand the equipment block on its flooring')
    height(s,10168,6.789,6.784,'50 mm cap on the central equipment pedestal',INK)
    # Two side webs beneath the outboard galleries follow the study/model coordinates.
    data['stays']=[V.box(s,[sign*4.64-.075,3.505,-8.96],
                          [sign*4.64+.075,5.865,-4.79],
                          'Continuous underside web for the outboard middle platform') for sign in (-1,1)]
    return data

def aft(s):
    data={}
    removed=[i for i in old_aft['aft_deckhouse'] if i>=13215]
    erase(s,removed,'Rework the aft canopy in one continuous profile')
    # Use one arc for both the weather deck and the perimeter shield.
    src=section('midback1',5.89,12)
    raised=section('midback1',6.72,12)
    raised=ring(np.vstack([raised,raised*np.array([-1.,1.])]),tol=.002,max_nodes=20)
    elbow=raised[np.argmax(raised[:,0]),1]
    plan=ring(np.r_[src[src[:,1]<elbow-.001],raised[raised[:,1]>=elbow-.001]],
              tol=.002,max_nodes=20)
    data['structure']=loft(s,section('midback1',5.71,10),plan,flat(5.732),flat(5.953),
                           PAINT,'Continuous bearing face under the aft platform')
    data['floor']=loft(s,plan,plan,flat(5.953),flat(6.003),INK,'Single 50 mm aft platform flooring')
    for i in old_aft['aft_upper_shell']:
        height(s,i,5.951,6.003,'Seat the existing aft shield flush on the platform')
    for i in prior['aft_gussets']:
        height(s,i,5.949,6.003,'Seat the aft shield brackets on their flooring')
    for i in prior['hatches']:
        lift(s,i,.05,'Lift the paired hatch covers onto the finished platform')
    old=[i for i in old_aft['aft_cabin'] if i in s.parts]
    erase(s,old,'Make the rear cabin pedestal a single supported structure')
    body=V.box(s,[-1.5045,6.003,-32.017],[1.5045,8.235,-29.332],
                'Full-width rear pedestal supported directly on the deck')
    nodes=[(-32.137,1.385),(-32.001,1.617),(-29.335,1.617),(-29.205,1.39)]
    data['cabin']=[body,*run(s,nodes,8.235,8.285,'One 50 mm platform on rear pedestal',INK)]
    return data

def wind_lip(s):
    # The original folded deflector has two inclined surfaces and an open gap
    # to the solid shield. The source pipe railings are a separate feature.
    wind=prior['wind']
    path=np.array(wind['world_path'])
    high=np.array(wind['crest_y'])
    normal=V.normals(path)
    coords=[path,path-.030*normal,path]
    levels=high[None,:]-np.array([.213,.1065,0.])[:,None]
    out=[np.c_[p[:,0],y,p[:,1]] for p,y in zip(coords,levels)]
    inn=[np.c_[p[:,0]-.022*normal[:,0],y,p[:,1]-.022*normal[:,1]] for p,y in zip(coords,levels)]
    erase(s,[i for row in wind['folds'] for layer in row for i in layer],'Use both source folds of the wind deflector')
    result=[]
    for k in range(len(path)-1):
        e=slice(k,k+2)
        run=[]
        for j in range(2):
            run.append(V.panel(s,out[j][e],out[j+1][e],inn[j][e],inn[j+1][e],
                               'Two sloped source bands of the folded wind strip'))
        result.append(run)
    return result

def cylinders(s):
    def round_part(a,b,r,why):
        p=N.make_round_hull(0,a,r,b,r,color=PAINT,armor=8,physics=False,decimals=8)
        return s.place(p,GROUP,why)
    return [
        round_part([0,10.5435,16.51],[0,11.182,16.51],.826,'Forward rangefinder cylindrical pedestal'),
        round_part([0,6.782,-6.738],[0,8.034,-6.738],.802,'Aft rangefinder cylindrical pedestal'),
        round_part([0,10.5435,14.282],[0,24.033,13.547],.170,'Single cylindrical forward mast'),
        round_part([0,6.001,-20.015],[0,18.785,-19.735],.144,'Single cylindrical aft mast'),
    ]

def build():
    assert A.digest(BASE)==SHA==A.digest(LIVE)
    assert A.digest(A.OBJ)==A.SOURCE_HASH
    S.INPUT=BASE;S.OUT=D;S.MODEL=OUT
    s=S.Ship()
    data={'fore':fore(s),'middle':middle(s),'aft':aft(s),'cylinders':cylinders(s)}
    data['wind']=wind_lip(s)
    erase(s,[i for row in prior['portholes'] for i in row['ids']], 'Defer the portholes to the window detailing stage')
    data['bow']=patch(s)
    print('count',len(s.parts),'fore/aft',len(data['fore']['planks']),len(data['aft']['floor']),'bow',len(data['bow']))
    assert len(s.parts)<=2200,len(s.parts)
    s.finish()
    s.ship.set('description','Grozovoi V25 | connected platform structures, fitted floors, native masts')
    ET.ElementTree(s.root).write(OUT,encoding='utf-8',xml_declaration=True)
    data.update(parts=len(s.parts),input_hash=SHA,output_hash=A.digest(OUT),
                removed=s.removed,added=s.added,changed=s.changed)
    (D/'Build.json').write_text(json.dumps(data,indent=2),encoding='utf8')

if __name__=='__main__':
    build()








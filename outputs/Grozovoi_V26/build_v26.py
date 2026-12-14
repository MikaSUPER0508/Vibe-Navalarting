from pathlib import Path
import json,sys
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'Grozovoi_V25'))
from build_v25 import V,A,B,N,Q,R,S,ET,GROUP,PAINT,INK,shape,height,lift,erase,run,planar_cell

BASE=D/'input_marked_V25.na'
LIVE=V.LIVE.with_name('Grozovoi_V25.na')
OUT=D/'Grozovoi_V26.na'
SHA='bf17212b7deae1f54df37f813ca6438a07f4358767feaf57682c1b841e9e3147'
REF=LIVE.with_name('Example.2.na')
oldmeta=json.loads((D.parent/'Grozovoi_V25'/'Build.json').read_text('utf8'))
_,marked,groups=R.read(BASE)
_,unmarked,_=R.read(D.parent/'Grozovoi_V25'/'Grozovoi_V25.na')
old_aft=V.old_build['superstructures']
v24=json.loads((D.parent/'Grozovoi_V24'/'Build.json').read_text('utf8'))
markers={'FF0000','FFFF00','0000FF','00FF00','FF00FF'}
LOW=[(24.528,3.9075),(28.731,3.9075),(28.887,3.859),(29.03,3.78),(29.14,3.681),
     (30.27,1.893),(30.57,1.310),(30.7725,.669),(30.84,.004)]
HIGH=[(13.485,2.985),(14.8635,3.1065),(14.8635,4.107),(15.3315,4.5345),
      (17.181,4.5345),(17.649,4.107),(17.649,3.9075),(23.547,3.9075),
      (23.9295,3.8595),(24.2535,3.6435),(24.471,3.3195),(24.546,3.012)]
MID=np.array([[-4.506,-10.4355],[-7.302,-8.562],[-7.302,-4.914],[-4.506,-3.04],
              [-1.497,-4.44],[1.497,-4.44],[4.506,-3.04],[7.302,-4.914],
              [7.302,-8.562],[4.506,-10.4355],[1.497,-9.036],[-1.497,-9.036]])[::-1]

def plan(nodes):
    half=np.array([(x,z) for z,x in nodes])
    return np.r_[half,half[::-1]*[-1,1]]

def curve_offset(path,t):
    # Counterclockwise deck boundary. Outward normals are to the right.
    seg=np.roll(path,-1,axis=0)-path
    seg=seg/np.linalg.norm(seg,axis=1)[:,None]
    norm=np.c_[seg[:,1],-seg[:,0]]
    n0=np.roll(norm,1,axis=0)
    return path+t*(norm+n0)/(1+(norm*n0).sum(1))[:,None]

def locate(q,path,rim):
    e=np.roll(path,-1,axis=0)-path
    d=np.clip(np.sum((q-path)*e,axis=1)/np.sum(e*e,axis=1),0,1)
    near=path+d[:,None]*e
    k=int(np.argmin(np.linalg.norm(q-near,axis=1)))
    return near[k],rim[k]+d[k]*(rim[(k+1)%len(rim)]-rim[k]),float(np.linalg.norm(q-near[k]))

def wrap(s,ids,path,base,seat,thickness,skip=()):
    rim=curve_offset(path,thickness)
    results=[]
    for i in ids:
        if i in skip:continue
        v=R.geom(s.parts[i])[0].copy()
        _,_,aa,bb=R.thickness_axis(v)
        scores=[sum(locate(z,path,rim)[2] for z in v[side][:,[0,2]]) for side in (aa,bb)]
        oo,ii=(aa,bb) if scores[0]<=scores[1] else (bb,aa)
        for a,b in zip(oo,ii):
            old=v[a,[0,2]]
            foot,shell,d=locate(old,path,rim)
            if d>.045:
                # Roof-side returns are set by their own run, using its true thickness.
                foot=old
                shell=old+(old-v[b,[0,2]])
            v[a,[0,2]]=shell
            v[b,[0,2]]=foot
        v[abs(v[:,1]-seat)<.001,1]=base
        results.append(shape(s,i,v,'Wrap both the flooring and the outer substrate with the solid shield',PAINT))
    return results

def lower(s):
    low=list(range(11115,11124))
    # The first 1 mm construction remnant is combined with the adjoining long plate.
    erase(s,low,'Use one coherent lower deck outline with its side shield')
    floor=run(s,[*LOW[:-1],(30.83965,.0033)],7.83,7.88,'Lower gallery flooring with shared corner stations',INK)
    curved=[*range(10116,10130)]
    erase(s,curved,'Use the same corner stations for the lower gallery curve and the wall')
    xz=plan(LOW)
    outer=curve_offset(xz,.025)
    # Left/right legs use the exact plan vertices of the deck instead of separate fits.
    y=np.interp(np.array(LOW)[:,0],[24.528,28.731,28.887,29.03,29.14,30.27,30.57,30.7725,30.84],
                [8.985,8.985,8.8605,8.847,8.835,8.826,8.73,8.703,8.6805])
    ys=np.r_[y,y[::-1]]
    n=len(y)
    curve=[]
    xz[n-1:n,0]=0.
    xz[n:n+1,0]=0.
    outer[n-1:n+1]=outer[n-1:n+1].mean(0)
    for j in [k for k in range(1,2*n-2) if k!=n-1]:
        e=slice(j,j+2)
        lo=7.830
        o=np.c_[outer[e,0],np.full(2,lo),outer[e,1]]
        h=np.c_[outer[e,0],ys[e],outer[e,1]]
        a=np.c_[xz[e,0],np.full(2,lo),xz[e,1]]
        b=np.c_[xz[e,0],ys[e],xz[e,1]]
        curve.extend(V.panel(s,o,h,a,b,'Aligned curved gallery wall wrapped around the floor'))
    if not any(1 in ids for ids in s.groups.values()):
        s.groups[GROUP].append(1)
    surround=wrap(s,[10110,10111,10115,1],plan(LOW),7.83,7.88,.025)
    return {'floor':floor,'wall':[*curve,*surround]}

def middle(s):
    mid=oldmeta['middle']
    surround=wrap(s,range(10181,10199),MID,5.845,6.053,.05)
    for i,sign in ((10186,-1.),(10188,1.)):
        v=R.geom(s.parts[i])[0].copy()
        v[:,[0,2]]+=.0004*np.array([-.422*sign,.907])
        shape(s,i,v,'Mate the return panel to the platform within its contact tolerance')
    purple=mid['floor'][-1]
    s.remove(purple,'Leave the center block seated directly on the permanent structure')
    height(s,10167,6.053,6.003,'Seat the block directly on the platform without flooring underneath',PAINT)
    return {'floor':mid['floor'][:-1],'wall':surround,'solid_seat':10166}

def red_deck(s):
    s.remove(10075,'Restrict the flooring to only exposed forward deck surfaces')
    for i in (10076,10077):
        height(s,i,5.985,5.935,'Solid tower seats directly on the lower platform structure',PAINT)
    height(s,10072,5.93,5.935,'Continuous structural top below the exposed floors',PAINT)
    spans=[[(6.144,3.012),(15.321,3.012)],[(30.27,3.012),(38.337,3.012)]]
    return [i for span in spans for i in run(s,span,5.935,5.985,'50 mm flooring only outside the building block',INK)]

def wide_cells(s,spans,lo,hi,why,col):
    return [i for span in spans for i in run(s,span,lo,hi,why,col)]

def aft(s):
    a=oldmeta['aft']
    erase(s,[*a['structure'],*a['floor'],*old_aft['aft_upper_shell']],
          'Reconstruct the aft plate and screen from the non-convex OBJ section')
    erase(s,v24['aft_gussets'],
          'Remove the internal stays belonging to the previous mismatched curve')
    core=[i for i in old_aft['aft_deckhouse'] if i<13215]
    for i in core:
        height(s,i,5.732,5.8095 if i==core[0] else 5.9035,'Straight-sided deckhouse under the level roof',PAINT)
    rear=[(-38.979,.004),(-38.862,.885),(-38.52,1.71),(-37.977,2.418),(-37.119,3.012)]
    wing=[(-23.748,3.5685),(-23.4345,4.038),(-22.962,4.353),(-22.404,4.464),
          (-21.846,4.353),(-21.3735,4.038),(-21.06,3.5685)]
    nose=[(-21.06,2.961),(-19.9935,2.961),(-19.1505,2.3835),(-18.621,1.6905),
          (-18.279,.8745),(-18.1635,.004)]
    # The overhang is a constant-height plate, narrow along the entire parallel
    # stretch. The two independent rounded ears retain their two transverse steps.
    outline=[rear+[(-26.0685,3.012)],[(-26.0685,2.961),(-23.748,2.961)],wing,[*nose[:-1],(-18.1639,.0029)]]
    aft_z,front_z=-32.017,-29.332
    spans=[rear+[(aft_z,3.012)],[(front_z,3.012),(-26.0685,3.012)],*outline[1:]]
    floor=wide_cells(s,spans,5.9035,5.9535,'Inset 50 mm aft flooring laid in the exposed areas',INK)
    for sign in (-1,1):
        xs=sorted([sign*1.5045,sign*3.012])
        floor.append(planar_cell(s,[(x,aft_z) for x in xs],[(x,front_z) for x in xs],
                                  5.9035,5.9535,'Side strip stops at the aft deckhouse wall',INK))
    # At the rounded ends the flat steel underside cantilevers from the upright body.
    # Its inner edges on the developed side ears are closed by the solid wrapped walls.
    structure=wide_cells(s,[[rear[0],rear[2],rear[-1]]],5.8095,5.9035,
                         'Thin horizontal OBJ overhang below the aft deck edge',PAINT)
    ea=np.array([(2.961,-26.0685),(2.961,-23.748),
                *((x,z) for z,x in wing),(2.961,-21.06),
                *((x,z) for z,x in nose[1:])])
    eo=np.array([(3.012,-26.0685),(3.012,-23.7975),(3.5835,-23.7975),
                (4.074,-23.4705),(4.401,-22.9815),(4.515,-22.404),(4.401,-21.8265),
                (4.074,-21.3375),(3.5835,-21.0105),(3.012,-21.0105),(3.012,-19.971),
                (2.418,-19.1145),(1.71,-18.5715),(.885,-18.2295),(.004,-18.1125)])
    ins=np.r_[ea,ea[::-1]*[-1,1]]
    out=np.r_[eo,eo[::-1]*[-1,1]]
    low=np.array([5.9035]*2+[5.7345]*7+[5.9035]*6)
    low=np.r_[low,low[::-1]]
    screen=[]
    mid=len(ea)-1
    ins[mid:mid+2]=ins[mid:mid+2].mean(0)
    out[mid:mid+2]=out[mid:mid+2].mean(0)
    for k in [j for j in range(len(out)-1) if j!=mid]:
        e=slice(k,k+2)
        o=np.c_[out[e,0],low[e],out[e,1]]
        h=np.c_[out[e,0],np.full(2,7.0335),out[e,1]]
        i=np.c_[ins[e,0],low[e],ins[e,1]]
        j=np.c_[ins[e,0],np.full(2,7.0335),ins[e,1]]
        screen.extend(V.panel(s,o,h,i,j,'OBJ aft side panel wraps the platform and its rounded local returns'))
    height(s,a['cabin'][0],6.003,5.9035,'Rear building sits directly on structural deck and clears the floor cutout')
    old_hatch=v24['hatches']
    for i in old_hatch:
        lift(s,i,-.0495,'Re-seat the hatch on the restored OBJ deck height')
    p=s.parts[oldmeta['cylinders'][-1]]
    e=p.find('position')
    e.set('y',str(float(e.get('y'))-.0495))
    s.changed[oldmeta['cylinders'][-1]]='Re-seat the aft mast on its restored platform'
    return {'floor':floor,'structure':[*core,*structure],'wall':screen,'block':a['cabin'][0]}

def build():
    assert A.digest(BASE)==A.digest(LIVE)==SHA and A.digest(A.OBJ)==A.SOURCE_HASH
    S.INPUT=BASE;S.OUT=D;S.MODEL=OUT
    s=S.Ship()
    for i,p in s.parts.items():
        c=p.find('color')
        if c.get('hex').upper() in markers:
            c.set('hex',unmarked[i].find('color').get('hex'))
    report={}
    report['red_floor']=red_deck(s)
    report['low']=lower(s)
    report['high']={'floor':oldmeta['fore']['planks'],
                    'wall':wrap(s,range(10130,10153),plan(HIGH),10.44,10.5455,.025)}
    retained_ribs={13490,13491,13492,13499,13500,13507,13508,13519,13520}
    erase(s,[i for i in oldmeta['fore']['ribs'] if i not in retained_ribs],
          'Keep a spaced, symmetric set of wind deflector stiffeners within the part budget')
    report['middle']=middle(s)
    report['aft']=aft(s)
    print('count',len(s.parts),len(s.added),len(s.removed),{k:len(v) for k,v in report['aft'].items() if isinstance(v,list)})
    assert len(s.parts)<=2200,len(s.parts)
    s.finish()
    s.ship.set('description','Grozovoi V26 | OBJ aft overhang and externally wrapped platform floors')
    ET.ElementTree(s.root).write(OUT,encoding='utf-8',xml_declaration=True)
    report.update(input_sha256=SHA,output_sha256=A.digest(OUT),example_sha256=A.digest(REF),
                  parts=len(s.parts),added=s.added,removed=s.removed,changed=s.changed)
    (D/'Build.json').write_text(json.dumps(report,indent=2),encoding='utf8')
if __name__=='__main__':
    build()






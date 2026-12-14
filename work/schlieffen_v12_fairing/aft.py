import numpy as np

from apertures import transition
from bow import surface_deck
from edit import Edit as V10Edit, REFLECT, SHELL, ng
from fair_curves import hermite, pchip, rounded_rows
from hawse import JOINT, Tube, even_directions
from inspect_inputs import FLOOR, HAWSE, HULL, RIM, source
from loft import group_and_paint, perimeter, plate_inward
from session import V10_BUILD, V11_BUILD
from stern import Stern, TRANSITION

AFT=V10_BUILD["end_profiles"]["艉"]
ROOF_EDGE=-136.265


def tail_guides():
    old=np.asarray(AFT["guide_rings"],float)
    h=(ROOF_EDGE-old[-1,8,2])/(old[-1,9,2]-old[-1,8,2])
    output=[]
    for k,row in enumerate(old):
        root=row[8]*(1.-h)+row[9]*h
        tail=rounded_rows(root,row[8],row[-1,0],row[-1,2],2,-1.)
        if k==len(old)-1:
            span=root[2]-row[-1,2]
            d=(row[9,1]-row[8,1])/(row[8,2]-row[9,2])
            tail[:,1]=hermite(root[1],root[1]+d*span*.58,d,.018,(root[2]-tail[:,2])/span,span)
        leading=row[:9].copy()
        if k<len(old)-1:
            a,b=row[6],root
            length=a[0]-b[0]
            if length > .01:
                s0=(a[2]-row[5,2])/max(.013,row[5,0]-a[0])
                s1=(b[2]-row[8,2])/max(.013,row[8,0]-b[0])
                secant=(b[2]-a[2])/length
                s0=np.clip(s0,2.6*secant,.22*secant)
                s1=np.clip(s1,2.6*secant,.22*secant)
                t=(a[0]-leading[7:9,0])/length
                leading[7:9,2]=hermite(a[2],b[2],s0,s1,t,length)
        output.append(np.r_[leading,tail])
    return np.asarray(output)


def coupe(low,top,j):
    return np.array([low[j],low[j]*REFLECT,top[j]*REFLECT,top[j]])


def match_stern(edit):
    old=np.asarray(AFT["guide_rings"],float)
    bars=np.asarray(AFT["course_y_m"])
    new=tail_guides()
    originals=[int(i) for i,(g,r) in V10_BUILD["new"].items() if r=="艉水下与装甲带"]
    assert len(originals)==(len(bars)-1)*(old.shape[1]-1)
    ids=np.asarray(originals).reshape((len(bars)-1,old.shape[1]-1))
    edit.remove(ids[:,6:].ravel().tolist(),"艉水线与艉柱共截面")
    for k in range(len(bars)-1):
        lower,upper=new[k:k+2]
        group,paint=group_and_paint(bars[k])
        for j in range(6,len(lower)-1):
            edit.slab(group,coupe(lower,upper,j),coupe(lower,upper,j+1),paint,role="艉水线长顺段")
    # Preserve the established roof and shoulder boundary while replacing
    # long black-marked strakes with shorter, tangent-matched spans.
    name_set={"艉部装甲肩过渡","艉竖向外板","艉锚口上下长板"}
    replace=[int(i) for i,(g,r) in V10_BUILD["new"].items() if r in name_set]
    edit.remove(replace,"黑绿标艉部实板顺接")
    legacy=V10Edit()
    legacy.end_selection()
    baseline=Stern(legacy,source()).transition
    zs=baseline[0,:,2]
    halves=np.sort(np.r_[zs,(zs[:-1]+zs[1:])*.5])[::-1]
    sections=[]
    for k,course in enumerate(baseline):
        data=course[::-1]
        ys=np.interp(halves,data[:,2],data[:,1])
        if k in (0,len(baseline)-1):
            xs=np.interp(halves,data[:,2],data[:,0])
        else:
            xs=pchip(data[:,2],data[:,0],halves)
        sections.append(np.c_[xs,ys,halves])
    for k,(a,b) in enumerate(zip(sections,sections[1:])):
        if k==3:  # shared shelf where the upper side joins the straight counter
            continue
        for j in range(len(a)-1):
            edit.slab(HULL,coupe(a,b,j),coupe(a,b,j+1),SHELL,role="黑标过渡全宽长板")
    low,top=new[-2:]
    bottom_height,top_height=1.777,3.15
    t=(bottom_height-low[:,1])/(top[:,1]-low[:,1])
    at_low=low[:,0]+t*(top[:,0]-low[:,0])
    anchor_start=np.flatnonzero(at_low>.575)[-1]
    for j in range(TRANSITION,anchor_start):
        for side in (1.,-1.):
            q=np.array([low[j],low[j+1],top[j+1],top[j]])*[side,1.,1.]
            edit.slab(HULL,q,plate_inward(q,side,.16),SHELL,role="艉部同切向竖板")
    a=np.r_[low[anchor_start:]*REFLECT,low[anchor_start:][::-1]]
    b=np.r_[top[anchor_start:]*REFLECT,top[anchor_start:][::-1]]
    p,q=[a+((y-a[:,1])/(b[:,1]-a[:,1]))[:,None]*(b-a) for y in (bottom_height,top_height)]
    for l,u in ((a,p),(q,b)):
        for j in range(len(l)-1):
            x=np.array([l[j],l[j+1],u[j+1],u[j]])
            edit.slab(HULL,x,x+[0.,0.,.13],SHELL,role="艉柱竖向整板")
    end=next(x for x in V11_BUILD["openings"] if x["name"]=="艉中线")
    ring_id=end["exterior"]
    e=edit.parts[ring_id]
    read=lambda tag:np.array([float(e.find(tag).get(k)) for k in "xyz"])
    ring=Tube(read("position"),ng.rotation(e.find("rotation")),read("scale")[[0,2]]*.5,(-.5,.5))
    outer=perimeter(np.array([p,q]))
    dirs=even_directions(outer,ring.center,ring.frame,ring.radii)
    height=float(np.mean((np.asarray(end["joints"][-2][1])-ring.center)@ring.frame[:,1]))
    seat=ring.points(dirs,JOINT,height)
    decks=[]
    for group in (RIM,FLOOR):
        for i in edit.groups[group]:
            v=edit.meshes[i][0]
            if v[:,2].max()<=ROOF_EDGE+.00015 and v[:,1].max()>5.45:
                decks.append(i)
    edit.remove(decks,"艉端末端上翘光顺")
    old_collar=[int(i) for i,(g,r) in V11_BUILD["new"].items() if r=="艉中线整圈承托槽底"]
    edit.remove(old_collar,"绿标锚口与竖板顺接")
    transition(edit,outer,seat,lambda w:w+[0.,0.,.105],SHELL,"艉环口齐面整板",armor=0)
    roof=new[-1,9:].copy()
    roof[:,1]+=.11
    surface_deck(edit,roof[::-1],True,"艉")
    edit.plan["stern"]={"sheer_roof":roof.tolist(),"aft_root":ROOF_EDGE,
                       "old_vertical_stations":old.shape[1],"new_vertical_stations":new.shape[1],
                       "black_z_m":halves.tolist(),"joint":[ring_id,seat.tolist()],"guide":new.tolist()}
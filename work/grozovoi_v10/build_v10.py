from pathlib import Path
from collections import Counter
import sys, copy, json

import numpy as np

D=Path(__file__).resolve().parent
P=D.parents[1]
sys.path[:0]=[str(D.parent/'grozovoi_v9'),str(D.parent/'grozovoi_v8')]
import refit as R
import build_v8 as V8
import build_v9 as V9
from validate_v8 import read, canonical, exterior
from validate_v9 import seam
from meshops import compact, simplify, pair_faces, jacobian_min, merge_straight_strips

B=R.B
N=R.N
ET=R.ET
T=R.T
INPUT=D/'User_V9.na'
OUT=P/'outputs'/'Grozovoi_V10'
MODEL=OUT/'Grozovoi_V10.na'
FWD=53.
AFT=-55.5
FWD_SOURCE=55.47
AFT_SOURCE=-57.28

def fmt(v):
    return format(float(np.float32(v)),'.9g') if abs(v)>1.e-10 else '0'

def rows_at(z,side):
    s,idx=B.cut(T,z)
    pts=np.unique(s.reshape(-1,3).round(8),axis=0)
    pos=pts[pts[:,0]>=-1.e-7]
    outer_x=pos[:,0].max()
    crown=pos[abs(pos[:,0]-outer_x)<.000015,1].max()
    low=pos[:,1].min()
    yy=np.unique(np.r_[low,pos[(pos[:,1]<=crown+1e-7),1],crown])
    hull=[]
    for y in yy:
        values=B.cross_values(s,1,y,0)
        if len(values):hull.append([max(values),y,z])
    hull=prune(np.array(hull))
    if abs(hull[-1,0]-outer_x)>1.e-5:
        hull=np.r_[hull,[[outer_x,crown,z]]]
    decks=[deck_row_at(s*[sign,1,1],z) for sign in (1,-1)]
    return hull,decks

def deck_row_at(s,z):
    pos=np.unique(s.reshape(-1,3).round(8),axis=0)
    pos=pos[pos[:,0]>=-1.e-7]
    outer_x=pos[:,0].max()
    crown=pos[abs(pos[:,0]-outer_x)<.000015,1].max()
    xx=np.unique(np.r_[0.,pos[(pos[:,1]>=crown-.38)&(pos[:,0]<outer_x-1.e-6),0],outer_x])
    deck=[]
    for x0,x1 in zip(xx,xx[1:]):
        x=(x0+x1)/2
        a=s[:,0];b=s[:,1]
        d=b-a
        ok=np.flatnonzero((np.minimum(a[:,0],b[:,0])<x)&(np.maximum(a[:,0],b[:,0])>x)&(abs(d[:,0])>1e-9))
        pick=ok[np.argmax(a[ok,1]+(x-a[ok,0])/d[ok,0]*d[ok,1])]
        for xx in (x0,x1):
            yy=a[pick,1]+(xx-a[pick,0])/d[pick,0]*d[pick,1]
            if not deck or np.linalg.norm(np.array([xx,yy,z])-deck[-1])>5e-7:
                deck.append([xx,yy,z])
    return prune(np.array(deck))

def prune(row,tol=.000012):
    q=[row[0]]
    for i,c in enumerate(row[1:-1],1):
        a,b=q[-1],row[i+1]
        d=b-a
        if np.linalg.norm(c-a)<8.e-7:
            continue
        l=np.linalg.norm(d)
        if l>1.e-10 and ((c-a)@d)>=0 and ((c-b)@d)<=0 and np.linalg.norm(np.cross(d,c-a))/l<tol:
            continue
        q.append(c)
    q.append(row[-1])
    return np.array(q)

def retained_sections(s):
    rs=json.loads((D.parent/'grozovoi_v9'/'build_v9.json').read_text('utf-8'))['details']['stern_run_rows']
    report={1:(FWD,R.SAVED['side18']),-1:(AFT,np.asarray(next(r for r in rs if r[0][2]==AFT)))}
    out={}
    for sg,(z,h) in report.items():
        q=[]
        for i in s.groups['Deck']:
            v=R.actual(s.parts[i])[0]
            q.extend(v[np.abs(v[:,2]-z)<.000008])
        pts=np.unique(np.array(q).round(8),axis=0)
        pts=pts[pts[:,0]>.1]
        widths=np.unique(pts[:,0].round(5))
        roof=[]
        for x in widths:
            ok=np.abs(pts[:,0]-x)<.000006
            p=pts[ok][np.argmax(pts[ok,1])]
            if p[1]>h[-1,1]+.025: roof.append(p)
        roof=np.array(roof)
        roof=np.r_[[[0.,roof[0,1],z]],roof]
        out[sg]=(h,roof)
    return out

def section_fractions(row):
    d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(row,axis=0),axis=1))]
    return d/d[-1]

def match_rows(a,b):
    ka,kb=section_fractions(a),section_fractions(b)
    f=np.unique(np.r_[ka,kb].round(10))
    f=f[np.r_[True,np.diff(f)>1.e-7]]
    return tuple(np.array([np.interp(f,k,row[:,j]) for j in range(3)]).T for k,row in [(ka,a),(kb,b)])

def world_solid(s,points,color,group,reason,keep_physics=True):
    v=np.asarray(points)
    # Reuse native ordering and verify generated chunks in their serialized coordinate frame.
    i=s.solid(v,group,reason,color,ignore=not keep_physics)
    return i

def section_part(s,a,b,group):
    def end(top,bottom):
        return np.array([top,top*[-1,1,1],bottom,bottom*[-1,1,1]])
    for j in range(len(a)-1):
        q=np.r_[end(b[j+1],b[j]),end(a[j+1],a[j])]
        try:
            world_solid(s,q,R.HULL,group,'Closed 701 bridge band sharing the cut sections')
        except ValueError:
            for sign in (-1,1):
                polygon=np.array([a[j],b[j],b[j+1],a[j+1]])*[sign,1,1]
                inset=np.minimum(abs(polygon[:,0])*.70,.095)
                inside=polygon.copy();inside[:,0]-=sign*inset
                emit_plate(s,polygon,inside,group,R.HULL,'Bridge at the curved shoulder')
    base=np.array([a[0]*[-1,1,1],a[0],b[0],b[0]*[-1,1,1]])
    emit_plate(s,base,base+[0,.116,0],group,R.HULL,'Closed bridge keel strip')

def attach_deck(s,a,b,h0,h1,side):
    aa,bb=match_rows(a,b)
    rear,front=np.array([aa,bb])*[side,1,1]
    for j in range(len(rear)-1):
        q=np.array([rear[j],front[j],front[j+1],rear[j+1]])
        inner=q.copy()
        for k,vert in enumerate(inner):
            ref=h0 if k in (0,3) else h1
            inner[k,0]=np.sign(vert[0])*min(abs(vert[0]),abs(ref[0]))
            inner[k,1]-=.106
            if abs(vert[0])>=abs(ref[0])-.003:
                # At the source end the deck and shell touch on their top edge.
                inner[k,1]=min(inner[k,1],ref[1])
        if (abs(q[1,0]-q[2,0])<1e-6 and abs(q[1,1]-q[2,1])>.002):
            sg=np.sign(q[1,0])
            inner[1:3]=q[1:3]+[sg*.009,-.001,0]
        try:
            emit_plate(s,q,inner,'Deck',R.DECK,'Deck camber continued through the exact end section')
        except ValueError:
            for ix in ([0,1,3],[3,1,2]):
                tri=q[ix]
                n=B.unit(B.normal(tri))
                trisign=np.sign(tri[:,0].mean())
                d=np.array([trisign*.007,-.035,0]) if abs(n[1])<.8 else np.array([0,-.034,0])
                emit_plate(s,tri,tri+d,'Deck',R.DECK,'Closed deck camber and rail transition')

def bridge(s,own,src,sg):
    hr,dr=own
    ht,dt=src
    h0,h1=match_rows(hr,ht)
    if sg<0:
        h0,h1=h1,h0
    section_part(s,h0,h1,'Bow Hull' if sg>0 else 'Stern Hull')
    for side,deck in zip((1,-1),dt):
        attach_deck(s,dr,deck,hr[-1],ht[-1],side)
    return hr,dr,ht,dt[0],dt[1]*[-1,1,1]

def emit_plate(s,q,i,g,c,reason):
    q=np.asarray(q);i=np.asarray(i)
    if len(q)==3:
        a,b,d=q;u,v,w=i
        axis=B.unit(d-a)
        move=B.unit(((a+d)/2-b)-(((a+d)/2-b)@axis)*axis)
        eps=min(.000006,np.linalg.norm(np.cross(b-a,d-a))/max(.006,12*np.linalg.norm(d-a)))
        if eps<=1e-9:raise ValueError(('Collapsed triangle',q))
        v0=np.array([a,b,(a+d)/2+eps*move,d,u,v,(u+w)/2+eps*move,w])
    else:
        v0=np.r_[q[[0,1,3,2]],i[[0,1,3,2]]]
    return world_solid(s,v0,c,g,reason)

def source_region(s,limit,sg):
    p,f=B.polygon_mesh(T,[(2,limit,sg)])
    y,z=p[:,1],p[:,2]
    labels=B.label_hull(p,f)
    n=B.unit(B.normal(p[f]))
    center=p[f].mean(1)
    # Deck consists of the upward plating, with the vertical bevels at both kinds
    # of hawse opening kept in the hull finish.
    labs=np.where(labels=='甲板','Deck','Bow Hull' if sg>0 else 'Stern Hull').astype('<U18')
    if sg>0:
        pocket=(center[:,2]>58.87)&(center[:,2]<63.05)&(center[:,1]>2.75)&(center[:,1]<5.40)&(abs(center[:,0])>.66)&(n[:,1]<.70)
        labs[pocket]='Anchor Recesses'
    locked=np.abs(z-limit)<1.e-7
    if sg>0:
        locked|=((z>58.65)&(z<63.24)&(y>2.65))|(z>67.75)
        bound=np.array([[58.3,5.12],[62.70,5.49],[65.15,5.66],[68.40,5.86]])
        locked|=(y>np.interp(z,bound[:,0],bound[:,1])) & (abs(p[:,0])>.99)
    else:
        # Hold the counter mouth and modeled shaft bracket contours.
        locked|=((z<-65.34)&(abs(p[:,0])<.85))|((z<-59.35)&(z>-62.2)&(y<-1.75)&(abs(p[:,0])>3.30))
        locked|=z<-66.9
    initial=len(f)
    f,labs=simplify(p,f,labs,locked,.030 if sg>0 else .038,0,18)
    panels=merge_straight_strips(p,pair_faces(p,f,labs),.00024)
    probes=[]
    region=T[np.min(T[:,:,2],axis=1)<limit+.01] if sg<0 else T[np.max(T[:,:,2],axis=1)>limit-.01]
    roof=region[(region[:,:,1].max(1)>3.36)][:,:,[1,0,2]]
    def constrained_inside(pts,inside,near_rim):
        if near_rim:
            ytop=exterior(inside[:,[0,2]],roof,1.)
            valid=np.isfinite(ytop)
            inside[valid,1]=np.minimum(inside[valid,1],ytop[valid]-.001)
        return inside
    for indices,g,contributors in panels:
        q=p[indices]
        if len(q)==4:q=q[[0,1,3,2]]
        n=B.normal(q[:3])
        if len(q)==4:n+=B.normal(q[[0,2,3]])
        n=B.unit(n)
        # Within a thin gunwale the thickness has to be smaller than the source
        # strip width. Correct local inward facets without widening the sheer.
        coord=q.mean(0)
        near_rim=(coord[1]>np.interp(coord[2],[55.4,58.2,65,68.4],[4.91,5.13,5.68,5.86])
                  if sg>0 else coord[1]>3.40)
        thickness=.065 if not near_rim else .012
        offset=-n*thickness
        if g=='Deck' and abs(n[1])>.67:
            offset=np.array([0,-.063,0])
        inside=q+offset
        for k,o in enumerate(q):
            if (inside[k,2]-limit)*sg<0:inside[k,2]=limit
            if near_rim and abs(o[0])>.25 and abs(inside[k,0])>abs(o[0])+.002:
                # The inner return meets the outward skin. Give it 8 mm backing
                # on the original side of the deck edge.
                inside[k,0]=o[0]+np.sign(o[0])*.004
        inside=constrained_inside(q,inside,near_rim)
        color=R.DECK if g=='Deck' else R.HULL
        try:
            emit_plate(s,q,inside,g,color,'OBJ surface with inward solid backing')
        except ValueError:
            for j in contributors:
                tri=p[f[j]]
                normal=B.unit(B.normal(tri))
                d=-.036*normal if not near_rim else -.008*normal
                off=constrained_inside(tri,tri+d,near_rim)
                off[:,2]=np.maximum(off[:,2],limit) if sg>0 else np.minimum(off[:,2],limit)
                try:
                    emit_plate(s,tri,off,g,color,'Closed source transition with exact exterior triangle')
                except ValueError:
                    emit_plate(s,tri,tri-.019*normal,g,color,'Closed source transition, inward continuation')
    return dict(source_triangles=initial,retessellated_triangles=len(f),panels=len(panels))

def anchors(s):
    prior=ET.parse(P/'outputs'/'Grozovoi_V8'/'Grozovoi_V8.na').find('ship')
    pp={int(p.get('instanceId')):p for p in prior.findall('part')}
    for i in R.group_ids(prior)['Bow Anchors']:
        q=copy.deepcopy(pp[i])
        s.place(q,'Bow Anchors','Set fitted native anchor fittings into both rebuilt bow recesses')

def groups(s):
    # The player's save omits empty groups. Recreate only the three groups used
    # by the new bow and anchor construction.
    pg=s.ship.find('partGroups')
    for name,hotkey in [('Bow Hull','4'),('Anchor Recesses','5'),('Bow Anchors','8')]:
        s.groups[name]=[]
        ET.SubElement(pg,'group',name=name,hotkey=hotkey,primary='0',ids='')

def baseline():
    R.INPUT=INPUT;R.OUT=OUT;R.MODEL=MODEL
    s=R.Ship()
    groups(s)
    s.next=max(s.next,5000)
    return s

def go():
    s=baseline()
    assert len(s.parts)==517 and max(s.parts)<5000
    own=retained_sections(s)
    data={}
    for sign,zz in [(1,FWD_SOURCE),(-1,AFT_SOURCE)]:
        src=rows_at(zz,sign)
        data[str(sign)]=[p.tolist() for p in bridge(s,own[sign],src,sign)]
        info=source_region(s,zz,sign)
        print(sign,info,len(s.parts),flush=True)
    anchors(s)
    s.finish()
    root=ET.parse(MODEL)
    root.find('ship').set('description','Grozovoi V10 | Bow and stern rebuilt from the original OBJ on the cut-back V9 hull')
    root.write(MODEL,encoding='utf-8',xml_declaration=True)
    (D/'Build.json').write_text(json.dumps({'input_sha256':R.digest(INPUT),'output_sha256':R.digest(MODEL),
               'join_rows':data,'components':{g:len(v) for g,v in s.groups.items()}},indent=2),encoding='utf8')
    print(MODEL,len(s.parts),flush=True)

if __name__=='__main__':
    go()


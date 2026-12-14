import numpy as np

from survey_rebuild import components
from sections import cut, crossings
from rebuild import ordered_cube, unit
from build_v7 import UPPER, quality


BODY='676F73';CAP='767D7F';GLASS='394851';STACK='60686B';DARK='39464B'


def station_outline(mesh,y,profile):
    region=cut(mesh,1,y)
    if not len(region):
        raise ValueError('Empty superstructure section')
    xz=region.reshape(-1,3)[:,[0,2]]
    low,high=np.quantile(xz[:,1],[.032,.967]);zz=low+(high-low)*profile
    hits=crossings(region,2,zz,0)
    width=np.array([max(abs(x),default=.12) for x in hits])
    return np.c_[np.maximum(width,.12),zz]


def tiered_house(model,name,mesh,stations,colors=None):
    # Lock consecutive deckhouse sections to the same broad panel footprint.
    # Actual OBJ cuts drive both the centreline rake and shape of each tier.
    profile=np.array([.015,.125,.37,.69,.90,.983]);rows=[];spans=[]
    for y,probe,scale in stations:
        r=station_outline(mesh,probe,profile);width=r[:,0]*scale
        center=r[:,1].mean();z=center+(r[:,1]-center)*min(1.06,scale**.26)
        if len(rows):
            # Tiny source breaks from railings and door edges stay out of a
            # whole deckhouse cross-section.
            prior=spans[-1]
            ratio=np.clip(width/np.maximum(.1,prior[:,0]),.58,1.55)
            width=np.maximum(.16,prior[:,0]*ratio)
        spans.append(np.c_[width,z]);rows.append(np.array([[[-w,y,q],[w,y,q]] for w,q in zip(width,z)]))
    ids=[]
    for tier,(a,b) in enumerate(zip(rows,rows[1:])):
        color=colors[tier] if colors else BODY
        for j in range(len(a)-1):
            v=ordered_cube([a[j+1],b[j+1],a[j],b[j]])
            if not quality(v.round(5)):
                raise ValueError(('invalid deckhouse panel',name,tier,j))
            ids.append(model.add('Upper',UPPER,v,color).get('instanceId'))
    return dict(source=name,parts=ids,sections=[float(r[0,0,1]) for r in rows])


def chimney(model,mesh,base_y,name):
    p=mesh.reshape(-1,3);lo=p.min(0);hi=p.max(0);center=(lo+hi)*.5
    rx=(hi[0]-lo[0])*.50;rz=(hi[2]-lo[2])*.50
    ytop=hi[1];theta=np.arange(12)*2*np.pi/12
    shape=np.c_[np.cos(theta),np.sin(theta)]
    rings=[];inner=[]
    for y,w,shift in ((base_y,1.034,.18),(base_y+2.6,1.015,.09),(ytop-.34,.983,-.04),(ytop,.952,-.07)):
        on=shape*[rx*w,rz*w]+[center[0],center[2]+shift]
        inside=shape*[rx*w-.145,rz*w-.145]+[center[0],center[2]+shift]
        rings.append(np.c_[on[:,0],np.full(len(on),y),on[:,1]])
        inner.append(np.c_[inside[:,0],np.full(len(inside),y),inside[:,1]])
    ids=[]
    for k in range(len(rings)-1):
        low,high=rings[k],rings[k+1];a,b=inner[k],inner[k+1]
        for j,i in enumerate(np.roll(np.arange(len(theta)),-1)):
            q=[low[j],low[i],a[j],a[i],high[j],high[i],b[j],b[i]]
            v=ordered_cube(q)
            ids.append(model.add('Upper',UPPER,v,CAP if k==2 else STACK).get('instanceId'))
    # A dark floor deep inside the casing leaves the top visually open.
    for o,i in enumerate(range(0,len(theta),2)):
        j=(i+1)%len(theta);k=(i+2)%len(theta)
        ring=inner[0];c=ring.mean(0)
        ids.append(model.plate('Upper',UPPER,[c,ring[i],ring[j],ring[k]],[0.,-.12,0.],DARK))
    return dict(source=name,parts=ids,top=float(ytop))


def casing(model,name,sections,color=BODY):
    # Four chamfered corners preserve the long straight walls. Successive
    # rectangular courses share x, y and z corner coordinates.
    rows=[];ids=[]
    for y,w,za,zb,shoulder in sections:
        fac=np.array([(w*.70,za),(w,za+shoulder),(w,zb-shoulder),(w*.70,zb)])
        rows.append(np.array([[[-x,y,z],[x,y,z]] for x,z in fac]))
    for a,b in zip(rows,rows[1:]):
        for j in range(3):
            v=ordered_cube([a[j+1],b[j+1],a[j],b[j]])
            ids.append(model.add('Upper',UPPER,v,color).get('instanceId'))
    return dict(source=name,parts=ids)


def fittings(model,verts,objects):
    records=[]
    candidates={}
    for (name,mat),ids in objects.items():
        if name.startswith(('gm065_','gm952_')):
            candidates.setdefault(name,[]).append(verts[ids].reshape(-1,3))
    homes={'gm065_9_0','gm065_12_0','gm065_13_0','gm065_14_0','gm952_16_0','gm952_17_0','gm952_18_0'}
    for name,ps in candidates.items():
        p=np.concatenate(ps);lo=p.min(0);hi=p.max(0);c=(lo+hi)*.5
        if name not in homes and not(-128.2<c[2]<-107. and 5.30<lo[1]<5.93 and max(hi-lo)<2.3):
            continue
        c[1]=float(np.interp(c[2],[111.,121.5,135.,141.],[7.99,8.16885,8.75,9.12])) if c[2]>0 else 5.515
        w=max(.13,min(.48,(hi[0]-lo[0])*.44));l=max(.17,min(.80,(hi[2]-lo[2])*.42))
        x,y,z=c; p0=[[x-w,y-.012,z-l],[x+w,y-.012,z-l],[x+w,y-.012,z+l],[x-w,y-.012,z+l]]
        body=model.plate('Upper',UPPER,p0,[0.,.116,0.],BODY)
        stems=[]
        for off in (-l*.51,l*.51) if l>w*1.17 else (0.,):
            start=c+[0.,.102,off];end=start+[0.,min(.51,max(.25,hi[1]-lo[1]-.10)),0.]
            r=min(.20,w*.52)
            stems.append(model.stock_round('Upper',UPPER,start,end,r,r,DARK))
        records.append(dict(source=name,parts=[body,*stems]))
    return records


def upper_deck(model,verts,objects,components_primary):
    v=components_primary['midfront_255_0']
    f=components(next(verts[idx] for (name,_),idx in objects.items() if name.endswith('midfront_255_1')))
    a=components(next(verts[idx] for (name,_),idx in objects.items() if name.endswith('midback_60_1')))
    parts=[]
    parts.append(tiered_house(model,'Bridge foundation',v[2],
        [(7.985,8.34,1.),(9.69,9.42,1.),(11.92,11.59,.97),(14.12,13.91,.93),(15.225,15.09,.89)]))
    parts.append(casing(model,'Bridge tower, source 255-0',[ (15.189,4.98,21.31,33.031,1.10),
          (18.61,4.92,21.21,32.42,1.01),(21.72,4.68,21.13,31.39,1.00),
          (24.85,4.43,20.61,30.59,1.0),(27.66,4.75,21.24,29.92,.87)]))
    parts.append(tiered_house(model,'Bridge navigation roof',v[3],
        [(27.59,27.76,.98),(28.40,28.49,1.0),(29.45,29.39,1.),(30.10,30.02,.98)],(BODY,GLASS,CAP)))
    parts.append(casing(model,'Forward funnel deckhouse, source 255-1',[(7.968,8.33,6.52,20.54,1.52),
          (9.86,8.25,6.61,20.59,1.45),(11.88,5.56,7.02,20.15,1.16),
          (14.02,4.52,7.03,19.19,1.08),(16.55,4.24,7.02,18.63,1.0)]))
    parts.append(tiered_house(model,'After funnel base',a[4],
        [(7.965,8.30,1.),(10.48,10.55,1.),(12.48,12.24,.97),(14.08,13.82,.94)]))
    parts.append(tiered_house(model,'Quarterdeck house',a[5],
        [(5.524,5.80,1.),(6.76,6.71,1.),(8.62,8.47,.93)]))
    parts.append(casing(model,'After uptake casing, source 60-1',[(7.948,7.07,-16.08,3.78,1.5),
          (9.81,7.14,-15.93,3.75,1.43),(12.14,5.64,-15.49,.39,1.33),
          (14.08,3.68,-15.21,-3.42,1.06)]))
    # Both larger casings begin on their own solid uptake support. Keep the
    # upper opening and the distinctive oval deck plan of each source stack.
    for name,geo,floor in (('Forward stack',f[5],16.57),('After stack',a[6],14.05)):
        v=geo.reshape(-1,3);lo=v.min(0);hi=v.max(0);x=hi[0]*1.14
        z0,z1=lo[2]-.18,hi[2]+.18
        base=[[-x,floor,z0],[x,floor,z0],[x,floor,z1],[-x,floor,z1]]
        pad=model.plate('Upper',UPPER,base,[0.,max(.29,18.09-floor),0.],BODY)
        stack=chimney(model,geo,18.08,name);stack['parts'].insert(0,pad);parts.append(stack)
    parts.extend(fittings(model,verts,objects))
    model.details['upper']=parts

import json

from survey_v37 import V36, native, np, points, world, xml_xyz
from build_v35 import DECK, UPPER, STEEL, basis, yaw
from layout import normals, unit


LIGHT='88918E'
TRIM='657176'
DARK='434D51'


def wall_anchor(b, target, hosts, hint=None):
    target=np.asarray(target,float)
    best=None
    for key in hosts:
        tris=b.mesh[key]
        for tri,nr in zip(tris,normals(tris)):
            n=unit(nr)
            if abs(n[1])>.74 or (hint is not None and n@hint<.48):
                continue
            offset=float((target-tri[0])@n);q=target-n*offset
            aa,cc,dd=tri
            v=[cc-aa,dd-aa]
            a=np.linalg.lstsq(np.array(v).T,q-aa,rcond=None)[0]
            if min(a)<-1e-5 or sum(a)>1+1e-5:
                continue
            loss=abs(offset) + (.025*(1-n@hint) if hint is not None else 0)
            if best is None or loss<best[0]:
                best=(loss,q,n,key,tri)
    if best is None:
        raise ValueError(f'No seating triangle for {target.tolist()} in {hosts}')
    return best[1:]


def panel(b,code,label,target,span,hosts,hint,color=TRIM,source=None,flat=False,depth_bias=0):
    face,n,host,_=wall_anchor(b,target,hosts,np.asarray(hint))
    width,height,depth=span
    frame=basis(n);local_size=[width,height,depth]
    if flat:
        frame=frame[:,[0,2,1]]*[1,1,-1]
        local_size=[width,depth,height]
    outer=face+n*(depth*.5-.009+depth_bias)
    i=b.fit(code,label,outer,local_size,frame,color=color,source=source)
    b.details['wall_mounts'].append(dict(id=i,host=host,point=face.tolist(),normal=n.tolist(),recess=.009-depth_bias))
    return i


def doors(b):
    moved=[]
    for i,p in b.old.items():
        code=int(p.get('id'))
        if code not in (1651,1652,1653,1654,1655,1656,1657):
            continue
        scale=xml_xyz(p.find('scale'))
        points_local=b.local[code]
        local_center=(b.lo[code]+b.hi[code])*.5
        model_center=world(p,local_center); side=int(np.sign(model_center[0]));hint=np.array([side,0.,0.])
        if i in (2640,2669):
            model_center[2]=14.63
            model_center[1]=22.097+.71
            scale[1]=1.42/(b.hi[code][1]-b.lo[code][1])
            hosts=(1490,)
        elif i in (2639,2668):
            hosts=(1466,1469)
        elif i in (2638,2667):
            hosts=(1490,1491)
        elif i in (2641,2670):
            hosts=(1482,1484)
        else:
            hosts=tuple(range(1474,1482))
        q,n,host,_=wall_anchor(b,model_center,hosts,hint)
        frame=basis(n)
        origin=q-frame@(np.array([local_center[0],local_center[1],b.lo[code][2]])*scale)-n*.009
        old_pos=xml_xyz(p.find('position')); old_frame=native.rotation(p.find('rotation'))
        # Leave the user's correctly seated doors exactly as saved.
        if np.linalg.norm(old_pos-origin)>.001 or n@old_frame[:,2]<.99999:
            b.transform(i,origin,frame,scale,'Align stock watertight door to actual wall plane')
        moved.append(dict(id=i,host=host,point=q.tolist(),normal=n.tolist(),local_back_z=float(b.lo[code][2])))
    b.details['doors']=moved


def bridge_belt(b):
    # The OBJ has a continuous ridge between an outward lower face and an
    # inward upper bevel. The opaque window texture follows the lower face.
    source_faces=[851,852,855,856,858,859,860,861,866,867,870,871]
    vertices=np.unique(b.tris[source_faces].reshape(-1,3),axis=0)
    start=15.16
    lower=np.array([22.101772,20.9595,23.299066,23.6344])
    ridge=vertices[abs(vertices[:,1]-22.98254)<1e-6]
    ridge=ridge[(ridge[:,0]>1)&(ridge[:,2]>15.8)];ridge=ridge[np.argsort(ridge[:,2])]
    original=np.array([[4.528,start],[4.528,15.895],[4.548,17.313],[2.567,19.294]])
    wide=np.vstack([original[0],ridge[:,[0,2]]]);assert wide.shape==original.shape

    def solid(bottom,top,j):
        a,c=bottom[j:j+2];d,e=top[j:j+2]
        return np.array([[e[0],e[1],e[2]],[-e[0],e[1],e[2]],[c[0],c[1],c[2]],[-c[0],c[1],c[2]],
                         [d[0],d[1],d[2]],[-d[0],d[1],d[2]],[a[0],a[1],a[2]],[-a[0],a[1],a[2]]])

    profiles=[np.insert(original,1,lower[1],axis=1),np.insert(original,1,lower[0],axis=1),
              np.insert(wide,1,22.98254,axis=1),np.insert(original,1,lower[2],axis=1),
              np.insert(original,1,lower[3],axis=1)]
    aft=native.mesh(b.old[1490])[0];aft[:4,2]=start
    b.world_hull(1490,aft,'Terminate the flat pilot-house wall at the glazing belt transition')
    shell=[]
    for row,(lo,hi) in enumerate(zip(profiles,profiles[1:])):
        slab=[]
        for j in range(3):
            v=solid(lo,hi,j)
            if row==0 and j:
                i=1490+j
                b.world_hull(i,v,'Join the existing pilothouse base to the sloped window belt')
            else:
                i=b.next;b.next+=1
                color='909896' if row==2 else STEEL
                b.parts[i]=native.make_vertex_hull(i,v,color=color,armor=5,decimals=7)
                b.added[i]=dict(code=701,label='Faceted original bridge glazing belt',group=UPPER,source=[2,source_faces])
                vv,ff=native.mesh(b.parts[i]);b.mesh[i]=vv[ff]
            slab.append(i)
        shell.append(slab)
    b.evidence['bridge_belt']=dict(shell=shell,profiles=[r.tolist() for r in profiles],obj_faces=source_faces)
    return shell[1]


def bridge(b):
    for side,block in [(-1,1496),(1,1500)]:
        v=native.mesh(b.old[block])[0]
        top=v[[0,1,4,5]]; y=float(top[0,1]); zs=np.unique(top[:,2]);
        widths=[float(abs(top[abs(top[:,2]-z)<.0001,0]).max()) for z in zs]
        za,zc=zs;xa,xc=widths
        p=[side*(xa-.085),y+.295,za+.058]; q=[side*(xc-.085),y+.295,zc-.056]
        b.beam(5,'Bridge wing outer parapet',p,q,.149,.64,color=STEEL,source=[2,'bridge-wing photo'])
        # Close forward face to the adjacent pilot house and preserve the stair
        # landing in the after opening.
        b.beam(5,'Bridge wing forward parapet',[side*4.59,y+.295,zc-.076],
               [side*(xc-.07),y+.295,zc-.076],.64,.154,color=STEEL,source=[2,'bridge-wing photo'])
        for start,end in ((p,q),([side*4.58,y+.295,zc-.076],q)):
            a=np.array(start);c=np.array(end)
            a[1]=c[1]=y+.625
            b.beam(1515,'Bridge wing coping along plate top',a,c,.061,.096,color=LIGHT,
                   source=[2,'bridge-wing photo'])
        # A low rail ties the outer corner back beside the short access stair.
        b.rail('Bridge wing short access guard',[side*(xa-.08),y-.013,za+.11],
               [side*(xa-.08),y-.013,za+.68],.74,[2,108 if side>0 else 109])
        wing_light=np.array([side*(xc-.36),y+.34,zc+.025])
        b.fit(5,'Bridge wing navigation light recess',wing_light,[.55,.224,.178],color='313C43',source=[2,'bridge-wing photo'])
        phase='AC3630' if side<0 else '4B8060'
        b.fit(5,'Bridge wing navigation light lens',wing_light+[0,.012,.092],[.410,.153,.081],
              color=phase,source=[2,'bridge-wing photo'])
        b.fit(726,'Bridge wing wingtip instrument pedestal',[side*(xc-.26),y+.42,zc-.89],
              [.19,.87,.19],color=TRIM,source=[7,95 if side>0 else 97])
        b.fit(1200,'Bridge wing signal lamp',[side*(xc-.26),y+1.06,zc-.89],
              [.32,.438,.31],yaw(17*side),color=LIGHT,source=[7,95 if side>0 else 97])

    hosts=bridge_belt(b)
    previous=range(1737,1758)
    b.remove(previous,'Replace the flat glazing and visor with the original ridge and sloped glazing')
    windows=[];panes=[]
    for i in previous:
        if i in (1742,1750) or b.old[i].find('color').get('hex')!='28383D': continue
        ww=points(b.mesh[i]);center=(ww.min(0)+ww.max(0))*.5;side=np.sign(center[0]);
        guide=[0,0,1] if center[2]>19.27 else [side,0,0]
        center[1]=22.548
        anchor,n,host,_=wall_anchor(b,center,hosts,np.asarray(guide))
        frame=basis(n)
        w=float(np.ptp(ww@frame[:,0]))*.97;h=.508
        mid=anchor+n*.0185
        j=b.fit(5,'Pilot-house glazing on the sloped face',mid,[w,h,.043],frame,
                color='28383D',source=[2,'sloped window',i])
        panes.append(dict(id=j,host=host,normal=n.tolist(),point=anchor.tolist()))
        x,u=frame[:,:2].T
        for sign in (-1,1):
            j=b.fit(5,'Pilot-house glazing frame',mid+u*sign*(h*.5+.013),[w+.043,.030,.051],frame,
                    color=LIGHT,source=[2,'sloped window',i]);windows.append(j)
            j=b.fit(5,'Pilot-house glazing mullion',mid+x*sign*(w*.5+.013),[.032,h+.043,.051],frame,
                    color=LIGHT,source=[2,'sloped window',i]);windows.append(j)
    b.evidence['bridge_windows']=windows
    b.details['bridge_panes']=panes


def painted_sign(b,x,y,z,host,normal,source):
    panel(b,5,'Emergency panel housing',[x,y,z],[.48,.46,.096],host,normal,'A53B33',source)
    for w,h in ((.26,.054),(.055,.257)):
        panel(b,5,'First-aid cross',[x,y,z],[w,h,.021],host,normal,'D1CEC2',source,depth_bias=.095)


def flight_step(b):
    wall=(1324,);normal=(0,0,-1);plane=-60.099
    for i in (294,295):
        center,span=b.dimensions(7,i)
        x=center[0];z=-60.62
        y=float(b.deck.y(x,z))
        b.foot(1248,'Aft walkway equipment locker',[x,y,z],[span[0],1.77,.78],yaw(180),color='6C7778',
               source=[7,i],group=DECK)
    source_data=json.loads((V36.parent/'alaska_v35'/'Build.json').read_text('utf-8'))
    for k,row in source_data['added'].items():
        if row['label']=='Additional deck access hatch' and row['source']==[7,294] and int(k) in b.old:
            b.remove((int(k),),'Install the original upright cabinet in place of its old flat proxy')
    panel(b,5,'Flight step approach light mounting strip',[0,7.875,plane],[.35,2.42,.096],wall,normal,'93754B',[53,'step light bank'])
    lights=[int(i) for i,r in source_data['added'].items() if r['label']=='Flight deck step approach light']
    for id_,y in zip(sorted(lights,key=lambda i:xml_xyz(b.old[i].find('position'))[1]),(6.99,7.87,8.76)):
        n=np.array(normal);f=basis(n)[:,[0,2,1]]*[1,1,-1]
        b.refit(id_,[0,y,plane-.115],[.244,.151,.244],f,'Seat saved landing-step lamps on the light strip','912E2B')
        b.fit(726,'Flight step approach light blue lens',[0,y,plane-.205],[.107,.056,.107],f,color='4568B4',source=[53,'step light bank'])
    for y in (7.49,8.29):
        panel(b,5,'Landing-step vent recess',[.94,y,plane],[.64,.62,.057],wall,normal,'394544',[2,'aft wall photo'])
        panel(b,54,'Landing-step original stock grille',[.94,y,plane],[.576,.573,.107],wall,normal,'828886',
              [2,'aft wall photo'],flat=True,depth_bias=.05)
    for side in (-1,1):
        for x in (6.65,7.33):
            pt=[side*x,8.54,plane]
            r=panel(b,726,'Aft walkway lamp housing',pt,[.404,.397,.185],wall,normal,'727F80',[7,6 if side>0 else 8],flat=True)
            panel(b,726,'Aft walkway lamp face',pt,[.24,.24,.063],wall,normal,'B5BBB0',
                  [7,7 if side>0 else 9],flat=True,depth_bias=.165)
        panel(b,1270,'Aft platform lifebuoy',[side*9.12,7.97,-59.37],[.64,.72,.14],wall,
              [side*.60,0,-.80],'9A593E',[2,'aft wall photo'])
    painted_sign(b,-4.54,8.13,plane,wall,normal,[2,'aft wall photo'])
    for x,y in [(-6.84,7.64),(-6.53,7.64),(-6.84,7.36),(-6.53,7.36)]:
        panel(b,5,'Landing-step equipment socket',[x,y,plane],[.195,.182,.092],wall,normal,'65544A',[2,'aft wall photo'])


def hangar_details(b):
    for side in (-1,1):
        x=side*7.10
        for y in (9.74,10.87,12.05,13.22,14.32):
            b.fit(5,'Hangar shutter end hinge plate',[x,y,-35.465],[.26,.17,.13],color=TRIM,source=[2,'hangar closure'])
            f=basis([1,0,0])[:,[0,2,1]]*[1,1,-1]
            b.fit(726,'Hangar shutter hinge pin',[x,y,-35.562],[.088,.25,.088],f,color=LIGHT,source=[2,'hangar closure'])
        for x in (4.17,6.37,7.72,9.37):
            p=[side*x,14.97,-35.399];q=[side*x,15.116,-35.78]
            b.beam(5,'Overhang canopy bracket',p,q,.112,.169,color=TRIM,source=[2,125])
        for x in (3.77,4.57,6.65,7.45):
            z=-35.57
            b.fit(1200,'Hangar canopy service lamp',[side*x,15.35,z],[.21,.34,.27],yaw(180),
                  color='777F7E',source=[7,81])
        for z in (-31.6,-24.1,-20.3):
            side_hint=[side,0,0]
            panel(b,5,'Hangar external isolator box',[side*11.52,13.96,z],[.26,.33,.13],(1464,1467,1465,1468),side_hint,TRIM,
                  [2,'hangar wall reference'])

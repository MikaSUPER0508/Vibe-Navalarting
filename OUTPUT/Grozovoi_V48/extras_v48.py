from build_v48 import *
from build_v39 import stock_rail

SIDE_TRACK=[(6.201,-46.2915),(6.129,-48.1335),(6.057,-49.9785),(5.985,-51.822),
            (5.913,-53.667),(5.8485,-55.4925),(5.7795,-57.3465)]
RESUME=[(5.731,-58.66),(5.715,-59.097)]
TRANSOM_TRACK=[(5.477,-64.80),(5.451,-65.154),(5.42,-66.282),
               (3.5475,-66.8535),(1.9215,-67.1595)]


def aft_guards(b):
    output=[]
    floor=b.floor
    shell=previous.stern_upper_surface(b.e.parts,b.e.groups)
    t=np.r_[floor[(floor[:,:,1].max(1)<3.78)&(floor[:,:,1].min(1)>3.36)],shell]
    for side in (-1,1):
        for kind,rail in (('艉舷栏杆',SIDE_TRACK),('挡板后的艉舷栏杆',RESUME),('横艉栏杆',TRANSOM_TRACK)):
            coords=[]
            for x,z in rail:
                trial=np.array([[side*(x-.016),z]])
                y=height(t,trial)[0]
                assert np.isfinite(y),(side,x,z)
                coords.append(np.array([trial[0,0],y-.029,z]))
            ids=[]
            for j,(a,c) in enumerate(zip(coords,coords[1:])):
                p=stock_rail(a,c)
                v,f=B.world_mesh(p,b.assets)
                local=b.assets[p.get('id')][0]
                base=v[local[:,1]<.00002]
                level=height(t,base[:,[0,2]])
                if not np.isfinite(level).all() or np.max(base[:,1]-level)>.003:
                    b.rejected[f'{kind} {side}/{j}']='native guard foot'
                    continue
                # External rail position clears the existing fittings above deck height.
                ids0=b.add(f'stern_34/{kind} {side}/{j}',kind,[p],'deck',float(level.max()),ids)
                ids+=ids0
            output.append({'section':kind,'side':side,'parts':ids})
    return output


def repeat_life_ring(b):
    sample=b.e.parts[16534]
    assert sample.get('id')=='1270'
    q=deepcopy(sample)
    pos=B.xyz(q,'position')*[-1,1,1]
    rot=B.xyz(q,'rotation')*[1,-1,-1]
    scl=B.xyz(q,'scale')*[-1,1,1]
    for name,v in (('position',pos),('rotation',rot),('scale',scl)):
        B.set_xyz(q,name,v)
    t=mesh(q,b.assets)
    stair=mesh(b.e.parts[16610],b.assets)
    assert not len(intersections(t,stair))
    nearby=[(i,s) for lo,hi,s,i in b.scene.items if b.e.parts[i].get('id') in ('701','0') and
            np.all(lo<=t.max((0,1))) and np.all(hi>=t.min((0,1)))]
    hits=[i for i,tri in nearby if len(intersections(t,tri))]
    if not hits:
        b.rejected['rm214_life_buoy_170']='mirror backing'
        return []
    b.rejected.pop('rm214_life_buoy_170',None)
    return b.add('rm214_life_buoy_170','左舷楼梯救生圈',[q],'assembly',hits)


def closest_surface(scene,point,dist,codes=None):
    paths=[]
    for lo,hi,t,i in scene.items:
        if np.any(lo>point+dist) or np.any(hi<point-dist):
            continue
        if codes is not None and i not in codes:
            continue
        for u in t:
            if np.any(u.min(0)>point+dist) or np.any(u.max(0)<point-dist):
                continue
            n=np.cross(u[1]-u[0],u[2]-u[0])
            ln=np.linalg.norm(n)
            if ln<1.e-10:
                continue
            n/=ln
            projection=point-np.dot(point-u[0],n)*n
            edges=np.roll(u,-1,axis=0)-u
            neg=np.cross(edges,projection-u)@n
            if neg.min()>=-1e-9:
                paths.append((np.linalg.norm(point-projection),i,projection,n))
            delta=np.einsum('ij,ij->i',point-u,edges)/np.sum(edges*edges,axis=1).clip(.0000000001)
            edge=u+edges*np.clip(delta,0,1)[:,None]
            j=np.argmin(np.linalg.norm(edge-point,axis=1))
            paths.append((np.linalg.norm(point-edge[j]),i,edge[j],n))
    if not paths:
        return None
    result=min(paths,key=lambda p:p[0])
    return result if result[0]<=dist else None


def mast_lanterns(b):
    rows=[]
    for label,owners in (('rm028_signal_lamp_4',{24}),('rm028_signal_lamp_5',{24}),
                         ('rm199_running_lights_f_276',None),('rm199_running_lights_f_282',None)):
        t=b.source[label]
        lo,hi=geom_bounds(t); c=(lo+hi)/2
        bottom=np.r_[c[0],lo[1],c[2]]
        target=closest_surface(b.scene,bottom,.31,owners)
        if target is None:
            b.rejected[label]='no nearby mast bearing'
            continue
        gap,mount,p,n=target
        lamp=fit(1258,b.assets,bottom,[min((hi-lo)[0],.24),(hi-lo)[1],min((hi-lo)[2],.19)],0,'77828A')
        tip=bottom+[0,.015,0]
        direct=tip-p
        if np.linalg.norm(direct)<.01:
            continue
        unit=direct/np.linalg.norm(direct)
        brace=rod(p-unit*.022,tip,.029,DARK)
        assert len(intersections(mesh(lamp,b.assets),mesh(brace,b.assets)))
        ids=b.add(label,'桅杆信号灯',[brace,lamp],'assembly',mount)
        if ids:
            rows.append({'parts':ids,'mount':mount,'offset_m':float(gap)})
    return rows


def navigation_lights(b):
    output=[]
    for key,mount,paint in (('rm084_running_lights_r_263',251,'623334'),
                            ('rm085_running_lights_l_269',248,'2B595A')):
        lo,hi=geom_bounds(b.source[key])
        c=(lo+hi)/2
        c[1]=lo[1]+.029
        target=closest_surface(b.scene,c,.24,{mount})
        if target is None:
            b.rejected[key]='existing 1265 fixture unavailable'
            continue
        distance,owner,p,_=target
        side=1 if c[0]>0 else -1
        foot=np.array([c[0],lo[1]+.030,c[2]])
        v=foot-p
        v=v/np.linalg.norm(v)
        brace=rod(p-v*.028,foot+[0,.020,0],.037,GREY)
        lamp=fit(1258,b.assets,foot,[.147,.236,.132],side*90,paint)
        if not len(intersections(mesh(brace,b.assets),mesh(b.e.parts[mount],b.assets))):
            b.rejected[key]='bracket fit'
            continue
        output.append(b.add(key,'舷灯及安装座',[brace,lamp],'assembly',mount))
    return output


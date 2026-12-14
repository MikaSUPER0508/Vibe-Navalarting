import numpy as np

from base import FLOOR, HULL, RIM, WOOD, REFLECT, SHELL, HERE, ng
from edit import unit

END_GUIDES=("gm065_12","gm065_13","gm065_48","gm065_50")


def deck_hits(tris,points):
    result=[]
    low=tris[:,:,[0,2]].min(1)
    high=tris[:,:,[0,2]].max(1)
    for x,z in points:
        ok=((low<=np.array([x,z])+1.e-6)&(high>=np.array([x,z])-1.e-6)).all(1)
        d=ng.ray_hits(np.array([x,14.,z]),np.array([0.,-1.,0.]),tris[ok])
        result.append(14.-d.min() if len(d) else np.nan)
    return np.array(result)


def fairleads(edit):
    roof=np.concatenate([v[f] for ids in (edit.groups[k] for k in (FLOOR,RIM,WOOD,HULL))
        for i in ids if i not in edit.deleted and (v:=edit.meshes[i][0])[:,1].max()>4.8
        and abs(v[:,2].mean())>118. and (f:=edit.meshes[i][1]) is not None])
    fitting=[]
    group="导缆器"
    with np.load(HERE/"source_guides.npz") as obj:
        for name in END_GUIDES:
            v=np.unique(obj["gm065_firelead__"+name].reshape(-1,3),axis=0)
            nav=v[:,[0,2]]
            origin=.5*(nav.min(0)+nav.max(0))
            side=np.sign(origin[0])
            _,_,axes=np.linalg.svd(nav-nav.mean(0))
            f=axes[0]*np.sign(axes[0,1])
            a=np.array([f[1],-f[0]])
            dims=np.ptp((nav-origin)@np.array([a,f]).T,axis=0)
            # Preserve the model's guide station and yaw. Place the complete
            # bed on the existing deck and let its foot follow the real sheer.
            sample=np.array([[-.40,-.45],[-.40,.45],[.40,-.45],[.40,.45],[0.,0.]])*dims
            offset=sample[:,0,None]*a+sample[:,1,None]*f
            for inward in (0.,.05,.10,.17,.24,.33):
                center=origin-np.array([side*inward,0.])
                xy=center+offset
                h=deck_hits(roof,xy)
                if np.isfinite(h).all() and np.ptp(h)<.25:
                    break
            else:
                raise ValueError((name,"cannot seat fairlead",h.tolist()))
            coord=np.c_[xy-center,np.ones(len(xy))]
            plane=np.linalg.lstsq(coord,h,rcond=None)[0]
            nx,ny,deck_y=plane
            z=unit(np.array([f[0],f@plane[:2],f[1]]))
            y=unit(np.array([-nx,1.,-ny]))
            x=np.cross(y,z)
            frame=np.column_stack((x,y,z))
            height=np.ptp(v[:,1])*.90
            scale=np.array([dims[0],height,dims[1]])
            part_center=np.array([center[0],deck_y-.034,center[1]])
            def solid(q,r,role,paint=SHELL):
                q=np.asarray(q)*scale@frame.T+part_center
                r=np.asarray(r)*scale@frame.T+part_center
                return edit.slab(group,q,r,paint,role=role,armor=5)
            deck0=np.array([[-.49,0.,-.50],[.49,0.,-.50],[.49,0.,.50],[-.49,0.,.50]])
            deck1=np.array([[-.465,.17,-.485],[.465,.17,-.485],[.465,.17,.485],[-.465,.17,.485]])
            ids=[solid(deck0,deck1,"导缆器贴甲板整体底座")]
            for sign in (-1.,1.):
                mirror=np.array([1.,1.,sign])
                def face(z,root,tip,bottom,top,tx=0.):
                    return np.array([[-root,bottom,z],[root,bottom,z],[tx+tip,top,z],[tx-tip,top,z]])*mirror
                back=face(.352,.40,.405,.55,.877,side*.022)
                tip=face(.146,.32,.29,.662,.778,side*.057)
                keeper_root=face(.354,.37,.40,.84,.943,side*.022)
                keeper_tip=face(.163,.28,.245,.911,.982,side*.042)
                # Fore and aft horns are cast independently. A horizontal
                # opening extends all the way between the two noses.
                ids.append(solid(face(.469,.40,.245,.135,.225),back,"导缆器外侧整翼"))
                low=np.array([[-.235,.141,.231],[.24,.141,.231],[.263,.141,.375],[-.245,.141,.375]])*mirror
                high=np.array([[-.166,.706,.266],[.181,.706,.266],[.199,.704,.366],[-.180,.704,.366]])*mirror
                ids.append(solid(low,high,"导缆器内侧承压立柱"))
                ids.append(solid(back,tip,"导缆器圆弧鼻端"))
                ids.append(solid(keeper_root,keeper_tip,"导缆器上导唇"))
            fitting.append(dict(source=name, ids=ids, raw_center_xz=origin.tolist(),
                                base_center=part_center.tolist(), yaw_axis=f.tolist(),
                                deck_samples=xy.tolist(), source_size=scale.tolist(), frame=frame.tolist(),
                                open_length_m=float(.292*scale[2])))
    edit.plan["fairleads"]=fitting


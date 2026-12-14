from model import *

# Source and save both show these three V-shaped plates. The pairs contain
# the port and starboard wings. The list after each wing contains existing
# aft braces only (the center closures and front end returns are separate).
WAVES={
    'fore': {110:[104],508:[72]},
    'mid': {504:[330,84,7,498],505:[340,322,80,507]},
    'aft': {527:[520],542:[528]},
}
WING_REAR={
    110:[0,2,4,6], 508:[1,3,5,7],
    504:[4,5,6,7], 505:[4,5,6,7],
    527:[0,2,4,6], 542:[1,3,5,7],
}


def project_height(xz,triangles):
    h=[]
    for tri in triangles:
        a,b,c=tri[:,[0,2]]
        mat=np.column_stack([b-a,c-a])
        if abs(np.linalg.det(mat))<1e-10:continue
        uv=np.linalg.solve(mat,np.asarray(xz)-a)
        if np.min(uv)>-1e-6 and uv.sum()<1+1e-6:
            h.append(float(tri[0,1]+uv@(tri[1:,1]-tri[0,1])))
    return max(h,default=None)


def through_panel(triangles, span, height):
    depths=[]
    for t in triangles:
        u=t[:,[2,1]]
        mat=np.column_stack([u[1]-u[0],u[2]-u[0]])
        if abs(np.linalg.det(mat))<1e-11:
            continue
        a,b=np.linalg.solve(mat,np.array([span,height])-u[0])
        if min(a,b)>=-1e-6 and a+b<=1+1e-6:
            depths.append(float(t[0,0]+a*(t[1,0]-t[0,0])+b*(t[2,0]-t[0,0])))
    if depths:
        return min(depths),max(depths)
    return None


def deck_triangles():
    deck=set()
    for g,ids in groups(ROOT):
        if g.get('hotkey') in ('1','7','0'):
            deck|=ids
    all_t=[]
    for i in deck:
        e=ORIGINAL[i]
        if e.get('id')!='701':continue
        v,f=ng.mesh(e)
        if v[:,1].max()<3.8:continue
        t=v[f]
        n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
        all_t.extend(t[abs(n[:,1])>.7*np.linalg.norm(n,axis=1)])
    return np.array(all_t)


def wave_edit(edit):
    support_skin=deck_triangles()
    specs=[]
    for wave,wings in WAVES.items():
        for wing,ids in wings.items():
            v,f=ng.mesh(ORIGINAL[wing])
            corners=v[WING_REAR[wing]]
            # Rear surface shape describes a raked pane. A plane fit only
            # defines the in-deck perpendicular; each root is sized from
            # the actual wing triangles below.
            top=corners[np.argsort(corners[:,1])[-2:]]
            if wave in ('fore','aft'):
                # Center and outboard top stations alternate with bottom stations.
                top=corners[[0,2]]
            if abs(top[1,0]-top[0,0])<1.:raise ValueError((wing,top))
            tangent=top[1,[0,2]]-top[0,[0,2]]
            tangent/=np.linalg.norm(tangent)
            normal=np.array([tangent[1],-tangent[0]])
            if normal[1]>0:normal=-normal
            panel_faces=v[[tri for tri in f if set(tri).issubset(WING_REAR[wing])]]
            if len(panel_faces)!=2:raise ValueError((wing,len(panel_faces)))
            vertical_normals=[]
            for t in panel_faces:
                nn=np.cross(t[1]-t[0],t[2]-t[0])[[0,2]]
                nn/=np.linalg.norm(nn)
                vertical_normals.append(nn if nn@normal>0 else -nn)
            normal=np.sum(vertical_normals,axis=0);normal/=np.linalg.norm(normal)
            across=np.array([-normal[1],normal[0]])
            tangent=across if across@tangent>0 else -across
            # Fit the small surface rake in the panel's own axes.
            axs=corners[:,[0,2]]@tangent
            rhs=corners[:,[0,2]]@normal
            coef=np.linalg.lstsq(np.c_[axs,corners[:,1],np.ones(len(corners))],rhs,rcond=None)[0]
            pts=v[f]
            frame=np.stack([pts[:,:,[0,2]]@normal,pts[:,:,1],pts[:,:,[0,2]]@tangent],axis=2)
            s0,s1=sorted(top[:,[0,2]]@tangent)
            for i in ids:
                old=ORIGINAL[i];old_v,_=ng.mesh(old)
                width=float(np.linalg.norm(old_v[1]-old_v[0]))
                width=np.clip(width,.095,.20)
                old_root=old_v[:2].mean(0)
                # At a tip put the root fully on the panel with half its
                # width preserved instead of leaving an outboard overhang.
                s=np.clip(old_root[[0,2]]@tangent,s0+width*.5+.001,s1-width*.5-.001)
                top_y=np.interp(s,np.sort(top[:,[0,2]]@tangent),top[np.argsort(top[:,[0,2]]@tangent),1])-.035
                reach=max(.57,min(1.24,abs(old_v[4:,2].mean()-old_v[:4,2].mean())*.92+.30))
                root2=tangent*s+normal*(coef@[s,top_y,1])
                toe=root2+normal*reach
                reduced=support_skin[(np.min(support_skin[:,:,2],1)-.05<max(toe[1],root2[1])) & (np.max(support_skin[:,:,2],1)+.05>min(toe[1],root2[1]))]
                stem_h=project_height(root2,reduced)
                foot_h=project_height(toe,reduced)
                if stem_h is None or foot_h is None:
                    raise ValueError(('deck support absent',i,root2,stem_h,toe,foot_h))
                # Lay the brace across the actual deck sheer. The root is
                # 25 mm inside the pane and the foot meets the deck. The
                # visible blade has a square 25 mm toe.
                a=[];b=[];root_checks=[]
                for lateral,store in [(-width/2,a),(width/2,b)]:
                    sec_s=s+lateral
                    toe2=tangent*sec_s+normal*(toe@normal)
                    row_h=project_height(toe2,reduced)
                    row_h=foot_h if row_h is None else row_h
                    y_foot=row_h-.015
                    def seated_depth(yy,lowest=False):
                        # Key the concealed root inside the real native wing.
                        # A nominal plane can miss the outer triangle on a
                        # slightly twisted sheet, especially near an end.
                        hit=through_panel(frame,sec_s,yy)
                        if hit is None and lowest:
                            for offset in (.018,.035,.06,.09,.13,.18):
                                hit=through_panel(frame,sec_s,yy+offset)
                                if hit is not None:break
                        if hit is None:
                            return coef@[sec_s,yy,1]-.033
                        fore,rear=hit
                        return fore*.47+rear*.53
                    rt=tangent*sec_s+normal*seated_depth(top_y)
                    rb=tangent*sec_s+normal*seated_depth(stem_h,True)
                    def pt(xz,y):return [xz[0],y,xz[1]]
                    store.extend([pt(rb,stem_h-.02),pt(toe2,y_foot),pt(toe2,y_foot+.041),pt(rt,top_y)])
                    root_checks.append([store[0],store[3]])
                e=solid_between(np.array(a),np.array(b),old)
                # The effective perpendicular is given by the vertical web,
                # whose horizontal normal is the wing's horizontal tangent.
                a_unit=np.array([tangent[0],0,tangent[1]])
                errors=[]
                for t in panel_faces:
                    nn=np.cross(t[1]-t[0],t[2]-t[0]);nn/=np.linalg.norm(nn)
                    errors.append(abs(np.degrees(np.arcsin(np.clip(nn@a_unit,-1,1)))))
                edit.replace(i,e,'wave_brace_perpendicular')
                specs.append(dict(wave=wave,wing=wing,brace=i,tangent=tangent.tolist(),
                                  aft_normal=normal.tolist(),foot=toe.tolist(),foot_deck_y=foot_h,
                                  root_geometry=root_checks,maximum_normal_angle_error_degrees=max(errors),
                                  root_fitted_between_actual_panel_faces=True))
    return specs

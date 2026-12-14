from basis import *
from align_liner import control_grid,hermite,sill_path,sill_at,write_candidate
from scipy.interpolate import PchipInterpolator


def blue_lip(by):
    # These two original hull panels form a rising lip behind the anchor.
    # Extract their actual side edges instead of extrapolating the lower shell.
    a,fa=actual_mesh(by[22]);b,fb=actual_mesh(by[14302])
    assert np.max(abs(a[7]-b[5]))<.0001
    nodes=np.array([a[5],(a[7]+b[5])*.5,b[7],b[3]])
    return nodes,np.concatenate([a[fa],b[fb]])


def ease(t):
    t=np.clip(t,0.,1.)
    return t*t*(3-2*t)


def contact_rings(part,by,margin,soften=False):
    scale,center,control=control_grid(part)
    original=control[:,:control.shape[1]//2]
    z0=original[:,0,2]
    sill,shell=sill_path(by)
    lip,panels=blue_lip(by)
    extra=[103.545,103.934,lip[2,2],104.075,104.143,lip[-1,2],104.221]
    z=np.array(sorted(np.r_[[old for old in z0 if min(abs(np.asarray(extra)-old))>.027],extra]))
    old=PchipInterpolator(z0,original,axis=0)(z)
    base_x,base_y,slope=sill_at(sill,shell,z)
    cap_y=np.where(z<=lip[-1,2],np.interp(z,lip[:,2],lip[:,1]),base_y)
    cap_x=np.where(z<=lip[-1,2],np.interp(z,lip[:,2],lip[:,0]),base_x)
    dz=np.column_stack([np.maximum(base_y,cap_y-.009),np.clip(z,lip[0,2]+5e-5,lip[-1,2]-5e-5)])
    support_x=outside_x(dz,panels)
    rim_slope=(cap_x-support_x)/np.maximum(cap_y-dz[:,0],1e-5)
    rim_slope=np.clip(rim_slope,.15,.66)
    rim_slope=np.where(cap_y-base_y>.035,rim_slope,slope)
    xs=base_x;ys=base_y
    lip_height=cap_y-ys
    y_lip=np.maximum(cap_y,ys+.047)
    upper_source_width=cap_x+rim_slope*(y_lip-cap_y)
    covered=ease(lip_height/.085)
    x_lip=upper_source_width-margin*.62*covered
    new=[]
    contact=[]
    for j,(station,q) in enumerate(zip(z,old)):
        yi,xi=y_lip[j],x_lip[j]
        span=np.clip(q[7,1]-yi,.147,q[5,1]-yi-.034)
        assert span>.104
        yh=yi+span
        former=PchipInterpolator(q[::-1,1],q[::-1,0])
        if soften:
            core_start=xs[j]-.0014
            rise=yh-ys[j]
            m_end=float(former.derivative()(yh))

            def core(y):
                return hermite((y-ys[j])/rise,core_start,float(former(yh)),.12*rise,m_end*rise)

            w=covered[j]
            xi=(1-w)*core(yi)+w*xi
            edge_slope=(1-w)*(core(yi+.001)-core(yi-.001))/.002+w*rim_slope[j]*.67
        else:
            edge_slope=rim_slope[j]
        # Above the fixed blue rim the change fades smoothly into the existing
        # recess. The original slope is retained at the upper end of the blend.
        frac=np.array([1.,.73,.39,.13])
        yy=np.r_[yh+.54*(q[5,1]-yh),yi+span*frac]
        xx=former(yy)
        xx[1:]+=hermite(frac,xi-float(former(yi)),0.,
                       (edge_slope-float(former.derivative()(yi)))*span,0.)

        lower_y=ys[j]+(yi-ys[j])*np.array([.72,.32,0.])
        x_line=xs[j]+(upper_source_width[j]-xs[j])*(lower_y-ys[j])/(yi-ys[j])
        found=outside_x(np.c_[lower_y+.00003,np.full(3,station)],panels)
        from_shell=np.where(np.isfinite(found),found,x_line)
        contact_margin=(.0032+margin*.66*covered[j])
        lower_x=np.minimum(x_line,from_shell)-contact_margin
        if soften:
            lower_x=(1-w)*core(lower_y)+w*lower_x
            lower_x=np.minimum(lower_x,np.where(np.isfinite(found),found-.005,lower_x))
        foot_y=ys[j]-.039
        foot_x=xs[j]-slope[j]*.039-.014
        transition=np.c_[np.r_[xx,xi,lower_x,foot_x],np.r_[yy,yi,lower_y,foot_y],np.full(len(yy)+5,station)]
        side=np.vstack([q[:6],transition]);new.append(np.vstack([side,side[::-1]*[-1,1,1]]))
        contact.append([float(station),float(ys[j]),float(xs[j]),float(cap_y[j]),float(cap_x[j])])
    return scale,center,np.asarray(new),contact


def native_part(part,scale,center,grid):
    new=copy.deepcopy(part)
    payload=json.loads(part.findtext('advancedHullDesign/payload'));shape=payload['shape']
    rows,cols,_=grid.shape;half=cols//2
    semantics={0:'RightDeckEdge',half-1:'RightBottomEdge',half:'LeftBottomEdge',cols-1:'LeftDeckEdge'}
    shape['columns']=[dict(id=c+1,mirrorColumnId=cols-c,semantic=semantics.get(c,'None')) for c in range(cols)]
    rings=[]
    for r,model in enumerate((grid-center)/scale):
        rings.append(dict(id=r+1,points=[dict(id=r*cols+c+1,modelPosition=dict(zip('xyz',np.round(v,10).tolist())),
                      longitudinalCorner=r in (0,rows-1),circumferentialCorner=c in semantics,isFixed=False)
                      for c,v in enumerate(model)]))
    shape['rings']=rings
    shape['nextRingId']=rows+1;shape['nextColumnId']=cols+1;shape['nextPointId']=rows*cols+1
    new.find('advancedHullDesign/payload').text=json.dumps(payload,separators=(',',':'))
    return new


def main():
    _,by,part,_=inputs()
    for name,margin,soften in [('lip_soft',.012,True),('lip_subtle',.0065,True)]:
        scale,center,grid,edges=contact_rings(part,by,margin,soften)
        result=write_candidate(name,native_part(part,scale,center,grid))
        report=dict(source_sha256=sha(SOURCE),candidate_sha256=sha(result),part_id=int(part.get('instanceId')),
                    shape_grid=list(grid.shape),below_lip_allowance_m=margin,soft_lower_fairing=soften,sill_sections=edges)
        write_json(D/f'{name}_build.json',report)
        print(name,grid.shape,report['candidate_sha256'])


if __name__=='__main__':
    main()

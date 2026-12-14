from fair_anchor import control_grid, smoothstep
from common import *
from scipy import sparse
from scipy.optimize import lsq_linear


def derivative(axis, degree):
    if degree==1:
        d=1/np.diff(axis)
        return sparse.diags([-d,d],[0,1],shape=(len(axis)-1,len(axis)),format='csr')
    a=np.diff(axis)[:-1];b=np.diff(axis)[1:]
    k=2/(a+b)
    return sparse.diags([k/a,-k*(1/a+1/b),k/b],[0,1,2],
                        shape=(len(axis)-2,len(axis)),format='csr')


def fit_control_surface(part, sz, sy, max_out, max_in, trim):
    scale,center,grid=control_grid(part)
    width=grid.shape[1]//2
    right=grid[:,:width];x=right[:,:,0];y=right[:,:,1];z=right[:,0,2]
    t=(y[:,0,None]-y)/(y[:,0,None]-y[:,-1,None]);y_axis=t.mean(0)*np.median(y[:,0]-y[:,-1])
    iz=sparse.eye(len(z));iy=sparse.eye(len(y_axis))
    dz=sparse.kron(derivative(z,2),iy,format='csr')
    dy=sparse.kron(iz,derivative(y_axis,2),format='csr')
    dzy=sparse.kron(derivative(z,1),derivative(y_axis,1),format='csr')
    # One continuous surface across the well, with an unchanged mouth and
    # end joints. Give the marked shoulders more freedom than the pocket.
    aft=smoothstep(103.01,103.59,z)*(1-smoothstep(104.39,105.00,z))
    fore=smoothstep(105.62,106.06,z)*(1-smoothstep(106.86,107.00003,z))
    active=np.maximum(fore,aft)[:,None]*smoothstep(.075,.225,t)
    active[[0,-1]]=0
    active[:,:3]=0
    active[:,-1]=0
    free=active.ravel()>.0001
    old=x.ravel()
    fixed=~free
    data=sparse.diags((.48+1.25*(1-active)).ravel())
    smooth=sparse.vstack([sz**2*dz,sy**2*dy,.78*sz*sy*dzy],format='csr')
    system=sparse.vstack([data,smooth],format='csr')
    rhs=np.r_[data@old,np.zeros(smooth.shape[0])]-system[:,fixed]@old[fixed]
    outward=max_out*(1-smoothstep(trim[0],trim[1],t))
    # The lower part of the recess meets unchanged blue 701 hull panels.
    # Prevent the liner from rising over their faces as the shoulder is faired.
    bounds=(old[free]-max_in*active.ravel()[free],
            old[free]+(outward*active).ravel()[free]+1e-9)
    fit=lsq_linear(system[:,free].toarray(),rhs,bounds=bounds,tol=1e-10)
    assert fit.success, fit.message
    sol=old.copy();sol[free]=fit.x
    target=sol.reshape(x.shape)
    part=copy.deepcopy(part)
    payload=json.loads(part.findtext('advancedHullDesign/payload'))
    for line,ring in zip(target,payload['shape']['rings']):
        for value,q in zip(np.r_[line,-line[::-1]],ring['points']):
            q['modelPosition']['x']=round(float((value-center[0])/scale[0]),9)
    part.find('advancedHullDesign/payload').text=json.dumps(payload,separators=(',',':'))
    return part,dict(inward_m=float((target-x).min()),outward_m=float((target-x).max()),
                     control_points_per_side=int(free.sum()), z_penalty_m=sz, y_penalty_m=sy)


def main():
    root,by=load(SOURCE)
    part=by[PRIOR_BUILD['anchor']['new_1669']]
    node=root.find('ship');i=list(node).index(part);node.remove(part)
    variants={'reloft_trim':(.40,.33,.052,.29,(.40,.63)),
              'reloft_inner':(.45,.37,.023,.39,(.29,.50)),
              'reloft_near':(.39,.29,.035,.29,(.23,.45))}
    for name,setting in variants.items():
        patch,report=fit_control_surface(part,*setting)
        node.insert(i,patch)
        path=D/f'anchor_{name}.na'
        ET.ElementTree(root).write(path,encoding='utf-8',xml_declaration=True)
        report['sha256']=sha(path);write_json(D/f'anchor_{name}.json',report)
        print(name,report)
        node.remove(patch)


if __name__=='__main__':
    main()

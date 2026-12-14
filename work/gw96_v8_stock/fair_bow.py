import numpy as np
from scipy.optimize import least_squares


def normals(q):
    n = np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])
    return n/np.linalg.norm(n,axis=-1)[:,None]


def twist(v):
    side = v[:,[[4,0,6],[6,0,2]]].reshape(-1,3,3)
    n = normals(side).reshape(-1,2,3)
    c = np.einsum('ij,ij->i',n[:,0],n[:,1])
    return np.degrees(np.arccos(np.clip(c,-1,1)))


def fit_lower(old):
    """Reduce diagonal twist in the existing raked forebody 701s."""
    local = [0,2,4,6]
    source = old[:,local].reshape(-1,3)
    nodes = []
    conn = []
    for q in source:
        close = next((j for j,p in enumerate(nodes) if np.linalg.norm(q-p)<.00012),None)
        if close is None:
            close = len(nodes)
            nodes.append(q)
        conn.append(close)
    nodes = np.array(nodes)
    conn = np.array(conn).reshape(-1,4)
    x,y,z = nodes.T
    face = conn[:,[[2,0,3],[3,0,1]]]
    gradients = []
    for pair in face:
        part = []
        for indices in pair:
            mat = np.c_[nodes[indices,1:],np.ones(3)]
            row = np.zeros((2,len(nodes)))
            row[:,indices] = np.linalg.inv(mat)[:2]
            part.append(row)
        gradients.append(part)
    gradients = np.asarray(gradients)
    # Every matching vertex gets one displacement. Hold the paint boundary,
    # aft former, keel and forward stem in their original positions.
    before = twist(old)
    susceptible = np.unique(conn[before>=np.percentile(before,90)])
    allowed = (abs(y)>.0001)&(abs(z-70)>.0001)&(x>.002)&np.isin(np.arange(len(nodes)),susceptible)
    open_idx = np.flatnonzero(allowed)
    bound = np.minimum(.035,.12*x[open_idx])
    initial_gradient = gradients@x
    change_gradient = gradients[:,:,:,open_idx]
    weights = 1+np.clip((before-12)/9,0,1.)

    def residual(d):
        gradients_with_displacement = initial_gradient + change_gradient@d
        n = np.concatenate([np.ones((*gradients.shape[:2],1)),-gradients_with_displacement],axis=-1)
        n /= np.linalg.norm(n,axis=-1)[...,None]
        return np.r_[((n[:,0]-n[:,1])*weights[:,None]).ravel(),3.0*d]

    sol = least_squares(residual,np.zeros(len(open_idx)),bounds=(-bound,bound),ftol=1e-7)
    assert sol.success,sol.message
    moves = np.zeros(len(nodes))
    moves[open_idx]=sol.x
    result = old.copy()
    result[:,local,0] += moves[conn]
    result[:,[1,3,5,7],0] -= moves[conn]
    change = np.linalg.norm(result-old,axis=-1).max()
    after = twist(result)
    print('Underwater diagonal twist',np.percentile(before,[50,90,100]),np.percentile(after,[50,90,100]))
    assert after.max()<before.max()
    return result,dict(max_lateral_adjustment_m=float(change),
                       triangle_twist_before_deg=np.percentile(before,[50,90,100]).tolist(),
                       triangle_twist_after_deg=np.percentile(after,[50,90,100]).tolist())

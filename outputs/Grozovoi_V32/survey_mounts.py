from survey_v32 import *
from build_v31 import meta
keys=[k for k in input_tree.files if k.startswith(('rgm','rga','rgt'))]
ts=geo[:,:,[1,0,2]]
for key in keys:
    t=mesh_obj(key)
    v=np.unique(t.reshape(-1,3).round(5),axis=0)
    low=v[v[:,1]==v[:,1].min()]
    if key.startswith('rgt'):
        low=v[v[:,1]==np.unique(v[:,1])[1]]
    c=(low.min(0)+low.max(0))*.5
    step=np.array([[0,0],[-.95,0],[.95,0],[0,-.95],[0,.95]])
    at=c[[0,2]]+step
    local=ts[(ts[:,:,0].mean(1)<c[1]+.32)&(ts[:,1:,0].min(1)<c[1]+.14)]
    deck=exterior(at,local,1.)
    high=exterior(at,ts,1.)
    n=normal(t)
    try:
        above=v[v[:,1]>c[1]+.65]
        def metr(k):
            s=above[above[:,2]*k>max(above[:,2]*k)-.18]
            return np.mean(s,axis=0).round(3).tolist()
        ends=[metr(1),metr(-1)]
    except ValueError:ends=[]
    print(key,c.round(4), 'deck',deck.round(4), 'upper',high.round(4), 'extreme ends',ends)
for k in ('midfront118','midback100','midfront159','midfront61','midfront62','midfront11','midfront12'):
 t=V.source(k);v=np.unique(t.reshape(-1,3).round(5),axis=0)
 levels,cnt=np.unique(v[:,1],return_counts=True)
 print(k,v.min(0),v.max(0),'major levels',sorted((y,int(c)) for y,c in zip(levels,cnt) if c>5))
for r in (13611,13612):
  v,f=N.mesh(part[r]);print(r,v[:24].mean(0),v[24:].mean(0), v.min(0),v.max(0))


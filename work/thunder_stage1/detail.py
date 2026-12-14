from study import *
C=np.load(D/'components.npz')
def view(keys,name,scale=18,lim=None,mode='side'):
    ts=[];cs=[];rng=np.random.default_rng(12)
    cols=[(192,195,194),(175,190,219),(188,113,147),(148,177,118),(230,166,98),(142,129,198),(95,191,204),(203,203,116)]
    for j,k in enumerate(keys):
        t=V[C[k]]
        ts.extend(t);cs.extend([cols[j%len(cols)]]*len(t))
    u,w=([0,0,1],[1,0,0]) if mode=='top' else ([0,0,-1],[0,1,0])
    paint(np.array(ts),cs,u,w,name+'.png',scale=scale,limits=lim)
skin=['stern0','midback0','midfront1','bow0']
view(skin,'hull_major_side',12)
view(skin,'hull_major_top',12,mode='top')
view(skin+['stern7','stern9','stern14','stern15','stern42','stern43','midback6','midback7','midfront6','midfront7','bow16','bow17'],'hull_additions_top',12,mode='top')
view(['midfront0','midfront2','midfront3','midfront4','midfront5','midfront11','midfront12','midfront15','midfront16','midfront118','midback1','midback2','midback3','midback103','bow1','stern12'],'major_upper_side',16)
for i in [7,22,24,49,51,62,221]:
    view([f'b ow{i}'.replace(' ','')],f'a{i}',120)
for k in skin+['bow16','bow17','stern7','stern9','stern14','stern15','stern42','stern43','midback6','midback7','midfront6','midfront7','bow220','bow221']:
    t=V[C[k]];n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]);a=np.linalg.norm(n,axis=1);h=t.mean(1)
    print(k,'area',a.sum()/2,'flat up surface area',a[(n[:,1]<-.7*a)&(h[:,1]>2)].sum()/2,'flat down surface area',a[(n[:,1]>.7*a)&(h[:,1]>2)].sum()/2)
    if k in ['bow16','midfront7','stern42','midback7']:
        p=np.unique(t.reshape(-1,3),axis=0)
        print(p[p[:,2].argsort()][:12].round(4))


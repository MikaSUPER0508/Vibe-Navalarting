
from build_v12 import *
import json
_,parts,groups=read(MODEL)
detail=json.loads((D/'first.json').read_text('utf-8'))['details']['edge_strips']
for end,cf in [(e,detail[e]) for e in ('bow','stern')]:
    rows=np.array(cf['sections'])
    local={i:mesh for group in ('Deck','Deck Edges','Bow Hull','Anchor Recesses','Stern Hull') for i in groups[group]
        if i not in cf['single_layer_fascia'] and parts[i].get('id') in ('0','701') and
        (mesh:=R.actual(parts[i]))[0][:,2].max()>=rows[0,0] and mesh[0][:,2].min()<=rows[-1,0]}
    for sign in (-1,1):
        z=np.linspace(rows[0,0]+.02,rows[-1,0]-.02,170)
        x,b,t=[np.interp(z,rows[:,0],rows[:,k]) for k in (1,2,3)]
        pts=np.c_[(b[:,None]+(t-b)[:,None]*np.array([.02,.10,.30,.50,.70,.90,.98])).ravel(),np.repeat(z,7)]
        dx=np.repeat(x,7)
        for title,ids in [('Deck',set(groups['Deck'])|set(groups.get('Deck Edges',[]))),('Shell',set(groups['Bow Hull'])|set(groups['Stern Hull'])|set(groups['Anchor Recesses']))]:
            print(end,sign,title)
            hits=[]
            for i,(v,f) in local.items():
                if i not in ids:continue
                tris=v[f]
                keep=np.linalg.norm(tris[:,1]-tris[:,0],axis=1)>1e-8
                if not keep.any():continue
                out=exterior(pts,tris[keep],sign)-dx
                n=np.sum(out>.001)
                if n: hits.append((i,int(n),float(out.max())*1000, pts[out.argmax()].tolist()))
            print(sorted(hits,key=lambda h:-h[2])[:22], flush=True)


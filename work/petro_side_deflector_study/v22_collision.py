from assemble_v22 import *
from probe import vec
from v22_verify import contains,first

def pair_coll(a,b,tol=.000002):
    v,f=a; u,g=b
    if ((v.min(0)>u.max(0)+tol)|(u.min(0)>v.max(0)+tol)).any():return False
    def outline(A,F,B,G):
        p=B[G]
        e=sorted({tuple(sorted((a,b))) for xy in F for a,b in zip(xy,np.roll(xy,-1))})
        for x,y in e:
            v0=A[x]
            v1=A[y]
            if ((np.maximum(v0,v1)<B.min(0)-tol)|(np.minimum(v0,v1)>B.max(0)+tol)).any():continue
            length=np.linalg.norm(v0-v1)
            if length<tol:continue
            d=first(v0,v1-v0,p)
            if d<length-tol:return True
        return False
    return outline(v,f,u,g) or outline(u,g,v,f) or contains(v[f],u.mean(0)) or contains(u[g],v.mean(0))

if __name__=='__main__':
    _,_,base,_=read_parts(INPUT)
    _,_,new,_=read_parts(OUT)
    audit=json.loads((D/'v22_verification.json').read_text())
    nids={int(i):v for i,v in audit['new_ids'].items()}|{i:'redwall' for i in RED}
    counter=Counter()
    for o in [15008,15012,15013]:
        print(o,base[o].get('id'),base[o].find('data').attrib,vec(base[o]),vec(base[o],'rotation'))
        g=ng.mesh(base[o])
        for i,k in nids.items():
            if k in ('large_shelf','railing_footing'):continue
            q=ng.mesh(new[i])
            if pair_coll(q,g):
                print('  collision',i,k,q[0].mean(0).round(4));counter[k]+=1
    print(counter)
    p,inn,n=route(base,RED,[0,7.])
    print('RED PATH',p,inn,n)


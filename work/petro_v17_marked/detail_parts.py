from basis17 import *
c={int(i):s for k in ('added','changed') for i,s in b16[k].items()}
for a,b in [([-2.9,17.54,5.9],[2.9,21.05,8.9])]:
    lo=np.array(a);hi=np.array(b)
    print('REGION',a,b)
    for i,e in current.items():
        k=e.get('id')
        if k not in ('701','0') and not 800<=int(k)<=815: continue
        p=vec(e,'position')
        if k in ('701','0'):
            aa,bb=bounds(e)
            if np.any(aa>hi) or np.any(bb<lo) or bb[1]-aa[1]<.075:continue
            print(i,k,color(e),c.get(i,note(i)),np.round([aa,bb],3).tolist())
        elif np.all((p>=lo)&(p<=hi)):
            print(i,k,color(e),c.get(i,note(i)),p.round(3).tolist())
with np.load(D.parent/'petro_v14_full_audit_20261121/local_prefabs.npz') as n:
    for k in range(800,816):
        if 'v'+str(k) not in n:continue
        v=n['v'+str(k)]
        print('prefab',k,v.min(0),v.max(0))
for i in [16075,628,16151,16152]:
 e=current.get(i)
 if e is not None:print(i,ET.tostring(e,encoding='unicode')[:520])


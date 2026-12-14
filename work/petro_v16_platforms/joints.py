from verify16 import *
for y in [28.8255,33.1395]:
 rr=[(s['id'],np.array([s['a'],s['b']])) for s in B['walls'] if s['action']=='low_rail' and s['tier']==y]
 for i,p in rr:
    print(i, np.round(p,2), [round(min(np.linalg.norm(q-x,axis=1).min() for j,q in rr if j!=i),3) for x in p])


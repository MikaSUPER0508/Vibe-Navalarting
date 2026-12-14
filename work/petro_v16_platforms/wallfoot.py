from verify16 import *
for row in B['floors']:
 y=row['y'];pair=next(p['base_finish'] for p in P15['floors'] if p['y']==y);area,_=deck_refs(y,pair)
 bad=[]
 for s in B['walls']:
    if s['tier']!=y or s['action']!='wall':continue
    a,b=np.array(s['a']),np.array(s['b'])
    pts=[Point(p) for p in np.linspace(a,b,13)]
    d=[area.distance(p) for p in pts]
    if max(d)>.12:bad.append((s['id'],round(max(d),3)))
 if bad:print(y,'far',bad[:35])


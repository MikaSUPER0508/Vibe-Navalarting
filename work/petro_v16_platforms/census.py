from layout import *
for f in P15['floors']:
 h=f['y'];pairs=f['base_finish']
 if not pairs:continue
 g,solid=deck_refs(h,pairs);print(h,'area',round(g.area,2),'sup',round(solid.intersection(g).area,2),'native0',[(i,round(geo[i][:,1].max()-h,3)) for i in SUP[h] if by[i].get('id')=='0'])
 print('holes',[(j,round(p.intersection(g).area,5)) for j,ht,_,p in passages if ht==h])
for i,e in by.items():
 if color(e)=='FF0000' and 'wall' in note(i):print(i,np.round(axis(e),3).tolist(),bbox(e))


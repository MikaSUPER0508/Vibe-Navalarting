from inspect_upper import *
from shapely.geometry import LineString,Point
from shapely.ops import unary_union
ps=pmap(E.parse(BASE).find('ship'));ms={i:ng.mesh(p) for i,p in ps.items() if p.get('id') in ('701','0') and pos(p)[2]>5 and pos(p)[1]>5}
for y,x,z in [(7.958,4.94,30),(10.37,4.94,31),(12.765,4.94,28),(15.168,4.94,26),(18.322,1.613,19),(15.168,1.613,20),(15.169,7.54,39),(16.78,7.54,39),(15.169,1.31,37),(17.24,1.31,37),(17.247,0,36),(27.77,2.9,28)]:
 print('section',y,x,z);tracks=[]
 for i,(v,f) in ms.items():
  if v[:,1].min()>y+.00001 or v[:,1].max()<y-.00001:continue
  tr=v[f];a=tr.reshape(-1,3);b=np.roll(tr,-1,axis=1).reshape(-1,3);keep=(a[:,1]<=y)!=(b[:,1]<=y);a,b=a[keep],b[keep];
  if not len(a):continue
  q=a+(b-a)*((y-a[:,1])/(b[:,1]-a[:,1]))[:,None];p=MultiPoint(q[:,[0,2]]).convex_hull;g=p.intersection(LineString([(x,z-3),(x,z+3)]));
  if not g.is_empty and g.length>1e-4:tracks.append((i,np.round(g.bounds,3)[[1,3]].tolist()))
 print(tracks)
stock=np.load(D/'stock.npz');
for k in ('971','972'):
 v=stock[k].reshape(-1,3);print('bracket',k, [(round(float(z),3),v[np.abs(v[:,2]-z)<.03,1].min(),v[np.abs(v[:,2]-z)<.03,1].max()) for z in [v[:,2].min(),v[:,2].max()]])

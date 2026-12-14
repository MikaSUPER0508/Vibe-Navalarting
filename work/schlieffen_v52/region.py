from data51 import *
ids=[i for i,v in V.items() if p[i].find('armor').get('value')=='150' and v[:,2].mean()<-93.61 and v[:,0].min()<0<v[:,0].max()]
if __name__=='__main__':
 print(len(ids),min(abs(V[i][:,0]).min() for i in ids))
 for i,v in V.items():
  if i not in ids and -125.5<v[:,2].mean()<-93.61 and v[:,1].mean()>-1.04 and v[:,1].mean()<5.38 and v[:,0].min()<0<v[:,0].max():print(i,v.min(0),v.max(0))
 for i in ids:
  if not np.allclose(V[i][::2,1:],V[i][1::2,1:],atol=.00001) or np.sign(V[i][::2,0]).ptp() if False else np.ptp(np.sign(V[i][::2,0])):print(i)
 print(V[66089],V[906])

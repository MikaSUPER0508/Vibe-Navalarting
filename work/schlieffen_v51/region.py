from data51 import *
ids=[i for i,v in V.items() if v[:,1].min()>-2.521 and v[:,1].max()<5.501 and v[:,2].mean()>85 and v[:,2].mean()<126.2 and v[:,0].min()<-1 and v[:,0].max()>1 and i<277194]
if __name__=='__main__':
 print(len(ids),Counter(''.join('+' if x>0 else '-' for x in V[i][:,0]) for i in ids))
 for i in ids:
  v=V[i]
  if not np.allclose(v[::2,1:],v[1::2,1:],atol=.0001,rtol=0) or not np.allclose(v[::2,0],-v[1::2,0],atol=.0001,rtol=0):print('odd',i)
 print([(i,*V[i][:,2].min(0).round(3).reshape(1),V[i][:,2].max().round(3))for i in ids if V[i][:,2].max()>125])
 for i in [299,6708,10242,274060]:print(i,V[i])

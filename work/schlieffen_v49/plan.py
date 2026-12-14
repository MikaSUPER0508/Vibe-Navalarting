from hull49 import *
rings=[270317,270425,270389,270353]
zz=[78.68025,57.68025,-45.32025,-86.31975]
low=[i for ids in rows.values() for i in ids if V[i][:,2].max()>-93.55 and V[i][:,2].min()<87.5]
upper=[i for i,v in V.items() if v[:,1].min()>2.809 and v[:,0].min()<0<v[:,0].max() and any(v[:,2].min()<z+6.66 and v[:,2].max()>z-6.66 and v[:,1].min()<(7.73 if z>0 else 5.38) for z in zz) and np.ptp(v[:,1])>.13]
if __name__=='__main__':
 print(len(low),len(upper))
 for i in upper:
  v=V[i]
  if not(np.allclose(v[::2,1:],v[1::2,1:],atol=.00001) and abs(v[:,0]).min()>6.72):print(i,v.min(0),v.max(0))
 print([(i,np.ptp(V[i][:,1])) for i in upper if V[i][:,1].max()>7.75])
 print([(i,V[i][:,0].min()) for i in low if not np.allclose(V[i][::2,1:],V[i][1::2,1:])])

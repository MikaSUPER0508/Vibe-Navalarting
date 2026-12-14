import sys
sys.path.insert(0,'work/工作07_5000/forward');from probe import *
r=np.load(ROOT/'work/schlieffen_v17_upper/reference.npz');log=[]
for k in r:
 if not ('midfront_254' in k or 'midback_59' in k):continue
 t=r[k];verts,inv=np.unique(t.reshape(-1,3).round(4),axis=0,return_inverse=True); ix=inv.reshape(-1,3);lab=list(range(len(verts)))
 def find(a):
  while a!=lab[a]:lab[a]=lab[lab[a]];a=lab[a]
  return a
 for a,b,c in ix:lab[find(b)]=find(a);lab[find(c)]=find(a)
 labs=np.array([find(a) for a in ix[:,0]])
 for c in np.unique(labs):
  tt=t[labs==c];pp=tt.reshape(-1,3);lo=pp.min(0);hi=pp.max(0); dx,dy,dz=hi-lo
  if lo[1]<7 or hi[1]>34 or max(abs(lo[0]),abs(hi[0]))>13 or lo[0]<-.1 or lo[2]<-18 or hi[2]>52 or min(dx,dz)<.010 or dy<.40:continue
  fmt=lambda vec:','.join('%.2f'%q for q in vec);log.append((k,int(c),len(tt),lo.tolist(),hi.tolist()));
  if max(dx,dz)>2 and (min(dx,dz)<.5 or max(dx,dz)>4) and dy>.55:print(k[-4:],c,len(tt),fmt(lo),fmt(hi))
(D/'components.json').write_text(json.dumps(log),encoding='utf8')

from inspect_v24 import *
_,_,by,_=read_parts(SNAP)
for i,p in by.items():
 if p.get('id') not in ('0','701'):continue
 c=vec(p)
 if not (-4<c[0]<4 and 13.85<c[1]<18 and 10<c[2]<23):continue
 v,f=ng.mesh(p);lo,hi=v.min(0),v.max(0)
 if abs(c[0])<.1 and 13.5<=lo[2]<=19.0 or lo[2]<18.5 and hi[2]>15.8 and (hi[1]-lo[1]<.4 or abs(c[0])<.35):
  print(i,col(p),p.get('id'),lo.round(5).tolist(),hi.round(5).tolist(),c.round(5).tolist())

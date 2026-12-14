from info import *
def scan(c):
 m=survey_mesh(c);faces=[]
 for i,(t,l,h) in m.items():
  if h[1]<7.8 or c[i].get('id') not in ('701','0','789','1109'):continue
  for a in t:
   n=np.cross(a[1]-a[0],a[2]-a[0]);d=np.linalg.norm(n)
   if d<.00001:continue
   n/=d
   if abs(n[1])>.01:continue
   faces.append((i,a,n,a.min(0),a.max(0)))
 ns=np.array([a[2] for a in faces]);ls=np.array([a[3] for a in faces]);hs=np.array([a[4] for a in faces])
 pairs=Counter()
 for j,(i,a,n,l,h) in enumerate(faces):
  if m[i][2][1]-m[i][1][1]>.45:continue
  for k in np.where(((hs+.0001>=l)&(ls-.0001<=h)).all(1)&(ns@n>.999999))[0]:
   b,v=faces[k][:2]
   if b==i or max(abs((v-a[0])@n))>.0002:continue
   ax=[np.argmin(abs(n[[0,2]]))*2,1]
   area=Polygon(a[:,ax]).intersection(Polygon(v[:,ax])).area
   if area>1e-6:pairs[i,b]+=area
 return pairs
if __name__=='__main__':
 pairs=scan(p);print(len(pairs));print(Counter((color(p[i]),color(p[b]),round(xyz(p[i])[1],2)) for i,b in pairs));print(pairs.most_common(12))
if __name__=='__main__':open('pairs.json','w').write(json.dumps(list(pairs)))


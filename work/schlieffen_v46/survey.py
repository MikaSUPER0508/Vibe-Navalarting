from info import *
pa={int(k):v for k,v in json.load(open('../schlieffen_v45/patches.json')).items()}
centers=[78.68025,57.68025,-45.31975,-86.31975]
for z in centers:
 d=Counter()
 for i,u in p.items():
  if u.get('id')!='701' or i in pa:continue
  x,y,Z=xyz(u)
  if abs(x)>8 or y<5 or abs(Z-z)>8:continue
  v=verts(u);a=np.hypot(v[:,0],v[:,2]-z)
  if a.min()>3 and a.max()<8:
   d[(round(min(a),3),round(max(a),3),round(min(v[:,1]),3),round(max(v[:,1]),3),color(u))]+=1
 print(z,d.most_common(4))
for i in [270317,270353,270389,270425]:print(i,verts(p[i])[[0,2,4,6]])
print(Counter(j//36 for j,s,k in pa.values() if 270310<=j<270465))

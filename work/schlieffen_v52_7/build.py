from hydro import *
import hashlib
ids=list(range(277929,277947))
low=list(range(277914,277924))
upper=ids.copy()
ids+=low
def volume(i):return bounds(p[i])[2]
delta={i:(-60 if i in low else 50 if i>=277935 else 0) for i in ids}
offset=-sum(xyz(p[i])*delta[i] for i in ids)/sum(volume(i)+delta[i] for i in upper)
initial=calibrated(p);m=initial['mass']
a=arr(p);remain=arr({i:u for i,u in p.items() if i not in ids})
required=m-wet(remain,.8).sum()-sum(volume(i)+delta[i] for i in low)
print('need',required)
def solve(func,lo,hi,target):
 assert func(lo)<target<func(hi),(func(lo),func(hi),target)
 for _ in range(48):
  mid=(lo+hi)/2
  if func(mid)<target:lo=mid
  else:hi=mid
 return mid
def make(i):
 u=clone(p[i])
 if i in low:
  v=verts(p[i]);v[:,1]=-4.68+(v[:,1]+4.68)*(1+delta[i]/volume(i))
  for pre,pt in zip(ng.PRE,v-xyz(u)):
   u.find('vertexData').set(pre+'y',format(pt[1],'.12f'))
  return u
 j=i-ids[0];row=j//6
 y=4.3+row*.46
 vol=volume(i)+delta[i]
 width,length,t=8.35,41.90,.18
 x=(j%3-1)*8.41;z=(-15 if j%6<3 else 27)
 half=(y-.8)/(1-2*required/sum(bounds(p[k])[2] for k in ids[:6])) if row==0 else (y-.8-.20)
 def geom(yaw):
  c=np.cos(yaw);s=np.sin(yaw)
  L=length*c+width*s
  tilt=np.arcsin((half*2-t)/L)/2
  ct=np.cos(tilt);st=np.sin(tilt)
  return (width*c+length*s)*(t*ct+L*st)*(L*ct+t*st),tilt
 yaw=solve(lambda h:geom(h)[0],0,np.pi/4,vol)
 tilt=geom(yaw)[1]
 for k,b in zip('xyz',np.degrees([tilt,yaw,0])):u.find('rotation').set(k,format(b,'.10f'))
 pivot=xyz(p[i])+offset
 pivot[0]*=(29.536130377385-24.54220551)/8.41
 for k,b in zip('xyz',pivot):u.find('position').set(k,str(b))
 shape=np.array([[xx,yy,zz] for zz in (1,-1) for yy in (-1,1) for xx in (-1,1)])*[width/2,t/2,length/2]+[x,y,z]
 local=(shape-xyz(u))@ng.rotation(u.find('rotation'))
 for pre,v in zip(ng.PRE,local):
  for k,val in zip('xyz',v):u.find('vertexData').set(pre+k,format(val,'.11f'))
 assert np.abs(verts(u)-shape).max()<1e-8
 return u
raw=src.read_bytes().decode()
for i in ids:
 u=make(i)
 start=raw.index('<part id="701" instanceId="'+str(i)+'"')
 end=raw.index('</part>',start)+7
 raw=raw[:start]+ET.tostring(u,encoding='unicode').rstrip()+raw[end:]
out=W/'Schlieffen_V52.7.na';out.write_bytes(raw.encode())
rr=Revision(out);q=rr.parts
assert rr.group==r.group and q.keys()==p.keys()
final=calibrated(q)
b=arr(q)
for h,tbl,dat in [('old',a,initial),('new',b,final)]:
 dat['wl']=line(tbl,dat['mass'])
 dat['wet_target']=wet(tbl,.8).sum()
 np.savetxt(W/(h+'.txt'),tbl[tbl[:,2]>0],fmt='%.12g')
 print(h,dat)
print([bounds(q[i]) for i in ids[::6]])
print('range',[(mass,line(b,mass)) for mass in [50000,50160,50532]])
assert all(abs(initial[k]-final[k])<.005 for k in ['mass','volume','hp'])
assert max(np.linalg.norm(np.subtract(final[k],initial[k])) for k in ['cm','cb'])<1e-6
assert abs(final['wl']-.8)<.001
n=0;fixed=[];panels=[]
for i,u in q.items():
 if i not in ids:assert ET.tostring(u)==ET.tostring(p[i])
 else:
  if i in upper:assert np.max(np.abs(verts(u)-verts(p[i])))<1e-7
  assert u.attrib==p[i].attrib
  for tag in ['armor','color','scale']:assert u.find(tag).attrib==p[i].find(tag).attrib
 if u.get('id')!='701':continue
 v=verts(u);gap=v[:4].mean(0)-v[4:].mean(0);normal=np.cross(v[3]-v[0],v[2]-v[1])
 assert gap[2]>0 and normal[2]*(normal@gap)>0
 n+=1
 if i in ids:panels.append(v)
 else:fixed.append(v)
fixed=np.vstack(fixed)
for i,v in zip(ids,panels):
 for point in np.vstack((verts(p[i]),v)):
  assert np.linalg.norm(fixed-point,axis=1).min()>.001
 for w in panels:
  if w is not v:assert max(np.maximum(w.min(0)-v.max(0),v.min(0)-w.max(0)))>.001
assert np.allclose(verts(q[277001])[:,1].mean(),.26)
sha=lambda t:hashlib.sha256(t.read_bytes()).hexdigest()
(W/'check.json').write_text(json.dumps(dict(source=str(Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Schlieffen_V52.6.na'),source_sha=sha(src),sha=sha(out),parts=len(q),groups=len(rr.group),front701=n,changed=ids,before=initial,after=final),indent=2))
print(n,len(q),sha(out))


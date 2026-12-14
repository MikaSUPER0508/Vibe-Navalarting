from pathlib import Path
import os,sys,re,hashlib
D4=Path(__file__).resolve().parent
os.chdir(D4.parent/'schlieffen_v52_3')
sys.path.insert(0,os.getcwd())
from current import *
src=D4/'input.na'
out=D4/'Schlieffen_V52.4.na'
r=Revision(src);p=r.parts
before=calibrated(p)
ids=list(map(int,json.load(open('audit.json'))['pivot_changes']))
def y(i):return float(xyz(p[i])[1])
def vol(i):return float(stats(p[i],spec)[1])
def grade(i):return p[i].find('armor').get('value')
moves={i:round(y(i)-.292,6) for i in ids if .51<=y(i)<=.552}
moves[277929]=.272
assert len(moves)==23
for g in ('12','32'):
 pool=[i for i in ids if i not in moves and grade(i)==g]
 d=sum(vol(i)*(y(i)-a) for i,a in moves.items() if grade(i)==g)/sum(map(vol,pool))
 for i in pool:moves[i]=y(i)+d
raw=src.read_bytes().decode()
for i,dest in moves.items():
 u=p[i];assert u.get('id')=='701'
 start=raw.index('<part id="701" instanceId="'+str(i)+'"')
 end=raw.index('</part>',start)
 a=raw[start:end]
 shift=(np.array([0.,dest-y(i),0.])@ng.rotation(u.find('rotation')))/xyz(u,'scale')
 for prefix in ng.PRE:
  for axis,delta in zip('xyz',shift):
   if abs(delta)<1e-12:continue
   key=prefix+axis
   z=u.find('vertexData').get(key)
   a=a.replace(f' {key}="{z}"',f' {key}="{float(z)-delta:.12f}"')
 a=re.sub(r'(<position [^>]* y=")[^"]+',lambda m:m[1]+format(dest,'.10f'),a)
 raw=raw[:start]+a+raw[end:]
out.write_bytes(raw.encode())
def check(out):
 rr=Revision(out);q=rr.parts
 assert r.group==rr.group and p.keys()==q.keys()
 after=calibrated(q)
 worst=0;bad=[];n=0
 for i,u in q.items():
  if i not in moves:assert ET.tostring(p[i])==ET.tostring(u)
  if u.get('id')!='701':continue
  n+=1
  v=verts(u);w=verts(p[i])
  worst=max(worst,float(np.linalg.norm(v-w,axis=1).max()))
  gap=v[:4].mean(0)-v[4:].mean(0)
  normal=np.cross(v[3]-v[0],v[2]-v[1])
  if gap[2]<=0 or normal[2]*(normal@gap)<=0:bad.append(i)
 delta={k:(np.asarray(after[k])-before[k]).tolist() for k in after}
 print(before,after,delta,worst,n,len(bad),bad[:15])
 assert worst<1e-7 and abs(after['wl']-.26)<.001
 assert max(abs(delta[k]) for k in ['mass','volume','hp'])<.01
 assert np.max(np.abs([delta['cm'],delta['cb']]))<1e-5
 def sha(x):return hashlib.sha256(x.read_bytes()).hexdigest()
 report=dict(source=str(Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Schlieffen_V52.3.na'),source_sha=sha(src),sha=sha(out),parts=len(q),groups=len(r.group),count701=n,front_review=bad,vertex_error=worst,before=before,after=after,delta=delta,moves={i:[y(i),a] for i,a in moves.items()})
 (D4/'check.json').write_text(json.dumps(report,indent=2))
check(out)
assert not json.loads((D4/'check.json').read_text())['front_review']
q=Revision(out).parts
keys=[i for i in p if p[i].get('id')=='701']
a=np.vstack([verts(p[i]) for i in keys]);b=np.vstack([verts(q[i]) for i in keys])
order=a[:,0].argsort();xs=a[order,0]
dist=[]
for j,i in enumerate(keys):
 if i not in moves:continue
 for k in range(j*8,j*8+8):
  x=a[k,0];ix=order[xs.searchsorted(x-.001):xs.searchsorted(x+.001,'right')]
  ix=ix[(ix//8!=j)&(np.linalg.norm(a[ix]-a[k],axis=1)<=.001)]
  dist.extend(np.linalg.norm(b[ix]-b[k],axis=1))
print(len(dist),max(dist))
assert max(dist)<=.001
f=D4/'check.json';data=json.loads(f.read_text());data.update(seam_checks=len(dist),max_seam_m=max(dist))
f.write_text(json.dumps(data,indent=2))

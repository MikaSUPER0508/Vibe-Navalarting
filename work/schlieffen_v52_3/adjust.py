from dock_delta import *
import json
source=Path('input.na')
out=Path('Schlieffen_V52.3.na')
assert hashlib.sha256(r.raw).hexdigest()=='edd40522cf5344ff826370d527984fc06806110309fb2f21e31b2850e6c7017e'
trim=json.load(open('../schlieffen_v52_2/Schlieffen_V52.2_check.json',encoding='utf8'))['trim']
armor=set(map(int,json.load(open('../schlieffen_v49/Schlieffen_V49_check.json',encoding='utf8'))['box']))&p.keys()
anchor=[50000,158897,78001]
def volume(i):return float(stats(p[i],spec)[1])
def y(i):return float(xyz(p[i])[1])
def curve(parts):
 _,pos,m,v=rows(parts,spec,[])
 return displacement_curve(pos[:,1],v)
def sweep(parts):
 h,x=curve(parts)
 return {str(i):float(np.interp(i,h,x)) for i in [-3.7,.50,.51,.52,.53,.54,.55,.56,.57,.58,.59,.60]}
def pivot(i,dest):
 assert i not in armor and i not in r.edits
 u=clone(p[i]);dy=dest-y(i)
 u.find('position').set('y',format(dest,'.8f'))
 offset=(np.array([0.,dy,0.])@ng.rotation(u.find('rotation')))/xyz(u,'scale')
 t=u.find('vertexData')
 for prefix in ng.PRE:
  for a,b in zip('xyz',offset):
   if abs(b)>1e-11:t.set(prefix+a,format(float(t.get(prefix+a))-b,'.9f'))
 assert np.max(np.linalg.norm(verts(u)-V[i],axis=1))<.000001
 r.edits[i]=u
floats=trim[:10]
solid=[196,197,203,227,229,230,232,256,257,258,259,260]
low=[i for i in V if p[i].find('armor').get('value')=='32' and -7.52<y(i)<-4.6 and abs(xyz(p[i])[2])<73]
# distribute waterline keys; preserve moments within each density class
key=[n for pair in zip(solid,floats) for n in pair]
key.extend(solid[10:])
for i,h in zip(key,np.linspace(.510,.552,len(key))):pivot(i,h)
def compensate(first,second):
 change=sum(volume(i)*(float(xyz(r.edits[i])[1])-y(i)) for i in first)
 dy=-change/sum(map(volume,second))
 for i in second:pivot(i,y(i)+dy)
compensate(solid,low)
pivot(trim[15],.592)
compensate(floats+[trim[15]],trim[16:])
assert not armor.intersection(r.edits)
r.details.update(anchor=anchor,old=sweep(p),new=sweep(p|r.edits))
f=r.commit(out)
assert len(f)==len(p)
rr=Revision(out)
assert r.group==rr.group
delta=predict(p,f,anchor)
err=max(np.linalg.norm(verts(f[i])-V[i],axis=1).max() for i in r.edits)
assert err<.000001
for i in r.edits:
 assert p[i].attrib==f[i].attrib
 for k in ['rotation','scale','armor','color']:assert p[i].find(k).attrib==f[i].find(k).attrib
before,after=measure(p),measure(f)
moments=[]
for k in [2,3]:
 def center(data):return np.average(data[1],weights=data[k],axis=0)
 moments.append((center(after)-center(before)).tolist())
assert np.max(np.abs(moments))<.00001
h,x=curve(f)
sensitivity={str(t):float(np.interp(t,x,h)) for t in (38000,39779,42500,45000,47500,50000,51000,53000)}
print(r.details['old'],r.details['new'],sensitivity,delta,err,moments)
assert all(.5<t<.6 for t in sensitivity.values())
assert max(abs(t) for t in delta['delta'])<.1
Path('audit.json').write_text(json.dumps(dict(dock=delta,centers_change=moments,max_vertex_error=err,sensitivity=sensitivity,old=sweep(p),new=sweep(f),pivot_changes={i:[y(i),float(xyz(f[i])[1])] for i in r.edits}),indent=2))


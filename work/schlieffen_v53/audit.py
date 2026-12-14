from inside import *
import hashlib
sha=lambda f:hashlib.sha256(Path(f).read_bytes()).hexdigest()
def groups(f):return [(g.get('name'),g.get('primary'),g.get('hotkey'),list(map(int,g.get('ids').split(',')))) for g in ET.parse(f).find('ship/partGroups')]
def audit(file):
 parts=read(file);count=0
 for i,u in parts.items():
  if i not in p:assert u.get('ignorePhysics')=='true'
  if u.get('id')=='701':
   v,f=ng.mesh(u);gap=v[:4].mean(0)-v[4:].mean(0);normal=np.cross(v[3]-v[0],v[2]-v[1])
   assert gap[2]>0 and normal[2]*(normal@gap)>0 and ng.volume(v,f)>0,i
   count+=1
 for a,b in zip(groups(src),groups(file),strict=True):
  assert a[:3]==b[:3] and a[3]==[i for i in b[3] if i in p] and set(b[3])<=parts.keys()
 assert set(parts)-p.keys()==set(groups(file)[-1][3])-set(groups(src)[-1][3])
 return dict(sha=sha(file),parts=len(parts),front701=count,added=len(parts)-len(p),groups=len(groups(file)))
if __name__=='__main__':
 for i in p.keys()-set(tags['edits']):assert ET.tostring(p[i])==ET.tostring(q[i])
 for i in tags['edits']:
  for tag in ('armor','color'):assert p[i].find(tag).attrib==q[i].find(tag).attrib
 adj={int(i):v for i,v in json.load(open('contacts.json')).items()};known=set(p)
 for _ in range(10):known.update(i for i in kind if set(adj[i])&known)
 assert known==set(q)
 for i in tags['tags']['rails']:
  t=T[i].reshape(-1,3);feet=np.unique(t[t[:,1]<5.473].round(5),axis=0)
  for a in np.array_split(feet[feet[:,2].argsort()],4):
   c=a.mean(0);deck=next(j for j in adj[i] if kind.get(j)=='platform')
   assert abs(ng.ray_hits(c+[0,.07,0],[0,-1,0],T[deck])[0]-.07)<.001
 for i,u in q.items():
  if u.get('id') in ('1252','313','1074'):
   assert not inside(xyz(u)+[0,.26,0]) and adj[i],i
 report=audit(out);report.update(source=str(Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Schlieffen_V52.7.na'),input_sha=sha(src),obj=sha('../schlieffen_v4/Source.obj'),obj_scale=15,platforms=[9095,9096],rail_feet=16,wall_windows=16,old_vents=39,restored=[276569,276570])
 print(report);Path('check.json').write_text(json.dumps(report,indent=2))

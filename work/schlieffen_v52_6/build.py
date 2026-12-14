from survey import *
import hashlib,json
sha=lambda path:hashlib.sha256(Path(path).read_bytes()).hexdigest()
src=Path('input.na');out=Path('Schlieffen_V52.6.na')
raw=src.read_bytes()
new=[]
for i in (181,182):
 u=p[i];o=xyz(u);d=ng.rotation(u.find('rotation'))[:,1]
 new.append(ng.make_round_hull(max(p)+len(new)+1,o,.600,o+d*.52,.664,color=u.find('color').get('hex'),armor=16,decimals=9))
def encode(u):
 ET.indent(u,'  ',level=2)
 return b'    '+ET.tostring(u).replace(b'\n',b'\r\n')+b'\r\n'
add=b''.join(map(encode,new))
pos=raw.index(b'    <partGroups>')
out.write_bytes(raw[:pos]+add+raw[pos:])
q=load(out)
assert out.read_bytes().replace(add,b'')==raw and len(q)==len(p)+2
assert all(ET.tostring(q[i])==ET.tostring(u) for i,u in p.items())
n=0
for i,u in q.items():
 if u.get('id')!='701':continue
 n+=1
 v,f=ng.mesh(u);gap=v[:4].mean(0)-v[4:].mean(0)
 normal=np.cross(v[3]-v[0],v[2]-v[1])
 assert gap[2]>0 and normal[2]*(normal@gap)>0
records=[]
for i,j in zip([181,182],sorted(q.keys()-p.keys())):
 u=q[j];o=xyz(q[i]);R=ng.rotation(q[i].find('rotation'));d=R[:,1]
 v,f=ng.mesh(u);local=(v-o)@R
 ends=[]
 for h,radius in [(0,.6),(.52,.664)]:
  w=local[np.abs(local[:,1]-h)<1e-6]
  assert len(w)>=24
  radii=np.linalg.norm(w[:,[0,2]],axis=1)
  assert max(abs(radii[radii>.01]-radius))<.000001
  ends.append((o+h*d).tolist())
 assert ng.volume(v,f)>0
 body=ng.mesh(q[5535]);tri=body[0][body[1]]
 ds=[]
 for a in np.vstack([ring(rad,48) for rad in [0,.2,.4,.55,.664]]):
  x=o+d*.52+R@a
  ds.append([contact(tri,x,d),contact(tri,x,-d)])
 print(i,ends,np.nanmin(ds,axis=0),np.isfinite(ds).all(1).sum() if isinstance(ds,np.ndarray) else np.isfinite(ds).all(axis=1).sum())
 assert np.isfinite(ds).all() and np.min(ds)>.025
 for a in ring(.58,48):assert abs(contact(blade,[0,1,0]+a,[0,-1,0])-1)<.0001
 records.append(dict(blade=i,base=j,ends=ends,volume=ng.volume(v,f)))
print(len(q),n,sha(out))
Path('check.json').write_text(json.dumps(dict(source=str(Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Schlieffen_V52.5.na'),sha_input=sha(src),sha_output=sha(out),obj=sha('../schlieffen_v4/Source.obj'),scale=15,components=[177,178,279,280],count=len(q),front701=n,groups=len(ET.parse(out).findall('ship/partGroups/group')),added=records),indent=2))


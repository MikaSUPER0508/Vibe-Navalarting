from pathlib import Path
import collections,json,hashlib,sys,xml.etree.ElementTree as E,copy
import numpy as np
sys.path.insert(0,'work/tools')
from native_io import element,read701,F
D=Path('work/v23')
shift=np.array([0,-5.808002,.7892512])
vertices=[]; fs=[]; materials=[]; objects=[]; material=''; obj=''
src='\n'.join(q.read_text('utf8').rstrip('\n') for q in sorted(D.glob('src*.txt')))
assert len(src.splitlines())==55211
for line in src.splitlines():
 a=line.split()
 if not a:continue
 if a[0]=='v':vertices.append(list(map(float,a[1:4])))
 elif a[0]=='o':obj=a[1]
 elif a[0]=='usemtl':material=a[1]
 elif a[0]=='f':
  ind=[int(w.split('/')[0]) for w in a[1:]];ind=[i-1 if i>0 else len(vertices)+i for i in ind]
  for k in range(1,len(ind)-1):
   fs.append([ind[0],ind[k],ind[k+1]]);materials.append(material);objects.append(obj)
v=np.array(vertices)+shift;fs=np.array(fs);tr=v[fs]
# Classify connected surfaces before clipping, so no fragment of the surrounding ship is copied.
_,inv=np.unique(np.round(v,5),axis=0,return_inverse=True);parent=list(range(len(v)))
def root(i):
 while i!=parent[i]:parent[i]=parent[parent[i]];i=parent[i]
 return i
for a,b,c in inv[fs]:
 a,b,c=map(root,(a,b,c));parent[b]=parent[c]=a
components=collections.defaultdict(list)
for i,ids in enumerate(fs):components[root(inv[ids[0]])].append(i)
selected=[];component={}
for ix in components.values():
 lo=tr[ix].min((0,1));hi=tr[ix].max((0,1))
 if lo[0]>=-8 and hi[0]<=8 and lo[1]>=-.01 and hi[1]<41 and lo[2]>=-16 and hi[2]<=18:
  selected.extend(ix);component.update(dict.fromkeys(ix,ix[0]))
cross=np.cross(tr[:,1]-tr[:,0],tr[:,2]-tr[:,0]);area=np.linalg.norm(cross,axis=1);norm=cross/np.maximum(area[:,None],1e-20)
faces=[];seen=set()
for i in sorted(selected):
 key=tuple(sorted(inv[fs[i]]))
 if area[i]>1e-8 and key not in seen:faces.append(i);seen.add(key)
edges=collections.defaultdict(list)
for i in faces:
 ids=inv[fs[i]]
 for a,b in zip(ids,np.roll(ids,-1)):edges[tuple(sorted((a,b)))].append(i)
pairs={}
for adj in edges.values():
 if len(adj)!=2:continue
 a,b=adj
 if a in pairs or b in pairs or materials[a]!=materials[b] or norm[a]@norm[b]<.999999999:continue
 u=np.unique(np.round(np.r_[tr[a],tr[b]],7),axis=0)
 if len(u)!=4:continue
 center=u.mean(0);x=u[0]-center;x/=np.linalg.norm(x);y=np.cross(norm[a],x);u=u[np.argsort(np.arctan2((u-center)@y,(u-center)@x))]
 turns=[np.cross(u[(i+1)%4]-u[i],u[(i+2)%4]-u[(i+1)%4])@norm[a] for i in range(4)]
 polyarea=np.linalg.norm(np.cross(u[1]-u[0],u[2]-u[0]))+np.linalg.norm(np.cross(u[2]-u[0],u[3]-u[0]))
 if min(turns)>1e-8 and abs(polyarea-area[a]-area[b])<1e-8:pairs[a]=(b,u);pairs[b]=(a,u)
base=Path('outputs/St_Vincent_V22_OBJ.na')
tree=E.parse(base);s=tree.find('ship');pg=s.find('partGroups');window_ids=set(next(g for g in pg if g.get('hotkey')=='3').get('ids').split(','))
oldwindows=[e for e in s.findall('part') if e.get('instanceId') in window_ids]
for e in s.findall('part'):s.remove(e)
s.remove(pg)
groups=collections.defaultdict(list);expected={};handled=set();nid=10000
for i in faces:
 if i in handled:continue
 if i in pairs:j,q=pairs[i];handled.add(j)
 else:q=np.r_[tr[i],tr[i,-1:]]
 handled.add(i)
 y=q[:,1].mean();category=('Mast' if y>32.21 else 'Upper platform' if y>24 else 'Upper bridge' if y>=20.13 else 'Middle bridge' if y>=14.9 else 'Lower deck' if y>=10.12 else 'Base')
 black=materials[i].startswith('0A09')
 # Keep the OBJ face on the exact exterior plane. The small inward offset gives a native closed part.
 b=q-norm[i]*.002
 w=[q[0],q[1],b[0],b[1],q[3],q[2],b[3],b[2]]
 e=element(dict(v=w,label=str(i),color='101719' if black else '89949B'),nid);s.append(e)
 expected[nid]=q.copy();groups[category].append(nid);nid+=1
for e in oldwindows:s.append(e);groups['Window details'].append(int(e.get('instanceId')))
pg=E.SubElement(s,'partGroups')
for k,(name,ids) in enumerate(groups.items(),1):E.SubElement(pg,'group',name=name,hotkey=str(k),primary=str(ids[0]),ids=','.join(map(str,ids)))
assert handled==set(faces)
out=Path('outputs/St_Vincent_V23_OBJ.na');tree.write(out,encoding='utf-8')
parts=E.parse(out).findall('./ship/part');maxerr=0.;draw=[]
for e in parts:
 key=int(e.get('instanceId'));w=read701(e)
 if key in expected:maxerr=max(maxerr,np.linalg.norm(expected[key][:,None]-w[None,:],axis=2).min(1).max())
 draw.extend(w[F])
assert maxerr<.00003 and len(set(int(e.get('instanceId')) for e in parts))==len(parts)
assert set(map(int,[e.get('instanceId') for e in parts]))==set(j for ids in groups.values() for j in ids)
report=dict(input=str(base),parts=len(parts),obj_triangles=len(fs),selected_nonduplicate_triangles=len(faces),source_surface_parts=len(expected),retained_window_parts=len(oldwindows),coverage_area_m2=float(area[faces].sum()/2),max_outer_vertex_error_m=maxerr,groups={k:len(val) for k,val in groups.items()},sha256=hashlib.sha256(out.read_bytes()).hexdigest())
print(json.dumps(report));(D/'validation.json').write_text(json.dumps(report,indent=2));np.savez_compressed(D/'compare.npz',source=tr[faces],result=np.array(draw))


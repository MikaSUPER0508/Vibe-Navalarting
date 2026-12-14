import json,sys,re,collections,xml.etree.ElementTree as E
from pathlib import Path
import numpy as np
sys.path.insert(0,'work/tools')
from native_io import element,read701
tree=E.parse('work/v21/input.na');ship=tree.find('ship')
parts={int(e.get('instanceId')):e for e in ship.findall('part')}
meta=json.load(open('work/seams_v17/parts.json',encoding='utf8'))
rings=json.load(open('work/seams_v17/upper/rings.json'))
obj=np.array([list(map(float,l.split()[1:4])) for l in open('work/group8_v15/reference.obj',encoding='utf-8-sig') if l.startswith('v ')])+[0,-5.808002,.7892512]
rep={};groups=collections.defaultdict(list);n=5000
def insert(i,v,j):
 e=parts[i];q=element(dict(v=v,label=str(j),color=e.find('color').get('hex')),j)
 for tag in ('color','armor'):q.find(tag).attrib.update(e.find(tag).attrib)
 ship.insert(0,q);return q
for p in meta:
 i=p['instanceId'];c=p['category']
 if i not in parts:continue
 if c=='v17_coherent_sill_body':
  tier,side=map(int,re.search(r'tier(\d+) coherent side(-?\d+)',p['label']).groups());groups[tier,side].append(i)
 elif c=='v17_source_cap_facet':
  v=read701(parts[i]);side=np.sign(v[:,0].mean())
  # Opposite vertices differ by the old 0.8 m inward extrusion.
  outer=[u for u in v if min(np.linalg.norm(obj-u,axis=1))<.00012]
  assert len(outer)>=3
  for j,u in enumerate(v):
   q=u+[side*.8,0,0]
   if min(np.linalg.norm(outer-q,axis=1))<.0002:v[j]=q-[side*.035,0,0]
  ship.remove(parts[i]);insert(i,v,i)
 elif c=='bridge_v9_aligned_apron':
  ship.remove(parts[i]);rep[i]=[]
 elif c=='v17_shared_ring_platform':
  v=read701(parts[i]);v[:,0]-=np.sign(v[:,0].mean())*.035
  ship.remove(parts[i]);insert(i,v,i)
for (tier,side),ids in groups.items():
 ring=np.array(rings[str(tier)]);xmin=[3.1965,3.345,4.1085][tier-1]
 lo,hi=[(10.176,15.777),(17.4365,18.4965),(20.139,21.2985)][tier-1]
 made=[]
 cap=[]
 if tier<3:
  faces=json.load(open('work/seams_v17/upper/source_cap_faces.json'))[tier-1]['faces'];pts=np.unique(np.round([q for f in faces for q in f['v'] if q[0]>0],5),axis=0);cap=pts[pts[:,1]<pts[:,1].max()-.0001];cap=cap[np.argsort(cap[:,2])]
 for a,b in zip(ring,ring[1:]):
  # Omit closure planes introduced by clipping the OBJ section to its extraction box.
  if abs(a[1]-b[1])<1e-7 or max(a[0],b[0])<xmin+.001:continue
  cuts=[0.,1.]
  if len(cap):cuts+= [(q[2]-a[1])/(b[1]-a[1]) for q in cap if min(a[1],b[1])+.0001<q[2]<max(a[1],b[1])-.0001]
  pp=[a+(b-a)*u for u in sorted(cuts)]
  for l,r in zip(pp,pp[1:]):
   def top(q):
    x,z=q
    if len(cap) and cap[0,2]-.0001<=z<=cap[-1,2]+.0001:
     return [side*np.interp(z,cap[:,2],cap[:,0]),np.interp(z,cap[:,2],cap[:,1]),z]
    return [side*x,hi,z]
   v=np.array([top(l),top(r),[side*l[0],lo,l[1]],[side*r[0],lo,r[1]]])
   insert(ids[0],np.vstack([v,v-[side*.035,0,0]]),n);made.append(n);n+=1
 for i in ids:ship.remove(parts[i]);rep[i]=made
for g in ship.find('partGroups'):
 ids=list(dict.fromkeys(j for a in g.get('ids').split(',') for j in rep.get(int(a),[int(a)])))
 g.set('ids',','.join(map(str,ids)))
 if int(g.get('primary')) not in ids:g.set('primary',str(ids[0]))
out=Path('outputs/St_Vincent_V21_OBJ.na');tree.write(out,encoding='utf8')
# XML encoding spelling required by XML readers for non-ASCII metadata.
tree.write(out,encoding='utf-8')
s=E.parse(out).find('ship');ids=[e.get('instanceId') for e in s.findall('part')]
assert len(set(ids))==len(ids)<=1000
assert all(set(g.get('ids').split(','))<=set(ids) for g in s.find('partGroups'))
print('parts',len(ids),'shells',n-5000)

from native_io import F
def intersections(path,y,z):
 hits=[]
 for e in E.parse(path).findall('./ship/part'):
  if e.get('id')!='701':continue
  v=read701(e)
  for a,b,c in v[F]:
   M=np.array([b[1:]-a[1:],c[1:]-a[1:]]).T
   if abs(np.linalg.det(M))<1e-9:continue
   u,w=np.linalg.solve(M,[y-a[1],z-a[2]])
   if u>=0 and w>=0 and u+w<=1:
    x=a[0]+u*(b[0]-a[0])+w*(c[0]-a[0])
    if abs(x)<7:hits.append(round(x,3))
 return sorted(set(hits))
for y in [16.55,19.15,21.65]:
 print(y,intersections(out,y,-.5))

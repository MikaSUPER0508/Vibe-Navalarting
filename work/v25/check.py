from pathlib import Path
exec(Path('work/v24/base.py').read_text().split('tree=E.parse')[0])
from native_io import F
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs');from shapely.geometry import Polygon

out=Path('outputs/St_Vincent_V25_Lite.na')
tree=E.parse(out);s=tree.find('ship');p={int(e.get('instanceId')):e for e in s.findall('part')};w={i:get(e) for i,e in p.items()};rm=set()
for i,v in w.items():
 if i<45000:continue
 for ix in [[0,1,3,2],[4,5,7,6],[0,4,6,2],[1,5,7,3]]:
  a=v[ix];o=a[0];u=a[1]-o;u=u/np.linalg.norm(u);n=np.cross(u,a[3]-o);n/=max(np.linalg.norm(n),1e-20);b=np.array([u,np.cross(n,u)]);z=Polygon((a-o)@b.T)
  if not z.is_valid or z.area<.00001 or max(abs((a-o)@n))>.00005:continue
  for j,q in w.items():
   if j>=45000 or j<10000 or j in rm:continue
   if abs((q[0]-o)@n)>.00008 or max(abs((q[[0,1,5,4]]-o)@n))>.00008:continue
   if p[j].find('color').attrib!=p[i].find('color').attrib:continue
   qp=Polygon((q[[0,1,5,4]]-o)@b.T)
   if qp.area>1e-7 and z.buffer(.00005).covers(qp):rm.add(j)
for j in rm:s.remove(p[j])
for g in s.find('partGroups'):
 l=[i for i in map(int,g.get('ids').split(',')) if i not in rm];g.set('ids',','.join(map(str,l)));g.set('primary',str(int(g.get('primary')) if int(g.get('primary')) in l else l[0]))
tree.write(out,encoding='utf-8')
s=E.parse(out).find('ship');ids=[int(e.get('instanceId')) for e in s.findall('part')];assert len(ids)==len(set(ids)) and all(set(map(int,g.get('ids').split(',')))<=set(ids) for g in s.find('partGroups'))
print('redundant sides',len(rm),'remaining',len(ids))
source=np.load('work/v23/compare.npz')['source'];d=dict(source=source,result=np.concatenate([get(e)[F] for e in s.findall('part')]))
exec(Path('work/v23/render.py').read_text().replace("d=np.load('work/v23/compare.npz')","").replace('V23 NavalArt save','V25 NavalArt save').replace('outputs/St_Vincent_V23_comparison.png','work/v25/compare.png'))

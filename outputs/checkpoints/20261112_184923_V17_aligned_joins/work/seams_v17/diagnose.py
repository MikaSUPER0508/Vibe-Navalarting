from pathlib import Path
import sys,json,collections,xml.etree.ElementTree as E
import numpy as np
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent
sys.path.insert(0,str(R/'work/tools'));from native_io import read701,F
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs');from shapely.geometry import Polygon
after=len(sys.argv)>1;path=Path(sys.argv[1]) if after else D/'input.na';prefix='after_' if after else ''
meta={p['instanceId']:p for p in json.loads((D/('parts.json' if after else 'input_parts.json')).read_text('utf-8'))};planes=collections.defaultdict(list);risks=[]
for e in E.parse(path).findall('./ship/part'):
 if e.get('id')!='701':continue
 i=int(e.get('instanceId'));v=read701(e);maxdev=0
 for face,t in enumerate(v[F]):
  n=np.cross(t[1]-t[0],t[2]-t[0]);length=np.linalg.norm(n)
  if length<1e-9:continue
  n/=length;maxdev=max(maxdev,float(((v-t[0])@n).max()))
  n*=1 if n[np.argmax(abs(n))]>0 else -1;d=float(n@t[0]);u=np.cross(n,[0,1,0])
  if np.linalg.norm(u)<.01:u=np.cross(n,[1,0,0])
  u/=np.linalg.norm(u);w=np.cross(n,u)
  key=tuple(np.round(n,5))+(round(d,3),)
  planes[key].append((i,t,n,d))
 if maxdev>.0001:risks.append(dict(id=i,category=meta[i].get('category'),max_deviation_m=maxdev,bounds=[v.min(0).tolist(),v.max(0).tolist()]))
overlaps=[]
for k,rows in planes.items():
 if len({r[0] for r in rows})<2:continue
 n=rows[0][2];u=np.cross(n,[0,1,0])
 if np.linalg.norm(u)<.01:u=np.cross(n,[1,0,0])
 u/=np.linalg.norm(u);w=np.cross(n,u);polys=[Polygon(np.c_[t@u,t@w]) for _,t,_,_ in rows]
 for a in range(len(rows)):
  for b in range(a):
   ia,ta,na,da=rows[a];ib,tb,nb,db=rows[b]
   if ia==ib:continue
   if np.cross(ta[1]-ta[0],ta[2]-ta[0])@np.cross(tb[1]-tb[0],tb[2]-tb[0])<0:continue # Opposed faces are normal internal shared contacts.
   overlap=polys[a].intersection(polys[b]).area
   if overlap>.00001:overlaps.append(dict(parts=sorted([ia,ib]),area_m2=overlap,plane_gap_m=abs(da-db),categories=[meta[ia].get('category'),meta[ib].get('category')]))
risks.sort(key=lambda p:p['max_deviation_m'],reverse=True);overlaps.sort(key=lambda p:p['area_m2'],reverse=True)
(D/(prefix+'native_face_risks.json')).write_text(json.dumps(risks,ensure_ascii=False,indent=2),'utf-8');(D/(prefix+'coplanar_overlaps.json')).write_text(json.dumps(overlaps,ensure_ascii=False,indent=2),'utf-8')
print(json.dumps(dict(nonconvex_or_warped_parts=len(risks),coplanar_overlapping_triangle_pairs=len(overlaps),top_risks=risks[:15],top_overlaps=overlaps[:12]),ensure_ascii=False,indent=2))

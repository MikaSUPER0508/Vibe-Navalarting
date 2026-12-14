from pathlib import Path
import sys,pickle,json,xml.etree.ElementTree as E
import numpy as np
D=Path(__file__).parent;W=D.parent
sys.path.insert(0,str(W));import native_geometry as G
SRC=Path('D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work');p=pickle.loads((SRC/'parsed.pkl').read_bytes());V=p['v']*15
cs={g['group']:g['components'] for g in json.loads((D/'components.json').read_text('utf-8'))};ref=json.loads((D/'shaft_profiles.json').read_text('utf-8'))
tree=E.parse(W/'input.na');groups=tree.findall('./ship/partGroups/group');hullids={int(i) for g in groups if g.get('name') in ['Hull structure','Waterline'] for i in g.get('ids').split(',')};tri=[];owner=[]
for e in tree.findall('./ship/part'):
 if int(e.get('instanceId')) not in hullids:continue
 m=G.mesh(e)
 if m is None:continue
 v,f=m
 if v[:,2].max()<-140 or v[:,2].min()>-90 or v[:,1].min()>-2:continue
 tri.extend(v[f]);owner.extend([int(e.get('instanceId'))]*len(f))
T=np.array(tri);owner=np.array(owner)
def ray(o,d):
 e1=T[:,1]-T[:,0];e2=T[:,2]-T[:,0];h=np.cross(d,e2);a=np.einsum('ij,ij->i',e1,h);good=abs(a)>1e-10;inv=np.divide(1,a,out=np.zeros_like(a),where=good);s=o-T[:,0];u=inv*np.einsum('ij,ij->i',s,h);q=np.cross(s,e1);v=inv*(q@d);dist=inv*np.einsum('ij,ij->i',e2,q);good&=(u>=-1e-7)&(v>=-1e-7)&(u+v<=1+1e-7)&(dist>1e-6)
 inds=np.where(good)[0]
 if not len(inds):return None
 i=inds[np.argmin(dist[inds])];return float(dist[i]),int(owner[i])
out=[]
for family,leg,gi,ci in [('outer','inboard',455,53),('outer','upper',455,67),('inner','inboard',63,14),('inner','upper',63,30)]:
 s=ref['families'][family]['symmetric_positive'];axis=np.array(s['toward_bow_axis']);origin=np.array(s['thin_front_center']);f=p['groups'][gi]['faces'][cs[gi][ci]['indices']];v=np.unique(np.round(V[f.ravel()],6),axis=0)
 # Radial span follows source leg's actual XY principal direction.
 _,u=np.linalg.eigh(np.cov(v[:,:2].T));span=np.r_[u[:,-1],0]
 if span[1]<0:span=-span
 chord=axis-span*np.dot(axis,span);chord/=np.linalg.norm(chord);normal=np.cross(span,chord);normal/=np.linalg.norm(normal)
 collar=origin+axis*np.dot(v.mean(0)-origin,axis)
 hit=ray(collar,span)
 result=dict(family=family,leg=leg,group=gi,component=ci,collar_center=collar.tolist(),span_direction=span.tolist(),chord_direction=chord.tolist(),thickness_direction=normal.tolist(),center_hit=hit,source_span_extent=[float((v-collar)@span .min())] if False else [float(((v-collar)@span).min()),float(((v-collar)@span).max())])
 sections=[]
 for t in np.linspace(((v-collar)@span).min()+.03,((v-collar)@span).max()-.03,17):
  points=[]
  for tr in V[f]:
   distances=(tr-collar)@span-t
   for a,b in [(0,1),(1,2),(2,0)]:
    if distances[a]*distances[b]<0:
     q=tr[a]+(tr[b]-tr[a])*distances[a]/(distances[a]-distances[b]);points.append(q)
  if not points:continue
  q=np.array(points);coords=np.column_stack(((q-collar)@chord,(q-collar)@normal));lo=coords.min(0);hi=coords.max(0)
  sections.append(dict(t=float(t),width=float(hi[0]-lo[0]),thickness=float(hi[1]-lo[1]),chord_offset=float((lo[0]+hi[0])/2),normal_offset=float((lo[1]+hi[1])/2)))
 result['sections']=sections;out.append(result)
(D/'support_source_sections.json').write_text(json.dumps(out,indent=2),'utf-8')
for x in out:print(x['family'],x['leg'],'contact',x['center_hit'],'extent',x['source_span_extent']);print([(round(q['t'],2),round(q['width'],2),round(q['thickness'],2),round(q['chord_offset'],2),round(q['normal_offset'],2)) for q in x['sections']])

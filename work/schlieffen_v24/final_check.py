from assemble import *
from collections import Counter
from shapely.geometry import Polygon
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
from v24_common import g

def finalcheck(path):
 _,ship,ps,gps=inspect(path);_,_,base,bg=inspect(start);report={'sha256':sha(path),'baseline':sha(start),'count':len(ps),'baseline_count':len(base)}
 n=Counter(p.get('id') for p in ps.values());bad=[];groupissues=[];areas=[];dups={};minz=1e20;minnormal=1
 for k,group in gps.items():
  ids=member(group);assert len(ids)==len(set(ids));assert set(ids)<=ps.keys() and int(group.get('primary')) in ids
 for i,p in ps.items():
  if p.get('id')=='701':
   v,f=mesh(p);norm=np.cross(v[1]-v[0],v[2]-v[0])+np.cross(v[1]-v[2],v[3]-v[2]);dz=v[:4,2].mean()-v[4:,2].mean();nrm=norm[2]/max(np.linalg.norm(norm),1e-14);vol=volume(v,f);minnormal=min(minnormal,nrm);minz=min(minz,dz)
   if vol<=0 or nrm<=0 or dz<=0:bad.append([i,vol,float(nrm),float(dz)])
   if len(np.unique(v.round(7),axis=0))<8:dups[i]=len(np.unique(v.round(7),axis=0))
   if i not in base and (p.find('color').get('deckType')=='Wooden' or p.find('color').get('hex')=='786A5D') and p.get('ignorePhysics')!='true':areas.append(i)
 for i in (3,40,1417,1418):assert signature(ps[i])==signature(base[i]);
 report.update(part_types=dict(n),bow_red_parts_verified=[3,40,1417,1418],groups=len(gps),bad_701=bad,minimum_forward_coordinate_difference=float(minz),minimum_forward_normal_z=float(minnormal),vertex_count_under_eight=dups,new_wood_with_physics=areas)
 return report
if __name__=='__main__':
 p=Path(sys.argv[1]);res=finalcheck(p);print({k:v for k,v in res.items() if k not in ('part_types','vertex_count_under_eight')});print('duplicated corners',len(res['vertex_count_under_eight']),res['vertex_count_under_eight']);(w/'final_validation.json').write_text(json.dumps(res,indent=2),'utf8')

import sys,json
from pathlib import Path
sys.path.insert(0,str(Path('OUTPUT/Grozovoi_V43').resolve()))
from build_v43 import *
from render_v39 import meshes
from build_v39 import obj,height
from collections import Counter

d=Path('OUTPUT/Grozovoi_V44')
_,ship,p=read(d/'input_live_V43.na')
_,_,archive=read(MODEL)
gm=group_ids(ship); print('hull refs')
for i in gm['Hull Midbody']+gm['Bow Hull']:
 q=p[i]
 if q.get('id')!='701':continue
 v,f=N.mesh(q)
 if abs(v[:,2].max()-53)>.0001 or v[:,1].max()<-4.4 or v[:,1].min()>-3.:
    continue
 print(i,q.find('color').get('hex'),np.unique(v[(abs(v[:,2]-53)<.00002)&(v[:,0]>0)].round(6),axis=0).tolist())
from check_v40 import same_xml
src_diff=[]
for i,a in p.items():
 b=archive[i]
 if a.find('color').attrib!=b.find('color').attrib:src_diff.append((i,'color',a.find('color').attrib,b.find('color').attrib))
 elif a.get('id') in ('0','701') and not same_xml(a,b):
  v,_=N.mesh(a);u,_=N.mesh(b)
  if np.max(abs(v-u))>.002:src_diff.append((i,'position',float(np.max(abs(v-u)))))
print('Live meaningful differences',src_diff[:90])
stock=meshes()
geo={}
fst=np.array([B.xyz(a,'position') for a in p.values()]); ii=np.array(list(p))
for i,a in p.items():
 typ=a.get('id'); pos=B.xyz(a,'position')
 if pos[1]<2.7:continue
 if typ in ('701','0') or typ in stock:
    v,f=B.world_mesh(a,stock)
    geo[i]=(v.min(0),v.max(0),v[f])
    continue
 l=pos-.16; h=pos+.16
 geo[i]=(l,h,None)
rows=[]
audited=('rm060','rm286','rm221','rm295','rm291','rm290','rm214','rm273','cm011','rm008','rm028','rm020','rm254','rm003','rm270','rm070','rm084','rm085','cm029','cm056','rm096','rm281','rm282')
for key,tri in obj().items():
 if not key.startswith(audited):continue
 lo,hi=tri.min((0,1)),tri.max((0,1))
 if lo[1]<2.5:continue
 w=hi-lo;center=(hi+lo)/2
 lower=[]; details=[]
 for i,(a,b,t) in geo.items():
    if np.any(b<lo-.23) or np.any(a>hi+.23):continue
    if t is not None and p[i].get('id') in ('0','701') and (a[1]<=lo[1]+.018 or np.max(b-a)>max(w)*1.5):
        # locate the actual nearest horizontal bearing under the mesh datum
        f=t[(t[:,:,1].min(1)<=lo[1]+.17)&(t[:,:,1].max(1)>=lo[1]-.39)]
        if not len(f): continue
        try:
            y=float(height(f,center[[0,2]])[0])
        except ValueError: continue
        if np.isfinite(y) and lo[1]-.42<y<lo[1]+.18:lower.append((round(y-lo[1],3),i))
    cross=np.maximum(0,np.minimum(hi+.025,b)-np.maximum(lo+.025,a))
    fit=np.linalg.norm((a+b)/2-center)
    if cross.prod()>1e-6 and (np.max(b-a)<max(w)*1.95 or t is None):
        details.append((round(fit,3),i,p[i].get('id'),p[i].find('color').get('hex')))
 rows.append({'obj':key,'center':center.round(4).tolist(),'size':w.round(4).tolist(),'lo':lo.round(4).tolist(),'high':hi.round(4).tolist(),
              'existing_candidates':sorted(details)[:6],'support':sorted(lower,reverse=True)[:3]})
for r in rows:
 print(r['obj'],r['center'],r['support'],'objects',r['existing_candidates'])
write_json(d/'Detail_Survey.json',rows)

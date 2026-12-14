
from audit_v20 import *
from verify_v18 import intersection_mask
for k,e in h['ducts'].items():
 frame=A.H.make_frame(e['origin'],e['axis']);r=e['outer_radius']*.85*.9
 ab=np.linspace(-r,r,23);uv=np.array(np.meshgrid(ab,ab)).reshape(2,-1).T
 uv=uv[np.linalg.norm(uv,axis=1)<=r]
 ends=[A.H.local(np.array(c['surface_rim']),frame) for c in e['collars']]
 lo,hi=ends[0][:,2].min()-.025,ends[1][:,2].max()+.025
 for label,box,gr in [('old',parts,groups),('new',new,ng)]:
  for i,p in box.items():
   if i in gr['Bow Anchors']:continue
   v,f=R.geom(p);w=A.H.local(v,frame)
   if np.any(w.max(0)<[-r,-r,lo]) or np.any(w.min(0)>[r,r,hi]):continue
   hit=intersection_mask(uv,w[f],lo,hi)
   if hit.any():
    print(k,label,i,p.get('id'),next((g for g,ids in gr.items() if i in ids),''),int(hit.sum()),p.find('position').attrib,flush=True)


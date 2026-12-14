from pathlib import Path
import pickle,json,hashlib
import numpy as np
W=Path('D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work')
D=Path(__file__).parent;p=pickle.loads((W/'parsed.pkl').read_bytes());V=p['v']*15
cs={g['group']:g['components'] for g in json.loads((D/'components.json').read_text('utf-8'))}
def vertices(group,component):
 f=p['groups'][group]['faces'][cs[group][component]['indices']]
 return np.unique(np.round(V[f.ravel()],7),axis=0)
def rings(v,axis):
 t=v@axis;order=np.argsort(t);groups=np.split(order,np.flatnonzero(np.diff(t[order])>.03)+1)
 return [dict(center=v[g].mean(0).tolist(),radius_mean=float(np.linalg.norm((v[g]-v[g].mean(0))-np.outer((v[g]-v[g].mean(0))@axis,axis),axis=1).mean()),radius_min=float(np.linalg.norm((v[g]-v[g].mean(0))-np.outer((v[g]-v[g].mean(0))@axis,axis),axis=1).min()),radius_max=float(np.linalg.norm((v[g]-v[g].mean(0))-np.outer((v[g]-v[g].mean(0))@axis,axis),axis=1).max()),vertices=len(g),axial_coordinate=float(t[g].mean()),axial_range_m=float(np.ptp(t[g]))) for g in groups]
def side(group,thin,fairgroup,fair,prop):
 v=vertices(group,thin);order=np.argsort(v[:,2]);back=v[order[:8]].mean(0);front=v[order[8:]].mean(0);axis=(front-back)/np.linalg.norm(front-back)
 thinr=rings(v,axis);fr=rings(vertices(fairgroup,fair),axis)
 hub=rings(vertices(prop,0),axis)
 blades=np.unique(V[np.concatenate([p['groups'][prop]['faces'][c['indices']].ravel() for c in cs[prop] if c['component']>0])],axis=0)
 # Blade mean axial plane gives the original screw plane, without retaining
 # the propeller blades in the requested new shaft model.
 axial=float((blades@axis).mean());base=np.array(hub[0]['center']);end=base+axis*(axial-base@axis)
 return dict(thin_group=group,thin_component=thin,fairing_group=fairgroup,fairing_component=fair,propeller_group=prop,thin_front_center=front.tolist(),thin_aft_center=back.tolist(),toward_bow_axis=axis.tolist(),thin_length_m=float(np.linalg.norm(front-back)),thin_radius_m=float(np.mean([r['radius_mean'] for r in thinr])),thin_rings_aft_to_front=thinr,fairing_rings_aft_to_front=fr,hub_rings_aft_to_front=hub,propeller_blade_mean_axial_coordinate=axial,bare_shaft_end_at_screw_plane=end.tolist())
out={}
for name,argsplus,argsminus in [('outer',(455,40,455,100,120),(455,39,455,99,124)),('inner',(455,124,63,24,121),(455,123,63,25,123))]:
 a=side(*argsplus);b=side(*argsminus);sym={}
 mirror=np.array([-1,1,1])
 for field in ['thin_front_center','thin_aft_center','bare_shaft_end_at_screw_plane']:
  sym[field]=((np.array(a[field])+np.array(b[field])*mirror)/2).tolist()
 f,bk=np.array(sym['thin_front_center']),np.array(sym['thin_aft_center']);axis=(f-bk)/np.linalg.norm(f-bk)
 sym['toward_bow_axis']=axis.tolist();sym['thin_radius_m']=(a['thin_radius_m']+b['thin_radius_m'])/2;sym['thin_length_m']=float(np.linalg.norm(f-bk))
 sym['fairing_rings_aft_to_front']=[dict(center=((np.array(x['center'])+np.array(y['center'])*mirror)/2).tolist(),radius_mean=(x['radius_mean']+y['radius_mean'])/2) for x,y in zip(a['fairing_rings_aft_to_front'],b['fairing_rings_aft_to_front'])]
 sym['hub_rings_aft_to_front']=[dict(center=((np.array(x['center'])+np.array(y['center'])*mirror)/2).tolist(),radius_mean=(x['radius_mean']+y['radius_mean'])/2) for x,y in zip(a['hub_rings_aft_to_front'],b['hub_rings_aft_to_front'])]
 out[name]=dict(original_positive=a,original_negative=b,symmetric_positive=sym)
report=dict(source_obj=str(W/'source/圣文森特.obj'),source_sha256=hashlib.sha256((W/'source/圣文森特.obj').read_bytes()).hexdigest(),scale=15,axes='native ship X/Y/Z, Z+ toward bow',families=out)
(D/'shaft_profiles.json').write_text(json.dumps(report,indent=2),'utf-8')
for name,family in out.items():
 print(name,json.dumps(family['symmetric_positive'],indent=2))

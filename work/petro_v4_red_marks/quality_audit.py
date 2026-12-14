from pathlib import Path
import sys,json,hashlib,xml.etree.ElementTree as E
import numpy as np
D=Path(__file__).parent;sys.path.insert(0,str(D.parent/'tools'));import native_io as N
P=json.loads((D/'parts.json').read_text('utf8'));R=json.loads((D/'build_report.json').read_text('utf8'));xml={int(e.get('instanceId')):e for e in E.parse(D/'candidate.na').findall('./ship/part')};W={}
for p in P:
 e=xml[p['instanceId']];vd=e.find('vertexData');v=np.array([[float(vd.get(k+a)) for a in 'xyz'] for k in N.PRE],np.float32)+np.array([float(e.find('position').get(a)) for a in 'xyz'],np.float32);W[p['instanceId']]=v.astype(float)
def profile(zone,z):
 out=[]
 for p in P:
  if p.get('zone')!=zone:continue
  for q in W[p['instanceId']]:
   if abs(q[2]-z)<.00003 and q[0]>=0:out.append([q[1],q[0]])
 q=np.unique(np.array(out),axis=0);return q[np.argsort(q[:,0])]
mid90=profile('mid_upper',90);midlo=profile('mid_lower',90);mid90=np.unique(np.vstack((mid90,midlo)),axis=0);mid90=mid90[np.argsort(mid90[:,0])];bow90=profile('bow',90);forward=float(np.max(abs(bow90[:,1]-np.interp(bow90[:,0],mid90[:,0],mid90[:,1]))))
midback=np.unique(np.vstack((profile('mid_upper',-90),profile('mid_lower',-90))),axis=0);midback=midback[np.argsort(midback[:,0])];aft90=profile('aft_rect',-90);aft=float(np.max(abs(aft90[:,1]-np.interp(aft90[:,0],midback[:,0],midback[:,1]))))
lower=[];upper=[]
for p in P:
 v=W[p['instanceId']]
 if p.get('zone')=='mid_lower' and abs(v[:,1].max()-1.4)<.00003:lower.extend(v[[0,4]][:,[2,0]])
 if p.get('zone')=='mid_upper' and p['level']==0:upper.extend(v[[2,6]][:,[2,0]])
lower=np.unique(lower,axis=0);lower=lower[np.argsort(lower[:,0])];upper=np.array(upper);horizontal=float(np.max(abs(upper[:,1]-np.interp(upper[:,0],lower[:,0],lower[:,1]))))
red=[];all_mid=[]
for p in P:
 if p.get('zone')!='mid_upper':continue
 v=W[p['instanceId']];q=v[[0,2,6,4]];na=np.cross(q[1]-q[0],q[2]-q[0]);nb=np.cross(q[2]-q[0],q[3]-q[0]);den=np.linalg.norm(na)*np.linalg.norm(nb)
 if den<1e-10:continue
 angle=float(np.degrees(np.arccos(np.clip(na@nb/den,-1,1))));all_mid.append(angle)
 if q[:,2].mean()>=22.55 and q[:,2].mean()<=56.324:red.append(dict(angle=angle,zspan=float(np.ptp(q[:,2]))))
green=[p for p in P if p['group']=='Single main deck' and max(W[p['instanceId']][:,2].min(),67.58)<min(W[p['instanceId']][:,2].max(),78.83)-.01]
out=dict(passed=False,sha256=R['sha256'],native_zone_join_maximum_gaps_m=dict(bow_mid=forward,stern_mid=aft,waterline_upper_side=horizontal),mid_upper_quad_triangle_angle_degrees=dict(maximum=max(all_mid),p95=float(np.percentile(all_mid,95))),red_zone_maximum_quad_triangle_angle_degrees=max(r['angle'] for r in red),red_zone_maximum_longitudinal_panel_length_m=max(r['zspan'] for r in red),green_marked_deck_pieces_before=32,green_zone_main_deck_pieces_after=len(green),green_zone_piece_ids=[p['instanceId'] for p in green],anchor_central_solid_count=R['anchor_centre_parts'],deck_overlap_area_m2=json.loads((D/'validation.json').read_text('utf8'))['deck_overlap_area_m2'],reference_methods=dict(Save1='height-dependent fore stem vertices inside closed full-beam 701 solids',St_Vincent='coherent convex solids with shared boundaries, no coplanar finishing overlays'),game_runtime_test=False)
print(json.dumps(out,ensure_ascii=False,indent=2));assert max(forward,aft,horizontal)<.0001;assert max(all_mid)<3.;assert len(green)<=4
out['passed']=True;(D/'quality_audit.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8')

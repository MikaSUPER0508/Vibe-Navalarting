from pathlib import Path
import sys,json,collections,hashlib,math
import xml.etree.ElementTree as E
D=Path(__file__).resolve().parent;S=D.parent/'petro_funnels_20261116'
sys.path.insert(0,str(S/'_deps'));sys.path.insert(0,str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'))
import numpy as np
from scipy.spatial import ConvexHull,cKDTree
from shapely.geometry import Polygon,Point
from shapely import union_all,get_parts
import native_geometry as ng
from inspect_custom_part import inspect_custom
from audit_na import load_bytes
B=json.loads((D/'build_manifest.json').read_text(encoding='utf-8'));candidate=Path(B['candidate']);raw=candidate.read_bytes();assert hashlib.sha256(raw).hexdigest()==B['sha256']
R=E.fromstring(raw);old=E.parse(D/'input.na');a={p.get('instanceId'):p for p in old.findall('./ship/part')};b={p.get('instanceId'):p for p in R.findall('./ship/part')};removed=set(B['removed_ids']);new=set(B['new_ids']);protected=set(a)-removed
def canon(e):return (e.tag,tuple(sorted(e.attrib.items())),(e.text or '').strip(),tuple(canon(x) for x in e))
errors=[]
if set(a)-set(b)!=removed:errors.append('Unexpected removed IDs')
if set(b)-set(a)!=new:errors.append('Unexpected added IDs')
changed=[i for i in protected if canon(a[i])!=canon(b[i])]
if changed:errors.append('Protected XML changed: '+','.join(changed))
audit=load_bytes(raw).report
errors+=audit['errors']
custom=inspect_custom(B['custom_part'],max_parts=1200)
if not custom['passed']:errors+=custom['errors']
oldgroups=old.findall('./ship/partGroups/group');newgroups=R.findall('./ship/partGroups/group');group_report=[]
if len(oldgroups)!=len(newgroups):errors.append('Group count changed')
for og,ngroup in zip(oldgroups,newgroups):
    oi=set(og.get('ids','').split(','));ni=set(ngroup.get('ids','').split(','))
    if oi&protected!=ni&protected:errors.append('Protected group memberships changed')
    if not ni<=set(b):errors.append('Invalid group member')
    if ngroup.get('primary') not in ni:errors.append('Invalid group primary')
    group_report.append(dict(name=og.get('name'),hotkey=og.get('hotkey'),parts=len(ni)))

tags=B['tag_by_id'];meshes={};volumes=[];convex_errors=[];jac=[];collapsed=[]
for ident in new:
    p=b[ident];v,f=ng.mesh(p);meshes[ident]=(v,f);volumes.append(ng.volume(v,f))
    if volumes[-1]<=1e-11:errors.append('Nonpositive volume '+ident)
    if p.get('id')!='701':continue
    convex_errors.append(ng.convex_error(v,f));q=v[[0,1,3,2,4,5,7,6]]
    if len(np.unique(v,axis=0))<8:collapsed.append(ident)
    # Interior sampling catches folded cells without treating the intended
    # collapsed boundary of a triangular prism as an interior inversion.
    for x,y,z in [(x,y,z) for x in [.1,.5,.9] for y in [.1,.5,.9] for z in [.1,.5,.9]]:
        dx=(1-z)*((1-y)*(q[1]-q[0])+y*(q[2]-q[3]))+z*((1-y)*(q[5]-q[4])+y*(q[6]-q[7]))
        dy=(1-z)*((1-x)*(q[3]-q[0])+x*(q[2]-q[1]))+z*((1-x)*(q[7]-q[4])+x*(q[6]-q[5]))
        dz=(1-x)*(1-y)*(q[4]-q[0])+x*(1-y)*(q[5]-q[1])+x*y*(q[6]-q[2])+(1-x)*y*(q[7]-q[3])
        jac.append(-float(np.linalg.det(np.array([dx,dy,dz]))))
if min(jac)<-1e-9:errors.append('Negative interior Jacobian')
if max(convex_errors)>.05:errors.append('Unexpected large actual-face concavity')
def footprint(v):
    pts=np.unique(np.round(v[:,[0,2]],7),axis=0);return Polygon(pts[ConvexHull(pts).vertices])
floors={};floor_report=[];support=[]
for row in B['floors']:
    y=row['y'];actual=union_all([footprint(v) for ident,(v,f) in meshes.items() if tags[ident]=='floor_'+str(y)])
    desired=union_all([Polygon(p['exterior'],p['holes']) for p in row['plans']])
    raw_sym=actual.symmetric_difference(desired).area
    # XML pivot/local rounding can leave sub-micrometre joins. This closure is
    # measurement only; all generated XML coordinates remain unchanged.
    clean=actual.buffer(2e-6).buffer(-2e-6);difference=clean.symmetric_difference(desired).area
    if difference>.015:errors.append('Floor plan differs '+str(y))
    floors[y]=actual
    floor_report.append(dict(y=y,area=actual.area,raw_symmetric_difference_m2=raw_sym,closed_symmetric_difference_m2=difference,measurement_closure_m=.000002))
    walls=[(ident,v) for ident,(v,f) in meshes.items() if tags[ident]=='bulwark_'+str(y)]
    unsupported=0.;maxbelow=0.;maxabove=0.
    for ident,v in walls:
        un=footprint(v).difference(actual.buffer(3e-6)).area;unsupported+=un
        maxbelow=max(maxbelow,y-.05-v[:,1].min());maxabove=max(maxabove,v[:,1].min()-y)
    if unsupported>.01:errors.append('Wall feet leave deck '+str(y))
    if maxbelow>1e-5 or maxabove>1e-5:errors.append('Wall feet not within floor depth '+str(y))
    support.append(dict(y=y,wall_parts=len(walls),unsupported_footprint_area_m2=unsupported,feet_within_50mm_slab=maxbelow<1e-5 and maxabove<1e-5))

# Compare newly rebuilt main house plans against the actual OBJ cross-section plans.
checks=B['footprint_checks'];maximum_simplify=max(r['hausdorff'] for r in checks)
if not math.isfinite(maximum_simplify):errors.append('Invalid simplification check')
unsupported_original=[dict(instanceId=p.get('instanceId'),id=p.get('id'),modname=p.get('modname')) for p in R.findall('./ship/part') if ng.mesh(p) is None]
report=dict(passed=not errors,candidate_sha256=B['sha256'],input_sha256=B['source_input_sha256'],reference_sha256=B['reference_sha256'],reference_scale=15,total_ship_parts=len(b),assembly_parts=B['new_parts'],original_parts_preserved_unchanged=len(protected),changed_protected_parts=changed,removed_old_upper_parts=len(removed),groups=group_report,new_parts_positive_volume=min(volumes)>0,minimum_new_volume_m3=min(volumes),minimum_sampled_interior_Jacobian=min(jac),maximum_actual701_convexity_plane_error_m=max(convex_errors),triangular_prisms=len(collapsed),floors=floor_report,wall_feet=support,maximum_plan_simplification_Hausdorff_m=maximum_simplify,custom_part=custom,omitted_original_types_in_offline_preview=unsupported_original,geometry_validation_note='No convex-hull substitution for actual 701 validation. Hull projection is used only for already convex planar footprint cells.',game_runtime_test=False,errors=errors)
(D/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k not in ['floors','wall_feet','custom_part','omitted_original_types_in_offline_preview']},ensure_ascii=False,indent=2))
if errors:raise SystemExit(1)

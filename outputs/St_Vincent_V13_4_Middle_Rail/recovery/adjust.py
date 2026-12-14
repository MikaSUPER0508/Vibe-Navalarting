from pathlib import Path
from decimal import Decimal
import collections,hashlib,json,re,sys,xml.etree.ElementTree as ET
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'tools'))
import audit_na
import native_geometry as ng

NAME='HMS St Vincent V13.4 - Mid-Height Second Rail.na'
SHIFT=Decimal('0.325')

def write_json(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
def axis(part):
    v,f=ng.mesh(part)
    return np.array([v[:24].mean(0),v[24:].mean(0)])
def segment_distance(p,a,b):
    d=b-a;t=np.clip((p-a)@d/max(d@d,1e-20),0,1)
    return float(np.linalg.norm(p-a-t*d))

def main():
    source=HERE/'input/original.na';raw=source.read_bytes();model=audit_na.load_model(source)
    mapping=json.loads((HERE/'input/13_3_mapping.json').read_text('utf-8'))
    source_rows={r['pid']:r for r in mapping['parts']}
    lower=[r['pid'] for r in mapping['parts'] if r['kind']=='wire' and r['level']=='lower' and r['pid'] in model.parts]
    upper=[r['pid'] for r in mapping['parts'] if r['kind']=='wire' and r['level']=='upper' and r['pid'] in model.parts]
    # Historical IDs are only a locator. Confirm the actual current native rods
    # and their two-level geometry before changing the current save.
    matched_upper={};pair_error=[]
    for pid in lower:
        p=model.parts[pid]
        assert p.get('id')=='0'
        d=p.find('data')
        assert all(abs(float(d.get(k))-v)<1e-6 for k,v in (('height',.018),('frontWidth',.018),('backWidth',.018),('upCurve',1),('downCurve',1)))
        q=axis(p)
        candidates=[]
        for uid in upper:
            uq=axis(model.parts[uid])
            target=q+np.array([0,.85,0])
            err=min(float(np.linalg.norm(uq-target,axis=1).max()),float(np.linalg.norm(uq[::-1]-target,axis=1).max()))
            candidates.append((err,uid))
        err,uid=min(candidates)
        assert err<1e-4,(pid,err)
        matched_upper[pid]=uid;pair_error.append(err)
    assert len(set(matched_upper.values()))==len(lower)
    patches=[]
    for pid in lower:
        pattern=rb'<part\b[^>]*\binstanceId="'+str(pid).encode()+rb'"[^>]*>.*?</part>'
        matches=list(re.finditer(pattern,raw,re.DOTALL));assert len(matches)==1,pid
        match=matches[0];fragment=match.group()
        positions=list(re.finditer(rb'<position\b[^>]*\by="([^"]+)"[^>]*/>',fragment));assert len(positions)==1
        pos=positions[0]
        old=pos.group(1).decode('ascii');new=format(Decimal(old)+SHIFT,'f').rstrip('0').rstrip('.')
        if new=='':new='0'
        start=match.start()+pos.start(1);end=match.start()+pos.end(1)
        patches.append(dict(pid=pid,start=start,end=end,old_y=old,new_y=new,paired_upper=matched_upper[pid]))
    result=raw
    for patch in sorted(patches,key=lambda p:p['start'],reverse=True):
        result=result[:patch['start']]+patch['new_y'].encode('ascii')+result[patch['end']:]
    candidate=HERE/NAME;candidate.write_bytes(result)
    final=audit_na.load_model(candidate)
    errors=[]
    diff=audit_na.compare_na(source,candidate,allow_changed=lower,max_added=0,new_decimals=None,preserve_groups=True)
    if not diff['passed']:errors+=diff['errors']
    if set(diff['changed_ids'])!=set(lower):errors.append('Changed parts do not equal selected lower rails')
    max_geom_error=0.
    for pid in lower:
        before=model.parts[pid];after=final.parts[pid]
        before_copy=ET.fromstring(ET.tostring(before));after_copy=ET.fromstring(ET.tostring(after))
        before_copy.find('position').set('y','CHECK');after_copy.find('position').set('y','CHECK')
        if audit_na.signature(before_copy)!=audit_na.signature(after_copy):errors.append(f'Non-height property changed {pid}')
        v,f=ng.mesh(before);w,wf=ng.mesh(after)
        err=float(np.linalg.norm(w-v-[0,float(SHIFT),0],axis=1).max());max_geom_error=max(max_geom_error,err)
        if err>1e-10:errors.append('Unexpected geometry change')
    # Mid-height is the actual native stanchion center, including the embedded
    # foot, rather than an estimate based on the painted deck surface.
    posts=[]
    for pid,p in model.parts.items():
        if p.get('id')!='0':continue
        d=p.find('data');c=p.find('color')
        if d is None or c is None or c.get('hex')!='5E6161':continue
        if abs(float(d.get('length','0'))-1.1)<1e-5 and abs(float(d.get('height','0'))-.035)<1e-6:
            q=axis(p)
            if abs(q[0,1]-q[1,1])>1.09:posts.append((pid,q.mean(0)))
    mid_axes={pid:axis(final.parts[pid]) for pid in lower}
    attached=[];failed_posts=[]
    for pid,mid in posts:
        baseline=min(segment_distance(mid-[0,float(SHIFT),0],*axis(model.parts[lid])) for lid in lower)
        if baseline<=.0175+.009+1e-4:
            distance=min(segment_distance(mid,*q) for q in mid_axes.values())
            attached.append(dict(post=pid,midpoint=mid.tolist(),distance_to_middle_wire=distance))
            if distance>.0175+.009+1e-4:failed_posts.append(pid)
    if failed_posts:errors.append('Middle wire detached from stanchions')
    report=dict(passed=not errors,source_sha256=model.report['sha256'],sha256=hashlib.sha256(result).hexdigest(),
        candidate=str(candidate),source_parts=len(model.parts),parts=len(final.parts),changed_lower_rails=len(lower),
        changed_ids=lower,upper_rails_preserved=len(upper),other_parts_unchanged=len(model.parts)-len(lower),
        added_parts=0,removed_parts=0,groups_unchanged=True,translation_y_m=float(SHIFT),
        post_center_height_above_reference_deck_m=.525,original_lower_height_m=.20,
        current_available_rail_posts=len(posts),middle_wire_connected_posts=len(attached),
        maximum_post_center_to_wire_axis_distance_m=max((r['distance_to_middle_wire'] for r in attached),default=0),
        maximum_mesh_translation_error_m=max_geom_error,maximum_original_pair_error_m=max(pair_error,default=0),
        raw_byte_edit_scope='Only the y attribute values of selected current lower-rail position nodes',
        preserved_user_removed_13_3_parts=sorted(set(source_rows)-set(model.parts)),
        game_runtime_test=False,errors=errors)
    write_json(HERE/'adjustment.json',dict(source_sha256=model.report['sha256'],candidate_sha256=report['sha256'],patches=patches))
    write_json(HERE/'validation.json',report);write_json(HERE/'structural_diff.json',diff)
    print(json.dumps({k:v for k,v in report.items() if k!='changed_ids'},ensure_ascii=False,indent=2))
    if errors:sys.exit(1)

if __name__=='__main__':main()

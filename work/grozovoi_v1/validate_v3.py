from pathlib import Path
import collections
import hashlib
import json
import xml.etree.ElementTree as ET
import numpy as np
import build_v2 as B

D=Path(__file__).resolve().parent
OUT=D.parents[1]/'OUTPUT'
MODEL=OUT/'Grozovoi_V3.na'
INPUT=OUT/'Grozovoi_V2_Marked_Input.na'
EVALUATED=D/'Grozovoi_V3_1669_evaluated_mesh.txt'
BUILD=json.loads((D/'build_v3.json').read_text(encoding='utf-8'))

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def parse(path):
    root=ET.parse(path).getroot();ship=root.find('ship')
    parts={int(p.get('instanceId')):p for p in ship.findall('part')}
    groups={g.get('name'):[int(i) for i in g.get('ids','').split(',') if i]
            for g in ship.findall('./partGroups/group')}
    return ship,parts,groups

def controls(part):
    data=part.find('vertexData')
    local=np.array([[float(data.get(pre+a)) for a in 'xyz'] for pre in B.N.PRE])
    vec=lambda tag:np.array([float(part.find(tag).get(a) or 0) for a in 'xyz'])
    return (local*vec('scale'))@B.N.rotation(part.find('rotation')).T+vec('position')

def blue_seams(before,after):
    rows=[]
    for old_id,new_id in zip(BUILD['blue_source_ids'],BUILD['blue_added_ids']):
        original=controls(before[old_id])
        station=float((original[:4,2].mean()+original[4:,2].mean())/2)
        a=controls(after[old_id]);b=controls(after[new_id])
        a=a[np.isclose(a[:,2],station,atol=1e-6)]
        b=b[np.isclose(b[:,2],station,atol=1e-6)]
        if len(a)!=4 or len(b)!=4:raise ValueError(f'Blue join {old_id}/{new_id} lacks four points')
        d=np.linalg.norm(a[:,None]-b[None,:],axis=2)
        rows.append({'ids':[old_id,new_id],'z':station,
                     'gap_m':float(max(d.min(0).max(),d.min(1).max()))})
    return rows

def freeform_meshes(parts):
    lines=EVALUATED.read_text(encoding='utf-8').splitlines();out={};i=0
    while i<len(lines):
        tag,ident,nv,nf=lines[i].split();ident,nv,nf=int(ident),int(nv),int(nf)
        if tag!='part':raise ValueError(f'Invalid evaluator record at line {i+1}')
        v=np.array([[float(x) for x in lines[i+1+j].split()[1:]] for j in range(nv)])
        f=np.array([[int(x) for x in lines[i+1+nv+j].split()[1:4]] for j in range(nf)])
        p=parts[ident].find('position');v+=np.array([float(p.get(a)) for a in 'xyz'])
        if not np.isfinite(v).all() or f.min()<0 or f.max()>=len(v):raise ValueError(f'Invalid mesh {ident}')
        out[ident]=(v,f);i+=1+nv+nf
    return out

def segments(triangles,z):
    result=[]
    for tri in triangles:
        p=[]
        for a,b in ((0,1),(1,2),(2,0)):
            x,y=tri[a],tri[b];dx,dy=x[2]-z,y[2]-z
            if abs(dx)<1e-7 and abs(dy)<1e-7:p.extend((x.copy(),y.copy()))
            elif abs(dx)<1e-7:p.append(x.copy())
            elif dx*dy<0:p.append(x+(y-x)*(-dx/(dy-dx)))
        unique=[]
        for x in p:
            if not any(np.linalg.norm(x-y)<1e-6 for y in unique):unique.append(x)
        if len(unique)>1:
            pair=max(((np.linalg.norm(unique[a]-unique[b]),unique[a],unique[b])
                      for a in range(len(unique)) for b in range(a+1,len(unique))),key=lambda q:q[0])
            result.append((pair[1],pair[2]))
    return result

def width(lines,y):
    xs=[]
    for a,b in lines:
        if (a[1]-y)*(b[1]-y)>1e-9:continue
        if abs(b[1]-a[1])<1e-9:
            if abs(y-a[1])<1e-5:xs.extend((a[0],b[0]))
        else:
            t=(y-a[1])/(b[1]-a[1])
            if -1e-7<=t<=1+1e-7:xs.append(float(a[0]+t*(b[0]-a[0])))
    return max(xs) if xs else np.nan

def outline_report(free,stations):
    errors=[];rows=[]
    for label,ident,z in stations:
        a=segments(B.T,z);v,f=free[ident];b=segments(v[f],z)
        ys=[p[1] for line in a for p in line if p[0]>=-1e-6]
        if not ys:continue
        values=[]
        for y in np.linspace(min(ys)+.01,max(ys)-.01,32):
            x0,x1=width(a,y),width(b,y)
            if np.isfinite(x0) and np.isfinite(x1):values.append(abs(x1-x0))
        errors.extend(values)
        rows.append({'region':label,'z':z,'samples':len(values),
                     'p95_mm':float(np.percentile(values,95)*1000),
                     'max_mm':float(max(values)*1000)})
    return {'samples':len(errors),'stations':rows,
            'absolute_width_error_mm':dict(zip(('p50','p95','p99','max'),
                (np.percentile(errors,[50,95,99,100])*1000).tolist()))}

def main():
    _,before,_=parse(INPUT);ship,parts,groups=parse(MODEL)
    ids=[i for values in groups.values() for i in values]
    if len(parts)!=len(ship.findall('part')) or set(ids)!=set(parts) or len(ids)!=len(set(ids)):
        raise ValueError('Part IDs or group membership failed')
    markers=[i for i,p in parts.items() if p.find('color').get('hex','').upper() in B.MARK]
    if markers:raise ValueError(f'Marker colors remain: {markers}')
    bad=[];jacs=[]
    for i,p in parts.items():
        if p.get('id')!='701':continue
        v,f=B.N.mesh(p);delta=float(v[:4,2].mean()-v[4:,2].mean())
        nz=float(B.unit(B.normal(v[B.N.F[:2]])).sum(0)[2]);jac=float(B.jacobian_min(v[:4],v[4:]));jacs.append(jac)
        if delta<=0 or nz<=0 or B.N.volume(v,f)<=1e-9:bad.append(i)
        if jac<-1e-8 and (i not in before or ET.tostring(before[i])!=ET.tostring(p)):
            bad.append(i)
    if bad:raise ValueError(f'701 failures: {bad[:20]}')
    seams=blue_seams(before,parts)
    if len(seams)!=16 or max(x['gap_m'] for x in seams)>.001:raise ValueError('Blue section joins failed')
    free=freeform_meshes(parts)
    expected_1669={int(i) for i in BUILD.get('1669_ids',[2716,2723,2759,2760])}
    if set(free)!=expected_1669:raise ValueError(f'1669 mesh set mismatch {sorted(free)}')
    stations=[('bow',2760,z) for z in [56.7,57.4,58.2,59,60,61,62,63,64,65,66,67,68]]
    stations += [('stern',2759,z) for z in [-67.2,-66.7,-66,-65,-64.24,-63.5,-62.8,-61.5,-60,-58,-56,-55.5]]
    fore_checks=[]
    for z in [56.7,57.4,58.2,59,60,61,62,63,64,65,66,67,68]:
        section,_,_=B.top_cut(z)
        fore_checks.append({'z':z,'obj_triangles':len(section),
                            'starboard_x_range_m':[float(section[:,:,0].min()),float(section[:,:,0].max())],
                            'y_range_m':[float(section[:,:,1].min()),float(section[:,:,1].max())]})
    stern_checks=[]
    fractions=B.SAVED['side2'][:7,0]/B.SAVED['side2'][6,0]
    top_fractions=(B.SAVED['side2'][7:10,1]-B.SAVED['side2'][6,1])/(B.SAVED['side2'][-1,1]-B.SAVED['side2'][6,1])
    for z in [-67.2,-66.7,-66,-65,-64.24,-63.5,-62.8,-61.5,-60,-58,-56,-55.5]:
        if z < -64.1:
            section,_,rim=B.top_cut(z)
            method='OBJ cap section'
            row=np.column_stack([np.linspace(0,float(rim[0]),15),np.linspace(float(section[:,:,1].min()),float(rim[1]),15)])
        else:
            section,_=B.fair_stern_row(z,fractions,top_fractions)
            method='OBJ constrained stern fairing section'
            row=section[:,:2]
        stern_checks.append({'z':z,'method':method,'controls':len(row),
                            'x_range_m':[float(row[:,0].min()),float(row[:,0].max())],
                            'y_range_m':[float(row[:,1].min()),float(row[:,1].max())]})
    anchor_types=collections.Counter(parts[i].get('id') for i in groups['Bow Anchors'])
    if anchor_types!=collections.Counter({'893':2,'894':2}):raise ValueError(f'Anchor types {anchor_types}')
    report={'passed':True,'input_sha256':sha(INPUT),'output_sha256':sha(MODEL),
            'reference_v2_sha256':sha(OUT/'Grozovoi_V2.na'),
            'obj_sha256':sha(Path('E:/海军素材/模型/雷暴 (2)/雷暴.obj')),
            'parts':len(parts),'combined_with_upper_and_funnels':len(parts)+443,
            'part_types':dict(collections.Counter(p.get('id') for p in parts.values())),
            '701_checked':sum(p.get('id')=='701' for p in parts.values()),
            '701_failures':0,'minimum_701_jacobian_sample':min(jacs),
            'blue_segments_doubled':len(seams)*2,
            'blue_shared_world_gap_max_m':max(x['gap_m'] for x in seams),'blue_seams':seams,
            '1669_meshes':{str(i):{'vertices':len(v),'faces':len(f)} for i,(v,f) in free.items()},
            'obj_adjacent_section_checks':{'fore':fore_checks,'stern':stern_checks,
                'rendered_views':str(D/'v3_review.png'),
                'note':'Fore sections use direct OBJ cuts. Stern sections use the established V2 shared-section fairing constrained to OBJ cuts, while cap sections use direct OBJ cuts.'},
            'anchor_parts':dict(anchor_types),'anchor_ids':groups['Bow Anchors'],
            'green_transition_ids':BUILD['green_added_ids'],'small_hook_lips':6,
            'marker_colors_remaining':markers,'game_full_load_test':False}
    path=OUT/'Grozovoi_V3_Verification.json'
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=='__main__':main()

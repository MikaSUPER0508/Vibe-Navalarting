from pathlib import Path
import sys,copy,os,hashlib,json,collections
import xml.etree.ElementTree as ET
import numpy as np
w=Path(__file__).resolve().parent; sys.path[:0]=[str(w),'NavalArt_Agent_Kit/navalart-native-shipwright/scripts']
from native_geometry import mesh,volume,F,PRE
from orientation import orient,forward_score
path=next((w/'input').glob('Sch*.na')); orig=ET.parse(path); ship=orig.find('ship')

def table(s):return {int(p.get('instanceId')):p for p in s.findall('part')}
def attrs(e):return e.tag,tuple(sorted(e.attrib.items())),tuple(attrs(c) for c in e)
def members(s):return {g.get('hotkey'):[int(x) for x in g.get('ids').split(',') if x] for g in s.findall('partGroups/group')}
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
base=table(ship); init=members(ship); current={k:list(v) for k,v in init.items()}; final=base.copy();used=set(base); modified={}; reports={}; renames={}; primary={g.get('hotkey'):g.get('primary') for g in ship.findall('partGroups/group')}
paths={'aft':w/'aft/candidate.na','funnels':w/'funnels/final_supported.na','hull':w/'bow_backup/candidate.na','forward':w/'forward/forward_geometry_final.na'}
if not paths['funnels'].is_file():paths['funnels']=w/'funnels/funnels_candidate.na'
for label,fn in paths.items():
    if not fn.exists():
        if '--partial' in sys.argv:continue
        raise FileNotFoundError(fn)
    cs=ET.parse(fn).find('ship'); cp=table(cs); groups=members(cs); assert len(cp)==len(cs.findall('part'))
    added=cp.keys()-base.keys(); deleted=base.keys()-cp.keys(); changed={i for i in cp.keys()&base.keys() if attrs(cp[i])!=attrs(base[i])}; mapping={}
    for i in sorted(added):
        j=i if i not in used else max(max(used)+1,50000);mapping[i]=j;used.add(j);cp[i].set('instanceId',str(j));final[j]=cp[i]
    for i in changed|deleted:
        if i in modified:
            if (i in deleted and i not in final) or (i in changed and i in final and attrs(cp[i])==attrs(final[i])):continue
            raise ValueError(('conflict',label,modified[i],i))
        modified[i]=label
        if i in deleted: del final[i]
        else: final[i]=cp[i]
    for g in cs.findall('partGroups/group'):
        key=g.get('hotkey'); before=set(init[key]); after=set(groups[key]); changed_primary=g.get('primary')
        if changed_primary!=ship.find("partGroups/group[@hotkey='%s']"%key).get('primary'):primary[key]=str(mapping.get(int(changed_primary),int(changed_primary)))
        current[key]=[i for i in current[key] if i not in before-after];current[key].extend(mapping.get(i,i) for i in groups[key] if i not in before and mapping.get(i,i) not in current[key]);
    reports[label]=dict(path=str(fn),sha256=digest(fn),added=len(added),removed=len(deleted),changed=len(changed));renames[label]={str(i):j for i,j in mapping.items() if i!=j}
fixed=[]
for i,p in final.items():
    if p.get('id')!='701':continue
    v,f=mesh(p);n,d=forward_score(v)
    if n>1e-10 and d>1e-10:continue
    order=orient(v,keep_surface=True);a=p.find('vertexData');old=a.attrib.copy();
    for dst,src in zip(PRE,order):
        for k in 'xyz':a.set(dst+k,old[PRE[src]+k]);
    v2,_=mesh(p);assert set(map(tuple,v))==set(map(tuple,v2));assert abs(volume(v,F)-volume(v2,F))<max(1e-6,abs(volume(v,F))*1e-9);fixed.append(i)
pg=ship.find('partGroups');ship.remove(pg)
for p in list(ship.findall('part')):ship.remove(p)
for p in final.values():ship.append(p)
ship.append(pg)
for g in pg:
    key=g.get('hotkey'); ids=[i for i in current[key] if i in final]; assert len(ids)==len(set(ids));g.set('ids',','.join(map(str,ids)));g.set('primary',primary[key]);assert int(primary[key]) in ids
ship.set('description','施里芬 V23 · 舰艏折线、舰桥、烟囱与后部平台修订'); ET.indent(orig,space='  ')
out=w/('partial.na' if '--partial' in sys.argv else 'merged_supported.na');scratch=out.with_suffix('.tmp');scratch.write_bytes(ET.tostring(orig.getroot(),encoding='utf-8',xml_declaration=False).replace(bytes([10]),bytes([13,10]))+bytes([13,10]));os.replace(scratch,out)
check=ET.parse(out).find('ship');outps=table(check);assert len(outps)==len(final)<=5000; assert len(check.findall('part'))==len(outps); assert set(outps)==set(final); gids=members(check);assert all(set(ids)<=set(outps) for ids in gids.values());assert len(gids)==len(init)
counts=collections.Counter(p.get('id') for p in outps.values());margins=[];volumes=[];bad=[]
for i,p in outps.items():
    if p.get('id')=='701':
        v,f=mesh(p);n,d=forward_score(v); vol=volume(v,f);margins.append([n,d]);volumes.append(vol)
        if min(n,d,vol)<=1e-10:bad.append((i,n,d,vol))
assert not bad,bad
report=dict(count=len(final),parts701=counts['701'],forward_min=np.min(margins,axis=0).tolist(),min_volume=min(volumes),groups=len(gids),baseline=digest(path),sha256=digest(out),merged=reports,orientation_relabels=fixed,remap=renames);out.with_suffix('.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False)[:3200])

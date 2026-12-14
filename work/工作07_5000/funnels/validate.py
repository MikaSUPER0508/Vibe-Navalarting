from pathlib import Path
import sys,json,xml.etree.ElementTree as ET, numpy as np
sys.path.insert(0,'C:/Users/11596/.codex/skills/navalart-native-shipwright/scripts')
import native_geometry as ng
d=Path('work/工作07_5000/funnels'); root=ET.parse(d/'funnels_candidate.na'); parts={int(p.get('instanceId')):p for p in root.findall('./ship/part')}
# assignment groups
groups={int(x) for g in root.findall('./ship/partGroups/*') for x in g.get('ids','').split(',') if x}
assert len(parts)==len(set(parts))

orig=ET.parse(next(d.glob('Sch*.na'))); old={int(p.get('instanceId')):p for p in orig.findall('./ship/part')}
man=json.loads((d/'geometry.json').read_text(encoding='utf8'))
assert len(parts)==len(old)+len(man['added'])-len(man['removed'])
assert set(man['added']) <= groups
parts_new=[parts[i] for i in man['added']]
# New ids, triangle volumes, front-face normal, average front-vs-opposite coordinate
seen={}
for p in parts_new:
    i=int(p.get('instanceId'))
    if p.get('id')=='701':
        v=np.array([[float(p.find('vertexData').get(k+a)) for a in 'xyz'] for k in ng.PRE])
        pos=np.array([float(p.find('position').get(k)) for k in 'xyz'])
        w=v+pos
        n=np.cross(w[ng.F[0,1]]-w[ng.F[0,0]],w[ng.F[0,2]]-w[ng.F[0,0]])
        dz=w[:4,2].mean()-w[4:,2].mean()
        assert n[2]>0 and dz>0,(i,n,dz)
    geom=ng.mesh(p)
    if geom is not None:
        w,faces=geom
        volume=ng.volume(w,faces)
        assert volume>1e-10,(i,volume)
# exact ring joins from final serialized vertices
seams=[]
for ia,ib,loop in man['seams']:
    a,b=np.asarray(loop,float)[:,:3],np.asarray(loop,float)[:,:3]
    # retrieve each adjoining prism vertices and find their common face vertices
    va,_=ng.mesh(parts[ia]); vb,_=ng.mesh(parts[ib])
    da=max(min(float(np.linalg.norm(v-q)) for v in va) for q in a)
    db=max(min(float(np.linalg.norm(v-q)) for v in vb) for q in b)
    seams.append(max(da,db))
print('total_parts',len(parts),'new',len(man['added']),'removed',len(man['removed']),'net',len(man['added'])-len(man['removed']))
print('new_701',sum(p.get('id')=='701' for p in parts_new),'new_decoration_missing_ignorephysics',[(p.get('instanceId'),p.get('id')) for p in parts_new if p.get('id')!='701' and p.get('ignorePhysics')!='true'])
print('701_front_orientation',sum(p.get('id')=='701' for p in parts_new),'seam_max',max(seams),'bad_seams',sum(v>0.001 for v in seams))
print('group_sync',len(man['added']),sum(i in groups for i in man['added']),'uid_unique',len(set(man['added']))==len(man['added']))



import sys,json
from scout import *
sys.path.insert(0,str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'))
import native_geometry as ng
mb={i:tuple(g.get('hotkey') for g in ship.findall('./partGroups/group') if str(i) in g.get('ids','').split(',')) for i in by}
manifest=json.loads((B/'petro_superstructure_v11_20261116/build_manifest.json').read_text('utf8'))
tag={int(i):t for i,t in manifest['tag_by_id'].items()}
for folder,fn in [('petro_v11_refine_20261121','build_report.json'),('petro_v15_marked','build.json'),('petro_v16_platforms','build.json'),('petro_v17_marked','build17.json')]:
    for key in ('added','changed'):
        tag.update({int(i):t for i,t in json.loads((B/folder/fn).read_text('utf8')).get(key,{}).items()})
def desc(i):
    p=by[i];geom=ng.mesh(p)
    v=geom[0] if geom is not None else vec(p)[None,:]
    return i,p.get('id'),col(p),mb[i],tag.get(i,''),v.min(0).round(4).tolist(),v.max(0).round(4).tolist()
if __name__=='__main__':
    for n in [31,69,70,19]:
        p=by[n];ctr=vec(p)
        near=[]
        for i,e in by.items():
            if np.linalg.norm(vec(e)[[0,2]]-ctr[[0,2]])>3.5 or abs(vec(e)[1]-ctr[1])>2.8: continue
            if '4' in mb[i] or i<850 or '6' in mb[i]:
                near.append(i)
        print('NEAR',n,ctr,len(near))
        print(*[desc(i) for i in sorted(near)],sep='\n')
    b=json.loads((B/'petro_v17_marked/build17.json').read_text('utf8'))['bridge']
    print('Bridge',b['shell'],b['windows'])
    for i in b['shell']+b['windows']:
        print(desc(i))

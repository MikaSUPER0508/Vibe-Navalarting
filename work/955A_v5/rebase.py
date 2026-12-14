from copy import deepcopy
import json
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

import numpy as np

from build_v5 import HERE, MANAGED, digest
from geometry import read
from sail_curve import evaluate, mesh_read


def run():
    v4=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/955A_V4.na'
    latest=HERE/'Live_955A_V4.na'
    if not latest.exists():
        shutil.copy2(v4,latest)
    assert digest(latest)==digest(v4)
    starting=HERE/'Input_955A_V4.na'
    old,old_groups=read(starting)
    live,live_groups=read(latest)
    assert {i:p.get('id') for i,p in old.items()}=={i:p.get('id') for i,p in live.items()}
    assert all(set(old_groups[g])==set(ids) for g,ids in live_groups.items())
    record=HERE/'Build.json'
    build=json.loads(record.read_text('utf-8'))
    model=HERE/'955A_V5.na'
    assert digest(model)==build['candidate_sha256']
    kept=set(live)-set(build['removed_ids'])
    for i in kept:
        for tag in ('position','rotation','scale','vertexData','data','color','armor'):
            a,b=old[i].find(tag),live[i].find(tag)
            if a is None or b is None:
                assert a is b
                continue
            assert a.attrib.keys()==b.attrib.keys()
            for k,x in a.attrib.items():
                y=b.get(k)
                if x!=y and (tag,k)!=('color','gloss'):
                    assert abs(float(x)-float(y))<.00001,(i,tag,k,x,y)
    tree=ET.parse(model)
    ship=tree.find('./ship')
    for index,part in enumerate(list(ship)):
        if part.tag=='part' and (i:=int(part.get('instanceId'))) in kept:
            ship.remove(part)
            ship.insert(index,deepcopy(live[i]))
    ET.indent(tree,space='  ')
    tree.write(model,encoding='utf-8',xml_declaration=True)
    final_mesh=HERE/'SailFinal_rebase.txt'
    evaluate(model,final_mesh,MANAGED)
    assert final_mesh.read_bytes()==(HERE/'SailFinal.txt').read_bytes()
    grouped=ET.parse(latest)
    current=grouped.find('./ship/partGroups')
    grouped.find('./ship').remove(current)
    grouped.find('./ship').append(deepcopy(ET.parse(starting).find('./ship/partGroups')))
    grouped_path=HERE/'Live_955A_V4_Grouped.na'
    grouped.write(grouped_path,encoding='utf-8',xml_declaration=True)
    live_mesh=HERE/'Live_955A_V4_Sail.txt'
    evaluate(grouped_path,live_mesh,MANAGED)
    iid,v,f,n=mesh_read(live_mesh)
    live_curve=HERE/'Live_955A_V4_Sail.npz'
    np.savez_compressed(live_curve,iid=iid,v=v,f=f,n=n)
    build.update(baseline=str(latest),baseline_sha256=digest(latest),
                 baseline_grouped=str(grouped_path),baseline_curve=str(live_curve),
                 candidate_sha256=digest(model))
    record.write_text(json.dumps(build,indent=2),'utf-8')


if __name__=='__main__':
    run()

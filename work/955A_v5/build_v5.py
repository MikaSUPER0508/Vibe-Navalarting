from copy import deepcopy
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'955A_v4'))
from build_v4 import MANAGED, Ship, Source, digest, triangles_for, world
from front import sail
from hatches import refit_sail_fittings
from markings import TextureSurface
from sail_curve import evaluate, mesh_read
from stripes import build as make_stripes
from traces import bow_details, deck_hatches

EXCLUDED={'Sail','Sail fittings','Deck hatches','Bow fairings','Hatch ears',
          'White waterline','Walkway trim'}


def build(reference):
    baseline=HERE/'Input_955A_V4.na'
    source=Source(reference)
    tex=TextureSurface(source)
    ship=Ship(baseline,excluded=EXCLUDED,description='955A V5 | submerged exterior')
    hull=triangles_for(ship,'Main hull','Round hull')
    iid,node=sail(ship,source,hull)
    root=ET.Element('root')
    ET.SubElement(root,'ship').append(deepcopy(node))
    trial=HERE/'SailCandidate.na'
    trial_mesh=HERE/'SailCandidate.txt'
    ET.ElementTree(root).write(trial,encoding='utf-8')
    evaluate(trial,trial_mesh,MANAGED)
    read_iid,v,f,n=mesh_read(trial_mesh)
    assert read_iid==iid
    refit_sail_fittings(ship,source,world(node,v)[f])
    hatches=deck_hatches(ship,tex,hull)
    bow=bow_details(ship,source,tex,hull)
    stripe=make_stripes(ship,tex,hull)
    print(json.dumps({g:len(ids) for g,ids in ship.groups.items()},indent=2),flush=True)
    candidate=HERE/'955A_V5.na'
    groups=ship.write(candidate)
    final_mesh=HERE/'SailFinal.txt'
    evaluate(candidate,final_mesh,MANAGED)
    assert trial_mesh.read_bytes()==final_mesh.read_bytes()
    sail_mesh=HERE/'SailMesh.npz'
    np.savez_compressed(sail_mesh,iid=iid,v=v,f=f,n=n)
    np.savez_compressed(HERE/'Planned701.npz',ids=list(ship.planned),
                        vertices=list(ship.planned.values()))
    report={'baseline':str(baseline),'baseline_sha256':digest(baseline),
            'reference':str(reference),'reference_sha256':digest(reference),
            'candidate_sha256':digest(candidate),'sail_mesh_sha256':digest(sail_mesh),
            'removed_ids':ship.removed,'groups':groups,'deck_outlines':hatches,
            'bow_outlines':bow,**stripe}
    (HERE/'Build.json').write_text(json.dumps(report,indent=2),'utf-8')


if __name__=='__main__':
    build(Path(sys.argv[1]).resolve())

import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'955A_v2'))
from core import Ship, Source, digest, mesh, world
from hatches import bow_outlines, hatch_set, refit_sail_fittings
from sail_curve import evaluate, mesh_read, sail
from waterline import build_marks

EXCLUDED = {'Sail','Sail fittings','Deck lines','Deck hatches','Bow fairings'}
MANAGED = Path('D:/STEAM/steamapps/common/NavalArt/NavalArt_Data/Managed')


def triangles_for(ship,*groups):
    by_id = {int(p.get('instanceId')):p for p in ship.ship.findall('part')}
    triangles=[]
    for group in groups:
        for iid in ship.groups[group]:
            v,f=mesh(by_id[iid])
            triangles.append(v[f])
    return np.concatenate(triangles)


def authored_groups(baseline, output):
    live=ET.parse(baseline)
    live_parts={p.get('instanceId'):p.get('id') for p in live.findall('./ship/part')}
    saved=ET.parse(HERE.parent/'955A_v3'/'955A_V3.na')
    authored={p.get('instanceId'):p.get('id') for p in saved.findall('./ship/part')}
    assert live_parts==authored
    live.find('./ship').remove(live.find('./ship/partGroups'))
    live.find('./ship').append(deepcopy(saved.find('./ship/partGroups')))
    path=output/'Grouped_955A_V3.na'
    live.write(path,encoding='utf-8',xml_declaration=True)
    return path


def run(baseline,reference,output):
    source=Source(reference)
    grouped=authored_groups(baseline,output)
    ship=Ship(grouped,excluded=EXCLUDED,description='955A V4 | submerged exterior')
    hull=triangles_for(ship,'Main hull','Round hull')
    iid,node,rings=sail(ship,source,hull)
    standin=ET.Element('root')
    ET.SubElement(standin,'ship').append(deepcopy(node))
    trial=output/'SailCandidate.na'
    trial_mesh=output/'SailCandidate.txt'
    ET.ElementTree(standin).write(trial,encoding='utf-8',xml_declaration=True)
    evaluate(trial,trial_mesh,MANAGED)
    read_iid,v,f,n=mesh_read(trial_mesh)
    assert iid==read_iid
    refit_sail_fittings(ship,source,world(node,v)[f])
    hatches=hatch_set(ship,source,hull)
    bow=bow_outlines(ship,source,hull)
    marks=build_marks(ship,source,hull,triangles_for(ship,'Bow fairings'))
    observed={name:len(ids) for name,ids in ship.groups.items()}
    print(json.dumps({**observed,'total':sum(observed.values())},indent=2),flush=True)
    candidate=output/'955A_V4.na'
    groups=ship.write(candidate)
    final_mesh=output/'SailFinal.txt'
    evaluate(candidate,final_mesh,MANAGED)
    assert trial_mesh.read_bytes()==final_mesh.read_bytes()
    sail_mesh=output/'SailMesh.npz'
    np.savez_compressed(sail_mesh,iid=iid,v=v,f=f,n=n)
    np.savez_compressed(output/'Planned701.npz',ids=list(ship.planned),
                        vertices=list(ship.planned.values()))
    report={'baseline':str(baseline),'baseline_sha256':digest(baseline),'grouped_v3':str(grouped),
            'reference':str(reference),'reference_sha256':digest(reference),
            'candidate_sha256':digest(candidate),'sail_mesh_sha256':digest(sail_mesh),
            'sail_stations_m':rings,'groups':groups,'removed_ids':ship.removed,
            'hatches':hatches,'bow_closed_covers':bow,**marks}
    (output/'Build.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('baseline',type=Path)
    parser.add_argument('reference',type=Path)
    parser.add_argument('--out',type=Path,default=HERE)
    args=parser.parse_args()
    run(args.baseline.resolve(),args.reference.resolve(),args.out.resolve())

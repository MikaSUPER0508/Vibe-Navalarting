from pathlib import Path
import copy
import json
import shutil
import sys
import xml.etree.ElementTree as ET

D=Path(__file__).resolve().parent
LAST=D.parent/'petro_v12_openings_fair_20261121'
NATIVE=D.parent/'petro_v11_refine_20261121'
sys.path.insert(0,str(LAST))
from common import (np, ng, load, sha, canon, vec, actual_mesh, read_freeform,
                    write_json, PRIOR_BUILD, GRID, union_all, Polygon, Point, LineString)
from check_curves import hits_along, outside_x

STATE=json.loads((LAST/'STATE.json').read_text('utf8'))
LIVE=Path(STATE['ship_file'])
SOURCE=D/'input.na'
BASE_MESH=D/'before_mesh.txt'
OBJ_SOURCE=PRIOR_BUILD['sources']['historical_obj']


def snapshot():
    digest=sha(LIVE)
    assert digest==STATE['sha256'], 'Review newer edited V13 before modeling'
    if not SOURCE.exists():
        with SOURCE.open('xb') as stream:
            stream.write(LIVE.read_bytes())
    assert sha(SOURCE)==sha(LIVE)==digest
    root,parts=load(SOURCE)
    liner=[i for i,p in parts.items() if p.get('id')=='1669']
    assert liner==[PRIOR_BUILD['anchor']['new_1669']]
    write_json(D/'snapshot.json',dict(file=str(LIVE),sha256=digest,parts=len(parts),liner=liner[0],
               reference_obj=OBJ_SOURCE,transform=PRIOR_BUILD['sources']['obj_transform']))


def inputs():
    root,by=load(SOURCE)
    part=next(p for p in by.values() if p.get('id')=='1669')
    v,f,k=read_freeform(BASE_MESH,part)
    return root,by,part,(v,f,k)


def bow_meshes(by, skip=()):
    for i,p in by.items():
        if i in skip or p.get('id')=='1669':
            continue
        center=vec(p,'position')
        if center[2]<88 or center[2]>120 or center[1]<2.:
            continue
        result=actual_mesh(p)
        if not result:
            continue
        v,f=result
        a=v.min(0);b=v.max(0)
        if b[1]>4.95 and a[2]<107.2 and b[2]>102.3:
            yield i,p,v,f


if __name__=='__main__':
    snapshot()
    print((D/'snapshot.json').read_text('utf8'))

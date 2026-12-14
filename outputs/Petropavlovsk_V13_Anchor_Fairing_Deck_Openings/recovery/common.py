from pathlib import Path
import copy
import json
import hashlib
import shutil
import sys
import xml.etree.ElementTree as ET

D=Path(__file__).resolve().parent
PRIOR=D.parent/'petro_v11_refine_20261121'
sys.path.insert(0,str(PRIOR))
from model import (ng,actual_mesh,canon,flat_top,footprint,vec,groups,fmt,load,sha,
                   chase_runs,prism,with_closed_seams,polygon_parts,GRID,DEPOT)
import numpy as np
from shapely import get_parts,union_all
from shapely.geometry import Point,Polygon,LineString,box
from scipy.spatial import cKDTree

FINAL_STATE=json.loads((PRIOR/'STATE.json').read_text('utf8'))
LIVE=Path(FINAL_STATE['installed_file'])
PRIOR_BUILD=json.loads((PRIOR/'build_report.json').read_text('utf8'))
SOURCE=D/'input.na'


def snapshot():
    if not SOURCE.exists():
        shutil.copy2(LIVE,SOURCE)
    assert sha(SOURCE)==sha(LIVE),'Current V12 changed since this task began'
    expected=sha(SOURCE)
    assert expected==FINAL_STATE['sha256'], 'Review current save edits before selecting parts'
    (D/'snapshot.json').write_text(json.dumps(dict(file=str(LIVE),sha256=expected,
        reference_obj=PRIOR_BUILD['sources']['historical_obj'],anchor_id=PRIOR_BUILD['anchor']['new_1669'],
        target_parts=len(load(SOURCE)[1])),ensure_ascii=False,indent=2),'utf8')


def write_json(path,value):
    Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2),'utf8')


def read_freeform(path,part):
    lines=Path(path).read_text('utf-8-sig').splitlines()
    marker,i,nv,nf=lines[0].split();nv,nf=int(nv),int(nf)
    assert marker=='part' and i==part.get('instanceId') and 1+nv+nf==len(lines)
    vp=np.array([list(map(float,q.split()[1:])) for q in lines[1:1+nv]])
    fp=np.array([list(map(int,q.split()[1:])) for q in lines[1+nv:]])
    v=vec(part,'position')+(vp*vec(part,'scale'))@ng.rotation(part.find('rotation')).T
    return v,fp[:,:3],fp[:,3]


def mesh_at(e,y=None):
    mesh=actual_mesh(e)
    if mesh is None:
        return None
    if y is not None and not (mesh[0][:,1].min()-1e-6<=y<=mesh[0][:,1].max()+1e-6):
        return None
    return mesh


if __name__=='__main__':
    snapshot()
    print((D/'snapshot.json').read_text('utf8'))

import json
from pathlib import Path
import sys

import numpy as np

from build_v7 import HERE,digest,mesh,read
from build_v4 import MANAGED
from contact import extrusion
from details import Surface
from export_view import export
from install import install
from sail_curve import evaluate,mesh_read


def validate_fairings():
    target=HERE/'955A_V7.na'
    parts,groups=read(target)
    hull=np.concatenate([v[f] for i in groups['Main hull']+groups['Round hull']
                         for v,f in [mesh(parts[i])]])
    surfaces={s:Surface(hull,0,s) for s in (-1,1)}
    distances=[]
    for i in groups['Hull fittings']:
        v,f=mesh(parts[i])
        depth,side,inside=extrusion(v)
        assert depth==0
        f=f[np.all(inside[f],axis=1)]
        for x,y,z in np.r_[v[inside],v[f].mean(1)]:
            h=surfaces[side].outward(z,y)
            assert h is not None
            distances.append(h-side*x)
    assert min(distances)>.001
    path=HERE/'Verification.json'
    r=json.loads(path.read_text('utf-8'))
    r['fairing_foot']={'parts':len(groups['Hull fittings']),'samples':len(distances),
                       'minimum_seat_mm':1000*float(min(distances))}
    path.write_text(json.dumps(r,indent=2),'utf-8')
    print('Fairings:',r['fairing_foot'])


def view_models():
    original=HERE/'Grouped_955A_V6.na'
    candidate=HERE/'955A_V7.na'
    recovered=HERE/'SailLive.txt'
    evaluate(candidate,recovered,MANAGED)
    iid,v,f,n=mesh_read(recovered)
    curve=HERE/'SailLive.npz'
    np.savez_compressed(curve,iid=iid,v=v,f=f,n=n)
    coamings=HERE.parent/'955A_v6'/'Coamings.npz'
    export(HERE/'Before.obj',model=original,coamings=coamings,sail_mesh=curve)
    export(HERE/'After.obj',model=candidate,coamings=coamings,sail_mesh=curve)


def ship_save():
    target=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/955A_V7.na'
    install(target,HERE/'955A_V7.na',HERE/'Installation.json',
            source_name='955A_V6.na',verification_path=HERE/'Verification.json')


if __name__=='__main__':
    validate_fairings()
    if '--render' in sys.argv:
        view_models()
    if '--install' in sys.argv:
        ship_save()

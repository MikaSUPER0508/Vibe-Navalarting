import json
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'955A_v5'))
from build_v5 import Ship, Source, TextureSurface, digest, triangles_for
from core import mesh
from coamings import COMPONENTS, fit
from lattice import build as lattice
from white_line import make as waterline

EXCLUDED={'White waterline','Walkway borders','Walkway diagonals'}


def select_frames(ship,src):
    # V5 inherited this group intact. Its first 78 pieces are the two
    # long flank fairings. The next 108 are twelve nine-piece details.
    ids=ship.groups['Hull fittings']
    by_id={int(p.get('instanceId')):p for p in ship.ship.findall('part')}
    assert len(ids)==78+9*len(COMPONENTS)
    for k,chunk in zip(COMPONENTS,np.asarray(ids[78:]).reshape(-1,9)):
        reference=src.components('Hull')[k].mean((0,1))
        built=np.concatenate([mesh(by_id[i])[0] for i in chunk]).mean(0)
        assert np.linalg.norm(reference-built)<.47,(k,reference,built)
    for i in ids[78:]:
        ship.ship.remove(by_id[i])
    ship.removed=sorted(set(ship.removed)|set(ids[78:]))
    ship.groups['Hull fittings']=ids[:78]
    return ids[78:]


def build():
    baseline=HERE/'Input_955A_V5.na'
    historic=json.loads((HERE.parent/'955A_v5'/'Build.json').read_text('utf-8'))
    reference=Path(historic['reference'])
    src=Source(reference)
    tex=TextureSurface(src)
    ship=Ship(baseline,excluded=EXCLUDED,description='955A V6 | submerged exterior')
    replaced=select_frames(ship,src)
    hull=triangles_for(ship,'Main hull','Round hull')
    stock=np.load(HERE/'Coamings.npz')
    frames=fit(ship,src,hull,stock)
    grille=lattice(ship,tex,hull)
    white=waterline(ship,tex,hull)
    outfile=HERE/'955A_V6.na'
    observed={g:len(v) for g,v in ship.groups.items()}
    print(json.dumps(observed|{'total':sum(observed.values())},indent=2),flush=True)
    groups=ship.write(outfile,limit=3000)
    np.savez_compressed(HERE/'Planned701.npz',ids=list(ship.planned),vertices=list(ship.planned.values()))
    report={'candidate_sha256':digest(outfile),'baseline':str(baseline),'baseline_sha256':digest(baseline),
            'reference':str(reference),'reference_sha256':digest(reference),'groups':groups,
            'removed':ship.removed,'frame_replaced':replaced,'stock_frames':frames,
            'grille_runs':grille,'white_line':white}
    (HERE/'Build.json').write_text(json.dumps(report,indent=2),'utf-8')


if __name__=='__main__':
    build()

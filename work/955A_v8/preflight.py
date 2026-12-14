from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from build_v8 import BASE,HERE,digest,mesh,read
from build_v4 import MANAGED
from contact import ProjectedSurface,extrusion
from core import world
from details import Surface
from export_view import export
from fit_skin import bounds,samples
from install import install
from sail_curve import evaluate,mesh_read


def verify_interfaces():
    report_path=HERE/'Verification.json'
    report=json.loads(report_path.read_text('utf-8'))
    model=HERE/'955A_V8.na'
    assert report['candidate_sha256']==digest(model)
    p,g=read(model)
    h=np.concatenate([v[f] for i in g['Main hull']+g['Round hull'] for v,f in [mesh(p[i])]])
    surfaces={s:Surface(h,0,s) for s in (-1,1)}
    stock=np.load(HERE/'Stock.npz')
    flow=report['physics']
    clearance={}
    for i in flow['engines']+flow['tanks']+flow['fins']+[flow['trim']]:
        raw=stock[p[i].get('id')+'_v']
        coords=world(p[i],raw)
        values=[]
        for x,y,z in coords:
            sign=1 if x>=0 else -1
            skin=surfaces[sign].outward(z,y)
            if skin is None:
                nearby=[surfaces[sign].outward(z+off,y) for off in (-.00003,.00003)]
                skin=max(r for r in nearby if r is not None)
            values.append(skin-sign*x)
        assert min(values)>0,(i,min(values))
        clearance[i]=float(min(values))
    paint=[]
    for group in ('Walkway borders','Walkway diagonals','White waterline','Draft marks'):
        for i in g[group]:
            v,_=mesh(p[i])
            if v[:,2].max()>58.6 and v[:,2].min()<60.24:
                if (mode:=extrusion(v)) is not None:
                    paint.append((group,i,v,mode))
    for info in report['fragment_merges']:
        i=info['kept']
        v,_=mesh(p[i])
        paint.append(('Deck compacted',i,v,extrusion(v)))
    projected={}
    margins={}
    for group,i,v,(axis,sign,inward) in paint:
        key=(axis,sign)
        if key not in projected:
            projected[key]=ProjectedSurface(h,axis,sign)
        surface=projected[key]
        outer,bottom=bounds(v,surface,samples(v,surface,inward))
        if min(outer)<.001 or max(bottom)>-.001:
            raise ValueError(f'{group} #{i}: min visible {min(outer)}, top foot {max(bottom)}')
        margins[i]=[float(min(outer)),float(-max(bottom))]
    report['internal_stock_clearance_m']=clearance
    report['paint_rechecked_around_edits']={'parts':len(margins),
        'minimum_visible_mm':1000*min(a[0] for a in margins.values()),
        'minimum_seat_mm':1000*min(a[1] for a in margins.values())}
    report_path.write_text(json.dumps(report,indent=2),'utf-8')
    print(report['paint_rechecked_around_edits'], 'physical mesh clearance', min(clearance.values()))


def export_previews():
    txt=HERE/'SailActual.txt'
    evaluate(HERE/'955A_V8.na',txt,MANAGED)
    iid,v,f,n=mesh_read(txt)
    out=HERE/'SailActual.npz'
    np.savez_compressed(out,iid=iid,v=v,f=f,n=n)
    mesh_parts=HERE/'Stock.npz'
    for name,model in [('Before',HERE/'Grouped_955A_V7.na'),('After',HERE/'955A_V8.na')]:
        export(HERE/(name+'.obj'),model=model,sail_mesh=out,coamings=mesh_parts)


if __name__=='__main__':
    if '--publish' in sys.argv:
        target=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/955A_V8.na'
        install(target,HERE/'955A_V8.na',HERE/'Installation.json',
                source_name='955A_V7.na',verification_path=HERE/'Verification.json')
    else:
        verify_interfaces()
        if '--render' in sys.argv:
            export_previews()

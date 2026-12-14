import argparse
import json
from pathlib import Path

import numpy as np

from core import HERE, REFERENCE, Ship, Source, digest, mesh
from details import fittings, pump
from hybrid import construct
from markings import transfer


def run(base, ref, output):
    output.mkdir(parents=True,exist_ok=True)
    src = Source(ref)
    ship = Ship(base)
    stations = construct(ship,src)
    pump_profile = pump(ship,src)
    lookup = {int(p.get('instanceId')):p for p in ship.ship.findall('part')}

    def group_surface(names):
        t = []
        for name in names:
            for iid in ship.groups[name]:
                v,f = mesh(lookup[iid])
                t.append(v[f])
        return np.concatenate(t)

    hull = group_surface(['Main hull','Round hull'])
    sail = group_surface(['Sail'])
    fittings(ship,src,hull,sail)
    paint = transfer(ship,src,hull)
    print({name:len(ids) for name,ids in ship.groups.items()}, flush=True)
    candidate = output/'955A_V2.na'
    groups = ship.write(candidate)
    np.savez_compressed(output/'Planned701.npz',ids=list(ship.planned),vertices=list(ship.planned.values()))
    report = {
        'baseline': str(base),
        'baseline_sha256': digest(base),
        'reference': str(ref),
        'reference_sha256': digest(ref),
        'candidate_sha256': digest(candidate),
        'stations_m': stations,
        'pump': pump_profile,
        'removed_ids': ship.removed,
        'groups': groups,
        **paint,
    }
    (output/'Build.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(groups,'total',sum(groups.values()))
    print(paint)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--baseline',default=HERE/'Input_955A_V1.na',type=Path)
    parser.add_argument('--reference',default=REFERENCE,type=Path)
    parser.add_argument('--out',default=HERE,type=Path)
    a = parser.parse_args()
    run(a.baseline.resolve(),a.reference.resolve(),a.out.resolve())

import numpy as np
from base import ng
from edit import unit


def segment_probes(meshes,openings):
    report=[]
    for q in openings:
        if "clear_path" not in q:
            continue
        knots=np.asarray(q["clear_path"])
        low,high=knots.min(0)-1.4,knots.max(0)+1.4
        faces=np.concatenate([v[f] for v,f in meshes.values()
            if (v.max(0)>=low).all() and (v.min(0)<=high).all()])
        segments=[]
        for start,end in zip(knots,knots[1:]):
            d=unit(end-start)
            length=np.linalg.norm(end-start)
            u=unit(np.array([1.,0.,0.])-d*d[0])
            w=np.cross(d,u)
            tests={}
            for radius in (0.,.06,.09,.12):
                angles=np.linspace(0,2*np.pi,32,endpoint=False) if radius else [0.]
                hits=0
                for a in angles:
                    point=start+radius*(u*np.cos(a)+w*np.sin(a))
                    t=ng.ray_hits(point,d,faces)
                    hits+=int((t<length+.00004).any())
                tests[str(radius)]={"rays":len(angles),"blocked":hits}
            segments.append(dict(length_m=float(length), probes=tests))
        report.append(dict(name=q["name"],segments=segments, knots=knots.tolist()))
    return report


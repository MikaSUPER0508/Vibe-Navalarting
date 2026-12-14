"""Plot the isolated bow refit and report actual OBJ hull section offsets."""
import json
from pathlib import Path
import sys

import numpy as np

from bow import width, verify, AFT, FORE, FORECASTLE, section
from geometry import HERE, OBJ, document, load_source, ng
from render import panel, ship_scene, source_scene
from study import hull_surfaces


def native_shell(parts, ids):
    triangles = []
    for i in ids:
        v,f=ng.mesh(parts[i])
        triangles.append(v[f])
    return np.concatenate(triangles)


def errors(record, part_path):
    _,_,parts,_ = document(part_path)
    _,_,old,_ = document(HERE/"input.na")
    skin = hull_surfaces(load_source(OBJ))
    before = native_shell(old, record["original_replaced"])
    after = native_shell(parts, [i for band in record["bands"] for i in band["parts"]])
    out = {}
    for a,b,h in ((AFT,FORECASTLE,(3.18,3.38,3.6,3.8,4.,4.28,4.5,4.8,5.1,5.35)),
                  (FORECASTLE,89.1,(3.18,3.6,4.1,4.28,4.5,4.8,5.1,5.35)),
                  (89.1,98.022,(3.18,3.6,4.1,4.28,4.5,4.8,5.1,5.35,5.7,6.1,6.4,6.8,7.2,7.6)),
                  (98.022,FORE,(3.18,3.6,4.1,4.28,4.5,4.8,5.1,5.35,5.7,6.1,6.4,6.8,7.2,7.6))):
        source_error = []
        for z in np.arange(a+.0625,b,.125):
            ss,oo,nn = [section(geom,z) for geom in (skin,before,after)]
            for y in h:
                for side in (1,-1):
                    w0 = width(ss,y,side)
                    w1 = width(oo,y,side)
                    w2 = width(nn,y,side)
                    source_error.append((abs(w1-w0),abs(w2-w0),float(z),y,side,w0,w1,w2))
        arr = np.asarray(source_error)
        summary = {}
        for k, name in enumerate(["V27","candidate"]):
            summary[name] = {
                "mean_mm":round(1000.*float(arr[:,k].mean()),3),
                "p95_mm":round(1000.*float(np.quantile(arr[:,k],.95)),3),
                "max_mm":round(1000.*float(arr[:,k].max()),3),
                "worst_point":list(source_error[int(np.argmax(arr[:,k]))]),
            }
        out[f"z{a:.3f}-{b:.3f}"] = summary
    return out


def main(path):
    panels = [
        ("右舷蓝标全段", (0,5,64), (1,.03,.0), 7., (35,105,2.,8.0)),
        ("右舷艏楼真实折线", (0,5.2,91), (1,.12,.04), 20., (78,104,2.,8.0)),
        ("左舷艏楼真实折线", (0,5.2,91), (-1,.12,.04), 20., (78,104,2.,8.0)),
    ]
    inputs = [("施里芬 OBJ ×15", *source_scene()),("实档 V27", *ship_scene(HERE/"input.na")),
              ("船壳候选", *ship_scene(path))]
    panel(HERE/"bow_comparison.png",inputs,panels,"前船体回读对照")
    record = json.loads((HERE/"bow_trial_report.json").read_text(encoding="utf-8"))
    print(json.dumps(errors(record,path),ensure_ascii=False,indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))

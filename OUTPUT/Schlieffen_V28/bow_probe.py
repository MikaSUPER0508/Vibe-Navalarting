from collections import defaultdict

import numpy as np

from geometry import HERE, OBJ, color, document, load_source, ng, profile
from study import BOW, FORWARD, hull_surfaces


def widths(skin, z, ys):
    sec = profile(skin, 2, z)
    return [max((p[0] + (q[0] - p[0]) * ((y - p[1]) / (q[1] - p[1]))
                 for p, q in sec if abs(p[1] - q[1]) > 1e-10
                 and min(p[1], q[1]) <= y <= max(p[1], q[1])), default=float("nan"))
            for y in ys]


def main():
    _, _, parts, groups = document(HERE / "input.na")
    src = load_source(OBJ, {BOW, FORWARD})
    skin = hull_surfaces(src)
    keys = (3.0775, 3.0801, 3.17, 3.61, 4.28, 4.8, 5.390, 5.4794, 5.50, 6.050, 6.63, 7.40, 7.739)
    print(keys)
    for z in (36.63, 38.1733, 40.145, 43.66, 46.5, 47.33, 49.93, 50.2233, 52.2,
              55, 56.7867, 57.045, 61.89, 63.35, 64.0635, 66.42, 69.72, 71.7667, 76.09,
              77.1133, 82.46, 87.06, 89.1, 90.13, 91.665, 94.73, 97.8, 98.022, 99.2,
              100.6, 102, 104.55, 106):
        print(f"{z:9.4f}", np.array(widths(skin, z+.00001, keys)).round(4))
    print("live")
    for iid in (1237, 1247, 1258, 1259, 1260, 1261, 1268, 1269, 1270, 1276, 1277, 1278, 1286,
                1296, 1306, 1316, 1324, 1334, 70000, 70001, 270001, 270002, 270003, 270004,
                270005, 270006, 270012, 270025, 270033, 270037, 270045, 270048, 270049,
                270055, 270057, 270058, 1412, 1417, 1418, 1419, 1420, 7459, 7460, 11925,11926):
        p = parts[iid]
        v, f = ng.mesh(p)
        print(iid,p.attrib,color(p),v[v[:,0]>0].round(5).tolist())


if __name__ == "__main__":
    main()

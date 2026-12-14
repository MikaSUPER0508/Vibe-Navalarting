from survey_v41 import *
from build_v37 import top_faces
from shapely.geometry import Polygon,LineString
from shapely import get_coordinates
from scipy.spatial import cKDTree

_,ship,p=read(BASE);gs=group_ids(ship)
G={i:N.mesh(part) for i,part in p.items() if part.get('id') in ('701','0')}
C={i:p[i].find('color').get('hex') for i in G}
np.set_printoptions(precision=6,suppress=True)
print('stern edge, support')
for i in [*gs['Deck Edges'],*gs['Deck']]:
    if i not in G:continue
    v,f=G[i];lo,hi=v.min(0),v.max(0)
    if lo[2]<=-51.8 and hi[2]>=-62.2 and lo[1]>2.4 and hi[1]<4.1:
        if C[i]!='503435' or max(abs(v[:,0]))>5.65:
            print(i,C[i],lo,hi, v.tolist() if C[i]!='503435' else '')
print('cap seam station discrepancies')
for sign,ids in [(-1,[7855,7853,7851,7849,7847,7845,7805,7807,7809,7811,7813,7815,7831,7832,7835,7836,7859,7839,7840,8,7817,7819,7821,7823,7825,7827,7829,13057,13063,13067,13071,13075,13079,13083,13087,13091]),
                (1,[7856,7854,7852,7850,7848,7846,7806,7808,7810,7812,7814,7816,7833,7834,7837,7838,7860,7842,7843,7844,7818,7820,7822,7824,7826,7828,7830,13060,13065,13069,13073,13077,13081,13085,31,13091])]:
    for i,j in zip(ids,ids[1:]):
        u=G[i][0].copy(); v=G[j][0].copy()
        if i!=8:u[:,2]-=.1
        if j not in (8,13091):v[:,2]-=.1
        a=u[abs(u[:,2]-u[:,2].max())<.00001]
        b=v[abs(v[:,2]-v[:,2].min())<.00001]
        dm=np.linalg.norm(a[:,None]-b,axis=-1)
        d=dm.min(1)
        if d.max()>.0003:
            print(i,j,d.tolist(),a.tolist(),b.tolist())
for i in [7831,7832,7833,7834,7835,7836,7837,7838,7839,7840,7842,7843,7844,8]:
    print(i,G[i][0].tolist())
print('side screens relevant')
for i in gs['Upper Screens']:
    if i not in G:continue
    v,f=G[i];lo,hi=v.min(0),v.max(0)
    if lo[2]>10 and hi[2]<28 and min(abs(v[:,0]))>6.35 and min(lo[1],hi[1])<3.7:
        print(i,lo,hi,v.tolist())

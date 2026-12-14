from pathlib import Path
import xml.etree.ElementTree as ET
import json

from solid import D, F, MODEL, f32_world
from preview import np


def triangles():
    data=json.loads((D/'solid_band_build.json').read_text(encoding='utf-8'))
    parts=ET.parse(MODEL).findall('./ship/part')
    return np.concatenate([f32_world(p)[F[r['outer_triangles']]] for p,r in zip(parts,data['records']) if r['outer_triangles']])


def cut(tris,z):
    edges=np.array([[0,1],[1,2],[2,0]])
    z0=tris[:,edges[:,0],2]
    z1=tris[:,edges[:,1],2]
    t,i=np.where((z0<z)!=(z1<z))
    a,b=tris[t,edges[i,0]],tris[t,edges[i,1]]
    k=(z-a[:,2])/(b[:,2]-a[:,2])
    return (a+k[:,None]*(b-a))[:,:2].reshape(-1,2,2)


def crossing(segments,y):
    a,b=segments.transpose(1,0,2)
    ay,by=a[:,1],b[:,1]
    mask=((ay<y)!=(by<y)) & (abs(by-ay)>1e-10)
    if not mask.any():
        return []
    x=a[mask,0]+(y-ay[mask])*(b[mask,0]-a[mask,0])/(by[mask]-ay[mask])
    return sorted(x)


if __name__=='__main__':
    t=triangles()
    for z in [-103.025,-102.99,-102.90,-102.75,-102.5,-102,-101,-99,-95,-91,-86,-80,-77,-76,-74,-70,-69.5,-68,-67.95,-67.93,-67,-65,-50,-10,20,55,70,90,99,101,102,103,104,105,106,106.899]:
        s=cut(t,z)
        lo,hi=s[:,:,1].min(),s[:,:,1].max()
        ys=[-6,-5,-4,-3,-2,-1,0,.75,1.5,2.5,3.5,4.5,5,5.4,5.5,6.5,7.5,8.15,8.248,8.252,9.7,9.8,10.5]
        info=[]
        for y in ys:
            x=crossing(s,y)
            if x: info.append(f'{y:g}={max(abs(q) for q in x):.2f}'+(f'({len(x)})' if len(x)>2 else ''))
        flat=np.array([a for a in s.reshape(-1,2) if a[1]>=hi-.002])
        near=np.max(abs(flat[:,0]))
        print(z,f'{lo:.4f}..{hi:.4f}; top halfwidth {near:.2f}', ' '.join(info))

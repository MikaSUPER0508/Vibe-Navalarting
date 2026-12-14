from pathlib import Path
import sys

import numpy as np

from study import load, components, indices


def section(triangles, axis, position, dimensions):
    a = triangles
    b = np.roll(a, 1, axis=1)
    va, vb = a[:,:,axis], b[:,:,axis]
    hit = (va < position) != (vb < position)
    row, col = np.where(hit)
    t = (position-va[row,col])/(vb[row,col]-va[row,col])
    points = a[row,col] + t[:,None]*(b[row,col]-a[row,col])
    if len(points) == 0:
        raise ValueError(f'Empty section axis {axis} at {position}')
    assert np.all(row[0::2] == row[1::2])
    return points[:,dimensions].reshape(-1,2,2)


def crossing(segments, axis, pos):
    a,b = segments[:,0],segments[:,1]
    with np.errstate(divide='ignore',invalid='ignore'):
        t = (pos-a[:,axis])/(b[:,axis]-a[:,axis])
    good = (t >= -1e-7) & (t <= 1+1e-7)
    return a[good,1-axis] + t[good]*(b[good,1-axis]-a[good,1-axis])


def color_study(vertices, uv, faces, textures):
    rows = []
    for face in faces:
        ids,uids = zip(*face[:3])
        tri = vertices[list(ids)]
        a,b,c = tri
        weight = abs(np.cross(b-a,c-a)[0])
        if weight < 1e-6:
            continue
        im = np.asarray(textures[face[3]])
        for i in range(1,16):
            for j in range(1,17-i):
                w = np.array([i,j,18-i-j])/18
                x,y,z = w @ tri
                u,v = w @ uv[list(uids)]
                red,green,blue = im[int((1-v)%1*len(im)),int(u%1*im.shape[1])].astype(int)
                rows.append([x,y,z,red,green,blue,weight])
    return np.array(rows)


if __name__ == '__main__':
    v,uv,obj,tex,digest = load(Path(sys.argv[1]))
    faces = components(v,obj['5'])[0]
    t = v[indices(faces)]
    values,counts = np.unique(t[:,:,2].ravel(),return_counts=True)
    print('z keys',np.round(values[counts>50],4))
    for z in [-53.911,-53.7,-53,-52,-50,-48,-45,-40,-35,-30,-25,-20,-10,0,10,20,30,35,40,45,48,50,51,52,53,53.5,54,54.069]:
        try:
            st = section(t,2,z,(0,1))
        except ValueError:
            continue
        p=st.reshape(-1,2)
        print('z',z,'XY',np.round(p.min(0),3),np.round(p.max(0),3),'intersections',len(st))
    c = color_study(v,uv,faces,tex)
    np.save(Path(__file__).with_name('source_hull_colors.npy'),c)
    for z in range(-50,51,10):
        near = c[(abs(c[:,2]-z)<5) & (abs(c[:,0])>1)]
        statuses = []
        for y in np.arange(-.6,.81,.1):
            q=near[abs(near[:,1]-y)<.05]
            if len(q):
                statuses.append(f'{y:+.1f}:{(q[:,3]>1.32*q[:,4]+7).mean():.2f}')
        print(z,' '.join(statuses))

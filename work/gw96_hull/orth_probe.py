import json
import xml.etree.ElementTree as ET

from orthogonal import D, F, MODEL, OUT, SKEG_SUB_BANDS, SourceHull, YS, f32_world, normals, np
from preview import montage
from verify import surface_nearest


def load(path=MODEL,mapping=OUT/'station_build.json'):
    parts=ET.parse(path).findall('./ship/part')
    worlds=np.array([f32_world(p) for p in parts])
    rows=json.loads(mapping.read_text(encoding='utf-8'))['records']
    return parts,worlds,rows


def side_outer(parts,q,r):
    faces=[]
    color=[]
    for p,v,row in zip(parts,q,r):
        i=row['band']
        if i in SKEG_SUB_BANDS:
            chosen=[4,5,6,7]
        elif i>=len(YS)+2:
            chosen=[8,9]
            if i==len(YS)+3: chosen += [6,7]
            if i==len(YS)+5: chosen += [4,5]
        else:
            chosen=[4,5,6,7]
            if i==len(YS)+1 or (i<len(YS) and np.any(v[[0,4],1] < YS[i+1]-1e-5)): chosen += [8,9]
            if i==0 or (i<len(YS) and np.any(v[[2,6],1] > YS[i]+1e-5)): chosen += [10,11]
        t=v[F[chosen]]
        valid=np.linalg.norm(normals(t),axis=1)>1e-9
        faces.extend(t[valid])
        paint=p.find('color').get('hex')
        color.extend([[int(paint[k:k+2],16) for k in (0,2,4)]]*int(valid.sum()))
    return np.array(faces),np.array(color)


if __name__=='__main__':
    p,v,r=load()
    source=SourceHull()
    t,c=side_outer(p,v,r)
    forward=normals(v[:,F[:2]]).sum(1)[:,2]
    print('degenerate front',sum(forward<=0),'by station',sorted(set(row['station'] for row,a in zip(r,forward) if a<=0)),flush=True)
    print('occupied bounds',v.min((0,1)).tolist(),v.max((0,1)).tolist(),flush=True)
    cmap=np.repeat(np.array([[int(p.find('color').get('hex')[k:k+2],16) for k in (0,2,4)] for p in p]),12,axis=0)
    print(montage([('OBJ',source.tris,np.tile([123,150,163],(len(source.tris),1))),('Stationed hull',v[:,F].reshape(-1,3,3),cmap)],OUT/'GW96_Hull_Stationed_Comparison.png'),flush=True)
    bary=np.array([[1,0,0],[0,1,0],[0,0,1],[.5,.5,0],[.5,0,.5],[0,.5,.5],[1/3,1/3,1/3]])
    print('Final to OBJ',surface_nearest(source.tris,(bary @ t).reshape(-1,3)),flush=True)

from pathlib import Path
import sys,json
import numpy as np
from PIL import Image,ImageDraw
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'Grozovoi_V27'))
import build_v27 as T
from build_v27 import V,A,B,N,Q,R,S,ET,GROUP
from livery_v27 import SOURCE_TEX,BG
import livery_v27 as L
from texture_v20 import load_source

BASE=D/'input_live_V27.na'
LIVE=T.OUT.with_name('Grozovoi_V27.na').name
LIVE=T.PETRO.with_name(LIVE)
OUT=D/'Grozovoi_V28.na'
SHA='a6bfd4eb32314c1de2bc60915e7f22757b9b7e2da5727797a70968109b1fdd25'
v23=json.loads((D.parent/'Grozovoi_V23'/'Build.json').read_text('utf8'))
meta=v23['superstructures']
_,prior,groups=R.read(BASE)

COMPONENTS=['midfront0','midfront1','midfront2','midfront3','midfront4','midfront5','midfront118',
            'midfront379','midfront144','midback1','midback2','midback3','midback101','midback103']

def survey_faces():
    pos,uv,faces=load_source()
    valid=set()
    material=None
    for line in A.OBJ.with_suffix('.mtl').open(encoding='utf-8-sig'):
        x=line.split(maxsplit=1)
        if not x:continue
        if x[0]=='newmtl':material=x[1].strip()
        if x[0]=='map_Kd' and Path(x[1].strip()).name==SOURCE_TEX.name:
            valid.add(material)
    reg={}
    for m in valid:
        if m in faces:
            for xyz,face in zip(pos[faces[m][:,:,0]],faces[m]):
                reg[tuple(sorted(map(tuple,xyz.round(5))))]=face
    chosen=[];uvs=[];areas=[]
    for name in COMPONENTS:
        count=0
        for tri in V.source(name):
            q=reg.get(tuple(sorted(map(tuple,tri.round(5)))))
            if q is not None:
                chosen.append(pos[q[:,0]])
                uvs.append(uv[q[:,1]])
                areas.append(name)
                count+=1
        if not count:
            raise ValueError(name)
    return np.array(chosen),np.array(uvs),np.array(areas)

def source_views():
    t,uv,zones=survey_faces()
    texture=np.array(Image.open(SOURCE_TEX).convert('RGB'))
    opts=(L.Y1,L.Y0,L.Z0,L.Z1,L.SCALE,L.W,L.H)
    L.Y1,L.Y0,L.Z0,L.Z1,L.SCALE=17.,3.4,-42.,42.,18
    L.W,L.H=int((L.Z1-L.Z0)*L.SCALE),int((L.Y1-L.Y0)*L.SCALE)
    panels=[]
    all_samples=[]
    for side in (1,-1):
        depth,owner,q=L.raster(t,side,uv)
        idx=np.rint(np.mod(q*[1,-1],1)*[texture.shape[1]-1,texture.shape[0]-1]).astype(int)
        rgb=texture[idx[:,:,1],idx[:,:,0]]
        rgb[owner<0]=BG
        panels.append((f'OBJ x15 upper works side {side:+d}',rgb))
        all_samples.append((depth, owner, rgb, zones))
        print(side)
        for k in COMPONENTS:
            valid=(owner>=0)&(zones[owner]==k)
            if valid.any():
                print(k,valid.sum(),np.percentile(rgb[valid],[15,50,80],axis=0).round().astype(int).tolist())
    L.view(D/'Upper_UV_Survey.png',panels)
    L.Y1,L.Y0,L.Z0,L.Z1,L.SCALE,L.W,L.H=opts
    return all_samples

if __name__=='__main__':
    source_views()


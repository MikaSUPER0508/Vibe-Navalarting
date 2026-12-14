import json
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

import numpy as np

from core import F, SAIL, RadialBody, fmt, world
from details import Surface
from hybrid import max_width

HERE = Path(__file__).resolve().parent
V2 = HERE.parent/'955A_v2'


def paint(rgb):
    channels = [int(rgb[k:k+2],16)/255 for k in (0,2,4)]
    return {'color':dict(zip('rgba',[*channels,1.])),
            'specularLevel':3,'isLight':False,'deckType':'None'}


def freeform_part(ship, rings, group, color):
    r = np.array(rings)
    size = np.ptp(r.reshape(-1,3),axis=0)
    center = (r.max((0,1))+r.min((0,1)))/2
    n = r.shape[1]
    semantic = {0:'RightDeckEdge', n//2-1:'RightBottomEdge',
                n//2:'LeftBottomEdge', n-1:'LeftDeckEdge'}
    column = [dict(id=i+1,mirrorColumnId=n-i,semantic=semantic.get(i,'None')) for i in range(n)]
    rows=[]
    for j,r0 in enumerate((r-center)/size):
        rows.append({'id':j+1,'points':[{
            'id':j*n+i+1,'modelPosition':dict(zip('xyz',p.round(10))),
            'isFixed':False,'longitudinalCorner':j in (0,len(r)-1),
            'circumferentialCorner':i in (n//2-1,n//2),
        } for i,p in enumerate(r0)]})
    p=ship.stock(group,1669,center,(0,0,0),(1,1,1),color)
    node=ship.ship.findall('part')[-1]
    design=ET.Element('advancedHullDesign',formatVersion='5')
    payload = {
        'formatVersion':5,'edit':{'mirrorEnabled':True},
        'shape':{'axisScale':dict(zip('xyz',size.tolist())),'columns':column,'rings':rows,
                 'nextPointId':n*len(r)+1,'nextRingId':len(r)+1,'nextColumnId':n+1},
        'appearance':{**{name+'Paint':paint(color) for name in ('deck','side','waterline','bottom')},
                      'waterlineLowerY':-5.,'waterlineUpperY':-4.99},
        'collision':{'zSegments':8,'yLayers':4,'mergeAdjacent':True},
        'armor':{'baseMillimetres':10.,'nextRegionId':1,'deckPresetRoleId':-1,
                 'beltPresetRoleId':-1,'regions':[]},
    }
    ET.SubElement(design,'payload').text=json.dumps(payload,separators=(',',':'))
    node.insert(0,design)
    return p,node


def sail(ship, src, hull):
    body = RadialBody(src.components('Sail_Submerged')[0],72,'sail')
    surface = Surface(hull)
    raw = [23.993,24.009,24.045,24.11,24.24,24.47,24.83,25.38,26.05,27.25,
           30.4,34.3,38.1,41.45,42.65,43.5,44.18,44.64,
           44.87,44.965,45.012,45.05,45.088,45.128,45.24,45.45,45.65,45.83,45.877]
    fractions = np.array([0,.052,.126,.240,.379,.515,.665,.793,.891,.957,.985,1.])
    rings = []
    for z in raw:
        poly = body.ring(z)[0]
        deck = surface.outward(z,0)
        y_hi = poly[:,1].max()
        y_lo = min(y_hi-.075,deck-.25)
        y = y_lo+fractions*(y_hi-y_lo)
        widths = max_width(poly[:,:2],np.minimum(y,y_hi-1e-7))
        widths[-1] = .001
        right = np.c_[widths,y,np.full_like(y,z)][::-1]
        left = right[::-1].copy()
        left[:,0] *= -1
        rings.append(np.r_[right,left])
    iid,node = freeform_part(ship,rings,'Sail',SAIL)
    return iid,node,raw


def evaluate(save, mesh_path, managed):
    evaluator = V2/'Evaluate.exe'
    if not evaluator.exists():
        compiler = Path('C:/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe')
        subprocess.run([str(compiler),'/nologo','/out:Evaluate.exe','Evaluate.cs'],
                       cwd=V2,check=True)
    subprocess.run(['dotnet',str(evaluator),str(managed),str(save),str(mesh_path)],check=True)


def mesh_read(path):
    with path.open() as stream:
        _, iid, nv, nf, nn = stream.readline().split()
        arrays = [np.array([stream.readline().split()[1:] for _ in range(int(count))],dtype=t)
                  for count,t in [(nv,float),(nf,int),(nn,float)]]
        assert not stream.readline() and len(arrays[2])==3*len(arrays[1])
    return int(iid),arrays[0],arrays[1],arrays[2].reshape(-1,3,3)

import sys,numpy as np, xml.etree.ElementTree as E,collections
from pathlib import Path
sys.path.insert(0,'work/tools');from native_io import read701,PRE,element
def get(e):
 v=np.array([[float(e.find('vertexData').get(k+a)) for a in 'xyz'] for k in PRE])
 sc,rot,pos=[np.array([float(e.find(tag).get(a)) for a in 'xyz']) for tag in ('scale','rotation','position')]
 x,y,z=np.radians(rot);a,b,c=np.cos([x,y,z]);i,j,k=np.sin([x,y,z])
 R=np.array([[b,0,j],[0,1,0],[-j,0,b]])@np.array([[1,0,0],[0,a,-i],[0,i,a]])@np.array([[c,-k,0],[k,c,0],[0,0,1]])
 return (v*sc)@R.T+pos
tree=E.parse('work/v24/input.na');s=tree.find('ship')
p={int(e.get('instanceId')):e for e in s.findall('part')}
ref={int(e.get('instanceId')):e for e in E.parse('outputs/St_Vincent_V23_OBJ.na').findall('./ship/part')}
world={i:get(e) for i,e in p.items()}
err={i:np.max(np.abs(w-read701(ref[i]))) for i,w in world.items() if i in ref}
print('delta',np.percentile(list(err.values()),[0,50,95,99,100]),sum(x<.0001 for x in err.values()),'new',len(p.keys()-ref.keys()))

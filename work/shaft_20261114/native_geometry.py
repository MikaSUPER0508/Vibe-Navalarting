"""Native adjustable hull law, float64 geometry and Unity ZXY Euler transform."""
import math
import numpy as np
F=np.array([[0,1,2],[2,1,3],[5,4,6],[6,7,5],[1,7,3],[7,1,5],[4,0,6],[6,0,2],[1,0,5],[5,0,4],[7,2,3],[7,6,2]])
PRE=['a','b','c','d','i','ii','iii','iv']
def rotation(e):
 x,y,z=np.radians([float(e.get(k)) for k in 'xyz']);cx,sx=np.cos(x),np.sin(x);cy,sy=np.cos(y),np.sin(y);cz,sz=np.cos(z),np.sin(z)
 rx=np.array([[1,0,0],[0,cx,-sx],[0,sx,cx]]);ry=np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]]);rz=np.array([[cz,-sz,0],[sz,cz,0],[0,0,1]])
 return ry@rx@rz
def mesh(e):
 if e.get('id')=='701':
  d=e.find('vertexData');v=np.array([[float(d.get(k+a)) for a in 'xyz'] for k in PRE]);faces=F
 elif e.get('id')=='0':
  d=e.find('data');f=lambda k,default:float(d.get(k,default));L,H,fw,bw=f('length',1),f('height',1),f('frontWidth',1),f('backWidth',1)
  uc,dc,hs,ho=f('upCurve',1),f('downCurve',1),f('heightScale',1),f('heightOffset',0);fs,bs=f('frontSpread',0),f('backSpread',0)
  v=[]
  for front in [True,False]:
   for i in range(24):
    u,w=math.sin(i*math.pi/12),math.cos(i*math.pi/12)
    if (0<i<6) or (18<i<24):c=uc
    elif 6<i<18 and i!=12:c=dc
    else:c=1
    m=max(abs(u),abs(w));u,w=(u/m)*(1-c)+u*c,(w/m)*(1-c)+w*c
    x=u*(fw if front else bw)/2+(w+1)*.5*(fs if front else bs)/2*u
    y=max(-H/2,min(H/2,w*H/2*hs+ho*H)) if front else w*H/2
    v.append([x,y,L/2 if front else -L/2])
  faces=[]
  for i in range(24):j=(i+1)%24;faces.extend([[i,j,24+i],[24+i,j,24+j]])
  for i in range(1,23):faces.extend([[0,i+1,i],[24,24+i,24+i+1]])
  v=np.array(v);faces=np.array(faces)
 else:return None
 scale=np.array([float(e.find('scale').get(k)) for k in 'xyz']);pos=np.array([float(e.find('position').get(k)) for k in 'xyz'])
 return (v*scale)@rotation(e.find('rotation')).T+pos,faces
def volume(v,f):
 t=(v-v.mean(0))[f];return float(np.einsum('ij,ij->i',t[:,0],np.cross(t[:,1],t[:,2])).sum()/6)
def ray_hits(origin,direction,triangles):
 t=np.array(triangles);e1=t[:,1]-t[:,0];e2=t[:,2]-t[:,0];h=np.cross(direction,e2);a=np.einsum('ij,ij->i',e1,h);good=abs(a)>1e-10
 inv=np.divide(1,a,out=np.zeros_like(a),where=good);s=origin-t[:,0];u=inv*np.einsum('ij,ij->i',s,h);q=np.cross(s,e1);v=inv*(q@direction);distance=inv*np.einsum('ij,ij->i',e2,q)
 good&=(u>=-1e-7)&(v>=-1e-7)&(u+v<=1+1e-7)&(distance>1e-6)
 return np.sort(distance[good])

from PIL import Image,ImageDraw
from pathlib import Path
import numpy as np,xml.etree.ElementTree as E, json,sys
sys.path.insert(0,'C:/Users/11596/.codex/skills/navalart-native-shipwright/scripts');import native_geometry as n
D=Path(__file__).parent; d=json.loads((D/'geometry.json').read_text(encoding='utf8'));s=E.parse(D/'candidate.na').find('ship'); p={int(i.get('instanceId')):i for i in s.findall('part')};cache=dict(np.load(D/'stock.npz'));cache.update({j:np.load(D/('stock'+j+'.npy')) for j in ['1148','1530','1515']});im=Image.new('RGB',(1280,700),(230,235,237));draw=ImageDraw.Draw(im);light=np.array([.7,1,-.3]);light/=np.linalg.norm(light)
for panel,(label,z0,ang,elev) in enumerate([('fore',12.3,-.65,.52),('aft',-9.75,1.05,.67)]):
 dx=np.array([np.cos(ang),0,-np.sin(ang)]);up=np.array([-np.sin(ang)*np.sin(elev),np.cos(elev),-np.cos(ang)*np.sin(elev)]);tow=np.cross(dx,up);ts=[];cl=[]
 for id,t in p.items():
  pos=np.array([float(t.find('position').get(k)) for k in 'xyz']);stock=t.get('id');role=d['types'].get(str(id),'');
  if not role.startswith(label) and not ((9474<=id<9520 if label=='fore' else 9520<=id<=9565) or (9930<=id<=10039 and abs(pos[2]-z0)<9)):continue
  if stock in cache:
   scale=np.array([float(t.find('scale').get(k)) for k in 'xyz']);tri=cache[stock]*scale@n.rotation(t.find('rotation')).T+pos
  elif (mesh:=n.mesh(t)) is not None:q,f=mesh;tri=q[f]
  else:continue
  if not len(tri):continue
  color=t.find('color').get('hex')[:6];rgb=np.array([int(color[i:i+2],16) for i in (0,2,4)]);ts.append(tri);cl.append(np.tile(rgb,(len(tri),1)))
 tri=np.concatenate(ts);c=np.concatenate(cl);center=[0,19.15,z0];xy=tri-center;u=xy@dx;v=xy@up;depth=xy@tow;nrm=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);ii=np.linalg.norm(nrm,axis=1)>1e-9;nrm[ii]/=np.linalg.norm(nrm[ii],axis=1)[:,None];illum=.68+.40*np.clip(nrm@light,-.6,1);rgb=np.clip(c*illum[:,None],0,255).astype('u1');sf=40
 for i in np.argsort(depth.mean(1)):
  if v[i].max()<-6.7:continue
  draw.polygon([(int(320+panel*640+q*sf),int(393-z*sf)) for q,z in zip(u[i],v[i])],fill=tuple(rgb[i]))
im.save(D/'funnel-final.jpg',quality=93)

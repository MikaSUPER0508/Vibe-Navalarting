from pathlib import Path
import sys,json,copy,hashlib,collections,xml.etree.ElementTree as E,itertools
import numpy as np
from scipy.optimize import lsq_linear
from scipy.sparse import coo_matrix,eye,vstack
import source as S
D=Path(__file__).parent;sys.path.insert(0,str(D.parent/'tools'));import native_io as N
HULL='687C88';UNDER='70513A';WOOD='675B4A';BANDS=np.array([-.1,.2,.5,.8,1.1,1.4]);PAL=['765D43','7B6B50','7A7764','748079','6D7E84']
base=E.parse(D/'input.na').getroot();ship=base.find('ship');current={int(e.get('instanceId')):e for e in ship.findall('part')};oldmeta={p['instanceId']:p for p in json.loads((D.parent/'petro_v6_yellow_repair'/'parts.json').read_text('utf8'))};remove=set(oldmeta)&set(current)
protected=set(current)-remove
z0,z1=S.BODY_ENDS;d0,d1=S.DECK_ENDS
Z=np.unique(np.r_[-113.5,-112.7,-111.7,-110.5,-109.,-107.,-104.,-101.,-98.,-94.,-90.,-85.,np.arange(-78.,43.,8.),45.066002,50.,56.,62.,68.,74.,80.,86.,92.,96.,99.,101.,102.5,103.6,104.75,105.9,107.,108.5,109.4,110.2,111.2,112.4,113.5,114.7,116.,117.2,118.2,118.8,119.15,S.ZD,d0,d1])
Z=Z[(Z>=d0)&(Z<=d1)];merged=[]
for z in Z:
 if merged and z-merged[-1]<.12:
  if z==d1:merged[-1]=z
  continue
 merged.append(z)
Z=np.array(merged);R=[];info=[]
for i,z in enumerate(Z):
 bot,top,_=S.section(float(z));a=1.4;k=S.knuckle(float(z),min(max(a,bot),top),top);k=max(1.4,k);w=1. if 102.5<=z<=107 else 0.
 upper=np.r_[np.minimum([1.4,1.9,3.2,4.75,5.5,6.,6.5,7.],k),k,top]
 yy=np.r_[[-8.0445,-7.8,-7.3,-6.4,-5.2,-3.8,-2.3,-.8,-.1],BANDS[1:],upper[1:]];yy=np.maximum.accumulate(yy);points=[]
 for y in yy:
  za,zb=S.stem_limits(round(float(y),8));zz=float(np.clip(z,za,zb))
  if i==0:zz=za
  if i==len(Z)-1:zz=zb
  points.append([S.fair_width(float(y),zz),float(y),zz])
 points=np.array(points)
 if abs(points[-1,2]-z)<.0001:
  for q in points:
   if abs(q[1]-k)<1e-7 and abs(q[2]-z)<.0001:q[0]=points[-1,0]
 R.append(points);info.append(dict(z=float(z),bottom=bot,top=top,knuckle=k,anchor_weight=w))
R=np.array(R);nz,ny=R.shape[:2]

# All layers share this one vertex table. No fitted skin can sit on top of
# a different grid or leave mismatched edges at a color boundary.
node_ids={};coords=[];index=np.empty((nz,ny),int);fixed=[]
for i in range(nz):
 for j in range(ny):
  p=R[i,j];key=(round(float(p[1]),8),round(float(p[2]),8))
  if key not in node_ids:
   node_ids[key]=len(coords);coords.append(p.copy());fixed.append(p[0]<.0001 or j>=ny-2 or abs(p[2]-Z[i])>.0001 or i in [0,nz-1] or (102.5<=p[2]<=107 and p[1]>=S.deck(p[2])-2))
  idx=node_ids[key];index[i,j]=idx
  if j>=ny-2:fixed[idx]=True
coords=np.array(coords);original=coords[:,0].copy();ri=[];ci=[];data=[];n=0
for i in range(nz-1):
 for j in range(ny-1):
  ids=index[[i,i+1,i+1,i],[j,j,j+1,j+1]];q=coords[ids];yz=q[:,1:];area=abs(np.cross(np.r_[yz[1]-yz[0],0],np.r_[yz[2]-yz[0],0])[2])+abs(np.cross(np.r_[yz[2]-yz[0],0],np.r_[yz[3]-yz[0],0])[2])
  if area<1e-8 or 102.5<(Z[i]+Z[i+1])/2<107:continue
  m=np.c_[yz,np.ones(4)];coef=np.array([(-1)**a*np.linalg.det(np.delete(m,a,axis=0)) for a in range(4)]);coef/=max(np.linalg.norm(coef),1e-12)
  for idx,c in zip(ids,coef):ri.append(n);ci.append(idx);data.append(c*5.)
  n+=1
matrix=vstack((coo_matrix((data,(ri,ci)),shape=(n,len(coords))).tocsr(),eye(len(coords),format='csr'))).tocsr();radius=np.full(len(coords),.012);radius[np.array(fixed)]=1e-10
fit=lsq_linear(matrix,np.r_[np.zeros(n),original],bounds=(np.maximum(0,original-radius),original+radius+1e-12),tol=1e-7,lsmr_tol=1e-7,max_iter=100);coords[:,0]=fit.x
for i in range(nz):
 for j in range(ny):R[i,j]=coords[index[i,j]]

parts=[]
def native(q):
 q=np.array(q,float);v=np.array([q[0],q[0]*[-1,1,1],q[1],q[1]*[-1,1,1],q[3],q[3]*[-1,1,1],q[2],q[2]*[-1,1,1]])
 if N.volume(v)<0:v=v[[6,7,2,3,4,5,0,1]]
 return v
def add(v,label,group,color,**meta):
 v=np.round(np.array(v)*8192)/8192
 if N.volume(v)<1e-7:return
 parts.append(dict(v=v,label=label,group=group,color=color,**meta))
for i in range(nz-1):
 for j in range(ny-1):
  q=np.array([R[i+1,j+1],R[i+1,j],R[i,j],R[i,j+1]])
  if j<8:group,color='Hull below waterline',UNDER
  elif j<13:group,color='Waterline 5 layers',PAL[j-8]
  else:group,color='Hull above waterline',HULL
  add(native(q),'Unified OBJ section hull',group,color,station=i,level=j,zone='coherent_hull')

# Use exactly the same outer nodes for the single physical deck layer.
deckrows=[]
for i,z in enumerate(Z):
 if d0-1e-6<=z<=d1+1e-6:
  y=R[i,-1,1]+.1;w=R[i,-1,0];deckrows.append((float(R[i,-1,2]),y,w,max(0,w-.40)))
def deckcell(a,b,kind,side=1):
 za,ya,wa,ia=a;zb,yb,wb,ib=b
 if kind=='wood':oa,ob,ina,inb=ia,ib,-ia,-ib
 elif kind=='cap':oa,ob,ina,inb=wa,wb,-wa,-wb
 else:oa,ob,ina,inb=wa,wb,ia,ib
 v=np.array([[ob,yb,zb],[inb,yb,zb],[ob,yb-.1,zb],[inb,yb-.1,zb],[oa,ya,za],[ina,ya,za],[oa,ya-.1,za],[ina,ya-.1,za]])
 if side==-1:v=v*[-1,1,1];v=v[[1,0,3,2,5,4,7,6]]
 return v
for a,b in zip(deckrows,deckrows[1:]):
 if max(a[3],b[3])<1e-6:add(deckcell(a,b,'cap'),'Blue deck end','Deck perimeter',HULL,zone='deck')
 else:
  add(deckcell(a,b,'wood'),'Single wooden deck','Single main deck',WOOD,deckType='Wooden',zone='deck')
  for side in [1,-1]:add(deckcell(a,b,'edge',side),'Flush hull-blue deck edge','Deck perimeter',HULL,side=side,zone='deck')

selected=[p for p in parts if p['group']=='Single main deck' and p['v'][:,2].min()>=102.5-.0002 and p['v'][:,2].max()<=107.+.0002]
if len(selected)>1:
 width=min(abs(p['v'][:,0]).min() for p in selected);ids={id(p) for p in selected};parts=[p for p in parts if id(p) not in ids]
 a=(102.5,S.deck(102.5),width,width);b=(107.,S.deck(107.),width,width);add(deckcell(a,b,'wood'),'One-piece anchor central deck','Single main deck',WOOD,deckType='Wooden',zone='deck',anchor_center=True)
 for p in selected:
  v=p['v'];a=(v[4,2],v[4,1],v[4,0],width);b=(v[0,2],v[0,1],v[0,0],width)
  for side in [1,-1]:add(deckcell(a,b,'edge',side),'Anchor deck shoulder','Single main deck',WOOD,deckType='Wooden',side=side,zone='deck')

for e in list(ship.findall('part')):
 if int(e.get('instanceId')) in remove:ship.remove(e)
nextid=max(current)+1;bygroup=collections.defaultdict(list)
for p in parts:
 v=p['v'];c=np.round(v.mean(0)*32)/32;local=(v-c).astype(np.float32);fmt=lambda x:format(float(np.float32(x)),'.9g');e=E.Element('part',id='701',instanceId=str(nextid));E.SubElement(e,'vertexData',**{pre+ax:fmt(local[j,k]) for j,pre in enumerate(N.PRE) for k,ax in enumerate('xyz')},sym='None');E.SubElement(e,'position',**{a:fmt(c[k]) for k,a in enumerate('xyz')});E.SubElement(e,'rotation',x='0',y='0',z='0');E.SubElement(e,'scale',x='1',y='1',z='1');E.SubElement(e,'color',hex=p['color'],gloss='0',**({'deckType':'Wooden'} if p.get('deckType')=='Wooden' else {}));E.SubElement(e,'armor',value='32');ship.insert(list(ship).index(ship.find('partGroups')),e);p.update(instanceId=nextid,v=N.read701(e).tolist());bygroup[p['group']].append(nextid);nextid+=1
pg=ship.find('partGroups')
for g in list(pg):
 ids=[int(x) for x in g.get('ids','').split(',') if x and int(x) not in remove and int(x) in current];ids+=bygroup.pop(g.get('name'),[])
 if not ids:pg.remove(g);continue
 g.set('ids',','.join(map(str,ids)))
 if int(g.get('primary','-1')) not in ids:g.set('primary',str(ids[0]))
assert not bygroup
ship.set('description','Petropavlovsk V7 | direct OBJ sections, few upper layers | unified hull/deck contacts | softened aft chine');ship.set('alwaysgeneratenewthumbnail','True');E.indent(base,space='  ');E.ElementTree(base).write(D/'candidate.na',encoding='utf-8',xml_declaration=True)
(D/'parts.json').write_text(json.dumps(parts,ensure_ascii=False),'utf8');np.savez_compressed(D/'grid.npz',Z=Z,R=R,index=index)
out=dict(parts=len(ship.findall('part')),hull_parts=sum(p['zone']=='coherent_hull' for p in parts),deck_parts=sum(p['zone']=='deck' for p in parts),protected_parts=len(protected),protected_ids=sorted(protected),removed_ids=sorted(remove),new_ids=[p['instanceId'] for p in parts],sha256=hashlib.sha256((D/'candidate.na').read_bytes()).hexdigest(),input_sha256=hashlib.sha256((D/'input.na').read_bytes()).hexdigest(),body_ends=S.BODY_ENDS,deck_ends=S.DECK_ENDS,stations=Z.tolist(),upper_main_layers=4,maximum_plane_fit_adjustment_m=float(max(abs(fit.x-original))),game_runtime_test=False)
assert out['parts']<=3000
(D/'build_report.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8');(D/'sections.json').write_text(json.dumps(info,indent=2),'utf8');print(json.dumps({k:v for k,v in out.items() if not k.endswith('_ids') and k!='stations'},indent=2))

from look import *
import copy
from shapely.geometry import Polygon
from shapely.ops import unary_union
from shapely import constrained_delaunay_triangles
tree=E.parse('work/v31/input.na');s=tree.find('ship');pg=s.find('partGroups')
groups={g.get('name'):list(map(int,g.get('ids').split(','))) for g in pg}
oldgroups={int(i):g.get('name') for g in old.find('partGroups') for i in g.get('ids').split(',')}
W={i:get(e) for i,e in p.items()};nid=70000;newbase=[];names={}
def add(e,g):
 global nid
 e=copy.deepcopy(e);e.set('instanceId',str(nid));s.insert(0,e);groups.setdefault(g,[]).append(nid);names[nid]=g;nid+=1;return get(e)
def put(w,g):
 return add(element(dict(v=w,color='89949B',label=g),nid),g)
def save(path):
 for g,L in groups.items():
  node=next((n for n in pg if n.get('name')==g),None)
  if node is None:node=E.SubElement(pg,'group',name=g,hotkey=next(n.get('hotkey') for n in old.find('partGroups') if n.get('name')==g))
  node.set('ids',','.join(map(str,L)));node.set('primary',str(L[0]))
 tree.write(path,encoding='utf-8')
# Landmark correspondence: unchanged straight sides use identical coordinates at every height.
ys=[0,7.7355,8.511,9.3194,10.1415]
profiles=[]
for y in [4.051,4.051,8.511,9.3194,10.03]:
 shape=section(y).simplify(.001)
 xy=np.array(shape.exterior.coords);xy=xy[xy[:,0]>=-.001];z=np.unique(xy[:,1]);x=np.array([max(0,max(xy[xy[:,1]==zz,0])) for zz in z])
 profiles.append((z,x))
# Track each distinct OBJ corner along the flare using piecewise linear station maps.
landmarks=[[ -6.7652,.5803,1.1503,1.7668,2.3773,2.9593,3.5338,3.9718,4.5223,5.5093,6.6523,7.9558,9.3703,10.4158,10.6933,10.8553,10.8973],
[-6.7652,.5803,1.1503,1.7668,2.3773,2.9593,3.5338,3.95,4.57,5.67,6.80,8.10,9.44,10.48,10.80,10.98,11.0313],
[-6.7652,.5803,1.1503,1.7668,2.3773,2.9593,3.5338,3.979,4.713,5.917,7.063,8.296,9.57,10.545,10.909,11.109,11.1718],
[-6.7652,.5803,1.1503,1.7668,2.3773,2.9593,3.5338,4.12,4.45,6.25,7.39,8.4,9.76,10.60,11.01,11.22,11.295]]
lm=[landmarks[0],*landmarks];t=np.arange(len(lm[0]));u=np.unique(np.round(np.concatenate([np.interp(z,l,t) for (z,x),l in zip(profiles,lm)]+[t]),6))
def coords(i):
 z,x=profiles[i];zz=np.interp(u,t,lm[i]);return np.c_[np.interp(zz,z,x),zz]
R=np.array([coords(k) for k in range(5)]);R[-1]+=(R[-1]-R[-2])*(10.1415-10.03)/(10.03-9.3194)
R[:,:,0]=np.maximum(R[:,:,0],.0001)
keep=list(range(len(u)))
while len(keep)>2:
 opts=[]
 for j in range(1,len(keep)-1):
  a,b,c=keep[j-1:j+2];actual=R[:,a:c+1];ab=R[:,c]-R[:,a];dif=actual-R[:,a,None,:];fr=np.clip((dif*ab[:,None]).sum(2)/np.maximum((ab**2).sum(1)[:,None],1e-15),0,1)
  opts.append((np.linalg.norm(dif-fr[:,:,None]*ab[:,None],axis=2).max(),j))
 err,j=min(opts)
 if err>.0035:break
 keep.pop(j)
R=np.round(R[:,keep],5)
# Keep structural transverse junctions coincident. A straight full-height flank gets a single outer face.
for j in range(R.shape[1]-1):
 fixed=np.max(abs(R[:,j:j+2]-R[0,j:j+2]))<.00003
 pairs=[(0,4)] if fixed else [(0,1),(1,2),(2,3),(3,4)]
 for k,h in pairs:
  def edge(i,st):
   x,z=R[i,st];return [[x,ys[i],z],[-x,ys[i],z]]
  w=edge(h,j+1)+edge(k,j+1)+edge(h,j)+edge(k,j)
  if abs(volume(np.array(w)))>1e-7:newbase.append(put(w,'Base'))
save('work/v31/base_checkpoint.na')
# Restore only absent source-derived sill and roof equipment, retaining user-edited parts.
orig_groups={i:oldgroups[i] for i in op.keys()-p.keys()}
for i,g in orig_groups.items():
 if g in ('Upper bridge','Middle bridge','Mast'):add(op[i],g)
A,ap=load('outputs/St_Vincent_V22_OBJ.na');M={q['instanceId']:q for q in json.load(open('work/seams_v17/parts.json',encoding='utf8'))}
# Restore tower support, floor, band and actual separate open links as complete components.
for i,e in ap.items():
 cat=M.get(i,{}).get('category');label=M.get(i,{}).get('label','')
 if cat in ('structure_shell','platform_floor','bridge_top_platform_bulwark','bridge_platform_trim','bridge_top_platform_underplate') or (cat=='bridge_top_baffle_completion' and get(e)[:,1].mean()>30):
  add(e,'Upper platform')
# Recover upper equipment from the original OBJ save where it does not repeat the rebuilt support or floor.
for i,g in orig_groups.items():
 if g!='Upper platform':continue
 w=get(op[i]);mid=w.mean(0)
 if (mid[2]>-3 and 24<mid[1]<30) or (mid[1]>32.18 and mid[2]<-4):add(op[i],g)
# Restore the missing raised circular projection above the forward lower gallery from the original mesh.
vv,orig=load('outputs/St_Vincent_V23_OBJ.na')
shell_ids=next(ids for ids,dim,ar,c,k in json.load(open('work/v24/components.json')) if k==3573)
def geomkey(w):return tuple(sorted(tuple(a) for a in np.round(w,4)))
existing={geomkey(get(e)) for e in s.findall('part')}
for i in shell_ids:
 e=orig[i];gk=geomkey(get(e))
 if gk not in existing:add(e,'Lower deck');existing.add(gk)
out=Path('outputs/St_Vincent_V31_Rebuilt.na');save(out)
rs=E.parse(out).find('ship');ps=rs.findall('part');ids={e.get('instanceId') for e in ps}
assert len(ps)==len(ids)<=2000 and all(set(g.get('ids').split(','))<=ids for g in rs.find('partGroups'))
assert all(volume(w)>0 and len(np.unique(w,axis=0))==8 for w in newbase)
print('base',len(newbase),'count',len(ps),'groups',[(k,len(v)) for k,v in groups.items()])
tris=np.concatenate([get(e)[F] for e in ps])
sys.path.insert(0,'work/v29');from probe import hits
for y in [16.55,19.15,21.65]:print('window',y,sorted(set(x for x,i in hits(tris,y,-.51))))
d=dict(source=src,result=tris)
exec(Path('work/v23/render.py').read_text().replace("d=np.load('work/v23/compare.npz')","").replace('V23 NavalArt save','V31 NavalArt save').replace('outputs/St_Vincent_V23_comparison.png','work/v31/compare.png'))


from geometry import *
tree=E.parse('work/v30/input.na');s=tree.find('ship');P={int(e.get('instanceId')):e for e in s.findall('part')};W={i:get(e) for i,e in P.items()};groups=s.find('partGroups');members={g.get('name'):list(map(int,g.get('ids').split(','))) for g in groups}
D=json.load(open('work/v24/components.json'));component={i:k for ids,dim,area,c,k in D for i in ids}
ref=E.parse('work/v28/facades.na').find('ship')
def key(v):return tuple(sorted(tuple(a) for a in np.round(v,4)))
labels={key(get(e)):int(e.get('instanceId')) for e in ref.findall('part')}
core=[];ring=section(4.051)
for i,w in W.items():
 if w[:,1].min()>=9.75:continue
 j=labels.get(key(w))
 if component.get(j)==31:
  q=w[[0,1,5,4]];lo=w[:,1].min()
  if (lo<3 or (lo>7.6 and max(abs(w[:,0]))<=7.27 and w[:,2].min()>=-6.77 and w[:,2].max()<=11.42)) and w[:,2].max()<=11.42:core.append(i)
 # Merged vertical shell sheets may have new identifiers.
 elif j and j>=30000:
  if (all(ring.boundary.distance(Point(a[[0,2]]))<.055 for a in w) and w[:,1].max()-w[:,1].min()>1):core.append(i)
for i in core:s.remove(P[i])
for k,L in members.items():members[k]=[i for i in L if i not in core]
nid=max(P)+1;newbase=[]
def put(v,group,color='89949B'):
 global nid
 e=element(dict(v=v,label=group,color=color),nid);s.insert(0,e);members[group].append(nid);nid+=1;return e
def save(path):
 for g in groups:
  ids=members[g.get('name')];g.set('ids',','.join(map(str,ids)))
  if int(g.get('primary')) not in ids:g.set('primary',str(ids[0]))
 tree.write(path,encoding='utf-8')
# Use ONE longitudinal subdivision on every level, so neighboring faces have identical vertices.
heights=[0,7.7355,8.511,9.3194,10.1415]
sample=[4.051,4.051,8.511,9.3194,10.03]
profiles=[]
for y in sample:
 shape=section(y).simplify(.001);xy=np.array(shape.exterior.coords)
 half=xy[xy[:,0]>=-.001].copy();half[:,0]=np.maximum(half[:,0],0);half=half[np.argsort(half[:,1])];z=np.unique(half[:,1]);x=np.array([np.max(half[half[:,1]==v,0]) for v in z])
 profiles.append((z,x))
# Extrapolate the uppermost flare to the platform underside, using the two nearest unobstructed contours.
z,x=profiles[-1];prev=section(9.99).simplify(.001)
uz=(z-z[0])/(z[-1]-z[0]);lasttip=z[-1]+(z[-1]-prev.bounds[3])*(10.1415-10.03)/.04
profiles[-1]=(z[0]+uz*(lasttip-z[0]),x)
grid=sorted(set(round((v-z[0])/(z[-1]-z[0]),6) for z,x in profiles for v in z));grid=np.array(grid)
X=np.array([np.interp(z[0]+grid*(z[-1]-z[0]),z,x) for z,x in profiles]);Z=np.array([z[0]+grid*(z[-1]-z[0]) for z,x in profiles]);active=list(range(len(grid)))
while len(active)>2:
 opts=[]
 for h in range(1,len(active)-1):
  a,b,c=active[h-1:h+2];idx=np.arange(a,c+1);u=(grid[idx]-grid[a])/(grid[c]-grid[a]);pred=X[:,a,None]+(X[:,c,None]-X[:,a,None])*u
  opts.append((np.max(abs(pred-X[:,idx])),h))
 v,h=min(opts)
 if v>.004:break
 active.pop(h)
X=np.round(X[:,active],5);Z=np.round(Z[:,active],5);X[:,-1]=.0001
for layer in range(4):
 for j in range(X.shape[1]-1):
  def row(k,l):
   return [[X[k,l],heights[k],Z[k,l]],[-X[k,l],heights[k],Z[k,l]]]
  v=row(layer+1,j+1)+row(layer,j+1)+row(layer+1,j)+row(layer,j)
  e=put(v,'Base');newbase.append(get(e))
save('work/v30/base_stage.na')
# Restore the two actual projecting ledges and their undercut profiles, using OBJ-derived parts.
orig=E.parse('outputs/St_Vincent_V23_OBJ.na').find('ship')
present={key(get(e)) for e in s.findall('part')};counts={}
for k in (2438,3490):
 ids=next(ids for ids,dim,area,c,kk in D if kk==k);count=0
 for i in ids:
  e=orig.find(f"part[@instanceId='{i}']");w=get(e)
  if key(w) not in present:put(w,'Upper bridge' if k==2438 else 'Middle bridge',e.find('color').get('hex'));present.add(key(w));count+=1
 counts[k]=count
# Restore the independent open-work connectors in the actual (assembled) upper platform coordinates.
meta=json.load(open('work/seams_v17/parts.json',encoding='utf8'));assembled=E.parse('outputs/St_Vincent_V22_OBJ.na').find('ship');supports=0
for p in meta:
 if 'independent upright and triangular' not in p['label']:continue
 e=assembled.find(f"part[@instanceId='{p['instanceId']}']");w=get(e)
 if key(w) not in present:put(w,'Upper platform',e.find('color').get('hex'));present.add(key(w));supports+=1
out=Path('outputs/St_Vincent_V30_Solid_Base.na');save(out)
parts=E.parse(out).findall('./ship/part');ids={e.get('instanceId') for e in parts};assert len(parts)==len(ids)<=2000 and all(set(g.get('ids').split(','))<=ids for g in groups)
# Certify eight distinct corners, positive volume, common transverse and vertical interfaces.
assert all(len(np.unique(w,axis=0))==8 and volume(w)>0 for w in newbase)
def keys(w):return {tuple(q) for q in np.round(w,5)}
N=X.shape[1]-1
for k in range(4):
 for j in range(N):
  cur=keys(newbase[k*N+j])
  if j:assert len(cur&keys(newbase[k*N+j-1]))==4
  if k:assert len(cur&keys(newbase[(k-1)*N+j]))==4
print('removed',len(core),'base solids',len(newbase),'volume',sum(volume(w) for w in newbase),'projections',counts,'supports',supports,'total',len(parts))


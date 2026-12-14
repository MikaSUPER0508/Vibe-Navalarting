from survey_v41 import *
from build_v40 import N
from build_v37 import top_faces
from shapely.geometry import LineString, Polygon
from shapely import union_all
from scipy.spatial import cKDTree

_,ship,p=read(BASE)
_,_,v40=read(V40)
g=group_ids(ship)
G={i:N.mesh(a) for i,a in p.items() if a.get('id') in ('0','701')}
C={i:p[i].find('color').get('hex') for i in G}
G0=B.triangles(p,g['Deck']+g['Deck Edges'])
sides=g['Bow Hull']+g['Hull Midbody']+g['Stern Hull']+g['Anchor Recesses']
E=[i for i in [*g['Deck Edges'],8,31] if i in G]
for i in (30,31,13089):
    item=p.get(i,v40.get(i))
    print('USER',i,B.ET.tostring(item,encoding='unicode')[:900])
    if item.get('id') in ('701','0'):
        print(N.mesh(item)[0].round(6))
print('ALL CAP BOW')
for i in sorted(E,key=lambda i:G[i][0][:,2].min()):
    v,f=G[i]
    if v[:,2].max()<22 or C[i] not in ('FF0000','17202B','788994','596C80'):
        continue
    print(i,C[i],np.round(v.min(0),4),np.round(v.max(0),4))
    if v[:,2].max()>53:
        print(v.round(5).tolist())
print('TOP PLATING BOW')
td=[]
for i in g['Deck']+g['Deck Edges']:
    if i not in G or C[i]!='503435':
        continue
    v,f=G[i]
    if v[:,2].max()>35 and v[:,1].max()<6.1:
        td.append(i)
        if np.abs(v[:,0]).max()>.35 and (v[:,2].max()>53 or v[:,2].min()<45):
            print(i,np.round(v.min(0),4),np.round(v.max(0),4))
def cut(t,z):
    a,b=t.reshape(-1,3),np.roll(t,-1,axis=1).reshape(-1,3)
    e=(a[:,2]-z)*(b[:,2]-z)<0
    a,b=a[e],b[e]
    return a+(b-a)*((z-a[:,2])/(b[:,2]-a[:,2]))[:,None]
def cross_at(ids,z,side=1):
    hits=[]
    for i in ids:
        if i not in G:continue
        v,f=G[i]
        if not v[:,2].min()<z<v[:,2].max():continue
        cutv=np.unique(cut(v[f],z).round(6),axis=0)
        cutv=cutv[cutv[:,0]*side>=-.0001]
        if len(cutv):
            hits.extend((i,*q[:2]) for q in cutv)
    return np.array(hits)
print('CROSS STATIONS')
T=np.array([26,32,35,39.101,41.10,43.101,45.101,47.101,49.10,50.601,52.10,53.101,54.201,55.571,56.9,58.599,59.83,61.053,62.16,63.281,64.2,65.102,66.321,66.85,67.316,67.90,68.2,68.40,68.49,68.55])
for z in T:
    parts=[]
    for s in (-1,1):
        dk=cross_at(td,z,s)
        roof=dk[abs(dk[:,1]).argmax()] if len(dk) else []
        # Report all shell cross points within 30cm of its top and cap crest.
        side=cross_at(sides,z,s)
        if len(side):
            hi=side[:,2].max()
            side=side[side[:,2]>hi-.105]
            side=side[np.argsort(side[:,2])[-6:]]
        cap=cross_at([i for i in E if C[i]!='503435'],z,s)
        if len(cap):
            cap=cap[np.argsort(cap[:,2])[-7:]]
        parts.append((roof,side,cap))
    print(z, 'wood',[(a[0].round(4).tolist() if len(a[0]) else []) for a in parts],
          'shell-',parts[0][1].round(4).tolist(),'rim -/+',*[a[2].round(4).tolist() for a in parts])
print('SOURCE GEOM')
c=components()
for k,vs in c.items():
    v=vs.reshape(-1,3)
    if not k.startswith('bow'):continue
    lo,hi=v.min(0),v.max(0)
    if (lo[1]>3.1 and hi[2]>50 and hi[1]>5.4 and (hi[2]-lo[2]>2 or hi[2]>67)) or (len(vs)>1000 and hi[2]>64):
        print(k,len(vs),lo.round(4).tolist(),hi.round(4).tolist())

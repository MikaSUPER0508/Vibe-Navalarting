from build import *
from contact import touch
import hashlib
m=survey_mesh(c)
for i in [260055,260056]:
 a=stock(c[i],db['794']);m[i]=a,a.min((0,1)),a.max((0,1))
for i in r.additions:
 if i not in m:continue
 t,l,h=m[i]
 if not any(touch(t,A) for j,(A,L,H) in m.items() if j!=i and np.all(l<=H+.001) and np.all(L<=h+.001)):print('loose',i,l,h)
def ends(i,h=0):
 u=c[i];return stock(u,np.array([[0,h,t] for t in ([-1.,1.] if u.get("id")=="1299" else [-2.,2.])]))
err=max(np.linalg.norm(ends(i,h)[1]-ends(j,h)[0]) for ch in chains for i,j in zip(ch,ch[1:]) for h in [0,1.0435])
for ch,k in [(chains[0],0),(chains[3],1)]:
 err=max(err,np.linalg.norm(ends(ch[0])[0]-ends(chains[-1][k*2])[k]))
assert err<.001 and not staircheck(c)
n,b=supports(c);assert not b
roofpts=np.vstack([verts(c[i]) for i in roof])
def gap(a,b):return np.linalg.norm(a[:,None]-b,axis=2).min(1).max()
top=v[(v[:,1]==8.7885)&(v[:,2]<=-64.3)]
g=max(gap(top*[s,1,1],roofpts) for s in [1,-1])
print('roof',g,'rails',err)
assert g<.001
for i in rims:
 a=verts(c[i]);a=a[a[:,1]>8.68]
 assert all(abs(x[1]-8.688)<1e-6 for x in a)
print('ladder',m[260055][1],m[260055][2])
assert max(np.linalg.norm(verts(c[3])-verts(p[3]),axis=1))<.001
data=dict(sha256=hashlib.sha256(out.read_bytes()).hexdigest(),source=str(SAVES/'Schlieffen_V43.na'),obj=str(source_hull.__globals__['OBJ']),scale=15,parts=len(c),vertex_hulls=sum(u.get('id')=='701' for u in c.values()),groups={k:len(v) for k,v in r.group.items()},roof=roof,rims=rims,louvers=louvers,chains=chains,roof_max_mm=g*1000,rail_max_mm=err*1000,post_count=n)
print(data['sha256'],data['vertex_hulls'])
(K/'audit.json').write_text(json.dumps(data,indent=1,ensure_ascii=False),encoding='utf8')


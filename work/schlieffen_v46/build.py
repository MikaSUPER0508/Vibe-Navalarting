from info import *
import hashlib
src=SAVES/'Schlieffen_V45.na'
assert src.read_bytes()==r.raw==(K.parent/'schlieffen_v45/group0/Schlieffen_V45.na').read_bytes()
pa={int(k):a for k,a in json.load(open('../schlieffen_v45/patches.json')).items()}
rings={270317:78.68025,270425:57.68025,270389:-45.32025,270353:-86.31975}
fac=6.6505/6.4005
def stretch(v,z,skin=False):
 a=v.copy();sel=np.hypot(v[:,0],v[:,2]-z)>5.3
 assert sel.sum()==(8 if skin else 4)
 a[sel,0]*=fac;a[sel,2]=z+(v[sel,2]-z)*fac
 return a
skins={}
for first,z in rings.items():
 for i in range(first,first+36):
  r.mesh(i,stretch(verts(p[i]),z))
  for j,(owner,s,k) in pa.items():
   if owner==i:
    r.mesh(j,stretch(verts(p[j]),z,True));skins[j]=i
out=K/'Schlieffen_V46.na'
c=r.commit(out)
assert len(c)==len(p)==6217 and len(skins)==31
def check(file):
 a=Revision(file)
 assert a.group==r.group and len(a.parts)==len(p)
 assert all(a.parts[j].get('ignorePhysics')=='true' and memberships(a,j)==('0',) for j in pa)
 for i,u in a.parts.items():
  if u.get('id')=='701':base.check_forward(i,*ng.mesh(u))
  if i in r.edits:
   assert p[i].attrib==u.attrib and p[i].find('color').attrib==u.find('color').attrib
 report=[]
 for first,z in rings.items():
  gaps=[];ds=[]
  for i in range(first,first+36):
   v=verts(a.parts[i]);b=verts(p[i]);assert np.max(np.linalg.norm(v-stretch(b,z),axis=1))<.000001
   w=verts(a.parts[first+(i-first+1)%36])
   gaps.append(float(np.sort(np.linalg.norm(v[:,None]-w,axis=2).min(1))[3]))
   ds.extend(np.hypot(v[:,0],v[:,2]-z))
  print(first,max(ds),[(j,round(d,6)) for j,d in enumerate(gaps) if d>.001])
  assert max(gaps)<.001 and abs(max(ds)-6.6505)<.00002
  report.append(dict(z=z,diameter=round(2*max(ds),4),max_gap_mm=max(gaps)*1000))
 for j,i in skins.items():
  z=next(z for first,z in rings.items() if first<=i<first+36)
  assert np.linalg.norm(verts(a.parts[j])-stretch(verts(p[j]),z,True),axis=1).max()<.000001
 return report
report=check(out);print(report)
dest=SAVES/out.name
assert src.read_bytes()==r.raw
if not dest.exists():
 with dest.open('xb') as f:f.write(out.read_bytes())
assert dest.read_bytes()==out.read_bytes() and check(dest)==report
print(dest,len(c),len(r.edits),len(skins))
(K/'audit.json').write_text(json.dumps(dict(source=str(src),output=str(dest),rings=report,paint=skins,sha256=hashlib.sha256(out.read_bytes()).hexdigest()),indent=2,ensure_ascii=False),encoding='utf8')



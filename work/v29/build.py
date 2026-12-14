from probe import *
tree=E.parse('work/v29/input.na');s=tree.find('ship')
proof=[]
for oldid,ys in ((61335,16.55),(61337,19.15),(61336,21.65)):
 hit=hits(src,ys,-.51);assert len(hit)==2
 bounds=[]
 for x,ix in hit:
  mask=(np.abs(src[:,:,0]-x).max(axis=1)<.00002)&(src[:,:,1].min(axis=1)<=ys)&(src[:,:,1].max(axis=1)>=ys)
  patches=src[mask]
  # Only the two triangles making up the longitudinal back wall.
  patch=src[ix];adj=[t for t in patches if sum(min(np.linalg.norm(patch-a,axis=1))<.00001 for a in t)>=2]
  v=np.concatenate(adj);bounds.append((v.min(0),v.max(0)))
 lo=np.array(bounds).min((0,1));hi=np.array(bounds).max((0,1))
 old=s.find(f"part[@instanceId='{oldid}']");assert old is not None
 a,b=lo,hi
 corners=[[x,y,z] for z in (a[2],b[2]) for y in (b[1],a[1]) for x in (b[0],a[0])]
 new=element(dict(v=corners,label='Central cabin',color=old.find('color').get('hex')),oldid)
 new.find('armor').attrib.update(old.find('armor').attrib)
 s.remove(old);s.insert(0,new);proof.append((lo,hi,ys))
out=Path('outputs/St_Vincent_V29_Side_Recesses.na');tree.write(out,encoding='utf-8')
s=E.parse(out).find('ship');parts=s.findall('part');ids={p.get('instanceId') for p in parts};assert len(parts)==len(ids)==1721 and all(set(g.get('ids').split(','))<=ids for g in s.find('partGroups'))
tri=np.concatenate([get(e)[F] for e in parts])
for lo,hi,ys in proof:
 ok=0;side_checks=0
 for y in np.linspace(ys-.12,ys+.12,5):
  for z in np.linspace(max(lo[2]+.15,-2),min(hi[2]-.15,.38),11):
   ref=sorted(set(x for x,i in hits(src,y,z)));observed=sorted(set(x for x,i in hits(tri,y,z)))
   assert all(any(abs(x-p)<.0001 for p in observed) for x in [lo[0],hi[0]])
   ok+=1
   if len(ref)==2 and len(observed)==2:side_checks+=1
 print(lo.round(4),hi.round(4),'blocked',ok,'clear both outsides',side_checks)
print('parts',len(parts))

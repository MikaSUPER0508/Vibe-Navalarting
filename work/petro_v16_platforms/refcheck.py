from basis import *
print('paint changes',[(i,color(orig[i]),color(e),note(i)) for i,e in by.items() if i in orig and color(e)!=color(orig[i])][:100])
ab=load(D/'altfater.na')[1]
sl=[];walls=[]
for i,e in ab.items():
 if e.get('id') not in ('0','701'):continue
 v,f=ng.mesh(e);lo=v.min(0);hi=v.max(0);h=hi[1]-lo[1]
 if lo[1]<5:continue
 if .004<h<.25 and np.prod((hi-lo)[[0,2]])>1:sl.append((i,lo,hi,flat_top(e,hi[1])))
 if .6<h<1.6 and footprint(e).area<max((hi-lo)[[0,2]])*.3:walls.append((i,lo,hi,footprint(e)))
for i,lo,hi,p in sl:
 for j,l,h,q in walls:
    if l[1]<lo[1] and h[1]>hi[1] and p.distance(q)<.01 and p.area>.5:
        print('Alt nearby',i,j,'deck',lo[1],hi[1],color(ab[i]),'wall',l[1],h[1],color(ab[j]),'gap',p.distance(q));break
 else:continue
 if i>100:break
print('rails',[(i,e.get('id'),vec(e,'scale').tolist()) for i,e in by.items() if e.get('id') in ('1277','1278','1279','1280')][:8])


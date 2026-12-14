from build17 import *
_,cand=load(D/'candidate.na')
bm=json.loads((D/'build17.json').read_text('utf8'))
y=15.3255;s=next(f for f in b16['floors'] if f['y']==y)
region=box(-4,14.8,4,19)
fpatch=closed([flat_top(cand[i],y+.01) for i in s['finish']+bm['bridge']['decks'][str(y)][1]['ids'] if i in cand])
w=[i for i in range(15623,15629) if i in cand]
for i in w:
 print('wall',i,axis(cand[i]).round(5),ng.mesh(cand[i])[0][:4,[0,2]].round(5))
wall=closed([footprint(cand[i]) for i in w])
deck=closed([footprint(cand[i]) for i in s['slab']+bm['bridge']['decks'][str(y)][0]['ids'] if i in cand])
solid=closed([flat_top(cand[i],y) for i in bm['bridge']['shell']])
flat=deck.union(solid).intersection(region).difference(wall).difference(footprint(cand[640]))
print('exposed deck gray',[(round(p.area,5),np.round(p.bounds,5).tolist()) for p in portions(flat.difference(fpatch),.00008)])
print('wanted all',bounds_parts(objplan(y).intersection(region)))
for i in s['finish']+bm['bridge']['decks'][str(y)][1]['ids']:
 if i in cand and footprint(cand[i]).intersection(region).area>1e-4:
    print('floor',i,bbox(cand[i]))


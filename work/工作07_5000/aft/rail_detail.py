rails=components(data['gsb038_schlieffen_1944_midback_59__28'])
def rod(p,q,radius,category):
    part=make_round_hull(42000+len(new),p,radius,q,radius,color=steel,gloss=5,armor=0,physics=False,decimals=6);new.append(part);section.setdefault(category,[]).append(int(part.get('instanceId')))
def rail_nodes(comp):
    verts,inv=np.unique(comp.reshape(-1,3).round(6),axis=0,return_inverse=True);fs=inv.reshape(-1,3)
    # A three-vertex ring bounds each original railing section. Flood only its short perimeter edges.
    adj=[set() for p in verts]; eds=set()
    for tri in fs:
        for a,b in zip(tri,np.roll(tri,-1)):
            if a==b:continue
            eds.add(tuple(sorted((a,b))))
            if np.linalg.norm(verts[a]-verts[b])<.060:adj[a].add(b);adj[b].add(a)
    rings=[]; seen=set(); by={}
    for i in range(len(verts)):
        if i in seen:continue
        stack=[i];flat=[];seen.add(i)
        while stack:
            at=stack.pop();flat.append(at)
            for b in adj[at]-seen:seen.add(b);stack.append(b)
        for j in flat:by[j]=len(rings)
        rings.append(verts[flat].mean(axis=0))
    edges={tuple(sorted((by[i],by[j]))) for i,j in eds if by[i]!=by[j]};return rings,edges
for j in (73,74,79,104,256,257,303,304,414,415,419,422,423,433,496,497,523,941,954,1630,1670,1758,1759,1816,1817):
    rings,edges=rail_nodes(rails[j]);
    for i,k in sorted(edges):
        if np.linalg.norm(rings[i]-rings[k])<.065:continue
        for sign in (-1,1):
            scale=np.array([sign,1,1]);rod(rings[i]*scale,rings[k]*scale,.026 if j in (414,415,419,422,423,433,496,497,523) else .017,'stair_handrail')
# Companionway hatch with genuine annular coaming and a recessed cover.
for j in (92,358):
    pts=details[j];top=pts[:,:,1].max(); toptris=pts[(abs(pts[:,:,1]-top)<.00001).all(1)];outline=unary_union([Polygon(k[:,[0,2]]) for k in toptris]);
    if outline.is_empty:continue
    if j==92:
        out=np.array(outline.simplify(.00001).exterior.coords)[:-1]; into=np.array(outline.simplify(.00001).interiors[0].coords)[:-1];out=out[np.argsort(np.arctan2(*(out-out.mean(0))[:,::-1].T))];inside=np.array([into[np.argmin(np.linalg.norm(into-pt,axis=1))] for pt in out]);
        for n in range(len(out)):prism([out[n-1],out[n],inside[n],inside[n-1]],platform_y,top,'hatch_coaming',steel)
    else:
        q=outline.simplify(.0001);zs=sorted(set(y for x,y in q.exterior.coords));
        for a,b in zip(zs,zs[1:]):slab(q.intersection(box(-20,a,20,b)),platform_y,top,'hatch_cover',steel)


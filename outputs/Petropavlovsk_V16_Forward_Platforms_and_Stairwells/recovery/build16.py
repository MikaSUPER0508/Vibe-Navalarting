from walls import *
from waves import WING_REAR,project_height
from systems import deck_skin
from survey import same_geometry
from reduce import join
from bearing import roofs
from shapely import affinity
assert sha(files[0])==sha(D/'input.na')
assert sha(P15['obj']['path'])==P15['obj']['sha256']
def add_braces(edit):
 skin=deck_skin();res=[]
 for wing in [110,508]:
    prevs=[a['id'] for a in P15['waves']['interior'] if a['wing']==wing]
    assert len(prevs)==3 and all(i in by for i in prevs)
    v=ng.mesh(by[wing])[0];co=v[WING_REAR[wing]];hi=co[np.argsort(co[:,1])[-2:]];hi=hi[np.argsort(abs(hi[:,0]))];lo=co[np.argsort(co[:,1])[:2]];lo=lo[np.argsort(abs(lo[:,0]))]
    t=hi[1,[0,2]]-hi[0,[0,2]];t/=np.linalg.norm(t);n=np.array([t[1],-t[0]])
    if n[1]>0:n=-n
    for frac in [.115,.355,.605]:
        u=hi[0]+frac*(hi[1]-hi[0]);l=lo[0]+frac*(lo[1]-lo[0]);sides=[]
        for offset in [-.06,.06]:
            foot=l[[0,2]]+offset*t-.016*n;head=u[[0,2]]+offset*t-.028*n;toe=foot+.64*n
            band=skin[(skin[:,:,2].min(1)<max(foot[1],toe[1])+.05)&(skin[:,:,2].max(1)>min(foot[1],toe[1])-.05)]
            h=project_height(foot,band);k=project_height(toe,band)
            sides.append([[foot[0],h-.008,foot[1]],[toe[0],k-.008,toe[1]],[toe[0],k+.023,toe[1]],[head[0],u[1]-.045,head[1]]])
        e=solid_between(np.array(sides[0]),np.array(sides[1]),by[prevs[0]])
        res.append(dict(id=edit.append(e,'fore_breakwater_interior',edit.memberships([prevs[0]])),wing=wing,frac=frac))
 return res
def lift_other(ed):
 out=[]
 for y,ids in SUP.items():
    for i in ids:
        e=ed.by.get(i)
        if e is None:continue
        lo,hi=bounds(e)
        if abs(y-hi[1])<.001:continue
        if e.get('id')=='701':
            if i in ed.changed:continue
            v,_=ng.mesh(e);new=v.copy();sel=np.abs(v[:,1]-hi[1])<.0002;new[sel,1]+=y-hi[1];write_world(e,new,v)
        else:
            r=ng.rotation(e.find('rotation'));axis=int(np.argmax(abs(r[1])))
            assert abs(r[1,axis])>.99999
            ratio=(y-lo[1])/(hi[1]-lo[1]);p=vec(e,'position');sc=vec(e,'scale')
            sc[axis]*=ratio;e.find('scale').set('xyz'[axis],fmt(sc[axis]));e.find('position').set('y',fmt(lo[1]+ratio*(p[1]-lo[1])))
        out.append(i)
 return out
def pieces(geom,low,high,style):
    out=[]
    for g in portions(geom,.00008):
        gg=g.simplify(.0006,preserve_topology=True)
        if not gg.is_valid:gg=gg.buffer(0)
        run=join(cells(gg))
        if len(run)>4:
            swapped=affinity.affine_transform(gg,[0,1,1,0,0,0])
            alternate=[t[:,::-1] for t in join(cells(swapped))]
            if len(alternate)<len(run)*.78:run=alternate
        for t in run:
            if Polygon(t).area<.00003:continue
            out.append(prism(t,low,high,style))
    return out
def main():
 ed=Editor();br=add_braces(ed);sol,extended=stair_solids(ed);extended+=lift_other(ed)
 rows=[];walls_meta=[]
 for spec in P15['floors']:
    y=spec['y'];pairs=spec['base_finish']
    if not pairs:continue
    assert all(i in by and j in by for i,j in pairs)
    target,nominal=deck_refs(y,pairs)
    body_ids=set(strong)|{k for row in sol for k in row['extra']}
    found,rising=roofs(ed.by,body_ids,y)
    wallrow,wgeom=walls(ed,y,target)
    walls_meta.extend(wallrow)
    # Keep open areas and explicitly clip any projected wall thickness inside
    # the target where a previously built gate follows an internal edge.
    cover=target.difference(wgeom).difference(mask(y)).difference(rising)
    if y==8.5755:
        chimney=closed([footprint(e) for i,e in by.items() if tags.get(str(i))=='funnel_front_barrel'])
        cover=cover.union(chimney.difference(mask(y)))
    fmask=cover.intersection(found)
    unsupported=cover.difference(found).difference(rising)
    # Both overhangs and solid tops get one 10 mm painted surface. Build the
    # lower plate only under the unsupported part of the platform.
    a0=[i for i,k in pairs];a1=[k for i,k in pairs]
    newlayers={}
    for style,region,low,high,source_ids,default in [
         ('slab',unsupported,y-.05,y,a0,'687C88'),('finish',cover,y,y+.01,a1,'503435')]:
        meta=defaultdict(list)
        for i in source_ids:
            rgb=color(by[i])
            meta[(rgb,ed.memberships([i]))].append(i)
        # Retain distinct user paint when a layer spans multiple sectors.
        primary=max(meta,key=lambda s:sum(flat_top(by[i],bounds(by[i])[1,1]).area for i in meta[s]))
        assigned=Polygon();made=[]
        for scheme in [s for s in meta if s!=primary]+[primary]:
            old=meta[scheme];fp=closed([flat_top(by[i],bounds(by[i])[1,1]) for i in old])
            section=region.difference(assigned) if scheme==primary else region.intersection(fp).difference(assigned)
            assigned=assigned.union(section)
            temp=by[old[0]];ps=pieces(section,low,high,temp)
            # Put the largest replacement on an existing id where possible.
            ps.sort(key=lambda p:footprint(p).area,reverse=True)
            for k,p in enumerate(ps):
                if k<len(old):
                    ed.replace(old[k],p,'platform_'+style);made.append(old[k])
                else:made.append(ed.append(p,'platform_'+style,scheme[1]))
            if len(ps)<len(old):ed.remove(old[len(ps):],'consolidated_'+style)
        newlayers[style]=made
    rows.append(dict(y=y,old_pairs=pairs,slab=newlayers['slab'],finish=newlayers['finish'],domain_area=cover.area,solid_area=fmask.area,cantilever_area=unsupported.area,supports=SUP[y],restored_first_funnel_area=round(cover.intersection(box(-2.99,-2.4,2.99,1.25)).area,4) if y==8.5755 else None))
    print(y,len(newlayers['slab']),len(newlayers['finish']),round(cover.area,2),flush=True)
 r=ed.finish(D/'candidate.na');r.update(input=str(files[0]),input_sha256=sha(D/'input.na'),previous_count=len(by),references=[dict(path=str(f),sha256=sha(D/n)) for f,n in zip(files[1:],['example.na','altfater.na'])],obj=P15['obj'],braces=br,floors=rows,walls=walls_meta,body_cuts=sol,body_roofs_raised=sorted(set(extended)),stairs=[dict(index=j,upper=h,lower=l,outline=list(p.exterior.coords)) for j,h,l,p in passages])
 dump('build.json',r);print('result',r['updated_count'],r['candidate_sha256'])
if __name__=='__main__':main()


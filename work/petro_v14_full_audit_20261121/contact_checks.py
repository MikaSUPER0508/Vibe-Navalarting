import json
import sys

from check_and_snap import D,SOURCE,TOLERANCE,digest,parse,save,local_meshes,ng,np,vec,group_map
from close_visible import FINAL
from surface_audit import values_at
from shapely import STRtree,box,contains_xy,Point

sys.path.insert(0,str(D.parent/'petro_v12_openings_fair_20261121'))
from check_curves import hits_along,outside_x
from cut_openings import surveyed_openings


class DeckSurfaces:
    def __init__(self, by,geo):
        eligible=[];owners=[]
        for i,(v,f) in geo.items():
            if by[i].get('id') not in ('0','701','1669') or v[:,1].max()<2.2:
                continue
            t=v[f]
            norm=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]);length=np.linalg.norm(norm,axis=1)
            right=abs(norm[:,1])>.000001*length
            eligible.extend(t[right][:,:,[0,2,1]])
            owners.extend([i]*int(right.sum()))
        self.tri=np.asarray(eligible)
        self.owners=np.asarray(owners)
        lo=self.tri.min(1);hi=self.tri.max(1)
        self.tree=STRtree(box(lo[:,0]-1e-8,lo[:,1]-1e-8,hi[:,0]+1e-8,hi[:,1]+1e-8))

    def below_foot(self,p):
        ix=self.tree.query(Point(p[0],p[2]))
        xz=p[[0,2]];y=p[1]
        below=[];buried=[]
        for owner in set(self.owners[ix]):
            t=self.tri[ix[self.owners[ix]==owner]]
            hits=sorted(values_at(xz,t))
            if not hits:
                continue
            heights=[hits[0],*[b for a,b in zip(hits,hits[1:]) if b-a>2e-7]]
            if len(heights)%2==0:
                buried.extend(b for a,b in zip(heights[::2],heights[1::2]) if a-1e-7<=y<=b+1e-7)
            below.extend(h for h in heights if y-.14<h<=y+1e-7)
        if buried:
            return min(buried)
        return max(below) if below else None


def rail_support(by,geo):
    deck=DeckSurfaces(by,geo)
    found={}
    with np.load(D/'local_prefabs.npz') as archive:
        for i,e in by.items():
            typ=int(e.get('id'))
            if not 800<=typ<=815:
                continue
            local=archive['v'+str(typ)]
            feet=local[local[:,1]<local[:,1].min()+.0013]
            foot=np.unique(np.round(vec(e,'position')+(feet*vec(e,'scale'))@ng.rotation(e.find('rotation')).T,8),axis=0)
            clearance=[(h[1]-v)*1000 if (v:=deck.below_foot(h)) is not None else None for h in foot]
            found[i]=dict(positions=foot.tolist(),foot_gap_mm=clearance,level=float(foot[:,1].mean()))
    return found


def aperture_probe(geo):
    depths={6.3255:4.08,10.8255:8.582,16.4625:16.069,22.0755:19.785,
            28.8255:28.436,33.1395:30.760}
    records=[]
    for y,p,_ in surveyed_openings():
        ax,az,bx,bz=p.bounds
        samples=np.stack(np.meshgrid(np.linspace(ax,bx,23),np.linspace(az,bz,23)),axis=-1).reshape(-1,2)
        inset=p.buffer(-.007)
        points=samples[contains_xy(inset,samples[:,0],samples[:,1])]
        lo=np.array([ax,depths[y],az]);hi=np.array([bx,y+.0018,bz])
        hits={}
        for i,(v,f) in geo.items():
            if np.any(v.min(0)>hi) or np.any(v.max(0)<lo):
                continue
            inside=np.zeros(len(points),bool)
            for k,h in hits_along(points,v[f],[0,2],1):
                inside[k] |= (h>depths[y]) & (h<=y+.0018)
            if np.any(inside):
                hits[i]=np.flatnonzero(inside).tolist()
        records.append(dict(y=y,count=len(points),blocked=hits,open_samples=len(points)-len({j for h in hits.values() for j in h})))
    return records


def anchor_probe(parts,geo):
    ids=[13890,13892,13895,13901,13900]
    n=[]
    for i in ids:
        v,f=geo[i];rv=v[v[:,0]>0];edge=rv[np.argsort(rv[:,1])[-2:]]
        edge=edge[np.argsort(edge[:,2])]
        if not n:
            n.append(edge[0])
        n.append(edge[-1])
    stations=np.asarray(n)
    v,f=geo[22];p,fp=geo[14302]
    upper=np.array([v[5],(v[7]+p[5])/2,p[7],p[3]])
    z=np.linspace(102.50021,106.99982,549)
    y=np.interp(z,stations[:,2],stations[:,1]);x=np.interp(z,stations[:,2],stations[:,0])
    y=np.where(z<=upper[-1,2],np.interp(z,upper[:,2],upper[:,1]),y)
    x=np.where(z<=upper[-1,2],np.interp(z,upper[:,2],upper[:,0]),x)
    liner_id=next(i for i,e in parts.items() if e.get('id')=='1669')
    vv,ff=geo[liner_id]
    tri=vv[ff]
    shell=[]
    for side in (1,-1):
        out=outside_x(np.c_[y,z],tri,side)
        fail=~np.isfinite(out);d=np.abs(out[~fail]-x[~fail])*1000
        shell.append(dict(side=side,samples=len(out),uncovered=int(fail.sum()),p95_mm=float(np.quantile(d,.95)),max_mm=float(d.max())))
    supports=[]
    for i,e in parts.items():
        if e.get('id')!='6' or i not in geo:
            continue
        v,f=geo[i]
        if v[:,2].min()<102.49 or v[:,2].max()>107.001 or v[:,1].min()<5.:
            continue
        bottom=v[np.abs(v[:,1]-v[:,1].min())<.00005]
        side=1 if v[:,0].mean()>0 else -1
        top=np.unique(np.round(bottom,8),axis=0)
        if len(top)<2:
            continue
        samples=top[0]+np.linspace(0,1,33)[:,None]*(top[-1]-top[0])
        wall=outside_x(samples[:,[1,2]],tri,side)
        finite=np.isfinite(wall)
        cover=wall[finite]-side*samples[finite,0]
        supports.append(dict(part=i,side=side,at_base_liner_coverage=int(finite.sum()),samples=len(samples),
                             minimum_liner_embedded_mm=float(cover.min()*1000) if len(cover) else None))
    return dict(liner_id=liner_id,sill=shell,supports=supports)


def main():
    _,original=parse(SOURCE);r,new=parse(FINAL)
    old={i:(v,f) for i,v,f in local_meshes(original)};after=dict(old)
    group=group_map(r)
    snaps=json.loads((D/'snap_report.json').read_text('utf8'))
    final=json.loads((D/'final_seams.json').read_text('utf8'))
    assert digest(FINAL)==final['candidate_sha256']
    changed=set(snaps['edited_ids'])|{q['moved_part'] for q in final['separately_aligned_end_faces']}
    for i in changed:
        after[i]=ng.mesh(new[i])
    old_ap=aperture_probe(old);new_ap=aperture_probe(after)
    assert len(old_ap)==len(new_ap)==8
    for a,b in zip(old_ap,new_ap):
        assert a['count']==b['count'] and all(set(ix)<=set(a['blocked'].get(n,[])) for n,ix in b['blocked'].items()),(a,b)
    # Confirm each native rail against the actual nearest deck triangles. A
    # small, already present offset is reported separately from a new gap.
    old_rail=rail_support(original,old);after_rail=rail_support(new,after)
    assert old_rail.keys()==after_rail.keys()
    foot_gap=[];unresolved=[];maximum_extra=0.
    for i,new_values in after_rail.items():
        a=old_rail[i]['foot_gap_mm'];b=new_values['foot_gap_mm']
        assert len(a)==len(b)
        for j,(p,q) in enumerate(zip(a,b)):
            if p is not None and q is not None:
                maximum_extra=max(maximum_extra,q-p)
            if q is None and p is not None:
                unresolved.append([i,new_values['positions'][j],p])
        if any(q is None or q>1. for q in b):
            foot_gap.append(dict(id=i,level=new_values['level'],gap_mm=max((q for q in b if q is not None),default=None),
                                 out_of_range=sum(q is None for q in b)))
    anchor0=anchor_probe(original,old);anchor1=anchor_probe(new,after)
    assert anchor1['supports']==anchor0['supports']
    for a,b in zip(anchor0['sill'],anchor1['sill']):
        assert b['uncovered']<=a['uncovered'] and b['p95_mm']<=a['p95_mm']+1.,(a,b)
    shaft=[i for i in new if '8' in group[i]]
    result=dict(candidate_sha256=digest(FINAL),meshes=len(after), checked_drain_and_stair_openings=new_ap,
                anchor_baseline=anchor0,anchor_candidate=anchor1,
                rails=dict(count=len(after_rail),foot_samples=sum(len(p['foot_gap_mm']) for p in after_rail.values()),
                           maximum_increased_gap_mm=maximum_extra,remaining_existing_foot_offsets=foot_gap,
                           lost_support_samples=unresolved),
                propulsion=dict(parts=len(shaft),actual_geometry_parts=sum(i in after for i in shaft),
                                adjusted_701=sum(i in changed for i in shaft)))
    save('contact_checks.json',result)
    print('openings',[(r['y'],r['open_samples'],r['count']) for r in new_ap])
    print('rails',len(after_rail),'existing offsets',len(foot_gap),'max added gap mm',maximum_extra,'lost',unresolved[:10])
    print('anchor',anchor1)
    print('propulsion',result['propulsion'])


if __name__=='__main__':
    main()

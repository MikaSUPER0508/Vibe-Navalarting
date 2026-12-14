import hashlib
import json
from pathlib import Path
import sys

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent/'gw96_v7_deck_stack'))
from survey import ET, np, native, color, read
from bow import intersections
from deck import vertex_part, cap_triangles, bary

NAME = 'GW96_Hull_V9_Thin_Deck_Bulwarks'
MODEL = D/(NAME+'.na')
PAINT, RED, WOOD, BLACK = '65727B','673E38','675B4A','101112'
MIRROR = np.array([-1,1,1])
DECK_THICKNESS = .045
WALL_HEIGHT = .75
WALL_THICKNESS = .12
UPPER_START = 40.
LOWER_START = 70.


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tris(g, ids):
    return np.array([g[i] for i in ids])[:,native.F].reshape(-1,3,3)


def source_obj():
    vertices, faces = [], []
    for line in (D/'gw96hull.obj').read_text(encoding='utf-8').splitlines():
        fields=line.split()
        if not fields:
            continue
        if fields[0]=='v':
            vertices.append(tuple(map(float,fields[1:4])))
        elif fields[0]=='f':
            ids=[int(t.split('/')[0])-1 for t in fields[1:]]
            faces.extend((ids[0],a,b) for a,b in zip(ids[1:-1],ids[2:]))
    return np.array(vertices)[faces]


def belt_rail(vertices,y,start):
    line=vertices[(abs(vertices[:,1]-y)<1.e-6)&(vertices[:,0]>0)&(vertices[:,2]>=start-1.e-5)]
    marks=np.unique(line[:,2].round(4))
    rows=[line[abs(line[:,2]-z)<5.1e-5] for z in marks]
    return np.array([row[row[:,0].argmax()] for row in rows])


def physical(part):
    q=part.find('color')
    q.set('hex',PAINT)
    q.attrib.pop('deckType',None)
    return part


def layers(q):
    upper=[0,1,4,5]; lower=[2,3,6,7]
    tops,feet=q[upper],q[lower]
    seam=tops+(feet-tops)*(DECK_THICKNESS/(tops[:,1]-feet[:,1]))[:,None]
    wood,steel=q.copy(),q.copy()
    wood[lower]=seam
    steel[upper]=seam
    return wood,steel


def ring_levels(part_vertices, z=70.):
    at=part_vertices[(abs(part_vertices[:,2]-z)<.00002)&(part_vertices[:,0]>=-1e-7)]
    ys=np.unique(at[:,1].round(6))
    return np.array([at[abs(at[:,1]-y)<.000002][np.argmax(at[abs(at[:,1]-y)<.000002,0])] for y in ys])


def layer_faces(aft,fore):
    def end(a,b):
        return np.array([b,b*MIRROR,a,a*MIRROR])
    return [np.r_[end(c,d),end(a,b)] for a,b,c,d in zip(aft[:-1],aft[1:],fore[:-1],fore[1:])]


def bow_loft(old, selected, low, high, tail, parameters, reference=None, exact_stem=False):
    ov = np.array([old[i] for i in selected])
    verts=ov.reshape(-1,3)
    t=ov[:,native.F].reshape(-1,3,3)
    full=ring_levels(verts,low[0,2])
    full[0],full[-1]=low[0],high[0]
    lo0,hi0=low[0,1],high[0,1]
    fractions=(full[:,1]-lo0)/(hi0-lo0)
    cuts=np.asarray(parameters)
    assert cuts[0]==0 and cuts[-1]==1 and np.all(np.diff(cuts)>0)
    end_fractions=(tail[:,1]-low[-1,1])/(high[-1,1]-low[-1,1])

    def matching_cuts(grid):
        keys=np.abs(cuts[:,None]-grid).argmin(axis=1)
        assert np.all(np.diff(keys)>0),(grid,cuts,keys)
        return grid[keys]

    first_cuts=matching_cuts(fractions)
    final_cuts=matching_cuts(end_fractions) if exact_stem else cuts
    ring=[full]
    for j,(bottom,top) in enumerate(zip(low[1:],high[1:]),1):
        active=first_cuts if j==1 else final_cuts if j==len(low)-2 else cuts
        curve=bottom+(top-bottom)*active[:,None]
        if j==len(low)-1:
            cc=np.interp(curve[:,1],tail[:,1],tail[:,2])
            curve[:,0]=np.interp(curve[:,1],tail[:,1],tail[:,0])
            curve[:,2]=cc
        else:
            q=intersections(t,curve[1:-1,1:],(1,2),0)
            assert np.isfinite(q).all(),(j,curve[1:-1][~np.isfinite(q)])
            if reference is not None:
                widths=intersections(reference,curve[:,1:],(1,2),0)
                height=active[1:-1]
                delta=np.r_[bottom[0],top[0]]-widths[[0,-1]]
                delta=np.where(np.isfinite(delta),delta,0.)
                correction=delta[0]*(1-height)**2+delta[1]*height**2
                obj_weight=np.clip((102.-bottom[2])/9.,0,1)
                target=widths[1:-1]+correction
                q=q+(np.where(np.isfinite(target),target,q)-q)*obj_weight
            curve[1:-1,0]=q
        curve[0],curve[-1]=bottom,top
        ring.append(curve)
    # At Z=70 match every old corner. The first new former places its fine
    # corners on the long common edges, so subsequent bays can use wider bands.
    ref=np.stack([np.interp(fractions,first_cuts,ring[1][:,k]) for k in range(3)],axis=1)
    result=layer_faces(ring[0],ref)
    for a,b in zip(ring[1:-1],ring[2:]):
        if exact_stem and b is ring[-1]:
            aft=np.stack([np.interp(end_fractions,final_cuts,a[:,k]) for k in range(3)],axis=1)
            result.extend(layer_faces(aft,tail))
        else:
            result.extend(layer_faces(a,b))
    return result,ring,ref


def stern_points(g):
    # Continue up to the aft deck step. Select the actual outer edge of the
    # upper shoulder at its final stations by using the saved plate outline.
    ids=[2842,2846,2850]
    wood_points=np.array([g[i][4] for i in ids])
    return wood_points


def wall_support(g, parts, cap_bays):
    seats=[item['id'] for b in cap_bays for item in b]+list(range(2835,2851))
    seats += [i for i,q in g.items() if i not in seats and color(parts[i])==PAINT and
              q[:,2].max()>=-68. and q[:,2].min()<=-60. and q[:,1].max()>=7.5]
    r=cap_triangles(tris(g,seats),.82)
    return r[(r[:,:,1].min(1)>=7.50)&(r[:,:,1].max(1)<10.7)]


def deck_walls(g, parts, cap_bays):
    rim=[b[-1]['id'] for b in cap_bays[:-1]]
    roof=wall_support(g,parts,cap_bays)
    rails0=[g[rim[0]][4]]+[g[i][0] for i in rim]
    rail=np.array(rails0)
    cutoff=106.60
    k=np.searchsorted(rail[:,2],cutoff)
    tip0=rail[k-1]+(rail[k]-rail[k-1])*((cutoff-rail[k-1,2])/(rail[k,2]-rail[k-1,2]))
    rail=np.r_[rail[:k],tip0[None]]
    # The raised aft shoulder has an existing wood-covered ledge. Continue at
    # its wood boundary and stop at the step to the open quarterdeck.
    aft=stern_points(g)
    rail=np.r_[aft,rail]

    nodes=[]
    for s in (1,-1):
        frames=[]
        for j,(x,y,z) in enumerate(rail):
            x-=.035 if j<len(aft) else .014
            query=np.array([[x*s,z],[(x-WALL_THICKNESS)*s,z]])
            heights=intersections(roof,query,(0,2),1)
            assert np.isfinite(heights).all(),(query,heights)
            crown=max(heights)+WALL_HEIGHT
            frames.append(np.array([[query[0,0],crown,z],[query[1,0],crown,z],
                                    [query[0,0],heights[0]-.006,z], [query[1,0],heights[1]-.006,z]]))
        frames=np.array(frames)
        embed=np.full(len(frames),0.)
        for j,(a,b) in enumerate(zip(frames[:-1],frames[1:])):
            q=np.r_[b,a] if s==1 else np.r_[b,a][[1,0,3,2,5,4,7,6]]
            pts=(bary(18)@q[native.F[10:12]]).reshape(-1,3)
            support=intersections(roof,pts[:,[0,2]],(0,2),1)
            assert np.isfinite(support).all(),(s,j,pts[~np.isfinite(support)][:6])
            extra=max(0.,float((pts[:,1]-support).max())+.002)
            embed[j:j+2]=np.maximum(embed[j:j+2],extra)
        frames[:,2:,1]-=embed[:,None]
        nodes.append(frames)
    routes=[]
    for a,b,c,d in zip(nodes[0][:-1],nodes[0][1:],nodes[1][:-1],nodes[1][1:]):
        routes.extend([np.r_[b,a],np.r_[d,c][[1,0,3,2,5,4,7,6]]])
    # At the narrow stem the two walls meet a single solid end with appreciable
    # length. Keep its top straight across and follow the raked deck footprint.
    x,y,z=g[rim[-1]][0]
    x*=.6; z-=.001
    end=np.array([[x,y+WALL_HEIGHT,z],[-x,y+WALL_HEIGHT,z],[x,y-.004,z],[-x,y-.004,z]])
    root=np.array([nodes[0][-1,0],nodes[1][-1,0],nodes[0][-1,2],nodes[1][-1,2]])
    routes.append(np.r_[end,root])
    return routes,rail


def build():
    root,p,g=read(D/'input.na')
    v8=json.loads((D/'V8_layout.json').read_text(encoding='utf8'))
    assert sha(D/'input.na')==v8['candidate_sha256']
    bays=v8['cap_bays']
    ship=root.find('ship'); xml_groups=ship.find('partGroups')
    members={group.get('name'):[int(n) for n in group.get('ids').split(',')] for group in xml_groups}
    old_mid={r['id'] for bay in bays for r in bay}
    upper=[i for i in members['Topsides'] if i not in old_mid and g[i][:,2].min()>=UPPER_START-.00001
           and g[i][:,1].min()>=.74999 and g[i][:,1].max()<=7.25001]
    lower=[i for i in members['Underwater hull'] if g[i][:,2].min()>=LOWER_START-.00001]
    belt_verts=np.concatenate([g[i] for i in members['Black waterline band']])
    upper_lo=belt_rail(belt_verts,.75,UPPER_START)
    rims=[b[-1]['id'] for b in bays[:-1] if g[b[-1]['id']][:,2].min()>=UPPER_START-.00001]
    actual_upper=np.array([g[rims[0]][6]]+[g[i][2] for i in rims])
    # Exactly retain the old trim's rail heights and widths. The black belt
    # has one extra break at Z=53.45, lying partway along the upper rim span.
    paired=np.insert(actual_upper,2,actual_upper[1]+(actual_upper[2]-actual_upper[1])*((53.45-50)/10),axis=0)
    assert len(paired)==len(upper_lo)
    # The upper edge of the 701 side joins the actual lower edge of the rim.
    upper_verts=np.concatenate([g[i] for i in upper])
    t=upper_verts[(upper_verts[:,0]>.001)&(upper_verts[:,0]<.002)&(upper_verts[:,2]>103.35)]
    _,k=np.unique(t[:,1].round(5),return_index=True)
    us=t[k]
    obj=source_obj()
    assert np.allclose(obj.max(axis=(0,1)),[12.602509,10.987452,106.900925],atol=.0001)
    upper_world,ur,uf=bow_loft(g,upper,upper_lo,paired,us,[0,.16,.31,.46,.615,.72,.88,1],reference=obj)

    lower_hi=belt_rail(belt_verts,0.,LOWER_START)
    t=np.concatenate([g[i] for i in lower]); keel=t[(t[:,0]==0)&(t[:,1]<-6.72)]
    ls=t[(t[:,0]>.001)&(t[:,0]<.002)&(t[:,2]>100.4)]
    _,k=np.unique(ls[:,1].round(5),return_index=True)
    ls=ls[k]
    candidates=np.r_[ring_levels(t)[:1],keel,ls[:1]]
    _,keep=np.unique(candidates[:,2].round(4),return_index=True)
    lower_lo=candidates[keep]
    assert len(lower_lo)==len(lower_hi),(lower_lo,lower_hi)
    lower_world,lr,lf=bow_loft(g,lower,lower_lo,lower_hi,ls,[0,.011,.05,.105,.21,.39,.61,.82,1],exact_stem=True)

    result={}; changed={}; new={k:[] for k in members}; next_id=max(p)+1
    deleted=set(upper+lower)
    for group,prev,world in [('Topsides',upper,upper_world),('Underwater hull',lower,lower_world)]:
        for i,q in zip(prev,world):
            result[i]=vertex_part(p[i],i,q)
            changed[i]=q
            deleted.remove(i)

    new_deck=[]
    for bay in bays[:-1]:
        for item in bay:
            if item['role'] not in ('center','shoulder'):
                continue
            i=item['id']; w,s=layers(g[i])
            result[i]=vertex_part(p[i],i,w)
            result[i].set('ignorePhysics','true')
            changed[i]=w
            # The old part's solid volume stays in the structural substrate.
            support=physical(vertex_part(p[i],next_id,s))
            new['Topsides'].append(support)
            new_deck.append((i,next_id))
            next_id+=1

    wall, rail = deck_walls(g,p,bays)
    wall_ids=[]
    for q in wall:
        new['Deck'].append(vertex_part(p[2922],next_id,q))
        wall_ids.append(next_id)
        next_id+=1

    for i,e in p.items():
        if i in deleted:
            ship.remove(e)
        elif i in result:
            at=list(ship).index(e)
            ship.remove(e); ship.insert(at,result[i])
    for gg in xml_groups:
        name=gg.get('name')
        for e in new[name]:
            ship.insert(list(ship).index(xml_groups),e)
        ids=[i for i in members[name] if i not in deleted]+[int(e.get('instanceId')) for e in new[name]]
        gg.set('ids',','.join(map(str,ids)))
        if int(gg.get('primary')) not in ids:
            gg.set('primary',str(ids[0]))
    ship.set('description','GW96 | Thin deck, long bow courses and bulwarks')
    ET.indent(root)
    root.write(MODEL,encoding='utf-8',xml_declaration=True)
    status=dict(input_sha256=sha(D/'input.na'),candidate_sha256=sha(MODEL),parts=len(ship.findall('part')),
                obj_sha256=sha(D/'gw96hull.obj'),side_reference_sha256=sha(D/'Reference_Side.png'),
                upper_start=UPPER_START,lower_start=LOWER_START,
                upper_old=upper,lower_old=lower,upper_new=upper[:len(upper_world)],lower_new=lower[:len(lower_world)],
                deleted=sorted(deleted),changed=sorted(changed),added=[int(e.get('instanceId')) for group in new.values() for e in group],
                deck_layers=new_deck,walls=wall_ids,wall_rail=rail.tolist(),cap_bays=bays,
                upper_rings=[q.tolist() for q in ur],lower_rings=[q.tolist() for q in lr],
                first_upper_fine=uf.tolist(),first_lower_fine=lf.tolist())
    (D/'Build.json').write_text(json.dumps(status,indent=2),encoding='utf-8')
    print('Total',status['parts'],'upper',len(upper),len(upper_world),'lower',len(lower),len(lower_world),
          'wood layers',len(new_deck),'bulwarks',len(wall_ids))


if __name__=='__main__':
    build()

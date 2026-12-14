from survey_v41 import BASE, B, D, MODEL, N, OBJ, SOURCE, V40, digest, group_ids, np, read
from build_v37 import top_faces, edge_x, fit_heights
from build_v38 import write_vertices
from build_v40 import ET, write_json
from scipy.optimize import linprog

PORT=(7855,7853,7851,7849,7847,7845,7805,7807,7809,7811,7813,7815,7831,7832,7835,7836,
      7859,7839,7840,8,7817,7819,7821,7823,7825,7827,7829,13057,13063,13067,13071,13075,13079,13083,13087)
STARBOARD=(7856,7854,7852,7850,7848,7846,7806,7808,7810,7812,7814,7816,7833,7834,7837,7838,
           7860,7842,7843,7844,7818,7820,7822,7824,7826,7828,7830,13060,13065,13069,13073,13077,13081,13085,31)
RUNS={-1:PORT,1:STARBOARD}
STEM=(13091,13092)
WOOD_FIX={(-1,14.8665):(1550,False),(1,14.8665):(1552,False),
          (-1,24.528):(1557,True),(1,24.528):(1560,True)}
TITLE='Grozovoi V41 | Forecastle and sheer cap alignment'


def cap_end(v, side, front):
    z=v[:,2].max() if front else v[:,2].min()
    ids=np.flatnonzero(abs(v[:,2]-z)<.000013)
    assert len(ids)==4,(side,front,v)
    inner0, inner1, outer0, outer1=ids[np.argsort(v[ids,0]*side)]
    inner=sorted((inner0,inner1),key=lambda i:v[i,1])
    outer=sorted((outer0,outer1),key=lambda i:v[i,1])
    return np.array([outer[0],inner[0],outer[1],inner[1]])


def scrub_mark(old,current):
    if current.find('color').get('hex')=='FF0000':
        current.find('color').set('hex',old.find('color').get('hex'))


def align_fore_rails(parts,groups):
    core=groups['Deck']+list(PORT)+list(STARBOARD)
    core+=[i for i in groups['Deck Edges'] if parts[i].get('id')=='701' and i not in core]
    surface=top_faces(B.triangles(parts,core))
    polygon=B.outline(surface)
    surface=surface[:,:,[1,0,2]]
    reports=[]
    for run in B.decks(parts,groups):
        if run.get('support')!='Deck Edges' or run.get('span',[0])[0]<25:
            continue
        ids=run['ids']
        a=B.profiles(run,parts)
        side=run['side']
        zs=a[:,2]
        edge_z=np.unique(B.sh.get_coordinates(polygon.boundary)[:,1])
        rows=[]
        upper=[]
        for j,(lo,hi) in enumerate(zip(zs,zs[1:])):
            near=edge_z[(edge_z>lo)&(edge_z<hi)]
            stations=np.unique(np.r_[np.linspace(lo,hi,max(5,int((hi-lo)/.04)+1)),near])
            f=(stations-lo)/(hi-lo)
            row=np.zeros((len(stations),len(a)))
            row[:,j],row[:,j+1]=1-f,f
            safe=polygon.buffer(-(B.rail_radius(parts[ids[j]])+.003))
            bound=edge_x(safe,stations,side)
            assert np.isfinite(bound).all(),ids[j]
            rows.extend(row)
            upper.extend(bound-2e-5)
        former=a[:,0]*side
        solution=linprog(-np.ones(len(a)),A_ub=np.array(rows),b_ub=np.array(upper),
                         bounds=np.c_[former-.18,former],method='highs')
        assert solution.success,(run['label'],solution.message)
        xy=np.c_[solution.x*side,zs]
        y=fit_heights(run,xy,surface,parts,.019,{})
        assert y is not None,run['label']
        revised=np.c_[xy[:,0],y,zs]
        for i,start,end in zip(ids,revised[:-1],revised[1:],strict=True):
            B.place(parts[i],start,end)
        reports.append({'side':side,'ids':ids,'max_transverse_move_m':float(np.max(abs(revised[:,0]-a[:,0]))),
                        'max_height_move_m':float(np.max(abs(revised[:,1]-a[:,1])))})
    return reports


def build():
    assert digest(SOURCE)==digest(BASE)
    root,ship,parts=read(BASE)
    _,_,prev=read(V40)
    vertices={i:N.mesh(parts[i])[0] for run in RUNS.values() for i in run}
    marked={i for i in parts if parts[i].find('color').get('hex')=='FF0000'}
    assert len(marked)==12 and marked<=vertices.keys()
    for i,v in vertices.items():
        if i!=8:
            v[:,2]-=.1

    exact=[]
    touched_decks=[]
    for sign,ids in RUNS.items():
        for i,k in zip(ids,ids[1:]):
            a,b=vertices[i],vertices[k]
            ia,ib=cap_end(a,sign,True),cap_end(b,sign,False)
            before=np.linalg.norm(a[ia]-b[ib],axis=1)
            assert np.max(abs(a[ia,2]-b[ib,2]))<.000009
            ref=a[ia].copy()
            # Preserve the outer heel. Follow the existing deck thickness on the
            # inboard side where the forecastle and cambered bow slabs meet.
            if i in (7839,7842):
                ref[[1,3]]=b[ib][[1,3]]
            if i in (7815,7816,7829,7830):
                ref[1]=b[ib][1]
            ref[:,2]=round(float(ref[:,2].mean()),7)
            a[ia]=b[ib]=ref
            key=(sign,round(ref[0,2],4))
            if key in WOOD_FIX:
                wood,front=WOOD_FIX[key]
                pts=N.mesh(parts[wood])[0]
                z=pts[:,2].max() if front else pts[:,2].min()
                outer=np.flatnonzero(np.isclose(pts[:,2],z,atol=1e-6,rtol=0))
                outer=outer[np.argsort(pts[outer,0]*sign)[-2:]]
                outer=outer[np.argsort(pts[outer,1])]
                pts[outer]=ref[[1,3]]
                write_vertices(parts[wood],pts)
                touched_decks.append(wood)
            exact.append({'aft':i,'fore':k,'pre_snap_m':float(before.max()),
                          'z_m':float(ref[0,2])})

    # The aftmost cap connects into the full-width deck plating. The stem
    # ends join the existing single center closure at its already matched z.
    for i,v in vertices.items():
        original=N.mesh(parts[i])[0]
        if np.max(abs(original-v))>1e-9:
            write_vertices(parts[i],v)
        if i in marked:
            scrub_mark(prev[i],parts[i])
    rails=align_fore_rails(parts,group_ids(ship))
    ship.set('description',TITLE)
    ET.ElementTree(root).write(MODEL,encoding='utf-8',xml_declaration=True)
    write_json(D/'Build.json',{'source_sha256':digest(BASE),'sha256':digest(MODEL),'obj_sha256':digest(OBJ),
                               'obj_uniform_scale':15,'parts':len(parts),'marked':sorted(marked),
                               'cap_parts':{str(k):list(v) for k,v in RUNS.items()},
                               'restored_z_offset_m':-.1,'previously_aligned_cap_instance':8,
                               'joins':exact,'stem_closure':list(STEM),'wood_join_pieces':touched_decks,
                               'rails':rails})
    print(len(parts),'caps',len(vertices),'joins',len(exact),digest(MODEL),flush=True)


if __name__=='__main__':build()

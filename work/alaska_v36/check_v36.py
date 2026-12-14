from hashlib import sha256
import json

from survey_v36 import D, INPUT, MODEL, STOCK, Image, ImageDraw, bytes_color, groups, ids, load, meshes, native, normals, np, points, render_view, signature, unit, world
from build_v36 import LIMIT
from edges_v36 import BLUE, FLIGHT, HANGAR, DeckEdges
from radar_v36 import wall_height


def hangar_check(doc,parts):
    areas=doc['evidence']['hangar']
    y0=areas['y_m'];stations=np.asarray(areas['stations'])
    section=[]
    for i in areas['red_ids']:
        v,_=native.mesh(parts[i])
        for p in v[[0,1,4,5]]:
            dx=abs(p[0])-np.interp(p[2],stations[:,0],stations[:,1]);dy=p[1]-y0
            section.append(float(np.hypot(dx,dy)))
    for i in (1464,1467):
        v,_=native.mesh(parts[i])
        for p in v[[2,3,6,7]]:
            if abs(p[0])>9:
                dx=abs(p[0])-np.interp(p[2],stations[:,0],stations[:,1]);dy=p[1]-y0
                section.append(float(np.hypot(dx,dy)))
    walls=[]
    for a,c in [(1464,1465),(1465,1466),(1467,1468),(1468,1469)]:
        x,_=native.mesh(parts[a]);z,_=native.mesh(parts[c])
        walls.append(float(np.linalg.norm(x[:4]-z[4:],axis=1).max()))
    assert max(section+walls)<.001,(section,walls)
    return dict(max_shell_to_hangar_gap_m=max(section),max_neighbor_corner_gap_m=max(walls))


def array_check(doc,parts,actual,stock):
    p0=points(stock['306'])
    codes=[]
    for r in doc['evidence']['radar']:
        i=r['id'];part=parts[i]
        assert part.get('id')=='306' and i+1 not in parts
        frame=native.rotation(part.find('rotation'))
        origin=world(part,[0,0,0]); raw=p0*np.array([float(part.find('scale').get(a)) for a in 'xyz'])
        face=(p0[:,2]>.185)&(p0[:,2]<.21)
        edge=(p0[:,2]>.024)&(p0[:,2]<.047)
        back=p0[:,2]<-.15
        shell=actual[1486][6:8] if i==2147 else actual[1486][4:6]
        delta=raw[:,2]-wall_height(frame,origin,shell,raw[:,:2])
        assert np.isfinite(delta[face|edge|back]).all()
        assert delta[face].min()>.015 and delta[edge].max()<.075
        assert np.all(delta[back]<0)
        codes.append(dict(id=i,face_clearance_min_m=float(delta[face].min()),edge_standoff_max_m=float(delta[edge].max()),
                          backplate_inset_min_m=float((-delta[back]).min())))
    return codes


def floor_set(parts,keys):
    return DeckEdges(np.concatenate([native.mesh(parts[i])[0][native.F[8:10]] for i in keys]))


def rail_check(doc,parts,old,stock):
    deck=floor_set(parts,doc['evidence']['deck_ids']);roof=floor_set(parts,HANGAR)
    zones={'deck':deck,'roof':roof}
    min_inset=1.;max_inset=0.;edge_dist=[]
    for i in BLUE:
        assert signature(parts[i])==signature(old[i])
    for r in doc['details']['rails']:
        i=r['id']; p=parts[i];s=points(stock[p.get('id')]);
        local=s[s[:,1]<.001]
        scene=world(p,local);floor=zones[r['deck']]
        clearance=floor.field.y(scene[:,0],scene[:,2])-scene[:,1]
        assert np.isfinite(clearance).all(),i
        assert clearance.min()>-.001 and clearance.max()<.076,(i,clearance.min(),clearance.max())
        min_inset=min(min_inset,float(clearance.min()));max_inset=max(max_inset,float(clearance.max()))
        if r.get('stern_return'):
            continue
        for q in world(p,np.array([[0.,0.,z] for z in (s[:,2].min(),s[:,2].max())])):
            edge=floor.side(q[2],np.sign(q[0]),q[1]+.028)
            dx=abs(q[0]-edge[0]); assert .045<dx<.156,(i,dx)
            edge_dist.append(float(dx))
    return dict(count=len(doc['details']['rails']),inset_range_m=[min_inset,max_inset],
                edge_setback_range_m=[min(edge_dist),max(edge_dist)],blue_references_preserved=list(BLUE))


def net_check(doc,parts,ms):
    deck=floor_set(parts,FLIGHT).field
    witnesses=[];outward=[]
    for r in doc['details']['net']:
        i=r['id'];part=parts[i];v=points(ms[i]);
        assert part.get('id')=='345'
        if r['kind']=='corner':
            continue
        inner=np.array(r['inner']);outer=np.array(r['outer']);direction=np.array(r['out'])
        assert abs(float(deck.y(inner[0],inner[2]))-inner[1])<.001
        assert not np.isfinite(deck.y(outer[0],outer[2]))
        x=(v-inner)@direction
        inside=v[x<.045];outside=v[x>.81]
        assert len(inside)>0 and len(outside)>0
        covers=deck.y(inside[:,0],inside[:,2]); valid=np.isfinite(covers)
        assert valid.any()
        anchored=inside[valid];top=anchored[:,1].max();bottom=anchored[:,1].min()
        assert bottom<inner[1]-.013 and top>inner[1]-.019,(i,bottom,top,inner[1])
        witnesses.append(float(inner[1]-bottom));outward.append(float(inner[1]-outside[:,1].max()))
    return dict(total=len(doc['details']['net']),supported_runs=len(witnesses),min_attach_depth_m=min(witnesses),
                outer_drop_range_m=[min(outward),max(outward)])


def anchor_check(doc,parts,actual,stock):
    caps=[]
    for r in doc['evidence']['yellow_anchors']['capstans']:
        i=r['id'];v=points(actual[i]); pedestal=points(actual[r['base']]);
        seat=pedestal[:,1].max()-v[:,1].min()
        assert parts[i].get('id')=='1260' and .012<seat<.075,(i,seat)
        caps.append(dict(id=i,nominal_bed_overlap_m=float(seat)))
    for i in doc['evidence']['yellow_anchors']['guide_ids']:
        assert parts[i].get('id')=='1340'
    v=points(stock['228']);mid=(v.max(0)+v.min(0))*.5
    worst=[]
    for r in doc['details']['chains']:
        nodes=np.asarray(r['nodes']);parts_here=r['ids'];errors=[]
        for i,a,c in zip(parts_here,nodes,nodes[1:]):
            p=parts[i]
            assert p.get('id')=='228'
            error=np.linalg.norm(world(p,mid)-(a+c)*.5)
            assert error<.001
            errors.append(float(error))
        worst.extend(errors)
    return dict(capstans=caps,chains=len(doc['details']['chains']),max_chain_centerline_error_m=max(worst))


def render_stage(parts,actual):
    m=np.concatenate(list(actual.values()));cs=np.concatenate([np.tile(bytes_color(parts[i]),(len(t),1)) for i,t in actual.items()])
    views=[
        ('Helicopter landing deck / perimeter net',[.67,.79,-.79],[0,10,-47],[22,12],25),
        ('Hangar side / matched shell and deck rail',[1,.32,-.50],[0,12,-26],[18,8],25),
        ('Original AN/SPY-1 / direct seating',[.84,.20,.95],[0,19.2,18],[12,6.5],37),
        ('Foredeck / round capstans and laid chain',[.36,.72,.49],[0,11,94],[15,9],28),
    ]
    panels=[(name,render_view(m,cs,np.array(eye),np.array(center),half,px)) for name,eye,center,half,px in views]
    left,right=panels[:2],panels[2:];sizes=[max(im.width for _,im in col) for col in (left,right)]
    height=max(sum(im.height+24 for _,im in col) for col in (left,right))
    board=Image.new('RGB',(sum(sizes)+8,height),'#18202B');draw=ImageDraw.Draw(board)
    for x,col in [(0,left),(sizes[0]+8,right)]:
        y=0
        for title,im in col:
            draw.text((x+8,y+5),title,fill='white');board.paste(im,(x,y+24));y+=im.height+24
    board.save(D/'Preview.png')


def verify():
    doc=json.loads((D/'Build.json').read_text('utf-8'))
    t0,old=load(INPUT);t,p=load(MODEL)
    before=groups(t0.find('ship'));after=groups(t.find('ship'))
    s=sha256(MODEL.read_bytes()).hexdigest()
    added={int(i):r for i,r in doc['new'].items()};removed=set(map(int,doc['removed']));changed=set(map(int,doc['changed']))
    assert s==doc['model_sha256'] and len(p)==doc['parts']<=LIMIT
    assert p.keys()-old.keys()==set(added) and old.keys()-p.keys()==removed
    assert {i for i in p.keys()&old.keys() if signature(p[i])!=signature(old[i])}==changed
    assert before.keys()==after.keys()
    for name,g in before.items():
        expected=[i for i in ids(g) if i not in removed]+[i for i,r in added.items() if r['group']==name]
        assert ids(after[name])==expected
    assert not [i for i,v in p.items() if v.find('color').get('hex') in ('FF0000','00FF00','FFFF00')]
    stock=np.load(STOCK); actual=meshes(p,stock)
    assert len(actual)==len(p)
    sections=np.array([native.mesh(q)[0] for q in p.values() if q.get('id')=='701'])
    fwd=sections[:,:4,2].mean(1)-sections[:,4:,2].mean(1)
    assert fwd.min()>0 and normals(sections[:,native.F[:2]].reshape(-1,3,3))[:,2].min()>0
    assert all(native.volume(*native.mesh(p[i]))>0 for i in changed if p[i].get('id')=='701')
    result=dict(sha256=s,parts=len(p),bow_701_min_forward_m=float(fwd.min()),hangar=hangar_check(doc,p),
                arrays=array_check(doc,p,actual,stock),railings=rail_check(doc,p,old,stock),net=net_check(doc,p,actual),
                anchors=anchor_check(doc,p,actual,stock),game_load='Not checked')
    render_stage(p,actual)
    (D/'Verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    verify()

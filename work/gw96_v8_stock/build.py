from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'gw96_v7_deck_stack'))
from survey import read, np, ET, native, color
from deck import vertex_part
from fair_bow import fit_lower

NAME = 'GW96_Hull_V8_Flush_Rim_Stock'
MODEL = D/(NAME+'.na')
PAINT = '65727B'
WOOD = '675B4A'
MIRROR = np.array([-1.,1.,1.])


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def wood(part):
    c = part.find('color')
    c.set('hex',WOOD)
    c.set('deckType','Wooden')
    return part


def row(right,center,fore):
    offset = 0 if fore else 4
    edge, lower_edge = right[offset], right[offset+2]
    if center is None:
        shoulder = (edge+right[offset+1])/2
        ridge = right[offset+1]
    else:
        shoulder, ridge = center[offset:offset+2]
    return np.array([edge,lower_edge,shoulder,ridge])


def bay_701(top_aft, bottom_aft, top_fore, bottom_fore, k):
    def cap(t,b):
        return [t[k+1],t[k],b[k+1],b[k]]
    return np.array(cap(top_fore,bottom_fore)+cap(top_aft,bottom_aft))


def deck_frames(former, aft=False, broad=True, tip_joint=None):
    edge,foot,shoulder,ridge = former
    margin = .24 if aft else min(.20,edge[0]*.20)
    x = edge[0]-margin if tip_joint is None else tip_joint[0]
    blend = (x-shoulder[0])/(edge[0]-shoulder[0])
    lap = shoulder+(edge-shoulder)*blend
    if aft:
        # These are supplied by the actual V7 wooden shoulder at Z=-60.
        lap,shoulder,ridge = aft
    elif not broad:
        # The native foredeck is flat across its width beyond Z=105.365.
        lap[1] = ridge[1]
    else:
        shoulder = shoulder.copy()
        shoulder[1] = ridge[1]

    def foot_below(q):
        if tip_joint is not None and abs(abs(q[0])-x)<1e-6:
            return np.array([np.sign(q[0])*tip_joint[1],foot[1],foot[2]])
        return np.array([foot[0]*q[0]/edge[0],foot[1],foot[2]])

    if broad:
        top = [edge*MIRROR,lap*MIRROR,shoulder*MIRROR,shoulder,lap,edge]
        if aft:
            top.insert(3,ridge)
        bottom = [foot_below(q) for q in top]
    else:
        top = [edge*MIRROR,lap*MIRROR,lap,edge]
        bottom = [foot_below(q) for q in top]
    return np.asarray(top),np.asarray(bottom)


def aft_match(live):
    lap = (live[2847][1]*MIRROR+live[2850][0])/2
    shoulder = (live[2848][1]*MIRROR+live[2849][0])/2
    ridge = live[2849][1]
    return lap,shoulder,ridge


def hull_caps(stock, live):
    middle = [(i,i+2) for i in range(1084,1136,4)]
    upper = [(2362,2364),(2382,2384),(2402,2404),(2422,2424),(2442,2444)]
    regular = middle+upper
    normals = []
    for center,rim in regular:
        normals.append((row(stock[rim],stock[center],False),row(stock[rim],stock[center],True)))
    c103 = normals[-1][1]
    c105 = row(stock[2749],None,True)
    c105[2,0] = c103[2,0]*c105[0,0]/c103[0,0]
    c105[2,1] = c105[3,1]
    normals.append((c103,c105))

    fore_tip = row(stock[2751],None,True)
    edge,foot,_,ridge = fore_tip
    far_top = np.array([edge[0]*.8,edge[1],ridge[2]])
    far_bottom = foot.copy(); far_bottom[0] *= .8
    near_bottom = c105[1].copy(); near_bottom[0] = .60
    keys = np.array([near_bottom,far_top,far_bottom])
    plane = np.linalg.solve(np.c_[keys[:,1:],np.ones(3)],keys[:,0])
    near_top = c105[0].copy(); near_top[0] = np.r_[near_top[1:],1]@plane
    tip_joint = (near_top[0],near_bottom[0])
    assert c105[2,0]<near_top[0]<c105[0,0] and near_bottom[0]<c105[1,0]

    result = []
    for j,(aft,fore) in enumerate(normals):
        aft_top,aft_bottom = deck_frames(aft,aft=aft_match(live) if j==0 else False)
        fore_top,fore_bottom = deck_frames(fore,tip_joint=tip_joint if j==len(normals)-1 else None)
        if j==0:
            # A short blending bay preserves the camber of the adjoining aft deck.
            mid = (fore_top[2]+fore_top[3])/2
            fore_top = np.insert(fore_top,3,mid,axis=0)
            fore_bottom = np.insert(fore_bottom,3,(fore_bottom[2]+fore_bottom[3])/2,axis=0)
        roles = ['rim','shoulder','center','center','shoulder','rim'] if j==0 else ['rim','shoulder','center','shoulder','rim']
        segments = [(bay_701(aft_top,aft_bottom,fore_top,fore_bottom,k),role) for k,role in enumerate(roles)]
        result.append(segments)

    ratio = (106.65-near_top[2])/(far_top[2]-near_top[2])
    cut_t = near_top+(far_top-near_top)*ratio
    cut_b = near_bottom+(far_bottom-near_bottom)*ratio
    p0,p1 = deck_frames(c105,broad=False,tip_joint=tip_joint)
    q0,q1 = np.array([edge*MIRROR,far_top*MIRROR,far_top,edge]),np.array([foot*MIRROR,far_bottom*MIRROR,far_bottom,foot])
    cut_top,cut_bottom = np.array([cut_t*MIRROR,cut_t]),np.array([cut_b*MIRROR,cut_b])
    # Keep each raked outer face whole. The two center blocks meet its planar
    # inner face and make the fore/aft wood-to-metal break inside the rim.
    center = bay_701(p0[1:3],p1[1:3],cut_top,cut_bottom,0)
    plug = bay_701(cut_top,cut_bottom,q0[1:3],q1[1:3],0)
    result.append([(bay_701(p0,p1,q0,q1,0),'rim'),(center,'center'),(bay_701(p0,p1,q0,q1,2),'rim')])
    result.append([(plug,'stem')])
    caps_mid = {i for a,_ in middle for i in (a,a+1,a+2)}
    caps_bow = {i for a,_ in upper for i in range(a,a+4)}|{2749,2750,2751,2752}
    return result,caps_mid,caps_bow


def build():
    root,live,w = read(D/'input.na')
    _,stock,ref = read(D/'stock_reference.na')
    ship = root.find('ship')
    assert len(live)==968 and len(ref)==1184
    group_node = ship.find('partGroups')
    groups = {g.get('name'):[int(i) for i in g.get('ids').split(',')] for g in group_node}
    splines = {i for i,p in live.items() if p.get('id')=='1669'}
    assert splines=={2878,2879}
    marked = {i for i in groups['Topsides'] if color(live[i])=='FF0000'}
    deck_main = {i for i in groups['Deck'] if i in w and w[i][:,2].min()>=-60.00001}
    assert len(deck_main)==116, len(deck_main)
    bays,cap_mid,cap_bow = hull_caps(ref,w)
    deleted = splines|deck_main|cap_mid
    affected_marks = sorted(marked-deleted)
    assert all(color(stock[i])==PAINT for i in affected_marks)
    for i in affected_marks:
        c = live[i].find('color')
        c.attrib.clear()
        c.attrib.update(stock[i].find('color').attrib)

    for i in deleted:
        ship.remove(live[i])
    added = {name:[] for name in groups}
    restored = {i for i,p in stock.items() if i not in live and i not in cap_bow and
                color(p) in (PAINT,'673E38') and ref[i][:,2].min()>=70-5e-6}
    assert len(restored)==223,len(restored)
    group_stock = {i:('Underwater hull' if color(stock[i])=='673E38' else 'Topsides') for i in restored}
    lower = [i for i in sorted(restored) if group_stock[i]=='Underwater hull']
    fair, fair_report = fit_lower(np.array([ref[i] for i in lower]))
    adjusted = {i:q for i,q in zip(lower,fair) if np.max(abs(q-ref[i]))>1e-8}
    for i in sorted(restored):
        part = vertex_part(stock[i],i,adjusted[i]) if i in adjusted else deepcopy(stock[i])
        added[group_stock[i]].append(part)

    next_id = max(live)+1
    template = stock[1096]
    bay_ids = []
    for bay in bays:
        ids = []
        for q,role in bay:
            p = vertex_part(template,next_id,q)
            metallic = role in ('rim','stem')
            added['Topsides' if metallic else 'Deck'].append(p if metallic else wood(p))
            ids.append(dict(id=next_id,role=role))
            next_id+=1
        bay_ids.append(ids)

    for g in group_node:
        name = g.get('name')
        kept = [i for i in groups[name] if i not in deleted]
        new = [int(p.get('instanceId')) for p in added[name]]
        g.set('ids',','.join(map(str,kept+new)))
        if int(g.get('primary')) not in kept:
            g.set('primary',str((new+kept)[0]))
    for ps in added.values():
        for p in ps:
            ship.insert(list(ship).index(group_node),p)

    ship.set('description','GW96 | Stock hull and flush deck rim')
    ET.indent(root)
    root.write(MODEL,encoding='utf-8',xml_declaration=True)
    status = dict(input_sha256=sha(D/'input.na'), reference_sha256=sha(D/'stock_reference.na'),
                  candidate_sha256=sha(MODEL), parts=len(ship.findall('part')),
                  removed=sorted(deleted), recolored=affected_marks, restored=sorted(restored), cap_bays=bay_ids,
                  lower_bow_refit=fair_report|{'adjusted':sorted(adjusted)},
                  temporary_deck_marks_removed=sorted(i for i in deck_main if color(live[i])=='6F6F6F'),
                  screenshot_sha256={n:sha(D/n) for n in ('Reference_Rim.png','Reference_Deck.png')})
    (D/'Build.json').write_text(json.dumps(status,indent=2),encoding='utf-8')
    print('total',status['parts'],'stock bow restored',len(restored),'full-width center bays',len(bays)-2)


if __name__=='__main__':
    build()

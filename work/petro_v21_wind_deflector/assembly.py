from pathlib import Path
from hashlib import sha256
from collections import Counter
from copy import deepcopy
import sys
import json
import re
import xml.etree.ElementTree as ET
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'petro_wind_study'))
from fit_cap import PARAM,PARAM_IN,IDS
from profile import support_groups
from audit import BASE, M, ng, ROOT, OBJ, read_parts, connected

LIVE=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/V18_AA_Bulwarks_and_Bridge.2.na'
CANDIDATE=HERE/'candidate.na'
OUT=ROOT/'outputs/Petropavlovsk_V21_Wind_Deflector.na'
LEVELS=(16.3845,16.4835,16.584,16.6845)
SHELF_UNDER=15.333
SHELF=15.354
WALL_FOLD=16.5045
RIB_TOP=16.6635
OUT_TUCK=np.asarray([[-3.342,7.848],[-3.342,16.314],[-1.674,18.696],[1.674,18.696],[3.342,16.314],[3.342,7.848]])
IN_TUCK=np.asarray([[-3.321,7.848],[-3.321,16.308],[-1.6635,18.6765],[1.6635,18.6765],[3.321,16.308],[3.321,7.848]])
LOW_WALL=np.asarray([[-2.9925,7.848],[-2.9925,16.203],[-1.491,18.3465],[1.491,18.3465],[2.9925,16.203],[2.9925,7.848]])
SHOULDER=np.asarray([[-3.093,7.848],[-3.093,16.2345],[-1.5435,18.447],[1.5435,18.447],[3.093,16.2345],[3.093,7.848]])
WALL_INSIDE=np.asarray([[-2.892,7.848],[-2.892,16.1715],[-1.44,18.2475],[1.44,18.2475],[2.892,16.1715],[2.892,7.848]])
REFERENCE_LIVE='c8e00cd99b96ba152e55bce40da846ed457b67f27a03f8905e98922c6ec40395'
REFERENCE_V20='6e067ad219f29bed13c6d8390690ed485920ddb644290901cb794244fded5c8a'
REFERENCE_OBJ='162b5248144ec820f91d9a13e4e16bcb5672af7386f79810b975d4999064674c'

def world(xz,y):
    return np.insert(np.asarray(xz,float),1,y,axis=1)

def vector_groups(a):
    return np.asarray(a,float).reshape(-1,2)

def as_panel(lo_in,lo_out,hi_in,hi_out,y0,y1):
    return np.concatenate((world(lo_in,y0),world(lo_out,y0),world(hi_in,y1),world(hi_out,y1)))

def direction(u):return u/np.linalg.norm(u)

def signature(part):
    return [(e.tag,sorted(e.attrib.items()),(e.text or '').strip()) for e in part.iter()]

def rib_source():
    _,sups=support_groups()
    sups=sorted(sups,key=lambda t:(t[:,:,2].mean(),t[:,:,0].mean()))
    assert len(sups)==34
    for top in sups:
        p=top.reshape(-1,3)
        lo,hi=p[:,[0,2]].min(0),p[:,[0,2]].max(0)
        include=(np.all(M[:,:,[0,2]].min(1)>=lo-.012,axis=1)&np.all(M[:,:,[0,2]].max(1)<=hi+.012,axis=1)
                 &(M[:,:,1].min(1)>=SHELF-1e-6)&(M[:,:,1].max(1)<=RIB_TOP+1e-6))
        all_top={tuple(x.round(7)) for x in p}
        candidates=connected(M[include])
        same=[g for g in candidates if len(g)==14 and all_top.issubset({tuple(x.round(7)) for x in g.reshape(-1,3)})]
        assert len(same)==1,(lo,hi,[(len(g),g.shape) for g in candidates])
        yield same[0]

def rib_sections(source):
    pts=np.unique(source.reshape(-1,3),axis=0)
    floor=pts[np.isclose(pts[:,1],SHELF)]
    _,_,axes=np.linalg.svd(floor[:,[0,2]]-floor[:,[0,2]].mean(0))
    n=axes[0]
    out_vec=floor[:,[0,2]].mean(0)-np.array([0.,13.2])
    if n@out_vec<0:n=-n
    t=np.array([n[1],-n[0]])
    sort=lambda a:a[np.argsort(a@t)]
    split=lambda a:np.split(a[np.argsort(a@n)],[2])
    bottom,outer=split(floor[:,[0,2]])
    root=sort(bottom)-.003*n
    end_layers=[outer,outer]
    end_layers.extend(pts[np.isclose(pts[:,1],y)][:,[0,2]] for y in LEVELS[1:3])
    end_layers.append(split(pts[np.isclose(pts[:,1],RIB_TOP)][:,[0,2]])[1])
    assert all(a.shape==(2,2) for a in end_layers)
    heights=(SHELF,*LEVELS[:3],RIB_TOP)
    return [(root,sort(a),y) for a,y in zip(end_layers,heights)]

def plan_builder(base_parts):
    specs={}
    n=max(base_parts)+1
    def add(geometry,kind,color='81919A',label=None,limit=.002):
        nonlocal n
        p=np.asarray(geometry,float)
        if ng.volume(p,ng.F)<0:p=p[[1,0,3,2,5,4,7,6]]
        err=ng.convex_error(p,ng.F)
        assert err<limit,(kind,label,err,p)
        el=ng.make_vertex_hull(n,p,color=color,armor=8,physics=False,decimals=8)
        specs[n]={'kind':kind,'label':label,'points':p,'element':el,'convexviation':err}
        n+=1
        return n-1

    path_pairs=[]
    cap=[]
    runs=[]
    outs=(PARAM,OUT_TUCK,OUT_TUCK,PARAM)
    ins=(PARAM_IN,IN_TUCK,IN_TUCK,PARAM_IN)
    for i in range(5):
        edge=slice(i,i+2)
        cap.append([add(as_panel(ins[k][edge],outs[k][edge],ins[k+1][edge],outs[k+1][edge],LEVELS[k],LEVELS[k+1]),
                        'fold',label=[i,k]) for k in range(3)])
        ledge=add(as_panel(LOW_WALL[edge],PARAM[edge],LOW_WALL[edge],PARAM[edge],15.3255,SHELF),'shelf','687C88',i)
        backing=add(as_panel(WALL_INSIDE[edge],LOW_WALL[edge],WALL_INSIDE[edge],LOW_WALL[edge],SHELF_UNDER,WALL_FOLD),'wall',label=[i,0])
        shoulder=add(as_panel(WALL_INSIDE[edge],LOW_WALL[edge],WALL_INSIDE[edge],SHOULDER[edge],WALL_FOLD,LEVELS[-1]),'wall',label=[i,1])
        runs.append([ledge,backing,shoulder])
        path_pairs.extend(zip(cap[-1],cap[-1][1:]))
        path_pairs.append((backing,shoulder))
    for a,b in zip(cap,cap[1:]):path_pairs.extend(zip(a,b))
    for a,b in zip(runs,runs[1:]):path_pairs.extend(zip(a,b))

    rib_ids=[]
    for j,src in enumerate(rib_source()):
        rows=rib_sections(src)
        ribs=[]
        for lo,hi in zip(rows,rows[1:]):
            ribs.append(add(as_panel(*lo[:2],*hi[:2],lo[2],hi[2]),'rib',label=[j,len(ribs)]))
        path_pairs.extend(zip(ribs,ribs[1:]))
        rib_ids.append(ribs)
    assert len(rib_ids)==34

    endids=[]
    # Two aft end plates and the lower transverse returns in the source.
    for sign,join_id in ((1,15616),(-1,15633)):
        # The closing rib follows the inner taper throughout the visible upper half.
        ys=(SHELF,LEVELS[0],LEVELS[1],WALL_FOLD,LEVELS[2],RIB_TOP)
        inside=(2.9895,2.9895,2.9895,2.9895,3.03375,3.078)
        outside=(3.372,3.372,3.322,3.322,3.322,3.363)
        z=np.asarray([7.848,7.869])
        xx=lambda x:np.column_stack((np.full(2,sign*x),z))
        r=[]
        for i in range(len(ys)-1):
            r.append(add(as_panel(xx(inside[i]),xx(outside[i]),xx(inside[i+1]),xx(outside[i+1]),ys[i],ys[i+1]),'end_rib',label=[sign,i]))
        path_pairs.extend(zip(r,r[1:]))
        inside_tail=np.array([[2.892,7.7985],[3.5685,7.7985]])*[sign,1]
        outside_tail=np.array([[2.892,7.848],[3.573,7.848]])*[sign,1]
        tail=add(as_panel(inside_tail,outside_tail,inside_tail,outside_tail,15.2255,LEVELS[0]),'return',label=sign)
        v,f=ng.mesh(base_parts[join_id])
        a=v[v[:,1]<15.3][:,[0,2]]
        adjacent=sorted(a,key=lambda a:abs(a[0]))[:2]
        adjacent=sorted(adjacent,key=lambda a:a[1])
        # Preserve the complete boundary face of the next original curved segment.
        aa=np.array([inside_tail[1],adjacent[0]])
        bb=np.array([outside_tail[1],adjacent[1]])
        curve=add(as_panel(aa,bb,aa,bb,15.2255,[LEVELS[0],16.3755]),'curve_join',label=sign,limit=.0015)
        path_pairs.append((tail,curve))
        endids.append((sign,r,tail,curve,join_id))
    return specs,path_pairs,cap,runs,rib_ids,endids

def update_payload(payload,specs,removed,replacement_groups):
    eol=b'\r\n' if b'\r\n' in payload[:2048] else b'\n'
    seen=[]
    matcher=re.compile(rb'(?m)^    <part(?=\s)[^>]+>.*?^    </part>(?:\r?\n)',re.S|re.M)
    def keep(match):
        first=match.group().splitlines()[0]
        i=int(re.search(rb'\binstanceId="(\d+)"',first)[1])
        if i in removed:
            seen.append(i);return b''
        return match.group()
    output=matcher.sub(keep,payload)
    assert set(seen)==removed and len(seen)==len(removed)
    def amend(match):
        original=match.group()
        hotkey=re.search(rb'\bhotkey="(\d+)"',original)[1].decode()
        q=re.search(rb'\bids="([^"]*)"',original)
        if hotkey not in replacement_groups:return original
        arr=[v for v in q[1].decode().split(',') if v and int(v) not in removed]
        arr.extend(str(i) for i in replacement_groups[hotkey])
        return original[:q.start(1)]+','.join(arr).encode()+original[q.end(1):]
    output=re.sub(rb'<group(?=\s)[^>]+?/>',amend,output)
    anchor=b'    <partGroups>'
    assert output.count(anchor)==1
    chunks=[]
    for d in specs.values():
        e=deepcopy(d['element'])
        ET.indent(e,space='  ',level=2)
        chunks.append(b'    '+ET.tostring(e,encoding='utf-8').replace(b'\n',eol))
    return output.replace(anchor,eol.join(chunks)+eol+anchor,1)

def build():
    assert sha256(OBJ.read_bytes()).hexdigest()==REFERENCE_OBJ
    assert sha256(BASE.read_bytes()).hexdigest()==REFERENCE_V20
    live=LIVE.read_bytes()
    assert sha256(live).hexdigest()==REFERENCE_LIVE
    _,s,old,g=read_parts(BASE)
    _,_,live_parts,live_groups=read_parts(LIVE)
    assert s is not None and set(live_parts).issubset(old) and live_groups==g
    assert all(signature(p)==signature(old[i]) for i,p in live_parts.items())
    (HERE/'input-game.na').write_bytes(live)
    specs,pairs,cap,runs,ribs,ends=plan_builder(old)
    removed={*IDS,15617}
    assert all(all(gr.get('primary') not in map(str,removed) for gr in s.findall('./partGroups/group')) for i in removed)
    add_to_groups={k:list(specs) for k in ('4','9')}
    payload=update_payload(BASE.read_bytes(),specs,removed,add_to_groups)
    CANDIDATE.write_bytes(payload)
    _,after_ship,after,after_groups=read_parts(CANDIDATE)
    assert set(after)==(set(old)-removed)|set(specs)
    assert all(signature(p)==signature(after[i]) for i,p in old.items() if i not in removed)
    assert dict(after_ship.attrib)==dict(s.attrib)
    assert all(after_groups[k]==(before-removed)|set(add_to_groups.get(k,())) for k,before in g.items())
    from validation import verify
    report=verify(after,specs,pairs,cap,runs,ribs,ends)
    report.update(count_from=len(old),count_to=len(after),removed=sorted(removed),installed={i:(d['kind'],d['label']) for i,d in specs.items()},
                  new_count=len(specs),sha256=sha256(payload).hexdigest(),live_sha256=REFERENCE_LIVE)
    (HERE/'verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    OUT.write_bytes(payload)
    assert sha256(OUT.read_bytes()).hexdigest()==report['sha256']
    print(json.dumps({k:v for k,v in report.items() if k!='installed'},indent=2))

if __name__=='__main__':
    # validation imports this module under its stable name.
    build()




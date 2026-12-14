from pathlib import Path
import collections, json, sys, xml.etree.ElementTree as ET
import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import Polygon

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'tools'))
import native_geometry as ng

def top_quad(p):
    v,_=ng.mesh(p)
    top=v[v[:,1]>v[:,1].max()-0.0001]
    assert len(top)==4,(p.get('instanceId'),top)
    c=top[:,[0,2]].mean(0)
    order=np.argsort(np.arctan2(top[:,2]-c[1],top[:,0]-c[0]))
    top=top[order]
    lengths=np.linalg.norm(np.roll(top,-1,axis=0)-top,axis=1)
    short=0 if lengths[0]+lengths[2]<lengths[1]+lengths[3] else 1
    end_ids=[[short,(short+1)%4],[(short+2)%4,(short+3)%4]]
    ends=np.array([top[ids].mean(0) for ids in end_ids])
    return dict(pid=int(p.get('instanceId')),top=top.tolist(),end_ids=end_ids,ends=ends.tolist(),
        height=float(ng.mesh(p)[0][:,1].max()),ybase=float(v[:,1].min()))

def study(color='FF0000'):
    root=ET.parse(HERE/'input/original.na')
    ps=[p for p in root.findall('./ship/part') if p.find('color') is not None and p.find('color').get('hex')==color]
    if color=='FFFF00': ps=[p for p in ps if int(p.get('instanceId'))<3827]
    items=[top_quad(p) for p in ps]
    points=np.array([e for item in items for e in item['ends']])
    tree=cKDTree(points)
    nearest=[]
    for i,p in enumerate(points):
        dd,ii=tree.query(p,k=min(8,len(points)))
        opts=[(d,int(j)) for d,j in zip(dd,ii) if j//2!=i//2]
        nearest.append(opts[0])
    connections=[]
    for i,(d,j) in enumerate(nearest):
        if d<0.02 and i<j:
            connections.append((i,j,float(d)))
    adjacency=collections.defaultdict(list)
    for i,j,d in connections:
        adjacency[i].append(j);adjacency[j].append(i)
    branches={i:js for i,js in adjacency.items() if len(js)>1}
    assert not branches,branches
    visited=set();chains=[]
    for k in range(len(items)):
        if k in visited: continue
        comp={k};queue=[k]
        while queue:
            cur=queue.pop()
            for e in (2*cur,2*cur+1):
                for nei in adjacency[e]:
                    if nei//2 not in comp: comp.add(nei//2);queue.append(nei//2)
        open_ends=[e for idx in comp for e in (2*idx,2*idx+1) if not adjacency[e]]
        start=open_ends[0] if open_ends else 2*k
        assert len(open_ends) in (0,2),(comp,open_ends)
        path=[]; poly=[];entry=start
        while entry//2 not in visited:
            idx=entry//2; end=entry^1;visited.add(idx)
            path.append([idx,entry%2,end%2]);poly.append(points[entry][[0,2]])
            nxt=adjacency[end]
            if not nxt:
                poly.append(points[end][[0,2]]);break
            entry=nxt[0]
        poly=np.array(poly)
        nxt=np.roll(poly,-1,axis=0)
        area=(poly[:,0]*nxt[:,1]-poly[:,1]*nxt[:,0]).sum()/2
        ch=dict(index=len(chains),ids=[items[i]['pid'] for i,_,_ in path],path=path,
            closed=not open_ends,open_endpoint_indices=open_ends,
            outline=poly.tolist(),signed_area=float(area),bbox=[poly.min(0).tolist(),poly.max(0).tolist()],
            ytop=float(np.mean([items[i]['height'] for i,_,_ in path])))
        chains.append(ch)
    report=dict(items=items,chains=chains,connections=connections,
        maximum_join_distance=max((c[2] for c in connections),default=0),
        nearest_distances=sorted([[round(d,7),items[i//2]['pid'],i%2,items[j//2]['pid']] for i,(d,j) in enumerate(nearest)],reverse=True))
    return report

if __name__=='__main__':
    for color in ('FF0000','FFFF00'):
        r=study(color)
        (HERE/f'topology_{color}.json').write_text(json.dumps(r,indent=2),'utf-8')
        print('COLOR',color,'JOIN_MAX',r['maximum_join_distance'])
        for ch in r['chains']:
            print('CHAIN',ch['index'],'count',len(ch['ids']),'closed',ch['closed'],'area',round(ch['signed_area'],3),
                'ytop',round(ch['ytop'],4),'bounds',np.round(ch['bbox'],4).tolist(),'ids',ch['ids'])
        print('OPEN',r['nearest_distances'][:40])

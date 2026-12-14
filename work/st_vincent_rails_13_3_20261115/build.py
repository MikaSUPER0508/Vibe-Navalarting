from pathlib import Path
import collections,copy,hashlib,json,math,sys,xml.etree.ElementTree as ET
import numpy as np
from shapely.geometry import Polygon,LineString
from shapely.ops import substring

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'tools'))
import native_geometry as ng
import audit_na
from routes import load,POST_HEIGHT,POST_RADIUS,WIRE_RADIUS,INSET,LOWER,UPPER
from geometry import HeightIndex,Obstacles,complement,simplify3

NAME='HMS St Vincent V13.3 - Two-Line Railings.na'

def merge_segments(segments):
    runs=[]
    for a,b in segments:
        a=np.array(a);b=np.array(b)
        if np.linalg.norm(b-a)<.001:continue
        if runs and np.linalg.norm(runs[-1][-1]-a)<.0002:runs[-1].append(b)
        else:runs.append([a,b])
    if len(runs)>1 and np.linalg.norm(runs[-1][-1]-runs[0][0])<.0002:
        runs=[runs[-1][:-1]+runs[0]]+runs[1:-1]
    return runs

def main():
    model,items,byid,floors,meshes=load()
    root=copy.deepcopy(model.tree);ship=root.find('ship')
    routes=json.loads((HERE/'route_study.json').read_text('utf-8'))
    existing_ids={p['pid'] for p in routes['main_posts']}
    obstacles=Obstacles(meshes,skip=existing_ids)
    main_tris=[(r['pid'],t) for r in floors if 'Deck and edging' in r['groups'] for t in r['triangles']]
    heights=HeightIndex(main_tris)
    route_rows=[];blocked_rows=[]
    outer=Polygon(routes['main_deck_outline'])
    inset=outer.buffer(-INSET,join_style=2)
    if inset.geom_type!='Polygon':inset=max(inset.geoms,key=lambda p:p.area)
    guide=inset.exterior;perimeter=guide.length
    extended=LineString(list(guide.coords)+list(guide.coords)[1:])
    curve_bends=[]
    def follow_corners(a,b):
        from shapely.geometry import Point
        sa=guide.project(Point(a[[0,2]]));sb=guide.project(Point(b[[0,2]]))
        forward=(sb-sa)%perimeter;backward=perimeter-forward
        if forward<=backward:xzs=np.array(substring(extended,sa,sa+forward).coords)
        else:xzs=np.array(substring(extended,sb,sb+backward).coords)[::-1]
        d=b[[0,2]]-a[[0,2]];dd=d@d
        t=np.clip((xzs-a[[0,2]])@d/max(dd,1e-20),0,1)
        deviations=np.linalg.norm(xzs-a[[0,2]]-t[:,None]*d,axis=1)
        # The three-meter original post spacing already follows gentle hull
        # curves. Add bends only at a truly sharp corner, not each deck-strip seam.
        if max(deviations,default=0)<.45:return [a,b]
        flat=np.column_stack((xzs[:,0],np.zeros(len(xzs)),xzs[:,1]))
        xzs=simplify3(flat,.04)[:,[0,2]]
        points=[a]
        for xz in xzs[1:-1]:
            if min(np.linalg.norm(xz-a[[0,2]]),np.linalg.norm(xz-b[[0,2]]))<.25:continue
            guess=a[1]+float(np.clip((xz-a[[0,2]])@d/max(dd,1e-20),0,1))*(b[1]-a[1])
            hit=heights.at(xz,near=guess,tolerance=.4)
            if hit is None:raise ValueError(('Unsupported corner',xz))
            p=np.array([xz[0],hit[0],xz[1]])
            if np.linalg.norm(points[-1]-p)<.05:continue
            points.append(p);curve_bends.append(p.tolist())
        return points+[b]
    segs=[]
    for span in routes['main_spans']:
        a,b=np.array(span['a']),np.array(span['b'])
        if span['length']>3.4:
            blocked_rows.append(dict(kind='existing_main_opening',post_a=span['post_a'],post_b=span['post_b'],a=a.tolist(),b=b.tolist()))
            continue
        points=follow_corners(a,b)
        for aa,bb in zip(points[:-1],points[1:]):
            intervals=obstacles.intervals(aa,bb,xz_radius=.03)
            for lo,hi in complement(intervals):
                if np.linalg.norm((bb-aa)*(hi-lo))<.20:continue
                segs.append((aa+(bb-aa)*lo,aa+(bb-aa)*hi))
            if intervals:blocked_rows.append(dict(kind='main_obstacle',a=aa.tolist(),b=bb.tolist(),intervals=intervals))
    for ri,run in enumerate(merge_segments(segs)):
        if sum(np.linalg.norm(b-a) for a,b in zip(run[:-1],run[1:]))<.60:continue
        route_rows.append(dict(name=f'main_{ri}',category='main',points=simplify3(run,.008).tolist()))
    # Native 0 cylinders preserve editing and keep each wire as one simple rod.
    next_id=max(model.parts)+1;added=[];mapping=[];new_posts=[]
    old_post_centers=np.array([[p['xz'][0],p['foot']+.025,p['xz'][1]] for p in routes['main_posts']])
    def add_rod(a,b,radius,kind,route,level=None,station=None):
        nonlocal next_id
        p=ng.make_round_hull(next_id,a,radius,b,radius,color='5E6161',gloss=20,armor=5,physics=False)
        added.append(p)
        mapping.append(dict(pid=next_id,kind=kind,route=route,level=level,a=np.array(a).tolist(),b=np.array(b).tolist(),radius=radius,station=station))
        next_id+=1
    for route in route_rows:
        points=np.array(route['points'])
        original_points=points.copy()
        # Split exceptionally long straight wires at supported stations.
        wire_nodes=[points[0]]
        for a,b in zip(points[:-1],points[1:]):
            length=np.linalg.norm(b-a)
            for j in range(1,max(1,int(math.ceil(length/12)))+1):
                wire_nodes.append(a+(b-a)*j/max(1,int(math.ceil(length/12))))
        points=np.array(wire_nodes);route['wire_nodes']=points.tolist()
        for a,b in zip(points[:-1],points[1:]):
            if np.linalg.norm(b-a)<.02:continue
            for label,h in (('lower',LOWER),('upper',UPPER)):
                add_rod(a+[0,h,0],b+[0,h,0],WIRE_RADIUS,'wire',route['name'],label)
        stations=[]
        # The user limited this task to the ship's outer edge. Reuse its existing
        # stanchions; only clipped endpoints need an additional post.
        for p in original_points:
            if len(old_post_centers) and np.linalg.norm(old_post_centers-p,axis=1).min()<.035:continue
            stations.append(p)
        for p in stations:
            if any(np.linalg.norm(p-q)<.05 for q in new_posts):continue
            hit=heights.at(p[[0,2]],near=p[1],tolerance=.06)
            if hit is None:raise ValueError(('Unsupported post',route['name'],p))
            floor_y,parent=hit
            station=np.array([p[0],floor_y,p[2]])
            # Check the full 24-point foot radius, rather than the center only.
            for ang in np.linspace(0,2*np.pi,24,endpoint=False):
                xz=station[[0,2]]+POST_RADIUS*np.array([np.cos(ang),np.sin(ang)])
                if heights.at(xz,near=floor_y,tolerance=.06) is None:raise ValueError(('Foot overhang',route['name'],p))
            a=station+[0,-.025,0];b=station+[0,POST_HEIGHT-.025,0]
            add_rod(a,b,POST_RADIUS,'post',route['name'],station=dict(deck_y=floor_y,deck_part=parent))
            new_posts.append(station)
    for p in added:ship.append(p)
    deck_group=next(g for g in ship.findall('./partGroups/group') if g.get('name')=='Deck and edging')
    ids=[str(m['pid']) for m in mapping]
    if ids:deck_group.set('ids',deck_group.get('ids').rstrip(',')+','+','.join(ids))
    ET.indent(root,space='  ');candidate=HERE/NAME
    ET.ElementTree(root).write(candidate,encoding='utf-8',xml_declaration=True)
    report=dict(source=str((HERE/'input/original.na').resolve()),source_sha256=model.report['sha256'],candidate=str(candidate),
        sha256=hashlib.sha256(candidate.read_bytes()).hexdigest(),input_parts=len(model.parts),final_parts=len(model.parts)+len(added),
        scope='Hull outer edge only; upper structures receive no additions',
        added_parts=len(added),added_wires=sum(m['kind']=='wire' for m in mapping),added_posts=sum(m['kind']=='post' for m in mapping),
        existing_main_posts_available=len(existing_ids),parameters=dict(post_height=POST_HEIGHT,post_radius=POST_RADIUS,wire_radius=WIRE_RADIUS,
            lower_height=LOWER,upper_height=UPPER,horizontal_levels=2,original_post_spacing_about=3,inset=INSET),
        routes=route_rows,parts=mapping,blocked=blocked_rows,original_parts_modified=[],original_parts_removed=[],
        tight_hull_corner_guide_nodes=curve_bends,
        preview_unsupported_parts=len(model.parts)-len(meshes),obstacle_scope='Conservative 0/701 native geometry; other original native/mod parts preserved but not decoded',
        game_runtime_test=False)
    (HERE/'build_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('routes','parts','blocked','tight_hull_corner_guide_nodes')},ensure_ascii=False,indent=2))
    print('CORNER GUIDE NODES',len(curve_bends))
    print('ROUTES',[(r['name'],len(r['wire_nodes']),round(sum(np.linalg.norm(np.array(b)-a) for a,b in zip(r['wire_nodes'][:-1],r['wire_nodes'][1:])),2)) for r in route_rows])

if __name__=='__main__':main()

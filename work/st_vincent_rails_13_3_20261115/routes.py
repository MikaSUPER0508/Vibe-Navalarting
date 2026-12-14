from pathlib import Path
import collections,json,math,sys,xml.etree.ElementTree as ET
import numpy as np
from shapely.geometry import Polygon,Point,LineString,MultiLineString
from shapely.ops import unary_union
from shapely.strtree import STRtree
from PIL import Image,ImageDraw,ImageFont

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'tools'))
import native_geometry as ng
import audit_na

POST_HEIGHT=1.1
POST_RADIUS=.0175
WIRE_RADIUS=.009
INSET=.18
LOWER=.20
UPPER=1.05

def polygons(geom):
    if geom.geom_type=='Polygon':return [geom]
    return [p for p in getattr(geom,'geoms',[]) if p.geom_type=='Polygon']

def load():
    model=audit_na.load_model(HERE/'input/original.na')
    items=json.loads((HERE/'parts.json').read_text('utf-8'))
    byid={r['pid']:r for r in items}
    floors=json.loads((HERE/'floor_candidates.json').read_text('utf-8'))
    mesh={pid:ng.mesh(p) for pid,p in model.parts.items() if p.get('id') in ('0','701')}
    return model,items,byid,floors,mesh

def prepare():
    model,items,byid,floors,meshes=load()
    posts=[]
    for pid,p in model.parts.items():
        if p.get('id')!='0':continue
        d=p.find('data')
        if d is None:continue
        if all(abs(float(d.get(k,'-1'))-val)<1e-6 for k,val in (('length',1.1),('height',.035),('frontWidth',.035),('backWidth',.035))):
            v,f=meshes[pid];lo,hi=v.min(0),v.max(0)
            posts.append(dict(pid=pid,xz=((lo+hi)/2)[[0,2]].tolist(),foot=float(lo[1]),top=float(hi[1])))
    deck_tris=[]
    main_polys=[]
    for r in floors:
        if 'Deck and edging' in r['groups']:
            for t in np.array(r['triangles']):
                if Polygon(t[:,[0,2]]).area>1e-8:main_polys.append(Polygon(t[:,[0,2]]));deck_tris.append((r['pid'],t))
    raw_main=unary_union(main_polys)
    main=raw_main.buffer(.001).buffer(-.001)
    major=max(polygons(main),key=lambda p:p.area)
    ring=major.exterior
    for p in posts:p['s']=ring.project(Point(p['xz']))
    posts.sort(key=lambda p:p['s'])
    main_spans=[]
    for i,a in enumerate(posts):
        b=posts[(i+1)%len(posts)]
        pa=np.array([a['xz'][0],a['foot']+.025,a['xz'][1]])
        pb=np.array([b['xz'][0],b['foot']+.025,b['xz'][1]])
        dist=float(np.linalg.norm(pb-pa))
        main_spans.append(dict(a=pa.tolist(),b=pb.tolist(),post_a=a['pid'],post_b=b['pid'],length=dist))
    # Explicit gray platform caps are walkable deck surfaces. Exclude funnel lips,
    # vertical wall tops, roof fittings and machinery from this selection.
    caps=[r for r in floors if 'Superstructure' in r['groups'] and r['color'].get('hex')=='68747D'
        and r['bounds'][1][1]>=7.9 and r['bounds'][1][1]<=22.5 and r['bounds'][1][1]-r['bounds'][0][1]<.3]
    levels=[]
    for r in sorted(caps,key=lambda r:r['bounds'][1][1]):
        y=float(r['bounds'][1][1])
        match=next((lev for lev in levels if abs(lev['y']-y)<.04),None)
        if match is None:match=dict(y=y,parts=[],triangles=[]);levels.append(match)
        match['parts'].append(r['pid']);match['triangles'].extend(r['triangles'])
    levelrows=[]
    alltri=[]
    # Height queries include all adjacent upward faces, including undecorated
    # gray bodies, so a material or a small deck step does not become a barrier.
    for r in floors:
        if 'Superstructure' in r['groups'] and r['color'].get('hex') not in ('FF0000','FFFF00','006F00'):
            for t in np.array(r['triangles']):
                if Polygon(t[:,[0,2]]).area>.005:alltri.append((r['pid'],t))
    for li,lev in enumerate(levels):
        raw=unary_union([Polygon(np.array(t)[:,[0,2]]) for t in lev['triangles']])
        shape=raw.buffer(.001).buffer(-.001)
        for ci,poly in enumerate(polygons(shape)):
            if poly.area<.5:continue
            guide=poly.buffer(-INSET,join_style=2)
            for gi,g in enumerate(polygons(guide)):
                if g.area<.1:continue
                coords=np.array(g.exterior.simplify(.015,preserve_topology=True).coords)
                levelrows.append(dict(name=f'level_{li}_component_{ci}_{gi}',y=lev['y'],area=poly.area,
                    parent_ids=lev['parts'],outline=np.array(poly.exterior.coords).tolist(),guide=coords.tolist()))
    report=dict(main_posts=posts,main_spans=main_spans,
        main_deck_outline=np.array(major.exterior.coords).tolist(),
        main_deck_raw_components=len(polygons(raw_main)),routing_gap_closure_m=.001,
        levels=levelrows,gray_platform_cap_ids=[r['pid'] for r in caps],
        parameters=dict(height=POST_HEIGHT,post_radius=POST_RADIUS,wire_radius=WIRE_RADIUS,inset=INSET,lower=LOWER,upper=UPPER),
        source_sha256=model.report['sha256'])
    (HERE/'route_study.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8')
    print('MAIN posts',len(posts),'span range',min(s['length'] for s in main_spans),max(s['length'] for s in main_spans))
    print('MAIN long spans',[(s['post_a'],s['post_b'],round(s['length'],3)) for s in main_spans if s['length']>3.4])
    for r in levelrows:print('LEVEL',r['name'],'y',round(r['y'],4),'area',round(r['area'],2),'guide nodes',len(r['guide']))
    # An overhead route map is a computational geometry diagnostic, not a game view.
    im=Image.new('RGB',(1500,2100),(245,246,247));draw=ImageDraw.Draw(im)
    def project(p):return (int(750+p[0]*33),int(1050+p[1]*6.5))
    draw.line([project(q) for q in report['main_deck_outline']],fill=(100,110,120),width=2)
    for p in posts:
        x,z=project(p['xz']);draw.ellipse((x-2,z-2,x+2,z+2),fill=(40,80,170))
    for i,r in enumerate(levelrows):
        color=[(210,55,35),(35,150,65),(155,70,180),(220,140,25)][i%4]
        draw.line([project(q) for q in r['outline']],fill=color,width=2)
        c=np.mean(r['guide'],axis=0);draw.text(project(c),r['name']+' y='+str(round(r['y'],2)),fill=color)
    im.save(HERE/'route_map.png')

if __name__=='__main__':prepare()

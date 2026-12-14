from collections import Counter
from copy import deepcopy
from pathlib import Path
import argparse
import hashlib
import json
import math
import sys
import xml.etree.ElementTree as ET
import numpy as np
from shapely.geometry import MultiPoint, Polygon
from shapely.ops import unary_union
from PIL import Image, ImageDraw
from inspect_mount import HERE, WORK, parts, xyz
from native_geometry import mesh, rotation
from sections import components


BASE = HERE.parent/'input_V23.na'
NEW = (65000,65001)
CRANE_ID = '1475'
OLD_GEOMETRY = {9601,9602,9605,9606,9607,9608, *range(9612,9622), *range(9624,9634),
                *range(9698,9705), *range(9706,9713), 9756,9757,9758,9760,9761}
OLD_CRANE_RAILS = {9622,9623,9634,9635,9705,9713,9759,9762}
JIB_RESTS = (9820,9821,9822,9823,9824,9825)
OLD = OLD_GEOMETRY | OLD_CRANE_RAILS
SOURCE = WORK/'schlieffen_v17_upper/reference.npz'
STOCK_PATHS = [HERE/'stock.npz', HERE.parent/'funnels/stock.npz', HERE.parent/'upper/stock.npz',
               WORK/'schlieffen_v17_upper/stock.npz', WORK/'工作07_5000/funnels/stock.npz',
               WORK/'alaska_cgn42_rails/stock.npz', WORK/'alaska_v38/stock.npz']
STOCK = {}
for source in STOCK_PATHS:
    lib=np.load(source)
    for key in lib:
        if key not in STOCK:
            STOCK[key]=lib[key]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def vec_set(p, name, values):
    for key, val in zip('xyz', values):
        p.find(name).set(key, format(float(val),'.9g'))


def world(p):
    geom=mesh(p)
    if geom is not None:return geom[0][geom[1]]
    pid=p.get('id')
    if pid in STOCK:
        return (STOCK[pid]*xyz(p,'scale'))@rotation(p.find('rotation')).T+xyz(p,'position')
    return None


def frame():
    src=np.load(SOURCE)
    groups=components(src[next(k for k in src.files if k.endswith('__26'))])
    bottom=np.unique(groups[61].reshape(-1,3).round(5),axis=0)
    root=bottom[np.isclose(bottom[:,1],bottom[:,1].min())].mean(0)
    arm=np.unique(groups[8].reshape(-1,3).round(5),axis=0)
    tip=arm[arm[:,2]>arm[:,2].max()-.3].mean(0)
    # The source midback has one separate main arm and a symmetric duplicate.
    mirrored=[]
    reflected=groups[8]*[-1,1,1]
    for j,q in enumerate(groups):
        if len(q)==len(reflected) and np.max(abs(q.min((0,1))-reflected.min((0,1))))<.02:
            mirrored.append(j)
    assert len(mirrored)==1
    return root, tip, mirrored[0]


def select_transform(reference, template):
    root,tip,_=frame()
    stock=STOCK[CRANE_ID]
    v=np.unique(stock.reshape(-1,3),axis=0)
    foot=v[abs(v[:,1]-v[:,1].min())<.001].mean(0)
    deck_y=max(mesh(reference[i])[0][:,1].max() for i in (1073,1074,1083,1084) if i in reference)
    anchor=np.array([root[0],deck_y,root[2]])
    src_to_tip=tip-anchor
    stock_points=stock.reshape(-1,3)
    stock_to_tip=stock_points[jib_tip_mask(stock_points)].mean(0)-foot
    p=deepcopy(template)
    p.set('id',CRANE_ID)
    # The narrower stock jib fits inside the original pair of cradles and its
    # plate seats on the original ship deck. The hook tips clear the centreline.
    # Longitudinal and vertical scales follow the measured source endpoints.
    foot_width_scale=1.45
    scaled_x=stock_to_tip[0]*foot_width_scale
    scaled_z=math.copysign(math.sqrt(np.dot(src_to_tip[[0,2]],src_to_tip[[0,2]])-scaled_x**2), stock_to_tip[2])
    reach=scaled_z/stock_to_tip[2]
    height=src_to_tip[1]/stock_to_tip[1]
    yaw=math.degrees(math.atan2(src_to_tip[0],src_to_tip[2])-math.atan2(scaled_x,scaled_z))
    yaw=(yaw+180)%360-180
    vec_set(p,'scale',(foot_width_scale,height,reach))
    vec_set(p,'rotation',(0,yaw,0))
    pivot=anchor-rotation(p.find('rotation'))@(xyz(p,'scale')*foot)
    vec_set(p,'position',pivot)
    return p


def jib_tip_mask(vertices):
    z=vertices[:,2]
    return z>z.max()-.016*np.ptp(z)


def members(group):
    return list(map(int,group.get('ids').split(',')))


def write(input_path, output_path):
    tree=ET.parse(input_path)
    ship=tree.find('ship')
    current={int(p.get('instanceId')):p for p in ship.findall('part')}
    assert not (set(NEW)&set(current))
    assert OLD<=set(current)
    for i in OLD_GEOMETRY:assert current[i].get('id')=='701'
    for i in OLD_CRANE_RAILS:assert current[i].get('id') in ('1299','1293')
    group=ship.find('partGroups')
    target=next(g for g in group.findall('group') if g.get('hotkey')=='0')
    assert OLD<=set(members(target))
    sample=select_transform(current,current[9634])
    sample.find('color').set('hex','6B777B')
    for i in OLD:ship.remove(current[i])
    for i,side in zip(NEW,(1,-1)):
        p=deepcopy(sample)
        p.set('instanceId',str(i))
        if side<0:
            vec_set(p,'scale',xyz(p,'scale')*[-1,1,1])
            vec_set(p,'rotation',xyz(p,'rotation')*[1,-1,1])
            vec_set(p,'position',xyz(p,'position')*[-1,1,1])
        ship.insert(list(ship).index(group),p)
    for g in group.findall('group'):
        kept=[i for i in members(g) if i not in OLD]
        if g is target:
            kept.extend(NEW)
            if int(g.get('primary')) in OLD:
                g.set('primary',str(NEW[1]))
        assert int(g.get('primary')) in kept
        g.set('ids',','.join(map(str,kept)))
    ET.indent(tree,space='  ')
    tree.write(output_path,encoding='utf-8')


def overlaps(a0, a1, b0, b1, tolerance=1e-8):
    return np.all(a1>=b0-tolerance,axis=-1)&np.all(b1>=a0-tolerance,axis=-1)


def edge_hits(a,b):
    # Segment-triangle test for row-matched, broad-phase filtered pairs.
    a1=np.roll(a,-1,axis=1)
    edges=a1-a
    e1=b[:,1]-b[:,0]
    e2=b[:,2]-b[:,0]
    h=np.cross(edges,e2[:,None])
    det=np.einsum('ij,ikj->ik',e1,h)
    safe=np.where(abs(det)>1e-10,det,1.)
    off=a-b[:,None,0,:]
    u=np.einsum('ikj,ikj->ik',off,h)/safe
    q=np.cross(off,e1[:,None])
    v=np.einsum('ikj,ikj->ik',edges,q)/safe
    t=np.einsum('ij,ikj->ik',e2,q)/safe
    hits=(abs(det)>1e-10)&(u>=-1e-8)&(v>=-1e-8)&(u+v<=1+1e-8)&(t>=-1e-7)&(t<=1+1e-7)
    return np.any(hits,axis=1)


def intersection_count(a,b):
    al,ah=a.min(1),a.max(1)
    bl,bh=b.min(1),b.max(1)
    take=np.flatnonzero(overlaps(al,ah,bl.min(0),bh.max(0)))
    if not len(take):return 0
    bi=np.flatnonzero(overlaps(bl,bh,al[take].min(0),ah[take].max(0)))
    count=0
    for j in range(0,len(bi),64):
        js=bi[j:j+64]
        ai,bj=np.where(overlaps(al[take,None],ah[take,None],bl[js],bh[js]))
        if not len(ai):continue
        at,bt=a[take[ai]],b[js[bj]]
        count+=np.count_nonzero(edge_hits(at,bt)|edge_hits(bt,at))
    return int(count)


def validate(input_path, output_path, compare_path):
    original=parts(input_path);edited=parts(output_path)
    context=parts(compare_path) if compare_path else edited
    context.update({i:edited[i] for i in NEW})
    assert set(original)-set(edited)==OLD
    assert set(edited)-set(original)==set(NEW)
    assert set(JIB_RESTS)<=edited.keys()
    def signature(p):
        return (p.tag,tuple(sorted(p.attrib.items())),(p.text or '').strip(),tuple(signature(q) for q in p))
    assert all(signature(original[i])==signature(edited[i]) for i in original.keys()&edited.keys())
    assert all(len(ids:=members(g))==len(set(ids)) and set(ids)<=edited.keys() and int(g.get('primary')) in ids for g in ET.parse(output_path).findall('ship/partGroups/group'))
    root,tip,mirror_component=frame()
    records={}
    scene={}
    missing={}
    for i,p in context.items():
        if i in OLD:continue
        pos=xyz(p,'position')
        t=world(p)
        if t is None:
            if abs(pos[0])<18 and 4<=pos[1]<23 and -25<=pos[2]<=12:
                missing[i]=[p.get('id'),pos.round(2).tolist()]
            continue
        bounds=[t.min((0,1)),t.max((0,1))]
        if overlaps(*bounds,np.array([-12,7.8,-17]),np.array([12,18.1,6])):scene[i]=t
    l=scene[NEW[0]]
    r=scene[NEW[1]]
    assert np.linalg.norm(l*[-1,1,1]-r,axis=2).max()<1e-6
    for i in NEW:
        p=edited[i]; t=scene[i]
        side=1 if i==NEW[0] else -1
        verts=np.unique(t.reshape(-1,3).round(7),axis=0)
        bottom=verts[abs(verts[:,1]-verts[:,1].min())<.001]
        disk=MultiPoint(bottom[:,[0,2]]).convex_hull
        supports=[]
        for j in (1073,1074,1083,1084):
            if j not in scene:continue
            q=scene[j]
            tops=q[np.max(abs(q[:,:,1]-bottom[:,1].min()),axis=1)<.0005]
            supports.extend(Polygon(a[:,[0,2]]) for a in tops)
        uncovered=disk.difference(unary_union(supports)).area
        assert uncovered<1e-5,(i,uncovered)
        collisions={}
        arm_end=jib_tip_mask(STOCK[CRANE_ID].reshape(-1,3))
        tip_world=t.reshape(-1,3)[arm_end].mean(0)
        for j,q in scene.items():
            if j==i or j in (1073,1074,1083,1084):continue
            if j in NEW and j<i:continue
            if not overlaps(t.min((0,1)),t.max((0,1)),q.min((0,1)),q.max((0,1))):continue
            n=intersection_count(t,q)
            if n:collisions[j]=[context[j].get('id'),n]
        records[i]={'part':int(CRANE_ID), 'position':xyz(p,'position').tolist(),'rotation':xyz(p,'rotation').tolist(),'scale':xyz(p,'scale').tolist(),
                    'bounds':[t.min((0,1)).round(5).tolist(),t.max((0,1)).round(5).tolist()],
                    'stock_triangles':len(t),'base_footprint_m2':float(disk.area),'base_uncovered_m2':uncovered,
                    'stock_jib_tip_world':tip_world.round(5).tolist(),'obj_jib_tip_world':(tip*[side,1,1]).round(5).tolist(),
                    'intersection_pairs':collisions}
    assert not missing,missing
    assert all(not record['intersection_pairs'] for record in records.values()),{i:record['intersection_pairs'] for i,record in records.items()}
    report=dict(input_sha256=sha(input_path),output_sha256=sha(output_path),context_sha256=sha(compare_path) if compare_path else None,
                input_parts=len(original),output_parts=len(edited),removed_ids=sorted(OLD),added_ids=NEW,source_port_arm_component=mirror_component,
                source_starboard_arm_component=8,source_mount_world=root.tolist(),stock_part=int(CRANE_ID),cranes=records,
                obj_sha256='35d78403b8a5f5937979eee6877ac2a10c99d017b4e9202c2ddc6428a4d4e46d',
                obj_path='E:/海军素材/模型/施里芬.zip :: 施里芬.obj',obj_scale=15,
                saved_cradles=list(JIB_RESTS),
                minimum_transverse_separation_m=float(l[:,:,0].min()-r[:,:,0].max()),
                group_primary=next(g for g in ET.parse(output_path).findall('ship/partGroups/group') if g.get('hotkey')=='0').get('primary'),
                missing_local_stock_triangles=missing,game_load_checked=False)
    return report,scene


def preview(report, scene):
    # Side projection along the centre line of the starboard jib plus plan of the pair.
    from localfit import loc
    from PIL import ImageFont
    W,H=1250,550
    im=Image.new('RGB',(W,H*2),'#f2f4f4')
    font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',20)
    panels=[('Starboard crane | side elevation',lambda v:loc(v)[...,[2,1]],(-4,21,7,20),0),
            ('Both stock cranes | plan',lambda v:v[...,[2,0]],(-18,6,-11,11),1)]
    draws=ImageDraw.Draw(im)
    for title,project,(xmin,xmax,ymin,ymax),index in panels:
        scale=min((W-48)/(xmax-xmin),(H-60)/(ymax-ymin))
        offset=(.5*(W-scale*(xmax-xmin)),index*H+.5*(H+scale*(ymax-ymin))+12)
        def plot(q,color,outline):
            uv=project(q)
            pts=np.dstack([offset[0]+(uv[:,:,0]-xmin)*scale,offset[1]-(uv[:,:,1]-ymin)*scale]).astype(int)
            for row in pts:draws.polygon([tuple(a) for a in row],fill=color,outline=outline)
        panel=Image.new('RGB',(W,H),'#f2f4f4'); draws=ImageDraw.Draw(panel)
        offset=(offset[0],offset[1]-index*H)
        for j,q in scene.items():
            if j in NEW:continue
            if index==0:
                q=q[(np.abs(loc(q)[:,:,0]).max(1)<3.0)&(q[:,:,0].min(1)>0)]
            if index==1:
                q=q[(q[:,:,1].max(1)>8.05)&(q[:,:,1].min(1)<18.5)]
            if not len(q):continue
            plot(q,'#e0e5e6',None)
        for j in NEW[:1] if index==0 else NEW:
            q=scene[j];u=loc(q)[:,:,0].mean(1) if index==0 else q[:,:,1].mean(1)
            q=q[np.argsort(u)]
            v1=q[:,1]-q[:,0];v2=q[:,2]-q[:,0]; n=np.cross(v1,v2)
            n/=np.maximum(1e-9,np.linalg.norm(n,axis=1)[:,None]); shades=.65+.35*abs(n[:,1] if index else n[:,0]);
            for tri,fac in zip(q,shades):
                plot(tri[None],tuple(int(c*fac) for c in (91,132,143)),None)
        draws.rectangle((0,0,W,35),fill='#f2f4f4');draws.text((14,4),title,font=font,fill='#1c373c')
        im.paste(panel,(0,index*H))
    im.save(HERE/'placement.png')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--input',type=Path,default=BASE)
    parser.add_argument('--output',type=Path,default=HERE/'branch.na')
    parser.add_argument('--context',type=Path,default=HERE.parent/'core_live_deck.na')
    parser.add_argument('--preview',action='store_true')
    args=parser.parse_args()
    write(args.input,args.output)
    report,scene=validate(args.input,args.output,args.context)
    report_path=HERE/('report.json' if args.output.name=='branch.na' else args.output.stem+'.json')
    report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print({i:(r['intersection_pairs'],r['bounds'],r['stock_jib_tip_world']) for i,r in report['cranes'].items()})
    print('Local unknown',report['missing_local_stock_triangles'])
    if args.preview:preview(report,scene)

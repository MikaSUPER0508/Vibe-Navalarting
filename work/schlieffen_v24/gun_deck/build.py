"""Expose the integral shell tops at the eight 150 mm casemates and trace the edges."""
from pathlib import Path
from copy import deepcopy
import argparse
import hashlib
import json
import sys
import xml.etree.ElementTree as ET

import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / 'live_V23_e57be156349b.na'
sys.path.insert(0, str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'))
from native_geometry import mesh, make_vertex_hull, F, volume

# These stops enclose the two forward and two after casemates on each side.
# Beyond these stops the deck opens into the separate amidships main deck.
FORE_LOWER = [1283, 1291, 1301, 1311, 1321, 1329, 1339, 1349]
FORE_UPPER = [1286, 1296, 1306, 1316, 1324, 1334, 1365]
OLD_FINISH = [1284,1285,1292,1293,1302,1303,1312,1313,1322,1323,
              1330,1331,1340,1341,1350,1351]
FRONT_TRIMS = [(None,None),(1294,1295),(1304,1305),(1314,1315),
               (None,None),(1332,1333),(1342,1343),(1352,1353)]
GAP = .0005   # Keep the exposed top of each separate steel edge above its support.
EDGE_WIDTH = .40

def parse(path):
    tr = ET.parse(path)
    s = tr.find('ship')
    return tr,s,{int(p.get('instanceId')):p for p in s.findall('part')}

def set_world(p, v):
    # Quantize shared world stations once, before deriving each part's pivot.
    rebuilt = make_vertex_hull(int(p.get('instanceId')),np.round(v,5),decimals=5)
    for k in ('position','scale','rotation','vertexData'):
        p.find(k).attrib.update(rebuilt.find(k).attrib)

def signature(p):
    return (dict(p.attrib),[(c.tag,dict(c.attrib)) for c in p])

def build(source, output, report_path=None):
    tree,ship,parts = parse(source)
    gr = {g.get('hotkey'):g for g in ship.findall('partGroups/group')}
    groups = {k:[int(i) for i in v.get('ids').split(',') if i] for k,v in gr.items()}
    old_num=len(parts)
    check_ids=[i for i,p in parts.items() if p.get('id')=='618']+[3,40,1417,1418,1957,1961,1963,1965]
    old_saved={i:signature(parts[i]) for i in check_ids}
    modified=[];removed=[];added=[];rims=[];checks=[];aft_source=[]
    def change(i,v):
        set_world(parts[i],v);modified.append(i)
    def remove(i):
        ship.remove(parts.pop(i));removed.append(i)
        for a in groups.values():
            if i in a:a.remove(i)
    def add(i, template, grouping, v):
        assert i not in parts,i
        p=deepcopy(parts[template]);p.set('instanceId',str(i));set_world(p,v)
        ship.insert(list(ship).index(ship.find('partGroups')),p)
        parts[i]=p;added.append(i);groups[grouping].append(i)
    def strip(pair,outer,width,side,group='5'):
        # Outer endpoints are ordered fore/aft. The lower trim face sits on
        # the actual hull. Width is allowed to taper at the casemate ends.
        def end(pt,wd):
            xo,y,z=pt;xs=sorted((side*xo,side*(xo-wd)))
            return [[x,yy,z] for yy in (y,y+GAP) for x in xs]
        verts=np.array(end(outer[0],width[0])+end(outer[1],width[1]))
        i=pair[side>0]
        if i in parts:change(i,verts)
        else:add(i,1353,group,verts)
        parts[i].set('ignorePhysics','true')
        rims.append(i)
        checks.append((i,verts.copy()))

    # Incorporate the full deck height into the structural shell itself.
    # The last two shell stations ease back into the fixed red section.
    for i in OLD_FINISH:remove(i)
    for i in FORE_LOWER:
        v=mesh(parts[i])[0]
        for k in (2,3,6,7):
            z=v[k,2]
            v[k,1]=float(np.interp(z,[77.11333333,82.46],[5.5,5.39]))
        change(i,v)
    # Separate the fore extremity of the upper run at the genuine deck
    # break. Its forward face is skewed after the bow branch, so the cut
    # is at an actual constant-z plane, not at equal edge parameters.
    v=mesh(parts[1365])[0]; zbreak=77.11333333
    rear,front=v[4:].copy(),v[:4].copy()
    split=rear+(front-rear)*((zbreak-rear[:,2])/(front[:,2]-rear[:,2]))[:,None]
    # The original stays at the forward chamfer to preserve all bow seams.
    middle=split+(front-split)*((82.46-split[:,2])/(front[:,2]-split[:,2]))[:,None]
    middle[:2,1]=5.39
    add(70000,1365,'1',np.r_[split,rear]);add(70001,1365,'1',np.r_[middle,split])
    change(1365,np.r_[front,middle]);checks.append((1365,np.r_[front,middle]))
    def base_end(i,front=True):
        return mesh(parts[i])[0][3 if front else 7].copy()
    for idx,lower in enumerate(FORE_LOWER):
        outer=[base_end(lower,k) for k in (True,False)]
        up=FORE_UPPER[min(idx,6)]
        if idx>=6:up=70000 if idx==6 else 70001
        vv=mesh(parts[up])[0]
        # At the lower deck there are two casemate openings with a very
        # short run across their closing transverse wall.
        widths=[min(EDGE_WIDTH,max(.00025,o[0]-q[0])) for o,q in zip(outer,vv[[1,5]])]
        if max(widths)<.001:
            for old in FRONT_TRIMS[idx]:
                if old is not None:remove(old)
            continue
        ids=FRONT_TRIMS[idx] if FRONT_TRIMS[idx][0] is not None else (70010+2*idx,70011+2*idx)
        for side in (-1,1):strip(ids,outer,widths,side)

    # The red transition is protected. The two existing red-shell top
    # quadrilaterals are already the surface on which the border is placed.
    red=mesh(parts[3])[0];outer=red[[3,7]]
    for i in list(groups['4'])+list(groups['3']):
        m=mesh(parts[i]);
        if m is None:continue
        a=m[0];
        if (abs(a[:,2].min()-82.46)<.0002 and abs(a[:,2].max()-87.06)<.0002
            and 5.38<=a[:,1].min() and a[:,1].max()<5.501):remove(i)
    ends={}
    for i in groups['5']:
        m=mesh(parts[i]);
        if m is None:continue
        a=m[0];
        if (abs(a[:,2].min()-82.46)<.0002 and abs(a[:,2].max()-87.06)<.0002
            and 5.38<=a[:,1].min() and a[:,1].max()<5.501):ends[a[:,0].mean()>0]=i
    ids=(ends.get(False,70028),ends.get(True,70029))
    for side in (-1,1):strip(ids,outer,[.00025,EDGE_WIDTH],side)

    # Collect the *final* outer and inner ledge lines of the aft platform.
    # Underlying rows are selected by their transformed vertices, which
    # also covers the aft OBJ reconstruction with its own instance IDs.
    lower=[];upper=[]
    for i in groups['1']:
        p=parts[i]; m=mesh(p)
        if m is None or p.get('id')!='701':continue
        a=m[0];lo,hi=a.min(0),a.max(0)
        if hi[2] <= -124 or lo[2] >= -80.009:continue
        for line,ycut,upper_face in [(lower,hi[1],True),(upper,lo[1],False)]:
            if abs(ycut-3.0775)>.024 or hi[1]-lo[1]<.12:continue
            qs=[]
            for face in [a[:4],a[4:]]:
                edge=face[np.argsort(face[:,1])[-2:] if upper_face else np.argsort(face[:,1])[:2]]
                qs.append(edge[np.argmax(edge[:,0])])
            if min(q[0] for q in qs)<3:continue
            if qs[0][2] <= qs[1][2]+.00001:continue
            line.append((qs[1],qs[0],i))
    def at(line,z):
        v=[]
        for a,b,i in line:
            if a[2]-.00002<=z<=b[2]+.00002:
                t=(z-a[2])/(b[2]-a[2]);v.append((a+t*(b-a),i))
        if not v:return None
        return max(v,key=lambda q:q[0][0])
    zs=sorted(set(round(float(q[2]),6) for seg in lower+upper for q in seg[:2]
                  if -123.26<=q[2]<=-80.009))
    # The last centimeter is hidden by the shoulder corner when two source
    # faces meet. Stop at the actual closure of the exposed strip.
    for j,(za,zb) in enumerate(zip(zs,zs[1:])):
        if zb-za <.01:continue
        lo=[at(lower,z) for z in (zb,za)];hi=[at(upper,z) for z in (zb,za)]
        if any(q is None for q in lo+hi):continue
        outer=np.array([q[0] for q in lo]);gap=np.array([q[0][0]-r[0][0] for q,r in zip(lo,hi)])
        if gap.max()<.0003:continue
        if gap.min()<.00025:
            k=int(np.argmin(gap));v=1-k;t=(.00025-gap[k])/(gap[v]-gap[k]);outer[k]+=t*(outer[v]-outer[k]);gap[k]=.00025
        width=np.clip(gap,.00025,EDGE_WIDTH)
        ids=(70100+2*j,70101+2*j)
        for side in (-1,1):strip(ids,outer,width,side)
        aft_source.append(dict(rims=ids,outer_hull=[q[1] for q in lo],z=outer[:,2].tolist(),width=width.tolist()))
    for k,g in gr.items():g.set('ids',','.join(map(str,groups[k])))
    ET.indent(tree,space='  ');tree.write(output,encoding='utf-8')
    _,_,saved=parse(output)
    for i,d in old_saved.items():assert signature(saved[i])==d,(i,'protected')
    assert all(i not in saved for i in removed)
    max_err=max(np.linalg.norm(mesh(saved[i])[0]-v,axis=1).max() for i,v in checks)
    assert max_err <= np.sqrt(3) * .000005 + 1e-9, max_err
    for i in set(added+modified)-set(removed):
        v,f=mesh(saved[i]);n=np.cross(v[1]-v[0],v[2]-v[0])+np.cross(v[1]-v[2],v[3]-v[2]);assert n[2]>0 and v[:4,2].mean()>v[4:,2].mean() and volume(v,f)>0,i
    for k,g in gr.items():assert set(groups[k])<=saved.keys() and int(g.get('primary')) in groups[k]
    assert not any(abs(float(saved[i].find('position').get('z'))-54.6)<19 and mesh(saved[i]) and abs(mesh(saved[i])[0][:,1].max()-5.5)<1e-5 and mesh(saved[i])[0][:,2].min()>49.92 for i in groups['4'])
    summary=dict(input_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),output_sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
                 before=old_num,after=len(saved),removed=removed,added=added,modified=sorted(set(modified)),rim_ids=rims,
                 aft_rim_segments=aft_source,fore_footprint_z=[49.93,87.06],
                 preserved_originals=check_ids,trim_height_above_structural_shell=GAP, geometry_roundtrip_max_m=float(max_err))
    if report_path:report_path.write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    return summary

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('source',nargs='?',type=Path,default=BASE)
    ap.add_argument('output',nargs='?',type=Path,default=HERE/'branch.na');ap.add_argument('--report',type=Path,default=HERE/'verification.json')
    args=ap.parse_args();report=build(args.source,args.output,args.report)
    print(report['before'],report['after'],len(report['rim_ids']),report['geometry_roundtrip_max_m'])

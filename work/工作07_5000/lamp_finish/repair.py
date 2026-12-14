from pathlib import Path
import copy
import json
import os
import sys
import xml.etree.ElementTree as ET

import numpy as np
from shapely.geometry import LineString, MultiPoint
from shapely.ops import unary_union

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent))
from supervisor_check import parts, tr, polys, sha
from native_geometry import make_vertex_hull, mesh, volume, F
from orientation import orient

base = Path('outputs/Schlieffen_V23_4410.na')
assert sha(base) == '1d8c4fd4b0521f931ede6d511db13d7be537918d7ee670d9d169dba83be5a7ac'
specs = [
    ('forward_port', 43155, -1, 4.125, 16.2405, range(9939,9947)),
    ('forward_starboard', 43164, 1, 4.125, 16.2405, range(9947,9955)),
    ('aft_port', 43319, -1, 4.155, -13.3155, range(10017,10025)),
    ('aft_starboard', 43328, 1, 4.155, -13.3155, range(10025,10032)),
]
elevation = 18.334
run = .185
radius = 1.78
wall_thick = .08
inner_radius = 1.75

def write_geometry(part, vertices):
    instance = int(part.get('instanceId'))
    p = make_vertex_hull(instance, vertices[orient(vertices)], decimals=7)
    for tag in ('position','rotation','scale','vertexData'):
        part.find(tag).attrib = p.find(tag).attrib.copy()

def prism(poly, lo, hi):
    pts = np.asarray(poly)
    def layer(y):
        return np.column_stack([pts[:,0], np.full(4, y), pts[:,1]])
    return np.vstack([layer(lo)[[0,1,3,2]],layer(hi)[[0,1,3,2]]])

def floor_cells(entries, ids, side, center_x, center_z, side_depth):
    # Use one two-ended solid across the housing at each measured change of arc or of trunk edge.
    source = unary_union([polys(tr(entries[i])) for i in ids])
    clipped = source.buffer(.00001).buffer(-.00001).simplify(.000025)
    outline = np.asarray(clipped.exterior.coords)
    inner = outline[side*outline[:,0] < 3.8]
    z_values = [center_z-side_depth, center_z+side_depth]
    for z in inner[:,1]:
        if z_values[0]+.00005 < z < center_z+side_depth-.00005: z_values.append(float(z))
    # The closed, slightly inset walking surface stays inside the real 12-sided spherical shell
    # even at its underside. Carry the real pole as a broad flat end rather than a collapsed wedge.
    arc = np.asarray([[center_x+inner_radius*np.cos(t),center_z+inner_radius*np.sin(t)]
                       for t in np.linspace(-np.pi/2,np.pi/2,13)])
    z_values.extend(arc[1:-1,1])
    z_values = sorted(set(np.round(z_values,6)))
    def ends(z):
        zl = float(np.clip(z,center_z-inner_radius,center_z+inner_radius))
        outer = np.interp(zl,arc[:,1],arc[:,0])
        section = clipped.intersection(LineString([(-9,z),(9,z)]))
        inn = min(side*section.bounds[0],side*section.bounds[2])
        return [[side*inn,z],[side*outer,z]]
    cells=[]
    for za,zb in zip(z_values,z_values[1:]):
        if zb-za < .0001:continue
        a,b=ends(za),ends(zb)
        cells.append(prism([a[0],a[1],b[1],b[0]],elevation-run,elevation))
    return cells

def build():
    tree = ET.parse(base)
    ship = tree.find('ship')
    entries={int(p.get('instanceId')):p for p in ship.findall('part')}
    group=next(g for g in ship.findall('partGroups/group') if g.get('name')=='上层建筑')
    group_ids=list(map(int,group.get('ids').split(',')))
    next_id=48000
    floor_ids={}
    for name,i,side,cx,cz,ids in specs:
        for j in [i+1,i+2,i+3]:
            scale=entries[j].find('scale')
            if side<0:scale.set('x','-'+scale.get('x').lstrip('-'))
        entries[i+2].find('position').set('y',str(elevation))
        # Move both cap ends and both rampart ends flush with the native curved pieces.
        # 1555 is a hollow roof, so the curved lip extends to the outer half-cylinder.
        for off,sign in [(4,-1),(6,1)]:
            for k in [i+off,i+off+1]:
                v = mesh(entries[k])[0]
                v[:,2] += sign*(radius - .04 - 1.7444)
                if k==i+off:
                    target=19.984
                    v[np.abs(v[:,1]-v[:,1].max())<1e-7,1]=target
                write_geometry(entries[k],v)
        blocks=floor_cells(entries,ids,side,cx,cz,1.74)
        reused=list(ids)
        ids_final=[]
        for ordinal,v in enumerate(blocks):
            if ordinal<len(reused):
                k=reused[ordinal]
            else:
                k=next_id;next_id+=1
                assert k not in entries
                entries[k]=copy.deepcopy(entries[reused[0]])
                entries[k].set('instanceId',str(k))
                ship.insert(list(ship).index(ship.find('partGroups')),entries[k])
                group_ids.append(k)
            write_geometry(entries[k],v)
            ids_final.append(k)
        assert len(reused)<=len(blocks)
        floor_ids[name]=ids_final
    group.set('ids',','.join(map(str,group_ids)))
    ET.indent(tree,space='  ')
    out=here/'branch.na'
    tmp=out.with_suffix('.tmp')
    tmp.write_bytes(ET.tostring(tree.getroot(),encoding='utf-8').replace(b'\n',b'\r\n')+b'\r\n')
    os.replace(tmp,out)
    return out,floor_ids

def section(rim, axis, coord, axes):
    flat=rim[np.max(abs(rim[:,:,axis]-coord),axis=1)<.000025]
    from shapely.geometry import Polygon
    return unary_union([p for tri in flat if (p:=Polygon(tri[:,axes])).area>1.e-10])

def outside_vertices(t,center,axis,coord):
    arr=t.reshape(-1,3)
    pts=arr[np.abs(arr[:,axis]-coord)<.000025]
    return np.unique(pts[np.linalg.norm(pts-center,axis=1)>radius-.002].round(7),axis=0)

def between(a,b):
    d=np.linalg.norm(a[:,None]-b[None,:],axis=2)
    return float(max(d.min(0).max(),d.min(1).max()))

def arc_angle(shell,band,center,axis,coord):
    # Compare the actual adjoining outward-facing facets at twelve consecutive shared edge midpoints.
    def facets(t):
        near=np.abs(t[:,:,axis]-coord)<.00003
        radii=np.linalg.norm(t-center,axis=2)
        use=(near.sum(1)==2)&((near&(radii>radius-.002)).sum(1)==2)
        result=[]
        for tri,on in zip(t[use],near[use]):
            normal=np.cross(tri[1]-tri[0],tri[2]-tri[0]);normal/=np.linalg.norm(normal)
            if abs(normal[axis])>.95:continue
            result.append((tri[on].mean(0),normal))
        return result
    a,b=facets(shell),facets(band)
    assert len(a)==len(b)==12,(len(a),len(b))
    angles=[]
    for pos,n in a:
        p,m=min(b,key=lambda entry:np.linalg.norm(entry[0]-pos))
        assert np.linalg.norm(p-pos)<.00005
        angles.append(np.degrees(np.arccos(np.clip(abs(n@m),0,1))))
    return float(max(angles))

def verify(out, maps):
    p=parts(out)
    result={}
    for name,i,side,cx,cz,_ in specs:
        s,o,u=map(lambda j:tr(p[j]),[i,i+1,i+2])
        center=np.array([side*cx,elevation,cz])
        report={}
        for axis, axes, label, cap in [(1,[0,2],'upper_coaming',o),(0,[2,1],'underside_return',u)]:
            coord=center[axis]
            a=section(s,axis,coord,axes);b=section(cap,axis,coord,axes)
            top=outside_vertices(s,center,axis,coord);bot=outside_vertices(cap,center,axis,coord)
            assert len(top)==len(bot)==13,(name,label,len(top),len(bot))
            d=between(top,bot)
            overlap=a.intersection(b).area
            angle=arc_angle(s,cap,center,axis,coord)
            assert d<.00003 and overlap/a.area>.999 and angle<8,(name,label,d,overlap/a.area,angle)
            report[label]={'outer_vertices':len(top),'max_edge_gap_m':d,'rim_coverage':overlap/a.area,'joined_area_m2':overlap,'largest_mesh_tangent_change_deg':angle}
        floors=[mesh(p[j])[0] for j in maps[name]]
        assert all(volume(v,F)>0 for v in floors)
        for a,b in zip(floors,floors[1:]):
            za=a[:,2].max();zb=b[:,2].min()
            assert between(a[abs(a[:,2]-za)<1e-6],b[abs(b[:,2]-zb)<1e-6])<.000001
        # Inspect the cut across the real outer shell at the bottom of the floor. For an entire
        # straight prism inside this section the shell can only widen upwards to the equator.
        from shapely.geometry import Polygon
        segments=[]
        for tri in s:
            for a,b in zip(tri,np.roll(tri,-1,axis=0)):
                h=elevation-run
                if (a[1]-h)*(b[1]-h)<0:segments.append(a+(b-a)*((h-a[1])/(b[1]-a[1])))
        q=np.array(segments)[:,[0,2]]
        profile=MultiPoint(q).convex_hull
        outer=[]
        for vv in floors:
            for ax,y,z in vv:
                if side*ax>=cx-.00001:outer.append([ax,z])
        foot=MultiPoint(outer).convex_hull
        report['floor_protrusion_beyond_spherical_shell_at_lower_face_m2']=foot.difference(profile.buffer(.000002)).area
        assert report['floor_protrusion_beyond_spherical_shell_at_lower_face_m2']<1e-6,report
        report['floor_parts']=maps[name]
        report['floor_internal_joint_gap_m']=max(between(a[abs(a[:,2]-a[:,2].max())<1e-6],b[abs(b[:,2]-b[:,2].min())<1e-6]) for a,b in zip(floors,floors[1:]))
        result[name]=report
    return result

if __name__=='__main__':
    out,maps=build()
    report=verify(out,maps)
    new=parts(out);old=parts(base)
    def signature(e):return e.tag,e.attrib,tuple(map(signature,e))
    report={'sha256':sha(out),'base_sha256':sha(base),'count':len(new),'changed':sorted(i for i in old.keys()&new.keys() if signature(old[i])!=signature(new[i])),'added':sorted(new.keys()-old.keys()),'removed':sorted(old.keys()-new.keys()),'lamps':report}
    (here/'report.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps(report,indent=2))

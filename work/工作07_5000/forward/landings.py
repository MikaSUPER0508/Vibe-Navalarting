from pathlib import Path
import hashlib, json, sys, xml.etree.ElementTree as ET
import numpy as np
from shapely.geometry import Point, MultiPoint, box
from shapely.ops import unary_union
from probe import D, ng, parts, tree, xyz, v
sys.path.insert(0,str(D.parent))
from orientation import orient,forward_score
src=D/'integrated.na'; dst=D/'forward_geometry_final.na'; root=ET.parse(src); ship=root.find('ship'); ps=parts(ship);group=ship.find("partGroups/group[@name='上层建筑']"); gids=group.get('ids').split(','); index=list(ship).index(ship.find('partGroups'))
lower=10.381; upper=12.778; hu=10.24; ids=[]; nu=31100
for side,ladderid in [(-1,12533),(1,12542)]:
    for xa,xb,za,zba,zbb in [(4.67225,5.34,29.9285,30.4412,30.442),(5.34,5.83225,29.9285,30.5285,30.5285)]:
        floor=np.array([[xa*side,hu,za],[xb*side,hu,za],[xa*side,hu,zba],[xb*side,hu,zbb]])
        cap=floor.copy();cap[:,1]=lower;raw=np.r_[floor,cap]
        p=ng.make_vertex_hull(nu,raw[orient(raw)],'707B7F',armor=0,gloss=5,decimals=6)
        p.find('color').attrib=ps[9742].find('color').attrib.copy();p.find('armor').attrib=ps[9742].find('armor').attrib.copy();ship.insert(index,p);index+=1;ids.append(nu);gids.append(str(nu));nu+=1
    ladder=ps[ladderid];ladder.find('position').set('x',ng.fmt(side*5.57875,6));ladder.find('position').set('y',str(lower));ladder.find('rotation').set('y','270' if side==1 else '90');ladder.find('scale').set('y',ng.fmt((upper-lower)/2,7))
# The lowest level includes two steel side plates three millimeters higher than the central steel deck.
# Take the actual union of those supported top faces, and raise only the underside of wholly supported wooden quads.
def flat_poly(a,y):
    pts=a[abs(a[:,1]-y)<.00001][:,[0,2]]
    return MultiPoint(pts).convex_hull
steeltops=[];wood={}
for p in ship.findall('part'):
    if p.get('id')!='701':continue
    a=v(p);lo,hi=a[:,1].min(),a[:,1].max()
    if a[:,2].max()<18 or a[:,2].min()>55:continue
    if abs(hi-lower)<1e-7:steeltops.append(flat_poly(a,hi))
    if p.find('color').get('deckType')=='Wooden' and abs(lo-10.378)<1e-7:wood[int(p.get('instanceId'))]=(p,a)
support=unary_union(steeltops);raised={}
for k,(p,a) in wood.items():
    lo=a[:,1].min();foot=flat_poly(a,lo);high=foot.intersection(support).area
    if high<.000000001:continue
    assert foot.area-high<1e-8,(k,foot.area,high)
    a[abs(a[:,1]-lo)<.000001,1]=lower
    rep=ng.make_vertex_hull(k,a,p.find('color').get('hex'),armor=0,physics=False,decimals=6)
    for tag in ('position','scale','rotation','vertexData'):p.find(tag).attrib=rep.find(tag).attrib.copy()
    raised[k]=high
assert len(raised)==23
group.set('ids',','.join(gids));ET.indent(root,space='  ');dst.write_bytes(ET.tostring(root.getroot(),encoding='utf-8').replace(bytes([10]),bytes([13,10]))+bytes([13,10])); ps=parts(tree(dst));base=parts(tree());allparts={i:ng.mesh(p) for i,p in ps.items() if p.get('id') in ('701','0') and xyz(p,'position')[1]>5 and 17<xyz(p,'position')[2]<54}
for k in raised:
    a=v(ps[k]);lo,hi=a[:,1].min(),a[:,1].max();assert abs(lo-lower)<1e-8 and abs(hi-10.406)<1e-8 and ps[k].get('ignorePhysics')=='true';assert flat_poly(a,lo).difference(support).area<1e-8
stock=np.load(D/'stock792.npy');report={};metrics=[]
def cuts(y):
    geometries=[]
    for vv,f in allparts.values():
        if vv[:,1].min()>y or vv[:,1].max()<y:continue
        ts=vv[f];a=ts.reshape(-1,3);b=np.roll(ts,-1,axis=1).reshape(-1,3);mask=(a[:,1]<=y)!=(b[:,1]<=y)
        if not np.any(mask):continue
        a,b=a[mask],b[mask];cut=a+(b-a)*((y-a[:,1])/(b[:,1]-a[:,1]))[:,None];geometries.append(MultiPoint(cut[:,[0,2]]).convex_hull)
    return unary_union(geometries)
flo=cuts(lower-.0001);hi=cuts(upper-.002);wood=cuts(upper+.013)
for side,i in [(-1,12533),(1,12542)]:
    p=ps[i];tri=stock*xyz(p,'scale')@ng.rotation(p.find('rotation')).T+xyz(p,'position');pts=tri.reshape(-1,3);feet=pts[pts[:,1]<lower+.001];top=pts[pts[:,1]>upper-.001];footprint=MultiPoint(feet[:,[0,2]]).convex_hull;covered=flo.intersection(footprint).area/footprint.area
    gap=box(*([4.93925,29.7995,5.57725,30.5575] if side==1 else [-5.57725,29.7995,-4.93925,30.5575]));over=hi.intersection(gap).area+wood.intersection(gap).area;anchor=Point(side*5.57825,30.1785).distance(hi)
    assert covered>.99999 and over<1e-8 and anchor<.001 and abs(pts[:,1].min()-lower)<1e-6 and abs(pts[:,1].max()-upper)<1e-6,(i,covered,over,anchor)
    report[str(i)]=dict(game_mesh_triangles=len(tri),stock_span_y=[float(pts[:,1].min()),float(pts[:,1].max())],lower_footprint_supported_ratio=covered,upper_hatch_inner_overlap_m2=over,upper_edge_error_m=anchor,hatch_x_m=.64,hatch_z_m=.76)
for i,p in ps.items():
    if i in base or p.get('id')!='701':continue
    pts,f=ng.mesh(p);t=pts[f];n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]);area=np.linalg.norm(n,axis=1);cos=(n[::2]*n[1::2]).sum(1)/(area[::2]*area[1::2]);z,d=forward_score(pts);metrics.append([float(area.min()),float(cos.min()),z,d,ng.volume(pts,f)]);assert min(metrics[-1])>0,(i,metrics[-1]);
info=dict(corrected_wood_ids=list(raised),corrected_supported_wood_area_m2=sum(raised.values()),corrected_bottom_m=lower,input_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),sha256=hashlib.sha256(dst.read_bytes()).hexdigest(),parts=len(ps),delta=len(ps)-len(base),added_landing_ids=ids,ladders=report,min_new_701_double_area_cos_forward_normal_forward_distance_volume=np.min(metrics,0).tolist()); (D/'forward_geometry_validation.json').write_text(json.dumps(info,indent=2),'utf8');print(info)

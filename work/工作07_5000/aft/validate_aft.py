from pathlib import Path
import sys,json,xml.etree.ElementTree as ET, numpy as np
from shapely.geometry import LineString,Polygon,Point,MultiPoint
from shapely.ops import polygonize,unary_union
w=Path(__file__).resolve().parents[1];sys.path[:0]=['NavalArt_Agent_Kit/navalart-native-shipwright/scripts','work/schlieffen_v4'];from native_geometry import mesh,volume;from sections import cut,components
r=ET.parse(Path(sys.argv[1]) if len(sys.argv)>1 else w/'aft/candidate.na').find('ship');parts={int(p.get('instanceId')):p for p in r.findall('part')}; ids=json.loads((w/'aft/manifest.json').read_text(encoding='utf-8'))['parts']; ref=np.load('work/schlieffen_v17_upper/reference.npz'); group=ref['gsb038_schlieffen_1944_midback_59__26']; comp=components(group)[4];td=comp[(abs(comp[:,:,1]-12.7785)<.00001).all(1)]; deck=unary_union([Polygon(t[:,[0,2]]) for t in td]);g={i:mesh(parts[i])[0] for ll in ids.values() for i in ll};foot=lambda indices:unary_union([MultiPoint(g[i][:,[0,2]]).convex_hull for i in indices]);
inner=next(p for p in polygonize(unary_union([LineString(line[:,[0,2]].round(5)) for line in cut(group,1,9.10)])) if 110<p.area<111 and p.bounds[3]<-20)
wall_footprint=foot(ids['bulwark']);deck=deck.difference(wall_footprint)
assert foot(ids['wood_walkway']).intersection(wall_footprint).area < .00001
levels={};
for kind,target in [('aft_deckhouse',inner),('wood_walkway',deck),('platform_substrate',deck)]:
 shape=foot(ids[kind]);deviation=shape.symmetric_difference(target).area;overlap=sum(MultiPoint(g[i][:,[0,2]]).convex_hull.area for i in ids[kind])-shape.area;levels[kind]={'area_m2':shape.area,'symmetric_diff_m2':deviation,'duplicate_area_m2':overlap};assert deviation<.0007 and overlap<.0001,(kind,deviation,overlap)
assert all(parts[i].get('ignorePhysics')=='true' for i in ids['wood_walkway']);walk=foot(ids['wood_walkway']); assert walk.difference(deck.buffer(.000001)).area<.00001
# Top edges of the upright bulwark must exactly meet the foot of each flared lip.
def match(a,b):return max(min(np.linalg.norm(x-z) for z in b) for x in a)
errors=[]
for lo,hi in zip(ids['bulwark'],ids['flared_cap']):
 a=g[lo];b=g[hi];edge=a[abs(a[:,1]-13.9755)<.000001];join=b[abs(b[:,1]-13.9755)<.000001];errors.append(match(edge,join))
# Every end node of adjacent wooden and supporting panels has a matching node at the shared height.
for upper,lower in zip(ids['wood_walkway'],ids['platform_substrate']):
 a=g[upper];b=g[lower];errors.append(match(a[abs(a[:,1]-a[:,1].min())<.000001],b[abs(b[:,1]-b[:,1].max())<.000001]))
assert max(errors)<=.001
for sign in (-1,1):
 for z,x in [(-33.55,4.5),(-29.7,5.57)]:assert not inner.covers(Point(sign*x,z))
width=max(v[:,0].max() for v in g.values());print(json.dumps({'geometry':levels,'seams':len(errors),'max_m':max(errors),'wood_top':max(g[i][:,1].max() for i in ids['wood_walkway']),'stair_treads':len(ids['stair_tread'])}, indent=2));


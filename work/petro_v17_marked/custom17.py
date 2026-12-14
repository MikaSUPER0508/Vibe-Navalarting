from build17 import *
from study import T
from collections import Counter

NAME='彼得罗_双杆四支架'
P=D/'custom'/NAME
P.mkdir(parents=True,exist_ok=True)
ORIGIN=np.array([4.704,4.062,19.3785])
data=json.loads((D/'raft_exact.json').read_text('utf8'))
source_ids=[82965,82971,83003,83071,83107,83387,133172,133184,133190,141388]
def source_local(k):
    return (T[data[str(k)]]-ORIGIN)[:,:,[2,1,0]]
template=current[16075]
items=[]
for rank in source_ids[:2]:
    tris=source_local(rank);lo,hi=tris.min((0,1)),tris.max((0,1))
    length,height,width=hi-lo
    part=stock0((lo+hi)/2,[width,height,length],template,curvature=.42,yaw=90)
    hex_color(part,'81919A');items.append(part)
for rank in source_ids[2:]:
    tris=source_local(rank);lo,hi=tris.min((0,1)),tris.max((0,1))
    if rank in source_ids[6:]:
        lo[1]=0
        lo[2]-=.008
    else:
        lo[1]-=.004
    ring=[[lo[0],lo[2]],[hi[0],lo[2]],[hi[0],hi[2]],[lo[0],hi[2]]]
    part=prism(ring,lo[1],hi[1],template)
    hex_color(part,'81919A');items.append(part)
xyz=np.concatenate([ng.mesh(p)[0] for p in items])
mn=xyz.min(0);mx=xyz.max(0);size=mx-mn;center=(mn+mx)/2
root_c=ET.Element('root')
element=ET.SubElement(root_c,'customPart',author='11596',description='彼得罗原 OBJ 的双杆与四道托架',Parts=str(len(items)))
for axis,k in enumerate('XYZ'):
    element.set('Size'+k,fmt(size[axis]))
    element.set('Center'+k,fmt(center[axis]))
for i,p in enumerate(items,1):
    p.set('instanceId',str(i));element.append(p)
ET.indent(root_c,space='  ')
path=P/(NAME+'.napart')
ET.ElementTree(root_c).write(path,encoding='utf-8',xml_declaration=True)
xyz2=np.concatenate([ng.mesh(p)[0] for p in ET.parse(path).findall('./customPart/part')])
assert len(items)==10 and sum(p.get('id')=='0' for p in items)==2 and abs(np.ptp(xyz2,axis=0)-size).max()<1e-6
source_tris=np.concatenate([source_local(i) for i in source_ids])
np.savez_compressed(D/'custom_source.npz',tris=source_tris)
expected=np.ptp(source_tris.reshape(-1,3),axis=0)
assert abs(expected-size).max()<.050
source_box=[]
for k in source_ids:
    tris=T[data[str(k)]]
    source_box.append(dict(first_face=k,faces=len(tris),lo=tris.min((0,1)),hi=tris.max((0,1))))
record=dict(sha256=sha(path),file=str(path),parts=len(items),types=Counter(p.get('id') for p in items),bounds=[mn,mx],
            size_m=size,center=center,source_object='rsc043_petropavlovsk_1957_midback_220',source_parts=source_box,
            source_scale=15,origin=ORIGIN,source_to_local=['Z','Y','X'],approximation='2 native rounded 24-sided long bars plus 4 front straps and 4 mounting tabs')
report_json('custom.json',record)
print(path,size)


from collections import defaultdict
import xml.etree.ElementTree as ET
import numpy as np

from survey import WORK, ng, bounds
from sections import source_arrays, cut, crossings, components


def hull_source(primary, vertices, objects):
    core = [primary['bow_1_0'][0], primary['stern_25_0'][0], primary['midfront_255_0'][1], primary['midback_60_0'][0]]
    for n in ('bow_1_2',):
        core.extend(vertices[f] for (name, _), f in objects.items() if name.endswith(n))
    return np.concatenate(core)


def parts():
    ship = ET.parse(WORK / 'Input_V3.na').getroot().find('ship')
    by_id = {e.get('instanceId'): e for e in ship.findall('part')}
    groups = {g.get('name'): g.get('ids').split(',') for g in ship.findall('./partGroups/group')}
    return by_id, groups


def side_pairs(t, z, ys):
    return [np.round(np.unique(np.round(x,3)),3).tolist() for x in crossings(cut(t,2,z),1,ys,0)]


if __name__ == '__main__':
    vertices, objects, primary = source_arrays()
    source = hull_source(primary, vertices, objects)
    by_id, groups = parts()
    half = ['实体船壳', '四层水线']
    native = np.concatenate([ng.mesh(by_id[i])[0][ng.F] for g in half for i in groups[g]])
    ys = [-8,-6,-4,-2,0,2,4,5.5,6.5,7.5,8,8.5,9]
    for z in [-138.3,-137.5,-136,-134,-131.8,-130.4,-126,-118,-108,-97,95,105,117,125,128.45,130,132,134,136,137.1,139,140,142,143]:
        print('STATION',z)
        for t in (source,native):
            print([(y, [x for x in q if x>0]) for y,q in zip(ys,side_pairs(t,z+1e-6,ys)) if any(x>0 for x in q)])
    for name in ('实体船壳','四层水线','甲板底板','甲板饰面','齐平勾边','锚窝与锚筒','推进轴系'):
        records=defaultdict(list)
        for i in groups[name]:
            v,f=ng.mesh(by_id[i]); lo,hi=v.min(0),v.max(0)
            records[round(lo[2],3),round(hi[2],3)].append((i,lo[1],hi[1]))
        print(name,[(p,len(q)) for p,q in sorted(records.items()) if p[1]<-92 or p[0]>90][:120])
    for key,f in objects.items():
        t=vertices[f]; b=t.reshape(-1,3)
        if b[:,2].min()>115 or (b[:,2].min()<-92 and b[:,1].max()<-1):
            if len(t)>8: print('fitting',key[0],len(t),bounds(b))
    for region in ('bow_1_0','stern_25_0'):
        for i,t in enumerate(primary[region]):
            b=t.reshape(-1,3)
            if len(t)>9 and ((region.startswith('bow') and b[:,2].min()>119) or (region.startswith('stern') and b[:,1].max()<-1)):
                print('component',region,i,len(t),bounds(b))

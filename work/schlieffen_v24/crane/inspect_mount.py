from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import numpy as np
from shapely.geometry import MultiPoint, Point
from shapely.ops import unary_union
from localfit import HERE, WORK, ORIGIN, DIR, SIDE, loc
from native_geometry import mesh


def xyz(p, tag):
    return np.array([float(p.find(tag).get(k)) for k in 'xyz'])


def parts(path):
    return {int(p.get('instanceId')):p for p in ET.parse(path).findall('ship/part')}


def scan(path):
    registry=parts(path)
    points=np.array([[7.5, -13.92],[7.266,-13.553],[7.73,-14.5],[7.92,-15.11]])
    for i,p in registry.items():
        m=mesh(p); pos=xyz(p,'position')
        if m is None:
            if abs(pos[0])<9.85 and 6.4<pos[1]<19.3 and -19<pos[2]<5:
                print('stock',i,p.get('id'),pos.round(2),p.find('scale').attrib)
            continue
        v=m[0]; lo,hi=v.min(0),v.max(0)
        if pos[0]<0:v=v*np.array([-1,1,1])
        u=loc(v); a,b=u.min(0),u.max(0)
        if a[0]>-2.0 and b[0]<2.0 and a[2]>-2.7 and b[2]<1.65 and a[1]>7.5 and b[1]<16:
            print('piece',i,p.get('id'),'P' if pos[0]<0 else 'S',p.find('color').get('hex'),a.round(2),b.round(2))
        if hi[1]<6.9 or lo[1]>10.3 or np.abs(pos[0])<2 and np.ptp(v[:,0])<4:continue
        if np.any(np.logical_not(np.all((points>=v[:,[0,2]].min(0)-.01)&(points<=v[:,[0,2]].max(0)+.01),axis=1))) and not np.any(np.all((points>=v[:,[0,2]].min(0)-.01)&(points<=v[:,[0,2]].max(0)+.01),axis=1)): continue
        high=v[abs(v[:,1]-hi[1])<.001][:,[0,2]]
        if len(high)<3:continue
        shape=MultiPoint(high).convex_hull
        if shape.geom_type!='Polygon':continue
        margins=[(shape.boundary.distance(Point(pt)) if shape.covers(Point(pt)) else -shape.distance(Point(pt))) for pt in points]
        if max(margins)>.001 and pos[0]>=0:print('support',i,p.get('id'),lo.round(3),hi.round(3),'margins',np.round(margins,2))


if __name__=='__main__':scan(HERE.parent/(sys.argv[1] if len(sys.argv)>1 else 'input_V23.na'))

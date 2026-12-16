"""Native 0/701 geometry verified in the St Vincent workflow; requires NumPy.

Coordinates are native ship X,Y,Z. No game file writes or automatic repairs.
"""
import math
import re
import xml.etree.ElementTree as ET
import numpy as np

F = np.array([[0,1,2],[2,1,3],[5,4,6],[6,7,5],[1,7,3],[7,1,5],
              [4,0,6],[6,0,2],[1,0,5],[5,0,4],[7,2,3],[7,6,2]])
PRE = ['a','b','c','d','i','ii','iii','iv']


def fmt(value, decimals=5):
    value = float(value)
    if not math.isfinite(value):
        raise ValueError('Non-finite geometry')
    text = f'{value:.{decimals}f}'
    if '.' in text:
        text = text.rstrip('0').rstrip('.')
    return text if text not in ('', '-0') else '0'


def rotation(element):
    """Unity Euler: extrinsic Z then X then Y, degrees in x/y/z fields."""
    x,y,z = np.radians([float(element.get(k, 0)) for k in 'xyz'])
    cx,sx,cy,sy,cz,sz = np.cos(x),np.sin(x),np.cos(y),np.sin(y),np.cos(z),np.sin(z)
    rx = np.array([[1,0,0],[0,cx,-sx],[0,sx,cx]])
    ry = np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]])
    rz = np.array([[cz,-sz,0],[sz,cz,0],[0,0,1]])
    return ry @ rx @ rz


def mesh(element):
    """Return actual native world vertices/faces, or None for unsupported id.

    Unsupported original parts must be retained by the caller, never dropped.
    """
    if element.get('id') == '701':
        d = element.find('vertexData')
        if d is None:
            raise ValueError('701 lacks vertexData')
        v = np.array([[float(d.get(k+a)) for a in 'xyz'] for k in PRE])
        faces = F.copy()
    elif element.get('id') == '0':
        d = element.find('data')
        if d is None:
            raise ValueError('0 lacks data')
        f = lambda k, default: float(d.get(k, default))
        length,height,fw,bw = f('length',1),f('height',1),f('frontWidth',1),f('backWidth',1)
        uc,dc,hs,ho = f('upCurve',1),f('downCurve',1),f('heightScale',1),f('heightOffset',0)
        fs,bs = f('frontSpread',0),f('backSpread',0)
        v = []
        for front in (True, False):
            for i in range(24):
                u,w = math.sin(i*math.pi/12),math.cos(i*math.pi/12)
                if 0<i<6 or 18<i<24:
                    c = uc
                elif 6<i<18 and i != 12:
                    c = dc
                else:
                    c = 1
                m = max(abs(u),abs(w))
                u,w = u/m*(1-c)+u*c, w/m*(1-c)+w*c
                x = u*(fw if front else bw)/2 + (w+1)*.5*(fs if front else bs)/2*u
                y = max(-height/2, min(height/2, w*height/2*hs+ho*height)) if front else w*height/2
                v.append([x,y,length/2 if front else -length/2])
        faces = []
        for i in range(24):
            j = (i+1)%24
            faces.extend([[i,j,24+i],[24+i,j,24+j]])
        for i in range(1,23):
            faces.extend([[0,i+1,i],[24,24+i,24+i+1]])
        v,faces = np.array(v),np.array(faces)
    else:
        return None
    def vec(tag, default):
        node = element.find(tag)
        return np.array([float(node.get(k, default)) if node is not None else default for k in 'xyz'])
    r = element.find('rotation')
    if r is None:
        r = ET.Element('rotation')
    world = (v*vec('scale',1)) @ rotation(r).T + vec('position',0)
    if not np.isfinite(world).all():
        raise ValueError('Non-finite mesh')
    return world,faces


def volume(vertices, faces):
    """Signed actual-triangle volume, NOT a convex hull volume."""
    v,f = np.asarray(vertices,float),np.asarray(faces,int)
    t = (v-v.mean(0))[f]
    return float(np.einsum('ij,ij->i',t[:,0],np.cross(t[:,1],t[:,2])).sum()/6)


def native701_sides(vertices):
    """Independent side vertices; two native triangles share area-weighted normals.

    Mirrors the locally checked VertexEditHull side-normal grouping. This is
    preview data only; it never welds/smooths across six side boundaries.
    """
    v = np.asarray(vertices,float)
    if v.shape != (8,3):
        raise ValueError('Expected actual 701 vertices')
    points,faces = [],[]
    for k in range(0,12,2):
        ids = list(dict.fromkeys(F[k:k+2].ravel().tolist()))
        offset = len(points)
        points.extend(v[ids])
        faces.extend([[offset+ids.index(i) for i in face] for face in F[k:k+2]])
    points,faces = np.array(points),np.array(faces)
    normals = np.zeros_like(points)
    for face in faces:
        a,b,c = points[face]
        n = np.cross(b-a,c-a)
        for i in face:
            normals[i] += n
    normals /= np.maximum(np.linalg.norm(normals,axis=1)[:,None],1e-20)
    return points,faces,normals


def convex_error(vertices, faces):
    """Max outward signed vertex distance to an actual outward face plane.

    Small/negative values support convexity only with correct positive winding.
    """
    v = np.asarray(vertices,float)
    result = 0.0
    for f in np.asarray(faces,int):
        t = v[f]
        normal = np.cross(t[1]-t[0],t[2]-t[0])
        length = np.linalg.norm(normal)
        if length > 1e-12:
            result = max(result,float(np.max((v-t[0]) @ (normal/length))))
    return result


def ray_hits(origin, direction, triangles):
    """Positive ray distances in model units; adjacent triangles may duplicate hits."""
    t = np.asarray(triangles,float)
    if len(t) == 0:
        return np.array([])
    origin,direction = np.asarray(origin,float),np.asarray(direction,float)
    length = np.linalg.norm(direction)
    if length <= 0:
        raise ValueError('Zero ray direction')
    direction = direction/length
    e1,e2 = t[:,1]-t[:,0],t[:,2]-t[:,0]
    h = np.cross(direction,e2)
    a = np.einsum('ij,ij->i',e1,h)
    good = abs(a)>1e-10
    inv = np.divide(1,a,out=np.zeros_like(a),where=good)
    s = origin-t[:,0]
    u = inv*np.einsum('ij,ij->i',s,h)
    q = np.cross(s,e1)
    b = inv*(q@direction)
    distance = inv*np.einsum('ij,ij->i',e2,q)
    good &= (u>=-1e-7)&(b>=-1e-7)&(u+b<=1+1e-7)&(distance>1e-6)
    return np.sort(distance[good])


def _base(instance_id, part_type, color, gloss, armor, physics):
    if not re.fullmatch(r'[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?',color):
        raise ValueError('Expected 6 or 8 hex color digits')
    part = ET.Element('part',id=str(part_type),instanceId=str(int(instance_id)))
    if not physics:
        part.set('ignorePhysics','true')
    return part


def _finish(part, center, angles, color, gloss, armor, decimals):
    ET.SubElement(part,'position',**{k:fmt(center[j],decimals) for j,k in enumerate('xyz')})
    ET.SubElement(part,'rotation',**{k:fmt(angles[j],decimals) for j,k in enumerate('xyz')})
    ET.SubElement(part,'scale',x='1',y='1',z='1')
    ET.SubElement(part,'color',hex=color,gloss=fmt(gloss,decimals))
    ET.SubElement(part,'armor',value=fmt(armor,decimals))
    v,f = mesh(part)
    if volume(v,f) <= 1e-10:
        raise ValueError('Non-positive native volume after serialization')
    return part


def make_round_hull(instance_id, point_a, radius_a, point_b, radius_b,
                    color='717C83', gloss=0, armor=20, physics=True, decimals=5):
    """One native 0 round shaft/frustum. No automatic game behavior or save writes."""
    a,b = np.asarray(point_a,float),np.asarray(point_b,float)
    ra,rb = float(radius_a),float(radius_b)
    if a.shape != (3,) or b.shape != (3,) or not np.isfinite([*a,*b,ra,rb]).all():
        raise ValueError('Invalid endpoints/radii')
    if min(ra,rb)<0 or max(ra,rb)<=0:
        raise ValueError('Invalid radii')
    if ra<rb:
        a,b,ra,rb = b,a,rb,ra
    delta = b-a
    length = float(np.linalg.norm(delta))
    if length<1e-5:
        raise ValueError('Coincident/too-short endpoints')
    axis = delta/length
    pitch = -math.degrees(math.atan2(axis[1],math.hypot(axis[0],axis[2])))
    yaw = math.degrees(math.atan2(axis[0],axis[2]))
    part = _base(instance_id,0,color,gloss,armor,physics)
    data = dict(length=length,height=2*ra,frontWidth=2*rb,backWidth=2*ra,
                frontSpread=0,backSpread=0,upCurve=1,downCurve=1,
                heightScale=rb/ra,heightOffset=0)
    ET.SubElement(part,'data',**{k:fmt(v,decimals) for k,v in data.items()})
    return _finish(part,(a+b)/2,[pitch%360,yaw%360,0],color,gloss,armor,decimals)


def make_vertex_hull(instance_id, vertices, color='717C83', gloss=0,
                     armor=20, physics=True, decimals=5, require_y_up=True):
    """701 from correctly ordered eight world vertices; never convexifies/flips.

    By default (``require_y_up=True``), enforces the project convention that
    AB and I/II sit in the +Y direction relative to CD and III/IV.
    """
    v = np.asarray(vertices,float)
    if v.shape != (8,3) or not np.isfinite(v).all():
        raise ValueError('Expected eight finite xyz vertices in actual F order')
    if volume(v,F)<=1e-10:
        raise ValueError('Wrong winding/zero volume; reorder explicitly, no automatic diagonal changes')
    if require_y_up:
        tol = 1e-9
        pairs_ok = (
            v[0, 1] >= v[2, 1] - tol and v[1, 1] >= v[3, 1] - tol
            and v[4, 1] >= v[6, 1] - tol and v[5, 1] >= v[7, 1] - tol
        )
        means_ok = (
            v[:2, 1].mean() >= v[2:4, 1].mean() - tol
            and v[4:6, 1].mean() >= v[6:8, 1].mean() - tol
        )
        if not (pairs_ok and means_ok):
            raise ValueError(
                '701 放置约定：AB 与 I/II 点默认在 +Y 方向（高于 CD 与 III/IV）；'
                '如需例外请显式传 require_y_up=False'
            )
    center = np.round(v.mean(0),decimals)
    local = np.round(v-center,decimals)
    part = _base(instance_id,701,color,gloss,armor,physics)
    ET.SubElement(part,'vertexData',**{k+axis:fmt(local[j,t],decimals)
        for j,k in enumerate(PRE) for t,axis in enumerate('xyz')},sym='None')
    return _finish(part,center,[0,0,0],color,gloss,armor,decimals)

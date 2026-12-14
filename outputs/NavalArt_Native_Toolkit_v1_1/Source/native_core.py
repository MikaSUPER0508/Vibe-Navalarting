"""Native 0/701 structure generation. No EXE imports, evaluation, or game writes."""
from __future__ import annotations

import ast
import copy
from dataclasses import dataclass, field
import io
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile

VERSION = '1.1'
PRE = ('a','b','c','d','i','ii','iii','iv')
F701 = ((0,1,2),(2,1,3),(5,4,6),(6,7,5),(1,7,3),(7,1,5),
        (4,0,6),(6,0,2),(1,0,5),(5,0,4),(7,2,3),(7,6,2))


def number(text):
    """Small arithmetic parser; never executes Python expressions."""
    funcs = {'sin':lambda x:math.sin(math.radians(x)), 'cos':lambda x:math.cos(math.radians(x)),
             'tan':lambda x:math.tan(math.radians(x)), 'sqrt':math.sqrt,
             'atan':lambda x:math.degrees(math.atan(x)), 'abs':abs}
    def walk(n):
        if isinstance(n,ast.Constant) and type(n.value) in (int,float): return float(n.value)
        if isinstance(n,ast.Name) and n.id=='pi': return math.pi
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.UAdd,ast.USub)):
            return walk(n.operand)*(1 if isinstance(n.op,ast.UAdd) else -1)
        if isinstance(n,ast.BinOp):
            a,b=walk(n.left),walk(n.right)
            if isinstance(n.op,ast.Add): return a+b
            if isinstance(n.op,ast.Sub): return a-b
            if isinstance(n.op,ast.Mult): return a*b
            if isinstance(n.op,ast.Div): return a/b
            if isinstance(n.op,ast.Pow) and abs(b)<=16 and abs(a)<=1e8: return a**b
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in funcs and len(n.args)==1 and not n.keywords:
            return funcs[n.func.id](walk(n.args[0]))
        raise ValueError('仅支持数字、四则运算、pi 和 sin/cos/tan/sqrt/atan/abs；角度使用度。')
    try:
        s=str(text).strip()
        if len(s)>120: raise ValueError('表达式过长')
        value=walk(ast.parse(s,mode='eval').body)
        if isinstance(value,complex) or not math.isfinite(value) or abs(value)>1e8: raise ValueError('数值超出范围')
        return float(value)
    except (SyntaxError,TypeError,OverflowError,ZeroDivisionError,RecursionError) as e:
        raise ValueError('数值或算式无效') from e


def fmt(x):
    x=float(x)
    if not math.isfinite(x): raise ValueError('几何包含非有限数值')
    return '0' if abs(x)<1e-13 else format(x,'.12g')


def add(a,b): return tuple(x+y for x,y in zip(a,b))
def sub(a,b): return tuple(x-y for x,y in zip(a,b))
def mul(a,s): return tuple(x*s for x in a)
def dot(a,b): return sum(x*y for x,y in zip(a,b))
def cross(a,b): return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def norm(a): return math.sqrt(dot(a,a))
def unit(a):
    l=norm(a)
    if l<1e-12: raise ValueError('零长度方向')
    return mul(a,1/l)


def rotation(angles):
    x,y,z=map(math.radians,angles); cx,sx,cy,sy,cz,sz=math.cos(x),math.sin(x),math.cos(y),math.sin(y),math.cos(z),math.sin(z)
    return ((cy*cz+sy*sx*sz,-cy*sz+sy*sx*cz,sy*cx),
            (cx*sz,cx*cz,-sx),(-sy*cz+cy*sx*sz,sy*sz+cy*sx*cz,cy*cx))


def transform(p,r): return tuple(dot(row,p) for row in r)


def euler_columns(ex,ey,ez):
    x=math.asin(max(-1,min(1,-ez[1])))
    if abs(math.cos(x))>1e-9:
        y=math.atan2(ez[0],ez[2]); z=math.atan2(ex[1],ey[1])
    else:
        y=math.atan2(-ex[2],ex[0]); z=0
    return tuple(math.degrees(v) for v in (x,y,z))


def native_mesh(part):
    """Decode the locally verified native triangles, including height clipping."""
    kind=part.get('id')
    if kind=='701':
        d=part.find('vertexData'); vertices=[tuple(float(d.get(k+a)) for a in 'xyz') for k in PRE]; faces=F701
    elif kind=='0':
        d=part.find('data'); g=lambda k,default:float(d.get(k,default))
        length,height,fw,bw=g('length',1),g('height',1),g('frontWidth',1),g('backWidth',1)
        uc,dc,hs,ho=g('upCurve',1),g('downCurve',1),g('heightScale',1),g('heightOffset',0)
        fs,bs=g('frontSpread',0),g('backSpread',0)
        vertices=[]
        for front in (True,False):
            for i in range(24):
                u,w=math.sin(i*math.pi/12),math.cos(i*math.pi/12)
                curve=uc if 0<i<6 or 18<i<24 else dc if 6<i<18 and i!=12 else 1
                m=max(abs(u),abs(w)); u,w=u/m*(1-curve)+u*curve,w/m*(1-curve)+w*curve
                xx=u*(fw if front else bw)/2+(w+1)/2*(fs if front else bs)/2*u
                yy=max(-height/2,min(height/2,w*height/2*hs+ho*height)) if front else w*height/2
                vertices.append((xx,yy,length/2 if front else -length/2))
        faces=[]
        for i in range(24):
            j=(i+1)%24; faces.extend(((i,j,24+i),(24+i,j,24+j)))
        for i in range(1,23): faces.extend(((0,i+1,i),(24,24+i,24+i+1)))
    else: return None
    def vec(tag,default):
        node=part.find(tag)
        return tuple(float(node.get(k,default)) if node is not None else default for k in 'xyz')
    pos,angles,scale=vec('position',0),vec('rotation',0),vec('scale',1); rr=rotation(angles)
    vertices=[add(transform(tuple(x*s for x,s in zip(p,scale)),rr),pos) for p in vertices]
    return vertices,faces


def signed_volume(v,faces):
    c=tuple(sum(p[i] for p in v)/len(v) for i in range(3))
    return sum(dot(sub(v[a],c),cross(sub(v[b],c),sub(v[d],c)))/6 for a,b,d in faces)


@dataclass
class Material:
    color: str='6F7E8C'
    armor: float=5
    physics: bool=False
    gloss: float=0

    def validate(self):
        self.color=self.color.lstrip('#').upper()
        if not re.fullmatch(r'[0-9A-F]{6}(?:[0-9A-F]{2})?',self.color): raise ValueError('颜色须为六位或八位十六进制色值')
        if not math.isfinite(self.armor) or self.armor<0: raise ValueError('装甲值无效')
        if not math.isfinite(self.gloss) or not 0<=self.gloss<=1: raise ValueError('光泽须在 0 到 1 之间')


@dataclass
class BuiltPart:
    xml: ET.Element
    region: str


@dataclass
class Model:
    parts: list[BuiltPart]
    title: str
    info: dict=field(default_factory=dict)
    _mesh_cache: list | None=field(default=None,init=False,repr=False)

    def counts(self):
        return {k:sum(p.xml.get('id')==k for p in self.parts) for k in ('0','701')}

    def meshes(self):
        if self._mesh_cache is None:
            self._mesh_cache=[]
            for p in self.parts:
                mesh=native_mesh(p.xml)
                if mesh is not None: self._mesh_cache.append((p,mesh))
        return self._mesh_cache

    def bounds(self):
        points=[v for _,m in self.meshes() for v in m[0]]
        if not points: raise ValueError('没有可预览的 0/701 几何')
        return tuple(min(p[i] for p in points) for i in range(3)),tuple(max(p[i] for p in points) for i in range(3))

    def validate(self):
        if not self.parts or len(self.parts)>20000: raise ValueError('零件数须在 1 到 20000 之间')
        for p,m in self.meshes():
            if not all(math.isfinite(x) for v in m[0] for x in v): raise ValueError('生成的零件包含无效坐标')
            if signed_volume(*m)<=1e-15: raise ValueError('生成的零件体积无效：'+p.region)
        return self


def _part(kind,material):
    material.validate(); p=ET.Element('part',id=str(kind),instanceId='0')
    if not material.physics: p.set('ignorePhysics','true')
    return p


def _finish(p,center,angles,material,scale=(1,1,1)):
    for name,values in [('position',center),('rotation',angles),('scale',scale)]:
        ET.SubElement(p,name,**{a:fmt(v) for a,v in zip('xyz',values)})
    ET.SubElement(p,'color',hex=material.color,gloss=fmt(material.gloss))
    ET.SubElement(p,'armor',value=fmt(material.armor))
    return p


def hull0(data,center,angles,material):
    p=_part(0,material)
    defaults=dict(length=1,height=1,frontWidth=1,backWidth=1,frontSpread=0,backSpread=0,upCurve=0,downCurve=0,heightScale=1,heightOffset=0)
    defaults.update(data); ET.SubElement(p,'data',**{k:fmt(v) for k,v in defaults.items()})
    return _finish(p,center,angles,material)


def hull701(vertices,material):
    if signed_volume(vertices,F701)<=1e-15: raise ValueError('701 顶点顺序或体积错误')
    center=tuple(sum(v[i] for v in vertices)/8 for i in range(3)); p=_part(701,material)
    ET.SubElement(p,'vertexData',**{k+a:fmt(v[i]-center[i]) for k,v in zip(PRE,vertices) for i,a in enumerate('xyz')},sym='None')
    return _finish(p,center,(0,0,0),material)


def quad_sections(front,back,material):
    # Both sections are CCW looking toward their outward front normal.
    return hull701([front[0],front[1],front[3],front[2],back[0],back[1],back[3],back[2]],material)


def split_right_triangles(tri):
    """Split a triangle along a real perpendicular; never approximate its boundary."""
    for i in range(3):
        a,b,apex=tri[i],tri[(i+1)%3],tri[(i+2)%3]
        u,v=sub(b,a),sub(apex,a)
        if abs(dot(u,v))<=1e-11*max(norm(u)*norm(v),1e-20): return [(a,b,apex)]
    edges=[(norm(sub(tri[(i+1)%3],tri[i])),i,(i+1)%3,(i+2)%3) for i in range(3)]
    _,i,j,k=max(edges); a,b,c=tri[i],tri[j],tri[k]; v=unit(sub(b,a)); projection=dot(sub(c,a),v)
    h=norm(sub(b,a)); foot=add(a,mul(v,projection)); tol=1e-10*max(1,h)
    if norm(sub(c,foot))<tol: return []
    result=[]
    if projection>tol: result.append((a,foot,c))
    if h-projection>tol: result.append((foot,b,c))
    return result


def split_quad_right(q):
    choices=[((q[0],q[1],q[2]),(q[0],q[2],q[3])),((q[0],q[1],q[3]),(q[1],q[2],q[3]))]
    split=[sum((split_right_triangles(t) for t in option),[]) for option in choices]
    return min(split,key=len)


def right_wedge0(a,b,apex,ex,width_at,material):
    ey=unit(sub(b,a)); ez=unit(cross(ex,ey)); mid=mul(add(a,b),.5); depth=dot(sub(apex,mid),ez)
    if depth<0:
        a,b=b,a; ey=mul(ey,-1); ez=mul(ez,-1); depth=-depth
    height=norm(sub(b,a)); along=dot(sub(apex,mid),ey)
    if abs(abs(along)-height/2)>1e-7*max(1,height) or depth<1e-12: raise ValueError('楔形分解没有形成有效直角三角形')
    data=dict(length=depth,height=height,frontWidth=width_at(apex),backWidth=width_at(a),
              backSpread=width_at(b)-width_at(a),heightOffset=1 if along>=0 else -1)
    return hull0(data,add(mid,mul(ez,depth/2)),euler_columns(ex,ey,ez),material)


def ring_segment701(theta0,theta1,r0,r1,thick,y0,y1,center,material):
    def point(r,theta,y): return (center[0]+r*math.sin(theta),center[1]+y,center[2]+r*math.cos(theta))
    v=[point(r0,theta0,y0),point(r0,theta1,y0),point(r1,theta0,y1),point(r1,theta1,y1),
       point(r0-thick,theta0,y0),point(r0-thick,theta1,y0),point(r1-thick,theta0,y1),point(r1-thick,theta1,y1)]
    return hull701(v,material)


def ring_segment0(theta0,theta1,r0,r1,thick,y0,y1,center,material):
    phi=(theta0+theta1)/2; alpha=(theta1-theta0)/2; ca,ta=math.cos(alpha),math.tan(alpha)
    radial=(math.sin(phi),0,math.cos(phi)); tangent=(math.cos(phi),0,-math.sin(phi)); up=(0,1,0)
    if abs(r1-r0)<1e-12:
        pos=add(center,add(mul(radial,(r0-thick/2)*ca),mul(up,(y0+y1)/2)))
        return [hull0(dict(length=thick*ca,height=y1-y0,frontWidth=2*r0*math.sin(alpha),backWidth=2*(r0-thick)*math.sin(alpha)),
                      pos,(0,math.degrees(phi),0),material)]
    # Real shared cross-section, subdivided into right prisms as in reference 2.
    profile=[((r0-thick)*ca,y0,0),(r0*ca,y0,0),(r1*ca,y1,0),((r1-thick)*ca,y1,0)]
    def to_world(p): return add(center,add(mul(radial,p[0]),mul(up,p[1])))
    pieces=[]
    def width_at(p): return 2*dot(sub(p,center),radial)*ta
    for a,b,c in split_quad_right(profile):
        pieces.append(right_wedge0(to_world(a),to_world(b),to_world(c),tangent,width_at,material))
    return pieces


def make_ring(outer_radius=2,thickness=.1,height=1,segments=36,lip_height=.3,tilt=25,
              mode='mixed',radius_reference='maximum',center=(0,0,0),angle=0,
              material=None,lip_material=None):
    material=material or Material(); lip_material=lip_material or Material('D2AE71')
    values=[outer_radius,thickness,height,lip_height,tilt,angle,*center]
    if not all(math.isfinite(x) for x in values): raise ValueError('圆环参数包含无效数值')
    if not 3<=segments<=720 or int(segments)!=segments: raise ValueError('圆环段数须为 3 到 720 的整数')
    if not 0<thickness<outer_radius or height<=0 or lip_height<0: raise ValueError('须满足外半径 > 厚度 > 0，本体高度 > 0，挡板高度 ≥ 0')
    if abs(tilt)>=80: raise ValueError('挡板相对竖直方向的倾角须小于 80°')
    if mode not in ('mixed','0','701'): raise ValueError('部件模式无效')
    if radius_reference not in ('maximum','body'): raise ValueError('半径基准无效')
    dr=lip_height*math.tan(math.radians(tilt))
    rb=outer_radius-max(0,dr) if radius_reference=='maximum' else outer_radius; rt=rb+dr
    if min(rb,rt)-thickness<=1e-7: raise ValueError('内侧半径不足；减小厚度、倾角或挡板高度，或增大外半径')
    pieces=[]; n=int(segments); a0=math.radians(angle)
    for i in range(n):
        a,b=a0+i*2*math.pi/n,a0+(i+1)*2*math.pi/n
        stages=[('圆环本体',rb,rb,0,height,material)]
        if lip_height>0: stages.append(('倾斜挡板',rb,rt,height,height+lip_height,lip_material))
        for region,r0,r1,y0,y1,mat in stages:
            kind='0' if mode=='0' or mode=='mixed' and region=='圆环本体' else '701'
            xmls=ring_segment0(a,b,r0,r1,thickness,y0,y1,center,mat) if kind=='0' else [ring_segment701(a,b,r0,r1,thickness,y0,y1,center,mat)]
            pieces.extend(BuiltPart(p,region) for p in xmls)
    info=dict(outer_radius=outer_radius,thickness=thickness,body_outer_radius=rb,body_inner_radius=rb-thickness,
              top_outer_radius=rt,top_inner_radius=rt-thickness,maximum_outer_radius=max(rb,rt),
              height=height,lip_height=lip_height,tilt=tilt,segments=n,mode=mode,radius_reference=radius_reference,
              polygon_radial_recession=max(rb,rt)*(1-math.cos(math.pi/n)),center=list(center),angle=angle)
    title=('外倾' if tilt>0 else '内倾' if tilt<0 else '直立')+'圆环' if lip_height>0 else '圆环'
    return Model(pieces,title,info).validate()


def make_rods(points,radius=.01,mode='0',circle_sides=24,material=None):
    material=material or Material(); points=[tuple(map(float,p)) for p in points]
    if len(points)<2 or len(points)>500: raise ValueError('杆件须有 2 到 500 个点')
    if not 0<radius<1000 or not math.isfinite(radius): raise ValueError('杆件半径无效')
    if not 8<=circle_sides<=96 or circle_sides%2: raise ValueError('701 圆杆分边数须为 8 到 96 的偶数')
    result=[]; lengths=[]
    for a,b in zip(points,points[1:]):
        d=sub(b,a); length=norm(d)
        if length<1e-7: raise ValueError('相邻端点重合或太近')
        lengths.append(length); axis=unit(d); yaw=math.degrees(math.atan2(d[0],d[2])); pitch=-math.degrees(math.atan2(d[1],math.hypot(d[0],d[2])))
        if mode in ('0','mixed'):
            result.append(BuiltPart(hull0(dict(length=length,height=2*radius,frontWidth=2*radius,backWidth=2*radius,upCurve=1,downCurve=1),
                                         mul(add(a,b),.5),(pitch,yaw,0),material),'圆杆'))
        else:
            u=unit(cross((0,1,0) if abs(axis[1])<.9 else (1,0,0),axis)); v=cross(axis,u)
            for j in range(0,circle_sides,2):
                polygon=[(0,0)]+[(radius*math.cos(k*2*math.pi/circle_sides),radius*math.sin(k*2*math.pi/circle_sides)) for k in (j,j+1,j+2)]
                def at(p,c): return add(c,add(mul(u,p[0]),mul(v,p[1])))
                result.append(BuiltPart(quad_sections([at(p,b) for p in polygon],[at(p,a) for p in polygon],material),'圆杆'))
    return Model(result,'端点圆杆',dict(radius=radius,lengths=lengths,points=points,mode=mode)).validate()


def parse_points(text):
    pts=[]
    for line in text.splitlines():
        line=line.strip()
        if not line or line.startswith('#'): continue
        tokens=re.split(r'[,，;；\s]+',line)
        if len(tokens)!=3: raise ValueError('每行填写三个坐标，例如：0, 1, 2')
        pts.append(tuple(number(v) for v in tokens))
    return pts


def _line_intersection(a,u,b,v):
    det=u[0]*v[1]-u[1]*v[0]
    if abs(det)<1e-12: raise ValueError('围板边界平行或退化')
    k=((b[0]-a[0])*v[1]-(b[1]-a[1])*v[0])/det
    return (a[0]+k*u[0],a[1]+k*u[1])


def make_perimeter(length=4,front_width=2,back_width=3,thickness=.1,height=1,mode='mixed',center=(0,0,0),material=None):
    material=material or Material()
    if not all(math.isfinite(x) and x>0 for x in [length,front_width,back_width,thickness,height]): raise ValueError('围板尺寸须为正数')
    if thickness*2>=min(length,front_width,back_width): raise ValueError('围板厚度超过底板可用尺寸')
    outer=[(-back_width/2,-length/2),(back_width/2,-length/2),(front_width/2,length/2),(-front_width/2,length/2)]
    lines=[]
    for a,b in zip(outer,outer[1:]+outer[:1]):
        d=(b[0]-a[0],b[1]-a[1]); l=math.hypot(*d); inward=(-d[1]/l,d[0]/l)
        lines.append(((a[0]+thickness*inward[0],a[1]+thickness*inward[1]),d))
    inner=[_line_intersection(*lines[(i-1)%4],*lines[i]) for i in range(4)]
    area=sum(inner[i][0]*inner[(i+1)%4][1]-inner[(i+1)%4][0]*inner[i][1] for i in range(4))/2
    if area<=1e-8: raise ValueError('内侧围板边界已交叉')
    parts=[]
    def wp(p,y): return (center[0]+p[0],center[1]+y,center[2]+p[1])
    for i in range(4):
        j=(i+1)%4; quad=[outer[i],outer[j],inner[j],inner[i]]
        if mode!='0':
            # Clockwise in XZ gives an outward +Y front normal.
            q=list(reversed(quad)); xmls=[quad_sections([wp(p,height) for p in q],[wp(p,0) for p in q],material)]
        else:
            profile=[(p[0],0,p[1]) for p in quad]; xmls=[]
            for a,b,c in split_quad_right(profile):
                a=add(a,add(center,(0,height/2,0))); b=add(b,add(center,(0,height/2,0))); c=add(c,add(center,(0,height/2,0)))
                xmls.append(right_wedge0(a,b,c,(0,1,0),lambda _:height,material))
        parts.extend(BuiltPart(p,'底板围板') for p in xmls)
    return Model(parts,'梯形底板围板',dict(length=length,front_width=front_width,back_width=back_width,thickness=thickness,height=height,mode=mode)).validate()


def assign_ids(parts,start=1):
    from collections import Counter
    result=[]; old_ids=[p.xml.get('instanceId') for p in parts]; frequency=Counter(old_ids)
    unique={old for old,count in frequency.items() if old is not None and count==1}
    mapping={p.xml.get('instanceId'):str(i) for i,p in enumerate(parts,start) if p.xml.get('instanceId') in unique}
    for index,p in enumerate(parts,start):
        e=copy.deepcopy(p.xml); e.set('instanceId',str(index))
        if e.get('mirroredPartId') in mapping: e.set('mirroredPartId',mapping[e.get('mirroredPartId')])
        result.append((p.region,e))
    return result


def ship_document(model,author='原生结构工具'):
    root=ET.Element('root'); ship=ET.SubElement(root,'ship',author=author,description=model.title,hornType='1',hornPitch='1',tracerCol='E53D4FFF')
    members={}
    for region,e in assign_ids(model.parts):
        ship.append(e); members.setdefault(region,[]).append(e.get('instanceId'))
    pg=ET.SubElement(ship,'partGroups')
    for hotkey,(name,ids) in enumerate(members.items()): ET.SubElement(pg,'group',name=name,hotkey=str(hotkey),primary=ids[0],ids=','.join(ids))
    return root


def custom_document(model,author='原生结构工具'):
    lo,hi=model.bounds(); root=ET.Element('root')
    attrs=dict(author=author,description=model.title,Parts=str(len(model.parts)))
    attrs.update({'Size'+k:fmt(hi[i]-lo[i]) for i,k in enumerate('XYZ')})
    attrs.update({'Center'+k:fmt((hi[i]+lo[i])/2) for i,k in enumerate('XYZ')})
    cp=ET.SubElement(root,'customPart',**attrs)
    for _,e in assign_ids(model.parts): cp.append(e)
    return root


def xml_bytes(root,pretty=True):
    root=copy.deepcopy(root)
    if pretty: ET.indent(root,space='  ')
    return ET.tostring(root,encoding='utf-8',xml_declaration=True)


def read_document(path):
    raw=Path(path).read_bytes()
    if len(raw)>250_000_000: raise ValueError('文件过大')
    parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
    root=ET.fromstring(raw,parser=parser)
    container=root.find('customPart')
    if container is None: container=root.find('ship')
    if root.tag!='root' or container is None: raise ValueError('文件不是受支持的 .na 或 .napart XML')
    return root,container


def append_document(path,model):
    root,ship=read_document(path)
    if ship.tag!='ship': raise ValueError('追加目标须为 .na 船舶存档')
    original_count=len(ship.findall('part')); used={p.get('instanceId') for p in ship.findall('part')}; start=max([int(v) for v in used if v and v.isdecimal()]+[0])+1
    pg=ship.find('partGroups'); index=list(ship).index(pg) if pg is not None else len(ship); ids=[]
    for _,e in assign_ids(model.parts,start): ship.insert(index,e); index+=1; ids.append(e.get('instanceId'))
    grouped=False
    if pg is None: pg=ET.SubElement(ship,'partGroups')
    used_keys={g.get('hotkey') for g in pg.findall('group')}
    free=next((str(i) for i in range(10) if str(i) not in used_keys),None)
    if free is not None and len(pg.findall('group'))<10:
        ET.SubElement(pg,'group',name=model.title,hotkey=free,primary=ids[0],ids=','.join(ids)); grouped=True
    return root,dict(original_parts=original_count,added_parts=len(ids),new_group=grouped)


def scale_document(path,factor,pivot=None):
    if not math.isfinite(factor) or not 1e-5<=factor<=10000: raise ValueError('缩放倍率须在 0.00001 到 10000 之间')
    root,container=read_document(path)
    if pivot is None:
        if container.tag=='customPart': pivot=tuple(float(container.get('Center'+k,0)) for k in 'XYZ')
        else: pivot=(0,0,0)
    for p in container.findall('part'):
        pos=p.find('position')
        if pos is not None:
            for k,c in zip('xyz',pivot): pos.set(k,fmt(c+(float(pos.get(k,0))-c)*factor))
        if p.get('id')=='0' and p.find('data') is not None:
            d=p.find('data')
            for k in ('length','height','frontWidth','backWidth','frontSpread','backSpread'):
                if k in d.attrib: d.set(k,fmt(float(d.get(k))*factor))
        elif p.get('id')=='701' and p.find('vertexData') is not None:
            d=p.find('vertexData')
            for k in [p+a for p in PRE for a in 'xyz']: d.set(k,fmt(float(d.get(k))*factor))
        else:
            sc=p.find('scale')
            if sc is None: sc=ET.SubElement(p,'scale',x='1',y='1',z='1')
            for k in 'xyz': sc.set(k,fmt(float(sc.get(k,1))*factor))
    unknown=[p.get('id') for p in container.findall('part') if p.get('id') not in ('0','701')]
    model=Model([BuiltPart(copy.deepcopy(p),'缩放组件') for p in container.findall('part')],'缩放组件',dict(factor=factor,pivot=pivot,unsupported_preview=len(unknown)))
    if container.tag=='customPart':
        if not unknown:
            lo,hi=model.bounds()
            for i,k in enumerate('XYZ'): container.set('Size'+k,fmt(hi[i]-lo[i])); container.set('Center'+k,fmt((hi[i]+lo[i])/2))
        else:
            for k in 'XYZ':
                container.set('Size'+k,fmt(float(container.get('Size'+k,0))*factor))
                container.set('Center'+k,fmt(pivot['XYZ'.index(k)]+(float(container.get('Center'+k,0))-pivot['XYZ'.index(k)])*factor))
    return root,model


def locator_points(path):
    _,container=read_document(path); rows=[]
    for p in container.findall('part'):
        if p.get('modname')!='locator.namod': continue
        pos,col,arm=p.find('position'),p.find('color'),p.find('armor')
        if pos is None: continue
        rows.append((col.get('hex','').upper() if col is not None else '',float(arm.get('value',0)) if arm is not None else 0,
                     tuple(float(pos.get(k,0)) for k in 'xyz')))
    rows.sort(key=lambda x:(x[0],x[1])); groups=[]
    for color,order,point in rows:
        if not groups or groups[-1][0]!=color: groups.append((color,[]))
        groups[-1][1].append(point)
    return groups


def raster_image(model,width=512,height=512,yaw=-35,pitch=26,zoom=1,transparent=True,polygons=None,edges=False):
    """Orthographic actual-triangle renderer with a per-pixel depth buffer."""
    from PIL import Image
    from array import array
    lo,hi=model.bounds(); center=mul(add(lo,hi),.5)
    ya,pa=math.radians(yaw),math.radians(pitch); cy,sy,cp,sp=math.cos(ya),math.sin(ya),math.cos(pa),math.sin(pa)
    view=(cp*-sy,sp,cp*cy)
    def project(p):
        x,y,z=sub(p,center); xx=cy*x+sy*z; zz=-sy*x+cy*z
        return xx,cp*y-sp*zz,sp*y+cp*zz
    triangles=[]; allp=[]
    if polygons is None:
        for part,(v,f) in model.meshes():
            color=part.xml.find('color'); h=color.get('hex','8193A5') if color is not None else '8193A5'; rgb=tuple(int(h[i:i+2],16) for i in (0,2,4))
            projected=[project(p) for p in v]; allp.extend(projected); sign=1 if signed_volume(v,f)>0 else -1
            for a,b,d in f:
                nn=cross(sub(v[b],v[a]),sub(v[d],v[a])); nl=norm(nn)
                if nl<1e-14 or dot(nn,view)*sign<=1e-14: continue
                light=.56+.44*abs(dot(mul(nn,1/nl),unit((-.45,.8,.4))))
                shade=tuple(int(min(255,t*light)) for t in rgb)
                triangles.append(([projected[a],projected[b],projected[d]],shade,(False,False,False)))
    else:
        for verts,h in polygons:
            pp=[project(p) for p in verts]; allp.extend(pp); rgb=tuple(int(h[i:i+2],16) for i in (1,3,5))
            for j in range(1,len(pp)-1): triangles.append(([pp[0],pp[j],pp[j+1]],rgb,(True,j+1==len(pp)-1,j==1)))
    image=Image.new('RGBA',(width,height),(0,0,0,0) if transparent else (241,245,249,255))
    if not allp: return image
    xmin,xmax=min(p[0] for p in allp),max(p[0] for p in allp); ymin,ymax=min(p[1] for p in allp),max(p[1] for p in allp)
    fit=min(width*.86/max(xmax-xmin,1e-9),height*.83/max(ymax-ymin,1e-9))*zoom; px=(xmin+xmax)/2; py=(ymin+ymax)/2
    pixels=image.load(); depth=array('d',[-1e300])*(width*height)
    for tri,rgb,border in triangles:
        p=[(width/2+(v[0]-px)*fit,height/2-(v[1]-py)*fit,v[2]) for v in tri]
        (x0,y0,z0),(x1,y1,z1),(x2,y2,z2)=p
        den=(y1-y2)*(x0-x2)+(x2-x1)*(y0-y2)
        if abs(den)<1e-9: continue
        xlo=max(0,int(math.floor(min(x0,x1,x2)))); xhi=min(width-1,int(math.ceil(max(x0,x1,x2))))
        ylo=max(0,int(math.floor(min(y0,y1,y2)))); yhi=min(height-1,int(math.ceil(max(y0,y1,y2))))
        if xhi<xlo or yhi<ylo: continue
        a0,b0=(y1-y2)/den,(x2-x1)/den; a1,b1=(y2-y0)/den,(x0-x2)/den
        dz=a0*(z0-z2)+a1*(z1-z2); color=(*rgb,255); edgecolor=tuple(int(t*.65) for t in rgb)+(255,)
        if edges:
            alt=[abs(den)/max(math.hypot(x1-x2,y1-y2),1e-10),abs(den)/max(math.hypot(x0-x2,y0-y2),1e-10),abs(den)/max(math.hypot(x0-x1,y0-y1),1e-10)]
        for yy in range(ylo,yhi+1):
            w0=a0*(xlo+.5-x2)+b0*(yy+.5-y2); w1=a1*(xlo+.5-x2)+b1*(yy+.5-y2)
            zz=z2+w0*(z0-z2)+w1*(z1-z2); index=yy*width+xlo
            for xx in range(xlo,xhi+1):
                w2=1-w0-w1
                if w0>=-1e-9 and w1>=-1e-9 and w2>=-1e-9 and zz>depth[index]+1e-10:
                    depth[index]=zz
                    near=edges and ((border[0] and w0*alt[0]<.52) or (border[1] and w1*alt[1]<.52) or (border[2] and w2*alt[2]<.52))
                    pixels[xx,yy]=edgecolor if near else color
                w0+=a0; w1+=a1; zz+=dz; index+=1
    return image


def thumbnail(model,size=512,yaw=-35,pitch=26,transparent=True):
    return raster_image(model,size,size,yaw,pitch,transparent=transparent)


def component_zip(model,name,author='原生结构工具'):
    if not name or len(name)>80 or re.search(r'[\\/:*?"<>|\x00-\x1f]',name) or name in ('.','..') or name.endswith(('.', ' ')):
        raise ValueError('组件名称无效')
    data=io.BytesIO(); image=io.BytesIO(); thumbnail(model).save(image,format='PNG')
    with zipfile.ZipFile(data,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr(f'{name}/{name}.napart',xml_bytes(custom_document(model,author)))
        z.writestr(f'{name}/{name}.png',image.getvalue())
    return data.getvalue()

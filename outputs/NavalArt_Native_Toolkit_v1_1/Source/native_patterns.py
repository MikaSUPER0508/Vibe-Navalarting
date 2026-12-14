"""Ellipse offsets and user-template sweeps on actual native 0/701 geometry."""
from __future__ import annotations
import copy
import itertools
import math
import native_core as c


def ellipse_axes(major,minor=None,eccentricity=None):
    if not math.isfinite(major) or major<=0: raise ValueError('半长轴须为正数')
    if eccentricity is not None:
        if not math.isfinite(eccentricity) or not 0<=eccentricity<1: raise ValueError('离心率须满足 0 ≤ e < 1')
        minor=major*math.sqrt(1-eccentricity**2)
    if minor is None or not math.isfinite(minor) or not 0<minor<=major: raise ValueError('须满足半长轴 a ≥ 半短轴 b > 0')
    return major,minor,math.sqrt(max(0,1-(minor/major)**2))


def ellipse_polygon(major,minor,segments,major_axis='z',angle=0):
    if int(segments)!=segments or not 8<=segments<=720: raise ValueError('椭圆分段数须为 8 到 720 的整数')
    ax,az=(minor,major) if major_axis=='z' else (major,minor)
    rr=c.rotation((0,angle,0))
    return [tuple(c.transform((ax*math.sin(i*2*math.pi/segments),0,az*math.cos(i*2*math.pi/segments)),rr)[j] for j in (0,2)) for i in range(int(segments))]


def area(poly):
    return abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(poly,poly[1:]+poly[:1]))/2)


def offset_polygon(poly,distance,check=True):
    """Offset the clockwise convex outside polygon; positive distance points out."""
    lines=[]; normals=[]
    for a,b in zip(poly,poly[1:]+poly[:1]):
        dx,dz=b[0]-a[0],b[1]-a[1]; ll=math.hypot(dx,dz)
        if ll<1e-10: raise ValueError('椭圆分段过短')
        n=(-dz/ll,dx/ll); normals.append(n)
        lines.append(((a[0]+distance*n[0],a[1]+distance*n[1]),(dx,dz)))
    result=[c._line_intersection(*lines[(i-1)%len(poly)],*lines[i]) for i in range(len(poly))]
    if check:
        for i,(a,b) in enumerate(zip(result,result[1:]+result[:1])):
            d=lines[i][1]
            if (b[0]-a[0])*d[0]+(b[1]-a[1])*d[1]<=1e-10: raise ValueError('椭圆内偏移已交叉；请减小厚度、倾角或挡板高度')
        for p in result:
            if any((p[0]-a[0])*n[0]+(p[1]-a[1])*n[1]>1e-7 for (a,_),n in zip(lines,normals)):
                raise ValueError('椭圆内偏移已交叉；请减小厚度、倾角或挡板高度')
    return result


def extrude_quad0(quad,y0,y1,center,material):
    profile=[(p[0],0,p[1]) for p in quad]; pieces=[]
    for a,b,d in c.split_quad_right(profile):
        shift=c.add(center,(0,(y0+y1)/2,0)); a,b,d=[c.add(p,shift) for p in (a,b,d)]
        pieces.append(c.right_wedge0(a,b,d,(0,1,0),lambda _:y1-y0,material))
    return pieces


def make_ellipse(major=4,minor=2.5,eccentricity=None,height=1,thickness=.1,segments=36,
                 lip_height=.3,tilt=25,mode='mixed',radius_reference='maximum',major_axis='z',
                 center=(0,0,0),angle=0,material=None,lip_material=None):
    if int(segments)!=segments: raise ValueError('椭圆分段数须为 8 到 720 的整数')
    major,minor,e=ellipse_axes(major,minor,eccentricity)
    if abs(major-minor)<1e-10*max(1,major):
        result=c.make_ring(major,thickness,height,segments,lip_height,tilt,mode,radius_reference,center,angle,material,lip_material)
        result.info.update(major=major,minor=minor,eccentricity=0)
        return result
    if not all(math.isfinite(v) for v in [height,thickness,lip_height,tilt,*center,angle]) or height<=0 or thickness<=0 or lip_height<0 or abs(tilt)>=80:
        raise ValueError('椭圆高度、厚度及挡板参数无效')
    if mode=='0' and lip_height>0 and abs(tilt)>1e-9:
        raise ValueError('倾斜椭圆挡板请使用混合或701模式；全0号支持直立椭圆')
    material=material or c.Material(); lip_material=lip_material or c.Material('D2AE71')
    specified=ellipse_polygon(major,minor,int(segments),major_axis,angle); dr=lip_height*math.tan(math.radians(tilt))
    base=offset_polygon(specified,-max(0,dr)) if radius_reference=='maximum' else specified
    inner=offset_polygon(base,-thickness); upper=offset_polygon(base,dr); upper_inner=offset_polygon(base,dr-thickness)
    result=[]
    def at(p,y): return (p[0]+center[0],y+center[1],p[1]+center[2])
    for i in range(len(base)):
        j=(i+1)%len(base)
        stages=[('圆环本体',base,inner,base,inner,0,height,material)]
        if lip_height>0: stages.append(('倾斜挡板',base,inner,upper,upper_inner,height,height+lip_height,lip_material))
        for region,bo,bi,to,ti,y0,y1,mat in stages:
            bottom=[bo[i],bo[j],bi[j],bi[i]]; top=[to[i],to[j],ti[j],ti[i]]
            use0=mode=='0' or mode=='mixed' and region=='圆环本体'
            xmls=extrude_quad0(bottom,y0,y1,center,mat) if use0 else [c.quad_sections([at(p,y1) for p in top],[at(p,y0) for p in bottom],mat)]
            result.extend(c.BuiltPart(p,region) for p in xmls)
    major_vector=c.transform((0,0,1) if major_axis=='z' else (1,0,0),c.rotation((0,angle,0)))
    def extent(poly):return max(p[0]*major_vector[0]+p[1]*major_vector[2] for p in poly)
    expected=height*(area(base)-area(inner))+lip_height*((area(base)-area(inner))+(area(upper)-area(upper_inner)))/2
    info=dict(shape='ellipse',major=major,minor=minor,eccentricity=e,major_axis=major_axis,segments=int(segments),height=height,
              lip_height=lip_height,tilt=tilt,thickness=thickness,thickness_direction='inward face-normal offset',mode=mode,
              body_outer_radius=extent(base),body_inner_radius=extent(inner),top_outer_radius=extent(upper),top_inner_radius=extent(upper_inner),
              expected_volume=expected,base_outline=base,inner_outline=inner,top_outline=upper,top_inner_outline=upper_inner,
              radius_reference=radius_reference,center=list(center),angle=angle)
    return c.Model(result,'外倾椭圆' if tilt>0 and lip_height else '内倾椭圆' if tilt<0 and lip_height else '椭圆围板',info).validate()


def template_choices(path):
    _,node=c.read_document(path)
    return [(p.get('instanceId',str(i+1)),p.get('id','?')) for i,p in enumerate(node.findall('part'))]


def _selection(path,part_index):
    _,node=c.read_document(path); parts=node.findall('part')
    if part_index is not None:
        if not 0<=part_index<len(parts): raise ValueError('基准件编号无效')
        parts=[parts[part_index]]
    if not parts or any(p.get('id') not in ('0','701') for p in parts): raise ValueError('基准件目前支持0号和701；其他类型请先单独保存为原生组件')
    return parts


def template_frame(parts,axis='auto'):
    vv=[v for p in parts for v in c.native_mesh(p)[0]]
    if axis=='x': tangent=(1,0,0)
    elif axis=='z': tangent=(0,0,1)
    else:
        # Use the first piece's longer horizontal direction; height must not dominate this fit.
        pts=c.native_mesh(parts[0])[0]; mx=sum(v[0] for v in pts)/len(pts); mz=sum(v[2] for v in pts)/len(pts)
        xx=sum((v[0]-mx)**2 for v in pts); zz=sum((v[2]-mz)**2 for v in pts); xz=sum((v[0]-mx)*(v[2]-mz) for v in pts)
        theta=.5*math.atan2(2*xz,xx-zz); tangent=(math.cos(theta),0,math.sin(theta))
    outward=(-tangent[2],0,tangent[0]); ss=[c.dot(v,tangent) for v in vv]; dd=[c.dot(v,outward) for v in vv]
    anchor=c.add(c.mul(tangent,(min(ss)+max(ss))/2),c.add(c.mul(outward,max(dd)),(0,min(v[1] for v in vv),0)))
    return tangent,outward,anchor,vv


def _hexa(part):
    v,f=c.native_mesh(part)
    if part.get('id')=='701': return v
    d=part.find('data')
    if abs(float(d.get('upCurve',1)))>1e-9 or abs(float(d.get('downCurve',1)))>1e-9:
        raise ValueError('贴合模式支持平直0号和701；曲面0号请使用保形阵列')
    selected=[v[k] for k in [15,9,21,3,39,33,45,27]]
    if abs(abs(c.signed_volume(selected,c.F701))-abs(c.signed_volume(v,f)))>1e-7*max(1,abs(c.signed_volume(v,f))):
        raise ValueError('该0号截面不能用单个701完整表达，请使用保形阵列')
    return selected


def _properties(generated,source):
    for key,value in source.attrib.items():
        if key not in ('id','instanceId','mirroredPartId'): generated.set(key,value)
    for tag in ('color','armor'):
        old=generated.find(tag)
        if old is not None: generated.remove(old)
        if source.find(tag) is not None: generated.append(copy.deepcopy(source.find(tag)))
    for node in source:
        if node.tag not in ('data','vertexData','position','rotation','scale','color','armor'):
            generated.append(copy.deepcopy(node))
    return generated


def make_template_pattern(path,major=4,minor=2.5,eccentricity=None,segments=36,shape='ellipse',method='fit',
                          part_index=0,axis='auto',major_axis='z',center=(0,0,0),angle=0):
    if int(segments)!=segments: raise ValueError('椭圆分段数须为 8 到 720 的整数')
    major,minor,e=ellipse_axes(major,minor,eccentricity)
    if shape=='circle': minor=major; e=0
    poly=ellipse_polygon(major,minor,segments,major_axis,angle)
    parts=_selection(path,part_index); tangent,outward,anchor,vv=template_frame(parts,axis)
    old_ids=[p.get('instanceId') for p in parts]; generated=[]
    if method=='copy':
        source_yaw=math.degrees(math.atan2(tangent[0],tangent[2]))
        for i in range(int(segments)):
            theta=i*2*math.pi/int(segments)
            a,b=(minor,major) if major_axis=='z' else (major,minor)
            target=c.transform((a*math.sin(theta),0,b*math.cos(theta)),c.rotation((0,angle,0)))
            direction=c.transform((a*math.cos(theta),0,-b*math.sin(theta)),c.rotation((0,angle,0)))
            delta=math.degrees(math.atan2(direction[0],direction[2]))-source_yaw; rr=c.rotation((0,delta,0))
            clone_ids={old:str(i*len(parts)+j+1) for j,old in enumerate(old_ids)}
            for j,source in enumerate(parts):
                p=copy.deepcopy(source); pos=tuple(float(source.find('position').get(k,0)) for k in 'xyz')
                newpos=c.add(center,c.add(target,c.transform(c.sub(pos,anchor),rr)))
                angles=tuple(float(source.find('rotation').get(k,0)) for k in 'xyz'); oldr=c.rotation(angles)
                columns=[c.transform(tuple(row[k] for row in oldr),rr) for k in range(3)]; newangles=c.euler_columns(*columns)
                for tag,values in [('position',newpos),('rotation',newangles)]:
                    node=p.find(tag)
                    for k,value in zip('xyz',values): node.set(k,c.fmt(value))
                p.set('instanceId',str(i*len(parts)+j+1))
                if p.get('mirroredPartId') in clone_ids: p.set('mirroredPartId',clone_ids[p.get('mirroredPartId')])
                elif 'mirroredPartId' in p.attrib: del p.attrib['mirroredPartId']
                generated.append(c.BuiltPart(p,'基准件阵列'))
        # Original mirrored scales can legitimately have negative winding; copying preserves them.
        return c.Model(generated,'基准件保形阵列',dict(method=method,major=major,minor=minor,eccentricity=e,segments=int(segments),source_parts=len(parts),shape=shape))
    if method!='fit': raise ValueError('基准件生成方式无效')
    all_s=[c.dot(v,tangent) for v in vv]; full_span=max(all_s)-min(all_s)
    profiles=[]
    for p in parts:
        v=_hexa(p); s=[c.dot(point,tangent) for point in v]
        if max(s)-min(s)<full_span*.6: raise ValueError('贴合模式需要贯穿整段的基准截面；请选择单个零件或使用保形阵列')
        order=sorted(range(8),key=lambda k:s[k]); left,right=order[:4],order[4:]
        profile=[(c.dot(c.sub(point,anchor),outward),point[1]-anchor[1]) for point in v]
        permutation=min(itertools.permutations(right),key=lambda rr:sum((profile[a][0]-profile[b][0])**2+(profile[a][1]-profile[b][1])**2 for a,b in zip(left,rr)))
        canonical=list(profile); ends=[0]*8
        for a,b in zip(left,permutation):
            canonical[a]=canonical[b]=((profile[a][0]+profile[b][0])/2,(profile[a][1]+profile[b][1])/2); ends[b]=1
        profiles.append((p,canonical,ends))
    cache={}
    def at(index,d,y):
        key=round(d,12)
        if key not in cache: cache[key]=offset_polygon(poly,key)
        p=cache[key][index%len(poly)]
        return (center[0]+p[0],center[1]+y,center[2]+p[1])
    for i in range(int(segments)):
        for source,profile,ends in profiles:
            vertices=[at(i+side,d,y) for (d,y),side in zip(profile,ends)]
            if c.signed_volume(vertices,c.F701)<0: vertices=[vertices[k] for k in [1,0,3,2,5,4,7,6]]
            p=_properties(c.hull701(vertices,c.Material()),source); p.set('instanceId',str(len(generated)+1)); generated.append(c.BuiltPart(p,'基准件闭合贴合'))
    return c.Model(generated,'基准件闭合围板',dict(method=method,major=major,minor=minor,eccentricity=e,segments=int(segments),source_parts=len(parts),shape=shape,profile_matching='common mean end profile')).validate()

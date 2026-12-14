from collections import defaultdict
import copy
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

from survey_test import HERE, BASE, PLAN, REF, sha, ng, resolved
from build_v7 import (ANCHOR, HULL, MIRROR, REFLECT, bore_guard, cap_poly, circular_points,
                      ordered_cube, panel_vertices, quality, unit)
from build_v6 import pipe
from sections import source_arrays
from mesh_patch import triangles


OUT = HERE.parent.parent/'outputs/Schlieffen_V7_AnchorTest'
OUTPUT_NAME = '施里芬_船体阶段1_V7_雷暴锚洞试验.na'
FINAL = OUT/OUTPUT_NAME
BLUE = '0E2744'
BASELINE = HERE/'Input_V7.na'
TUBE_LIMIT = 3000


class Trial:
    def __init__(self):
        if not BASELINE.exists():
            with BASELINE.open('xb') as file:
                file.write(BASE.read_bytes())
        self.plan=json.loads(PLAN.read_bytes())
        if sha(BASELINE)!=self.plan['candidate']:
            raise ValueError('The V7 snapshot does not match the verified anchor layout')
        self.parts,self.groups,self.meshes=resolved(BASELINE)
        self.instance=max(map(int,self.parts))+1
        self.new=defaultdict(list)
        self.remove={}
        self.evidence={}

    def add_stock(self,stage,group,kind,center,frame,size,color):
        from rebuild import Build
        return Build.add_stock(self,stage,group,kind,center,frame,size,BLUE)

    def panel(self,stage,v,color=BLUE):
        v=np.round(v,5)
        if not quality(v):
            raise ValueError('Invalid 701 lining cell')
        e=ng.make_vertex_hull(self.instance,v,color,armor=0)
        self.instance+=1
        self.new[stage].append((ANCHOR,e))
        return e.get('instanceId')

    def reset_scope(self,stage,layout):
        local={i:group for group,i in self.plan['added'][stage]}
        position=np.mean(layout['circular_deck_opening'],axis=0)
        for k in ('pipe','circular_mouth','circular_deck_rim'):
            i=layout[k]['instance'];assert i in local and self.parts[i].get('id')=='1148'
            self.remove[i]='V7 pipe, exterior ring or raised deck ring'
        for i,group in local.items():
            part=self.parts[i]
            if part.get('id')!='701':
                continue
            color=part.find('color').get('hex')
            if (group,color)==(ANCHOR,'363D42'):
                self.remove[i]='V7 stacked duct sector'
            if (group,color)==(ANCHOR,'565D60'):
                vertices=self.meshes[i][0]
                # The little deck guide blocks belong to the deck fittings.
                # They have no vertex on the aperture footprint.
                near_deck=np.ptp(vertices[:,1])<.22 and np.linalg.norm((vertices.mean(0)-position)[[0,2]])>1.0
                stern_shoulders=stage=='Stern' and vertices[:,1].mean()<3.5
                if not near_deck and not stern_shoulders:
                    self.remove[i]='V7 flared opening lining'

    def write(self):
        OUT.mkdir(parents=True,exist_ok=True)
        root=ET.parse(BASELINE).getroot();ship=root.find('ship');groups=ship.find('partGroups')
        for p in ship.findall('part'):
            if p.get('instanceId') in self.remove:
                ship.remove(p)
        inserted=[]
        offset=list(ship).index(groups)
        for stage in self.new:
            for group,part in self.new[stage]:
                assert group==ANCHOR
                ship.insert(offset,part);offset+=1;inserted.append(part.get('instanceId'))
        for e in groups:
            ids=e.get('ids').split(',')
            if not any(i in self.remove for i in ids) and e.get('name')!=ANCHOR:
                continue
            keep=[i for i in ids if i not in self.remove]
            if e.get('name')==ANCHOR:
                keep.extend(inserted)
            e.set('ids',','.join(keep))
            if e.get('primary') not in keep:
                e.set('primary',keep[0])
        ship.set('description','施里芬 V7 · 雷暴式锚洞试验')
        ET.indent(root,space='  ')
        ET.ElementTree(root).write(FINAL,encoding='utf-8',xml_declaration=True)
        count=len(ship.findall('part'))
        assert count<=TUBE_LIMIT
        return count


def bore_frame(center,axis):
    x=unit(np.array([1.,0.,0.])-axis*axis[0]);z=np.cross(x,axis)
    return np.column_stack((x,z))


def actual_outer_ring(part,center,axis):
    from build_v6 import pipe_mesh
    v,_=pipe_mesh(part); zz=(v-center)@axis
    vv=v[abs(zz)<.0001]
    r=np.linalg.norm(vv-center,axis=1)
    ring=vv[abs(r-r.max())<.00002]
    return np.unique(ring.round(7),axis=0)


def radial_ordinate(angle,coordinates):
    n=np.array([math.cos(angle),math.sin(angle)])
    tangent=np.array([-n[1],n[0]])
    y=coordinates[:,:2]@tangent
    intersections=[]
    for i,j in enumerate(np.roll(np.arange(len(y)),-1)):
        if abs(y[i])<2.e-9 and coordinates[i,:2]@n>0:
            intersections.append(coordinates[i])
        if y[i]*y[j]<-1.e-18:
            s=y[i]/(y[i]-y[j]);p=coordinates[i]+s*(coordinates[j]-coordinates[i])
            if p[:2]@n>0:
                intersections.append(p)
    if not intersections:
        raise ValueError('Non-star-shaped perimeter in the tube frame')
    return max(intersections,key=lambda p:p[:2]@n)


def annulus(trial,stage,edge,part,center,axis,inward):
    uv=bore_frame(center,axis);frame=np.column_stack((uv,axis))
    local=(np.asarray(edge)-center)@frame
    angles=np.mod(np.arctan2(local[:,1],local[:,0]),2*np.pi)
    order=np.argsort(angles);angles=angles[order];local=local[order]
    actual=(actual_outer_ring(part,center,axis)-center)@frame
    actual=actual[np.argsort(np.arctan2(actual[:,1],actual[:,0]))]
    nodes=[]
    for k,a in enumerate(angles):
        b=angles[k+1] if k+1<len(angles) else angles[0]+2*np.pi
        n=max(1,math.ceil((b-a)/math.radians(53.)))
        nodes.extend(np.linspace(a,b,n,endpoint=False))
    outer=np.array([radial_ordinate(a,local) for a in nodes])@frame.T+center
    inner=np.array([radial_ordinate(a,actual) for a in nodes])@frame.T+center
    ids=[]
    for i,j in enumerate(np.roll(np.arange(len(inner)),-1)):
        plate=np.array([outer[i],outer[j],inner[j],inner[i]])
        v=panel_vertices(plate,inward*.104)
        if v is not None:
            ids.append(trial.panel(stage,v))
        else:
            for face in triangles([plate]):
                solid=panel_vertices(face,inward*.125)
                if solid is None:
                    raise ValueError(f'{stage} could not close an aperture panel')
                ids.append(trial.panel(stage,solid))
    return dict(outer=outer.tolist(),inner=inner.tolist(),parts=ids)


def deck_edge(ref):
    old=np.asarray(ref['circular_deck_opening']);center=old.mean(0)
    plane=np.linalg.lstsq(np.c_[old[:,0],old[:,2],np.ones(len(old))],old[:,1],rcond=None)[0]
    radius=np.linalg.norm((old-center)[:,[0,2]],axis=1).max()/math.cos(math.pi/8)+.006
    edge=circular_points(center,np.array([0.,1.,0.]),radius,8)
    edge[:,1]=np.c_[edge[:,0],edge[:,2],np.ones(len(edge))]@plane-.012
    return edge


def aperture_face(trial,stage,ref,tube_part,a,axis):
    outer_old=ref['circular_mouth'];p,c=np.array(outer_old['endpoints_m']);normal=unit(c-p)
    d=outer_old['diameter_m'];n=8
    lip=pipe(trial,stage,p,c,d)
    front=p+normal*.031;back=a+axis*.00001
    front_inner=circular_points(front,normal,d*.45/math.cos(math.pi/n)+.005,n)
    front_outer=circular_points(front,normal,d*.5+.047,n)
    rear_actual=actual_outer_ring(tube_part,a,axis)
    rear_basis=bore_frame(a,axis)
    ordered=rear_actual[np.argsort(np.mod(np.arctan2((rear_actual-a)@rear_basis[:,1],(rear_actual-a)@rear_basis[:,0]),2*np.pi))][::3]
    rear_inner=ordered.copy();rear_outer=back+(ordered-a)*(1.+.064/np.linalg.norm(ordered[0]-a))
    fdir=np.asarray([unit(q-front) for q in front_inner]);rdir=np.asarray([unit(q-a) for q in rear_inner]);
    base=np.arange(n)
    options=[np.roll(order,k) for k in range(n) for order in (base,base[::-1])]
    align=max(options,key=lambda order:float((fdir*rdir[order]).sum()))
    rear_inner=rear_inner[align];rear_outer=rear_outer[align];rdir=rdir[align]
    guard=bore_guard(a,a+axis*.60,ref['pipe']['diameter_m']*.405)
    ids=[]
    for i,j in enumerate(np.roll(np.arange(n),-1)):
        f=np.array([front_inner[i],front_inner[j],front_outer[j],front_outer[i]])
        g=np.array([rear_inner[i],rear_inner[j],rear_outer[j],rear_outer[i]])
        made=None
        for k in range(4):
            try:
                v=ordered_cube([cap_poly(np.roll(f,k,axis=0)),cap_poly(np.roll(g,k,axis=0))])
            except ValueError:
                continue
            if quality(np.round(v,5)) and guard(v):
                made=v;break
        if made is None:
            width=unit(fdir[i]+fdir[j]+rdir[i]+rdir[j])*.095
            made=panel_vertices(np.array([front_inner[i],front_inner[j],rear_inner[j],rear_inner[i]]),width,guard)
        if made is None:
            raise ValueError(f'{stage} cannot close wide socket sector {i}')
        ids.append(trial.panel(stage,made,'34474F'))
    return dict(outer=front_outer.tolist(),inner=rear_inner.tolist(),parts=ids),lip


def build_site(trial,stage,ref):
    a,b=np.asarray(ref['pipe']['endpoints_m']);axis=unit(b-a)
    radius=ref['pipe']['diameter_m']*.5
    tube=pipe(trial,stage,a,b,radius*2)
    e=trial.new[stage][-1][1]
    side,lip=aperture_face(trial,stage,ref,e,a,axis)
    upper=annulus(trial,stage,deck_edge(ref),e,b,axis,-axis)
    return dict(pipe=tube,lip=lip,mouth=ref['mouth'],exit=ref['circular_deck_opening'],outside=side,deck=upper)


def mirror_site(trial,r):
    stage='BowL';a,b=np.array(r['pipe']['endpoints_m'])*REFLECT
    tube=pipe(trial,stage,a,b,r['pipe']['diameter_m'])
    x,y=np.array(r['lip']['endpoints_m'])*REFLECT
    lip=pipe(trial,stage,x,y,r['lip']['diameter_m'])
    parts={}
    for _,p in trial.new['BowR']:
        if p.get('id')=='701':
            v,_=ng.mesh(p);parts[p.get('instanceId')]=trial.panel(stage,(v*REFLECT)[MIRROR],p.find('color').get('hex'))
    out=dict(pipe=tube,lip=lip,mouth=(np.asarray(r['mouth'])*REFLECT).tolist(),exit=(np.asarray(r['exit'])*REFLECT).tolist())
    for label in ('outside','deck'):
        out[label]={k:(np.asarray(v)*REFLECT).tolist() if k in ('outer','inner') else [parts[i] for i in v]
                    for k,v in r[label].items()}
    return out,parts


def main():
    trial=Trial();r=trial.plan['regions']
    for stage,ref in r.items():
        trial.reset_scope(stage,ref)
    star=build_site(trial,'BowR',r['BowR']);port,mirror=mirror_site(trial,star)
    stern=build_site(trial,'Stern',r['Stern'])
    data=dict(baseline_sha256=sha(BASELINE),reference_sha256=sha(REF),reference_pipes=['11897','11970','12043'],
              removed=trial.remove,added={k:[e.get('instanceId') for _,e in v] for k,v in trial.new.items()},
              stations={'BowR':star,'BowL':port,'Stern':stern},mirror=mirror)
    data['parts']=trial.write();data['sha256']=sha(FINAL)
    (HERE/'Construction.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    print('Trial',data['parts'],'removed',len(data['removed']),'added',[len(ids) for ids in data['added'].values()])


if __name__=='__main__':
    main()

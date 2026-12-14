import copy
import json
import xml.etree.ElementTree as ET
from model import *
from analyze_anchor import anchor_ids,slice_native


COLOR='323232'
BLACK,KEEP_EQUIPMENT,SURROUND=anchor_ids()

def native_triangles(ids):
    return np.concatenate([actual_mesh(ORIGINAL[i])[0][actual_mesh(ORIGINAL[i])[1]] for i in ids])


def x_crossings(points,triangles, side=1):
    """All X intersections of the real meshes for each (Y,Z) query."""
    points=np.asarray(points);tz=triangles[:,:,[1,2]]
    safe=np.where(np.max(tz[:,:,0],axis=1)>=points[:,0].min())[0]
    nearest=np.full(len(points),np.inf);farthest=np.full(len(points),-np.inf)
    for ti in safe:
        t=tz[ti];a,b,c=t
        e1,e2=b-a,c-a
        denominator=e1[0]*e2[1]-e1[1]*e2[0]
        if abs(denominator)<1e-10:continue
        mn=t.min(0);mx=t.max(0)
        which=np.flatnonzero(np.all((points>=mn-1e-8)&(points<=mx+1e-8),axis=1))
        local=points[which]-a
        u=(local[:,0]*e2[1]-local[:,1]*e2[0])/denominator
        v=(e1[0]*local[:,1]-e1[1]*local[:,0])/denominator
        inside=(u>=-1e-8)&(v>=-1e-8)&(u+v<=1+1e-8)
        w=which[inside]
        xs=triangles[ti,:,0]
        x=side*(xs[0]+u[inside]*(xs[1]-xs[0])+v[inside]*(xs[2]-xs[0]))
        nearest[w]=np.minimum(nearest[w],x)
        farthest[w]=np.maximum(farthest[w],x)
    return nearest,farthest


def right_side_section(z):
    q=np.clip(z,102.50028,106.99972)
    source_surfaces=[slice_native(actual_mesh(ORIGINAL[i]),q) for i in BLACK]
    filled=with_closed_seams(union_all(source_surfaces,grid_size=GRID),.0004)
    return max(polygon_parts(filled),key=lambda g:g.area)


def max_x_at(poly,y):
    cut=poly.intersection(LineString([(0,y),(6,y)]))
    if cut.is_empty:
        return None
    return float(cut.bounds[2])


def freeform_payload(rings, reference):
    payload=copy.deepcopy(reference)
    positions=np.concatenate(rings)
    center=(positions.max(0)+positions.min(0))*.5
    scale=np.maximum(np.ptp(positions,axis=0),[.1,.1,.1])
    # Local positions stay in normalized model space. This is the native
    # formatVersion=5 ring/circumference representation used in Altfater.
    width=len(rings[0])
    sem=['None']*width
    sem[0],sem[width//2-1],sem[width//2],sem[-1]=['RightDeckEdge','RightBottomEdge','LeftBottomEdge','LeftDeckEdge']
    columns=[{'id':k+1,'mirrorColumnId':width-k,'semantic':s} for k,s in enumerate(sem)]
    shape={'axisScale':dict(zip('xyz',scale.tolist())),'columns':columns,'rings':[],
           'nextPointId':len(positions)+1,'nextRingId':len(rings)+1,'nextColumnId':width+1}
    for r,ring in enumerate(rings):
        pts=[]
        for k,q in enumerate((ring-center)/scale):
            pts.append(dict(id=r*width+k+1,modelPosition=dict(zip('xyz',np.round(q,8).tolist())),
                            longitudinalCorner=r in (0,len(rings)-1),
                            circumferentialCorner=k in [0,width//2-1,width//2,width-1],isFixed=False))
        shape['rings'].append(dict(id=r+1,points=pts))
    payload['shape']=shape
    payload['edit']['mirrorEnabled']=True
    for kind in ('deck','side','waterline','bottom'):
        payload['appearance'][kind+'Paint']=dict(color=dict(r=50/255,g=50/255,b=50/255,a=1),
                                                 specularLevel=1,isLight=False,deckType='None')
    payload['appearance']['waterlineLowerY']=-.01
    payload['appearance']['waterlineUpperY']=.01
    payload['collision']=dict(zSegments=6,yLayers=4,mergeAdjacent=True)
    payload['armor']=dict(baseMillimetres=5.,nextRegionId=1,deckPresetRoleId=-1,beltPresetRoleId=-1,regions=[])
    return center,payload


def build_anchor(edit):
    _,alt=load(D/'altfatter_reference.na')
    proto=alt[1908]
    info=json.loads(proto.findtext('./advancedHullDesign/payload'))
    blue=native_triangles(SURROUND)
    # Shared longitudinal stations at the actual recessed-panel joints,
    # plus crown/shank stations. No upper openings are bridged between sides.
    stations=np.array([102.49998,102.87,103.24,103.59975,103.81,104.02,104.1748,104.37,104.56,
                      104.75015,104.94,105.1334,105.3252,105.44,105.5166,105.72,105.9001,106.0835,106.26675,
                      106.45,106.63345,106.817,107.00002])
    pct=[0,.045,.09,.16,.26,.39,.54,.70,.84,1]
    rings=[];notes=[]
    for j,z in enumerate(stations):
        p=right_side_section(z)
        attic=p.bounds[3]
        # The lower boundaries of the old painted 701 pieces jump between
        # horizontal tiers. Interpolating those paint joints as if they were
        # separate geometric stations gives a ripple. Carry a stable band
        # below the recess instead, buried entirely behind the real blue skin.
        base=5.431+.030*(z-102.5)
        ys=attic-(attic-base)*np.array(pct)
        q=np.c_[ys,np.full(len(ys),z)]
        _,blue_end=x_crossings(q,blue)
        rail=[]
        for k,y in enumerate(ys):
            x=max_x_at(p,min(attic-.00002,y))
            if x is None:
                if np.isfinite(blue_end[k]):
                    x=blue_end[k]-.022
                else:
                    yy=max(p.bounds[1]+.00002,y)
                    x=max_x_at(p,yy)-.04
            elif np.isfinite(blue_end[k]) and blue_end[k]>x-.015 and y<6.1:
                x=min(x,blue_end[k]-.017)
            assert x>1.,(z,y,x)
            # The inner fluke overlaps the old black lining in this small
            # patch. A single broad relief avoids isolated dents at individual
            # control vertices and leaves the adjoining blue shell in place.
            relief=.091*np.exp(-((z-105.44)/.23)**2-((y-6.60)/.27)**2)
            x-=relief
            rail.append([x,y,z])
        rail=np.asarray(rail)
        left=rail[::-1]*np.array([-1,1,1])
        rings.append(np.concatenate([rail,left]))
        notes.append(dict(z=float(z),top_y=float(attic),bottom_y=float(rail[-1,1]),
                          half_widths=rail[:,0].tolist()))
    center,payload=freeform_payload(rings,info)
    new=ET.Element('part',id='1669',ignorePhysics='true')
    dh=ET.SubElement(new,'advancedHullDesign',formatVersion='5')
    ET.SubElement(dh,'payload').text=json.dumps(payload,separators=(',',':'))
    ET.SubElement(new,'position',**{k:fmt(q) for k,q in zip('xyz',center)})
    ET.SubElement(new,'rotation',x='0',y='0',z='0')
    ET.SubElement(new,'scale',x='1',y='1',z='1')
    ET.SubElement(new,'color',hex=COLOR,gloss='0')
    ET.SubElement(new,'armor',value='5')
    members=edit.memberships(BLACK)
    edit.remove(BLACK,'dark_anchor_liner')
    ix=edit.append(new,'dark_anchor_liner_1669',members)
    return dict(removed_dark_701=BLACK,new_1669=ix,position_unchanged_equipment=KEEP_EQUIPMENT,
                group_memberships=members,ring_stations=notes,column_count=len(rings[0]),color=COLOR,
                origin_control_sample='Altfater instance 1908, formatVersion 5',
                measured_fluke_relief_center_yz=[6.60,105.44],
                hull_and_outer_trim_outside_black_scope_preserved=True)

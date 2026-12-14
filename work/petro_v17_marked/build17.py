from geom17 import *
from build16 import pieces
from bearing import section
from layout import mask,axis,passages
from shapely.geometry import LineString

class Editor17(Edit):
    def __init__(self):
        self.root,self.by=load(D/'input.na')
        self.ship=self.root.find('ship')
        self.next_id=max(max(self.by),max(original))+1
        self.original_groups=groups(self.root)
        self.group_add=defaultdict(list)
        self.removed={}
        self.changed={}
        self.added={}

def set_vec(e,tag,values):
    for k,v in zip('xyz',values):
        e.find(tag).set(k,fmt(v))

def hex_color(e,value):
    e.find('color').set('hex',value)

def stock0(center,dimensions,template,curvature=0,yaw=0):
    width,height,length=dimensions
    e=ng.make_round_hull(1,[0,0,-length/2],width/2,[0,0,length/2],width/2,decimals=7)
    data=e.find('data')
    for key,val in [('height',height),('upCurve',curvature),('downCurve',curvature)]:
        data.set(key,fmt(val))
    set_vec(e,'position',center)
    set_vec(e,'rotation',[0,yaw,0])
    return armor_and_paint(template,e)

def paint_style():
    return next(e for i,e in current.items() if i in b16['floors'][0]['finish'] and color(e)=='503435')

def overlay(ed,shape,y,template,why,group):
    wanted=shape.simplify(.00025,preserve_topology=True)
    return [ed.append(p,why,group) for p in pieces(wanted,y,y+.010,template)]

def paint_red_and_convert_yellow(ed):
    red=[i for i in marks['FF0000'] if i in original and color(original[i])!='FF0000']
    assert red==list(range(16027,16033))
    y=6.3255
    fill=closed([flat_top(ed.by[i],y) for i in red])
    finish=closed([flat_top(ed.by[i],y+.01) for i in b16['floors'][0]['finish'] if i in ed.by])
    gap=fill.difference(finish).difference(mask(y))
    out=overlay(ed,gap,y,paint_style(),'marked_red_floor',ed.memberships(red))
    for i in red:
        p=copy.deepcopy(ed.by[i]);hex_color(p,color(original[i]));ed.replace(i,p,'restore_marked_red_wall_color')
    yellow=[i for i,e in current.items() if color(e)=='D9AE2E' and color(original[i])!='D9AE2E']
    assert yellow==[16075]
    i=yellow[0];lo,hi=bounds(ed.by[i])
    replaced=stock0((hi+lo)*.5,hi-lo,ed.by[i]);hex_color(replaced,color(original[i]))
    ed.replace(i,replaced,'yellow_exact_type0_box')
    return dict(red=red,red_floor_added=out,red_footprint_m2=fill.area,red_floor_fill_m2=gap.area,yellow=yellow)

def deck_surface(parts,y,rows):
    return closed([flat_top(parts[i],y+.01) for i in rows if i in parts and parts[i].get('id') in ('0','701')])

def blue_rails(ed):
    ids=[15654,15663,15664,15665,16360,16361]
    assert set(ids)=={i for i in marks['0000FF'] if i in original and color(original[i])!='0000FF'}
    y=17.5755
    floor_ids=next(s['finish'] for s in b16['floors'] if s['y']==y)
    deck=deck_surface(ed.by,y,floor_ids)
    axes={i:axis(ed.by[i]) for i in ids}
    # Following the existing side runs, shorten only the very small end miters.
    nodes=np.array([axes[16360][1],axes[16360][0],[-2.423,-13.653],
                    [2.423,-13.653],[2.50,-13.721],axes[15663][0],axes[16361][1]])
    from shapely.ops import nearest_points
    safe=deck.buffer(-.024)
    nodes=np.array([nearest_points(Point(pt),safe)[1].coords[0] for pt in nodes])
    meta=[]
    for i,a,b in zip([16360,15654,15665,15664,15663,16361],nodes[:-1],nodes[1:]):
        d=b-a;length=np.linalg.norm(d);n=d/length
        typ=803 if length>3.2 else 801 if length>1.55 else 800
        e=copy.deepcopy(ed.by[16349 if typ==803 else 16350]);e.set('id',str(typ))
        midpoint=(a+b)/2
        set_vec(e,'position',[midpoint[0],y+.009,midpoint[1]])
        set_vec(e,'rotation',[0,math.degrees(math.atan2(n[0],n[1]))%360,0])
        set_vec(e,'scale',[1,1/1.05,length/{800:1,801:2,803:5}[typ]])
        ed.replace(i,e,'marked_blue_native_rail')
        meta.append(dict(id=i,type=typ,a=a,b=b,height=1))
    return meta

def slab_at(ed,y,zone,wanted,reason):
    f=next(r for r in b16['floors'] if r['y']==y)
    tpl=paint_style()
    structural=set(f['slab'])|set(f['finish'])
    roof=[];rising=[]
    for i,e in ed.by.items():
        if e.get('id') not in ('0','701') or i in structural:continue
        lo,hi=bounds(e)
        if hi[1]<y-.0001 or lo[1]>y+.0001 or hi[2]<zone.bounds[1] or lo[2]>zone.bounds[3] or hi[0]<zone.bounds[0] or lo[0]>zone.bounds[2]:continue
        if abs(hi[1]-y)<.00015:
            roof.append(flat_top(e,y))
        elif hi[1]>y+.03 and lo[1]<y+.01:
            rising.append(footprint(e))
    inside=wanted.intersection(zone).difference(closed(rising)).difference(mask(y))
    layers=[]
    for key,y0,y1,desired in [('slab',y-.05,y,inside.difference(closed(roof))),('finish',y,y+.01,inside)]:
        before=[i for i in f[key] if i in ed.by]
        touched=[i for i in before if footprint(ed.by[i]).intersection(zone).area>1e-7]
        for i in touched:
            old=ed.by[i];section=footprint(old).difference(zone)
            allparts=pieces(section,y0,y1,old)
            if allparts:
                ed.replace(i,allparts.pop(0),reason+'_edge')
                for p in allparts:ed.append(p,reason+'_edge',ed.memberships([i]))
            else:
                ed.remove([i],reason+'_old')
        style=ed.by.get(f[key][0],current[f[key][0]])
        if key=='finish':style=tpl
        ids=[ed.append(p,reason+'_'+key,ed.memberships(before)) for p in pieces(desired,y0,y1,style)]
        layers.append(dict(layer=key,area=desired.area,ids=ids,old=touched))
    return layers

def bridge_outer():
    # Drawn from OBJ section planes at 13.35, 14.34 and 15.121 m.
    return [(13.0255,2.8905,15.8715,1.4385,17.9445),
            (14.3255,2.8905,15.8715,1.4385,17.9445),
            (14.3255,2.991,15.903,1.491,18.045),
            (15.2255,2.991,16.2015,1.491,18.3435),
            (15.3255,2.991,16.2015,1.491,18.3435)]

def bridge(ed):
    holder=current[16151];membership=ed.memberships([16151,16152])
    # Keep the stair-side room to Z=13.005 and construct forward bulkhead in three tiers.
    def rings(record):
        y,x,z,xf,zf=record
        return [np.array([[-x,y,13.005],[x,y,13.005],[x,y,z],[-x,y,z]]),
                np.array([[-x,y,z],[x,y,z],[xf,y,zf],[-xf,y,zf]])]
    plans=bridge_outer()
    body=[prism([[-2.991,10.545],[2.991,10.545],[2.991,13.005],[-2.991,13.005]],13.0255,15.3255,holder)]
    for a,b in [(0,1),(2,3),(3,4)]:
        body.extend(solid_between(x,y,holder) for x,y in zip(rings(plans[a]),rings(plans[b])))
    ed.replace(16151,body[0],'bridge_aft_connection')
    ed.replace(16152,body[1],'bridge_obj_lower')
    body_ids=[16151,16152]+[ed.append(p,'bridge_obj_outline',membership) for p in body[2:]]
    q=ranked[0]
    selected=q[(q[:,:,1].min(1)>14.625)&(q[:,:,1].max(1)<14.926)&(q[:,:,2].min(1)>16.1)&(np.ptp(q[:,:,1],axis=1)>.27)]
    from study import split_components
    window_ids=[]
    for subset in split_components(selected):
        if len(subset)!=8:continue
        v=np.unique(np.round(selected[subset].reshape(-1,3),5),axis=0);y0=v[:,1].min();y1=v[:,1].max()
        side=np.sign(v[:,0].mean()) if abs(v[:,0].mean())>1.5 else 0
        normal=np.array([side*2.142,.0,1.5]) if side else np.array([0.,0.,1.])
        normal/=np.linalg.norm(normal)
        base=[];top=[]
        for y,dest in ((y0,base),(y1,top)):
            points=v[abs(v[:,1]-y)<.001]
            points=points[np.argsort(points@normal)[-2:]]
            points=points[np.argsort(points[:,0])]
            f=(y-plans[2][0])/(plans[3][0]-plans[2][0])
            zz=plans[2][4]+f*(plans[3][4]-plans[2][4])
            if side:
                points[:,2]=zz-(abs(points[:,0])-1.491)*(18.045-15.903)/(2.991-1.491)
            else:points[:,2]=zz
            a,b=points
            dest.extend([a-.009*normal,b-.009*normal,b+.013*normal,a+.013*normal])
        p=solid_between(np.array(base),np.array(top),holder);hex_color(p,'586975')
        window_ids.append(ed.append(p,'bridge_window_face',membership))
    assert len(window_ids)==7
    for first,second,y in [(16131,16132,10.8255),(16133,16134,10.8255),(16143,16144,13.0755)]:
        a=ed.by[first];b=ed.by[second]
        bounds_a=bounds(a);bounds_b=bounds(b)
        av=ng.mesh(a)[0];bv=ng.mesh(b)[0]
        z0=av[:,2].min();z1=bv[:,2].max()
        back=av[np.abs(av[:,2]-z0)<.00003,0]
        fore=bv[np.abs(bv[:,2]-z1)<.00003,0]
        ring=[[min(back),z0],[max(back),z0],[max(fore),z1],[min(fore),z1]]
        ed.replace(second,prism(ring,min(bounds_a[0][1],bounds_b[0][1]),y,b),'closed_bridge_rim_seam')
        ed.remove([first],'merged_bridge_rim_sliver')
    # The ledge below the pilothouse is the exposed lip of the exterior shell.
    exterior=box(-3.20,15.30,3.20,18.55)
    floors={'13.0755':slab_at(ed,13.0755,exterior,Polygon(),'unpainted_bridge_shell_ledge')}
    deck=Polygon([[-3.3915,15.12],[3.38762,15.12],[3.38698,16.32008],
                  [1.69395,18.72734],[-1.69395,18.72734],[-3.3915,16.30574]])
    floors['15.3255']=slab_at(ed,15.3255,box(-3.52,15.12,3.52,18.84),deck,'director_walkable_deck')
    return dict(shell=body_ids,windows=window_ids,decks=floors,sections=plans)

def tidy_landings(ed):
    # At the 15.3255 m stair opening, the two opposite returns appeared as
    # detached paper-thin posts after the adjoining ends were removed.
    removed=[15601,15636]
    for i in removed:ed.remove([i],'detached_platform_return')
    ids=[16916,16917,16922,16925,16927,16929,16930,16934]
    y0=17.5755;y1=19.2755
    region=closed([footprint(ed.by[i]) for i in ids],.0006)
    from layout import LANDINGS
    clearance=union_all([g for j,seq in LANDINGS.items() for y,g in seq if abs(y-y0)<.0001]+[mask(y0)])
    reference=max((s for s in section_from_tris(ranked[0],18.12) if 6<s.bounds[1]<9 and s.bounds[3]>12),key=lambda s:s.area)
    # Match the outer facets more closely while keeping the intentional setback
    # around the stair door and the adjacent connection at Z=12.735.
    flat=reference.simplify(.001).intersection(region.buffer(.012,join_style=2))
    flat=flat.intersection(box(-2,7.49,2,12.735)).difference(clearance).simplify(.001)
    assert region.symmetric_difference(flat).area<.070
    parts=pieces(flat,y0,y1,ed.by[ids[0]])
    new=[]
    for n,p in enumerate(parts):
        if n<len(ids):ed.replace(ids[n],p,'flush_stair_landing_wall');new.append(ids[n])
        else:new.append(ed.append(p,'flush_stair_landing_wall',ed.memberships(ids)))
    if len(parts)<len(ids):ed.remove(ids[len(parts):],'consolidated_stair_landing_wall')
    return dict(removed_returns=removed,landing_before=ids,landing_after=new)

def main():
    assert sha(source)==sha(D/'input.na')
    assert sha(b16['obj']['path'])==b16['obj']['sha256']
    edit=Editor17()
    colored=paint_red_and_convert_yellow(edit)
    rails=blue_rails(edit)
    shell=bridge(edit)
    landing=tidy_landings(edit)
    result=edit.finish(D/'candidate.na')
    result.update(previous_count=len(current),input_sha256=sha(D/'input.na'),input=str(source),
                  obj=b16['obj'],colored=colored,rails=rails,bridge=shell,landing=landing)
    report_json('build17.json',result)
    print('V17',len(current),result['updated_count'],result['candidate_sha256'],colored,len(shell['windows']),landing)

if __name__=='__main__':main()


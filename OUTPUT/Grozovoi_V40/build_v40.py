from collections import defaultdict
from copy import deepcopy
from pathlib import Path
import json
import sys

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'Grozovoi_V39'))
from build_v39 import B, ET, N, OBJ, SOURCE as OLD_SOURCE, UPPER, STEEL, HULL, box, components, digest, group_ids, horizontal_quad, mast_end, mount_ladder, normal, np, obj, read, write_json
from shapely import get_parts, set_precision, union_all
from shapely.geometry import LineString, Point, Polygon, box as rectangle

SOURCE=OLD_SOURCE.with_name('Grozovoi_V39.na')
BASE=D/'input_live_V39.na'
MODEL=D/'Grozovoi_V40.na'
TITLE='Grozovoi V40 | Deck access, masts and aerials'
WIRE='3D454C'


class Edit:
    def __init__(self):
        self.root,self.ship,self.parts=read(BASE)
        self.groups=group_ids(self.ship)
        self.next_id=max(self.parts)+1
        self.changes={}
        self.additions={}
        self.removed={}

    def memberships(self,i):
        return [k for k,ids in self.groups.items() if i in ids]

    def put(self,part,label,groups=(UPPER,),i=None):
        if i is None:
            i=self.next_id
            self.next_id+=1
            self.ship.insert(0,part)
            for group in groups:
                self.groups[group].append(i)
            self.additions[i]=label
        else:
            old=self.parts[i]
            self.ship.insert(list(self.ship).index(old),part)
            self.ship.remove(old)
            self.changes[i]=label
        part.set('instanceId',str(i))
        self.parts[i]=part
        return i

    def remove(self,i,label):
        self.ship.remove(self.parts.pop(i))
        for k in self.memberships(i):
            self.groups[k].remove(i)
        self.removed[i]=label

    def export(self):
        for g in self.ship.findall('partGroups/group'):
            g.set('ids',','.join(map(str,self.groups[g.get('name')])))
        self.ship.set('description',TITLE)
        ET.indent(self.root,space='  ')
        ET.ElementTree(self.root).write(MODEL,encoding='utf-8',xml_declaration=True)


def profile(v):
    return Polygon(B.sh.convex_hull(B.sh.MultiPoint(v[:,[0,2]]))).simplify(.0000002)


def z_cells(poly):
    poly=poly.simplify(.0000005,preserve_topology=True)
    vertices=np.asarray(B.sh.get_coordinates(poly))
    zc=np.unique(vertices[:,1].round(7))
    for lo,hi in zip(zc,zc[1:]):
        if hi-lo<1e-6:
            continue
        samples=[]
        for u in (.25,.75):
            z=lo+(hi-lo)*u
            sliced=poly.intersection(LineString([(poly.bounds[0]-1,z),(poly.bounds[2]+1,z)]))
            samples.append(sorted((p.bounds[0],p.bounds[2]) for p in get_parts(sliced) if p.length>1e-7))
        assert len(samples[0])==len(samples[1]),(lo,hi,samples)
        for a,b in zip(*samples):
            a,b=np.array(a),np.array(b)
            rear,front=1.5*a-.5*b,1.5*b-.5*a
            rear,front=rear.round(8),front.round(8)
            for end in (rear,front):
                if end[1]-end[0]<1e-7:
                    end[:]=end.mean()
            if (hi-lo)*np.ptp([*rear,*front])>1e-9:
                yield [[rear[0],lo],[rear[1],lo]],[[front[0],hi],[front[1],hi]]


FLOORS=[
    ('midfront4','midfront22',8.3355,8.185,14.405),
    ('midfront0','midfront21',10.5455,10.44,14.405),
    ('midfront2','midfront20',15.792,15.642,14.423),
    ('midfront31','midfront19',22.0185,21.819,13.065),
    ('midfront29','midfront18',24.1335,24.033,12.829),
    ('midback4','midback24',15.2865,15.1875,-19.667),
    ('midback8','midback23',18.5145,18.315,-19.739),
]


def cut_decks(edit,c):
    deck_ids=[i for i in edit.groups[UPPER]+edit.groups['Deck'] if edit.parts[i].get('id')=='701']
    initial={i:N.mesh(edit.parts[i])[0] for i in set(deck_ids)}
    logs=[]
    for source,rim,y,low,z in FLOORS:
        t=c[source]
        survey_y=10.4955 if source=='midfront0' else y
        top=t[np.max(np.abs(t[:,:,1]-survey_y),axis=1)<.0011]
        outlines=B.outline(top)
        p=next(Polygon(r) for outline in get_parts(outlines) for r in outline.interiors if Polygon(r).covers(Point(0,z)))
        aperture=rectangle(*np.round(p.bounds,6))
        groups=defaultdict(list)
        for i,v in initial.items():
            lo,hi=v.min(0),v.max(0)
            if not (lo[1]>=low-.0004 and hi[1]<=y+.0004 and hi[1]-lo[1]>.020 and np.all((abs(v[:,1]-lo[1])<2e-6)|(abs(v[:,1]-hi[1])<2e-6))):
                continue
            x0,z0,x1,z1=aperture.bounds
            if hi[0]<x0 or lo[0]>x1 or hi[2]<z0 or lo[2]>z1:
                continue
            a=Polygon(B.sh.MultiPoint(v[np.abs(v[:,1]-hi[1])<2e-6][:,[0,2]]).convex_hull)
            b=Polygon(B.sh.MultiPoint(v[np.abs(v[:,1]-lo[1])<2e-6][:,[0,2]]).convex_hull)
            if a.intersection(aperture).area<1e-8:
                continue
            assert a.symmetric_difference(b).area<.00003,(i,lo,hi)
            old=edit.parts[i]
            style=(round(lo[1],6),round(hi[1],6),tuple(edit.memberships(i)),
                   tuple(sorted(old.find('color').attrib.items())),tuple(sorted(old.find('armor').attrib.items())),
                   tuple(sorted((k,v) for k,v in old.attrib.items() if k!='instanceId')))
            groups[style].append((i,a))
        assert groups,(source,aperture.bounds)
        after_ids=[]
        for (base,top,member,color,armor,attrs),items in groups.items():
            prior=union_all([set_precision(a,1e-7) for _,a in items])
            kept=prior.difference(aperture)
            # Preserve the whole existing deck profile outside the surveyed OBJ opening.
            parts=[]
            for segment in get_parts(kept):
                if segment.area<=1e-9:
                    continue
                for aft,fore in z_cells(segment):
                    part=horizontal_quad(aft,fore,base,top,dict(color)['hex'])
                    part.attrib.update(dict(attrs))
                    if 'ignorePhysics' not in dict(attrs):
                        part.attrib.pop('ignorePhysics',None)
                    for tag,settings in (('color',color),('armor',armor)):
                        part.find(tag).attrib.clear()
                        part.find(tag).attrib.update(dict(settings))
                    parts.append(part)
            actual=union_all([profile(N.mesh(part)[0]) for part in parts])
            gap=actual.symmetric_difference(kept).area
            assert gap<.000025,(source,[i for i,_ in items],gap)
            for j,part in enumerate(parts):
                i=items[j][0] if j<len(items) else None
                after_ids.append(edit.put(part,source+' through opening',member,i))
            for i,_ in items[len(parts):]:
                edit.remove(i,source+' through opening')
        logs.append({'source':source,'rim_source':rim,'y_min':low,'y_max':y,
                     'xz_bounds':list(aperture.bounds),'ids':after_ids})
    return logs


def rod(a,b,ra,rb=None,color=STEEL):
    return N.make_round_hull(0,a,ra,b,ra if rb is None else rb,color=color,armor=7,physics=False,decimals=8)


def source_line(t):
    v=np.unique(t.reshape(-1,3),axis=0)
    center=v.mean(0)
    _,_,basis=np.linalg.svd(v-center,full_matrices=False)
    xx=(v-center)@basis[0]
    return center+basis[0]*xx.min(),center+basis[0]*xx.max()


def ladder(a,b,facing,code,depth):
    a,b=np.array(a,float),np.array(b,float)
    u=normal(b-a)
    f=normal(np.asarray(facing)-u*np.dot(facing,u))
    shift=.215*depth if code!=28 else 0.
    part=mount_ladder(a-f*shift,b-f*shift,f,code,.447,depth)
    if code==28:
        B.set_xyz(part,'position',(a+b)/2-f*.087*depth)
    return part


def ladders(edit):
    A=(0,0,-1); F=(0,0,1)
    runs=[]
    def put(i,code,a,b,direction,src,depth=.73):
        part=ladder(a,b,direction,code,depth)
        if i in edit.parts:
            for tag in ('color','armor'):
                part.find(tag).attrib.update(edit.parts[i].find(tag).attrib)
        i=edit.put(part,src,i=i if i in edit.parts else None)
        runs.append({'id':i,'source':src,'a':a,'b':b,'facing':direction,'code':code})
    put(16060,792,[0,5.985,14.496],[0,8.355,14.505],A,'midfront458/459')
    put(16059,793,[0,8.3355,14.505],[0,10.572,14.505],A,'midfront263/264',.69)
    put(16057,858,[0,10.5455,14.53],[0,14.937,14.527],A,'midfront265/266')
    put(16058,859,[0,14.937,14.527],[0,15.817,14.527],A,'midfront265/266')
    put(16054,858,[0,15.792,13.2],[0,20.975,13.2],A,'midfront252/253')
    put(16055,860,[0,20.975,13.2],[0,22.0185,13.2],A,'midfront252/253')
    put(None,792,[0,22.0185,13.191],[0,24.157,13.019],A,'midfront252/253 upper',.62)
    put(16061,858,[0,5.9535,-18.861],[0,10.825,-19.323],F,'midback290/291',.75)
    put(16062,857,[0,10.825,-19.323],[0,13.57,-19.583],F,'midback290/291',.75)
    put(16063,792,[0,13.57,-19.583],[0,15.306,-19.747],F,'midback290/291',.53)
    put(16064,796,[0,15.2865,-19.8845],[0,18.543,-19.8845],F,'midback288/289',.47)
    put(16065,793,[0,5.9535,-29.128],[0,8.287,-29.128],F,'midback312/313')
    for side,i in ((-1,16066),(1,16071)):
        put(i,792,[side*1.911,10.5455,15.214],[side*1.911,12.738,15.214],A,'midfront444-447')
    for side,i in ((-1,16067),(1,16072)):
        put(i,793,[side*3.178,3.77,31.198],[side*3.178,5.947,31.198],(side,0,0),'midfront460-463')
    for side,i in ((-1,16068),(1,16073)):
        put(i,28,[side*3.151,3.717,-36.01],[side*3.151,5.878,-36.01],(side,0,0),'midback226/227')
    return runs


def mast_work(edit,c):
    # Extend the tubes to the closed underside of each masthead platform.
    a,ra=mast_end(c['midfront436'],False); b,rb=mast_end(c['midfront436'],True)
    a[1]=15.771; b[1]=24.093
    edit.put(rod(a,b,.155,.155,HULL),'midfront436',i=13611)
    a,ra=mast_end(c['midback278'],False); b,rb=mast_end(c['midback278'],True)
    a[0]=0.; a[1]=5.918; b[1]=18.472
    edit.put(rod(a,b,.203,.136,HULL),'midback278',i=13612)
    # Twin cheeks pass around both stringers. Their aft joint is behind the climbing lane.
    aft_axis=[a.tolist(),b.tolist()]
    a,b=sorted(source_line(c['midfront218']),key=lambda v:v[2],reverse=True)
    joint=a.copy(); joint[2]+=.019
    edit.put(rod(joint,b,.063,.044),'midfront218 aerial carrier')
    for side in (-1,1):
        k0=[side*.287,22.697,13.583]; k1=[side*.279,22.973,12.650]
        edit.put(rod([side*.112,22.657,13.594],k0,.052,.043),'midfront47 cheek root')
        edit.put(rod(k0,k1,.053,.040),'midfront47 cheek')
        edit.put(rod(k1,joint,.042,.034),'midfront47 aft yoke')
        edit.put(rod([side*.215,22.013,13.635],[side*.250,24.063,13.618],.034,.032),
                 'midfront134 masthead brace')

    for i,y,z0,z1 in ((16028,8.79,14.540,15.010),(16029,9.57,14.540,14.848),
                      (16030,16.42,-19.912,-20.122),(16031,17.70,-19.912,-20.232)):
        edit.put(rod([-.204,y,z0],[-.082,y,z1],.027),'ladder stand-off seated on mast/web',i=i)
        edit.put(rod([.204,y,z0],[.082,y,z1],.027),'paired ladder stand-off')
    # Twins from the tubes to the stringers keep the long ladder tied to the mast at its original stations.
    for y,z in [(16.725,13.20),(19.133,13.20),(21.525,13.20),(22.31,13.168),(23.536,13.07)]:
        for side in (-1,1):
            edit.put(rod([side*.194,y,z+.010],[side*.10,y,13.478],.027),'foremast ladder brackets')
    for y,z,z_base in [(11.33,14.532,14.711),(13.22,14.53,14.711),(15.285,14.525,14.711)]:
        for side in (-1,1):
            edit.put(rod([side*.194,y,z+.008],[side*.175,y,z_base],.027),'bridge tower ladder brackets')
    for y,z in [(6.64,-18.926),(9.36,-19.184),(12.18,-19.451),(14.37,-19.659)]:
        back=np.interp(y,[pt[1] for pt in aft_axis],[pt[2] for pt in aft_axis])+.063
        for side in (-1,1):
            edit.put(rod([side*.194,y,z-.011],[side*.055,y,back],.026),'aft mast lower ladder brackets')
    for side in (-1,1):
        edit.put(rod([side*.194,7.17,-29.147],[side*.194,7.17,-29.350],.024),'after deckhouse ladder bracket')
    # Port and starboard tube-to-platform knees from the source become a continuous joint under each landing.
    for side in (-1,1):
        edit.put(rod([side*.105,21.245,13.57],[side*.666,21.825,13.106],.028),'midfront1377/1380')
        edit.put(rod([side*.096,18.024,-20.392],[side*.49,18.324,-20.941],.026),'midback654/656')
    return {'fore_carrier_joint':joint.tolist(),'fore_carrier_tip':b.tolist(),
            'aft_axis':aft_axis}


def antennas(edit,c,o):
    wires=[]
    def cable(key,a=None,b=None,r=.0115):
        s,t=sorted(source_line(c[key]),key=lambda p:p[1],reverse=True)
        a=np.asarray(a if a is not None else s)
        b=np.asarray(b if b is not None else t)
        i=edit.put(rod(a,b,r,color=WIRE),key+' aerial or stay')
        wires.append({'id':i,'source':key,'a':a.tolist(),'b':b.tolist()})
    # Tangential eye fittings at actual landing edges are the ends of the between-mast runs.
    front_r=[.385,22.051,12.93]; front_l=[-.385,22.051,12.93]
    after_r=[.346,15.315,-19.50]
    for a in (front_r,front_l,after_r):
        p=np.asarray(a); edit.put(rod(p-[0,.047,0],p+[0,.025,0],.023),'aerial eye at platform')
    cable('midfront1052',front_r,after_r)
    cable('midfront1053',front_l,[0,6.779,-4.7085],.0125)
    tip=[0,23.592,10.321]
    cable('midfront1074',[0,24.201,11.843],tip,.0105)
    cable('midfront1282',tip,[0,15.787,12.747],.0115)
    cable('midback806',[0,18.505,-21.455],[0,18.029,-22.502],.0105)
    cable('midback803',[0,18.030,-22.502],[.359,5.950,-19.577],.0115)
    for side,key in ((-1,'midback724'),(1,'midback723')):
        # Anchor the original two angled stays to the ends of the transverse aft yard.
        cable(key,[side*.075,17.426,-20.317],[side*2.52,14.709,-20.587],.0105)
    for side,key in ((-1,'midback805'),(1,'midback804')):
        cable(key,[side*2.516,14.700,-20.587],[side*1.135,5.95,-18.616],.0105)

    whips=[]
    for key,t in o.items():
        if not key.startswith('rm163_'):
            continue
        v=t.reshape(-1,3); x,z=(v.min(0)+v.max(0))[[0,2]]/2
        z=round(z,4); side=np.sign(x)
        high=v[:,1].max()
        ids=[]
        def add(p,text):
            ids.append(edit.put(p,key+' '+text))
        # Short exterior cantilever and diagonal knee follow the OBJ side-mounted antenna brackets.
        # Actual inner bearing points are adjusted to the saved deckhouse shell.
        inner=side*(.66 if z>0 else .85)
        add(box([(inner+x)/2,8.894,z],[abs(x-inner)+.20,.117,.32],STEEL),'seat arm')
        add(rod([inner,7.80,z],[x-.07*side,8.883,z],.069,.053),'under-seat support')
        add(rod([x,8.867,z],[x,9.090,z],.120,.086),'mount collar')
        # Source whip tapers to a true fine tip above the insulator.
        tipset=v[np.abs(v[:,1]-high)<.0001]
        radius=np.max(np.linalg.norm(tipset[:,[0,2]]-tipset[:,[0,2]].mean(0),axis=1))
        add(rod([x,9.074,z],[x,high,z],.036,max(.008,float(radius)),WIRE),'whip')
        whips.append({'source':key,'ids':ids,'base':[float(x),8.894,z],'tip_y':float(high)})
    return {'wire_runs':wires,'whips':whips}


def build():
    assert digest(SOURCE)==digest(BASE)
    edit=Edit()
    c=components()
    entries=cut_decks(edit,c)
    paths=ladders(edit)
    masts=mast_work(edit,c)
    aerials=antennas(edit,c,obj())
    edit.export()
    result={'source_sha256':digest(BASE),'obj_sha256':digest(OBJ),'obj_scale':15,
            'sha256':digest(MODEL),'part_count':len(edit.parts),'deck_openings':entries,'ladder_segments':paths,
            'masts':masts,'aerials':aerials,'changed':edit.changes,'added':edit.additions,'removed':edit.removed}
    write_json(D/'Build.json',result)
    print(result['part_count'],'kept',len(edit.changes),'add',len(edit.additions),'remove',len(edit.removed),
          'apertures',[(x['source'],x['xz_bounds'],len(x['ids'])) for x in entries],flush=True)


if __name__=='__main__':
    build()

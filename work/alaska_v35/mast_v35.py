from collections import Counter

from build_v35 import DARK, EDGE, STEEL, UPPER, basis
from survey_v35 import np, texture


DETAIL='718082'


def signal_gear(b):
    o=b.objects[51]; faces=o.vertices[o.faces]
    atlas=texture('flag_signal_usn.jpg');h,w=atlas.shape[:2]
    luffs={-1:[],1:[]}
    for i,component in enumerate(o.components()):
        p=np.unique(faces[component].reshape(-1,3),axis=0)
        a,c=p.min(0),p.max(0);center=(a+c)*.5
        side=int(np.sign(center[0]));uv=o.uv[component].mean(1)
        sel=atlas[(np.mod(1-uv[:,1],1)*h).astype(int),(np.mod(uv[:,0],1)*w).astype(int)]
        clusters=Counter(map(tuple,(sel.astype(int)//28)*28+12))
        major=[rgb for rgb,_ in clusters.most_common(2)]
        if len(major)==1:
            major.append(major[0])
        bottom=a[1]+.08; span=(c[1]-a[1])*.82; width=(c[2]-a[2])*.78
        x=side*(abs(center[0])-.031)
        for j,rgb in enumerate(major):
            y=bottom+span*(.25+.5*j)
            hex_color=''.join(f'{v:02X}' for v in rgb)
            b.fit(5,'Mast signal pennant color panel',[x,y,center[2]],[.048,span*.5,width],color=hex_color,source=[51,i])
        root=np.array([x,bottom,center[2]-.495*width]); tip=np.array([x,bottom+span,root[2]])
        b.beam(726,'Mast signal pennant luff',root,tip,.031,.031,color=DARK,source=[51,i])
        luffs[side].append((root+tip)*.5)
    for side in (-1,1):
        deck=np.array([side*4.17,18.1865,-.76]);top=np.array([side*5.847,39.490,.3337])
        intermediate=sorted(luffs[side],key=lambda p:p[1])
        nodes=[deck,*intermediate,top]
        for a,c in zip(nodes,nodes[1:]):
            b.beam(1148,'Signal halyard',a,c,.026,.026,color='343F42',source=[51,'hoist'])
        code=206 if side>0 else 205
        b.fit(726,'Signal yardarm sheave wheel',top,[.23,.19,.24],color=DARK,source=[7,code])
        b.fit(5,'Signal yardarm cable socket',top+[0,.051,.031],[.19,.18,.15],color=DETAIL,source=[7,code])


def fixed_ladder(b,point,high,n,source,code=796):
    x,y,z=point
    size=[.46,high-y,.23]
    f=basis(n);v=(b.lo[code]+b.hi[code])*.5
    scale=np.asarray(size)/(b.hi[code]-b.lo[code]);center=np.asarray(point)+[0,(high-y)*.5,0]+np.asarray(n)*.085
    ladder=b.stock_part(code,'Mast platform fixed access ladder',center-f@(v*scale),scale,f,color=EDGE,source=source)
    b.details['mast_access'].append(dict(id=ladder,lower=y,upper=high,source=source))
    for yy in (y+.11,high-.12):
        b.fit(5,'Mast ladder landing bracket',[x,yy,z],[.52,.135,.25],color=DETAIL,source=source)


def upper_access(b):
    fixed_ladder(b,[.83,26.969,-.385],28.143,[0,0,1],[2,91],858)
    y=30.542
    b.fit(346,'Mast lower ladder extension grating',[0,y-.036,.11],[.91,.086,1.93],color='667679',source=[2,42])
    for side in (-1,1):
        b.beam(5,'Mast ladder extension support',[side*.39,y-.07,-.87],[side*.39,y-.07,1.26],
               .095,.14,color=STEEL,source=[2,42])
    fixed_ladder(b,[0.,y,-.775],34.088,[0,0,-1],[2,42])


def intermediate_platforms(b):
    # The two shallow aft access stages are distinct opaque meshes in the OBJ.
    # At their join to the legs, use the saved transverse frame and narrow the
    # outer guides to preserve the current gaps between the mast platforms.
    for source,y,w,z0,z1,support_y in [(74,23.547,2.32,-3.51,-1.61,21.00),(75,25.893,2.17,-4.72,-1.38,23.54)]:
        center=np.array([0,y-.043,(z0+z1)*.5])
        b.fit(347,'Mast intermediate access grating',center,[2*w,.086,z1-z0],color='687779',source=[2,source])
        for side in (-1,1):
            x=side*(w-.10)
            b.rail('Intermediate mast platform guard rail',[x,y-.024,z0+.12],[x,y-.024,z1-.11],.73,[2,source])
            b.rail('Intermediate mast platform corner guard',[x,y-.024,z0+.11],[side*.39,y-.024,z0+.11],.73,[2,source])
            b.beam(5,'Mast grating fore-aft bearer',[side*(w-.14),y-.092,z0],
                   [side*(w-.14),y-.092,z1+.14],.112,.18,color=STEEL,source=[2,source])
            b.beam(5,'Mast access platform knee',[side*(w-.08),support_y,-1.80],[side*(w-.11),y-.084,z0+.21],
                   .137,.19,color=STEEL,source=[2,source])
    fixed_ladder(b,[.58,23.547,-2.64],25.893,[0,0,-1],[2,75],858)
    b.evidence['intermediate_mast_platforms']=[74,75]


def mast(b):
    signal_gear(b)
    upper_access(b)
    intermediate_platforms(b)
    b.evidence['radar_omitted']=[{'source':23,'name':'AN/SPS-49'},
                                 {'source':11,'name':'AN/SPS-55'},
                                 {'source':10,'name':'navigation radar'}]

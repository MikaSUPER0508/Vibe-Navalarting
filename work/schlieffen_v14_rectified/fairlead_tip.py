import numpy as np

from edit import unit
from inspect_inputs import source
from stage import SHELL,V12,REFLECT


GROUP="艏尖导缆器"
ROOF=np.asarray(V12["bow"]["roof"])


def deck(z):
    return np.interp(z,ROOF[:,2],ROOF[:,1])


def mwidth(z):
    return np.interp(z,ROOF[:,2],ROOF[:,0])


def slab(e, a, b, role, color=SHELL):
    return e.slab(GROUP,np.asarray(a),np.asarray(b),color,role=role,armor=5)


def cap(e):
    # Main OBJ cross sections at Z=143.03, .17, .35, .50 and .62 show
    # a pinched web supporting a wider, rounded upper head.
    sections=[
        (143.025,.086,.076,.190,9.32,9.801),
        (143.165,.249,.186,.335,9.45,9.830),
        (143.350,.336,.205,.364,9.595,9.843),
        (143.520,.250,.202,.275,9.588,9.855),
        (143.649,.067,.081,.092,9.585,9.858),
    ]
    foot=[];waist=[];head=[]
    for z,root,skin,roof,middle,high in sections:
        b=deck(z)-.043
        foot.append([min(root,mwidth(z)-.014),b,z])
        waist.append([skin,middle,z])
        head.append([roof,high,z])
    ids=[]
    for rail0,rail1,role in ((foot,waist,"艏导缆圆头收腰底座"),(waist,head,"艏导缆圆头上导唇")):
        x=[np.array([l,l*REFLECT,h*REFLECT,h]) for l,h in zip(map(np.asarray,rail0),map(np.asarray,rail1))]
        for a,b in zip(x,x[1:]):
            ids.append(slab(e,a,b,role))
    return ids


def cheeks(e):
    # These three OBJ bands are independent through the opening. At
    # z=142.58 the 9.30 m section is the frame sill, the 9.70 m section
    # is the guide jaw, and the intervening height is open.
    sole=np.array([
        [141.545,1.285,1.683,1.301,1.638,9.252],
        [142.03,.952,1.492,.999,1.481,9.325],
        [142.424,.589,1.292,.732,1.279,9.349],
        [142.760,.291,1.119,.415,1.041,9.308],
        [142.963,.239,1.000,.297,.913,9.278],
    ])
    hull=np.array([
        [141.575,1.302,1.597,1.320,1.534,9.285],
        [141.940,1.044,1.464,1.074,1.335,9.528],
        [142.247,.865,1.335,.868,1.179,9.704],
        [142.445,.891,1.235,.812,1.197,9.731],
    ])
    lip=np.array([
        [142.115,1.036,1.275,1.042,1.187,9.611,9.671],
        [142.32,.833,1.221,.817,1.140,9.628,9.780],
        [142.45,.763,1.214,.721,1.168,9.657,9.809],
        [142.635,.756,1.118,.711,1.111,9.700,9.812],
        [142.772,.883,.968,.876,.962,9.732,9.803],
    ])
    bottom=[]
    for z,l,r,lt,rt,top in sole:
        b=deck(z)-.040
        r=min(r,mwidth(z)-.016)
        bottom.append(np.array([[l,b,z],[r,b,z],[rt,top,z],[lt,top,z]]))
    body=[]
    for z,l,r,lt,rt,top in hull:
        y=float(np.interp(z,sole[:,0],sole[:,5]))-.021
        edge=float(np.interp(z,sole[:,0],sole[:,4]))-.022
        r=min(r,edge)
        body.append(np.array([[l,y,z],[r,y,z],[rt,top,z],[lt,top,z]]))
    jaw=[]
    for z,l,r,lt,rt,low,top in lip:
        jaw.append(np.array([[l,low,z],[r,low,z],[rt,top,z],[lt,top,z]]))
    ids=[]
    for side in (1.,-1.):
        flip=np.array([side,1.,1.])
        for shape,desc in ((bottom,"下槛"),(body,"斜撑"),(jaw,"上导唇")):
            for a,b in zip(shape,shape[1:]):
                ids.append(slab(e,a*flip,b*flip,"艏导缆双侧"+desc))
    return ids


def bar(e,t):
    v=np.unique(t.reshape(-1,3),axis=0)
    o=v.mean(0)
    _,_,basis=np.linalg.svd(v-o)
    z=basis[0]*np.sign(basis[0,2])
    x=unit(np.cross([0.,1.,0.],z))
    y=np.cross(z,x)
    f=np.column_stack((x,y,z))
    v=(v-o)@f
    lo,hi=v.min(0),v.max(0)
    # The folded steel cross straps land slightly into both support heads.
    lo[1]-=.035
    def end(s):
        return np.array([[lo[0],lo[1],s],[hi[0],lo[1],s],[hi[0],hi[1],s],[lo[0],hi[1],s]])@f.T+o
    return slab(e,end(lo[2]),end(hi[2]),"艏尖导缆口上跨条","7B7D7F")


def construct_tip(e, refine=0):
    data=source()
    ids=cap(e)
    ids+=cheeks(e)
    ids+=[bar(e,data[f"bow_1_0.{i}"]) for i in (503,504)]
    e.plan["fairlead"]=dict(ids=ids,source=["bow_1_0.0","bow_1_0.503","bow_1_0.504"])


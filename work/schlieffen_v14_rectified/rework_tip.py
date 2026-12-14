from pathlib import Path
p=Path(__file__).with_name("fairlead_tip.py")
s=p.read_text(encoding="utf-8-sig")
a=s.index('def cap');b=s.index('def bar',a)
s=s[:a]+'''def cap(e):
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


''' +s[b:]
s=s.replace('ids=cap(e,min(refine,8))\n    ids+=cheeks(e,refine>8)','ids=cap(e)\n    ids+=cheeks(e)')
p.write_text(s,encoding="utf8")


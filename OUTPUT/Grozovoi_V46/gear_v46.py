from math import atan2, degrees
from build_v46 import *
from build_v39 import box
from build_v45 import frame, rect_direction, rotation
from check_v39 import intersections

HULL_FITTINGS='Hull Fittings'
GRAY='596C80'


def geom_bounds(t):
    return t.min((0,1)),t.max((0,1))


def put(edit,parts,label,group=HULL_FITTINGS):
    return [edit.put(p,group,label) for p in parts]


def fit(code,assets,center,size,yaw,color=COLOR_STEEL,angles=None):
    if angles is None: angles=[0.,yaw,0.]
    r=N.rotation(ET.Element('rotation',**dict(zip('xyz',map(str,angles)))))
    v=assets[str(code)][0]; low,high=v.min(0),v.max(0)
    s=np.array(size)/(high-low)
    offset=(low+high)/2
    offset[1]=low[1]
    return stock(code,np.array(center)-(offset*s)@r.T,angles,s,color,8)


def center_fit(code,assets,center,size,angles,color=COLOR_STEEL):
    r=N.rotation(ET.Element('rotation',**dict(zip('xyz',map(str,angles)))))
    v=assets[str(code)][0]; low,high=v.min(0),v.max(0)
    s=np.array(size)/(high-low)
    return stock(code,np.array(center)-((low+high)/2*s)@r.T,angles,s,color,8)


def along(code,assets,a,b,width,height_,color=COLOR_DARK):
    a,b=np.asarray(a),np.asarray(b)
    v=b-a
    yaw=degrees(atan2(v[0],v[2]))
    pitch=-degrees(atan2(v[1],np.linalg.norm(v[[0,2]])))
    return center_fit(code,assets,(a+b)/2,(width,height_,np.linalg.norm(v)),[pitch,yaw,0.],color)


def rod(a,b,r,color=COLOR_STEEL,tail=None):
    return N.make_round_hull(0,a,r,b,r if tail is None else tail,color=color,armor=8,
                             physics=False,decimals=8)


def deck_at(floor,x,z,expected,down=.29,up=.17):
    near=(floor[:,:,1].max(1)>=expected-down)&(floor[:,:,1].min(1)<=expected+up)
    y=height(floor[near],[[x,z]])[0]
    if np.isfinite(y) and expected-down-.00001<=y<=expected+up+.00001:
        return float(y)
    return None


def vessel_support(edit,floor,source,assets):
    src=split(source['midfront_204'])
    result=[]
    boats=[
        ('rm003_yawl_20ft_242',433, [7.12,11.07],0.),
        ('rm003_yawl_20ft_243',433, [7.12,11.07],0.),
        ('rm170_motor_launch_8_5m_itl_283',1338,[10.4,15.36],0.),
        ('rm216_captain_cutter_pr378_7_4m_289',1337,[10.85,15.36],0.),
    ]
    for key,code,stations,yaw in boats:
        t=source[key]
        v=t.reshape(-1,3); lo,hi=v.min(0),v.max(0)
        center,size=frame(v,yaw)
        boat=fit(code,assets,center,size,yaw,GRAY)
        v,f=B.world_mesh(boat,assets)
        hull=v[f]
        lower=lambda x,z: -height(hull*[1,-1,1],[[x,z]])[0]
        ids=put(edit,[boat],key)
        contact=[]
        for z in stations:
            expected=lo[1]-(.28 if 'yaw' in key else .37)
            deck=deck_at(floor,center[0],z,expected,down=.29)
            assert deck is not None, (key,z,expected)
            x=center[0]
            w = .66 * size[0]
            floor_at=[deck_at(floor,x+u*w,z,deck,down=.13) for u in (-.46,.46)]
            assert all(y is not None for y in floor_at),(key,z,floor_at)
            # Fit the rack's two padded shoulders to the side of the native boat.
            shoulders=np.array([lower(x+u*w,z) for u in (-.39,.39)])
            assert np.isfinite(shoulders).all() and shoulders.min()>min(floor_at)+.10,(key,z,shoulders)
            rack_top=float(shoulders.min())
            seat_y=min(floor_at)-.023
            for rise in np.arange(0.,.36,.007):
                rack=fit(1422,assets,[x,seat_y,z],[w,rack_top+rise-seat_y,.170],0.)
                rv,rf=B.world_mesh(rack,assets)
                hits=intersections(hull,rv[rf])
                if len(hits) and hits[:,0].min()<x-.025 and hits[:,0].max()>x+.025:
                    break
            else:
                raise ValueError((key,z,'rack shoulders miss boat'))
            bolts=[]
            for sx,deck_y in zip((-1,1),floor_at,strict=True):
                bolts.append(box([x+sx*w*.31,deck_y+.018,z],[.21,.053,.24],COLOR_DARK))
            ids.extend(put(edit,[rack,*bolts],key+' 托架'))
            contact.append({'z_m':z,'deck_m':min(floor_at),'shoulders_m':shoulders.tolist(),
                            'rack_top_m':float(rv[:,1].max())})
        result.append({'label':key,'ids':ids,'contacts':contact})

    for s,key in ((1,1010),(-1,386)):
        raw=src[key].reshape(-1,3)
        a=np.array([2.976,7.493,13.994])*[s,1,1]
        b=np.array([1.553,8.081,7.412])*[s,1,1]
        deck=deck_at(floor,2.976*s,14.4,3.6,down=.17)
        assert deck is not None
        foot=np.array([2.984*s,deck-.012,14.40])
        top=np.array([2.984*s,10.395,14.40])
        heel=np.array([2.984*s,7.493,14.4])
        head=np.array([2.957*s,10.050,13.88])
        lower_boom=np.array([1.60*s,7.88,7.52])
        upper_boom=np.array([1.59*s,8.13,7.59])
        group=[
            rod(foot,top,.169),
            rod(foot,foot+[0,.14,0],.25,COLOR_DARK),
            rod(heel,a,.092,COLOR_DARK),
            rod(a,b,.064,COLOR_STEEL,.045),
            rod(top-[0,.35,0],head,.065),
            rod(head,upper_boom,.016,COLOR_DARK),
            rod(a,lower_boom,.013,COLOR_DARK),
            rod(b-[0,.04,0],b-[0,.39,0],.016,COLOR_DARK),
            center_fit(1128,assets,b-[0,.37,0],[.115,.19,.12],[0.,0.,0.],COLOR_DARK),
            rod(heel-[0,.12,0],heel+[0,.12,0],.216,COLOR_DARK),
            rod(top-[0,.14,0],top+[0,.02,0],.21,COLOR_DARK),
        ]
        ids=put(edit,group,'小艇吊机 '+str(s))
        src_lo,src_hi=raw.min(0),raw.max(0)
        result.append({'label':'吊机 '+str(s),'ids':ids,
                       'boom_source_bounds':[src_lo.tolist(),src_hi.tolist()],
                       'boom_endpoints':[a.tolist(),b.tolist()],'deck_m':deck})
    for sign in (-1,1):
        # A shorter hinged davit supports the launch on the lower deck.
        for z in (10.8,15.36):
            x=sign*4.68
            y=deck_at(floor,x,z,3.55,down=.15)
            assert y is not None
            # 1503's lowest geometry is the hook, so place the pivot at its own foot datum.
            yaw=-90 if sign==1 else 90
            part=stock(1503,[x,y-.012,z],[0,yaw,0],[.87,.87,.81],COLOR_STEEL,8)
            ids=put(edit,[part,box([x,y+.022,z],[.25,.06,.27],COLOR_DARK)],'下层小艇吊架')
            result.append({'label':'下层吊架','ids':ids,'deck_m':y,'ref_center':[x,y,z]})
    winch=source['rm300_winch_provisions_345']
    point,dims=frame(winch.reshape(-1,3),90)
    y=deck_at(floor,*point[[0,2]],point[1],down=.12)
    assert y is not None
    point[1]=y-.01
    part=fit(539,assets,point,dims,90,COLOR_DARK)
    result.append({'label':'吊机卷扬机','ids':put(edit,[part],'rm300_winch_provisions_345'),'deck_m':y})
    return result


def anchors(edit,floor,source,assets):
    bow=split(source['bow_0'])
    out=[]
    for side,st,drums,anchor_id,pipe_id in (
        (-1,'rm179_anchor_stopper_8',(130,131),5808,26),
        (1,'rm179_anchor_stopper_10',(222,223),0,27)):
        w=np.concatenate([bow[j] for j in drums]); lo,hi=geom_bounds(w); c=(lo+hi)/2
        c[1]=deck_at(floor,c[0],c[2],lo[1],down=.16)-.009
        wpart=fit(968,assets,c,hi-lo,0,COLOR_STEEL)
        ids=put(edit,[wpart],'艏锚机','Bow Anchors')
        stopper=source[st]
        lo,hi=geom_bounds(stopper); pos=(lo+hi)/2
        pos[1]=deck_at(floor,pos[0],pos[2],lo[1],down=.16)-.008
        ids+=put(edit,[fit(1124,assets,pos,[.29,.32,.64],0,COLOR_DARK)],st,'Bow Anchors')
        # Tail-eye centre is in the anchor shank prefab's local coordinates.
        # Transform it through the player's actual rotation and mirror.
        eye=B.world(edit.parts[anchor_id],np.array([[0,3.154,0]]))[0]
        points=np.array([[c[0],0,c[2]+.30],[side*1.46,0,56.42],
                         [side*1.66,0,57.15],[side*1.89,0,58.28],[side*1.993,0,58.75],
                         eye])
        for k,(x,_,z) in enumerate(points):
            if k==len(points)-1:
                break
            y=deck_at(floor,x,z,5.36+(z-56.3)*.071,down=.33)
            assert y is not None,(st,x,z)
            points[k,1]=y+.079
        connections=[]
        for a,b in zip(points,points[1:]):
            part=along(1120 if np.linalg.norm(b-a)>1 else 1119,assets,a,b,.161,.147)
            connections+=put(edit,[part],'艏主锚链','Bow Anchors')
        last_link=connections[-1]
        pipe=edit.parts[pipe_id]
        pv,pf=B.world_mesh(pipe,assets)
        pipe_mid=(pv.min(0)+pv.max(0))/2
        pipe_mid[1]=min(pv[:,1].max()-.085,points[0,1]+.27)
        feed=np.array([side*.94,0,c[2]+.22]); feed[1]=deck_at(floor,feed[0],feed[2],5.3,down=.25)+.087
        mix=(feed+pipe_mid)/2
        mix[1]=deck_at(floor,mix[0],mix[2],(feed[1]+pipe_mid[1])/2-.08,down=.34)+.09
        for a,b in ((feed,mix),(mix,pipe_mid)):
            part=along(1120 if np.linalg.norm(b-a)>1.2 else 1119,assets,a,b,.147,.138)
            connections+=put(edit,[part],'锚机至链管','Bow Anchors')
        out.append({'label':'艏锚系 '+str(side),'ids':ids+connections,'route_m':points.tolist(),
                    'anchor_id':anchor_id,'last_link_id':last_link,'anchor_eye_world_m':eye.tolist(),
                    'feed_route_m':np.vstack((feed,mix,pipe_mid)).tolist()})

    aft=source['rm254_anchor_capstan_stern_78']
    c,d=frame(aft.reshape(-1,3),0)
    y=deck_at(floor,c[0],c[2],c[1],down=.15)
    assert y is not None
    c[1]=y-.010
    ids=put(edit,[fit(1274,assets,c,d,0,COLOR_STEEL)],'艉锚绞盘')
    route=np.array([[.00,0.,-56.78],[.00,0.,-58.5],[.00,0.,-60.45],[.0,0.,-62.42],
                    [.0,0.,-64.18],[.0,0.,-65.49],[.0,0.,-65.74]])
    for k,(x,_,z) in enumerate(route):
        if k==len(route)-1:
            route[k,1]=route[k-1,1]-.16
            continue
        y=deck_at(floor,x,z,3.7,down=.23)
        assert y is not None,(x,z)
        route[k,1]=y+.07
    for a,b in zip(route,route[1:]):
        ids+=put(edit,[along(1120 if np.linalg.norm(b-a)>1 else 1119,assets,a,b,.156,.140)],'艉锚链')
    tail=split(source['stern_34'])
    crown=np.concatenate([tail[j] for j in (151,152,157,229,235,236)])
    lo,hi=geom_bounds(crown)
    crown_part=center_fit(894,assets,(lo+hi)/2,hi-lo,[0,0,0],COLOR_DARK)
    shank=center_fit(1194,assets,[0,2.22,-65.761],[.242,2.84,.227],[0,0,0],COLOR_DARK)
    ids+=put(edit,[crown_part,shank],'艉锚冠及锚干','Bow Anchors')
    out.append({'label':'艉锚系','ids':ids,'route_m':route.tolist()})
    return out


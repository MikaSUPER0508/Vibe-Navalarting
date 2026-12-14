from basis import *
from fair_anchor import control_grid
from scipy.interpolate import PchipInterpolator


SILL_IDS=(13890,13892,13895,13901,13900)
SUPPORT_IDS=(62,63,64,65)


def sill_path(by):
    nodes=[]
    shell=[]
    for i in SILL_IDS:
        v,f=actual_mesh(by[i])
        # Two high corners of the right side of each lower hull panel.
        t=v[v[:,0]>0]
        edge=t[np.argsort(t[:,1])[-2:]]
        edge=edge[np.argsort(edge[:,2])]
        if nodes:
            assert np.linalg.norm(nodes[-1]-edge[0]) < .0002
            nodes.append(edge[1])
        else:
            nodes.extend(edge)
        shell.append(v[f])
    return np.asarray(nodes),np.concatenate(shell)


def sill_at(nodes,shell,z):
    x=np.interp(z,nodes[:,2],nodes[:,0]);y=np.interp(z,nodes[:,2],nodes[:,1])
    sample=np.c_[y-.046,np.clip(z,nodes[0,2]+.00005,nodes[-1,2]-.00005)]
    slope=(x-outside_x(sample,shell))/.046
    # A few vertices lie on two station edges separated by only float precision.
    slope=np.where(np.isfinite(slope),slope,.42)
    assert np.all((slope>.22)&(slope<.75)), slope.tolist()
    return x,y,slope


def hermite(alpha, lower, upper, m_lower, m_upper):
    t=alpha;t2=t*t;t3=t2*t
    return (2*t3-3*t2+1)*lower+(t3-2*t2+t)*m_lower+(-2*t3+3*t2)*upper+(t3-t2)*m_upper


def joined_control(part,nodes,shell,embed=.035,tangent=1.0,tweak=None):
    scale,center,old=control_grid(part)
    half=old.shape[1]//2
    right=old[:,:half]
    z=right[:,0,2];x0,y0,dx=sill_at(nodes,shell,z)
    new=[]
    for j,q in enumerate(right):
        last=7
        xt,yt,zt=q[last]
        ybase=y0[j];xbase=x0[j]
        if tweak is not None:
            xbase+=tweak[j]
        dy=yt-ybase
        assert dy>.27
        interpolation=PchipInterpolator(q[::-1,1],q[::-1,0])
        last_derivative=float(interpolation.derivative()(yt))
        frac=np.array([.69,.37,.13,0.])
        xx=hermite(frac,xbase,xt,tangent*dx[j]*dy,last_derivative*dy)
        yy=ybase+frac*dy
        lower=np.c_[xx,yy,np.full(len(yy),zt)]
        foot=[xbase-dx[j]*embed-.0065,ybase-embed,zt]
        starboard=np.vstack([q[:last+1],lower,foot]);port=starboard[::-1]*[-1,1,1]
        new.append(np.vstack([starboard,port]))
    revised=copy.deepcopy(part)
    payload=json.loads(part.findtext('advancedHullDesign/payload'))
    shape=payload['shape'];n=len(new[0]);mid=n//2
    semantic=['None']*n
    semantic[0]='RightDeckEdge';semantic[mid-1]='RightBottomEdge'
    semantic[mid]='LeftBottomEdge';semantic[-1]='LeftDeckEdge'
    shape['columns']=[dict(id=c+1,mirrorColumnId=n-c,semantic=sem) for c,sem in enumerate(semantic)]
    for k,(ring,v) in enumerate(zip(shape['rings'],new)):
        ring['points']=[dict(id=k*n+c+1,modelPosition=dict(zip('xyz',np.round(p,10).tolist())),
                             longitudinalCorner=k in (0,len(new)-1),
                             circumferentialCorner=c in (0,mid-1,mid,n-1),isFixed=False)
                        for c,p in enumerate((v-center)/scale)]
    shape['nextPointId']=len(new)*n+1;shape['nextColumnId']=n+1
    revised.find('advancedHullDesign/payload').text=json.dumps(payload,separators=(',',':'))
    return revised,new


def write_candidate(name,revised,changes=None):
    root,parts=load(SOURCE)
    ship=root.find('ship')
    for part in (revised,*list((changes or {}).values())):
        old=parts[int(part.get('instanceId'))]
        index=list(ship).index(old)
        ship.remove(old)
        ship.insert(index,part)
    ET.indent(root,space='  ')
    path=D/f'{name}.na'
    ET.ElementTree(root).write(path,encoding='utf-8',xml_declaration=True)
    return path


def main():
    _,by,p,_=inputs();nodes,shell=sill_path(by)
    for name,args in [('matched',(.036,1.0)),('round',(.048,.75))]:
        result,rings=joined_control(p,nodes,shell,*args)
        target=write_candidate(name,result)
        report=dict(sill_station_vertices=nodes.tolist(),liner_columns=len(rings[0]),
                    lower_corner_embed_m=args[0],tangent_factor=args[1],sha256=sha(target))
        write_json(D/f'{name}_build.json',report)
        print(name,report)


if __name__=='__main__':
    main()

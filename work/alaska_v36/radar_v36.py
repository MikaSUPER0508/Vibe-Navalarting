from survey_v36 import native, np, points, unit, normals, xml_xyz
from build_v34 import basis


def wall_height(frame,origin,faces,xy):
    transformed=(faces-origin)@frame
    a,e1,e2=transformed[:,0],transformed[:,1]-transformed[:,0],transformed[:,2]-transformed[:,0]
    v=xy[:,None,:]-a[:,:2]
    det=e1[:,0]*e2[:,1]-e1[:,1]*e2[:,0]
    p=(v[:,:,0]*e2[:,1]-v[:,:,1]*e2[:,0])/det
    q=(e1[:,0]*v[:,:,1]-e1[:,1]*v[:,:,0])/det
    mask=(p>=-1e-7)&(q>=-1e-7)&(p+q<=1+1e-7)
    z=a[:,2]+p*e1[:,2]+q*e2[:,2]
    return np.where(mask,z,-np.inf).max(1)


def fit_array(b,i,faces):
    stock=points(b.stock['306'])
    very_face=stock[(stock[:,2]>.185)&(stock[:,2]<.21)]
    flange=stock[stock[:,2]<-.15]
    rim=stock[(stock[:,2]>.024)&(stock[:,2]<.047)]
    simple=very_face[np.r_[np.arange(0,len(very_face),16),np.argmax(very_face[:,1]),np.argmin(very_face[:,1])]]
    old=b.old[i]; origin=xml_xyz(old.find('position'))
    known=xml_xyz(old.find('scale'))
    norm=np.array([unit(n) for n in normals(faces)])
    ranked=[]
    for f in np.linspace(0,1,13):
        n=unit((1-f)*norm[0]+f*norm[1]);frame=basis(n)
        for ratio in (1.,.97,.94,.91,.88,.85,.82,.79):
            for depth in (.72,.86,1.,1.14):
                scale=np.array([known[0]*ratio,known[1]*ratio,depth])
                ff=simple*scale;rr=rim*scale;bb=flange*scale
                xy=np.concatenate([ff[:,:2],rr[:,:2],bb[:,:2]])
                for dx in (-.31,-.15,0,.15,.31):
                    for dy in (-.34,-.17,0,.17,.34):
                        p=origin+frame@np.array([dx,dy,0])
                        h=wall_height(frame,p,faces,xy)
                        if not np.isfinite(h).all():
                            continue
                        front,edge,back=np.split(h,[len(ff),len(ff)+len(rr)])
                        z=float(np.max(front-ff[:,2])+.022)
                        gap=(z+rr[:,2])-edge
                        sunk=float(np.mean(back>(bb[:,2]+z)))
                        if sunk<.92:
                            continue
                        loss=1.5*max(0,float(gap.max()))+.66*(1-ratio)+.15*abs(dx)+.12*abs(dy)+.04*abs(depth-.8)
                        ranked.append((loss,p,frame,scale,sunk))
    assert ranked,'No native fit against the saved shoulder'
    best=None
    for _,p,frame,scale,_ in sorted(ranked,key=lambda item:item[0])[:100]:
        ff=very_face*scale;rr=rim*scale;bb=flange*scale
        xy=np.concatenate([ff[:,:2],rr[:,:2],bb[:,:2]])
        h=wall_height(frame,p,faces,xy)
        if not np.isfinite(h).all():
            continue
        a,e,r=np.split(h,[len(ff),len(ff)+len(rr)])
        d=float((a-ff[:,2]).max()+.019)
        seat=bb[:,2]+d-r
        if np.mean(seat<0)<.92:
            continue
        rim_max=float((rr[:,2]+d-e).max())
        delta=float(np.linalg.norm((p-origin)@frame[:,:2]));ratio=scale[0]/known[0]
        score=1.5*max(0,rim_max)+.66*(1-ratio)+.12*delta+.04*abs(scale[2]-.8)
        if best is None or score<best[0]:
            best=(score,p+d*frame[:,2],frame,scale,ratio,rim_max,float(np.mean(seat<0)))
    assert best is not None
    _,pos,frame,scale,ratio,gap,sunk=best
    b.transform(i,pos,frame,scale,'Seat native AN/SPY-1 assembly directly on green shoulder')
    return dict(id=i,normal=frame[:,2].tolist(),scale_ratio=float(ratio),rim_max_proud_m=gap,flange_back_inset_fraction=sunk)


def radar(b):
    green=b.mesh[1486]
    records=[fit_array(b,i,green[slice(*sl)]) for i,sl in ((2147,(6,8)),(2149,(4,6)))]
    b.remove((2148,2150),'Remove stand-off blocks from directly seated original radar')
    b.recolor(1486,b.old[1485].find('color').get('hex'),'Restore bridge color after radar alignment')
    b.evidence['radar']=records

import numpy as np

from edit import order_cell
from fair_curves import pchip
from proof import outboard,seams_at
from stage import HULL,FLOOR,RIM,WOOD


def covers(e,groups,zlo,zhi,lo,hi):
    ids=[]
    for group in groups:
        for i in e.groups[group]:
            v=e.meshes[i][0]
            if e.parts[i].get("id")!="701" or i in e.deleted:
                continue
            z0,z1=v[:,2].min(),v[:,2].max()
            if z0>=zlo-.00022 and z1<=zhi+.00022 and np.ptp(v[:4,2])<.00015 and np.ptp(v[4:,2])<.00015:
                if any(abs(v[:,1]-y).min()<.00018 for y in (lo,hi)):
                    ids.append(i)
    return ids


def zface(e,i):
    v=e.meshes[i][0]
    return v[4:,2].mean(),v[:4,2].mean()


def poles(e,ids,extra=()):
    a=np.sort(np.r_[np.array([zface(e,i) for i in ids]).ravel(),extra])
    groups=[[a[0]]]
    for j in a[1:]:
        if abs(j-groups[-1][-1])<.00021:
            groups[-1].append(j)
        else:
            groups.append([j])
    return np.array([round(float(np.mean(row)),5) for row in groups])


def locate(mesh,ids,y,top,z):
    seams=seams_at(mesh,ids,y,top)
    return outboard(seams,z,1.)[:,0]


def reslice(e,ids,all_knots,profile,role):
    items=[]
    for i in ids:
        lo,hi=[all_knots[np.argmin(abs(all_knots-u))] for u in zface(e,i)]
        take=all_knots[(all_knots>=lo)&(all_knots<=hi)]
        v=e.meshes[i][0]
        r=[]
        for x in take:
            t=(x-lo)/(hi-lo)
            p=v[4:]*(1.-t)+v[:4]*t
            p[:,2]=x
            r.append(profile(x,p))
        for a,b in zip(r,r[1:]):
            obj=order_cell(np.r_[b,a])
            e.split(i,obj,role)
            items.append(e.next_id-1)
    e.remove(ids,role)
    return items


def smooth(t):
    x=np.clip(t,0.,1.)
    return (3.-2.*x)*x*x


def rebuild_yellow(e):
    m=e.meshes
    hull=e.groups[HULL]
    below=seams_at(m,hull,3.0775,True)
    above=seams_at(m,hull,3.0775,False)
    p=np.array([87.06,91.66,94.73,97.8,102.,106.,110.,114.])
    upper=outboard(above,p,1.)[:,0]
    lower=outboard(below,p,1.)[:,0]
    assert np.isfinite(upper).all() and np.isfinite(lower).all()
    guide=.69*upper+.31*lower
    higher=seams_at(m,hull,4.28,True)
    above_y=outboard(higher,p,1.)[:,0]
    mate=guide-(above_y-guide)*(.2675/1.2025)
    sel=covers(e,[HULL],87.06,114.,2.81,3.0775)
    knots=poles(e,sel,p)
    def upper_join(z,v):
        v=v.copy()
        fall=smooth((z-87.06)/10.7)
        for y,line,w in ((3.0775,guide,fall),(2.81,mate,.53*fall*smooth((114.-z)/3.))):
            mask=abs(v[:,1]-y)<.00019
            width=float(pchip(p,line,[z])[0])
            v[mask,0]=(1.-w)*v[mask,0]+w*np.sign(v[mask,0])*width
        return v
    k0=reslice(e,sel,knots,upper_join,"黄标下围带与上壳共截面")

    ids=covers(e,[HULL,RIM,FLOOR,WOOD],91.66,97.8,5.39,5.50)
    s=np.array([91.66,94.73,97.8])
    at=seams_at(m,hull,5.5,False)
    edge=outboard(at,s,1.)[:,0]
    assert np.isfinite(edge).all()
    many=poles(e,ids,s)
    def deck_join(z,v):
        v=v.copy()
        x=float(pchip(s,edge,[z])[0])
        nominal=float(np.interp(z,s,edge))
        weight=smooth((z-91.66)/1.12)*smooth((97.8-z)/1.12)
        for y in (5.39,5.49,5.50):
            idx=abs(v[:,1]-y)<.00018
            target=x-weight*.33*(5.50-y)
            absolute=np.abs(v[:,0])
            outer=idx&(np.abs(absolute-nominal)<.12)
            inner=idx&(np.abs(absolute-(nominal-.40))<.12)
            v[outer,0]=target*np.sign(v[outer,0])
            v[inner,0]=(target-.40)*np.sign(v[inner,0])
        return v
    k1=reslice(e,ids,many,deck_join,"黄标露沿与上方船壳共边")
    e.plan["yellow"]=dict(join=knots.tolist(),join_ids=k0,deck=many.tolist(),deck_ids=k1,
                          layers=[3.0775,5.5],old=list(set(sel+ids)))


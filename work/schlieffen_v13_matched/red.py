import numpy as np

from base import HULL, FLOOR, WOOD, MARKED
from fair_curves import pchip


def fore_columns(edit):
    ids=[703,811,*range(6063,6075)]
    # Same widths on both sides of the lower red seam. Use only outer control
    # sections for the smooth curve, taking the short kink out at 106 m.
    knots=np.array([97.8,102.,106.,110.])
    samples=np.array([[8.012,7.978,7.6],[7.66,7.341,6.987],
                      [6.77552,6.7134,6.384],[6.147,6.0778,5.7493]])
    for level,track in enumerate((3.0775,2.81,1.54)):
        for k,z in enumerate(knots):
            found=[]
            for i in ids:
                v=edit.meshes[i][0]
                good=(v[:,0]>0)&(abs(v[:,1]-track)<.0002)&(abs(v[:,2]-z)<.00016)
                found.extend(v[good,0])
            if found:
                samples[k,level]=np.mean(found)
    def low_profile(i,z,v):
        out=v.copy()
        for j,track in enumerate((3.0775,2.81)):
            good=abs(out[:,1]-track)<.00013
            line=float(pchip(knots,samples[:,j],[z])[0])
            out[good,0]=np.sign(out[good,0])*line
        return out
    num0=transverse(edit,ids,knots,np.r_[knots,107.38,108.71],
                    "艏红标厚装甲过渡",low_profile)

    ids=[1401,1402,1403,1409,1410,1411,6036,6038,6045,6052]
    knots=np.array([96.265,97.8,102.,106.])
    scales=[]
    for z in knots:
        row=[]
        for low,high in ((4.279,4.281),(5.389,5.501)):
            hits=[]
            for i in ids:
                v=edit.meshes[i][0]
                ok=(v[:,0]>0)&(v[:,1]>=low)&(v[:,1]<=high)&(abs(v[:,2]-z)<.00019)
                hits.extend(v[ok,0])
            row.append(np.median(hits))
        scales.append(row)
    scales=np.asarray(scales)
    def high_profile(i,z,v):
        cursor=v.copy()
        for j,(y0,y1) in enumerate(((4.279,4.281),(5.389,5.501))):
            ok=(cursor[:,1]>=y0)&(cursor[:,1]<=y1)
            val=float(pchip(knots,scales[:,j],[z])[0])
            cursor[ok,0]=np.sign(cursor[ok,0])*val
        return cursor
    num1=transverse(edit,ids,knots,np.r_[knots,100.6,104.55],
                    "艏红标舷板至甲板顺接",high_profile)
    return num0+num1


def aft_columns(edit):
    ids=[*range(6322,6327),*range(6330,6335),*range(6338,6343)]
    knots=np.array([-123.25,-121.,-118.85,-116.7,-114.35,-112.])
    # Existing broad armor shoulder flows down to a matched edge. Blend the
    # measured incoming ledge to a flush single edge towards the counter.
    lower=np.array([5.0068,5.5988,6.1123,6.5703,6.984,7.3655])
    upper=np.array([5.0079,5.6013,6.1498,6.576,6.8713,7.0111])
    ref=(lower+upper)*.5
    ref[-2:]=upper[-2:]
    ledge=np.maximum(lower-upper,0.)
    ledge[:4]=0.
    def aft_profile(i,z,v):
        u=v.copy()
        ok=abs(u[:,1]-3.0775)<.012
        t=abs(z-knots[0])>.0001 and abs(z-knots[-1])>.0001
        if t and ok.any():
            x=float(pchip(knots,ref,[z])[0])
            if i in range(6330,6335):
                x+=float(pchip(knots,ledge,[z])[0])
            u[ok,0]=x*np.sign(u[ok,0])
        return u
    half=(knots[1:]+knots[:-1])*.5
    return transverse(edit,ids,knots,np.r_[knots,half[[1,3,4]]],"艉红标装甲肩顺接",aft_profile)


def transverse(edit, ids, knots, targets, role, profile):
    # Process every course touching the revised edge using the same
    # longitudinal cuts. Interpolate unchanged dimensions from each part.
    result=[]
    for i in ids:
        v=edit.meshes[i][0]
        start,end=v[4:,2].mean(),v[:4,2].mean()
        lo,hi=(float(knots[np.argmin(abs(knots-z))]) if abs(knots-z).min()<.00016 else
               round(float(z),4) for z in (start,end))
        sections=sorted(set([lo,hi]+[float(z) for z in targets if lo+.00017<z<hi-.00017]))
        rows=[]
        for z in sections:
            f=(z-lo)/(hi-lo)
            q=(1.-f)*v[4:]+f*v[:4]
            q[:,2]=z
            rows.append(profile(i,z,q))
        for a,b in zip(rows,rows[1:]):
            edit.replace_701(edit.parts[i],np.r_[b,a])
            edit.split(i,np.r_[b,a],role)
            result.append(edit.next_id-1)
    edit.remove(ids,role)
    edit.plan.setdefault("marked",[]).append(dict(region=role,old=ids,new=result,targets=sorted(targets.tolist())))
    return len(result)-len(ids)


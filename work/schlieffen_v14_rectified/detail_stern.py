from pathlib import Path
p=Path(__file__).with_name("stern_lane.py")
s=p.read_text(encoding="utf8")
a=s.index('    ids=[]');b=s.index('    # Rebuild the complete lower sleeve',a)
s=s[:a]+'''    ids=[]
    added_seat=[]
    middle_levels=[]
    for j in range(n):
        k=(j+1)%n
        rows=[outer,mid,seat] if j not in (l-1,n-1) else [outer,seat]
        added_seat.append(seat[j])
        if j not in (3,4,5):
            for a,b in zip(rows,rows[1:]):
                v=np.array([a[j],a[k],b[k],b[j]])
                ids.append(e.slab(HULL,v,v+[0.,0.,.105],SHELL,role="艉柱横竖共面整板",armor=0))
            continue
        # Carry three short central divisions all the way to the ring.
        # Each bottom edge stays on its unmodified armor seam.
        base=(outer[j]+outer[k])*.5
        middle=(mid[j]+mid[k])*.5
        mask=np.argsort(mid[:l,0])
        middle[2]=.55*middle[2]+.45*pchip(mid[:l][mask,0],mid[:l][mask,2],[middle[0]])[0]
        a=(seat[j]+seat[k])*.5
        axispos=(a-ring.center)@ring.frame[:,1]
        angle=(dirs[j]+dirs[k])*.5
        angle/=np.linalg.norm(angle)
        top=ring.points(angle[None,:],JOINT,axispos)[0]
        added_seat.append(top)
        middle_levels.append(middle.tolist())
        splits=(base,middle,top)
        for a,b,u,v in zip(rows,rows[1:],splits,splits[1:]):
            for shape in ((a[j],u,v,b[j]),(u,a[k],b[k],v)):
                poly=np.asarray(shape)
                ids.append(e.slab(HULL,poly,poly+[0.,0.,.105],SHELL,role="艉环下缘顺弧竖板",armor=0))

''' +s[b:]
s=s.replace('op["joints"][-2]=[op["exterior"],seat.tolist()]','op["joints"][-2]=[op["exterior"],np.asarray(added_seat).tolist()]')
s=s.replace('before_liner=low_ids,boundary=outer.tolist(),collar=op["exterior"])','before_liner=low_ids,boundary=outer.tolist(),collar=op["exterior"],curve_divisions=middle_levels)')
p.write_text(s,encoding="utf8")


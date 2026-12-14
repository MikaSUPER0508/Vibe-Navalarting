from pathlib import Path
p=Path(__file__).with_name("bow_rect.py")
s=p.read_text(encoding="utf8")
a=s.index('        def fit(theta');b=s.index('        trim,seat=points(clean_angles)',a)
s=s[:a]+'''        def fit(a,b,depth=0):
            pts=np.array([a[0],a[1],b[1],b[0]])*mirror
            try:
                i=e.slab(HAWSE,pts,back(pts),SHELL,role=label+"短口缘过渡",armor=20)
            except ValueError:
                if depth==3:
                    raise
                mid=(a+b)*.5
                fit(a,mid,depth+1)
                fit(mid,b,depth+1)
            else:
                rim.append(i)
        for theta,next_theta in zip(angles,np.r_[angles[1:],close]):
            a,b=points([theta,next_theta])
            fit(a,b)
            clean_angles.append(theta)
''' +s[b:]
p.write_text(s,encoding="utf8")


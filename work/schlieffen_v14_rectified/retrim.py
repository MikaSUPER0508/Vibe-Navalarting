from pathlib import Path
p=Path(__file__).with_name("bow_rect.py")
s=p.read_text(encoding="utf8")
s=s.replace("from apertures import BOW_RECESS, transition","from apertures import BOW_RECESS, projected_rim\nfrom edit import order_cell")
a=s.index("        trim=[]");b=s.index("        outline=Polygon",a)
s=s[:a]+'''        angles=[]
        for theta,next_theta in zip(raw,np.r_[raw[1:],close]):
            n=max(1,int(np.ceil(abs(theta-next_theta)/.50)))
            angles.extend(np.linspace(theta,next_theta,n,endpoint=False))
        def points(theta):
            a=np.c_[np.cos(theta),np.sin(theta)]
            seat=ring.points(a,JOINT,loc)
            trim=projected_rim(rect,(1,2),seat_center[1:],seat[:,1:]-seat_center[1:])
            return trim,seat
        trim,seat=points(angles)
''' + s[b:]
s=s.replace('        rim=transition(e,np.array(trim)*mirror,seat*mirror,back,SHELL,label+"短口缘过渡",armor=20,group=HAWSE)',
'''        rim=[]
        clean_angles=[]
        def fit(theta,next_theta,depth=0):
            a,b=points([theta,next_theta])
            pts=np.array([a[0],a[1],b[1],b[0]])*mirror
            try:
                i=e.slab(HAWSE,pts,back(pts),SHELL,role=label+"短口缘过渡",armor=20)
            except ValueError:
                if depth==3:
                    raise
                mid=(theta+next_theta)*.5
                fit(theta,mid,depth+1)
                fit(mid,next_theta,depth+1)
            else:
                clean_angles.append(theta)
                rim.append(i)
        for theta,next_theta in zip(angles,np.r_[angles[1:],close]):
            fit(theta,next_theta)
        trim,seat=points(clean_angles)''')
p.write_text(s,encoding="utf8")


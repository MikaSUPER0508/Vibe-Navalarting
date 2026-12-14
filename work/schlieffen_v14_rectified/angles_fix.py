from pathlib import Path
p=Path(__file__).with_name("bow_rect.py")
s=p.read_text(encoding="utf-8-sig")
a=s.index('        local=np.linalg.solve');b=s.index('        outline=Polygon',a)
s=s[:a]+'''        loc=-.052+(c-ring.center)@axes[:,1]
        seat_center=ring.center+axes[:,1]*loc
        local=np.linalg.solve(axes[[1,2]][:,[0,2]],(rect[:,1:]-seat_center[1:]).T).T/ring.radii
        raw=np.unwrap(np.arctan2(local[:,1],local[:,0]))
        direction=np.sign(raw[-1]-raw[0])
        close=raw[0]+direction*2*np.pi
        trim=[]
        ang=[]
        for i,(theta,next_theta) in enumerate(zip(raw,np.r_[raw[1:],close])):
            k=(i+1)%len(rect)
            n=int(np.ceil(abs(theta-next_theta)/.55))
            for t in np.arange(n)/n:
                trim.append(rect[i]*(1.-t)+rect[k]*t)
                ang.append(theta*(1.-t)+next_theta*t)
        r=np.c_[np.cos(ang),np.sin(ang)]
        seat=ring.points(r,JOINT,loc)
''' +s[b:]
s=s.replace('rim=transition(e,rect*mirror,seat*mirror','rim=transition(e,np.array(trim)*mirror,seat*mirror')
p.write_text(s,encoding="utf8")


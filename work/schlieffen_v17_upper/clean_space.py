from pathlib import Path
w=Path(__file__).parent
p=w/"model17.py"
s=p.read_text(encoding="utf-8-sig")
s=s.replace('def triangulation(q):','''def good_quad(c):
    if len(c)!=4:
        return False
    v=np.roll(c,-1,axis=0)-c
    v0=np.roll(v,-1,axis=0)
    cross=v[:,0]*v0[:,1]-v[:,1]*v0[:,0]
    magnitude=np.linalg.norm(v,axis=1)*np.linalg.norm(v0,axis=1)
    return (np.min(abs(cross))>1.e-5 and np.min(abs(cross)/np.maximum(magnitude,1.e-9))>.045
            and (np.min(cross)>0. or np.max(cross)<0.))


def triangulation(q):''')
s=s.replace('if len(coords)==4 and not q.interiors and q.convex_hull.area-q.area<.0000001:','if good_quad(coords) and not q.interiors:')
s=s.replace('c.geom_type=="Polygon" and len(c.exterior.coords)==5 and c.convex_hull.area-c.area<1e-7','c.geom_type=="Polygon" and not c.interiors and good_quad(np.array(c.exterior.coords)[:-1])')
p.write_text(s,encoding="utf8")
p=w/"upper17.py";s=p.read_text(encoding="utf-8-sig")
s=s.replace('body=scale(q,xfact=.77,yfact=.79,origin="centroid")','''ll,ff,rr,aa=q.bounds
                        mask=stadium(q.centroid.x,q.centroid.y,(rr-ll)*.62,(aa-ff)*.70,8)
                        body=mask.intersection(q.buffer(-.12)).convex_hull.simplify(.16)''')
p.write_text(s,encoding="utf8")


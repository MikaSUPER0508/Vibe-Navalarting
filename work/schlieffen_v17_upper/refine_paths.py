from pathlib import Path
w=Path(__file__).parent
p=w/"rail17.py";s=p.read_text(encoding="utf8")
s=s.replace("from shapely.geometry import Polygon","from shapely.geometry import Polygon,LineString,MultiPoint\nfrom shapely.ops import unary_union")
s=s.replace("from model17 import RAIL,GRAY","from model17 import RAIL,GRAY,BODY,STACK\nfrom inspect_inputs import cut")
s=s.replace("keep_nodes(rows,tol=.025)","keep_nodes(rows,tol=.056)")
s=s.replace('''def platform_rails(e,density=8.4):
    regions=[]''','''def platform_rails(e,density=9.3):
    available=[]
    for i in e.mesh_members((BODY,STACK)):
        m=e.tris(i)
        if m is not None:
            available.append((float(m[:,:,1].min()),float(m[:,:,1].max()),m))
    footprints={}
    def covered(h):
        if h not in footprints:
            seen=[]
            y=h+.31
            for lo,hi,tri in available:
                if lo+1.e-5<y<hi-1.e-5:
                    a=cut(tri,1,y).reshape(-1,3)
                    if len(a)>2:
                        p=MultiPoint(a[:,[0,2]]).convex_hull
                        if p.area>.015:
                            seen.append(p)
            footprints[h]=unary_union(seen).buffer(.043)
        return footprints[h]''')
s=s.replace("short=buf.simplify(.40,preserve_topology=True)","short=buf.simplify(.55,preserve_topology=True)")
s=s.replace('''                    track(e,np.r_[q[0],h,q[1]],np.r_[p[0],h,p[1]],"平台栏杆·"+plan["name"])''','''                    if covered(h).intersection(LineString([p,q])).length>.083:
                        continue
                    if buf.exterior.is_ccw:
                        track(e,np.r_[p[0],h,p[1]],np.r_[q[0],h,q[1]],"平台栏杆·"+plan["name"])
                    else:
                        track(e,np.r_[q[0],h,q[1]],np.r_[p[0],h,p[1]],"平台栏杆·"+plan["name"])''')
p.write_text(s,encoding="utf8")
p=w/"upper17.py";s=p.read_text(encoding="utf8")
s=s.replace('''            if bounds[0]>.1:''','''            if "烟囱环行" in label or "烟囱邻接" in label:
                shell=p.convex_hull
                if shell.area<1.30*p.area:
                    p=shell
                    objects=[(p,"")]
            if bounds[0]>.1:''')
p.write_text(s,encoding="utf8")
p=w/"build17.py";s=p.read_text(encoding="utf8").replace("default=9.1","default=10.35").replace("default=8.4","default=9.3")
p.write_text(s,encoding="utf8")


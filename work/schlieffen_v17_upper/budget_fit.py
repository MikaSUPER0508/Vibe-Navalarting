from pathlib import Path
w=Path(__file__).parent
p=w/"model17.py";s=p.read_text(encoding="utf8")
s=s.replace('    parts=[t for t in triangulate(q)','''    if not q.interiors and q.convex_hull.area-q.area<1.e-6:
        # Cut a convex platform into consecutive quadrilaterals instead
        # of triangulating every curved edge into three small solid cells.
        c=np.asarray(q.exterior.coords)[:-1]
        if len(c)%2:
            edge=np.linalg.norm(np.roll(c,-1,axis=0)-c,axis=1)
            i=int(np.argmax(edge))
            c=np.insert(c,i+1,(c[i]+c[(i+1)%len(c)])*.5,axis=0)
        for off in range(len(c)):
            d=np.roll(c,off,axis=0)
            attempt=[d[[0,j,j+1,j+2]] for j in range(1,len(d)-1,2)]
            if all(good_quad(a) for a in attempt):
                return attempt
    parts=[t for t in triangulate(q)''')
p.write_text(s,encoding="utf8")

p=w/"upper17.py";s=p.read_text(encoding="utf8")
s=s.replace('p=p.buffer(.037,join_style=2).buffer(-.037,join_style=2).simplify(.18)','''p=p.buffer(.075,join_style=2).buffer(-.075,join_style=2).simplify(.41)
        if p.area>.5 and (p.convex_hull.area-p.area)/p.area<.085 and not p.interiors:
            p=p.convex_hull''')
s=s.replace('    tower=shaped_shell','    shaped_shell').replace('"多层指挥塔曲面")','"多层指挥塔曲面",12)').replace('"舰桥顶屋侧壁",12)','"舰桥顶屋侧壁",8)')
s=s.replace('(18.05,4.26,4.66),(21.46,3.94,4.54),','(21.46,3.94,4.54),')
s=s.replace('body=mask.intersection(q.buffer(-.12)).convex_hull.simplify(.16)','body=mask.intersection(q.buffer(-.12)).convex_hull.simplify(.35)')
p.write_text(s,encoding="utf8")

p=w/"stack17.py";s=p.read_text(encoding="utf8")
a=s.index("LEVELS="); b=s.index("\n\n",a)
s=s[:a]+'''LEVELS=((8.055,3.20,5.77),(10.285,2.94,5.68),
        (22.63,2.90,5.37),(23.06,3.06,5.63),(25.58,2.54,5.18))''' +s[b:]
s=s.replace("capsule(z,0.,x,l,16)","capsule(z,0.,x,l,12)").replace("k>=5","k>=3").replace("k in (1,4)","k in (0,2)")
p.write_text(s,encoding="utf8")

p=w/"hull17.py";s=p.read_text(encoding="utf8")
s=s.replace('EXTRA=np.array([89.54,90.88,92.43,97.08,98.66,101.33,103.32])','EXTRA=np.array([89.54,98.66,103.32])')
p.write_text(s,encoding="utf8")
p=w/"rail17.py";s=p.read_text(encoding="utf8")
s=s.replace("def platform_rails(e,density=3.35):","def platform_rails(e,density=8.4):").replace("short=buf.simplify(.17,preserve_topology=True)","short=buf.simplify(.40,preserve_topology=True)")
s=s.replace("                if d<.51:","                if d<.90:")
s=s.replace("                if h<22",'''                if abs(poly.centroid.x)>3. and poly.area<18:
                    tip=max(abs(buf.bounds[0]),abs(buf.bounds[2]))
                    if abs(center[0])<tip-.56:
                        continue
                if h<22''')
p.write_text(s,encoding="utf8")

p=w/"build17.py";s=p.read_text(encoding="utf8").replace('default=5.9','default=9.1').replace('default=3.7','default=8.4')
p.write_text(s,encoding="utf8")


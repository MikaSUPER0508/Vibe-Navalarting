from pathlib import Path
p=Path("work/petro_v24_masts/build_v24.py")
s=p.read_text(encoding="utf-8-sig")
s=s.replace("    block((-.801,31.65,-21.0255),(.801,32.145,-20.895),aft,DARK)","""    dish=prism([(-.801,-21.0255),(.801,-21.0255),(.801,-20.865),(-.801,-20.865)],
               31.65,32.165)
    dish[dish[:,1]>32,2]+=.131
    add(ng.make_vertex_hull(nid(),dish,DARK,0,5,False,7),aft)""")
s=s.replace("        rod((3.30*s,9.355,-12.671),(2.827*s,20.355,-12.657),.016,truss,WIRE)",
"""        rod((2.90*s,8.574,-12.671),(2.827*s,20.355,-12.657),.016,truss,WIRE)""")
s=s.replace("        rod((3.128*s,10.365,-13.935),(2.535*s,20.37,-12.97),.025,truss,WIRE)",
"""        rod(p(10.365),(2.535*s,20.37,-12.97),.025,truss,WIRE)""")
i=s.index("    def block(")
j=s.index("    def panel(",i)
s=s[:i]+s[j:]
i=s.index("    # Check the support beneath all")
s=s[:i]+"""    # The finished floor sits against the actual polygonal cylinder, with a
    # measured 1 mm allowance hidden under the original pedestal.
    blue_top=[]
    for i in batches[blue]:
        v,f=ng.mesh(after[i])
        blue_top.extend(v[f][np.all(abs(v[f][:,:,1]-15.3355)<.000003,axis=1)][:,:,[0,2]])
    blue_top=np.asarray(blue_top)
    sample_z=np.linspace(min(inner[:,1])+.02,max(inner[:,1])-.02,167)
    edges=[]
    for z in sample_z:
        spans=cross(blue_top,z)
        assert len(spans)==2,(z,spans)
        limit=hole_width(z)
        assert abs(spans[0][1]+limit)<.000025 and abs(spans[1][0]-limit)<.000025
        expected=exterior(z)
        edges.extend([abs(spans[0][0]-expected[0]),abs(spans[-1][-1]-expected[1])])
    assert max(edges)<.00015,max(edges)
"""+s[i:]
p.write_text(s,encoding="utf-8")

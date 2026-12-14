from pathlib import Path
p=Path("work/petro_v24_masts/build_v24.py")
s=p.read_text(encoding="utf-8-sig")
a=s.index("    for pt in [(-1.115")
b=s.index("    # Use one span",a)
s=s[:a]+s[b:]
s=s.replace("    rod((-1.53,13.081,-15.095),(1.53,13.081,-15.095),.092,truss)",
"""    rod((-1.53,13.081,-15.095),(1.53,13.081,-15.095),.092,truss)
    for sign in (-1,1):
        rod((2.40*sign,17.49,-13.92),(1.27*sign,14.30,-15.23),.062,truss)
        rod((.46*sign,24.29,-21.20),(.27*sign,23.53,-18.32),.047,aft,DARK)""")
a=s.index("        nodes=[]",s.index("    def side_route"))
b=s.index("    upper_label",a)
s=s[:a]+"""        nodes=[]
        for qz in z:
            if lo+.00003<qz<hi-.00003:
                p,q=top_edge(qz-.000025,s),top_edge(qz+.000025,s)
                if abs(p-q)>.045:
                    nodes.extend([(p,qz),(q,qz)])
                    continue
                side_x=(p+q)/2
            else:
                side_x=top_edge(qz+(.000035 if qz==lo else -.000035),s)
            nodes.append((side_x,qz))
        p=simplify(nodes,.025)
        d=np.diff(p,axis=0)
        n=s*np.c_[-d[:,1],d[:,0]]/np.linalg.norm(d,axis=1)[:,None]
        sm=n[:-1]+n[1:]
        fac=np.sum(sm*n[1:],axis=1)
        n=np.vstack((n[0],sm/np.maximum(fac[:,None],.28),n[-1]))
        return p+.065*n
"""+s[b:]
# Remove import-time diagnostic of the OBJ source from the shared scratch probe.
p.write_text(s,encoding="utf-8")
a=Path("work/petro_v24_masts/deck_sections.py")
s=a.read_text(encoding="utf-8-sig")
i=s.index("print('AFT LOWER OBJECT GEOMETRY')")
j=s.index("def floor_faces",i)
a.write_text(s[:i]+s[j:],encoding="utf-8")

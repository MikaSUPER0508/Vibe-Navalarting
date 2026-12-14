from pathlib import Path
w=Path(__file__).parent
p=w/"verification_v14.py";s=p.read_text(encoding="utf8")
s=s.replace('from verify import read_geometry','from verify import read_geometry\nfrom check_bow_exposure import visible\nfrom quality_read import shape')
s=s.replace('("斜座","基座")','("下槛","基座")')
a=s.index('    result=dict(candidate');pre='''    direction=[]
    bow_visibility=[]
    for k,op in enumerate(plan["openings"]):
        part=p[op["exterior"]]
        center=rvec(part,"position")
        nvec=ng.rotation(part.find("rotation"))[:,1]
        nodes=np.asarray(op["clear_path"])
        assert (nodes[0]-center)@nvec>0. and (nodes[2]-center)@nvec<0.
        if op["name"].startswith("艏"):
            side=np.sign(center[0])
            assert nvec[0]*side>0. and nvec[2]>0.
            assert abs(nodes[2,0])<abs(nodes[1,0])
            row=plan["bow"][k]
            bow_visibility.append(dict(name=op["name"],
                                       before=visible(m0,p0,g0,V13["openings"][k],side),
                                       after=visible(m,p,g,op,side,row["liner"])))
        else:
            assert nvec[2]<0.
        direction.append(dict(name=op["name"],center=center.tolist(),normal=nvec.tolist()))
    assert not any(v for row in bow_visibility for v in row["after"])
    red_profile=shape(plan,m0,m,g0,g)
    assert red_profile[1]["p90_mm"]<.70*red_profile[0]["p90_mm"]
'''
s=s[:a]+pre+s[a:]
s=s.replace('stern_liner_pixels_outside_mouth=intrusion,fairlead=guides,','stern_liner_pixels_outside_mouth=intrusion,fairlead=guides,\n                bow_liner_visibility=bow_visibility, mouth_directions=direction, red_OBJ_fit=red_profile,')
p.write_text(s,encoding="utf8")
p=w/"quality_read.py";s=p.read_text(encoding="utf8")
a=s.index('    got=[]');b=s.index('    return got',a)
s=s[:a]+'''    samples=[maxx(m,g[HULL]+g[HAWSE]+g[RIM],yz) for m,g in ((before,groups0),(after,groups1))]
    ok=np.isfinite(x)&np.isfinite(samples[0])&np.isfinite(samples[1])
    got=[]
    for guess in samples:
        err=np.abs(x[ok]-guess[ok])*1e3
        got.append(dict(points=int(ok.sum()),median_mm=float(np.median(err)),
                        p90_mm=float(np.quantile(err,.9)),rms_mm=float(np.sqrt(np.mean(err**2)))))
''' +s[b:]
p.write_text(s,encoding="utf8")
p=w/"stage.py";s=p.read_text(encoding="utf8").replace("assert self.count()<2680,self.count()","assert self.count()==2600,self.count()");p.write_text(s,encoding="utf8")


from pathlib import Path
w=Path(__file__).parent
p=w/"hawse_obj.py";s=p.read_text(encoding="utf8")
s=s.replace("    outer_form=np.vstack((outer_form,)) \n","")
s=s.replace("(-.203,.050)","(-.203,.010)").replace("ring.install(edit,COLLAR,label","ring.install(edit,\"757D80\",label")
s=s.replace("flat-np.maximum(.012,depth)","flat-np.maximum(np.minimum(.012,modeled-.05),depth)")
p.write_text(s,encoding="utf8")
p=w/"proof_all.py";s=p.read_text(encoding="utf8")
s=s.replace("from path_check import segment_probes\n","").replace("from proof import armor, deck_z_seam, shaft_report","from proof import armor, deck_z_seam, shaft_report\nfrom path_check import segment_probes\nfrom base import rvec")
a=s.index('    paths=open_paths');b=s.index('    result=dict',a)
s=s[:a]+'''    paths=open_paths(m,{"openings":[q for q in plan["openings"] if "clear_path" not in q]})
    assert all(q["radial_probes"]["0.09"]["blocked"]==0 for q in paths)
    bow_paths=segment_probes(m,plan["openings"])
    assert all(segment["probes"]["0.12"]["blocked"]==0
               for q in bow_paths for segment in q["segments"])
    guides=verify_fairleads(plan,p,g,m)
    pockets=[]
    for q in plan["pockets"]:
        d=np.asarray(q["measured_depth_m"])
        part=p[q["ring"]]
        axis=ng.rotation(part.find("rotation"))[:,1]
        mouth=rvec(part,"position")+axis*.5*rvec(part,"scale")[1]
        ref=np.asarray(q["source_center_m"])
        gap=np.linalg.norm(mouth-ref)
        assert gap<.0101,(q["name"],gap)
        pockets.append(dict(name=q["name"], source_center_m=ref.tolist(),
                            saved_exposed_mouth_m=mouth.tolist(), source_mouth_offset_mm=float(gap*1000.),
                            normal=axis.tolist(), median_recess_mm=float(np.median(d)*1e3),
                            max_recess_mm=float(d.max()*1e3)))
''' +s[b:]
s=s.replace("reed_701=native","native_701=native").replace("paths=paths, fairleads=guides","stern_passages=paths, bow_passages=bow_paths, fairleads=guides")
p.write_text(s,encoding="utf8")


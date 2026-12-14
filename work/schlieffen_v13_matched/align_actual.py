from pathlib import Path

w=Path(__file__).parent
p=w/"hawse_obj.py";s=p.read_text(encoding="utf8")
s=s.replace('from loft import plate_inward','from loft import plate_inward\nfrom throat import local')
s=s.replace('    heights=grid[:,0,1]\n    for y,z in yz:\n        widths=np.array([np.interp(z,row[:,2],row[:,0]) for row in grid])','    for y,z in yz:\n        heights=np.array([np.interp(z,row[:,2],row[:,1]) for row in grid])\n        widths=np.array([np.interp(z,row[:,2],row[:,0]) for row in grid])')
a=s.index('    raw=sorted_profile(survey.outline');b=s.index('    c=center[1:]',a)
s=s[:a]+'''    _,_,vertices,_=local()
    # This is the continuous 12-edge rim of the tube circled in the
    # side-elevation screenshot, above the separate lower shell boundary.
    raw=vertices[[59,68,81,86,84,75,50,39,22,9,13,33]]
    center,frame,radii=fitted_ring(raw)
    radii*=np.array([.975/.84,.975/.86])
''' + s[b:]
s=s.replace('    crest=projected_rim(np.c_[np.zeros(len(BOW_RECESS)),BOW_RECESS],(1,2),c,directions)','''    outer_form=BOW_RECESS.copy()
    upper=outer_form[:,0]>6.7
    outer_form[upper,0]+=.22*(outer_form[upper,0]-6.7)
    outer_form=np.vstack((outer_form,)) 
    crest=projected_rim(np.c_[np.zeros(len(outer_form)),outer_form],(1,2),c,directions)''')
s=s.replace('(-.082,.046)','(-.203,.050)').replace('JOINT,-.014','JOINT,-.052').replace('positive.span[0]+.019','positive.span[0]+.030')
s=s.replace('        cut=.34','        cut=.89')
s=s.replace('        item["axis"][0]=ring.center.tolist()','''        item["axis"][0]=ring.center.tolist()
        # Continue through the original fixed upper throat, which is offset
        # from the midpoint of the wide oval on the forecastle.
        upper_joint=np.asarray(item["joints"][3][1]).mean(0)
        height=np.asarray(item["axis"][1])[1]
        preferred=ring.center+(upper_joint-ring.center)*(height-ring.center[1])/(upper_joint[1]-ring.center[1])
        item["axis"][1]=preferred.tolist()''')
s=s.replace('source_center_m=(center*mirror).tolist(), span_m=', 'source_center_m=(center*mirror).tolist(), normal=ring.frame[:,1].tolist(), span_m=')
p.write_text(s,encoding="utf8")
p=w/"fore.py";s=p.read_text(encoding="utf8").replace('i0,i1=np.searchsorted(LEVELS,(4.28,7.66))','i0,i1=np.searchsorted(LEVELS,(4.28,LEVELS[-1]))')
p.write_text(s,encoding="utf8")
p=w/"red.py";s=p.read_text(encoding="utf8").replace('103.03,104.03,105.04,','').replace('99.2,100.6,103.25,104.55','100.6,104.55')
p.write_text(s,encoding="utf8")


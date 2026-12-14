from pathlib import Path
p=Path(__file__).with_name("hawse_obj.py")
s=p.read_text(encoding="utf8")
needle='    center-=frame[:,1]*.085'
s=s.replace(needle,needle+'''
    starboard=next(spec for spec in V11_BUILD["openings"] if spec["name"]=="艏右舷")
    into_duct=unit(np.array(starboard["axis"][1])-center)
    frame=frame_for(.84*frame[:,1]-.46*into_duct,frame[:,0])''')
p.write_text(s,encoding="utf8")


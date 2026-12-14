from pathlib import Path
w=Path(__file__).parent
p=w/"fairleads.py";s=p.read_text(encoding="utf-8-sig").replace('                cap=face(.170,.30,.29,.70,.90,side*.046)\n','')
a=s.index('                ids.append(solid(shoulder,face')
b=s.index('                ids.append(solid(shoulder,tip',a)
s=s[:a]+s[b:]
p.write_text(s,encoding="utf8")

p=w/"red.py";s=p.read_text(encoding="utf8").replace('98.85,100.,101.05,','').replace('96.982,99.2','99.2').replace('np.r_[knots,half]','np.r_[knots,half[[1,3,4]]]')
p.write_text(s,encoding="utf8")

p=w/"counter.py";s=p.read_text(encoding="utf8")
a=s.index('    bands=[outer]');b=s.index('    new=[]',a)
s=s[:a]+'''    bands=[outer,seat]
''' + s[b:]
p.write_text(s,encoding="utf8")

p=w/"build_v13.py";s=p.read_text(encoding="utf8").replace('from red import aft_columns, fore_columns','from red import aft_columns, fore_columns\nfrom fairleads import fairleads')
s=s.replace('    edit.plan["openings"]=ops','    fairleads(edit)\n    print("all",edit.count(),flush=True)\n    edit.plan["openings"]=ops')
p.write_text(s,encoding="utf8")


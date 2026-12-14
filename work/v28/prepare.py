from pathlib import Path
t=Path('work/v27/build.py').read_text()
t=t.replace("exec(open('work/v27/survey.py').read().split('for lo,hi')[0])","exec(Path('work/v24/base.py').read_text().split('tree=E.parse')[0])\nimport json\nA=E.parse('outputs/St_Vincent_V22_OBJ.na').find('ship');M={p['instanceId']:p for p in json.load(open('work/seams_v17/parts.json',encoding='utf8'))};comp={i:k for ids,dim,area,c,k in json.load(open('work/v24/components.json')) for i in ids}")
t='from pathlib import Path\n'+t.replace("work/v27/input.na","work/v28/facades.na").replace('St_Vincent_V27_Bridge','St_Vincent_V28_2000').replace('work/v27/compare.png','work/v28/compare.png').replace('V27 NavalArt save','V28 NavalArt save').replace('<=1500','<=2000')
t=t.replace('bottom=v[:,1].min()<9.75 and v[:,1].max()<18',"""bottom=v[:,1].min()<9.75 and v[:,1].max()<18
 # Preserve the complete source masthead and the curved lower gallery shell.
 detailed_top=y>=30.70
 detailed_lower=(10.14<=y<14.9 and v[:,1].min()>10.28 and v[:,2].mean()>4)
 aft=(14.9<=y<22.30 and v[:,2].max()<-4.40 and v[:,2].min()>-8.35)""")
t=t.replace("if bottom or group[i]", "if bottom or detailed_top or detailed_lower or aft or group[i]")
t=t.replace("if 23.89<=y<30.70:continue","""if y>=23.89:continue
 if 10.14<=y<14.9 and v[:,1].min()>10.28 and v[:,2].mean()>4:continue
 if 14.9<=y<22.30 and v[:,2].max()<-4.40 and v[:,2].min()>-8.35:continue""")
Path('work/v28/build.py').write_text(t)

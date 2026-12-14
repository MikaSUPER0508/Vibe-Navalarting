from pathlib import Path
s=Path('build51.py').read_text()
s=s.replace('ids=[i for i in ids if V[i][:,2].min()>=87.0599 or i==299]','assert len(ids)==85').replace('V51','V52').replace('min()<84','min()<-127').replace('max()<84','max()<-127').replace('min()>129','min()>-92').replace('box(-2.519,87.061,5.499,126.26)','box(-1.039,-125.43,5.36,-93.611)').replace('h[2]>87.061 and l[2]<126.26','h[2]>-125.43 and l[2]<-93.611').replace('l[1]<5.499 and h[1]>-2.519','l[1]<5.36 and h[1]>-1.039')
s=s[:s.index('基于游戏目录')] + '''基于 V50，选取尾部 Z −125.51 至 −93.61 附近的 150 毫米全宽件，Y −1.04 至尾甲板下表面。舰艏完全沿用 V50，保留尾端及下方实心结构。\n\n''' + s[s.index('{len(ids)} 个'):].replace('6062','5917')
s=s.replace('dest=SAVES',"""assert all(V[i][:,2].max()<-93.6 for i in ids)
assert all(ET.tostring(f[i])==ET.tostring(p[i]) for i in p if i not in ids)
assert len(f)==7121
dest=SAVES""")
Path('build52.py').write_text(s)

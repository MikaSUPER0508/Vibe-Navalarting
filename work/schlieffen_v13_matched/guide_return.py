from pathlib import Path
p=Path(__file__).with_name("fairleads.py")
s=p.read_text(encoding="utf8")
s=s.replace('                shoulder=face(.287,.38,.36,.65,.94,side*.035)\n                back=face(.352,.40,.405,.60,1.,side*.025)\n                tip=face(.146,.26,.23,.737,.865,side*.057)',
'''                back=face(.352,.40,.405,.55,.877,side*.022)
                tip=face(.146,.32,.29,.662,.778,side*.057)
                keeper_root=face(.354,.37,.40,.84,.943,side*.022)
                keeper_tip=face(.163,.28,.245,.911,.982,side*.042)''')
s=s.replace('ids.append(solid(back,shoulder,"导缆器弧形压顶"))\n                ids.append(solid(shoulder,tip,"导缆器圆弧鼻端"))',
'''ids.append(solid(back,tip,"导缆器圆弧鼻端"))
                ids.append(solid(keeper_root,keeper_tip,"导缆器上导唇"))''')
s=s.replace('unobstructed_rays','unobstructed_rays')
p.write_text(s,encoding="utf8")


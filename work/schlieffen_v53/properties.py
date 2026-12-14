from pathlib import Path
s=Path('../schlieffen_v52_3/stock.py').read_text()
exec('import UnityPy,json,struct\nfrom pathlib import Path\nwanted=set("54 717 311 1515 1530 892 825 352 789 1295 1299 313 1252 1074".split())\n'+s[s.index('game='):].replace("(d/'live_stock.json')","Path('attr.json')"))




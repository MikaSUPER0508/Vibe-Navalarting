from pathlib import Path
p=Path(__file__).with_name("hawse_obj.py")
s=p.read_text(encoding="utf8")
s=s.replace('(-.17,.062)','(-.082,.046)').replace('JOINT,-.033','JOINT,-.014').replace('positive.span[0]+.028','positive.span[0]+.019')
s=s.replace('item["axis"][0]=near.mean(0).tolist()','item["axis"][0]=ring.center.tolist()')
p.write_text(s,encoding="utf8")


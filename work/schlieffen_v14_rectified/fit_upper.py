from pathlib import Path
w=Path(__file__).parent
p=w/"yellow_join.py";s=p.read_text(encoding="utf8")
old='''            delta=(x-nominal)-.33*(5.50-y)
            v[idx,0]+=weight*delta*np.sign(v[idx,0])'''
new='''            target=x-weight*.33*(5.50-y)
            absolute=np.abs(v[:,0])
            outer=idx&(np.abs(absolute-nominal)<.12)
            inner=idx&(np.abs(absolute-(nominal-.40))<.12)
            v[outer,0]=target*np.sign(v[outer,0])
            v[inner,0]=(target-.40)*np.sign(v[inner,0])'''
assert old in s
s=s.replace(old,new)
p.write_text(s,encoding="utf8")
p=w/"stage.py";s=p.read_text(encoding="utf8").replace('self.count()<=2600','self.count()==2600');p.write_text(s,encoding="utf8")


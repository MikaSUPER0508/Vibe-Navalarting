from shapes import *
d={}
for line in source_hull.__globals__['OBJ'].open(encoding='utf-8-sig'):
 if line.startswith('o '):o=line.split()[1]
 if line.startswith('v ') and o.startswith('gm'):d.setdefault(o,[]).append(list(map(float,line.split()[1:4])))
for o,v in d.items():
 a=np.array(v)*15;l,h=a.min(0),a.max(0)
 if -72<h[2]<-56 and abs(l[0])<7 and h[1]>5.6: print(o,l.round(4),h.round(4))

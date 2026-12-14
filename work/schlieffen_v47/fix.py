from pathlib import Path
f=Path('stairs.py')
s=f.read_text().replace('span(a,mid,1.0435);span(mid,A,1.0435)','span(mid,A,1.0435)').replace('def stage(name):','''for i in [62076,62084,62077,62085,62079,62087,260001,260003]:
 u=r.edits[i]=clone(p[i]);x,y,z=xyz(u)
 low=cast(x,z,y+.15)[0][0]
 top={62076:10.391,62084:10.391,62077:12.788,62085:12.788,62079:18.334,62087:18.334,260001:10.381,260003:10.381}[i]
 v=xyz(u,'scale');v[1]=(top-low)/3
 setv(u,'scale',v);setv(u,'position',[x,low,z])
def stage(name):''')
f.write_text(s)

from pathlib import Path
f=Path('build.py');s=f.read_text().replace(" try:w=orient(v)",''' try:
  opts=[]
  for j in range(4):
   b,d,e,h=np.roll(np.arange(4),j)
   if abs(a[b,1]-a[d,1])<.000001:continue
   for l,t in [(0,1),(1,0)]:
    qv=v[[2*b+l,2*d+l,2*b+t,2*d+t,2*h+l,2*e+l,2*h+t,2*e+t]]
    if qv[:4,2].mean()-qv[4:,2].mean()<.000001:continue
    n=np.cross(qv[1]-qv[0],qv[2]-qv[0])
    if n[2]>0:opts.append((abs(n[2]),qv))
  w=max(opts,key=lambda it:it[0])[1]''');f.write_text(s)

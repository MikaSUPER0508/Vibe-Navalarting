from pathlib import Path
a=Path('build.py')
s=a.read_text()
s=s[:s.index('for j in range(len(Z)-1):')]+'''
for j in range(len(Z)-1):
 mid=(Z[j]+Z[j+1])/2
 thick=80 if mid<-62 or -49<mid<-37 or mid>43 else 50
 for k in range(6):
  def at(t,mode):
   return np.array(face(j,k,mode))*(1-t)+np.array(face(j+1,k,mode))*t
  cut=.12/(Z[j+1]-Z[j])
  start=cut if j==0 else 0
  end=1-cut if j==len(Z)-2 else 1
  if start or end<1:
   a,b=(0,start) if start else (end,1)
   mm=([50,75,150,220,300,80] if start else [50,75,75,260,300,80])[k]
   add(np.vstack([at(b,'full'),at(a,'full')]),mm,'end')
  for mode in (['full'] if k in (0,5) else ['left','right']):
   add(np.vstack([at(end,mode),at(start,mode)]),thick if k==5 else 50 if k==0 else (60 if thick==80 else 50),['floor','side','side','side','side','roof'][k])
'''+s[s.index("out=K/"):]
a.write_text(s)

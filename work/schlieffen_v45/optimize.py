from pathlib import Path
f=Path('build.py');s=f.read_text().replace('for j in range(4):\n   b,d,e,h=np.roll(np.arange(4),j)','for j in range(8):\n   b,d,e,h=np.roll(np.arange(4)[::1 if j<4 else -1],j%4)')
s=s.replace("skip['orientation']+=q.area","skip['fallback' if exact else 'orientation']+=q.area")
s=s.replace("if color(u)=='6F7275' and ts[:,:,1].mean()<12:\n   if abs(ts[:,:,0].mean())<abs(xyz(u)[0]):continue","""if color(u)=='6F7275':
   if abs(ts[:,:,0].mean())<abs(xyz(u)[0]):continue
   if np.ptp(ts[:,:,2])>1.5 and np.ptp(ts[:,:,0])<.5:continue""")
s=s.replace('idx=raster(c);','idx=raster(c,24);')
f.write_text(s)

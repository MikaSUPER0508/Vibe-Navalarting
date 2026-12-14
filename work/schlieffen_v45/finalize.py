from pathlib import Path
f=Path('build.py')
s=f.read_text().replace("a=np.vstack((a,a[0]+(a[2]-a[0])*.0002/np.linalg.norm(a[2]-a[0])))","""tip=a[0].copy()
  a=np.vstack((a,tip+(a[2]-tip)*.0002/np.linalg.norm(a[2]-tip)))
  a[0]=tip+(a[1]-tip)*.0002/np.linalg.norm(a[1]-tip)""").replace('for off in [0,.006]','for off in [-.00032,.006]')
s=s.replace("idx=raster(c,24);np.save('result.npy',idx);view(c,idx,'paint')","""idx=raster(c,24)
hidden=set(patches)-set(np.unique(idx//256).tolist())
for i in hidden:
 del patches[i];del r.additions[i]
for k in r.membership:r.membership[k]=[i for i in r.membership[k] if i not in hidden]
c=r.commit(out)
print('culled',len(hidden),len(patches),len(c),flush=True)
(K/'patches.json').write_text(json.dumps(patches))
idx=raster(c,24);np.save('result.npy',idx);view(c,idx,'paint')""")
f.write_text(s)

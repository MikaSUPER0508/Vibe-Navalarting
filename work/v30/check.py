from build import *
t=np.concatenate([get(e)[F] for e in parts]);sys.path.insert(0,'work/v29');from probe import hits
for y in [16.55,19.15,21.65]:print('center',y,sorted(set(x for x,i in hits(t,y,-.51))))
for k,y in [(0,4.051),(1,8.511),(2,9.3194)]:
 ringid=0 if k==0 else k+1
 xy=np.c_[X[ringid],Z[ringid]];poly=Polygon(np.concatenate([xy,np.flip(xy*[-1,1],axis=0)]))
 print('section boundary error m',y,poly.boundary.hausdorff_distance(section(y).boundary))
d=dict(source=src,result=t)
exec(Path('work/v23/render.py').read_text().replace("d=np.load('work/v23/compare.npz')","").replace('V23 NavalArt save','V30 NavalArt save').replace('outputs/St_Vincent_V23_comparison.png','work/v30/compare.png'))

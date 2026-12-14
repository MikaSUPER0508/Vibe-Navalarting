from verify_hull import *
from survey import cut
from loft import profile,deck_raw
from rebuild_hull import *
ht,hc,hg,hv,ids,hi=basic(OUT/NAME)
q,j=cut(T,FORE+1e-5)
ok=(q[:,:,0].max(1)>3.39)&(q[:,:,1].max(1)>5.27)
print('source');print(q[ok,:,:2].round(6))
q,j=cut(ht[np.isin(hg,['甲板','船壳放样'])],FORE-1e-5)
ok=(q[:,:,0].max(1)>3.39)&(q[:,:,1].max(1)>5.27)
print('native');print(q[ok,:,:2].round(6))
print('folded part',hv[ids==267],json.loads((D/'manifest.json').read_text('utf8'))['parts'][266])


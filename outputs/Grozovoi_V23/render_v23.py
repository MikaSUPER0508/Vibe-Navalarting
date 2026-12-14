
from build_v23 import *
from upper_v23 import source
import review_v8 as W
sys.path.insert(0,str(D.parent/'Grozovoi_V18'))
import review as V
O=__import__('build_v1')
_,t,c=O.preview.source_mesh()
keys=['midfront0','midfront118','midfront2','midfront3','midfront5','midback1','midback2','midback3','midback90','midback103']
ts=[source(k) for k in keys]
cs=[]
for k,f in zip(keys,ts):
    col=np.tile(W.B.preview.color('788994'),(len(f),1))
    if k.endswith('3'):
        u=f.mean(1)
        v=u[:,2]+.302*(u[:,1]-6.)
        cy=8.65 if k=='midfront3' else -23.24
        col[u[:,1]-.27455*(v-cy)>10.02]=W.B.preview.color('333A40')
    cs.append(col)
ref=(np.concatenate([t]+ts),np.concatenate([c]+cs))
V.preview(D/'Grozovoi_V23_Superstructure.png',
    [('OBJ x15',ref),('V23',W.scene(OUT))],[
        ('Main structure profile',[1,.09,.02],[0,8,0],[47,9],22),
        ('Forebridge and both funnels',[.74,.55,.71],[0,8,2],[26,11],34),
        ('Aft funnel and deckhouse',[.72,.62,-.51],[0,8,-24],[13.1,6.3],49),
    ])
V.preview(D/'Grozovoi_V23_Bow.png',
    [('OBJ x15',ref),('Marked V22',W.scene(BASE)),('V23',W.scene(OUT))],[
        ('Starboard faired surfaces',[1,.08,.30],[0,3.05,61.5],[9.5,4.1],54),
        ('Port quarter',[-.89,.30,.64],[0,3.1,62.1],[9.3,4.6],53),
    ])


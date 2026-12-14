
from survey_v23 import *
import review_v8 as W
sys.path.insert(0,str(D.parent/'Grozovoi_V18'))
import review as V
from verify_v19 import mesh as cat
from validate_v8 import exterior
O=__import__('build_v1')
keys=['midfront0','midfront118','midfront2','midfront3','midfront5','midback1','midback2','midback3','midback90','midback103','bow1','stern12']
s0=[O.V[O.C[k]] for k in keys]
_,t,c=O.preview.source_mesh()
palette=['C19E73','B6C38A','926F90','BE796D','A693B5','BB9E6E','C3BE86','A78265','83AAC3','99779B','9AA7B9','9AA7B9']
newscene=(np.concatenate([t]+s0),np.concatenate([c]+[np.repeat([W.B.preview.color(k)],len(tr),axis=0) for k,tr in zip(palette,s0)]))
V.preview(D/'survey.png',[('OBJ structural components',newscene),('V22',W.scene(BASE))],[
 ('Superstructure side profile',[1,.14,.03],[0,8,0],[56,10.5],14),
 ('Bow marked surfaces',[1,.16,.35],[1.25,3.3,61],[8.6,4.3],49)])
t=cat(ps,gs['Bow Hull']+gs['Anchor Recesses'])
for y in (.3191,1.15,1.7,2.25,2.67,3.,3.65,4.3,4.8,5.18):
 z=np.arange(53,68.001,.75)
 pts=np.c_[np.full(len(z),y),z]
 a=exterior(pts,t,1);b=exterior(pts,A.T,1)
 print(y,'saved',a.round(2),'delta',(a-b).round(2))


from build_v24 import *
import review_v8 as W
sys.path.insert(0,str(D.parent/'Grozovoi_V18'))
from review import preview


key_colors={'midfront0':'788994','midfront3':'788994','midfront5':'8296A0',
            'midfront144':'687B86','midback1':'788994','midback2':'788994',
            'midback3':'788994','midback103':'788994'}
for key in (49,50,56,57,61,62,63,64):
    key_colors['midback'+str(key)]='536978'
for key in list(range(347,389))+[345,346]:
    key_colors['midfront'+str(key)]='788994'
pieces=[source(k) for k in key_colors]
hull_db=np.load(D.parents[1]/'work/thunder_stage1/obj.npz')
hatch_refs=[hull_db['v'][hull_db[k]] for k in ('rm286_hatch_189','rm286_hatch_190')]
palette=[np.tile(W.B.preview.color(key_colors[k]),(len(t),1)) for k,t in zip(key_colors,pieces)]
palette.extend(np.tile(W.B.preview.color('647782'),(len(t),1)) for t in hatch_refs)
ref=(np.concatenate([*pieces,*hatch_refs]),np.concatenate(palette))
preview(D/'Grozovoi_V24_Details.png',
    [('OBJ x15, selected geometry',ref),('Current V23',W.scene(BASE)),('V24',W.scene(OUT))],
    [
        ('Open bridge wind deflector',[.74,.29,.72],[0,10.5,22.5],[8.0,3.6],44),
        ('Forward bridge ledge and openings',[-.92,.04,.41],[-3,11.5,23.2],[5.6,2.05],63),
        ('Chart shelf and bridge wing clearance',[.36,.90,.46],[0,10.65,21.6],[5.8,4.75],38),
        ('Aft deckhouse and paired hatches',[.83,.41,-.35],[0,5.7,-29.3],[10.2,3.4],36),
    ])


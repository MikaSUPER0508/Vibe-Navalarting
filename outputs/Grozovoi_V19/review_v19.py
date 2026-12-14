from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'Grozovoi_V18'))
import review as R

model=HERE/'Grozovoi_V19.na'
scene=R.R.scene(model)
marked=R.R.scene(HERE/'input_marked_V18.na')
views=[
    ('Green stern edge',[1,.39,-.25],[3.9,3,-57.4],[7.2,2.35],41),
    ('Stern deck and hawse',[.49,1,-.39],[1.8,3.66,-62],[8,4],32),
    ('Stern underside',[.55,-.37,-1],[0,.2,-59.8],[10.4,3.65],29),
    ('Red screen root',[1,.22,.37],[6.38,4.06,20.1],[7.1,2.5],42),
    ('Yellow foredeck',[.46,1,.21],[0,4.8,50.8],[8.2,5],30),
    ('Blue hull bands',[1,-.20,.36],[0,-.8,49.0],[8.,4.3],32),
]
R.preview(HERE/'Grozovoi_V19_Comparison.png',[('OBJ x15',(R.t,R.c)),('Marked V18',marked),('V19',scene)],views)


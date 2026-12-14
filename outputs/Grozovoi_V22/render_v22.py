
from refit_v22 import *
sys.path.insert(0,str(D.parent/'Grozovoi_V18'))
import review as V
import review_v8 as W
V.preview(D/'Grozovoi_V22_Comparison.png',
          [('OBJ x15',(V.t,V.c)),('Marked V21',W.scene(BASE)),('V22',W.scene(OUT))],[
 ('Bow deck and structural edge',[.24,1,.48],[0,5.45,60.4],[7.6,6.6],48),
 ('Bow point and flare',[.9,.19,.85],[0,4.,65],[6.5,3.9],55),
 ('Aft main deck',[.62,.53,-.65],[3.65,3.05,-63.5],[7.9,4.],56),
 ('Stern keel strakes',[.67,-.52,-.61],[0,-1.15,-60.],[7.8,3.0],58),
])


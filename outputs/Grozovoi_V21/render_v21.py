
from refit_v21 import *
sys.path.insert(0,str(D.parent/'Grozovoi_V18'))
import review as V
import review_v8 as W
views=[
 ('Forward side curvature',[1,.14,.44],[2.7,2.5,41],[15.2,3.1],32),
 ('Forward transverse shape',[.42,.15,1],[2.1,2.6,48],[6.6,3.1],70),
 ('Aft side and deck edge',[1,.23,-.38],[3.5,2.1,-60],[10.2,3.4],49),
 ('Aft deck quarter',[.67,.68,-.55],[3.8,3.0,-64.2],[6.2,3.2],63),
 ('Aft lip above water',[1,.03,-.19],[3.9,2.85,-61],[9,1.8],59),
 ('Removed underwater blades',[-1,-.095,.03],[-3.1,-.9,-61.7],[5.8,2.7],72),
]
V.preview(D/'Grozovoi_V21_Comparison.png',
          [('OBJ x15',(V.t,V.c)),('Marked V20',W.scene(BASE)),('V21',W.scene(OUT))],views)
V.preview(D/'Grozovoi_V21_Deleted.png',
          [('Marked V20',W.scene(BASE)),('V21',W.scene(OUT))],[views[-1]])


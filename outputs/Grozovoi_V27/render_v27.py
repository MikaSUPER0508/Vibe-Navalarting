from build_v27 import *
from paint_v27 import render_paint
import review_v8 as W
from upper_v23 import SOURCE
sys.path.insert(0,str(D.parent/'Grozovoi_V18'))
from review import preview

render_paint(BASE,OUT,D/'Grozovoi_V27_Hull_Livery.png')
base,native=W.scene(BASE),W.scene(OUT)
d=mesh_obj
views=[
 ('Wind deflector ribs',[.69,.29,.77],[0,11.63,21.90],[7.05,2.38],62),
 ('Fore anchoring and deck fittings',[.61,.79,.41],[0,5.88,57.25],[6.65,4.15],63),
 ('Aft anchor capstan',[.68,.71,-.42],[0,4.05,-56.42],[3.5,2.15],82)]
preview(D/'Grozovoi_V27_Details.png',[('V26',base),('V27',native)],views)

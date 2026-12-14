from build_v25 import *
import review_v8 as W
sys.path.insert(0,str(D.parent/'Grozovoi_V18'))
from review import preview
preview(D/'Grozovoi_V25_Comparison.png',
    [('V24',W.scene(BASE)),('V25',W.scene(OUT))],[
        ('Bridge platform and cylinder seats',[.72,.48,.78],[0,11.6,19.6],[7.9,5.3],51),
        ('Fore bridge deck structure',[.79,.06,-.44],[0,8.9,19.4],[8.3,3.9],46),
        ('Aft platform, pedestal and mast',[.9,.39,-.54],[0,7.1,-28.0],[12.5,4.6],40),
        ('Middle platform edges and lower braces',[-.70,.20,.85],[0,5.1,-7.05],[7.0,3.05],52),
        ('Bow flank forward of hawse',[.90,.18,.54],[0.,3.48,63.0],[6.4,3.1],66),
    ])

from build_v26 import *
import review_v8 as W
sys.path.insert(0,str(D.parent/'Grozovoi_V18'))
from review import preview
keys=['midback1','midback3','midback103']
src=[V.source(k) for k in keys]
ref=(np.concatenate(src),np.concatenate([np.tile([120,137,148],(len(t),1)) for t in src]))
sc=[('OBJ x15',ref),('Marked V25',W.scene(BASE)),('V26',W.scene(OUT))]
preview(D/'Aft_OBJ_Comparison.png',sc,[
    ('Aft deck side',[1,.03,.04],[0,5.4,-28.5],[11.35,2.5],43),
    ('Aft deck and rounded side screens',[.77,.60,-.34],[0,6.2,-28.5],[11,4.25],43)])
preview(D/'Platform_Comparison.png',[('Marked V25',W.scene(BASE)),('V26',W.scene(OUT))],[
    ('Lower gallery corners and floor',[.74,.55,.71],[0,8.2,28],[5.7,2.9],60),
    ('Bridge platform edge',[.76,.18,.70],[0,10.8,22.4],[6.5,3.0],54),
    ('Middle platform seating',[.74,.56,.63],[0,6.0,-6.7],[7.5,3.4],54)])

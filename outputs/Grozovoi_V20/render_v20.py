
from refit_v20 import *
sys.path.insert(0,str(D.parent/'Grozovoi_V18'))
import review as V
import review_v8 as W
before=W.scene(R.MODEL)
after=W.scene(MODEL)
ref=(V.t,V.c)
V.preview(D/'Grozovoi_V20_Bow.png',[('OBJ x15',ref),('V19',before),('V20',after)],[
 ('Foredeck edge',[.33,1,.56],[0,5.6,64],[5.5,4.2],62),
 ('Bow low angle',[1,.04,.7],[0,3.5,61.9],[8.4,4],39),
 ('Blue inspection region',[.86,-.52,.27],[0,-2.8,58],[7.5,3.4],44),
 ('Starboard hawse',[.75,.13,.55],[1.66,4.39,61.2],[3.1,1.65],91)])
V.preview(D/'Grozovoi_V20_Stern.png',[('OBJ x15',ref),('V19',before),('V20',after)],[
 ('Aft quarter deck junction',[.86,.46,-.62],[3.7,2.85,-64.8],[6.1,3.2],52),
 ('Low aft quarter',[.91,.145,-1],[1.6,2.15,-64.4],[6.7,3.3],48),
 ('Aft pipe',[.12,0,-1],[0,1.77,-65.7],[1.85,1.2],124)])
V.preview(D/'Grozovoi_V20_Waterline.png',[('V20',after)],[
 ('Continuous hull waterline',[1,.10,.18],[0,.2,1],[72,8],10),
 ('Waterline at the bow',[1,.0,.25],[0,.22,58],[12,3],62),
 ('Waterline at the stern',[1,.0,-.24],[0,.22,-59],[12,3],62)])


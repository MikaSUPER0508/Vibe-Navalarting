from survey_v28 import *
import review_v8 as W
sys.path.insert(0,str(D.parent/'Grozovoi_V18'))
from review import preview

raw_raster=W.raster
def lit_background(scene,camera,scale):
    img,depth=raw_raster(scene,camera,scale)
    pixels=np.asarray(img).copy()
    pixels[~np.isfinite(depth)]=[195,207,215]
    return Image.fromarray(pixels),depth
W.raster=lit_background

before=W.scene(BASE)
after=W.scene(OUT)
scenes=[('V27',before),('V28',after)]
preview(D/'Grozovoi_V28_Funnels.png',scenes,[
    ('Fore funnel bracing and open flue cells',[.41,1.,.59],[0,10.15,7.45],[3.5,3.1],105),
    ('Aft funnel crown and side paint',[-.66,.92,-.55],[0,10.12,-24.5],[3.55,3.10],105),
    ('Fore hawse and surrounding deck',[.70,.53,.37],[1.66,5.0,60.6],[4.5,2.75],88),
])
preview(D/'Grozovoi_V28_Superstructure_Rails.png',scenes,[
    ('Whole ship and railing silhouette',[1,.23,.12],[0,3.1,0],[69.,11.],17),
    ('Bridge and screen break in the main railing',[.87,.35,.59],[0.,7.,20.5],[13.2,6.1],45),
    ('Aft upper platform and rails',[.71,.56,-.46],[0,6.62,-29.5],[11.1,4.2],48),
    ('Port side upper camouflage',[-1.,.15,.06],[0.,8.,2.],[42.,7.7],31),
])


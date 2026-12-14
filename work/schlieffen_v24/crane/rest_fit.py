import numpy as np
from build import *
from shapely.geometry import Polygon

previous=parts(HERE/'branch.na')
actual=parts(HERE.parent/'core_live_deck.na')
source=world(previous[65000])
floor_y=source[:,:,1].min()
scene={}
for i,p in actual.items():
    if i in OLD and i not in (9820,9821,9822,9823,9824,9825):continue
    if i in (1073,1074,1083,1084):continue
    tri=world(p)
    if tri is None:continue
    if overlaps(np.array([0,8.02,-16.5]),np.array([10.,19.5,4.8]),tri.min((0,1)),tri.max((0,1))):
        scene[i]=tri
for height in np.arange(1.29,1.565,.015):
    t=source.copy()
    t[:,:,1]=floor_y+(t[:,:,1]-floor_y)*(height/xyz(previous[65000],'scale')[1])
    touching={j:n for j,q in scene.items() if overlaps(t.min((0,1)),t.max((0,1)),q.min((0,1)),q.max((0,1))) and (n:=intersection_count(t,q))}
    print(round(float(height),4),round(float(t[:,:,1].max()),2),touching)

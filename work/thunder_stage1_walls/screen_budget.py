from revise import Ship,V,C,B
from flats import panels
from meshops import normal,unit
import numpy as np
t=V[C['midfront5']][:,::-1]
n=unit(normal(t));h=t.mean(1)
rad=h-np.asarray([0,12.35,21.61])
r=np.einsum('ij,ij->i',rad[:,[0,2]],n[:,[0,2]])
for min_area in [.065,.1,.16,.2,.25,.27,.3]:
    for mask in [r>.04,(r>.04)|(n[:,1]>.93)]:
        ship=Ship('a','a')
        panels(ship,t[mask],'a','a',B.HULL,B.DECK,.031,min_area)
        print(min_area,len(ship.metadata))


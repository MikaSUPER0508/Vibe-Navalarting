from revise import Ship,V,C,B
from flats import panels
for k in ['bow1','midfront5','stern12']:
    for a in [.2,.28,.32,.38,.41,.5,.6,.7]:
        s=Ship('a','a')
        r=panels(s,V[C[k]][:,::-1],k,k,B.HULL,B.DECK,.029,a)
        print(k,a,len(s.metadata))


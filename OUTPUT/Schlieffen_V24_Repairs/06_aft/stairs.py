from aft_survey import *
cs=cmp(MID,'5a5d')
t=cs[4];q=t[(t[:,:,2].min(1)>-28.35)&(t[:,:,2].max(1)<-26.78)&(t[:,:,1].min(1)>10)&(t[:,:,1].max(1)<14.5)&(t[:,:,0].min(1)>4.5)]
print('stair obj')
for r in q:print(f(r))
print('native near stairs')
selection(([4.5,11.50,-28.35],[6.3,13.35,-26.78]))
print('actual decks')
selection(([-7,5.35,-75],[7,5.57,-58]))


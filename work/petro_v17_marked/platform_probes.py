from geom17 import *
from layout import mask,axis
for y in (6.3255,8.5755,13.0755,15.3255,17.5755):
 row=next(p for p in b16['floors'] if p['y']==y)
 tops=closed([flat_top(current[i],y+.01) for i in row['finish'] if i in current])
 if y==6.3255:
    red=closed([flat_top(current[i],y) for i in marks['FF0000'] if i>=16000])
    print('red exposed',red.area,red.intersection(tops).area,bounds_parts(red.difference(tops)))
 if y==8.5755:
    ir=16075;print('yellow roof painted',footprint(current[ir]).area,footprint(current[ir]).intersection(tops).area)
 if y in (13.0755,15.3255):
    outside=box(-4.5,14.65,4.5,19.02)
    wanted=objplan(y).intersection(outside).difference(mask(y))
    for i in ([16151,16152] if y==13.0755 else [640,16153,16154,16155,16156,16157,16158]):
        wanted=wanted.difference(footprint(current[i]))
    print('under director exposed gap',y,bounds_parts(wanted.difference(tops)), 'small',[(round(p.area,4),np.round(p.bounds,4).tolist()) for p in portions(wanted.difference(tops),.00002) if p.area<.02][:24])
 if y==17.5755:
    for i in [15654,15663,15664,15665,16360,16361]:
        print('blue axes',i,axis(current[i]).round(4),round(tops.distance(Point(axis(current[i]).mean(0))),4))
    for i in range(16336,16354):
        if i not in current:continue
        e=current[i]
        print('rail',i,e.get('id'),vec(e,'position').round(4),vec(e,'rotation').round(4),vec(e,'scale').round(4))


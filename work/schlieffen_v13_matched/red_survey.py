from base import *
e=Revision13()
f=[HULL,FLOOR,WOOD,RIM]
for lo,hi,y0,y1 in [(96.26,110.01,2.8,5.51),(-123.26,-111.99,2.8,3.09)]:
    for group in f:
        print(group,lo,hi)
        for i in e.groups[group]:
            v=e.meshes[i][0]
            a,b=v.min(0),v.max(0)
            if e.parts[i].get("id")=="701" and lo<=a[2] and b[2]<=hi and y0-.01<=b[1] and a[1]<=y1+.01:
                print(i,*(round(x,4) for x in [a[1],b[1],a[2],b[2]]),np.ptp(v[:4,2])<.0002,
                      round(abs(v[4:,0]).max(),3),round(abs(v[:4,0]).max(),3))


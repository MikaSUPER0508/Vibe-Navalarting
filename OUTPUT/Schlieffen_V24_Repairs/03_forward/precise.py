from locate import *
for i in [41,30021,30023,30024,30025,30026,30027,30031,30032,30033,30034,30035,30036,30037,30038,62000,62001,62004,62005]:
    if i in A: print(i,world(A[i]).round(6).tolist() if len(world(A[i]))<10 else desc(i,A[i]))
for i,p in A.items():
    if p.get('id') in ('318','1245') and world(p)[0,2]>10:print(desc(i,p),p.find('rotation').attrib,p.find('scale').attrib)
for y in (10.378,10.381,10.406,12.778,12.806):
    pieces=footprint_at(A,y)
    f=polyunion(pieces.values())
    print(y)
    for p in polygons(f):
        if p.area>.03: print('outer',p.area,list(p.simplify(.015).exterior.coords)[:45])
        for r in p.interiors:
            if Polygon(r).area>.005: print('hole',Polygon(r).area,list(Polygon(r).simplify(.015).exterior.coords))
    if y<10.41:
        print('circle',[(i,p.area,p.bounds) for i,p in pieces.items() if p.bounds[0]>5.8])
    else:
        print('area per piece',[(i,p.area,p.bounds) for i,p in pieces.items() if p.area>1])
inspect([-7.0,24.5,7,28],22.5,23.45)
for i in (62216,62217):print('oldremoved',desc(i,B[i]))
